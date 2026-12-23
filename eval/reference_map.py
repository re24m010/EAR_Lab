#!/usr/bin/env python3
"""Referenzkarte aus Ground-Truth-Posen + Tiefenbildern (der Datensatz enthaelt keine GT-Karte).

  python eval/reference_map.py            erzeugt results/_reference/{raw,corr}/pointcloud.ply + grid.*

raw  = Originaltiefe,  corr = Tiefe mit korrigiertem Disparitaets-Offset (a aus Radodometrie, analysis/depth_bias.py).
Limitationen: (1) selbe Kamera wie die visuellen Verfahren -> gleiche Tiefenfehler und Verdeckungen, kein unabhaengiger
Sensor; (2) GT ist laserbasiert und rauscht lokal um einige cm -> auf 0,5 s geglaettet; (3) bewegte Personen bleiben als
Geisterpunkte; (4) nur bis 3 m Tiefe, also nur der von der Kamera gesehene Bereich.
"""
from concurrent.futures import ThreadPoolExecutor
import cv2
from scipy.signal import savgol_filter
from scipy.spatial import cKDTree
from cloud_to_grid import *   # noqa: F403
from data.openloris import K_color

A_CORR = json.loads((ROOT / 'slam/raffael_rtabmap/configs.json').read_text())['depthcorr']['disparity_offset_per_m']
STEP, MAX_RANGE = 10, 3.0


def gt_camera_poses(stamps, gt_frame='laser', seq='cafe1-1'):
    d = find_sequence(seq); g = read_table(d / 'groundtruth.txt')
    x, y, c = [np.interp(stamps, g[:, 0], savgol_filter(v, 21, 2)) for v in (g[:, 1], g[:, 2], np.unwrap(2 * np.arctan2(g[:, 6], g[:, 7])))]
    T = np.tile(np.eye(4), (len(x), 1, 1)); T[:, 0, 0] = T[:, 1, 1] = np.cos(c); T[:, 1, 0] = np.sin(c); T[:, 0, 1] = -np.sin(c); T[:, 0, 3] = x; T[:, 1, 3] = y
    if gt_frame == 'laser': T = T @ np.linalg.inv(se3_to_planar(T_BASE_LASER))
    return T @ T_base_color(d)


def frame_points(path, K, a=0.0, dec=2, zmax=MAX_RANGE):
    z = cv2.imread(str(path), -1)[::dec, ::dec] / 1000.0; v, u = np.mgrid[0:480:dec, 0:848:dec]; ok = (z > 0.3) & (z <= zmax)
    z, u, v = z[ok], u[ok], v[ok]; zc = z / (1 - a * z); return np.c_[(u - K[0, 2]) / K[0, 0] * zc, (v - K[1, 2]) / K[1, 1] * zc, zc]


def voxel(p, s=0.02):
    k = np.floor(p / s).astype(np.int64); k -= k.min(0); h = (k[:, 0] * (k[:, 1].max() + 1) + k[:, 1]) * (k[:, 2].max() + 1) + k[:, 2]
    return p[np.unique(h, return_index=True)[1]]


def build(a, gt_frame='laser', step=STEP):
    d = find_sequence(); K = K_color(d); idx = read_index(d / 'aligned_depth.txt')[::step]; T = gt_camera_poses(np.array([t for t, _ in idx]), gt_frame)
    with ThreadPoolExecutor(8) as ex:
        P = list(ex.map(lambda x: voxel(apply(x[1], frame_points(d / x[0][1], K, a))), zip(idx, T)))
    P = voxel(np.vstack(P)); return P[cKDTree(P).query_ball_point(P, 0.1, return_length=True, workers=8) > 5]


def write_ply(path, p):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'wb') as f:
        f.write(f'ply\nformat binary_little_endian 1.0\nelement vertex {len(p)}\nproperty float x\nproperty float y\nproperty float z\nend_header\n'.encode()); p.astype('<f4').tofile(f)


if __name__ == '__main__':
    print('== Referenzkarten aus GT-Posen + Tiefe')
    for n, a in (('raw', 0.0), ('corr', A_CORR)):
        P = build(a); out = RESULTS / '_reference' / n; write_ply(out / 'pointcloud.ply', P); g = rasterize(P)
        write_grid(g, out / 'grid', f'GT-Posen + Tiefe, a = {a} 1/m'); print(f'  {n}: {len(P)} Punkte, belegt {int((g == 100).sum())}')
