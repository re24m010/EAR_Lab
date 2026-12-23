"""Gemeinsame Funktionen der Auswertungs-Toolbox (Laden, Bezugsrahmen, Ausrichtung, Metriken, Plotstil).

Bezugsrahmen
  * OpenLORIS deklariert die Ground Truth (GT) als base_link. Zwei unabhaengige Tests (analysis/gt_frame_check.py und
    Alis Kartenschaerfetest) zeigen, dass sie den LASER beschreibt. Verglichen wird deshalb der Punkt "laser":
    jede Schaetzung wird mit der bekannten Extrinsik von ihrem Rahmen (meta.json: frame) nach laser umgerechnet.
    Mit gt_frame="base_link" laesst sich die alte Annahme zum Vergleich rechnen.
  * Der Weltrahmen jeder Schaetzung ist beliebig. Er wird zuerst mit der Hochachse von base_link in der ersten Pose
    waagrecht gestellt (gilt fuer jede Weltkonvention) und danach in der Ebene mit Umeyama ohne Skalierung ausgerichtet.
"""
import json
import os
import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from evo.core import metrics, sync
from evo.core.geometry import umeyama_alignment
from evo.core.metrics import PoseRelation, StatisticsType, Unit
from evo.core.trajectory import PoseTrajectory3D
from scipy.spatial.transform import Rotation

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from data.openloris import find_sequence, read_index, read_table, T_base_color   # noqa: E402

RESULTS, FIGURES, SUMMARY = ROOT / 'results', ROOT / 'figures', ROOT / 'results/_summary'
MAX_DIFF = 0.02          # s, Zeitstempel-Assoziation (naechster Nachbar, wie TUM-Benchmark)
RPE_DT = 1.0             # s

# /tf_static der OpenLORIS-ROS-Bags (corridor1-3), ausgelesen von Ali; im PNG-Paket nicht enthalten
T_BASE_LASER = np.eye(4)
T_BASE_LASER[:3, :3] = Rotation.from_euler('xyz', [0.91, 2.10, 0.11], degrees=True).as_matrix()
T_BASE_LASER[:3, 3] = [0.1435, -0.0964, 0.9980]
LASER_HEIGHT = 0.998     # m ueber base_link-Ursprung (= Boden, siehe docs/ANNAHMEN.md)

# Ziel der Abbildungen: 'paper' = Englisch, ohne DROID-SLAM (nur Tabellenzeile) -> figures/
#                       'folien' = Deutsch, mit allen Verfahren -> figures/folien/     (Umgebungsvariable FIG_TARGET)
TARGET = os.environ.get('FIG_TARGET', 'paper')
TABLE_ONLY = {'raffael_droidslam'} if TARGET == 'paper' else set()


def tx(de_text, en_text): return en_text if TARGET == 'paper' else de_text


# Erwartete Verfahren in fester Reihenfolge -> feste Linienstile. Weitere Ordner werden automatisch angehaengt.
EXPECTED = {
    'raffael_rtabmap': dict(label='RTAB-Map', sensor='RGB-D'),
    'sameh_open3d': dict(label='Open3D', sensor='RGB-D'),
    'ali_mrpt_icp': dict(label='MRPT ICP', sensor='2D-LiDAR'),
    'stefan_rbpf': dict(label='RBPF', sensor='2D-LiDAR'),
    'raffael_rtabmap_corr': dict(label=tx('RTAB-Map, Tiefe korr.', 'RTAB-Map, depth corr.'), sensor='RGB-D', extra=True),
    'raffael_droidslam': dict(label='DROID-SLAM', sensor='RGB-D', extra=True),
    'odometrie': dict(label=tx('Radodometrie', 'Wheel odometry'), sensor='Encoder+IMU', extra=True),
}
STYLE = {
    'raffael_rtabmap': dict(color='#0b4f8a', ls='-', marker='o'),
    'sameh_open3d': dict(color='#e0701c', ls='--', marker='s'),
    'ali_mrpt_icp': dict(color='#1b9e6b', ls='-.', marker='^'),
    'stefan_rbpf': dict(color='#c2478f', ls=(0, (5, 1, 1, 1, 1, 1)), marker='D'),
    'raffael_rtabmap_corr': dict(color='#5aa0d6', ls=(0, (6, 2)), marker='P'),
    'raffael_droidslam': dict(color='#8c7a6b', ls=(0, (3, 1)), marker='v'),
    'odometrie': dict(color='#333333', ls=':', marker='x'),
}


def paper_style(size=10):
    """Serifenschrift wie IEEEtran (Times); Schriftgroesse = Fliesstext (10 pt), wenn die Breite nicht skaliert wird."""
    plt.rcParams.update({'font.family': 'serif', 'font.serif': ['Times New Roman', 'Nimbus Roman', 'DejaVu Serif'],
                         'mathtext.fontset': 'stix', 'font.size': size, 'axes.titlesize': size, 'axes.labelsize': size,
                         'xtick.labelsize': size, 'ytick.labelsize': size, 'legend.fontsize': size, 'figure.titlesize': size,
                         'savefig.dpi': 300, 'pdf.fonttype': 42, 'axes.linewidth': 0.6, 'grid.linewidth': 0.4,
                         'lines.linewidth': 1.2, 'axes.grid': True, 'grid.alpha': 0.35, 'legend.framealpha': 0.9,
                         'legend.edgecolor': '0.6', 'legend.handlelength': 2.4, 'axes.axisbelow': True})


def save(fig, name):
    out = FIGURES if TARGET == 'paper' else FIGURES / TARGET; out.mkdir(parents=True, exist_ok=True)
    for ext in ('pdf', 'png'):
        fig.savefig(out / f'{name}.{ext}', bbox_inches='tight', pad_inches=0.02)
    plt.close(fig)
    print(f'  Abbildung: {out.relative_to(ROOT).as_posix()}/{name}.pdf / .png')


def de(ax, axes='xy'):
    """Dezimalzeichen der Achsen: Punkt im englischen Paper, Komma auf den deutschen Folien"""
    from matplotlib.ticker import FuncFormatter
    f = FuncFormatter(lambda v, _: f'{v:g}'.replace('.', tx(',', '.')).replace('-', '\u2212'))
    for a in axes: getattr(ax, f'{a}axis').set_major_formatter(f)


COL, TEXT = 3.487, 7.16      # Spalten- und Textbreite von IEEEtran in Zoll


# ---------------------------------------------------------------- Laden
def methods(tag=None):
    """[(ordner, meta)] in fester Reihenfolge; fehlende Teammitglieder werden nur gemeldet."""
    names = list(EXPECTED) + sorted(p.name for p in RESULTS.iterdir() if p.is_dir() and p.name not in EXPECTED and p.name[0] != '_')
    out = []
    for n in names:
        d = RESULTS / n
        meta = dict(frame='base_link', **EXPECTED.get(n, dict(label=n, sensor='?')))
        if (d / 'meta.json').exists():
            meta.update(json.loads((d / 'meta.json').read_text(encoding='utf-8')))
        if n in EXPECTED: meta['label'] = EXPECTED[n]['label']      # Sprache wie FIG_TARGET
        if tag and not (d / f'trajectory_{tag}.tum').exists():
            if n != 'odometrie':
                print(f'  [FEHLT] {meta["label"]}: results/{n}/trajectory_{tag}.tum nicht vorhanden - wird uebersprungen.')
            continue
        out.append((n, meta))
    return out


def to_evo(a):
    return PoseTrajectory3D(positions_xyz=a[:, 1:4], orientations_quat_wxyz=a[:, [7, 4, 5, 6]], timestamps=a[:, 0])


def load_gt(sequence='cafe1-1'):
    return to_evo(read_table(find_sequence(sequence) / 'groundtruth.txt'))


def load_est(path, frame='base_link', target='laser', sequence='cafe1-1'):
    """TUM-Datei lesen, waagrecht stellen und vom Rahmen `frame` in den Rahmen `target` umrechnen."""
    a = read_table(path)
    a = a[np.argsort(a[:, 0])]; a = a[np.r_[True, np.diff(a[:, 0]) > 0]]
    T = np.tile(np.eye(4), (len(a), 1, 1)); T[:, :3, :3] = Rotation.from_quat(a[:, 4:8]).as_matrix(); T[:, :3, 3] = a[:, 1:4]
    planar = np.ptp(a[:, 3]) < 1e-6 and np.abs(a[:, 4:6]).max() < 1e-6
    ext = {'base_link': np.eye(4), 'laser': T_BASE_LASER, 'd400_color': T_base_color(find_sequence(sequence))}
    if planar:                                       # 2D-Posen: nur x, y, Gierwinkel der Extrinsik verwenden
        ext = {k: se3_to_planar(v) for k, v in ext.items()}
    B = T @ np.linalg.inv(ext[frame])                # Pose von base_link
    L = leveling(B[0]); B = L @ B
    X = B @ (ext[target] if planar else se3_to_planar(ext[target]))    # planarer Hebelarm: Laserhoehe/-neigung irrelevant
    q = Rotation.from_matrix(X[:, :3, :3]).as_quat()
    return to_evo(np.c_[a[:, 0], X[:, :3, 3], q]), L


def se3_to_planar(T):
    yaw = np.arctan2(T[1, 0], T[0, 0]); out = np.eye(4)
    out[:2, :2] = [[np.cos(yaw), -np.sin(yaw)], [np.sin(yaw), np.cos(yaw)]]; out[:2, 3] = T[:2, 3]
    return out


def leveling(T0):
    """Starre Transformation: Boden unter der ersten base_link-Pose -> z = 0, Hochachse -> z."""
    up = T0[:3, 2]; axis = np.cross(up, [0, 0, 1.0]); s = np.linalg.norm(axis); L = np.eye(4)
    if s > 1e-12:
        L[:3, :3] = Rotation.from_rotvec(axis / s * np.arctan2(s, up[2])).as_matrix()
    elif up[2] < 0:
        L[:3, :3] = np.diag([1, -1, -1.0])
    L[2, 3] = -(L[:3, :3] @ T0[:3, 3])[2]
    return L


# ---------------------------------------------------------------- Ausrichtung und Metriken
def flat(traj):
    """auf die xy-Ebene projizieren (x, y, Gierwinkel)"""
    R = np.array([p[:3, :3] for p in traj.poses_se3]); yaw = np.arctan2(R[:, 1, 0], R[:, 0, 0]); n = len(yaw)
    p = traj.positions_xyz.copy(); p[:, 2] = 0
    return PoseTrajectory3D(positions_xyz=p, orientations_quat_wxyz=np.c_[np.cos(yaw / 2), np.zeros((n, 2)), np.sin(yaw / 2)],
                            timestamps=traj.timestamps.copy())


def associate(gt, est, max_diff=MAX_DIFF):
    return sync.associate_trajectories(gt, est, max_diff=max_diff)


def align2d(gt, est):
    """SE(2)-Umeyama (ohne Skalierung); zusaetzlich Skalierung aus Sim(2) als Diagnosewert."""
    a, b = est.positions_xyz[:, :2].T, gt.positions_xyz[:, :2].T
    r, t, _ = umeyama_alignment(a, b, False); s = umeyama_alignment(a, b, True)[2]
    A = np.eye(4); A[:2, :2] = r; A[:2, 3] = t
    return A, float(s)


def transformed(traj, A):
    return PoseTrajectory3D(poses_se3=[A @ p for p in traj.poses_se3], timestamps=traj.timestamps.copy())


STATS = [('rmse', StatisticsType.rmse), ('mean', StatisticsType.mean), ('median', StatisticsType.median),
         ('std', StatisticsType.std), ('max', StatisticsType.max)]


def evaluate(gt_full, est_full, dt=RPE_DT):
    """Alle Trajektorienmetriken eines Laufs. Rueckgabe: (dict, dict mit Zeitreihen und Ausrichtung)"""
    gt, est = associate(gt_full, est_full); g2, e2 = flat(gt), flat(est)
    A, s = align2d(g2, e2); e2a = transformed(e2, A); m = {'poses': est_full.num_poses, 'poses_matched': est.num_poses}
    ape = metrics.APE(PoseRelation.translation_part); ape.process_data((g2, e2a))
    m.update({f'ate2d_{k}_m': ape.get_statistic(v) for k, v in STATS})
    q2 = umeyama_alignment(e2.positions_xyz[:, :2].T, g2.positions_xyz[:, :2].T, True)      # Diagnose: Rest-ATE ohne Skalenfehler
    m['ate2d_rmse_sim2_m'] = float(np.sqrt(((q2[2] * (q2[0] @ e2.positions_xyz[:, :2].T).T + q2[1] - g2.positions_xyz[:, :2]) ** 2).sum(1).mean()))
    if np.ptp(est.positions_xyz[:, 2]) > 1e-6:       # 3D nur fuer 6-DoF-Verfahren; Hoehe gegen die ebene GT
        r, t, _ = umeyama_alignment(est.positions_xyz.T, gt.positions_xyz.T, False)
        m['ate3d_rmse_m'] = float(np.sqrt((((r @ est.positions_xyz.T).T + t - gt.positions_xyz) ** 2).sum(1).mean()))
        m['z_drift_range_m'] = float(np.ptp(est.positions_xyz[:, 2]))
    # RPE ueber ein festes Zeitintervall (TUM: 1 s -> Drift pro Sekunde), alle Startpunkte
    tt = g2.timestamps; j = np.searchsorted(tt, tt + dt); ok = (j < len(tt)); ok[ok] &= np.abs(tt[j[ok]] - tt[ok] - dt) < 0.05
    i, j = np.flatnonzero(ok), j[ok]; P, Q = np.array(e2a.poses_se3), np.array(g2.poses_se3)
    E = np.linalg.inv(np.linalg.inv(Q[i]) @ Q[j]) @ (np.linalg.inv(P[i]) @ P[j])
    et, er = np.linalg.norm(E[:, :2, 3], axis=1), np.abs(np.degrees(np.arctan2(E[:, 1, 0], E[:, 0, 0])))
    m.update(rpe_pairs=len(i), rpe_t_rmse_m=float(np.sqrt((et ** 2).mean())), rpe_t_median_m=float(np.median(et)),
             rpe_r_rmse_deg=float(np.sqrt((er ** 2).mean())), rpe_r_median_deg=float(np.median(er)), scale_sim2=s)
    seq = gt_full.timestamps; k = np.clip(np.searchsorted(est_full.timestamps, seq), 1, est_full.num_poses - 1)
    gap = np.minimum(np.abs(est_full.timestamps[k] - seq), np.abs(est_full.timestamps[k - 1] - seq))
    m['coverage_pct'] = float(100 * (gap <= 0.1).mean())
    # Weglaenge auf 0,5-s-Raster: die mit 40 Hz verrauschte GT waere bei voller Rate um ~15 % zu lang
    m['path_est_m'], m['path_gt_m'] = path_length(e2), path_length(g2)
    return m, dict(t=est.timestamps, ape=np.asarray(ape.error), est=e2a, gt=g2, A=A)


def path_length(traj, step=0.5):
    t = np.arange(traj.timestamps[0], traj.timestamps[-1], step)
    p = np.c_[np.interp(t, traj.timestamps, traj.positions_xyz[:, 0]), np.interp(t, traj.timestamps, traj.positions_xyz[:, 1])]
    return float(np.linalg.norm(np.diff(p, axis=0), axis=1).sum())


def crop_gt(gt, t0, t1):
    k = (gt.timestamps >= t0 - 0.03) & (gt.timestamps <= t1 + 0.03); g = PoseTrajectory3D(poses_se3=[p for p, u in zip(gt.poses_se3, k) if u], timestamps=gt.timestamps[k])
    return g
