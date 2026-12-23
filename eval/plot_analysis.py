#!/usr/bin/env python3
"""Abbildungen zur Ursachenanalyse: Tiefenfehler ueber der Entfernung und Parameterstudie.

  python eval/plot_analysis.py     -> figures/tiefenfehler.*, figures/parameterstudie.*
"""
from common import *   # noqa: F403
import pandas as pd
from eval_trajectories import num

NAMES = {'default': 'Standard', 'noglobal': 'ohne globale LC', 'noloop': 'ohne jede LC', 'feat500': '500 Merkmale', 'feat2000': '2000 Merkmale', 'maxdepth4': 'Merkmale $\\leq$ 4 m',
         'maxdepth3': 'Merkmale $\\leq$ 3 m', 'everyframe': 'jedes Bild ein Knoten', 'depthcorr': 'Tiefe korrigiert', 'noloop_depthcorr': 'Tiefe korr., ohne LC'}


def depth_figure():
    out = ROOT / 'analysis/output'; paper_style(); fig, ax = plt.subplots(figsize=(COL, 1.7)); a = None
    for seq, dx, st in (('cafe1-1', -.04, dict(color='#0b4f8a', marker='o', mfc='white')), ('cafe1-2', .04, dict(color='#e0701c', marker='s', mfc='#e0701c'))):
        f = out / f'depth_bias_{seq}.csv'
        if not f.exists(): print(f'  [FEHLT] {f.name}: python analysis/depth_bias.py --sequence {seq}'); continue
        d = pd.read_csv(f); z = (d.z_lo + d.z_hi) / 2 + dx; p = 100 * (d.B_wheel - 1)
        ax.errorbar(z, p, yerr=[100 * (d.B_wheel - d.B_wheel_lo), 100 * (d.B_wheel_hi - d.B_wheel)], ls='none', ms=4.5, mew=.9, lw=.9, capsize=2, label=seq, zorder=3, **st)
        if seq == 'cafe1-1': a = json.loads((out / f'depth_bias_{seq}.json').read_text())['a_wheel_per_m']
    if a is None: return
    z = np.linspace(1.4, 7, 100); ax.plot(z, 100 * (1 / (1 - a * z) - 1), color='black', ls='--', label=f'Modell, $a$ = {num(a, 4)} m$^{{-1}}$'); ax.axhline(0, color='0.3', lw=.8)
    ax.set_xlabel('gemessene Tiefe $z$ in m'); ax.set_ylabel('$z_\\mathrm{trian}/z - 1$ in %'); ax.set_xlim(1.3, 7.2); de(ax)
    h, l = ax.get_legend_handles_labels(); ax.legend(h, l, loc='upper left', labelspacing=.25, borderpad=.3, handletextpad=.5); ax.set_ylim(-2, 31); save(fig, 'tiefenfehler')


def study():
    f = SUMMARY / 'repeats.csv'
    if not f.exists(): return print('  [FEHLT] repeats.csv')
    r = pd.read_csv(f)
    q = r[r.sequence == 'cafe1-1'].set_index('config'); order = [c for c in NAMES if c in q.index][::-1]; paper_style(); fig, ax = plt.subplots(figsize=(COL, .24 * len(order) + .5))
    for i, c in enumerate(order):
        v, full = q.loc[c].ate2d_rmse_m_mean, q.loc[c].coverage_pct_mean > 99; col = '#0b4f8a' if full else '0.5'
        ax.plot([0, v], [i, i], color=col, lw=1.2, ls='-' if full else ':'); ax.plot(v, i, 'o', ms=5, color=col, mfc=col if full else 'white')
        ax.annotate(num(v) + ('' if full else f' (nur {num(q.loc[c].coverage_pct_mean, 0)} % der Fahrt)'), (v, i), xytext=(5, 0), textcoords='offset points', va='center')
    ax.set_yticks(range(len(order)), [NAMES[c] for c in order]); ax.set_xlim(0, .72); ax.set_ylim(-.6, len(order) - .4); ax.grid(False, axis='y'); ax.set_xlabel('ATE (RMSE) in m'); de(ax, 'x'); save(fig, 'parameterstudie')


if __name__ == '__main__':
    print('== Analyseplots'); depth_figure(); study()
