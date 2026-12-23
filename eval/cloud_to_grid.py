#!/usr/bin/env python3
"""3D-Punktwolke -> horizontale Schicht -> 2D-Projektion -> Occupancy-Grid (5 cm) im GT-Kartenrahmen.

Vorgabe des Betreuers: ca. 10 cm dicke Schicht, 5-cm-Zellen. Schichtmitte standardmaessig 1,00 m, weil der 2D-LiDAR des
Roboters laut /tf_static 0,998 m ueber base_link sitzt; nur dann zeigen visuelle und LiDAR-Karten dieselben Objekte.

  python eval/cloud_to_grid.py                         alle Verfahren unter results/
  python eval/cloud_to_grid.py --height 0.3 --thickness 0.1 --suffix _h030
  Hoehen-/Dicken-Studie: python eval/compare_maps.py --sensitivity

Die Punktwolke muss im selben Weltrahmen liegen wie trajectory_full.tum desselben Verfahrens. Verfahren, die direkt ein
2D-Grid liefern (LiDAR), legen grid_full.png + grid_full.yaml (ROS map_server) ab; sie werden nur umgerechnet.
Ausgabe je Verfahren: grid.png (0 belegt, 254 frei, 205 unbekannt), grid.npy (100/0/-1, Zeile 0 = kleinstes y), grid.yaml
"""
import argparse
import cv2
from common import *   # noqa: F403
from common import EXPECTED, RESULTS, ROOT, SUMMARY   # noqa: F401
from eval_trajectories import SEQ_T0, SEQ_T1, run_one, write_csv

RES, MARGIN = 0.05, 5.0
_c = {}


def canvas():
    """gemeinsame Kartenflaeche aller Verfahren: GT-Bounding-Box + 5 m"""
    if 'c' not in _c:
        p = crop_gt(load_gt(), SEQ_T0, SEQ_T1).positions_xyz[:, :2]; lo = np.floor((p.min(0) - MARGIN) / RES) * RES
        W, H = np.ceil((p.max(0) + MARGIN - lo) / RES).astype(int); _c['c'] = (lo, int(H), int(W))
    return _c['c']


def read_ply(path):
    """xyz (float) aus PLY (binary_little_endian oder ascii)"""
    T = {'char': 'i1', 'uchar': 'u1', 'short': 'i2', 'ushort': 'u2', 'int': 'i4', 'uint': 'u4', 'float': 'f4', 'double': 'f8', 'int8': 'i1',
         'uint8': 'u1', 'int16': 'i2', 'uint16': 'u2', 'int32': 'i4', 'uint32': 'u4', 'float32': 'f4', 'float64': 'f8'}
    with open(path, 'rb') as f:
        fmt, n, props, cur = '', 0, [], ''
        while (l := f.readline().decode('ascii', 'ignore').strip()) != 'end_header':
            w = l.split()
            if w[0] == 'format': fmt = w[1]
            elif w[0] == 'element': cur = w[1]; n = int(w[2]) if cur == 'vertex' else n
            elif w[0] == 'property' and cur == 'vertex': props.append((w[2], T[w[1]]))
        if fmt == 'ascii':
            a = np.loadtxt(f, max_rows=n); k = [p[0] for p in props]; return a[:, [k.index(c) for c in 'xyz']]
        d = np.fromfile(f, np.dtype([(a, '<' + b) for a, b in props]), n); return np.c_[d['x'], d['y'], d['z']].astype(float)


def apply(T, p): return p @ T[:3, :3].T + T[:3, 3]


def counts(xy):
    lo, H, W = canvas(); ij = np.floor((xy - lo) / RES).astype(int); ok = (ij >= 0).all(1) & (ij[:, 0] < W) & (ij[:, 1] < H)
    return np.bincount(ij[ok, 1] * W + ij[ok, 0], minlength=H * W).reshape(H, W)


def rasterize(pts, height=LASER_HEIGHT, thickness=0.10, min_points=2, floor=0.25):
    """pts im GT-Rahmen (z = 0 Boden). belegt: >= min_points Punkte in der Schicht; frei: Boden gesehen (|z| <= floor;
    0,25 m, weil 6-DoF-Verfahren in z driften). Freie Zellen dienen nur der Darstellung, bewertet werden belegte."""
    s = np.abs(pts[:, 2] - height) <= thickness / 2; g = np.full(canvas()[1:], -1, np.int8)
    g[counts(pts[np.abs(pts[:, 2]) <= floor, :2]) > 0] = 0; g[counts(pts[s, :2]) >= min_points] = 100
    return g


def write_grid(g, out, note=''):
    img = np.full(g.shape, 205, np.uint8); img[g == 0] = 254; img[g == 100] = 0
    cv2.imwrite(str(out.with_suffix('.png')), img[::-1]); np.save(out.with_suffix('.npy'), g); lo = canvas()[0]
    out.with_suffix('.yaml').write_text(f'image: {out.name}.png\nresolution: {RES}\norigin: [{lo[0]:.3f}, {lo[1]:.3f}, 0.0]\nnegate: 0\noccupied_thresh: 0.65\nfree_thresh: 0.196\n# {note}\n')


def warp_grid(png, T):
    """LiDAR-Grid (map_server-Konvention) starr in den GT-Rahmen umrechnen (naechster Nachbar)"""
    import yaml
    y = yaml.safe_load(Path(png).with_suffix('.yaml').read_text()); img = cv2.imread(str(png), 0)[::-1]; r, o = y['resolution'], y['origin']
    lo, H, W = canvas(); X, Y = np.meshgrid(lo[0] + (np.arange(W) + .5) * RES, lo[1] + (np.arange(H) + .5) * RES)
    p = (np.c_[X.ravel(), Y.ravel()] - T[:2, 3]) @ T[:2, :2]; c, s = np.cos(-o[2]), np.sin(-o[2]); d = p - np.array(o[:2])
    ij = np.floor(np.c_[c * d[:, 0] - s * d[:, 1], s * d[:, 0] + c * d[:, 1]] / r).astype(int); g = np.full(H * W, -1, np.int8)
    ok = (ij >= 0).all(1) & (ij[:, 0] < img.shape[1]) & (ij[:, 1] < img.shape[0]); v = (255 - img[ij[ok, 1], ij[ok, 0]].astype(float)) / 255
    if y.get('negate'): v = 1 - v
    g[ok] = np.where(v > y.get('occupied_thresh', .65), 100, np.where(v < y.get('free_thresh', .196), 0, -1)); return g.reshape(H, W)


def method_transform(name, meta, tag='full'):
    """Starre Transformation Weltrahmen des Verfahrens -> GT-Kartenrahmen (waagrecht stellen + SE(2) der Trajektorie)"""
    _, s = run_one(RESULTS / name / f'trajectory_{tag}.tum', meta, _c.setdefault('gt', load_gt()), tag); return s['A'] @ s['L']


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--height', type=float, default=LASER_HEIGHT); ap.add_argument('--thickness', type=float, default=0.10)
    ap.add_argument('--min-points', type=int, default=2); ap.add_argument('--suffix', default=''); a = ap.parse_args()
    print('== Occupancy-Grids')
    for n, meta in methods('full'):
        d = RESULTS / n
        if n == 'odometrie': continue
        if (d / 'pointcloud.ply').exists():
            P = apply(method_transform(n, meta), read_ply(d / 'pointcloud.ply'))
            g = rasterize(P, a.height, a.thickness, a.min_points); note = f'Schicht {a.height:.3f} m, Dicke {a.thickness:.2f} m, min. {a.min_points} Punkte'
        elif (d / 'grid_full.png').exists():
            g = warp_grid(d / 'grid_full.png', method_transform(n, meta)); note = 'aus grid_full.png umgerechnet'
        else:
            print(f'  [FEHLT] {meta["label"]}: weder pointcloud.ply noch grid_full.png'); continue
        write_grid(g, d / f'grid{a.suffix}', note); print(f'  {meta["label"]:<12} belegt {int((g == 100).sum()):5d}  frei {int((g == 0).sum()):5d}  -> results/{n}/grid{a.suffix}.png')


if __name__ == '__main__':
    main()
