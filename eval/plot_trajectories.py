#!/usr/bin/env python3
"""Paperfertige Trajektorienplots: Draufsicht aller Verfahren + Ground Truth und Positionsfehler ueber der Zeit.

  python eval/plot_trajectories.py [--tags full 300]    -> figures/trajektorien_<tag>.pdf/.png, fehler_zeit_<tag>.pdf/.png
"""
from common import *   # noqa: F403
from eval_trajectories import SEQ_T0, run_one
import argparse


def plot(tag, gt):
    runs = []
    for n, meta in methods(tag):
        if n in TABLE_ONLY: continue
        _, s = run_one(RESULTS / n / f'trajectory_{tag}.tum', meta, gt, tag); runs.append((n, meta, s))
    if not runs: return print(f'  keine Trajektorien fuer "{tag}"')
    paper_style(); fig, ax = plt.subplots(figsize=(COL, 3.4))
    g = max((s['gt'] for *_, s in runs), key=lambda t: t.num_poses).positions_xyz
    ax.plot(g[:, 0], g[:, 1], color='black', lw=2.6, alpha=.30, solid_capstyle='round', label='Ground Truth', zorder=2)
    for n, meta, s in runs:
        p = s['est'].positions_xyz; st = STYLE.get(n, dict(color='#b00', ls='-', marker='*')); t = s['t'] - s['t'][0]
        step = 10 if tag == 'full' else 2; k = np.unique([np.abs(t - x).argmin() for x in np.arange(step / 2, t[-1], step)])
        ax.plot(p[:, 0], p[:, 1], color=st['color'], ls=st['ls'], marker=st['marker'], markevery=list(k), ms=4, mew=.8, mfc='white', label=meta['label'], zorder=3)
    ax.plot(*g[0, :2], 'o', ms=4.5, color='black', zorder=5); ax.annotate('Start', g[0, :2], xytext=(-4, -13), textcoords='offset points', zorder=5)
    ax.margins(.04, .12); ax.set_aspect('equal'); ax.set_xlabel(tx('$x$ in m', '$x$ (m)')); ax.set_ylabel(tx('$y$ in m', '$y$ (m)')); de(ax)
    ax.legend(loc='lower center', bbox_to_anchor=(.46, 1.0), ncol=2, columnspacing=.9, handletextpad=.4, borderpad=.3, labelspacing=.25, frameon=False)
    save(fig, f'trajektorien_{tag}')
    fig, ax = plt.subplots(figsize=(COL, 2.0))
    for n, meta, s in runs:
        st = STYLE.get(n, dict(color='#b00', ls='-', marker='*')); t = s['t'] - SEQ_T0; k = np.unique([np.abs(t - x).argmin() for x in np.linspace(t[0], t[-1], 9)[1:-1]])
        ax.plot(t, s['ape'], color=st['color'], ls=st['ls'], marker=st['marker'], markevery=list(k), ms=4, mew=.8, mfc='white', label=meta['label'])
    ax.set_xlabel(tx('Zeit $t$ in s', 'Time $t$ (s)')); ax.set_ylabel(tx('Positionsfehler in m', 'Position error (m)')); ax.set_ylim(0); ax.margins(x=.01); de(ax)
    ax.legend(loc='lower center', bbox_to_anchor=(.46, 1.0), ncol=2, columnspacing=.9, handletextpad=.4, borderpad=.3, labelspacing=.25, frameon=False)
    save(fig, f'fehler_zeit_{tag}')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('--tags', nargs='+', default=['full', '300'])
    a = ap.parse_args(); gt = load_gt(); print('== Trajektorienplots')
    for tag in a.tags: plot(tag, gt)
