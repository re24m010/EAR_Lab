#!/usr/bin/env python3
"""Praesentation (8-10 min, 10 Folien) mit Sprechernotizen erzeugen. Zahlen kommen aus results/_summary.

  python slides/make_media.py && python slides/build_slides.py     -> slides/praesentation.pptx, slides/gliederung.md
"""
import json
from pathlib import Path
import pandas as pd
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]; FIG, MED = ROOT / 'figures/folien', ROOT / 'slides/media'
S = pd.read_csv(ROOT / 'results/_summary/trajectories_full.csv').set_index('name'); M = pd.read_csv(ROOT / 'results/_summary/maps.csv'); M = M[M.reference == 'raw'].set_index('name')
R = pd.read_csv(ROOT / 'results/_summary/repeats.csv').set_index(['sequence', 'config']); BP = json.loads((MED / 'blickpaar.json').read_text())
_e = json.loads((ROOT / 'experiments/cafe1-1/everyframe/run1/run_info_full.json').read_text(encoding='utf-8')); EF = (_e['loop_closures_global'], float(pd.Series([abs(a - b) for t, a, b in _e['loop_links_type_t1_t2'] if t == 1]).median()))
n = lambda v, d=2: f'{v:.{d}f}'.replace('.', ','); ate = lambda k: n(S.loc[k, 'ate2d_rmse_m']); ste = lambda q, c: n(R.loc[(q, c), 'ate2d_rmse_m_mean'])
INK, TEAL, ORANGE, MUTE, PALE, WHITE = (RGBColor.from_string(c) for c in ('14323C', '0F7F86', 'C8560F', '5A6B70', 'E8F3F3', 'FFFFFF'))
prs = Presentation(); prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5); LAY = prs.slide_layouts[5]; OUTLINE = []
for sh in list(LAY.placeholders) + list(prs.slide_layouts[6].placeholders):
    if sh.placeholder_format.type is not None and sh.placeholder_format.idx != 0: sh._element.getparent().remove(sh._element)
t = LAY.placeholders[0]; t.left, t.top, t.width, t.height = Inches(.6), Inches(.4), Inches(12.1), Inches(1.0)


def text(s, x, y, w, h, runs, size=18, color=INK, bold=False, align=None, anchor=None, fill=None, gap=6):
    """runs: Text oder Liste von Absaetzen; Absatz = Text oder [(Text, {bold, color, size})]"""
    b = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)) if fill is None else s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    f = b.text_frame; f.word_wrap = True
    if fill is not None: b.fill.solid(); b.fill.fore_color.rgb = fill; b.line.fill.background(); b.shadow.inherit = False; b.adjustments[0] = min(.5, .09 / min(w, h)); f.margin_left = f.margin_right = Inches(.18)
    else: f.margin_left = f.margin_right = 0
    f.vertical_anchor = anchor or (MSO_ANCHOR.MIDDLE if fill is not None else MSO_ANCHOR.TOP)
    for i, p in enumerate([runs] if isinstance(runs, str) else runs):
        q = f.paragraphs[0] if i == 0 else f.add_paragraph(); q.alignment = align or PP_ALIGN.LEFT; q.space_after = Pt(gap)
        for r in ([(p, {})] if isinstance(p, str) else p):
            u = q.add_run(); u.text = r[0]; o = r[1]; u.font.size = Pt(o.get('size', size)); u.font.bold = o.get('bold', bold); u.font.color.rgb = o.get('color', color)
    return b


def pic(s, path, x, y, w=None, h=None, alt=''):
    iw, ih = Image.open(path).size; k = min((w or 99) / iw, (h or 99) / ih); p = s.shapes.add_picture(str(path), Inches(x + ((w - iw * k) / 2 if w and h else 0)), Inches(y), Inches(iw * k), Inches(ih * k)); p._element.nvPicPr.cNvPr.set('descr', alt); return p


def slide(title, outline, figure, notes):
    s = prs.slides.add_slide(LAY); p = s.shapes.title; p.text = title; f = p.text_frame; f.word_wrap = True; f.margin_left = 0; f.vertical_anchor = MSO_ANCHOR.MIDDLE; q = f.paragraphs[0]; q.alignment = PP_ALIGN.LEFT; q.font.size = Pt(32); q.font.bold = True; q.font.color.rgb = INK
    s.notes_slide.notes_text_frame.text = notes; OUTLINE.append((title, outline, figure, notes)); k = len(OUTLINE)
    if k > 1: text(s, 12.2, 7.0, .6, .3, str(k), 12, MUTE, align=PP_ALIGN.RIGHT)
    return s


def table(s, rows, x, y, widths, size=15, h=.5):
    T = s.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(sum(widths)), Inches(h * len(rows))).table
    for j, w in enumerate(widths): T.columns[j].width = Inches(w)
    for i, r in enumerate(rows):
        for j, v in enumerate(r):
            c = T.cell(i, j); c.text = v; c.vertical_anchor = MSO_ANCHOR.MIDDLE; c.fill.solid(); c.fill.fore_color.rgb = INK if i == 0 else (PALE if i % 2 else WHITE); f = c.text_frame.paragraphs[0].font
            f.size = Pt(size); f.bold = i == 0 or j == 0; f.color.rgb = WHITE if i == 0 else (ORANGE if v.startswith('[') else INK)
    return T


def big(s, x, y, value, label, color=TEAL, w=2.6): text(s, x, y, w, .9, value, 44, color, True); text(s, x, y + .85, w, .7, label, 15, MUTE)


# 1 ------------------------------------------------------------------
s = slide('Visuelles und LiDAR-basiertes SLAM im Innenraum', 'Titel, Namen, Betreuer.', 'Szenenbild aus cafe1-1', 'Begrüßung, Namen, Aufteilung. (20 s)\nWir vergleichen vier SLAM-Verfahren auf derselben Fahrt durch ein Café. Zwei nutzen eine Tiefenkamera, zwei einen Laserscanner. Wir zeigen, wer wie genau ist, und vor allem warum.')
s.background.fill.solid(); s.background.fill.fore_color.rgb = INK; p = s.shapes.title; p.left, p.top, p.width, p.height = Inches(.6), Inches(1.5), Inches(5.6), Inches(2.6); p.text_frame.paragraphs[0].font.size = Pt(40); p.text_frame.paragraphs[0].font.color.rgb = WHITE
text(s, .6, 4.3, 5.4, .9, 'Vergleich von vier Verfahren auf OpenLORIS cafe1-1', 20, RGBColor.from_string('BFE3E3')); text(s, .6, 5.5, 5.4, 1.2, ['Raffael, Sameh, Ali, Stefan', 'EAR Lab, FH Technikum Wien. Betreuer: Simon Schwaiger'], 15, WHITE)
pic(s, MED / 'hinweg.jpg', 6.7, 1.75, w=6.1, alt='Café mit Bücherregalen und sitzenden Personen'); text(s, 6.7, 5.3, 6.1, .4, 'Bild: OpenLORIS-Scene (Shi et al., 2020)', 12, RGBColor.from_string('BFE3E3'))
# 2 ------------------------------------------------------------------
s = slide('Reicht eine Kamera, oder braucht der Roboter einen Laser?', 'Fragestellung: Wie genau sind die Verfahren? Woher kommen die Fehler? Datensatz in vier Zahlen.', 'Szenenbilder', 'Zwei Fragen: Wie genau sind vier Verfahren auf derselben Fahrt, und woher kommen die Fehler? (50 s)\nDie Sequenz ist knapp eine Minute lang: hin, wenden, zurück. Schwierig sind Gegenlicht, Bewegungsunschärfe beim Drehen und sitzende Personen.\nDie Ground Truth kommt aus LiDAR-SLAM und ist eben. Deshalb bewerten wir in 2D.')
pic(s, MED / 'szene_regale.jpg', .6, 1.7, w=3.85, alt='Fensterplatz mit Gegenlicht'); pic(s, MED / 'szene_personen.jpg', .6, 4.15, w=3.85, alt='Unscharfes Bild beim Drehen')
for (v, l), (x, y) in zip([('57 s', 'Fahrt: hin, wenden, zurück'), (n(S.path_gt_m.iloc[0], 1) + ' m', 'Weglänge'), ('1708', 'RGB-D-Bildpaare, 30 Hz'), ('4', 'Verfahren, zwei Sensorarten')], [(5.0, 1.65), (8.9, 1.65), (5.0, 3.5), (8.9, 3.5)]): big(s, x, y, v, l, w=3.7)
text(s, 5.0, 5.35, 7.7, 1.2, [[('Frage 1: ', dict(bold=True, color=TEAL)), ('Wie genau sind die Verfahren auf derselben Fahrt?', {})], [('Frage 2: ', dict(bold=True, color=TEAL)), ('Liegt der Fehler am Verfahren oder am Sensor?', {})]], 20, fill=PALE)
text(s, .6, 6.45, 4, .4, 'Bilder: OpenLORIS-Scene (Shi et al., 2020)', 12, MUTE)
# 3 ------------------------------------------------------------------
s = slide('Vier Verfahren decken zwei Sensoren und drei Prinzipien ab', 'Tabelle: Sensor, Front-End, Back-End, warum gewählt.', 'Tabelle', 'Je Verfahren ein Satz von der Person, die es umgesetzt hat. (60 s)\nRTAB-Map und Open3D nutzen Farbe und Tiefe. ICP und RBPF nutzen den 2D-Laser.\nWichtig für später: Nur ein Posengraph mit echter Loop Closure oder ein Partikelfilter kann alte Fehler nachträglich korrigieren.\nVerworfen: ORB-SLAM3, weil es keine dichte Karte liefert.')
table(s, [['Verfahren', 'Sensor', 'Bewegungsschätzung', 'Globale Korrektur', 'Umsetzung'], ['RTAB-Map', 'RGB-D', 'Merkmale + PnP/RANSAC', 'Loop Closure + Posengraph', 'Raffael'], ['Open3D', 'RGB-D', 'dichte RGB-D-Ausrichtung', 'Posengraph über Fragmente', 'Sameh'], ['MRPT ICP', '2D-LiDAR', 'Scan-Matching (ICP)', '[ALI ergänzen]', 'Ali'], ['RBPF', '2D-LiDAR', 'Partikel + Odometrie', 'Neugewichtung der Partikel', 'Stefan']], .6, 1.75, [1.9, 1.6, 3.3, 3.5, 1.8], 17, .72)
text(s, .6, 5.75, 12.1, .85, 'Zusätzlich gerechnet: DROID-SLAM (gelernt, gleiche Tiefe) und Radodometrie. Sie zeigen, ob ein Fehler am Verfahren oder am Sensor liegt.', 18, fill=PALE)
# 4 ------------------------------------------------------------------
s = slide('RTAB-Map: Front-End misst, Back-End gleicht aus', 'Pipeline: Merkmale, PnP, Posengraph, Loop Closure, Karte.', 'Ablaufdiagramm', 'Front-End: bis zu 1000 Ecken je Bild, ORB-Deskriptoren, Abgleich mit einer lokalen Merkmalskarte, Pose mit PnP und RANSAC. (60 s)\nDer entscheidende Punkt: Die 3D-Punkte kommen aus der gemessenen Tiefe. Ist die Tiefe zu kurz, ist jeder Schritt zu kurz.\nBack-End: Der Posengraph verteilt den Fehler, aber nur, wenn eine Loop Closure einen Widerspruch liefert. Ohne sie ist der Graph eine Kette und ändert nichts.')
B = [('RGB-D-Bild', 'Farbe + Tiefe'), ('Merkmale', 'GFTT-Ecken + ORB'), ('Pose', 'PnP mit RANSAC'), ('Posengraph', 'Optimierung mit g2o'), ('Karte', 'Punktwolke, Grid')]; X = [.6 + i * 2.5 for i in range(5)]; sh = []
for x, (a, b) in zip(X, B): sh.append(text(s, x, 2.0, 2.1, 1.35, [[(a, dict(bold=True, size=20))], [(b, dict(size=14, color=MUTE))]], fill=PALE, align=PP_ALIGN.CENTER, gap=2))


def arrow(a, b, i=3, j=1, col=TEAL):
    c = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, 0, 0, 0, 0); c.begin_connect(a, i); c.end_connect(b, j); c.line.color.rgb = col; c.line.width = Pt(2.25); ln = c.line._get_or_add_ln(); e = ln.makeelement(qn('a:tailEnd'), {'type': 'triangle'}); ln.append(e)


for a, b in zip(sh, sh[1:]): arrow(a, b)
lc = text(s, X[3], 4.05, 2.1, 1.0, [[('Loop Closure', dict(bold=True, size=18, color=WHITE))], [('Bag of Words', dict(size=14, color=WHITE))]], fill=TEAL, align=PP_ALIGN.CENTER, gap=2); arrow(lc, sh[3], 0, 2)
text(s, .6, 4.05, 6.9, 1.0, [[('Kritisch: ', dict(bold=True, color=ORANGE)), ('3D-Punkte stammen aus der gemessenen Tiefe. Ein Tiefenfehler wird zum Schrittfehler.', {})]], 18, anchor=MSO_ANCHOR.MIDDLE)
text(s, .6, 5.6, 12.1, .95, 'Ohne Loop Closure ist der Graph eine Kette: Das Back-End hat nichts auszugleichen, es bleibt reine Odometrie.', 20, fill=PALE)
# 5 ------------------------------------------------------------------
s = slide('RTAB-Map unter Windows: sechs Hürden, sechs Lösungen', 'Tabelle Problem/Lösung.', 'Tabelle', 'RTAB-Map wird meist mit ROS unter Linux benutzt. Wir wollten es nativ unter Windows. (60 s)\nDie ersten drei Punkte sind Build-Probleme. Interessanter sind die letzten drei:\nDer Absturz kam erst beim Speichern: Windows gibt einem Programm 1 MB Stack, Linux 8 MB. Der Graph-Export ist rekursiv, wir haben 64 MB gesetzt.\nDie Posen kommen gedreht aus dem Werkzeug. Das fällt in der Form der Bahn nicht auf, verfälscht aber den RPE.\nVerlorene Bilder fehlen in der Datenbank. Zählt man falsch, hat eine kaputte Konfiguration scheinbar null Verluste.')
table(s, [['Problem', 'Ursache', 'Lösung'], ['Build bricht mehrfach ab', 'PATH, psapi.lib, CMake-Export der vcpkg-Pfade', 'MSVC-Umgebung laden, zwei CMake-Korrekturen'], ['Datensatz nicht unterstützt', 'Werkzeug kennt nur TUM/EuRoC', 'Intrinsik, Extrinsik, --max_frames ergänzt'], ['Absturz 0xC00000FD am Ende', '1 MB Stack, über 1000 Graphknoten', 'Stack-Reserve auf 64 MB gesetzt'], ['RPE unplausibel', 'Posen in gedrehter Kamerakonvention', 'Drehung exakt zurückgerechnet'], ['Verluste nicht sichtbar', 'verlorene Bilder fehlen in der Datenbank', 'Bilder ohne Pose zählen'], ['Karten nicht vergleichbar', 'Schicht 0,3 m, LiDAR misst in 1,0 m', 'alle Karten in 1,0 m Höhe']], .6, 1.65, [3.4, 4.5, 4.2], 16, .7)
# 6 ------------------------------------------------------------------
s = slide('Gleiche Regeln für alle: ein Auswertungsablauf', 'Drei Schritte: gemeinsamer Bezug, Trajektorie, Karte.', 'Drei Karten', 'Alles läuft mit einem Befehl, für alle vier Verfahren gleich. (50 s)\nBezugspunkt: Der Datensatz nennt das Roboterzentrum. Zwei Tests sprechen für den Laser. Das ändert die ATE um einige Zentimeter, die Rangfolge aber nicht.\nWir skalieren nicht mit, weil alle Sensoren metrisch messen. Der Maßstab ist für uns eine Diagnose.\nBei Karten vergleichen wir mit einem Zufallsniveau, sonst wirken dichte Karten besser, als sie sind.')
for i, (a, b) in enumerate([('1  Bezug', ['Posen in denselben Punkt umrechnen (Laser)', 'auf die Ebene projizieren', 'starr ausrichten, nicht skalieren']), ('2  Trajektorie', ['ATE: Abstand zur Ground Truth', 'RPE: Fehler je 1 s Fahrt', 'Maßstab nur als Diagnose', 'Abdeckung immer mit angeben']), ('3  Karte', ['Schicht in 1,0 m Höhe, 10 cm dick', 'Referenz: Ground Truth + Tiefe', 'F1 mit 10 cm Toleranz', 'Vergleich mit Zufallsniveau'])]):
    text(s, .6 + i * 4.13, 1.8, 3.85, 3.5, [[(a, dict(bold=True, size=24, color=TEAL))]] + b, 18, fill=PALE, anchor=MSO_ANCHOR.TOP, gap=9)
text(s, .6, 5.7, 12.1, .8, [[('Grenze: ', dict(bold=True, color=ORANGE)), ('Die Referenzkarte nutzt dieselbe Kamera. Sie bevorzugt daher RGB-D-Verfahren.', {})]], 18)
# 7 ------------------------------------------------------------------
s = slide(f'RTAB-Map hält die Spur, schätzt den Weg aber {n(100 * (1 - 1 / S.loc["raffael_rtabmap", "scale_sim2"]), 0)} % zu kurz', 'Trajektorien, ATE je Verfahren, Platzhalter für das Team.', 'figures/folien/trajektorien_full.png', f'Kein einziges Bild verloren, trotz Gegenlicht und Personen. (70 s)\nDie ATE ist {ate("raffael_rtabmap")} m. Die Form stimmt, aber die Bahn ist zu klein. Ohne Maßstabsfehler blieben nur {n(S.loc["raffael_rtabmap", "ate2d_rmse_sim2_m"])} m.\nDROID-SLAM macht mit derselben Tiefe denselben Fehler. Die Radodometrie macht ihn nicht. Das ist der Hinweis auf den Sensor.\n[SAMEH, ALI, STEFAN: je ein Satz zum eigenen Ergebnis]')
pic(s, FIG / 'trajektorien_full.png', .5, 1.6, w=6.9, h=5.2, alt='Trajektorien aller Verfahren und Ground Truth')
rows = [['Verfahren', 'ATE (m)', 'Maßstab']]
for k, l in (('raffael_rtabmap', 'RTAB-Map'), ('sameh_open3d', 'Open3D'), ('ali_mrpt_icp', 'MRPT ICP'), ('stefan_rbpf', 'RBPF'), ('raffael_droidslam', 'DROID-SLAM'), ('odometrie', 'Radodometrie')): rows.append([l, ate(k), n(S.loc[k, 'scale_sim2'])] if k in S.index else [l, '[fehlt noch]', '[fehlt noch]'])
table(s, rows, 7.8, 1.75, [2.1, 1.4, 1.4], 16, .55); text(s, 7.8, 5.85, 4.9, .9, 'Maßstab über 1: geschätzte Bahn zu kurz', 15, MUTE)
# 8 ------------------------------------------------------------------
s = slide('Derselbe Ort, anderer Blick: Loop Closure kann nicht greifen', 'Bildpaar vom selben Ort auf Hin- und Rückweg.', 'slides/media/hinweg.jpg, rueckweg.jpg', f'Beide Bilder sind vom selben Punkt, nur {n(100 * BP["abstand_m"], 0)} cm auseinander. Einmal auf dem Hinweg, einmal auf dem Rückweg. (60 s)\nDie Kamera sieht nichts Gemeinsames. Bei jedem Wiederbesuch sind es mindestens 122 Grad Unterschied, das Bildfeld hat 69.\nErgebnis: null Loop Closures. Schaltet man sie ganz ab, bleibt die ATE gleich.\nVorsicht bei der Zahl der Loop Closures: Macht man jedes Bild zum Knoten, meldet RTAB-Map {EF[0]} Stück. Sie verbinden aber Bilder, die im Median nur {n(EF[1], 1)} Sekunden auseinanderliegen. Der Fehler sinkt dadurch nicht.\nEin Laser mit großem Sichtwinkel hat hier einen Vorteil. Das ist unsere Hypothese für ICP und RBPF.')
pic(s, MED / 'hinweg.jpg', .6, 1.65, w=5.9, alt='Blick auf dem Hinweg'); pic(s, MED / 'rueckweg.jpg', 6.83, 1.65, w=5.9, alt='Blick auf dem Rückweg'); text(s, .6, 5.05, 5.9, .4, f'Hinweg, t = {n(BP["t_hin_s"], 0)} s', 16, MUTE); text(s, 6.83, 5.05, 5.9, .4, f'Rückweg, t = {n(BP["t_rueck_s"], 0)} s', 16, MUTE)
text(s, .6, 5.6, 12.13, 1.05, [[(f'{BP["blickwinkel_grad"]}° ', dict(bold=True, color=ORANGE, size=28)), ('Blickunterschied, ', {}), ('69° ', dict(bold=True, color=TEAL, size=28)), (f'Bildfeld. ATE mit Loop Closure {ste("cafe1-1", "default")} m, ohne {ste("cafe1-1", "noloop")} m.', {})]], 20, fill=PALE)
# 9 ------------------------------------------------------------------
s = slide('Die Ursache ist der Sensor: Die Kamera misst zu kurz', 'Tiefenmessung ohne SLAM, Korrektur, Kontrolle auf zweiter Sequenz.', 'figures/folien/tiefenfehler.png', f'Wir haben die Tiefe ohne SLAM geprüft: Bildpaare mit bekanntem Abstand aus der Radodometrie, Punkte triangulieren, mit der Kamera vergleichen. (80 s)\nAb zweieinhalb Metern ist die wahre Entfernung 10 bis 13 Prozent größer als die gemessene. Das entspricht nur einem halben Pixel Disparität.\nMit einem einzigen Korrekturwert sinkt die ATE von {ste("cafe1-1", "default")} auf {ste("cafe1-1", "depthcorr")} m.\nEinwand: Der Wert kommt aus derselben Fahrt. Deshalb die Kontrolle auf cafe1-2 mit demselben Wert: {ste("cafe1-2", "default")} auf {ste("cafe1-2", "depthcorr")} m.\nEhrlich dazusagen: Das Modell ist eine Näherung, und eine andere Studie fand bei der D435 eher zu große Werte. Der Fehler gilt also für dieses Gerät.')
pic(s, FIG / 'tiefenfehler.png', .5, 1.7, w=6.9, h=5.0, alt='Tiefenfehler über der Entfernung')
for y, q, l in ((1.75, 'cafe1-1', 'Kalibriert auf dieser Fahrt'), (3.75, 'cafe1-2', 'Zweite Fahrt, Korrekturwert unverändert')):
    text(s, 7.9, y, 4.8, 1.75, [[(f'{q}: ATE', dict(bold=True, size=18))], [(f'{ste(q, "default")} m  →  ', dict(size=30, color=MUTE, bold=True)), (f'{ste(q, "depthcorr")} m', dict(size=30, color=TEAL, bold=True))], [(l, dict(size=15, color=MUTE))]], fill=PALE, gap=3)
text(s, 7.9, 5.75, 4.8, .9, f'Merkmale nur bis 4 m: {ste("cafe1-1", "maxdepth4")} m. Bis 3 m: Tracking reißt nach 70 % der Fahrt ab.', 16)
# 10 -----------------------------------------------------------------
s = slide('Fazit: Erst den Sensor prüfen, dann das Verfahren', 'Karte, drei Kernaussagen, Platzhalter für Kamera gegen LiDAR, Ausblick.', 'figures/folien/karte_overlay_raffael_rtabmap.png', f'Links die Karte: schwarz RTAB-Map, hell die Referenz. Rechts laufen die Wände auseinander, weil die Bahn zu kurz ist. (60 s)\nF1 ist {n(M.loc["raffael_rtabmap", "f1"])} bei einem Zufallsniveau von {n(M.loc["raffael_rtabmap", "f1_chance"])}. Mit korrigierter Tiefe {n(M.loc["raffael_rtabmap_corr", "f1"])}.\nErstens: Der Hauptfehler lag im Sensor. Zweitens: Loop Closure hilft nur, wenn man dasselbe sieht. Drittens: Radodometrie ist billig und hält den Maßstab.\n[TEAM: Fazit Kamera gegen LiDAR ergänzen]\nGrenzen: eine kurze Fahrt, keine unabhängige Referenzkarte.')
pic(s, FIG / 'karte_overlay_raffael_rtabmap.png', .5, 1.65, w=6.6, h=4.4, alt='Karte von RTAB-Map über der Referenzkarte'); text(s, .6, 5.45, 6.5, .8, f'RTAB-Map (schwarz) über Referenz (hell). F1 {n(M.loc["raffael_rtabmap", "f1"])}, mit korrigierter Tiefe {n(M.loc["raffael_rtabmap_corr", "f1"])}, Zufall {n(M.loc["raffael_rtabmap", "f1_chance"])}', 15, MUTE)
text(s, 7.6, 1.65, 5.13, 4.95, [[('Sensor vor Algorithmus. ', dict(bold=True, color=TEAL)), ('Ein halbes Pixel Disparität kostet mehr als jede Parameterwahl.', {})], [('Loop Closure braucht Überlappung. ', dict(bold=True, color=TEAL)), ('Zurück zum Start reicht nicht.', {})], [('Nächster Schritt: ', dict(bold=True, color=TEAL)), ('Radodometrie in den Posengraphen aufnehmen.', {})], [('[Kamera gegen LiDAR: Fazit ergänzen, sobald ICP und RBPF vorliegen]', dict(color=ORANGE))]], 19, fill=PALE, gap=14)
prs.core_properties.title = 'Visuelles und LiDAR-basiertes SLAM im Innenraum'; prs.core_properties.author = 'EAR Lab'; prs.save(ROOT / 'slides/praesentation.pptx')
md = ['# Gliederung der Präsentation (ca. 10 min, 10 Folien)', '', 'Automatisch erzeugt von `slides/build_slides.py`; Zeiten stehen in den Notizen. Orange Felder und eckige Klammern sind Platzhalter für das Team.', '']
for i, (a, b, c, d) in enumerate(OUTLINE, 1): md += [f'## {i}. {a}', f'**Inhalt:** {b}  ', f'**Abbildung:** {c}', '', '**Sprechernotizen:**', '', *[f'> {l}  ' for l in d.split('\n')], '']
(ROOT / 'slides/gliederung.md').write_text('\n'.join(md), encoding='utf-8'); print(f'slides/praesentation.pptx: {len(OUTLINE)} Folien')
