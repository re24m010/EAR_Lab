#!/usr/bin/env python3
"""Parameterstudie Open3D mit den Funktionen der gemeinsamen Auswertung (eval/common.py) bewerten.

  python slam/sameh_open3d/eval_study.py      -> experiments_sameh/study.csv, study.md
"""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT), str(ROOT / 'eval')]
import numpy as np                                         # noqa: E402
import pandas as pd                                        # noqa: E402
from common import load_gt                                 # noqa: E402
from eval_trajectories import run_one                      # noqa: E402

RUNS = [('default, Lauf 1 (Abgabe)', ROOT / 'results/sameh_open3d'), ('default, Lauf 2', ROOT / 'experiments_sameh/cafe1-1/default/run2'),
        ('ohne Loop Closure', ROOT / 'experiments_sameh/cafe1-1/noloop/run1'), ('Fragmente mit 50 Bildern', ROOT / 'experiments_sameh/cafe1-1/frag50/run1'),
        ('Odometrie nur Farbe', ROOT / 'experiments_sameh/cafe1-1/color/run1'), ('Tiefe korrigiert', ROOT / 'results/sameh_open3d_corr')]
gt = load_gt(); rows = []
for label, d in RUNS:
    if not (d / 'trajectory_full.tum').exists(): print('fehlt:', label); continue
    m, _ = run_one(d / 'trajectory_full.tum', {'frame': 'base_link'}, gt, 'full'); i = json.loads((d / 'run_info_full.json').read_text(encoding='utf-8'))
    rows.append({'Lauf': label, 'ATE_m': m['ate2d_rmse_m'], 'ATE_max_m': m['ate2d_max_m'], 'ATE_sim2_m': m['ate2d_rmse_sim2_m'], 'RPE_m': m['rpe_t_rmse_m'], 'RPE_deg': m['rpe_r_rmse_deg'],
                 's': m['scale_sim2'], 'Weg_m': m['path_est_m'], 'z_drift_m': m.get('z_drift_range_m'), 'Ausfaelle': i['tracking_losses'], 'LC_Szene': i['scene_loop_closures'],
                 'LC_ueber_10s': i['scene_loop_closures_over_10s'], 'Laufzeit_s': '--' if i['fragments_reused'] else i['wall_time_s']})
d = pd.DataFrame(rows).round(3); d.to_csv(ROOT / 'experiments_sameh/study.csv', index=False)
md = '| ' + ' | '.join(d.columns) + ' |\n|' + '---|' * len(d.columns) + '\n' + '\n'.join('| ' + ' | '.join(str(v) for v in r) + ' |' for r in d.values) + '\n'
(ROOT / 'experiments_sameh/study.md').write_text(md, encoding='utf-8'); print(md)
