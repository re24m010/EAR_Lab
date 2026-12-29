#!/usr/bin/env python3
"""3D-Wiedergabe des RTAB-Map-Laufs auf cafe1-1: Karte, Bahn und Kamerabild laufen synchron zur Fahrt.

  python visualizer/build_visualizer.py     -> visualizer/rtabmap_visualizer.html (eine Datei, per Doppelklick oeffnen, offline)
  python visualizer/build_visualizer.py --ohne-bilder     -> visualizer/rtabmap_visualizer_ohne_bilder.html (ohne Kamerabilder, fuer das Repo)

Gezeigt wird die ECHTE Ergebniskarte (results/<lauf>/pointcloud.ply). Jeder Punkt erscheint bei dem Bild, in dem ihn die
Kamera zum ersten Mal sieht: Er wird mit der geschaetzten Pose ins Tiefenbild projiziert und gilt als gesehen, wenn die
gemessene Tiefe dort passt. Das ist zulaessig, weil der Lauf keine Loop Closure hatte, Posen also nie nachtraeglich
verschoben wurden. Die Version mit Bildern enthaelt Bilder aus OpenLORIS-Scene (CC BY-ND 4.0) und gehoert nicht ins Repo.
"""
import base64, re, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import cv2
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'eval'))
from cloud_to_grid import *   # noqa: F403
from data.openloris import K_color
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent; NO_IMG = '--ohne-bilder' in sys.argv; OUT = HERE / ('rtabmap_visualizer_ohne_bilder.html' if NO_IMG else 'rtabmap_visualizer.html')
RUNS = [('raffael_rtabmap', 'Originaltiefe'), ('raffael_rtabmap_corr', 'Tiefe korrigiert')]
MAX_Z, TOL, IMG_STEP, BLOCK = 3.0, 0.04, 3, 61          # m (wie Kartenexport), m, jedes 3. Bild (10 Hz), Bilder je Block
SEQ = find_sequence(); K = K_color(SEQ); T_BC = T_base_color(SEQ)


def read_cloud(path):
    """xyz und rgb der von RTAB-Map exportierten Karte (PCL-Format)"""
    with open(path, 'rb') as f:
        n = 0
        while (l := f.readline().decode('ascii', 'ignore').strip()) != 'end_header':
            if l.startswith('element vertex'): n = int(l.split()[2])
        d = np.fromfile(f, np.dtype([(k, '<f4') for k in ('x', 'y', 'z', 'nx', 'ny', 'nz')] + [(k, 'u1') for k in 'rgb'] + [('c', '<f4')]), n)
    return np.c_[d['x'], d['y'], d['z']].astype(np.float32), np.c_[d['r'], d['g'], d['b']]


def first_seen(P, T_wc, depth_files, a):
    """Index des ersten Bildes, das jeden Punkt sieht (-1 = nie). Bloecke laufen parallel, je Block bricht ein Punkt beim ersten Treffer ab."""
    def block(i0):
        seen = np.full(len(P), -1, np.int32); todo = np.arange(len(P))
        for i in range(i0, min(i0 + BLOCK, len(T_wc))):
            R, t = T_wc[i][:3, :3].astype(np.float32), T_wc[i][:3, 3].astype(np.float32); q = (P[todo] - t) @ R; k = np.flatnonzero((q[:, 2] > .2) & (q[:, 2] <= MAX_Z + TOL)); q = q[k]
            u = np.rint(K[0, 0] * q[:, 0] / q[:, 2] + K[0, 2]).astype(int); v = np.rint(K[1, 1] * q[:, 1] / q[:, 2] + K[1, 2]).astype(int)
            z = cv2.imread(str(SEQ / depth_files[i]), cv2.IMREAD_UNCHANGED).astype(np.float32) / 1000; h, w = z.shape; ok = (u >= 0) & (u < w) & (v >= 0) & (v < h)
            k, q, m = k[ok], q[ok], z[v[ok], u[ok]]; m = m / np.maximum(1 - a * m, .2) if a else m; hit = k[(m > 0) & (np.abs(m - q[:, 2]) < TOL)]
            seen[todo[hit]] = i; todo = np.delete(todo, hit)
        return seen
    with ThreadPoolExecutor(8) as ex: B = list(ex.map(block, range(0, len(T_wc), BLOCK)))
    out = np.full(len(P), -1, np.int32)
    for s in B: k = (out < 0) & (s >= 0); out[k] = s[k]
    return out


def main():
    rgb = read_index(SEQ / 'color.txt'); dep = read_index(SEQ / 'aligned_depth.txt'); td = np.array([t for t, _ in dep]); T = np.array([t for t, _ in rgb]); files = [dep[int(np.abs(td - t).argmin())][1] for t in T]
    gt = load_gt(); lo = np.array([17.0, 14.5, -.6]); hi = np.array([36.0, 25.5, 3.4]); blobs, runs = [], []; off = 0

    def add(a):
        nonlocal off
        b = np.ascontiguousarray(a).tobytes(); b += b'\0' * (-len(b) % 4); blobs.append(b); off += len(b); return [off - len(b), int(np.size(a))]
    for name, label in RUNS:
        m, s = run_one(RESULTS / name / 'trajectory_full.tum', dict(frame='base_link'), gt, 'full'); M = s['A'] @ s['L']; raw = read_table(RESULTS / name / 'trajectory_full.tum'); assert len(raw) == len(T) and np.abs(raw[:, 0] - T).max() < 1e-3
        Tb = np.tile(np.eye(4), (len(raw), 1, 1)); Tb[:, :3, :3] = Rotation.from_quat(raw[:, 4:8]).as_matrix(); Tb[:, :3, 3] = raw[:, 1:4]; Twc = Tb @ T_BC
        info = json.loads((RESULTS / name / 'run_info_full.json').read_text(encoding='utf-8')); assert info['loop_closures_global'] + info['loop_closures_local_space'] + info['loop_closures_local_time'] == 0, 'Loop Closures: Posen aendern sich nachtraeglich'
        P, C = read_cloud(RESULTS / name / 'pointcloud.ply'); f = first_seen(P, Twc, files, info['disparity_offset_per_m']); ok = f >= 0; miss = 100 * (~ok).mean()
        f[~ok] = f[ok][cKDTree(P[ok]).query(P[~ok], workers=-1)[1]]      # Rest: Zeitpunkt des naechsten Nachbarn
        W = apply(M, P.astype(float)); inside = ((W >= lo) & (W <= hi)).all(1); print(f'  {name}: {len(P)} Punkte, {miss:.1f} % ohne direkten Treffer (Zeit vom Nachbarn), {100 * (~inside).mean():.2f} % ausserhalb der Box')
        W, C, f = W[inside], C[inside], f[inside]; o = np.argsort(f, kind='stable'); W, C, f = W[o], C[o], f[o]
        cam = M @ Twc; quat = Rotation.from_matrix(cam[:, :3, :3]).as_quat(); e = np.c_[[np.interp(T, s['t'], s['est'].positions_xyz[:, k]) for k in (0, 1)]].T; g = np.c_[[np.interp(T, s['t'], s['gt'].positions_xyz[:, k]) for k in (0, 1)]].T
        log = (RESULTS / name / 'slam_full.log').read_text(encoding='utf-8', errors='replace'); inl = np.zeros(len(T), np.float32)      # Konsolenlog endet kurz vor Schluss (Puffer), Rest bleibt 0 = unbekannt
        for i, q in re.findall(r'Iteration (\d+)/\d+: .*?quality=(\d+)/', log): inl[int(i) - 1] = int(q)
        runs.append(dict(name=name, label=label, ate=round(m['ate2d_rmse_m'], 3), pos=add(np.rint((W - lo) / (hi - lo) * 65535).astype(np.uint16)), col=add(C), cnt=add(np.searchsorted(f, np.arange(len(T)), 'right').astype(np.uint32)),
                         cam=add(np.c_[cam[:, :3, 3], quat].astype(np.float32)), est=add(e.astype(np.float32)), gt=add(g.astype(np.float32)), err=add(np.interp(T, s['t'], s['ape']).astype(np.float32)), inl=add(inl)))

    def jpg(i): return cv2.imencode('.jpg', cv2.resize(cv2.imread(str(SEQ / rgb[i][1])), (480, 272), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 72])[1].tobytes()
    with ThreadPoolExecutor(8) as ex: J = [] if NO_IMG else list(ex.map(jpg, range(0, len(T), IMG_STEP)))
    head = dict(frames=len(T), t=add((T - T[0]).astype(np.float32)), lo=lo.tolist(), hi=hi.tolist(), runs=runs, imgStep=IMG_STEP, imgLen=add(np.array([len(j) for j in J], np.uint32)), img=add(np.frombuffer(b''.join(J), np.uint8)),
                K=[float(K[0, 0]), float(K[1, 1]), float(K[0, 2]), float(K[1, 2])], slice=[LASER_HEIGHT, .10, 2, .25], canvas=[float(canvas()[0][0]), float(canvas()[0][1]), canvas()[2], canvas()[1], RES])
    html = (HERE / 'template.html').read_text(encoding='utf-8').replace('/*HEAD*/', json.dumps(head)).replace('/*DATA*/', base64.b64encode(b''.join(blobs)).decode()); OUT.write_text(html, encoding='utf-8', newline='\n')
    print(f'  -> {OUT.relative_to(ROOT).as_posix()} ({OUT.stat().st_size / 1e6:.1f} MB)')


if __name__ == '__main__':
    print('== Visualizer'); main()
