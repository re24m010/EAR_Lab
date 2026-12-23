#!/usr/bin/env python3
"""Bildmaterial fuer die Folien aus dem Datensatz: Szenenbilder, Blickpaar Hin-/Rueckweg, Animation der Fahrt (GIF + MP4).

  python slides/make_media.py     Ausgabe: slides/media/   (CC BY-ND 4.0: Quelle auf der Folie nennen)
"""
import os, sys
os.environ['FIG_TARGET'] = 'folien'      # deutsche Beschriftung
from pathlib import Path
import cv2
from PIL import Image
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'eval'))
from common import *   # noqa: F403
from eval_trajectories import SEQ_T0, SEQ_T1, run_one

OUT = ROOT / 'slides/media'; OUT.mkdir(parents=True, exist_ok=True); D = find_sequence(); IDX = read_index(D / 'color.txt'); T = np.array([t for t, _ in IDX])


def img(i, name=None):
    a = cv2.imread(str(D / IDX[i][1]))
    if name: cv2.imwrite(str(OUT / f'{name}.jpg'), a, [cv2.IMWRITE_JPEG_QUALITY, 88])
    return a


def pair():
    """Zeitpunkte auf Hin- und Rueckweg mit kleinstem Ortsabstand, mitten auf der Strecke"""
    g = crop_gt(load_gt(), SEQ_T0, SEQ_T1); p = flat(g); xy = p.positions_xyz[:, :2]; t = p.timestamps - SEQ_T0; yaw = np.array([np.arctan2(q[1, 0], q[0, 0]) for q in p.poses_se3])
    a, b = np.flatnonzero((t > 12) & (t < 20)), np.flatnonzero((t > 36) & (t < 48)); d = np.linalg.norm(xy[a][:, None] - xy[b][None], axis=2); i, j = np.unravel_index(d.argmin(), d.shape)
    ia, ib = (int(np.abs(T - p.timestamps[k]).argmin()) for k in (a[i], b[j])); dy = abs(np.degrees((yaw[a[i]] - yaw[b[j]] + np.pi) % (2 * np.pi) - np.pi))
    img(ia, 'hinweg'); img(ib, 'rueckweg'); r = dict(t_hin_s=round(float(t[a[i]]), 1), t_rueck_s=round(float(t[b[j]]), 1), abstand_m=round(float(d.min()), 2), blickwinkel_grad=round(float(dy)))
    (OUT / 'blickpaar.json').write_text(json.dumps(r, indent=2)); print('  Blickpaar:', r)


def animation(step=24, fps=10):
    paper_style(13); _, s = run_one(RESULTS / 'raffael_rtabmap/trajectory_full.tum', dict(frame='base_link'), load_gt(), 'full'); g, e = s['gt'].positions_xyz, s['est'].positions_xyz; te = s['t']; frames = []
    fig, ax = plt.subplots(figsize=(8.48, 3.2), dpi=100); ax.plot(g[:, 0], g[:, 1], color='0.75', lw=5, label='Ground Truth'); ln, = ax.plot([], [], color='#0b4f8a', lw=2, label='RTAB-Map'); dot, = ax.plot([], [], 'o', color='#e0701c', ms=9)
    ax.set_aspect('equal'); ax.set_xlabel('$x$ in m'); ax.set_ylabel('$y$ in m'); de(ax); ax.legend(loc='upper center', ncol=2); ax.set_ylim(17.8, 22.8); fig.tight_layout()
    for i in range(0, len(IDX), step):
        k = np.searchsorted(te, T[i], 'right'); ln.set_data(e[:k, 0], e[:k, 1]); dot.set_data(e[max(k - 1, 0):k, 0], e[max(k - 1, 0):k, 1]); fig.canvas.draw(); p = cv2.cvtColor(np.asarray(fig.canvas.buffer_rgba()), cv2.COLOR_RGBA2BGR)
        a = img(i); frames.append(np.vstack([a, cv2.resize(p, (a.shape[1], round(p.shape[0] * a.shape[1] / p.shape[1])))]))
    plt.close(fig); h, w = frames[0].shape[:2]; h -= h % 2; v = cv2.VideoWriter(str(OUT / 'fahrt_rtabmap.mp4'), cv2.VideoWriter_fourcc(*'mp4v'), fps, (w, h)); [v.write(f[:h]) for f in frames]; v.release()
    P = [Image.fromarray(cv2.cvtColor(cv2.resize(f, None, fx=.6, fy=.6, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB)).quantize(128) for f in frames]; P[0].save(OUT / 'fahrt_rtabmap.gif', save_all=True, append_images=P[1:], duration=1000 // fps, loop=0)
    print(f'  Animation: {len(frames)} Bilder, {step / 30 * fps:.0f}-fache Geschwindigkeit')


if __name__ == '__main__':
    print('== Folienmaterial'); img(300, 'szene_regale'); img(1000, 'szene_personen'); pair(); animation()
