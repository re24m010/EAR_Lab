#!/usr/bin/env python3
"""Kartenabbildungen: Uebersicht aller Verfahren + Referenz (gleicher Ausschnitt) und je Verfahren eine Einzelkarte.

  python eval/plot_maps.py     -> figures/karten.pdf/.png, figures/karte_<verfahren>.pdf/.png
"""
from cloud_to_grid import *   # noqa: F403
from eval_trajectories import SEQ_T0, SEQ_T1, run_one
from matplotlib.colors import ListedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import Patch


HANDLES = [Patch(fc='black', ec='black', label=tx('belegt', 'occupied')), Patch(fc='white', ec='0.4', label=tx('Boden gesehen (frei)', 'floor observed (free)')), Patch(fc='#d9d9d9', ec='0.4', label=tx('unbekannt', 'unknown')),
           Line2D([], [], color='#c1440e', lw=1, ls=(0, (4, 1.5)), label='Ground Truth'), Line2D([], [], color='#0b4f8a', lw=1.3, label=tx('geschätzte Trajektorie', 'estimated trajectory'))]


def overlay(ref, own, gtp, name):
    """einspaltige Paperabbildung: eigene Karte (schwarz) ueber der Referenz (hell), macht den Versatz direkt sichtbar"""
    lo, H, W = canvas(); img = np.zeros((H, W), int); img[ref[1] == 100] = 1; img[own[1] == 100] = 2
    lim = [(17.8, 35.2), (15.4, 24.3)]; fig, a = plt.subplots(figsize=(COL, 2.05))
    a.imshow(img, origin='lower', extent=(lo[0], lo[0] + W * RES, lo[1], lo[1] + H * RES), cmap=ListedColormap(['#ffffff', '#f0a35e', '#000000']), vmin=0, vmax=2, interpolation='nearest')
    a.plot(*gtp[:, :2].T, color='0.45', lw=1.0, ls=(0, (4, 1.5))); a.plot(*own[3][:, :2].T, color=STYLE[own[2]]['color'], lw=1.3)
    a.set_xlim(lim[0]); a.set_ylim(lim[1]); a.grid(False); a.set_aspect('equal'); a.set_xlabel(tx('$x$ in m', '$x$ (m)')); a.set_ylabel(tx('$y$ in m', '$y$ (m)')); de(a)
    save(fig, name)


def draw(ax, g, traj, lim, est=None, style=None):
    lo, H, W = canvas(); img = np.where(g == 100, 0, np.where(g == 0, 2, 1))
    ax.imshow(img, origin='lower', extent=(lo[0], lo[0] + W * RES, lo[1], lo[1] + H * RES), cmap=ListedColormap(['#000000', '#d9d9d9', '#ffffff']), vmin=0, vmax=2, interpolation='nearest')
    ax.plot(*traj[:, :2].T, color='#c1440e', lw=1.0, ls=(0, (4, 1.5)))
    if est is not None: ax.plot(*est[:, :2].T, color=style['color'], lw=1.3)
    ax.set_xlim(lim[0]); ax.set_ylim(lim[1]); ax.grid(False); ax.set_aspect('equal'); de(ax)


def main():
    print('== Kartenplots'); paper_style(); gt = load_gt(); gtp = crop_gt(gt, SEQ_T0, SEQ_T1).positions_xyz; lo, H, W = canvas()
    items = [(tx('Referenz (GT-Posen + Tiefe)', 'Reference (GT poses + depth)'), np.load(RESULTS / '_reference/raw/grid.npy'), None, None)]
    for n, meta in methods():
        if n in TABLE_ONLY: continue
        if (RESULTS / n / 'grid.npy').exists():
            _, s = run_one(RESULTS / n / 'trajectory_full.tum', meta, gt, 'full'); items.append((meta['label'], np.load(RESULTS / n / 'grid.npy'), n, s['est'].positions_xyz))
        elif n != 'odometrie': print(f'  [FEHLT] {meta["label"]}: keine Karte')
    m = np.load(RESULTS / '_reference/visible_mask.npy'); ij = np.argwhere(m); lim = [(lo[k] + ij[:, 1 - k].min() * RES - .2, lo[k] + ij[:, 1 - k].max() * RES + .2) for k in (0, 1)]
    c = 2; r = int(np.ceil(len(items) / c)); asp = (lim[1][1] - lim[1][0]) / (lim[0][1] - lim[0][0]); w = TEXT / c - .35
    fig, ax = plt.subplots(r, c, figsize=(TEXT, r * (w * asp + .34) + .3), sharex=True, sharey=True, squeeze=False)
    for i, a in enumerate(ax.flat):
        if i >= len(items):
            a.axis('off')
            if i == len(items): a.legend(handles=HANDLES, loc='center', frameon=False)
            continue
        t, g, n, e = items[i]; draw(a, g, gtp, lim, e, STYLE.get(n)); a.set_title(f'({chr(97 + i)}) {t}', pad=3)
        if i % c == 0: a.set_ylabel(tx('$y$ in m', '$y$ (m)'))
        if i >= len(items) - c: a.set_xlabel(tx('$x$ in m', '$x$ (m)')); a.tick_params(labelbottom=True)
    fig.tight_layout(pad=.3, h_pad=.5, w_pad=.6); save(fig, 'karten')
    for i in items[1:]: overlay(items[0], i, gtp, f'karte_overlay_{i[2]}')
    for t, g, n, e in items:
        fig, a = plt.subplots(figsize=(COL, COL * asp + .35)); draw(a, g, gtp, lim, e, STYLE.get(n)); a.set_xlabel(tx('$x$ in m', '$x$ (m)')); a.set_ylabel(tx('$y$ in m', '$y$ (m)')); save(fig, f'karte_{n or "referenz"}')


if __name__ == '__main__':
    main()
