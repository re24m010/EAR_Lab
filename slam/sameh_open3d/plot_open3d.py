#!/usr/bin/env python3
"""Zwei zusaetzliche Abbildungen zu Open3D:  python slam/sameh_open3d/plot_open3d.py
  open3d_fragmentspruenge  Schrittweite von Bild zu Bild; Spruenge an den Fragmentgrenzen (Registrierung zwischen Fragmenten)
  open3d_punktwolke        Draufsicht der farbigen Punktwolke im GT-Rahmen mit Bahn (nur Folien)
FIG_TARGET=folien erzeugt die deutschen Fassungen. Zusaetzlich: results/sameh_open3d/fragment_jumps.json
"""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT), str(ROOT / 'eval')]
from common import *                                       # noqa: F403,E402
from cloud_to_grid import apply, method_transform          # noqa: E402
from eval_trajectories import run_one                      # noqa: E402

D = RESULTS / 'sameh_open3d'; meta = {'frame': 'base_link'}; st = STYLE['sameh_open3d']; paper_style()
nf = json.loads((D / 'run_info_full.json').read_text(encoding='utf-8'))['parameters']['n_frames_per_fragment']
a = read_table(D / 'trajectory_full.tum'); t = a[:, 0] - a[0, 0]; step = np.linalg.norm(np.diff(a[:, 1:4], axis=0), axis=1)
q = Rotation.from_quat(a[:, 4:8]); rot = np.degrees((q[:-1].inv() * q[1:]).magnitude()); i = np.arange(1, len(a)); b = i % nf == 0
J = {'n_frames_per_fragment': nf, 'boundaries': int(b.sum()), 'step_median_inside_m': float(np.median(step[~b])), 'step_max_inside_m': float(step[~b].max()), 'step_median_boundary_m': float(np.median(step[b])),
     'step_max_boundary_m': float(step[b].max()), 't_max_boundary_s': float(t[1:][b][step[b].argmax()]), 'rot_median_inside_deg': float(np.median(rot[~b])), 'rot_max_boundary_deg': float(rot[b].max()),
     'boundaries_above_max_inside': int((step[b] > step[~b].max()).sum()), 'step_boundary_m': step[b].round(4).tolist()}
(D / 'fragment_jumps.json').write_text(json.dumps(J, indent=2)); print(json.dumps(J, indent=2))
fig, ax = plt.subplots(figsize=(COL, 1.9)); ax.plot(t[1:][~b], 100 * step[~b], color='0.55', lw=.6, label=tx('innerhalb eines Fragments', 'within a fragment'))
ax.plot(t[1:][b], 100 * step[b], ls='', marker='s', ms=4, mfc='white', color=st['color'], label=tx('Fragmentgrenze', 'fragment boundary'))
ax.set_xlabel(tx('Zeit $t$ in s', 'Time $t$ (s)')); ax.set_ylabel(tx('Schritt je Bild in cm', 'Step per image (cm)')); ax.set_ylim(0); ax.legend(loc='lower center', bbox_to_anchor=(.5, 1), ncol=2, borderpad=.3, columnspacing=1); de(ax); save(fig, 'open3d_fragmentspruenge')
if TARGET == 'folien' and (D / 'pointcloud.ply').exists():
    import cv2
    T = method_transform('sameh_open3d', meta); from PIL import Image  # noqa: F401
    with open(D / 'pointcloud.ply', 'rb') as f:
        while f.readline().strip() != b'end_header': pass
        v = np.fromfile(f, np.dtype([('x', '<f8'), ('y', '<f8'), ('z', '<f8'), ('r', 'u1'), ('g', 'u1'), ('b', 'u1')]))
    P = apply(T, np.c_[v['x'], v['y'], v['z']]); C = np.c_[v['r'], v['g'], v['b']]; k = (P[:, 2] > -.3) & (P[:, 2] < 2.2); P, C = P[k], C[k]
    r = .02; lo = np.array([17.8, 15.4]); W, H = 870, 445; ij = ((P[:, :2] - lo) / r).astype(int); ok = (ij >= 0).all(1) & (ij[:, 0] < W) & (ij[:, 1] < H); o = np.argsort(P[ok, 2])
    img = np.full((H, W, 3), 255, np.uint8); img[ij[ok][o, 1], ij[ok][o, 0]] = C[ok][o]
    _, s = run_one(D / 'trajectory_full.tum', meta, load_gt(), 'full'); g, e = s['gt'].positions_xyz, s['est'].positions_xyz
    fig, ax = plt.subplots(figsize=(TEXT, 4)); ax.imshow(img, origin='lower', extent=[lo[0], lo[0] + W * r, lo[1], lo[1] + H * r], interpolation='nearest'); ax.grid(False)
    ax.plot(g[:, 0], g[:, 1], color='#00a0ff', lw=1.6, label='Ground Truth'); ax.plot(e[:, 0], e[:, 1], color='#ff5a00', lw=1.6, ls='--', label='Open3D'); ax.legend(loc='upper center', ncol=2)
    ax.set_xlabel('$x$ in m'); ax.set_ylabel('$y$ in m'); de(ax); save(fig, 'open3d_punktwolke')
