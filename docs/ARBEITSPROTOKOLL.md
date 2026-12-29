# Arbeitsprotokoll RTAB-Map

Was wurde in welcher Reihenfolge gemacht, was ging schief, und wie wurde es gelöst. Entscheidungen stehen ausführlich in [METHODENWAHL.md](METHODENWAHL.md), Annahmen in [ANNAHMEN.md](ANNAHMEN.md).

## 1. RTAB-Map unter Windows zum Laufen bringen (bis 13.12.2026)
Ziel war ein nativer Lauf ohne ROS mit dem Kommandozeilenwerkzeug `rgbd_dataset`. Es kennt nur TUM- und EuRoC-Daten und wurde für OpenLORIS erweitert (Intrinsik, Extrinsik, Bildanzahl).

| Problem | Ursache | Lösung |
|---|---|---|
| vcpkg-Bootstrap bricht ab | `powershell.exe` nicht im PATH | Pfad nur für den Build-Prozess ergänzt |
| `psapi.lib` nicht gefunden | MSVC-Umgebung fehlte | `VsDevCmd.bat` laden, direkt gegen `Psapi.lib` linken |
| CMake lehnt Export der vcpkg-Pfade ab | absolute Pfade in `INSTALL_INTERFACE` | Einträge entfernt |
| Absturz `0xC00000FD` beim Graph-Export | 1 MB Stack unter Windows, über 1000 Graphknoten | Kopie der EXE mit 64 MB Stack-Reserve (23.12.) |

Patch und Build-Skripte: [slam/raffael_rtabmap/](../slam/raffael_rtabmap/README.md).

**Erster voller Lauf (13.12.):** jedes Bild ein Graphknoten, 1529 s. Eine Variante mit nur drei Freiheitsgraden verlor nach Bild 658 die Spur (39 % Abdeckung).

## 2. Ersten Stand prüfen (23.12.2026)
Die erste Auswertung enthielt Fehler. Sie wurden vor den endgültigen Läufen korrigiert:

| Erste Aussage | Befund bei der Prüfung |
|---|---|
| „173 Loop Closures“ | Verbindungen zwischen fast aufeinanderfolgenden Bildern (Median 1,17 s, höchstens 4,67 s Abstand), keine Wiederbesuche |
| Der Skalenfehler kommt nicht aus der Tiefe | Doch, siehe Schritt 5 |
| Weglänge der Ground Truth 29,3 m | Die Ground Truth zittert mit 40 Hz; auf einem 0,5-s-Raster sind es 26,8 m |
| Kartenschicht in 0,30 m Höhe | Der LiDAR misst in 0,998 m; für vergleichbare Karten muss die Schicht dort liegen |
| Ground Truth beschreibt `base_link` | Sie passt besser zum Laser, siehe [ANNAHMEN.md](ANNAHMEN.md), A1 |

## 3. Datensatz (23.12.2026)
Vollständigkeit, Zeitversatz, Rauschen und Bezugspunkt der Ground Truth geprüft: [data/README_DATA.md](../data/README_DATA.md). Die Google-Drive-Links des Datensatzes gehen nicht mehr, das Download-Skript nutzt Hugging Face.

## 4. SLAM-Läufe und Parameterstudie (23.12.2026)
Hauptlauf mit Standardwerten, dazu 23 gültige Studienläufe auf `cafe1-1` und der Kontrollsequenz `cafe1-2` (`experiments/`).
- Wiederholungen weichen höchstens 0,84 mm voneinander ab.
- Merkmale nur bis 3 m: Tracking ab Bild 1188 verloren. Ein Lauf deckt 70 % der Fahrt ab, der zweite lieferte keine Posen.
- Korrigierter Zählfehler: Verluste wurden zuerst als „0 Inlier“ gezählt. RTAB-Map speichert verlorene Bilder aber nicht. Gezählt werden jetzt Bilder ohne Pose. Der Hauptlauf hat 0 Verluste (1708 von 1708 Posen).
- Korrigierter Rahmenfehler: Das Werkzeug exportiert Posen in gedrehter Kamerakonvention. Das fällt in der Form der Bahn nicht auf, verfälscht aber die RPE. Die Drehung wird exakt zurückgerechnet.

## 5. Ursache des Skalenfehlers (23.12.2026)
Die Bahn von RTAB-Map ist rund 13 % zu kurz. Schrittweise eingegrenzt:
1. **Ground Truth falsch skaliert?** Nein, die Radodometrie stimmt mit ihr auf rund 1 % überein.
2. **Fehlende Loop Closure?** Nein. Ohne Loop Closure bleibt die ATE gleich, weil die Kamera beim Wiederbesuch mindestens 122° anders blickt.
3. **Falsche Brennweite?** Nein, visuelle und gemessene Drehung stimmen überein (Verhältnis 1,02).
4. **Tiefe zu kurz?** Ja. Punkte wurden ohne SLAM trianguliert, Basislinie aus der Radodometrie: Zwischen 2,5 und 6 m ist die wahre Entfernung 10–13 % größer als die gemessene (`analysis/depth_bias.py`).
5. **Gegenprobe:** Mit korrigierter Tiefe sinkt die ATE von 0,530 auf 0,151 m. Derselbe Korrekturwert senkt sie auch auf `cafe1-2`, von 0,483 auf 0,160 m.

Offen bleibt: Ein konstanter Versatz erklärt den flachen Verlauf ab 3 m nicht. Mit Ground Truth statt Radodometrie wäre er 0,033 statt 0,025 1/m.

## 6. Auswertung, Paper, Folien (ab 23.12.2026)
- `eval/run_all.py` erzeugt alle Tabellen und Abbildungen, Methodik in [METHODIK_AUSWERTUNG.md](METHODIK_AUSWERTUNG.md). Der Karten-F1 hat ein Zufallsniveau, weil dichte Karten auch bei falscher Lage rund 0,2 erreichen.
- Die Messwerte im Paper kommen als Makros aus der Auswertung und werden nicht von Hand getippt.
- **Kontrolle:** Ein frischer Klon mit neuer Umgebung lieferte exakt dieselben Tabellenwerte. Das Ablageformat für das Team wurde mit synthetischen Daten geprüft: Derselbe Lauf in anderem Rahmen und schiefer Welt ergibt dieselbe ATE (0,5298 m).

## Nicht geprüft
- Vollständiger Download des Datensatzes (7,5 GB) mit dem Skript; getestet sind Teilabfrage und Entpacken.
- Neubau von RTAB-Map auf einem zweiten Rechner.
- `analysis/output/revisit_check.json` enthält zwei Einträge aus der Datenbank vom 13.12., die wegen ihrer Größe nicht im Repo liegt. Ohne sie fehlen nur diese beiden Einträge.

## Offen
- Ergebnisse von Open3D, MRPT ICP und RBPF für die ganze Fahrt `cafe1-1` ([ERGEBNISSE_ABLEGEN.md](ERGEBNISSE_ABLEGEN.md)).
- Vergleich Kamera gegen LiDAR. Die Hypothese „ICP und RBPF driften weniger“ ist noch nicht geprüft.
- Laser-Extrinsik für `cafe1-1` bestätigen ([ANNAHMEN.md](ANNAHMEN.md), A2).
