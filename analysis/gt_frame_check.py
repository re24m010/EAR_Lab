#!/usr/bin/env python3
"""Beschreibt die OpenLORIS-Ground-Truth wirklich base_link - oder den Laser-Frame?

Idee: Die Radodometrie beschreibt sicher base_link. Fuer einen angenommenen Hebelarm (lx, ly) der GT gegenueber
base_link muss die Relativbewegung  odom (+) L  mit der GT-Relativbewegung uebereinstimmen. In Kurven haengt der Fehler
stark von (lx, ly) ab. Gesucht wird der Hebelarm mit dem kleinsten Fehler; Vergleichswerte: (0, 0) = base_link und
(0.1435, -0.0964) = Laser laut /tf_static (Alis Auswertung der ROS-Bag, Branch "Ali", data_preparation.md).
"""
import json, sys
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
from scipy.signal import savgol_filter
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from data.openloris import find_sequence, read_table   # noqa: E402
LASER = np.array([0.1435, -0.0964])


def se2(a, t):
    return np.array([np.interp(t, a[:, 0], v) for v in (a[:, 1], a[:, 2], np.unwrap(2 * np.arctan2(a[:, 6], a[:, 7])))]).T


def rel(p, k):
    d = p[k:, :2] - p[:-k, :2]; c, s = np.cos(p[:-k, 2]), np.sin(p[:-k, 2])
    return np.c_[c * d[:, 0] + s * d[:, 1], -s * d[:, 0] + c * d[:, 1]], p[k:, 2] - p[:-k, 2]


def analyse(name, win_s=1.0, dt=0.05):
    d = find_sequence(name); gt, od = read_table(d / 'groundtruth.txt'), read_table(d / 'odom.txt')
    g = gt.copy(); g[:, 1] = savgol_filter(g[:, 1], 21, 2); g[:, 2] = savgol_filter(g[:, 2], 21, 2)
    t = np.arange(max(gt[0, 0], od[0, 0]), min(gt[-1, 0], od[-1, 0]) - win_s, dt); k = int(round(win_s / dt))
    G, O = se2(g, t), se2(od, t); (dg, ag), (do, ao) = rel(G, k), rel(O, k); turn = np.abs(np.degrees(ao)) > 20

    def err(l, sel=slice(None)):
        c, s = np.cos(ao), np.sin(ao); R = np.stack([np.stack([c, -s], -1), np.stack([s, c], -1)], -2)
        e = do + R @ np.asarray(l) - np.asarray(l) - dg          # Relativbewegung des Punkts l im Koerpersystem
        return float(np.sqrt((e[sel] ** 2).sum(1).mean()))
    opt = minimize(lambda l: err(l, turn), [0, 0], method='Nelder-Mead').x
    blocks = np.array_split(np.flatnonzero(turn), 12); rng = np.random.default_rng(0)
    bs = [minimize(lambda l: err(l, np.concatenate([blocks[i] for i in rng.integers(0, 12, 12)])), opt, method='Nelder-Mead').x for _ in range(100)]
    return {'n_windows': len(t) - k, 'n_turning': int(turn.sum()), 'rmse_all_m': {'base_link': err([0, 0]), 'laser': err(LASER)},
            'rmse_turning_m': {'base_link': err([0, 0], turn), 'laser': err(LASER, turn), 'optimum': err(opt, turn)},
            'optimal_lever_arm_m': opt.round(3).tolist(), 'bootstrap_std_m': np.std(bs, axis=0).round(3).tolist()}


res = {n: analyse(n) for n in ('cafe1-1', 'cafe1-2')}
(ROOT / 'analysis/output').mkdir(exist_ok=True); (ROOT / 'analysis/output/gt_frame_check.json').write_text(json.dumps(res, indent=2)); print(json.dumps(res, indent=2))
