# Abschlussbericht (23.12.2026)

## 1. Was fertig ist
| Phase | Ergebnis |
|---|---|
| 0 Bestandsaufnahme | [STATUS_START.md](STATUS_START.md) |
| 1 Datensatz | [data/README_DATA.md](data/README_DATA.md), `data/download_openloris.py` |
| 2 Verfahrenswahl | [docs/METHODENWAHL.md](docs/METHODENWAHL.md), [docs/LITERATUR.md](docs/LITERATUR.md) |
| 3 SLAM | RTAB-Map auf ganzer Fahrt und 300 Bildern, 23 gültige Studienläufe auf zwei Sequenzen (`experiments/`), DROID-SLAM als Zusatzvergleich |
| 4 Auswertung | `eval/run_all.py` (ca. 30 s), Methodik in [docs/METHODIK_AUSWERTUNG.md](docs/METHODIK_AUSWERTUNG.md) |
| 5 Repo | [README.md](README.md) mit Ablageformat für das Team |
| 6 Paper | [paper/main.pdf](paper/main.pdf): Englisch, 3 Seiten mit Literatur, 2 Seiten Anhang. Hauptverfahren ist RTAB-Map (mit Begründung), DROID-SLAM steht nur als Referenz in Tabelle I |
| 7 Folien | `slides/praesentation.pptx` (Deutsch, 10 Folien, Notizen, geplant 9,5 min), [slides/gliederung.md](slides/gliederung.md), Animation der Fahrt in `slides/media/` |

Alles ist lokal auf dem Branch `raffael-paper` committet, nichts gepusht.

### Was geprüft wurde
- Frischer Klon mit neuer Umgebung nach README: `run_all.py` liefert exakt dieselben Tabellenwerte. Dabei fiel ein Abbruch auf, wenn `cafe1-2` fehlt; er ist behoben.
- Ablageformat für das Team mit synthetischen Daten: Derselbe Lauf in anderem Rahmen und schiefer Welt ergibt dieselbe ATE. LiDAR-Karten in verdrehter Welt werden richtig zurückgedreht.
- Messwerte im Paper kommen als Makros aus den Auswertungsdateien. Von Hand stehen dort nur feste Angaben wie Bildzahl, Dauer, Bildfeld und Zitate aus Quellen.
- Alle 25 Quellen wurden über Crossref oder arXiv bestätigt. Alle Abbildungen und Tabellen werden im Text genannt, die Abbildungen sind in Graustufen lesbar.

### Nicht geprüft
- Der vollständige Download (7,5 GB) wurde nicht durchgeführt, nur eine Teilabfrage und das Entpackformat.
- RTAB-Map wurde nicht auf einem zweiten Rechner neu gebaut. Der Patch lässt sich auf den Originalstand anwenden.

## 2. Wichtigste Ergebnisse (`cafe1-1`, ganze Fahrt, 26,8 m)
| Verfahren | ATE (m) | RPE (m je 1 s) | Maßstab s | Zeit (s) | Karten-F1 |
|---|---|---|---|---|---|
| RTAB-Map | 0,530 | 0,078 | 1,152 | 69 | 0,42 |
| RTAB-Map, Tiefe korrigiert | 0,151 | 0,038 | 1,032 | 66 | 0,59 |
| DROID-SLAM (GPU) | 0,378 | 0,060 | 1,105 | 93 | 0,53 |
| Radodometrie | 0,120 | 0,049 | 1,014 | – | – |

Zufallsniveau beim Karten-F1: rund 0,2. Open3D liegt nur für 300 Bilder vor (ATE 0,132 m, RTAB-Map dort 0,130 m).

**Kernaussagen**
1. RTAB-Map verliert kein Bild, schätzt den Weg aber rund 13 % zu kurz.
2. Hauptursache ist die Tiefenkamera: Zwischen 2,5 und 6 m ist die wahre Entfernung 10–13 % größer als die gemessene. Das ist ohne SLAM gemessen.
3. Dieselbe Korrektur senkt die ATE auch auf der zweiten Fahrt `cafe1-2`: 0,483 → 0,160 m.
4. Loop Closure hilft hier nicht: Beim Wiederbesuch schaut die Kamera mindestens 122° anders, das Bildfeld umfasst 69°.

## 3. Was nicht geklappt hat
- **Merkmale nur bis 3 m:** Tracking ab Bild 1188 verloren. Ein Lauf deckt 70 % ab, der zweite lieferte keine Posen.
- **Jedes Bild als Graphknoten:** schlechter (0,619 m) und 1013 s Laufzeit; nur ein Lauf.
- **Tiefenmodell:** Ein konstanter Versatz erklärt den flachen Verlauf ab 3 m nicht. Mit Ground Truth statt Radodometrie wäre er 0,033 statt 0,025 1/m. Die Richtung ist sicher, der genaue Wert nicht.
- **Kamera gegen LiDAR:** Die eigentliche Vergleichsfrage ist offen, weil ICP und RBPF fehlen.
- **Google-Drive-Links des Datensatzes** funktionieren nicht mehr; das Skript nutzt Hugging Face.

## 4. Offene Annahmen
Vollständig in [docs/ANNAHMEN.md](docs/ANNAHMEN.md). Am wichtigsten:
- **Ground Truth beschreibt den Laser, nicht das Roboterzentrum** (A1, A2). In x bestätigt, in y nicht. Sonst wäre die ATE 0,586 m; die Rangfolge bliebe gleich. Ali soll die Laser-Extrinsik für `cafe1-1` bestätigen.
- **Die Referenzkarte ist nicht unabhängig** (A7). Sie nutzt dieselbe Kamera und benachteiligt LiDAR-Karten.
- `[QUELLE PRÜFEN]` kommt nirgends vor. Eine Studie fand bei der D435 eher zu große Tiefen; das Paper nennt diesen Widerspruch.

## 5. Nachricht an das Team
```
Hi! Unsere gemeinsame Auswertung steht. Ich brauche von euch nur Dateien, am Code müsst ihr nichts ändern.

ALLE
- Sequenz cafe1-1, die GANZE Fahrt (57 s, 1708 Bilder), nicht nur 300 Bilder und nicht corridor
- trajectory_full.tum: pro Zeile "t x y z qx qy qz qw", Meter, Originalzeitstempel (1560004885...)
- trajectory_300.tum: dasselbe bis t = 1560004895.41
- Bitte NICHT selbst ausrichten oder skalieren
- meta.json: label, sensor, frame, runtime_s, hardware, tracking_losses, note (Version + Parameter)
- WICHTIG "frame": wessen Pose ist das? base_link, laser oder d400_color. Falsch = mehrere cm Fehler

SAMEH (results/sameh_open3d): zusätzlich pointcloud.ply im selben Koordinatensystem wie die Trajektorie
ALI (results/ali_mrpt_icp) und STEFAN (results/stefan_rbpf): zusätzlich grid_full.png + grid_full.yaml (ROS map_server Format, 5 cm), gleiches Koordinatensystem

ALI: Bitte aus der cafe1-1-Bag die Position des Lasers zu base_link schicken. Ich verwende bisher die Werte aus corridor1-3.

Fürs Paper von jedem, bitte auf ENGLISCH: Nachname, 1 Satz zu Version und Parametern, 2 Sätze: Was war das größte Problem, und warum passiert das laut Theorie? Mehr passt nicht auf die 3 Seiten.
Für die Folien: 1-2 Sätze zu eurem Ergebnis.
Format mit Beispiel steht im README.
```

## 6. Was du noch tun musst
1. Paper und Folien lesen. Du musst jede Aussage selbst vertreten können, vor allem den Tiefenfehler (Abschnitt IV-C) und die Annahme zum Laser.
2. Nachricht aus Abschnitt 5 verschicken.
3. Wenn Daten da sind: in `results/<name>/` legen, `.venv\Scripts\python eval\run_all.py --paper` und danach `.venv\Scripts\python slides\build_slides.py` ausführen. **Vorsicht:** Das zweite Kommando überschreibt `praesentation.pptx`. Eigene Änderungen vorher unter anderem Namen speichern.
4. Rote Stellen im Paper und orange Stellen in den Folien ersetzen. Seite 3 ist voll: Für jeden neuen Satz muss etwas gekürzt werden.
5. Hypothese „ICP und RBPF driften weniger“ mit den echten Zahlen prüfen und nötigenfalls streichen.
6. Klären, ob die Lehrveranstaltung eine Angabe zur KI-Nutzung verlangt.
7. Pushen. Dieser Ordner hat noch keine Verbindung zu GitHub: erst mit `git remote add origin <Adresse>` das Gruppen-Repo eintragen, dann den Branch `raffael-paper` pushen.
