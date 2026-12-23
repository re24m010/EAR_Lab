#!/usr/bin/env python3
"""Diagnose: Woher kommt der Skalenfehler der visuellen SLAM-Verfahren?

Drei voneinander unabhaengige Tests, alle OHNE SLAM-Verfahren:
  A) Brennweite: Rotation aus der Essentiellen Matrix gegen integriertes D435i-Gyroskop.
  B) Triangulation: KLT-Merkmale ueber 20/35 Frames, Basislinie metrisch aus Radodometrie bzw. Ground Truth
     -> triangulierte Tiefe gegen gemessene Tiefe, je Entfernungsklasse.
  C) Tiefenaenderung: Aenderung der gemessenen Tiefe eines Merkmals gegen den gefahrenen Weg bei Geradeausfahrt
     (braucht weder Triangulation noch Brennweite).
  D) Bodenebene: fuer Bodenpunkte gilt 1/z_mess = (tan(theta) + phi)/H + a  (theta = Strahlneigung, H = Kamerahoehe).
     Offset a und Nickwinkelfehler phi stecken untrennbar im Achsenabschnitt (deshalb taugt der Boden NICHT zur Bestimmung
     von a), aber die Steigung trennt die Fehlerarten: reiner Skalenfehler s -> s/H, reiner Offset -> 1/H.
Modell fuer einen konstanten Disparitaets-Offset eines Stereosensors (z = f*b/d):  1/z_wahr = 1/z_mess - a.
a wird NUR aus Test B mit Radodometrie geschaetzt (keine Ground Truth) und spaeter auf cafe1-2 geprueft.

  python analysis/depth_bias.py --sequence cafe1-1
"""
import argparse, json, sys
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path
import cv2
import numpy as np
from scipy.optimize import minimize_scalar
from scipy.signal import savgol_filter
from scipy.spatial.transform import Rotation

ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from data.openloris import find_sequence, read_index, read_table, K_color, T_base_color, transform  # noqa: E402

BINS = [1.5, 2, 2.5, 3, 3.5, 4, 5, 6, 8]


class Seq:
    def __init__(s, name):
        s.dir = find_sequence(name); s.K = K_color(s.dir); s.Tbc = T_base_color(s.dir)
        s.rgb, s.dep = read_index(s.dir / 'color.txt'), read_index(s.dir / 'aligned_depth.txt')
        s.t = np.array([r[0] for r in s.rgb])
        td = np.array([r[0] for r in s.dep]); s.di = [int(np.argmin(abs(td - x))) for x in s.t]
        gt, od = read_table(s.dir / 'groundtruth.txt'), read_table(s.dir / 'odom.txt')
        s.T = {'gt': s.cam_poses(gt, 21), 'wheel': s.cam_poses(od, 0)}
        s.gyro = read_table(s.dir / 'd400_gyroscope.txt')
        s.Rcg = transform(s.dir, 'd400_color_optical_frame', 'd400_gyroscope')[:3, :3]

    def cam_poses(s, S, win):
        """planare base_link-Posen -> Kameraposen; GT (40 Hz, verrauscht) wird mit Savitzky-Golay (0,5 s) geglaettet."""
        v = [S[:, 1], S[:, 2], np.unwrap(2 * np.arctan2(S[:, 6], S[:, 7]))]
        if win: v = [savgol_filter(x, win, 2) for x in v]
        x, y, c = [np.interp(s.t, S[:, 0], q) for q in v]
        T = np.tile(np.eye(4), (len(x), 1, 1))
        T[:, 0, 0] = T[:, 1, 1] = np.cos(c); T[:, 1, 0] = np.sin(c); T[:, 0, 1] = -np.sin(c); T[:, 0, 3] = x; T[:, 1, 3] = y
        return T @ s.Tbc

    def gray(s, i): return cv2.imread(str(s.dir / s.rgb[i][1]), 0)
    def depth(s, i): return cv2.imread(str(s.dir / s.dep[s.di[i]][1]), -1) / 1000.0


def track(s, i, j, step):
    """KLT-Verfolgung i -> j ueber Zwischenbilder mit Vorwaerts-Rueckwaerts-Pruefung (< 0,7 px)."""
    prev = s.gray(i); p = cv2.goodFeaturesToTrack(prev, 1200, 0.005, 7); q = p; ok = np.ones(len(p), bool)
    kw = dict(winSize=(21, 21), maxLevel=4)
    for m in list(range(i + step, j, step)) + [j]:
        cur = s.gray(m)
        q2, a, _ = cv2.calcOpticalFlowPyrLK(prev, cur, q, None, **kw); b, c, _ = cv2.calcOpticalFlowPyrLK(cur, prev, q2, None, **kw)
        ok &= (a.ravel() == 1) & (c.ravel() == 1) & (np.linalg.norm(b - q, axis=2).ravel() < 0.7); q, prev = q2, cur
    return p[ok, 0], q[ok, 0]


def patch(z, x, y, r=3):
    w = z[max(y - r, 0):y + r + 1, max(x - r, 0):x + r + 1]
    return w if w.size == (2 * r + 1) ** 2 and w.min() > 0.3 else None


S = None
def init(name):
    global S; S = Seq(name); cv2.setNumThreads(1)


def test_a(i):
    j = i + 9
    if j >= len(S.t): return None
    m = (S.gyro[:, 0] >= S.t[i]) & (S.gyro[:, 0] < S.t[j]); w = S.gyro[m]; R = Rotation.identity()
    for k in range(len(w) - 1): R = R * Rotation.from_rotvec(S.Rcg @ w[k, 1:4] * (w[k + 1, 0] - w[k, 0]))
    g = np.degrees(R.magnitude())
    if g < 5: return None
    p, q = track(S, i, j, 3)
    if len(p) < 100: return None
    out = []
    for f in (0.9, 1.0, 1.1):
        K = S.K.copy(); K[0, 0] *= f; K[1, 1] *= f
        cv2.setRNGSeed(0); E, mk = cv2.findEssentialMat(p, q, K, cv2.RANSAC, 0.9999, 1.0)
        if E is None or E.shape != (3, 3): return None
        Re = cv2.recoverPose(E, p, q, K, mask=mk)[1]; out.append(np.degrees(np.linalg.norm(cv2.Rodrigues(Re)[0])) / g)
    return out


def test_b(a):
    i, k = a; j = i + k
    if j >= len(S.t): return []
    base = {n: np.linalg.inv(T[i]) @ T[j] for n, T in S.T.items()}; bl = {n: np.linalg.norm(M[:3, 3]) for n, M in base.items()}
    if bl['wheel'] < 0.3: return []
    p, q = track(S, i, j, 5)
    if len(p) < 60: return []
    cv2.setRNGSeed(0); E, m = cv2.findEssentialMat(p, q, S.K, cv2.RANSAC, 0.9999, 1.0)
    if E is None or E.shape != (3, 3): return []
    _, R, t, m = cv2.recoverPose(E, p, q, S.K, mask=m); m = m.ravel() > 0; p, q = p[m], q[m]
    if m.sum() < 50: return []
    d = np.linalg.inv(base['wheel'])[:3, 3]
    if np.degrees(np.arccos(np.clip(d @ t.ravel() / np.linalg.norm(d), -1, 1))) > 12: return []   # Bewegungsrichtung unplausibel
    X = cv2.triangulatePoints(S.K @ np.eye(3, 4), S.K @ np.c_[R, t], p.T.astype(float), q.T.astype(float)); X = (X[:3] / X[3]).T
    r1 = X / np.linalg.norm(X, axis=1, keepdims=True); X2 = X + (R.T @ t).T; r2 = X2 / np.linalg.norm(X2, axis=1, keepdims=True)
    par = np.degrees(np.arccos(np.clip((r1 * r2).sum(1), -1, 1))); z = S.depth(i); res = []
    for (x, y), P, pa in zip(p.round().astype(int), X, par):
        w = patch(z, x, y)
        if w is None or pa < 2.5 or P[2] <= 0 or np.ptp(w) > 0.12 * w.mean(): continue
        res.append((i, np.median(w), P[2] * bl['wheel'], P[2] * bl['gt']))
    return res


def test_c(a):
    i, k = a; j = i + k
    if j >= len(S.t): return []
    M = np.linalg.inv(S.T['wheel'][j]) @ S.T['wheel'][i]; d = np.linalg.norm(M[:3, 3])
    if d < 0.4 or np.degrees(Rotation.from_matrix(M[:3, :3]).magnitude()) > 4 or abs(M[2, 3]) / d < 0.97: return []
    p, q = track(S, i, j, 5); zi, zj = S.depth(i), S.depth(j); res = []
    for (x, y), (u, v) in zip(p.round().astype(int), q.round().astype(int)):
        wi, wj = patch(zi, x, y), patch(zj, u, v)
        if wi is None or wj is None or np.ptp(wi) > 0.08 * wi.mean() or np.ptp(wj) > 0.08 * wj.mean(): continue
        zm = np.median(wi); ray = np.array([(x - S.K[0, 2]) / S.K[0, 0], (y - S.K[1, 2]) / S.K[1, 1], 1.0])
        res.append((i, zm, zm - np.median(wj), zm - (M[:3, :3] @ (ray * zm))[2] - M[2, 3]))
    return res


def test_d(i):
    z = S.depth(i); v, u = np.mgrid[300:480:3, 0:848:8]; d = z[v, u]; ok = d > 0.3; u, v, d = u[ok], v[ok], d[ok]
    ray = np.c_[(u - S.K[0, 2]) / S.K[0, 0], (v - S.K[1, 2]) / S.K[1, 1], np.ones(len(d))] @ S.Tbc[:3, :3].T
    x, y = -ray[:, 2], 1 / d; k = (x > 0.12) & (np.abs(y * S.Tbc[2, 3] / x - 1) < 0.35)
    return np.c_[x[k], y[k]]


def floor_fit(x, y):
    """Modus der inversen Tiefe je Neigungsklasse (Boden ist die haeufigste Flaeche), dann robuste Gerade"""
    b = np.arange(0.14, 0.36, 0.01); X, Y = [], []
    for lo in b:
        m = (x >= lo) & (x < lo + .01)
        if m.sum() < 500: continue
        r = y[m] - x[m] / .916; h, e = np.histogram(r, np.arange(-.12, .121, .004)); c = e[h.argmax()] + .002
        X.append(np.mean(x[m])); Y.append(np.median(r[np.abs(r - c) < .02]) + np.mean(x[m]) / .916)
    k, c = np.polyfit(X, Y, 1); return float(k), float(c), len(X)


def boot(groups, ratio, sel, rng, n=300):
    """Median und 95-%-Bootstrap-Intervall; gezogen werden ganze Bildpaare, nicht einzelne (korrelierte) Punkte."""
    g, r = groups[sel], ratio[sel]; u = np.unique(g); parts = [r[g == x] for x in u]
    b = [np.median(np.concatenate([parts[k] for k in rng.integers(0, len(u), len(u))])) for _ in range(n)]
    return float(np.median(r)), *map(float, np.percentile(b, [2.5, 97.5])), int(len(u))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--sequence', default='cafe1-1'); ap.add_argument('--out', default=str(ROOT / 'analysis/output')); a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True); n = len(read_index(find_sequence(a.sequence) / 'color.txt'))
    with ProcessPoolExecutor(8, initializer=init, initargs=(a.sequence,)) as ex:
        A = np.array([x for x in ex.map(test_a, range(0, n - 10, 6), chunksize=8) if x])
        B = np.array([x for y in ex.map(test_b, [(i, k) for i in range(0, n - 40, 10) for k in (20, 35)], chunksize=4) for x in y])
        C = np.array([x for y in ex.map(test_c, [(i, k) for i in range(0, n - 45, 10) for k in (25, 40)], chunksize=4) for x in y])
        F = list(ex.map(test_d, range(0, n, 6), chunksize=8))
    rng = np.random.default_rng(0); res = {'sequence': a.sequence}
    k0, c0, nb = floor_fit(*np.vstack(F).T); bs = np.array([floor_fit(*np.vstack([F[q] for q in rng.integers(0, len(F), len(F))]).T)[:2] for _ in range(30)])
    res['D_floor'] = {'slope_times_H': round(k0 * 0.916, 4), 'slope_times_H_std': round(float(bs[:, 0].std() * 0.916), 4), 'intercept_per_m': round(c0, 4), 'intercept_std': round(float(bs[:, 1].std()), 4), 'bins': nb}
    res['A_rotation_ratio_visual_over_gyro'] = {f'f*{f}': round(float(np.median(A[:, k])), 4) for k, f in enumerate((0.9, 1.0, 1.1))}; res['A_n_pairs'] = len(A)
    fit = lambda zt: float(minimize_scalar(lambda x: np.median(np.abs(zt / (B[:, 1] / np.maximum(1 - x * B[:, 1], .2)) - 1)), bounds=(-.05, .1), method='bounded').x)
    res['a_wheel_per_m'], res['a_gt_per_m'] = fit(B[:, 2]), fit(B[:, 3])
    res['D_floor']['implied_pitch_error_deg_if_a_wheel'] = round(float(np.degrees((c0 - res['a_wheel_per_m']) * 0.916)), 2)
    res['disparity_offset_px'] = round(res['a_wheel_per_m'] * 422.14 * 0.050, 3)      # f_Tiefe = 422,14 px, Basislinie 50 mm (D435)
    rows = []
    for lo, hi in zip(BINS[:-1], BINS[1:]):
        m = (B[:, 1] >= lo) & (B[:, 1] < hi); mc = (C[:, 1] >= lo) & (C[:, 1] < hi)
        if m.sum() < 50: continue
        w, g = boot(B[:, 0], B[:, 2] / B[:, 1], m, rng), boot(B[:, 0], B[:, 3] / B[:, 1], m, rng)
        c = boot(C[:, 0], C[:, 2] / C[:, 3], mc, rng) if mc.sum() > 50 else (np.nan,) * 3 + (0,)
        rows.append([lo, hi, int(m.sum()), w[3], *w[:3], *g[:3], int(mc.sum()), c[3], *c[:3]])
    hdr = 'z_lo,z_hi,n_points_B,n_pairs_B,B_wheel,B_wheel_lo,B_wheel_hi,B_gt,B_gt_lo,B_gt_hi,n_points_C,n_pairs_C,C_ratio,C_lo,C_hi'
    np.savetxt(out / f'depth_bias_{a.sequence}.csv', np.array(rows), delimiter=',', header=hdr, comments='', fmt='%.4f')
    (out / f'depth_bias_{a.sequence}.json').write_text(json.dumps(res, indent=2)); print(json.dumps(res, indent=2)); print(hdr)
    for r in rows: print(' '.join(f'{x:8.3f}' for x in r))


if __name__ == '__main__':
    main()
