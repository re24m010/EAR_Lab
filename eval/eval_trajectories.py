#!/usr/bin/env python3
"""Trajektorien aller Verfahren gegen die Ground Truth auswerten (ATE/APE, RPE, Skalierung, Abdeckung).

  python eval/eval_trajectories.py [--tags full 300]

Eingabe : results/<name>/trajectory_<tag>.tum  (+ optional meta.json, run_info_<tag>.json)
Ausgabe : results/_summary/trajectories_<tag>.csv, repeats.csv (LaTeX-Tabellen: eval/paper_values.py)
Metriken: ATE nach Sturm et al. (2012) mit evo (Grupp, 2017), RPE ueber 1 s; Definitionen in docs/METHODIK_AUSWERTUNG.md
"""
import argparse, csv

import pandas as pd
from common import *   # noqa: F403
from common import EXPECTED, RESULTS, ROOT, SUMMARY   # noqa: F401

GEN = ROOT / 'paper/generated'
SEQ_T0, SEQ_T1 = 1560004885.446172, 1560004942.385186        # erstes/letztes Farbbild cafe1-1


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, keys); w.writeheader()
        w.writerows([{k: (f'{v:.6g}' if isinstance(v, float) else v) for k, v in r.items()} for r in rows])
    print(f'  Tabelle: {path.relative_to(ROOT)}')


def make_odometry():
    d = RESULTS / 'odometrie'; d.mkdir(parents=True, exist_ok=True); o = read_table(find_sequence() / 'odom.txt')[:, :8]
    o = o[(o[:, 0] >= SEQ_T0 - 0.05) & (o[:, 0] <= SEQ_T1 + 0.05)]
    np.savetxt(d / 'trajectory_full.tum', o, fmt='%.6f', header='timestamp tx ty tz qx qy qz qw (Radodometrie, base_link)')
    np.savetxt(d / 'trajectory_300.tum', o[o[:, 0] <= SEQ_T0 + 10.0], fmt='%.6f')


def run_one(path, meta, gt_all, tag, target='laser'):
    est, L = load_est(path, meta['frame'], target); t1 = SEQ_T1 if tag == 'full' else SEQ_T0 + 299 / 30
    m, s = evaluate(crop_gt(gt_all, SEQ_T0, t1), est); s['L'] = L
    return m, s


def num(x, n=2):
    return f'{x:.{n}f}'.replace('.', tx(',', '.'))


def repeats(gt_cache):
    """Parameterstudie: experiments/<sequenz>/<config>/run*/trajectory_full.tum -> Mittelwert und Standardabweichung"""
    rows, single = [], []
    for seq in sorted((ROOT / 'experiments').glob('cafe*')) if (ROOT / 'experiments').exists() else []:
        try: find_sequence(seq.name)
        except FileNotFoundError:                    # z. B. nur cafe1-1 geladen: gespeicherte Werte dieser Sequenz behalten
            old = [(L, SUMMARY / n) for L, n in ((rows, 'repeats.csv'), (single, 'repeats_single_runs.csv')) if (SUMMARY / n).exists()]
            for L, p in old: d = pd.read_csv(p); L += d[d.sequence == seq.name].to_dict('records')
            print(f'  [FEHLT] Datensatz {seq.name}: gespeicherte Werte der Parameterstudie bleiben unveraendert.'); continue
        gt = gt_cache.setdefault(seq.name, load_gt(seq.name)); ts = [t for t, _ in read_index(find_sequence(seq.name) / 'color.txt')]
        for cfg in sorted(p for p in seq.iterdir() if p.is_dir()):
            ms = []
            for f in sorted(cfg.glob('run*/trajectory_full.tum')):
                est, _ = load_est(f, 'base_link', 'laser', seq.name); m, _ = evaluate(crop_gt(gt, ts[0], ts[-1]), est)
                info = json.loads((f.parent / 'run_info_full.json').read_text()); m.update({k: info[k] for k in ('tracking_losses', 'loop_closures_global', 'loop_closures_local_space', 'inliers_median', 'wall_time_s')})
                dt = [abs(a - b) for _, a, b in info['loop_links_type_t1_t2']]; m['loop_links_over_10s'] = sum(d > 10 for d in dt)
                ms.append(m); single.append(dict(sequence=seq.name, config=cfg.name, run=f.parent.name, **m))
            if ms:
                r = dict(sequence=seq.name, config=cfg.name, runs=len(ms))
                for k in ms[0]:
                    v = np.array([float(m.get(k, np.nan)) for m in ms]); r[k + '_mean'] = float(v.mean()); r[k + '_std'] = float(v.std(ddof=1)) if len(v) > 1 else 0.0
                rows.append(r)
    if rows:
        write_csv(SUMMARY / 'repeats.csv', rows); write_csv(SUMMARY / 'repeats_single_runs.csv', single)
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--tags', nargs='+', default=['full', '300']); a = ap.parse_args()
    make_odometry(); gts = {'cafe1-1': load_gt()}
    for tag in a.tags:
        print(f'== Trajektorien [{tag}]'); rows = []
        for n, meta in methods(tag):
            f = RESULTS / n / f'trajectory_{tag}.tum'; m, _ = run_one(f, meta, gts['cafe1-1'], tag)
            alt, _ = run_one(f, meta, gts['cafe1-1'], tag, 'base_link'); info = {}
            if (RESULTS / n / f'run_info_{tag}.json').exists(): info = json.loads((RESULTS / n / f'run_info_{tag}.json').read_text(encoding='utf-8'))
            rows.append(dict(name=n, label=meta['label'], sensor=meta['sensor'], **m, ate2d_rmse_if_gt_is_base_link_m=alt['ate2d_rmse_m'],
                             runtime_s=info.get('wall_time_s', meta.get('runtime_s')), tracking_losses=info.get('tracking_losses', meta.get('tracking_losses')),
                             hardware=info.get('hardware', meta.get('hardware')), note=meta.get('note', '')))
            print(f"  {meta['label']:<13} ATE2D {m['ate2d_rmse_m']:.3f} m | RPE {m['rpe_t_rmse_m']:.3f} m/s {m['rpe_r_rmse_deg']:.2f} deg/s | Skala {m['scale_sim2']:.3f} | Abdeckung {m['coverage_pct']:.0f} %")
        write_csv(SUMMARY / f'trajectories_{tag}.csv', rows)
    print('== Wiederholungslaeufe / Parameterstudie')
    for r in repeats(gts):
        print(f"  {r['sequence']} {r['config']:<17} n={r['runs']} ATE2D {r['ate2d_rmse_m_mean']:.3f}+-{r['ate2d_rmse_m_std']:.3f}  RPE {r['rpe_t_rmse_m_mean']:.3f}  Skala {r['scale_sim2_mean']:.3f}+-{r['scale_sim2_std']:.3f}  Verluste {r['tracking_losses_mean']:.1f}  LC>10s {r['loop_links_over_10s_mean']:.1f}")


if __name__ == '__main__':
    main()
