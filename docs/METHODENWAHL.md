# Wahl des SLAM-Verfahrens

**Entscheidung: Plan A, RTAB-Map 0.25.1 (RGB-D) nativ unter Windows, ohne ROS.** Plan B war nicht nötig.

Kriterien: läuft unter Windows ohne ROS, vollständiges SLAM (nicht nur Odometrie), RGB-D als Eingang, metrische Karte, dokumentiert und veröffentlicht, Methodenvielfalt in der Gruppe.

| Option | Art | Windows ohne ROS | Loop Closure / Graph | Entscheidung und Grund | Quelle |
|---|---|---|---|---|---|
| **RTAB-Map** | Merkmale + PnP, Bag of Words, Posengraph | ja, mit vier Build-Korrekturen | ja / ja | **gewählt**: vollständiges SLAM mit Karte; Kommandozeilenwerkzeug `rgbd_dataset` braucht kein ROS | Labbé & Michaud 2019, 10.1002/rob.21831 |
| ORB-SLAM3 | Merkmale, Bündelausgleich, Atlas | nur inoffizielle Portierungen | ja / ja | verworfen: liefert keine dichte Karte, die sich in ein Grid umrechnen lässt; Portierung schlecht reproduzierbar. Das Vorgängersystem ORB-SLAM2 (RGB-D) verfolgte im Datensatzpaper nur 48,6 % der Café-Sequenzen. | Campos et al. 2021, 10.1109/TRO.2021.3075644; Shi et al. 2020 |
| Open3D RGB-D-Odometrie + Posengraph | dicht, photometrisch-geometrisch | ja (pip) | über Fragmente / ja | verworfen: bereits Samehs Verfahren, kein zusätzlicher Erkenntnisgewinn | Park et al. 2017, 10.1109/ICCV.2017.25 |
| DROID-SLAM | gelernt, dichter optischer Fluss | nur mit eigenen Patches und CUDA | implizit / ja | **als Zusatzvergleich** gerechnet: ein zweites visuelles Verfahren mit derselben Tiefe hilft, Verfahrensfehler von Sensorfehlern zu trennen | Teed & Deng 2021, arXiv 2108.10869 |

## Konfiguration
Standardwerte von RTAB-Map, Abweichungen nur: `Rtabmap/CreateIntermediateNodes=true` (jedes Bild erhält eine Pose, ändert die Schätzung nicht) und `RGBD/CreateOccupancyGrid=false` (Grid wird einheitlich für alle Verfahren in `eval/` erzeugt). Standardwerte statt Feinabstimmung, weil eine Optimierung auf genau der bewerteten Sequenz den Vergleich verzerren würde.

## Parameterstudie
| Variation | Frage |
|---|---|
| ohne globale / ohne jede Loop Closure | Welchen Anteil hat Loop Closure am Ergebnis? |
| 500 / 2000 statt 1000 Merkmale | Begrenzt die Merkmalszahl die Odometrie? |
| Merkmale nur bis 4 m / 3 m | Wächst der Fehler mit der Tiefe? |
| jedes Bild ein Graphknoten | Einfluss der Graphdichte (Lauf vom 13.12.) |
| Tiefe korrigiert, auch auf `cafe1-2` | Ist der Tiefenfehler die Ursache des Skalenfehlers? |

Ergebnisse: `results/_summary/repeats.csv`, Abbildung `figures/parameterstudie.pdf`.

**Ergebnis „jedes Bild ein Graphknoten“** (ein Lauf, 1013 s): ATE 0,619 m statt 0,530 m. RTAB-Map meldet 187 globale Loop Closures. Sie verbinden Bilder mit im Median 1,2 s und höchstens 4,7 s Abstand, sind also keine Wiederbesuche. Die Zahl der Loop Closures allein ist deshalb kein Qualitätsmaß.

## RTAB-Map oder DROID-SLAM?
Entscheidung: **RTAB-Map** ist das Hauptverfahren, DROID-SLAM nur Referenz (eine Zeile in Tabelle I des Papers).
- Für DROID-SLAM spricht die Genauigkeit auf `cafe1-1`: ATE 0,378 statt 0,530 m, Karten-F1 0,53 statt 0,42.
- Für RTAB-Map sprechen: Lauf auf der CPU, einzeln prüfbare Stufen (Merkmale, PnP, Loop Closure, Posengraph) und damit eine belegbare Fehlerursache.
- Nicht verglichen: DROID-SLAM mit korrigierter Tiefe. Die 0,151 m von RTAB-Map mit Korrektur zeigen daher nicht, dass RTAB-Map genauer wäre.
