#!/usr/bin/env python3
"""CSV-Ergebnisse -> LaTeX. Jede Ergebniszahl im Paper kommt aus dieser Datei, keine wird von Hand getippt.

  python eval/paper_values.py    -> paper/generated/werte.tex (Makros), tab_main.tex, tab_detail.tex, tab_maps.tex, tab_study.tex
"""
import pandas as pd
from common import *   # noqa: F403
from eval_trajectories import num
from plot_analysis import NAMES

GEN = ROOT / 'paper/generated'; HEAD = '% automatisch erzeugt von eval/paper_values.py - nicht von Hand aendern\n'
read = lambda n: pd.read_csv(SUMMARY / n) if (SUMMARY / n).exists() else pd.DataFrame()


def write(name, lines): GEN.mkdir(parents=True, exist_ok=True); (GEN / name).write_text(HEAD + '\n'.join(lines) + '\n', encoding='utf-8'); print(f'  paper/generated/{name}')


def rows(have, n_cols, cells, skip=(), table_only=False):
    out = []
    for n, e in EXPECTED.items():
        if n in skip or (n in TABLE_ONLY and not table_only) or (e.get('extra') and n not in have): continue
        if e.get('extra') and r'\midrule' not in out: out.append(r'\midrule')
        if n in have: out.append(e['label'] + ' & ' + ' & '.join(cells(n)) + r' \\')
        else: out.append(rf'{e["label"]} & \multicolumn{{{n_cols}}}{{c}}{{\tbd{{INSERT RESULT: {n.split("_")[0].upper()}}}}} \\')
    return out


def main():
    print('== LaTeX-Tabellen und Werte'); F, S = (read(f'trajectories_{t}.csv').set_index('name') for t in ('full', '300')); M = read('maps.csv'); R = read('repeats.csv').set_index(['sequence', 'config'])
    M = M[M.reference == 'raw'].set_index('name') if len(M) else M
    g = lambda T, n, k, d=2: num(float(T.loc[n, k]), d) if n in T.index and k in T and pd.notna(T.loc[n, k]) else '--'

    def main_cells(n):
        full = [g(F, n, k, d) for k, d in (('ate2d_rmse_m', 2), ('ate2d_max_m', 2), ('rpe_t_rmse_m', 3), ('rpe_r_rmse_deg', 2), ('scale_sim2', 2), ('coverage_pct', 0), ('runtime_s', 0))]
        if n not in F.index and not EXPECTED[n].get('extra'): full = [rf'\multicolumn{{7}}{{c}}{{\tbd{{INSERT RESULT: {n.split("_")[0].upper()}}}}}']
        return [EXPECTED[n]['sensor'], *full, g(S, n, 'ate2d_rmse_m'), g(S, n, 'rpe_t_rmse_m', 3), g(M, n, 'f1'), g(M, n, 'chamfer_m')]
    write('tab_main.tex', rows(set(F.index) | set(S.index), 12, main_cells, table_only=True))
    write('tab_detail.tex', rows(set(F.index), 8, lambda n: [g(F, n, k, d) for k, d in (('ate2d_mean_m', 3), ('ate2d_median_m', 3), ('ate2d_std_m', 3), ('ate3d_rmse_m', 3), ('ate2d_rmse_sim2_m', 3), ('z_drift_range_m', 2), ('path_est_m', 1), ('ate2d_rmse_if_gt_is_base_link_m', 3))]))
    write('tab_maps.tex', rows(set(M.index), 7, lambda n: [g(M, n, k) for k in ('iou', 'precision', 'recall', 'f1', 'f1_chance', 'chamfer_m', 'f1_reg')], ('odometrie',)))
    out = []
    for seq in ('cafe1-1', 'cafe1-2'):
        if out: out.append(r'\midrule')
        for c in NAMES:
            if (seq, c) not in R.index: continue
            x = R.loc[(seq, c)]; out.append(' & '.join([seq, NAMES[c], str(int(x.runs)), num(x.ate2d_rmse_m_mean, 3), num(x.rpe_t_rmse_m_mean, 3), num(x.scale_sim2_mean, 3), num(x.coverage_pct_mean, 0)]) + r' \\')
    write('tab_study.tex', out)
    V = {}; A = {q: json.loads((ROOT / f'analysis/output/depth_bias_{q}.json').read_text()) for q in ('cafe1-1', 'cafe1-2')}; rv = json.loads((ROOT / 'analysis/output/revisit_check.json').read_text())
    info = json.loads((RESULTS / 'raffael_rtabmap/run_info_full.json').read_text()); sl = read('slab_sensitivity.csv')
    for tag, n in (('Rtab', 'raffael_rtabmap'), ('Corr', 'raffael_rtabmap_corr'), ('Droid', 'raffael_droidslam'), ('Rad', 'odometrie'), ('Open', 'sameh_open3d')):
        for T, suf in ((F, ''), (S, 'Kurz')):
            for k, key, d in (('Ate', 'ate2d_rmse_m', 2), ('AteMax', 'ate2d_max_m', 2), ('AteSim', 'ate2d_rmse_sim2_m', 2), ('AteBase', 'ate2d_rmse_if_gt_is_base_link_m', 2), ('Rpe', 'rpe_t_rmse_m', 3), ('RpeR', 'rpe_r_rmse_deg', 2), ('Skala', 'scale_sim2', 2), ('Weg', 'path_est_m', 1), ('Zdrift', 'z_drift_range_m', 2)):
                V[k + tag + suf] = g(T, n, key, d)
        for k, key in (('Fone', 'f1'), ('Prec', 'precision'), ('Rec', 'recall'), ('Iou', 'iou'), ('Cham', 'chamfer_m'), ('Zufall', 'f1_chance'), ('FoneReg', 'f1_reg')): V[k + tag] = g(M, n, key)
    for tag, c in (('Std', 'default'), ('NoLc', 'noloop'), ('NoGlob', 'noglobal'), ('Fuenf', 'feat500'), ('Zwei', 'feat2000'), ('Vier', 'maxdepth4'), ('Drei', 'maxdepth3'), ('Jedes', 'everyframe'), ('Korr', 'depthcorr')):
        for s2, seq in (('', 'cafe1-1'), ('B', 'cafe1-2')):
            if (seq, c) in R.index: x = R.loc[(seq, c)]; V[f'St{tag}{s2}'] = num(x.ate2d_rmse_m_mean); V[f'St{tag}{s2}Skala'] = num(x.scale_sim2_mean); V[f'St{tag}{s2}Abd'] = num(x.coverage_pct_mean, 0)
    V.update(WegGt=num(float(F.loc['raffael_rtabmap', 'path_gt_m']), 1), ProzRtab=num(100 * F.loc['raffael_rtabmap', 'ate2d_rmse_m'] / F.loc['raffael_rtabmap', 'path_gt_m'], 1),
             Zeit=num(info['wall_time_s'], 0), ZeitBild=num(info['time_per_frame_ms'], 0), Inlier=num(info['inliers_median'], 0), InlierMin=num(info['inliers_min'], 0), Knoten=str(info['nodes_keyframes']), Verluste=str(info['tracking_losses']),
             LoopGlobal=str(info['loop_closures_global']), LoopLokal=str(info['loop_closures_local_space']), OffA=num(A['cafe1-1']['a_wheel_per_m'], 4), OffB=num(A['cafe1-2']['a_wheel_per_m'], 4), OffGt=num(A['cafe1-1']['a_gt_per_m'], 3), OffPx=num(A['cafe1-1']['disparity_offset_px']),
             GyroA=num(A['cafe1-1']['A_rotation_ratio_visual_over_gyro']['f*1.0']), GyroB=num(A['cafe1-2']['A_rotation_ratio_visual_over_gyro']['f*1.0']),
             YawMin=num(rv['cafe1-1']['yaw_diff_min_deg'], 0), YawMed=num(rv['cafe1-1']['yaw_diff_median_deg'], 0))
    if len(sl): q = sl[sl['name'] == 'raffael_rtabmap']; V.update(SlabMin=num(q.f1.min()), SlabMax=num(q.f1.max()))
    d = pd.read_csv(ROOT / 'analysis/output/depth_bias_cafe1-1.csv'); V['BiasNah'] = num(100 * (d.B_wheel.iloc[0] - 1), 0); q = d[(d.z_lo >= 2.5) & (d.z_hi <= 6)]; V['BiasVon'], V['BiasBis'] = num(100 * (q.B_wheel.min() - 1), 0), num(100 * (q.B_wheel.max() - 1), 0)
    ef = ROOT / 'experiments/cafe1-1/everyframe/run1/run_info_full.json'
    if ef.exists():
        r = json.loads(ef.read_text(encoding='utf-8')); gap = [abs(a - b) for t, a, b in r['loop_links_type_t1_t2'] if t == 1]; V['JedesLc'] = str(r['loop_closures_global']); V['JedesGap'] = num(np.median(gap), 1)
    write('werte.tex', [rf'\newcommand{{\v{k}}}{{{v}}}' for k, v in V.items()])


if __name__ == '__main__':
    main()
