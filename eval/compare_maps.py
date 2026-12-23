#!/usr/bin/env python3
"""Occupancy-Grids aller Verfahren mit der Referenzkarte (GT-Posen + Tiefe) und untereinander vergleichen.

  python eval/compare_maps.py                  -> results/_summary/maps.csv, maps_pairwise.csv, paper/generated/tab_maps.tex
  python eval/compare_maps.py --sensitivity    -> zusaetzlich results/_summary/slab_sensitivity.csv (Hoehe/Dicke/Mindestpunkte)

Verglichen werden nur belegte Zellen innerhalb des Bereichs, den die Kamera entlang der GT-Trajektorie ueberhaupt sehen
konnte (Sichtkegel 69 Grad, 3 m). LiDAR-Karten decken mehr ab; dort gibt es keine Referenz, also auch keine Bewertung.
  IoU        strenge Ueberlappung gleicher Zellen (5 cm); bei duennen Waenden schon bei 1 Zelle Versatz nahe 0
  P, R, F1   Zelle gilt als Treffer, wenn die andere Karte innerhalb von 10 cm (2 Zellen) belegt ist (Tanks-and-Temples-Prinzip)
  Chamfer    mittlerer Abstand zur naechsten belegten Zelle der anderen Karte, beide Richtungen, bei 1 m gekappt
  f1_chance  Zufallsniveau: F1 der um 1 m verschobenen Karte (Mittel ueber 8 Richtungen)
  *_reg      dieselben Werte, nachdem die Karte starr (SE(2)) auf die Referenz registriert wurde: trennt globale Lage
             (aus der Trajektorienausrichtung) von der inneren Verzerrung der Karte
"""
from itertools import combinations
from scipy.ndimage import distance_transform_edt
from scipy.optimize import minimize
from cloud_to_grid import *   # noqa: F403
import reference_map
from eval_trajectories import GEN, num

TOL, HFOV, RANGE, CAP = 0.10, np.radians(69.0), 3.0, 1.0


def visible_mask():
    d = find_sequence(); t = np.array([t for t, _ in read_index(d / 'color.txt')])[::5]; T = reference_map.gt_camera_poses(t)
    lo, H, W = canvas(); X, Y = np.meshgrid(lo[0] + (np.arange(W) + .5) * RES, lo[1] + (np.arange(H) + .5) * RES); m = np.zeros((H, W), bool)
    for P in T:
        dx, dy = X - P[0, 3], Y - P[1, 3]; f = P[:2, 2] / np.linalg.norm(P[:2, 2]); z = dx * f[0] + dy * f[1]; q = np.abs(-dx * f[1] + dy * f[0])
        m |= (z > 0.3) & (z <= RANGE) & (q <= z * np.tan(HFOV / 2))
    return m


def dist(occ): return np.minimum(distance_transform_edt(~occ) * RES, CAP) if occ.any() else np.full(occ.shape, CAP)


def metrics2d(a, b):
    """a: bewertete Karte, b: Referenz (bool)"""
    if not a.any() or not b.any(): return dict(iou=0., precision=0., recall=0., f1=0., chamfer_m=CAP)
    da, db = dist(b)[a], dist(a)[b]; eps = 1e-9; p, r = float((da <= TOL + eps).mean()), float((db <= TOL + eps).mean())
    return dict(iou=float((a & b).sum() / (a | b).sum()), precision=p, recall=r, f1=2 * p * r / max(p + r, eps), chamfer_m=float(da.mean() + db.mean()) / 2)


def register(a, b):
    """kleine starre Nachregistrierung von a auf b: Raster-Startwerte + Nelder-Mead auf der gekappten Distanz"""
    from scipy.ndimage import map_coordinates
    D = np.minimum(dist(b), 0.5); q = np.argwhere(a)[:, ::-1].astype(float); c = q.mean(0)

    def move(x): cs, sn = np.cos(x[2]), np.sin(x[2]); return (q - c) @ np.array([[cs, sn], [-sn, cs]]) + c + np.array(x[:2]) / RES
    cost = lambda x: map_coordinates(D, move(x)[:, ::-1].T, order=1, mode='nearest').mean()
    grid = [(x, y, w) for x in np.arange(-.6, .61, .15) for y in np.arange(-.6, .61, .15) for w in np.radians([-6, -3, 0, 3, 6])]
    x0 = min(grid, key=cost); r = minimize(cost, x0, method='Nelder-Mead', options=dict(initial_simplex=np.array(x0) + np.r_[np.zeros((1, 3)), np.diag([.08, .08, .03])]))
    k = np.round(move(r.x)).astype(int); ok = (k >= 0).all(1) & (k[:, 0] < a.shape[1]) & (k[:, 1] < a.shape[0]); o = np.zeros_like(a); o[k[ok, 1], k[ok, 0]] = True
    return o, r.x


def load(d): return np.load(d / 'grid.npy') if (d / 'grid.npy').exists() else None


def chance_f1(g, ref, mask):
    """Zufallsniveau: dieselbe Karte um 1 m in 8 Richtungen verschoben (Struktur bleibt, Lage falsch)"""
    b = (ref == 100) & mask; k = 1 / RES
    return float(np.mean([metrics2d(np.roll(g == 100, (round(k * np.sin(t)), round(k * np.cos(t))), (0, 1)) & mask, b)['f1'] for t in np.arange(8) * np.pi / 4]))


def compare(g, ref, mask):
    a, b = (g == 100) & mask, (ref == 100) & mask; m = metrics2d(a, b); m['f1_chance'] = chance_f1(g, ref, mask); ar, x = register(a, b); mr = metrics2d(ar & mask, b)
    return dict(occupied=int(a.sum()), occupied_ref=int(b.sum()), **m, **{k + '_reg': v for k, v in mr.items()}, reg_dx_m=float(x[0]), reg_dy_m=float(x[1]), reg_yaw_deg=float(np.degrees(x[2])))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('--sensitivity', action='store_true'); a = ap.parse_args()
    print('== Kartenvergleich'); mask = visible_mask(); np.save(RESULTS / '_reference/visible_mask.npy', mask); refs = {k: load(RESULTS / '_reference' / k) for k in ('raw', 'corr')}
    if refs['raw'] is None: sys.exit('  Referenzkarte fehlt: zuerst python eval/reference_map.py')
    rows, G = [], {}
    for n, meta in methods():
        g = load(RESULTS / n)
        if g is None:
            if n != 'odometrie': print(f'  [FEHLT] {meta["label"]}: keine Karte (results/{n}/grid.npy)')
            continue
        G[n] = g
        for k, ref in refs.items():
            m = compare(g, ref, mask); rows.append(dict(name=n, label=meta['label'], reference=k, **m))
            print(f"  {meta['label']:<22} vs {k:<4} IoU {m['iou']:.2f} P {m['precision']:.2f} R {m['recall']:.2f} F1 {m['f1']:.2f} (Zufall {m['f1_chance']:.2f}) Chamfer {m['chamfer_m']:.3f} m | registriert F1 {m['f1_reg']:.2f} ({m['reg_dx_m']:+.2f},{m['reg_dy_m']:+.2f},{m['reg_yaw_deg']:+.1f}deg)")
    m = compare(refs['corr'], refs['raw'], mask); rows.append(dict(name='_reference_corr', label='Referenz (korr. Tiefe)', reference='raw', **m)); print(f"  Referenz corr vs raw: F1 {m['f1']:.2f} IoU {m['iou']:.2f}")
    write_csv(SUMMARY / 'maps.csv', rows)
    pw = [dict(a=x, b=y, **metrics2d((G[x] == 100) & mask, (G[y] == 100) & mask)) for x, y in combinations(G, 2)]
    if pw: write_csv(SUMMARY / 'maps_pairwise.csv', pw)
    by = {(r['name'], r['reference']): r for r in rows}; out = []
    for n, e in EXPECTED.items():
        if n == 'odometrie' or (e.get('extra') and n not in G): continue
        if e.get('extra') and r'\midrule' not in out: out.append(r'\midrule')
        if n not in G: out.append(rf'{e["label"]} & \multicolumn{{7}}{{c}}{{\tbd{{ERGEBNIS {n.split("_")[0].upper()} EINFÜGEN}}}} \\'); continue
        r = by[n, 'raw']; out.append(' & '.join([e['label'], *(num(r[k]) for k in ('iou', 'precision', 'recall', 'f1', 'f1_chance', 'chamfer_m', 'f1_reg'))]) + r' \\')
    GEN.mkdir(parents=True, exist_ok=True); (GEN / 'tab_maps.tex').write_text('% automatisch erzeugt von eval/compare_maps.py\n' + '\n'.join(out) + '\n', encoding='utf-8')
    if a.sensitivity:
        R = read_ply(RESULTS / '_reference/raw/pointcloud.ply'); rows = []
        for n, meta in methods('full'):
            if not (RESULTS / n / 'pointcloud.ply').exists(): continue
            P = apply(method_transform(n, meta), read_ply(RESULTS / n / 'pointcloud.ply'))
            for h, th, mp in [(h, .10, 2) for h in (.3, .5, .75, LASER_HEIGHT, 1.25, 1.5)] + [(LASER_HEIGHT, t, 2) for t in (.05, .2)] + [(LASER_HEIGHT, .10, k) for k in (1, 4)]:
                x, y = (rasterize(P, h, th, mp) == 100) & mask, (rasterize(R, h, th, mp) == 100) & mask
                rows.append(dict(name=n, height_m=h, thickness_m=th, min_points=mp, occupied=int(x.sum()), occupied_ref=int(y.sum()), **metrics2d(x, y)))
                if n == 'raffael_rtabmap': r = rows[-1]; print(f"  h={h:.2f} d={th:.2f} n={mp}: belegt {r['occupied']}/{r['occupied_ref']} F1 {r['f1']:.2f} IoU {r['iou']:.2f}")
        write_csv(SUMMARY / 'slab_sensitivity.csv', rows)


if __name__ == '__main__':
    main()
