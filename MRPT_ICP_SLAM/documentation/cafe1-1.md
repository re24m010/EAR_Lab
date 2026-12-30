# MRPT ICP-SLAM auf cafe1-1 (gemeinsame Gruppensequenz)

Stand 30.12.2026 · MRPT 2.14.12, Windows 11, ohne ROS · Vorgänger: [Baseline corridor1-3](ergebnisbericht_baseline.md) (unverändert)

## 1. Ergebnis

Gemeinsame Methodik (Raffael, Branch `raffael`, Commit `d955f23`): SE(2)-Ausrichtung ohne Skalierung, RPE über 1 s, Zellen 0,05 m.

| Verfahren | ATE RMSE [m] | ATE Max [m] | RPE 1 s [m] | RPE 1 s [°] | Maßstab s | Karte F1 (Original- / korrigierte Tiefe) |
|---|---|---|---|---|---|---|
| **MRPT ICP** (3 identische Läufe) | **0,063** | 0,165 | **0,034** | 0,56 | 0,994 | 0,53 / 0,74 |
| Radodometrie* | 0,120 | 0,235 | 0,049 | 0,68 | 1,014 | – |
| RTAB-Map* | 0,530 | 0,765 | 0,078 | 0,60 | 1,152 | 0,42 / 0,34 |
| RTAB-Map, Tiefe korrigiert* | 0,151 | 0,271 | 0,038 | 0,56 | 1,032 | 0,59 / 0,57 |

\* Werte aus Raffaels Tabellen. Erste 300 Bilder: MRPT ICP 0,017 m ATE und 0,022 m RPE.

Die Ground Truth stammt aus **demselben Laser**. Das begünstigt LiDAR-Verfahren; der Vorsprung gegenüber RTAB-Map ist deshalb
nicht allein dem Verfahren zuzuschreiben.

## 2. Daten

* Quelle: `rosbag/cafe1-1_2-rosbag.tar` (Hugging Face), SHA-256 `3b6022f8…d90eb9` stimmt mit der Angabe der Quelle überein.
  Entpackt: `dataset/cafe1-1.bag`, 2 558 246 662 B, SHA-256 `8ff8baf39a7a4ed95423a086d68612a61f94e9a8c4b83a5eaedcae13b1351deb`.
* Prüfbericht: `results/cafe1-1/checks/data_checks.md`.

| Prüfung | Befund |
|---|---|
| Laser `/scan` | 2 281 Scans, 40 Hz, keine Lücken; 720 Strahlen, −90° bis +89,75°, 0,25° (**≈ 180°**, nicht 270° wie im Paper) |
| Odometrie `/odom` | 1 140 Messungen, 20 Hz, keine Lücken |
| Ground Truth `/gt` | 2 281 Posen, jede mit exakt dem Stempel eines Scans; 1 unplausibler Schritt (8,9 cm in 25 ms bei 47,4 s) |
| Extrinsik `base_link → laser` | (0,1435; −0,0964; 0,9980) m, rpy (0,91; 2,10; 0,11)°: **alle 8 Transformationen identisch zu corridor1-3** (bestätigt Annahme A2 der Gruppe) |
| Bezugspunkt der GT | **Laser**: GT-registrierte Scans belegen 27 % weniger Zellen, wenn die GT als Laserpose gilt; der Odometrietest in Kurven ergibt 0,069 m statt 0,099 m. Der seitliche Versatz bleibt wie bei Raffael (A1) nicht bestätigt. |

### 2.1 Tatsächlicher Laser-Sichtwinkel: 180°

* In der Bag stehen je Scan **720 Strahlen von −90° bis +89,75°** im Raster 0,25°, konstant über alle 2 281 Scans. Das sind **180°** nach vorne.
* Das Datensatzpaper nennt für den Sensor 270° und 1 080 Messwerte. Die seitlich-hinteren 90° fehlen in der Bag; warum, ist nicht dokumentiert.
* Folge: Beim Wiederbesuch unterscheidet sich die Blickrichtung im Median um 164° (Raffael, `revisit_check.json`). Die Sichtbereiche von Hin- und
  Rückfahrt überlappen dann nur um etwa 16°. Trotzdem werden 28 % der getroffenen 0,25-m-Zellen nach mindestens 10 s Pause erneut gesehen.
* In Texten und Folien der Gruppe ist deshalb „180°“ zu verwenden. Raffaels Entwurf nennt derzeit „up to 270°“.

### 2.2 Einschränkungen der laserbasierten Ground Truth

| Einschränkung | Folge |
|---|---|
| Laut Shi et al. (2020) mit einer Variante von hector_mapping aus Laserdaten berechnet; jede GT-Pose trägt den Stempel eines Scans | **keine unabhängige Referenz**; gemeinsame Laserfehler bleiben unsichtbar; LiDAR-Verfahren sind gegenüber Kameraverfahren begünstigt |
| Genauigkeit laut Paper rund 3 cm | Unterschiede von 1–2 cm (z. B. in der Parameterstudie) sind nicht belastbar |
| Bezugspunkt aus Daten erschlossen (Laser statt der deklarierten Robotermitte) | mit Robotermitte ATE 0,208 m statt 0,063 m; RTAB-Map 0,586 m, mit korrigierter Tiefe 0,279 m: MRPT ICP bleibt vor beiden |
| Referenzkarte nutzt GT-Posen | auch der Kartenvergleich ist nicht völlig unabhängig vom Laser |
| Rauschen und 1 unplausibler Schritt (8,9 cm in 25 ms) | begrenzt RPE und Maximalfehler: Unser Maximum von 0,165 m liegt genau an diesem Sprung, sonst 0,138 m |

## 3. Vorgehen

1. **Zeitbereich** 1560004885.446 bis 1560004942.385 s: 2 278 Scans, davon **2 277 verarbeitet** (Index 2–2278). Der letzte Scan liegt
   0,5 ms nach der letzten Odometriemessung; er entfällt, weil nicht extrapoliert wird.
2. **Rawlog** mit dem Corridor-Writer; Validierung 31/31 (10 s und voll). Gegenüber 36 Prüfungen beim Corridor entfallen die 5
   Vergleiche mit der CARMEN-Referenz, die es nur für corridor1-3 gibt. Der Validator ist unverändert; `src/cafe_pipeline.py` lenkt nur
   seinen Datenordner um.
3. **Konfiguration:** offizielle `icp-slam_demo_classic.ini` + Occupancy Grid 0,05 m (wie Lauf B des Corridors). Neu ist nur
   `SHOW_PROGRESS_3D_REAL_TIME=0`: Der 10-s-Test ergab mit und ohne Anzeige byte-identische Trajektorien und Karten (33 s statt 2,5 s).
4. **Baseline:** 3 volle Läufe, je 8/8 Prüfungen, Trajektorie und Karten byte-identisch. ICP lief 176-mal (alle 0,2 m bzw. 5°; Güte 61–100 %, Median 92 %, Annahmeschwelle 40 %),
   dazwischen gilt die Odometrie. 26 Scans bilden die Karte. Verarbeitung im Mittel 0,20 ms je Scan (Max. 8,4 ms), Gesamtdauer 19–20 s.
5. **Bewertung:** `src/eval_gruppe.py` rechnet Raffaels Definitionen mit NumPy nach, weil evo, SciPy und OpenCV hier nicht installiert sind.
   Selbsttest: alle 7 Trajektorien und 4 Kartenvergleiche seiner Tabellen werden reproduziert (rel. Abweichung < 5·10⁻⁶).
   **Gegenprüfung mit Raffaels Originalsoftware: GO**, 50 von 50 Kennzahlen gleich ([pruefbericht_cafe1-1.md](pruefbericht_cafe1-1.md)).

## 4. Abgabedateien (`results/ali_mrpt_icp/`, nur lokal)

| Datei | Inhalt |
|---|---|
| `trajectory_full.tum` | 2 277 Laserposen, Original-Zeitstempel, weder ausgerichtet noch skaliert |
| `trajectory_300.tum` | 399 Posen bis 1560004895.412 s |
| `grid_full.png`, `grid_full.yaml` | 880 × 660 Zellen, 0,05 m, gleicher Weltrahmen wie die Trajektorie |
| `meta.json` | `frame: laser`, Laufzeit, Hardware |
| `export_info.json` | Herkunft und Prüfsummen (für Raffael nicht nötig) |

**Belegungsschwelle:** Das Grid ist dreiwertig exportiert, belegt ab p > 0,5. MRPT speichert Wahrscheinlichkeiten; mit der Schwelle 0,65 aus
der YAML-Datei gingen schwach bestätigte Wandzellen verloren (F1 0,50 / 0,72 statt 0,53 / 0,74).

## 5. Parameterstudie

Je Variante ein geänderter Parameter, 2 Läufe, jeweils byte-identisch. Tabelle: `results/cafe1-1/parameterstudie/parameterstudie.md`.

| Änderung gegenüber der Baseline | ATE [m] | RPE [m] | F1 (orig. / korr.) |
|---|---|---|---|
| **Baseline** | **0,063** | 0,034 | 0,53 / 0,74 |
| ICP alle 0,05 m statt 0,2 m | 0,128 | 0,038 | 0,48 / 0,65 |
| ICP alle 0,5 m | 0,059 | 0,033 | 0,53 / 0,74 |
| Karteneintrag alle 0,5 m statt 1,2 m | 0,051 | 0,031 | 0,50 / 0,73 |
| Karteneintrag alle 2,0 m | 0,048 | 0,032 | 0,51 / 0,73 |
| jeder Scanpunkt statt jeder fünfte | 0,049 | 0,029 | 0,50 / 0,73 |
| jeder zehnte Scanpunkt | 0,047 | 0,040 | 0,50 / 0,73 |
| Zuordnungsschwelle 0,15 m statt 0,3 m | 0,128 | 0,046 | 0,49 / 0,66 |
| Zuordnungsschwelle 0,6 m | 0,059 | 0,033 | 0,50 / 0,73 |
| Levenberg-Marquardt statt klassischem ICP | 0,060 | 0,036 | 0,51 / 0,73 |
| ICP gegen das Grid (Variante C) | 0,051 | 0,029 | 0,51 / 0,73 |

* Zwei Varianten verschlechtern das Ergebnis deutlich, auf das Niveau der Radodometrie: zu häufiges ICP und eine zu enge Zuordnungsschwelle.
  Die Ursache wurde nicht untersucht.
* Alle übrigen Varianten liegen zwischen 0,047 und 0,060 m. Diese Unterschiede sind kleiner als die für die GT angegebenen 3 cm und
  stammen aus einer einzigen Fahrt. Sie belegen **keine** bessere Einstellung.
* Abgegeben wird die Baseline. Eine Auswahl nach dem Ergebnis auf derselben Sequenz würde den Gruppenvergleich verzerren.

## 5a. Interaktiver Visualizer

`visualizer/cafe1-1_mrpt_icp.html` (4,6 MB, nur lokal) per Doppelklick in Edge oder Chrome öffnen; keine Installation, kein Internet nötig.
Neu erzeugen: `src/visualizer_erstellen.py` mit `visualizer/vorlage.html`.

* **Daten:** alle 2 277 Scans, ICP-Posen aus `cafe_full_B_run1`, Ground Truth und Radodometrie; keine simulierten oder interpolierten Werte.
* **Ausrichtung:** ICP-Bahn und Radodometrie sind wie in der Auswertung starr auf die Ground Truth ausgerichtet; Scans und Karte folgen der ICP-Bahn.
* **Kartenaufbau:** Die 26 Scans erscheinen genau dann, wenn MRPT sie laut Protokoll eingetragen hat. Gezeigt werden deren Messpunkte und
  Freiraum, nicht die Wahrscheinlichkeiten des Grids. Kontrolle: 93,9 % der belegten Zellen des fertigen Grids werden getroffen, mit einer Zelle
  Toleranz 100 %. Das fertige MRPT-Grid lässt sich zum Vergleich einblenden.
* **Schematisch** ist nur das Robotersymbol (Position und Blickrichtung des Lasers).

## 6. Einschränkungen

* GT aus demselben Laser; Genauigkeit laut Shi et al. (2020) etwa 3 cm.
* MRPT nutzt die Radodometrie als Startwert, RTAB-Map nicht.
* Kein Schleifenschluss; die Rückfahrt wird nur über die gemeinsame Karte berücksichtigt.
* Die Referenzkarte entsteht aus der Tiefenkamera und gilt nur in deren Sichtbereich.
* Identische Wiederholungen zeigen Determinismus, keine statistische Unsicherheit. Eine Sequenz, ein Roboter.
* `tracking_losses = 0` heißt: Jeder verarbeitete Scan hat eine Pose. MRPT meldet keinen Verlust wie RTAB-Map.
* Laufzeiten stammen von verschiedenen Rechnern (hier i7-1165G7) und sind nicht direkt vergleichbar.

## 7. Reproduktion

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py src\extract_data.py --config config\dataset_cafe1-1.json
& $py src\check_data.py --config config\dataset_cafe1-1.json
& $py src\cafe_pipeline.py rawlog --name cafe1-1_full
& $py src\cafe_pipeline.py validate --name cafe1-1_full
& $py src\cafe_configs.py
& $py src\run_icp_slam.py --config config\icp_slam\cafe1-1\cafe_full_B_run1.ini
& $py src\check_icp_run.py --run results/icp_slam/cafe_full_B_run1 --name cafe1-1_full
& $py src\cafe_export.py --run results/icp_slam/cafe_full_B_run1 --name cafe1-1_full --out results/ali_mrpt_icp
& $py src\eval_gruppe.py --selbsttest      # braucht ..\EAR_Lab_raffael
& $py src\eval_gruppe.py --ergebnis results/ali_mrpt_icp
& $py src\cafe_studie.py --out results/cafe1-1/parameterstudie
```

Vorhandene Ausgabeordner werden nicht überschrieben.
