#!/usr/bin/env python3
"""Praesentation nur fuer den RTAB-Map-Teil: 9 Folien (ca. 3,5 min) und 7 Reservefolien, mit Sprechernotizen.

  python slides/make_media.py && python slides/build_rtabmap.py     -> slides/praesentation_rtabmap.pptx (wird ueberschrieben)

Alle Messwerte kommen aus results/_summary und analysis/output.
"""
import os, sys
import cv2
os.environ['FIG_TARGET'] = 'folien'
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'eval'))
from cloud_to_grid import *   # noqa: F403
import pandas as pd
from matplotlib.colors import ListedColormap
from PIL import Image
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt
from eval_trajectories import run_one

MED = ROOT / 'slides/media'; OUT = ROOT / 'slides/praesentation_rtabmap.pptx'
S = pd.read_csv(SUMMARY / 'trajectories_full.csv').set_index('name'); M = pd.read_csv(SUMMARY / 'maps.csv'); M = M[M.reference == 'raw'].set_index('name')
R = pd.read_csv(SUMMARY / 'repeats.csv').set_index(['sequence', 'config']); BP = json.loads((MED / 'blickpaar.json').read_text())
RI = json.loads((RESULTS / 'raffael_rtabmap/run_info_full.json').read_text(encoding='utf-8')); DB = json.loads((ROOT / 'analysis/output/depth_bias_cafe1-1.json').read_text()); RV = json.loads((ROOT / 'analysis/output/revisit_check.json').read_text())
n = lambda v, d=2: f'{v:.{d}f}'.replace('.', ','); RT, CO, OD = (S.loc[k] for k in ('raffael_rtabmap', 'raffael_rtabmap_corr', 'odometrie')); ste = lambda q, c: float(R.loc[(q, c), 'ate2d_rmse_m_mean'])
SHORT = 100 * (1 - 1 / RT.scale_sim2); A = DB['a_wheel_per_m']; YAW = RV['cafe1-1']['yaw_diff_min_deg']
HX = dict(INK='14323C', TEAL='0F7F86', ORANGE='C8560F', MUTE='5A6B70', PALE='E8F3F3', WHITE='FFFFFF', WARM='FBEFE6', LIGHT='BFE3E3'); INK, TEAL, ORANGE, MUTE, PALE, WHITE, WARM, LIGHT = (RGBColor.from_string(c) for c in HX.values())
prs = Presentation(); prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5); LAY = prs.slide_layouts[5]; COUNT = [0]
for sh in list(LAY.placeholders):
    if sh.placeholder_format.idx != 0: sh._element.getparent().remove(sh._element)
t = LAY.placeholders[0]; t.left, t.top, t.width, t.height = Inches(.6), Inches(.4), Inches(12.1), Inches(1.0)


# ---------------------------------------------------------------- Abbildungen in Folienschrift
def fig_style(): paper_style(15); plt.rcParams.update({'font.family': 'sans-serif', 'font.sans-serif': ['Calibri', 'Arial'], 'mathtext.fontset': 'stixsans', 'lines.linewidth': 2.4, 'axes.edgecolor': '#5A6B70', 'text.color': '#14323C', 'axes.labelcolor': '#14323C', 'xtick.color': '#14323C', 'ytick.color': '#14323C'})


def out(fig, name): fig.savefig(MED / f'{name}.png', dpi=220, bbox_inches='tight', pad_inches=.03); plt.close(fig)


def figures():
    fig_style(); gt = load_gt(); r = {k: run_one(RESULTS / k / 'trajectory_full.tum', dict(frame='base_link'), gt, 'full')[1] for k in ('raffael_rtabmap', 'raffael_rtabmap_corr')}; g = r['raffael_rtabmap']['gt'].positions_xyz
    fig, ax = plt.subplots(figsize=(7.6, 3.3)); ax.plot(*g[:, :2].T, color='#b9c4c7', lw=8, solid_capstyle='round'); p = r['raffael_rtabmap']['est'].positions_xyz; ax.plot(*p[:, :2].T, color='#C8560F'); ax.plot(*g[0, :2], 'o', ms=9, color='#14323C')
    ax.annotate('Start', g[0, :2], xytext=(-6, -24), textcoords='offset points'); ax.annotate('RTAB-Map', (25.9, 19.35), color='#C8560F', weight='bold'); ax.annotate('Ground Truth', (27.6, 17.72), color='#5A6B70', weight='bold')
    ax.set_aspect('equal'); ax.set_ylim(17.4, 22); ax.set_xlabel('x in m'); ax.set_ylabel('y in m'); de(ax); out(fig, 'rt_trajektorie')
    lo, H, W = canvas(); ref = np.load(RESULTS / '_reference/raw/grid.npy')
    for k, c in (('raffael_rtabmap', '#C8560F'), ('raffael_rtabmap_corr', '#0F7F86')):
        own = np.load(RESULTS / k / 'grid.npy'); img = np.zeros((H, W), int); img[ref == 100] = 1; img[own == 100] = 2; fig, ax = plt.subplots(figsize=(6, 3.2))
        ax.imshow(img, origin='lower', extent=(lo[0], lo[0] + W * RES, lo[1], lo[1] + H * RES), cmap=ListedColormap(['#ffffff', '#9fb4ba', '#14323C']), vmin=0, vmax=2, interpolation='nearest'); ax.plot(*r[k]['est'].positions_xyz[:, :2].T, color=c)
        ax.set_xlim(17.8, 35.2); ax.set_ylim(15.4, 24.3); ax.grid(False); ax.set_aspect('equal'); ax.set_xticks(range(18, 36, 4)); ax.set_xlabel('x in m'); ax.set_ylabel('y in m'); de(ax); out(fig, f'rt_karte_{k}')
    fig, ax = plt.subplots(figsize=(6.3, 4.1)); z = np.linspace(1.4, 6.2, 100); ax.plot(z, 100 * (1 / (1 - A * z) - 1), color='#0F7F86', ls='--', label='Modell: halbes Pixel Versatz')
    for seq, dx, st in (('cafe1-1', -.05, dict(color='#14323C', marker='o')), ('cafe1-2', .05, dict(color='#8297A0', marker='s'))):
        d = pd.read_csv(ROOT / f'analysis/output/depth_bias_{seq}.csv'); d = d[d.z_hi <= 6]; ax.errorbar((d.z_lo + d.z_hi) / 2 + dx, 100 * (d.B_wheel - 1), yerr=[100 * (d.B_wheel - d.B_wheel_lo), 100 * (d.B_wheel_hi - d.B_wheel)], ls='none', ms=8, lw=1.6, capsize=3, label={'cafe1-1': 'Messung 1. Fahrt', 'cafe1-2': 'Messung 2. Fahrt'}[seq], **st)
    ax.axhline(0, color='#5A6B70', lw=1); ax.set_xlabel('gemessene Tiefe in m'); ax.set_ylabel('wahre Tiefe ist größer um … %'); ax.set_ylim(-2, 24); de(ax); ax.legend(loc='upper left', frameon=False); out(fig, 'rt_tiefe')


def steps(i=600, gap=10):
    """Folie 3: vier echte Bilder zur Funktionsweise (Ecken und Zuordnung hier mit OpenCV nachgestellt, Karte = Ergebnis von RTAB-Map)"""
    D = find_sequence(); I = read_index(D / 'color.txt'); Z = read_index(D / 'aligned_depth.txt'); td = np.array([t for t, _ in Z]); x0 = 200; crop = lambda a: a[:, x0:]
    a, b = (cv2.imread(str(D / I[k][1])) for k in (i, i + gap)); g, h = (cv2.cvtColor(v, cv2.COLOR_BGR2GRAY) for v in (a, b)); orb = cv2.ORB_create(); f = lambda v: orb.compute(v, [cv2.KeyPoint(float(x), float(y), 31) for x, y in cv2.goodFeaturesToTrack(v, 1000, .001, 7)[:, 0]])
    (ka, da), (kb, db) = f(g), f(h); m = [q[0] for q in cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(da, db, k=2) if q[0].distance < .8 * q[1].distance]; P, Q = np.float32([ka[q.queryIdx].pt for q in m]), np.float32([kb[q.trainIdx].pt for q in m]); ok = cv2.findFundamentalMat(P, Q, cv2.FM_RANSAC, 1.5)[1].ravel() > 0; P, Q = P[ok], Q[ok]; num_all = len(P); keep = []
    for j in range(len(P)):                                  # nur jede Ecke mit Abstand zeigen, sonst verdecken die Marken das Bild
        if all(np.hypot(*(P[j] - P[q])) > 42 for q in keep): keep.append(j)
    P, Q = P[keep], Q[keep]
    O = (61, 138, 255); e = a.copy(); [cv2.circle(e, (int(x), int(y)), 9, O, 3, cv2.LINE_AA) for x, y in P]; cv2.imwrite(str(MED / 'schritt1.jpg'), crop(e), [cv2.IMWRITE_JPEG_QUALITY, 90])
    z = cv2.imread(str(D / Z[int(np.abs(td - I[i][0]).argmin())][1]), -1) / 1000.; c = cv2.applyColorMap((255 * (1 - np.clip(z / 6, 0, 1))).astype(np.uint8), cv2.COLORMAP_VIRIDIS); c[z == 0] = 0; cv2.imwrite(str(MED / 'schritt2.jpg'), crop(c), [cv2.IMWRITE_JPEG_QUALITY, 90])
    e = cv2.addWeighted(b, .75, np.zeros_like(b), 0, 0); [cv2.arrowedLine(e, tuple(int(v) for v in u), tuple(int(v) for v in w), O, 3, cv2.LINE_AA, 0, .35) for u, w in zip(P, Q)]; cv2.imwrite(str(MED / 'schritt3.jpg'), crop(e), [cv2.IMWRITE_JPEG_QUALITY, 90])
    with open(RESULTS / 'raffael_rtabmap/pointcloud.ply', 'rb') as fh:
        n0 = 0
        while (l := fh.readline().decode('ascii', 'ignore').strip()) != 'end_header': n0 = int(l.split()[2]) if l.startswith('element vertex') else n0
        d = np.fromfile(fh, np.dtype([(k, '<f4') for k in ('x', 'y', 'z', 'nx', 'ny', 'nz')] + [(k, 'u1') for k in 'rgb'] + [('c', '<f4')]), n0)
    X = apply(method_transform('raffael_rtabmap', dict(frame='base_link')), np.c_[d['x'], d['y'], d['z']].astype(float)); C = np.c_[d['b'], d['g'], d['r']]; k = X[:, 2] < 2.1; X, C = X[k], C[k]; W, H = 1296, 960; pi, ya = .60, -1.62; zc = np.array([np.cos(ya) * np.cos(pi), np.sin(ya) * np.cos(pi), np.sin(pi)]); xc = np.array([-np.sin(ya), np.cos(ya), 0]); yc = np.cross(zc, xc); v = X - (np.array([24.6, 21.3, .75]) + zc * 6.6); k = -(v @ zc) > .5; v, C = v[k], C[k]; w = -(v @ zc); u = W / 2 + 1100 * (v @ xc) / w; t = H / 2 - 1100 * (v @ yc) / w; o = np.argsort(-w); im = np.full((H, W, 3), (45, 37, 14), np.uint8)
    g_ = np.array([(q, l) for q in range(-2, 4) for l in range(-2, 4)]); a_, b_ = ((v[o].astype(int)[:, None] + g_[:, c]).ravel() for v, c in ((u, 0), (t, 1))); q = (a_ >= 0) & (a_ < W) & (b_ >= 0) & (b_ < H); im[b_[q], a_[q]] = np.repeat(C[o], len(g_), 0)[q]      # von hinten nach vorne
    cv2.imwrite(str(MED / 'schritt4.png'), cv2.resize(im, (864, 640), interpolation=cv2.INTER_AREA)); print(f'  Erklaerbilder: {num_all} zugeordnete Ecken, {len(P)} gezeigt')


def stereo():
    """Folie 7: Stereoprinzip. Oben Blick von oben, unten die beiden Kamerabilder"""
    fig_style(); fig, ax = plt.subplots(figsize=(6.6, 4.9)); ax.set_xlim(0, 13); ax.set_ylim(0, 9.6); ax.axis('off'); T, O, K_ = '#0F7F86', '#C8560F', '#14323C'; L, Rr = np.array([5., 4.5]), np.array([8., 4.5]); near, far = np.array([6.5, 6.2]), np.array([6.5, 9.0])
    for c, q in ((T, far), (O, near)):
        for e in (L, Rr): ax.plot(*zip(e, q), color=c, lw=2)
        ax.plot(*q, 'o', ms=15, color=c)
    for e, n_ in ((L, 'linke Kamera'), (Rr, 'rechte Kamera')): ax.add_patch(plt.Rectangle(e - [.55, .5], 1.1, .5, fc=K_)); ax.text(e[0] + (-.8 if n_[0] == 'l' else .8), 4.22, n_, ha='right' if n_[0] == 'l' else 'left', va='center')
    ax.text(7.15, 8.95, 'weit weg', color=T, weight='bold', va='center'); ax.text(5.2, 6.2, 'nah', color=O, weight='bold', va='center', ha='right'); ax.text(6.5, 3.55, '5 cm', ha='center', weight='bold')
    for x, n_, dn, df in ((.4, 'linkes Bild', 1.25, .4), (7.2, 'rechtes Bild', -1.25, -.4)):
        ax.add_patch(plt.Rectangle((x, .7), 5.4, 2.3, fc='#E8F3F3', ec=K_, lw=1.5)); m_ = x + 2.7; ax.plot([m_, m_], [.7, 3.0], color='#5A6B70', lw=1.2, ls=':'); ax.plot(m_ + df, 2.45, 'o', ms=13, color=T); ax.plot(m_ + dn, 1.3, 'o', ms=19, color=O); ax.text(m_, .1, n_, ha='center', va='center')
    out(fig, 'stereo')


def eq(name, tex, size=26, color='#14323C'):
    plt.rcParams['mathtext.fontset'] = 'stix'; f = plt.figure(figsize=(.1, .1)); f.text(0, 0, f'${tex}$', size=size, color=color); f.savefig(MED / f'eq_{name}.png', dpi=220, bbox_inches='tight', pad_inches=.04, transparent=True); plt.close(f)


# ---------------------------------------------------------------- Bausteine
def text(s, x, y, w, h, runs, size=18, color=INK, bold=False, align=None, anchor=None, fill=None, gap=6):
    b = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)) if fill is None else s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h)); f = b.text_frame; f.word_wrap = True
    if fill is not None: b.fill.solid(); b.fill.fore_color.rgb = fill; b.line.fill.background(); b.shadow.inherit = False; b.adjustments[0] = min(.5, .09 / min(w, h)); f.margin_left = f.margin_right = Inches(.2)
    else: f.margin_left = f.margin_right = 0
    f.vertical_anchor = anchor or (MSO_ANCHOR.MIDDLE if fill is not None else MSO_ANCHOR.TOP)
    for i, p in enumerate([runs] if isinstance(runs, str) else runs):
        q = f.paragraphs[0] if i == 0 else f.add_paragraph(); q.alignment = align or PP_ALIGN.LEFT; q.space_after = Pt(gap)
        for r in ([(p, {})] if isinstance(p, str) else p): u = q.add_run(); u.text = r[0]; o = r[1]; u.font.size = Pt(o.get('size', size)); u.font.bold = o.get('bold', bold); u.font.color.rgb = o.get('color', color)
    return b


def pic(s, path, x, y, w=None, h=None, alt=''):
    iw, ih = Image.open(path).size; k = min((w or 99) / iw, (h or 99) / ih); p = s.shapes.add_picture(str(path), Inches(x), Inches(y), Inches(iw * k), Inches(ih * k)); p._element.nvPicPr.cNvPr.set('descr', alt); return p


def slide(title, notes, backup=False):
    s = prs.slides.add_slide(LAY); p = s.shapes.title; p.text = title; f = p.text_frame; f.word_wrap = True; f.margin_left = 0; f.vertical_anchor = MSO_ANCHOR.MIDDLE; q = f.paragraphs[0]; q.alignment = PP_ALIGN.LEFT; q.font.size = Pt(32); q.font.bold = True; q.font.color.rgb = INK
    s.notes_slide.notes_text_frame.text = notes; COUNT[0] += 1
    if COUNT[0] > 1: text(s, 10.7, 6.98, 2.0, .3, ('Reserve  ' if backup else '') + str(COUNT[0]), 12, MUTE, align=PP_ALIGN.RIGHT)
    return s


def table(s, rows, x, y, widths, size=16, h=.6):
    T = s.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(sum(widths)), Inches(h * len(rows))).table
    for j, w in enumerate(widths): T.columns[j].width = Inches(w)
    for i, r in enumerate(rows):
        for j, v in enumerate(r):
            c = T.cell(i, j); c.text = v; c.vertical_anchor = MSO_ANCHOR.MIDDLE; c.fill.solid(); c.fill.fore_color.rgb = INK if i == 0 else (PALE if i % 2 else WHITE); f = c.text_frame.paragraphs[0].font; f.size = Pt(size); f.bold = i == 0 or j == 0; f.color.rgb = WHITE if i == 0 else INK


def big(s, x, y, value, label, color=TEAL, w=3.6): text(s, x, y, w, .9, value, 44, color, True); text(s, x, y + .85, w, .6, label, 16, MUTE)


def arrow(s, a, b, i=3, j=1, col=TEAL):
    c = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, 0, 0, 0, 0); c.begin_connect(a, i); c.end_connect(b, j); c.line.color.rgb = col; c.line.width = Pt(2.25); ln = c.line._get_or_add_ln(); ln.append(ln.makeelement(qn('a:tailEnd'), {'type': 'triangle'}))


def chart(s, kind, cats, series, x, y, w, h, colors, alt, size=16, legend=True, gap=60, points=None, top=None):
    d = CategoryChartData(number_format='0.00'); d.categories = cats
    for k, v in series: d.add_series(k, v)
    g = s.shapes.add_chart(kind, Inches(x), Inches(y), Inches(w), Inches(h), d); g._element.nvGraphicFramePr.cNvPr.set('descr', alt); c = g.chart; c.font.size = Pt(size); c.font.color.rgb = INK; c.has_title = False; c.has_legend = legend
    if legend: c.legend.position = XL_LEGEND_POSITION.TOP; c.legend.include_in_layout = False
    v = c.value_axis; v.visible = False; v.has_major_gridlines = False; v.minimum_scale = 0
    if top: v.maximum_scale = top
    c.category_axis.format.line.color.rgb = MUTE; c.category_axis.has_major_gridlines = False; p = c.plots[0]; p.gap_width = gap; p.overlap = -8 if len(series) > 1 else 0; p.has_data_labels = True; q = p.data_labels; q.number_format = '0.00" m"'; q.number_format_is_linked = False; q.position = XL_LABEL_POSITION.OUTSIDE_END; q.font.size = Pt(size); q.font.bold = True; q.font.color.rgb = INK
    for z, col in zip(p.series, colors): z.format.fill.solid(); z.format.fill.fore_color.rgb = col; z.invert_if_negative = False
    for i, col in (points or {}).items(): f = p.series[0].points[i].format.fill; f.solid(); f.fore_color.rgb = col
    return c


figures(); steps(); stereo()
eq('pnp', r'\mathbf{T}^{*}=\arg\min_{\mathbf{T}}\;\sum_i\,\rho\,(\,\Vert\mathbf{u}_i-\pi(\mathbf{T}\,\mathbf{X}_i)\Vert^2\,)'); eq('graph', r'\mathbf{x}^{*}=\arg\min_{\mathbf{x}}\;\sum_{(i,j)}\,\mathbf{e}_{ij}(\mathbf{x})^{T}\,\mathbf{\Omega}_{ij}\,\mathbf{e}_{ij}(\mathbf{x})')
eq('scale', r'\pi(\mathbf{R}\,\mathbf{X}+\mathbf{t})\;=\;\pi(k\,\mathbf{R}\,\mathbf{X}+k\,\mathbf{t})'); eq('disp', r'z=\dfrac{f\,B}{d}'); eq('offset', r'\dfrac{1}{z_{wahr}}\;=\;\dfrac{1}{z}\;-\;a'); eq('ate', r'\mathrm{ATE}=\sqrt{\dfrac{1}{n}\sum_i\Vert\mathbf{S}\,\mathbf{p}_i-\mathbf{g}_i\Vert^2}')

# 1 Titel ------------------------------------------------------------
s = slide('RTAB-Map: SLAM mit einer Tiefenkamera', '(8 s) Mein Teil ist RTAB-Map. Es nutzt nur eine Kamera mit Tiefenbild, keinen Laser.')
s.background.fill.solid(); s.background.fill.fore_color.rgb = INK; p = s.shapes.title; p.left, p.top, p.width, p.height = Inches(.6), Inches(1.6), Inches(5.6), Inches(2.4); p.text_frame.paragraphs[0].font.size = Pt(40); p.text_frame.paragraphs[0].font.color.rgb = WHITE
text(s, .6, 4.2, 5.4, .9, 'Verfahren, Ergebnis und Fehlerursache auf OpenLORIS cafe1-1', 20, LIGHT); text(s, .6, 5.5, 5.4, .9, ['Raffael Schinner', 'EAR Lab, FH Technikum Wien'], 16, WHITE)
pic(s, MED / 'hinweg.jpg', 6.7, 1.75, w=6.03, alt='Blick der Roboterkamera im Café: Bücherregale, Tische und sitzende Personen'); text(s, 6.7, 5.3, 6.0, .4, 'Bild: OpenLORIS-Scene (Shi et al., 2020)', 12, LIGHT)
# 2 Warum ------------------------------------------------------------
s = slide('Warum ich RTAB-Map gewählt habe', '(15 s) Ich habe RTAB-Map gewählt, weil es ein vollständiges SLAM ist und eine dichte Karte liefert. Es läuft ohne Grafikkarte und ohne ROS. Und ich kann einzelne Teile ausschalten und so herausfinden, woher ein Fehler kommt.\n\nNur falls gefragt: Es ist das Original von GitHub, Version 0.25.1, mit Standardwerten. Geändert sind nur das Einlesen des Datensatzes und der Windows-Build. ORB-SLAM3 kam nicht in Frage, weil es keine dichte Karte liefert.')
for i, (a, b) in enumerate([('Vollständiges SLAM', 'berechnet den Weg und baut gleichzeitig die Karte'), ('Dichte Karte', 'man erkennt Regale, Tische und Boden'), ('Läuft auf der CPU', 'keine Grafikkarte und kein ROS nötig'), ('Teile abschaltbar', 'so lässt sich die Ursache eines Fehlers finden')]):
    text(s, .6 + (i % 2) * 6.18, 1.75 + (i // 2) * 1.85, 5.95, 1.6, [[(a, dict(bold=True, size=24, color=TEAL))], [(b, dict(size=19))]], fill=PALE, gap=3)
text(s, .6, 5.75, 12.1, .6, 'Original RTAB-Map 0.25.1 von GitHub, Algorithmus unverändert, Standardwerte', 18, MUTE)
# 3 Funktionsweise ---------------------------------------------------
s = slide('So funktioniert RTAB-Map', '(38 s) RTAB-Map arbeitet in vier Schritten.\nErstens: Es sucht im Farbbild markante Ecken.\nZweitens: Das Tiefenbild sagt, wie weit jede Ecke entfernt ist.\nDrittens: Im nächsten Bild sucht es dieselben Ecken wieder. Aus ihrer Verschiebung berechnet es, wie sich die Kamera bewegt hat.\nViertens: Es setzt alle gemessenen Punkte an die richtige Stelle im Raum. Das ist die Karte.\nDazu kommt die Loop Closure: Erkennt es einen Ort wieder, korrigiert es den ganzen Weg.\n\nZum Bild: Die Ecken und Pfeile sind mit OpenCV nachgestellt, mit denselben Methoden (GFTT und ORB). Die Karte ist das echte Ergebnis.')
for i, (f, a, b) in enumerate([('schritt1.jpg', '1  Ecken finden', 'Farbbild: Was sehe ich?'), ('schritt2.jpg', '2  Entfernung holen', 'Tiefenbild: Wie weit weg ist es? Gelb = nah'), ('schritt3.jpg', '3  Bewegung berechnen', 'Wohin sind die Ecken im nächsten Bild gewandert?'), ('schritt4.png', '4  Karte bauen', 'Alle Punkte an ihre Stelle im Raum setzen')]):
    x = .6 + i * 3.09; pic(s, MED / f, x, 1.6, w=2.86, h=2.12, alt=f'{a}: {b}'); text(s, x, 3.85, 2.95, .45, a, 20, TEAL, True); text(s, x, 4.3, 2.86, 1.0, b, 17)
text(s, .6, 5.5, 12.13, 1.05, [[('Loop Closure: ', dict(bold=True, color=TEAL)), ('Erkennt RTAB-Map einen Ort wieder, korrigiert es damit den ganzen bisherigen Weg.', {})]], 20, fill=PALE)
text(s, .6, 6.98, 8, .3, 'Bilder: OpenLORIS-Scene (Shi et al., 2020), Ecken und Pfeile nachgestellt', 12, MUTE)
# 4 Ergebnis ---------------------------------------------------------
s = slide(f'Ergebnis: Die Form stimmt, aber der Weg ist {n(SHORT, 0)} % zu kurz', f'(20 s) Grau ist der wahre Weg, orange der von RTAB-Map. Alle 1708 Bilder wurden verfolgt.\nDie Form stimmt. Aber rechts dreht es zu früh um. Der Weg ist {n(SHORT, 0)} Prozent zu kurz, und der mittlere Fehler ist {n(100 * RT.ate2d_rmse_m, 0)} Zentimeter. Warum?\n\nHier kannst du den Visualizer zeigen (visualizer/rtabmap_visualizer.html, Tempo 4x, etwa 15 s).')
pic(s, MED / 'rt_trajektorie.png', .5, 1.85, w=7.9, h=4.6, alt='Draufsicht: geschätzte Bahn von RTAB-Map über der Ground Truth. RTAB-Map wendet rechts zu früh.')
big(s, 9.0, 1.65, '1708 von 1708', 'Bildern verfolgt, kein Abbruch', w=3.8); big(s, 9.0, 3.3, n(RT.ate2d_rmse_m) + ' m', f'mittlerer Fehler (ATE) auf {n(RT.path_gt_m, 1)} m Weg', ORANGE, w=3.9); big(s, 9.0, 4.95, n(SHORT, 0) + ' %', 'Weg zu kurz', ORANGE)
# 5 Loop Closure -----------------------------------------------------
s = slide('Loop Closure fand nichts zum Wiedererkennen', f'(24 s) Der Roboter fährt zum Start zurück, also würde man eine Loop Closure erwarten. Es gab aber keine.\nBeide Bilder sind fast am selben Ort aufgenommen. Am Rückweg schaut die Kamera aber in die andere Richtung. Das ist, als würde man eine Straße zurückgehen und nur nach vorne schauen: gleicher Ort, anderes Bild.\n\nNur falls gefragt: Eine Loop Closure hätte den Fehler vermutlich kaum behoben. Hin- und Rückweg sind beide zu kurz, das hebt sich am Ende fast auf. Getestet ist das nicht. Auf der ganzen Fahrt ist der Rückblick um mindestens {n(YAW, 0)} Grad gedreht.')
pic(s, MED / 'hinweg.jpg', .6, 1.6, w=5.95, alt='Blick am Hinweg'); pic(s, MED / 'rueckweg.jpg', 6.78, 1.6, w=5.95, alt='Blick am Rückweg vom selben Ort in die andere Richtung')
text(s, .6, 5.02, 5.9, .4, 'Hinweg', 18, TEAL, True); text(s, 6.78, 5.02, 5.95, .4, 'Rückweg, fast derselbe Ort', 18, TEAL, True)
text(s, .6, 5.6, 12.13, 1.1, [[('Der Blick ist um ', {}), (f'{BP["blickwinkel_grad"]}° ', dict(bold=True, color=ORANGE, size=28)), ('gedreht, die Kamera sieht aber nur ', {}), ('69° ', dict(bold=True, color=TEAL, size=28)), ('breit.', {})]], 20, fill=PALE)
text(s, .6, 6.98, 8, .3, 'Bilder: OpenLORIS-Scene (Shi et al., 2020)', 12, MUTE)
# 6 Spurensuche ------------------------------------------------------
s = slide('Spurensuche: Woher kommt der falsche Maßstab?', f'(24 s) Also habe ich die Verdächtigen geprüft.\nDie Ground Truth stimmt, denn die Räder messen fast denselben Weg. Andere Einstellungen ändern kaum etwas.\nBleibt die Tiefe. Das Farbbild allein sagt nicht, ob etwas klein und nah ist oder groß und weit weg. Nur das Tiefenbild gibt den Maßstab. Misst es zu kurz, wird auch der Weg zu kurz.')
for i, (a, b, c, col, f) in enumerate([('Ground Truth falsch?', f'Die Räder messen fast denselben Weg, nur {n(100 * (OD.scale_sim2 - 1), 0)} % Unterschied.', 'Nein', MUTE, PALE), ('Falsche Einstellungen?', f'500 oder 2000 Merkmale: Der Fehler bleibt bei {n(ste("cafe1-1", "feat500"))} und {n(ste("cafe1-1", "feat2000"))} m.', 'Kaum', MUTE, PALE), ('Falsche Tiefe?', 'Nur das Tiefenbild sagt RTAB-Map, wie groß und wie weit weg alles ist.', 'Verdächtig', ORANGE, WARM)]):
    y = 1.65 + i * 1.65; text(s, .6, y, 12.13, 1.45, '', fill=f); text(s, .9, y, 3.6, 1.45, a, 22, INK, True, anchor=MSO_ANCHOR.MIDDLE); text(s, 4.6, y, 5.6, 1.45, b, 19, anchor=MSO_ANCHOR.MIDDLE); text(s, 10.4, y, 2.1, 1.45, c, 24, col, True, align=PP_ALIGN.RIGHT, anchor=MSO_ANCHOR.MIDDLE)
# 7 Stereo -----------------------------------------------------------
FB = 422.14 * .05; d4 = FB / 4; z4 = 1 / (1 / 4 - A)
s = slide('Die Kamera misst Entfernungen wie zwei Augen', f'(24 s) Die Kamera misst Entfernungen wie unsere Augen. Schließt man abwechselnd ein Auge, springt ein Finger vor dem Gesicht hin und her. Nahes springt viel, Fernes wenig.\nDie Kamera misst diesen Sprung in Pixeln. Ist der Sprung nur ein halbes Pixel zu groß, sagt sie 4 Meter, obwohl es {n(z4)} Meter sind.\n\nNur falls gefragt: Entfernung = Brennweite mal Kameraabstand durch Verschiebung. Das halbe Pixel ist ein Modell, das gut zu den Messungen passt. Warum die Kamera das macht, wissen wir nicht sicher.')
pic(s, MED / 'stereo.png', .6, 1.6, w=6.7, h=5.0, alt='Zwei Kameras sehen einen nahen und einen fernen Punkt. Der nahe Punkt ist zwischen den Bildern stark verschoben, der ferne wenig.')
text(s, 7.75, 1.7, 4.98, 1.5, [[('Nah', dict(bold=True, color=ORANGE)), (': große Verschiebung', {})], [('Weit weg', dict(bold=True, color=TEAL)), (': kleine Verschiebung', {})]], 22, fill=PALE)
text(s, 7.75, 3.45, 4.98, .45, 'Was ein halbes Pixel ausmacht', 20, ORANGE, True)
table(s, [['', 'Verschiebung', 'Entfernung'], ['gemessen', n(d4) + ' Pixel', '4,00 m'], ['wahr', n(d4 - A * FB) + ' Pixel', n(z4) + ' m']], 7.75, 4.0, [1.5, 1.79, 1.69], 18, .6)
text(s, 7.75, 6.0, 4.98, .5, f'{n(100 * (z4 / 4 - 1), 0)} % Fehler bei 4 m Entfernung', 20, INK, True)
# 8 Beweis -----------------------------------------------------------
s = slide('Nachgemessen: Die Kamera misst wirklich zu kurz', f'(30 s) Das habe ich ohne SLAM nachgemessen: derselbe Punkt aus zwei Positionen, und die Räder sagen, wie weit sie auseinanderliegen.\nAb zweieinhalb Metern ist alles 10 bis 13 Prozent weiter weg, als die Kamera sagt.\nDie Gegenprobe: Ich korrigiere nur die Tiefenbilder und starte RTAB-Map noch einmal. Der Fehler sinkt von {n(100 * ste("cafe1-1", "default"), 0)} auf {n(100 * ste("cafe1-1", "depthcorr"), 0)} Zentimeter. Derselbe Wert hilft auch auf einer zweiten Fahrt.')
text(s, .6, 1.5, 6.2, .4, 'Test ohne SLAM', 20, TEAL, True); pic(s, MED / 'rt_tiefe.png', .5, 1.95, w=6.5, h=4.6, alt='Abweichung der Tiefe über der Entfernung: ab 2,5 m ist die wahre Tiefe 10 bis 13 Prozent größer')
text(s, 7.4, 1.5, 5.3, .4, 'Gegenprobe: Fehler von RTAB-Map', 20, TEAL, True)
chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, ['1. Fahrt', '2. Fahrt'], [('Originaltiefe', [ste('cafe1-1', 'default'), ste('cafe1-2', 'default')]), ('Tiefe korrigiert', [ste('cafe1-1', 'depthcorr'), ste('cafe1-2', 'depthcorr')])], 7.3, 1.95, 5.5, 3.7, (ORANGE, TEAL), 'Säulen: ATE vor und nach der Tiefenkorrektur auf zwei Fahrten')
text(s, 7.4, 5.8, 5.33, .85, 'Der Korrekturwert stammt nur aus der 1. Fahrt.', 18, fill=PALE)
# 9 Fazit ------------------------------------------------------------
s = slide('Fazit: robust, aber nur so genau wie die Tiefenkamera', f'(22 s) Mein Fazit: RTAB-Map ist robust, aber es glaubt der Kamera alles. Das ist wie ein falsch bedrucktes Maßband: Man misst sorgfältig, und trotzdem stimmt das Ergebnis nicht.\nDer größte Fehler lag in der Kamera, nicht in RTAB-Map. Als Nächstes würde ich die Räder mit einbauen, weil sie den Weg richtig messen.\nDamit gebe ich weiter an …')
for x, a, c, f, L in ((.6, 'Stärken', TEAL, PALE, ['kein Bild verloren, trotz Gegenlicht und Personen', 'dichte 3D-Karte', 'läuft ohne Grafikkarte', 'liefert jedes Mal fast dasselbe Ergebnis']), (6.78, 'Schwächen', ORANGE, WARM, ['übernimmt jeden Fehler der Tiefenkamera', 'Loop Closure braucht ein ähnliches Bild', f'{n(RI["wall_time_s"], 0)} s für 57 s Fahrt, knapp zu langsam', 'unter Windows aufwendig zu bauen'])):
    text(s, x, 1.65, 5.95, 3.1, [[(a, dict(bold=True, size=24, color=c))]] + L, 20, fill=f, anchor=MSO_ANCHOR.TOP, gap=9)
text(s, .6, 5.05, 12.13, 1.5, [[('Der größte Fehler lag in der Kamera, nicht in RTAB-Map.', dict(bold=True, size=24))], [('Nächster Schritt: ', dict(bold=True, color=LIGHT)), ('die Räder mit einbauen, denn sie messen den Weg richtig.', {})]], 20, WHITE, fill=INK)

# Reserve ============================================================
# 10 Karte ------------------------------------------------------------
s = slide('In der Karte stimmt die Form, aber Wände sind verschoben', f'Reserve für die Frage nach der Karte oder für den Vergleich mit den Kollegen.\nIn der Karte sieht man dasselbe wie in der Bahn. Dunkel ist RTAB-Map, hell die Referenz. Mit korrigierter Tiefe passen die Wände besser, der F1-Wert steigt von {n(M.loc["raffael_rtabmap", "f1"])} auf {n(M.loc["raffael_rtabmap_corr", "f1"])}. F1 sagt, wie gut die Wände mit der Referenz übereinstimmen: 1 wäre perfekt.', True)
for x, k, l, c in ((.6, 'raffael_rtabmap', 'Originaltiefe', ORANGE), (6.8, 'raffael_rtabmap_corr', 'Tiefe korrigiert', TEAL)):
    text(s, x, 1.55, 5.9, .4, l, 20, c, True); pic(s, MED / f'rt_karte_{k}.png', x - .05, 2.0, w=5.95, h=3.4, alt=f'Karte von RTAB-Map über der Referenz, {l}'); text(s, x, 5.35, 5.9, .8, [[('F1 ', dict(size=20, color=MUTE)), (n(M.loc[k, 'f1']), dict(size=36, bold=True, color=c))]])
text(s, .6, 6.3, 11.5, .4, f'Dunkel: RTAB-Map. Hell: Referenzkarte. Zufallsniveau F1 {n(M.loc["raffael_rtabmap", "f1_chance"])}. Schnitt in 1,0 m Höhe, 5-cm-Zellen.', 14, MUTE)
# 11 Mathematik -------------------------------------------------------
s = slide('Mathematik: Zwei Ausgleichsprobleme', 'Reserve für Fragen zur Theorie.\nOben: Gesucht ist die Pose T, bei der die 3D-Punkte X möglichst genau dort im Bild landen, wo man sie sieht (u). Pi ist die Projektion der Kamera, rho dämpft Ausreißer. RANSAC wirft vorher falsche Zuordnungen weg.\nUnten: e ist der Unterschied zwischen gemessener und geschätzter Bewegung, Omega das Vertrauen in die Messung. Ohne Loop Closure ist der Graph eine Kette, dann sind alle e gleich null.', True)
for y, a, q, b in ((1.6, 'Front-End: Pose aus Bildpunkten (PnP)', 'pnp', ['u: gesehener Bildpunkt,  X: 3D-Punkt aus der Tiefe', 'π: Projektion ins Bild,  ρ: dämpft Ausreißer']), (4.2, 'Back-End: Posengraph', 'graph', ['e: gemessene minus geschätzte Bewegung', 'Ω: Vertrauen in die Messung', 'Kette ohne Schleife: alle e sind 0'])):
    text(s, .6, y, 12.13, 2.4, [[(a, dict(bold=True, size=20, color=TEAL))]], fill=PALE, anchor=MSO_ANCHOR.TOP); pic(s, MED / f'eq_{q}.png', .85, y + .85, w=5.6, h=1.05, alt=f'Formel: {a}'); text(s, 7.0, y + .75, 5.5, 1.5, b, 17)
# 12 Tiefe -----------------------------------------------------------
s = slide('Warum RTAB-Map den Tiefenfehler nicht bemerkt', f'Reserve für Fragen zum Tiefenfehler.\nLinks: Sind alle Punkte und die Bewegung um denselben Faktor kleiner, entsteht genau dasselbe Bild. Darum passt für RTAB-Map alles zusammen, obwohl jeder Schritt zu kurz ist.\nRechts: Die Kamera misst wie zwei Augen. Tiefe ist Brennweite mal Kameraabstand durch Verschiebung d. Ein kleiner fester Fehler in d ergibt einen Fehler, der mit der Entfernung wächst. Hier reicht rund ein halbes Pixel.\nGrenze: Ab 3 Metern bleibt der gemessene Fehler flach. Das erklärt dieses einfache Modell nicht.', True)
text(s, .6, 1.6, 5.95, 3.1, [[('Gleiches Bild bei jedem Maßstab', dict(bold=True, size=20, color=TEAL))]], fill=PALE, anchor=MSO_ANCHOR.TOP); pic(s, MED / 'eq_scale.png', .85, 2.55, w=5.3, h=.6, alt='Projektion bleibt gleich, wenn Punkte und Bewegung mit k skaliert werden'); text(s, .85, 3.4, 5.5, 1.1, 'Sind Punkte und Bewegung um denselben Faktor k kleiner, ändert sich das Bild nicht.', 17)
text(s, 6.78, 1.6, 5.95, 3.1, [[('Kleiner Versatz, großer Tiefenfehler', dict(bold=True, size=20, color=TEAL))]], fill=PALE, anchor=MSO_ANCHOR.TOP); pic(s, MED / 'eq_disp.png', 7.05, 2.3, w=2.2, h=.95, alt='Tiefe gleich Brennweite mal Basislinie durch Disparität'); pic(s, MED / 'eq_offset.png', 9.4, 2.3, w=3.1, h=.95, alt='Eins durch wahre Tiefe gleich eins durch gemessene Tiefe minus a'); text(s, 7.03, 3.5, 5.5, 1.1, f'a = {n(A, 4)} pro Meter, das sind nur {n(DB["disparity_offset_px"])} Pixel Verschiebung.', 17)
z4 = 1 / (1 / 4 - A); text(s, .6, 5.05, 12.13, 1.4, [[('Beispiel: ', dict(bold=True, color=ORANGE)), (f'Gemessen 4,00 m, wahr {n(z4)} m, also {n(100 * (z4 / 4 - 1), 0)} % mehr. Bei 2 m sind es nur {n(100 * (1 / (1 - 2 * A) - 1), 0)} %.', {})]], 20, fill=WARM)
# 13 Ausschluss ------------------------------------------------------
s = slide('Andere Ursachen wurden einzeln ausgeschlossen', 'Reserve für die Frage: Woher weißt du, dass es die Kamera ist?\nIch habe jede andere Erklärung einzeln geprüft. Wichtig ist die letzte Zeile: Derselbe Korrekturwert funktioniert auf einer Fahrt, aus der er nicht stammt.', True)
table(s, [['Vermutung', 'Test', 'Ergebnis'], ['Ground Truth falsch skaliert', 'Vergleich mit Radodometrie', f'nein, Maßstab {n(OD.scale_sim2)}'], ['Loop Closure fehlt', 'ganz abgeschaltet', f'nein, ATE bleibt {n(ste("cafe1-1", "noloop"))} m'], ['Brennweite falsch', 'Drehung: Bild gegen Gyroskop', f'nein, Verhältnis {n(DB["A_rotation_ratio_visual_over_gyro"]["f*1.0"])}'], ['Zu wenige Merkmale', '500 statt 2000 Merkmale', f'kaum, {n(ste("cafe1-1", "feat500"))} gegen {n(ste("cafe1-1", "feat2000"))} m'], ['Tiefe zu kurz', 'Triangulation ohne SLAM', 'ja, 10–13 % ab 2,5 m'], ['Zufall auf dieser Fahrt', 'gleicher Wert auf cafe1-2', f'nein, {n(ste("cafe1-2", "default"))} → {n(ste("cafe1-2", "depthcorr"))} m']], .6, 1.65, [3.8, 4.3, 4.03], 18, .68)
# 14 Parameter -------------------------------------------------------
C = [('noloop', 'ohne Loop Closure'), ('default', 'Standardwerte'), ('feat500', '500 Merkmale'), ('feat2000', '2000 Merkmale'), ('everyframe', 'jedes Bild ein Knoten'), ('maxdepth4', 'Merkmale nur bis 4 m'), ('depthcorr', 'Tiefe korrigiert')]; C.sort(key=lambda c: -ste('cafe1-1', c[0]))
s = slide('Nur Änderungen an der Tiefe helfen deutlich', f'Reserve für Fragen zu den Parametern.\nMehr oder weniger Merkmale ändern wenig, Loop Closure gar nichts. Deutlich besser wird es nur, wenn man ferne Punkte weglässt oder die Tiefe korrigiert. Beides passt zur Erklärung mit der Kamera.\nNur bis 3 Meter geht nicht: Dann reißt das Tracking nach {n(R.loc[("cafe1-1", "maxdepth3"), "coverage_pct_mean"], 0)} Prozent der Fahrt ab.\nVorsicht bei der Zahl der Loop Closures: Macht man jedes Bild zum Knoten, meldet RTAB-Map 187 Stück. Sie verbinden aber nur Bilder, die höchstens 5 Sekunden auseinanderliegen.', True)
chart(s, XL_CHART_TYPE.BAR_CLUSTERED, [l for _, l in C][::-1], [('ATE', [ste('cafe1-1', c) for c, _ in C][::-1])], .5, 1.5, 7.9, 5.2, (MUTE,), 'Balken: ATE je Konfiguration auf cafe1-1', legend=False, gap=45, points={i: (TEAL if c in ('depthcorr', 'maxdepth4') else ORANGE if c == 'default' else MUTE) for i, (c, _) in enumerate(C[::-1])}, top=.75)
text(s, 8.8, 1.7, 3.93, 4.6, [[('ATE auf cafe1-1', dict(bold=True, size=20, color=TEAL))], 'Merkmalszahl: kaum Einfluss', 'Loop Closure: kein Einfluss', 'ferne Punkte weglassen oder Tiefe korrigieren: deutlich besser', [('Nur bis 3 m: ', dict(bold=True, color=ORANGE)), (f'Tracking reißt nach {n(R.loc[("cafe1-1", "maxdepth3"), "coverage_pct_mean"], 0)} % der Fahrt ab', {})]], 18, fill=PALE, gap=12)
# 15 Windows ---------------------------------------------------------
s = slide('RTAB-Map unter Windows: fünf Hürden gelöst', 'Reserve für Fragen zur Inbetriebnahme.\nRTAB-Map wird meist mit ROS unter Linux benutzt. Der interessanteste Fehler: Das Programm stürzte erst ganz am Ende beim Speichern ab, weil Windows einem Programm nur 1 MB Stack gibt, Linux 8 MB. Mit 64 MB läuft es.\nEbenfalls tückisch: Die Posen kommen gedreht aus dem Werkzeug. In der Form der Bahn sieht man das nicht, der RPE wird aber falsch.', True)
table(s, [['Problem', 'Ursache', 'Lösung'], ['Build bricht ab', 'Bibliotheken und Pfade nicht gefunden', 'zwei CMake-Dateien angepasst'], ['Datensatz unbekannt', 'Werkzeug kennt nur TUM und Bonn', 'Kameradaten von OpenLORIS ergänzt'], ['Absturz beim Speichern', '1 MB Stack, über 1000 Graphknoten', 'Stack auf 64 MB erhöht'], ['RPE unplausibel', 'Posen in gedrehter Konvention', 'Drehung exakt zurückgerechnet'], ['Verluste nicht sichtbar', 'verlorene Bilder fehlen in der Datenbank', 'Bilder ohne Pose gezählt']], .6, 1.7, [3.4, 4.6, 4.13], 18, .75)
# 16 Auswertung ------------------------------------------------------
s = slide('So wurde gemessen: gleiche Regeln für alle Verfahren', 'Reserve für Fragen zur Auswertung.\nDie Bahn wird nur verschoben und gedreht, nicht skaliert. Sonst würde man genau den Fehler verstecken, um den es hier geht.\nDie Ground Truth stammt aus LiDAR-SLAM, laut Datensatz-Paper auf etwa 3 cm genau. Unsere Tests zeigen, dass sie die Position des Lasers beschreibt. Deshalb rechnen wir alle Posen auf diesen Punkt um.\nGrenzen: eine kurze Fahrt, und die Referenzkarte nutzt dieselbe Kamera.', True)
table(s, [['Größe', 'Bedeutung', 'RTAB-Map', 'Tiefe korrigiert'], ['ATE', 'Fehler über den ganzen Weg', n(RT.ate2d_rmse_m) + ' m', n(CO.ate2d_rmse_m) + ' m'], ['RPE', 'Fehler je 1 s Fahrt', n(RT.rpe_t_rmse_m, 3) + ' m', n(CO.rpe_t_rmse_m, 3) + ' m'], ['Maßstab', 'über 1 heißt: Bahn zu kurz', n(RT.scale_sim2), n(CO.scale_sim2)], ['Karten-F1', 'Wände mit 10 cm Toleranz', n(M.loc['raffael_rtabmap', 'f1']), n(M.loc['raffael_rtabmap_corr', 'f1'])]], .6, 1.65, [2.0, 5.0, 2.5, 2.63], 18, .65)
pic(s, MED / 'eq_ate.png', .75, 5.3, w=4.6, h=1.1, alt='Formel der ATE'); text(s, 6.1, 5.2, 6.63, 1.35, ['S: Ausrichtung durch Verschieben und Drehen, ohne Skalieren', 'p: geschätzte Position,  g: Ground Truth'], 17, fill=PALE)

prs.core_properties.title = 'RTAB-Map auf OpenLORIS cafe1-1'; prs.core_properties.author = 'Raffael Schinner'; prs.save(OUT); print(f'{OUT.relative_to(ROOT).as_posix()}: {COUNT[0]} Folien')
