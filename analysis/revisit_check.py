#!/usr/bin/env python3
"""(1) Gab es im Lauf "jedes Frame ein Knoten" echte Loop Closures? -> zeitlicher Abstand der verbundenen Knoten.
(2) Kann es in cafe1-1 ueberhaupt visuelle Loop Closures geben? -> Wiederbesuche laut GT: Abstand und Blickwinkeldifferenz."""
import json, sqlite3, sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from data.openloris import find_sequence, read_table   # noqa: E402
res = {}
db = ROOT / 'RTABMap_OpenLORIS_VSCode/results/rtabmap_cafe1-1_full/rtabmap.db'
if db.exists():
    c = sqlite3.connect(f'file:{db.as_posix()}?mode=ro', uri=True)
    r = c.execute('SELECT l.type, a.stamp, b.stamp, a.id, b.id FROM Link l JOIN Node a ON a.id=l.from_id JOIN Node b ON b.id=l.to_id WHERE l.type IN (1,2,3)').fetchall()
    for t, n in ((1, 'global'), (2, 'proximity')):
        dt = np.array([d for d in {(min(x[3:]), max(x[3:])): abs(x[1] - x[2]) for x in r if x[0] == t}.values()])
        if len(dt): res[f'everyframe_2026-12-13_{n}'] = {'links': len(dt), 'dt_median_s': float(np.median(dt)), 'dt_max_s': float(dt.max()), 'links_with_dt_over_10s': int((dt > 10).sum())}
for seq in ('cafe1-1', 'cafe1-2'):
    g = read_table(find_sequence(seq) / 'groundtruth.txt')[::8]; t = g[:, 0]; p = g[:, 1:3]; yaw = 2 * np.arctan2(g[:, 6], g[:, 7])
    D = np.linalg.norm(p[:, None] - p[None], axis=2); dt = np.abs(t[:, None] - t[None]); dy = np.degrees(np.abs((yaw[:, None] - yaw[None] + np.pi) % (2 * np.pi) - np.pi))
    m = np.triu((D < 1.0) & (dt > 10)); w = m.any(0) | m.any(1); out = {'revisit_pairs_<1m_>10s': int(m.sum()), 'share_of_time_revisited_pct': float(100 * w.mean())}
    if m.sum(): out.update(yaw_diff_min_deg=float(dy[m].min()), yaw_diff_median_deg=float(np.median(dy[m])), pairs_yaw_below_40deg=int((dy[m] < 40).sum()))
    res[seq] = out
(ROOT / 'analysis/output/revisit_check.json').write_text(json.dumps(res, indent=2)); print(json.dumps(res, indent=2))
