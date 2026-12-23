# Auswertungsmethodik

**Reihenfolge je Trajektorie** (`eval/common.py`)
1. TUM-Datei lesen, vom angegebenen Rahmen (`meta.json`: `frame`) in den Laser-Frame umrechnen.
2. Waagrecht stellen: Hochachse von `base_link` in der ersten Pose → z. Damit ist jede Weltkonvention zulässig.
3. Zeitstempel zuordnen: nächster Nachbar, höchstens 20 ms.
4. Auf die Ebene projizieren und mit Umeyama ohne Skalierung ausrichten (evo 1.38.1).

**Kennzahlen**
| Größe | Definition |
|---|---|
| ATE | RMSE, Mittel, Median, Standardabweichung, Maximum der Positionsabstände nach Ausrichtung |
| ATE 3D | RMSE nach SE(3)-Ausrichtung, nur für 6-DoF-Verfahren |
| RPE | Fehler der Relativbewegung über 1 s, alle Startpunkte; Translation in m, Rotation in ° |
| Skala | Faktor s aus der Ähnlichkeitsausrichtung; s > 1 heißt: Schätzung zu klein. Nur Diagnose. |
| Abdeckung | Anteil der Ground-Truth-Zeitpunkte mit einer Schätzung innerhalb von 0,1 s. **ATE nur bei gleicher Abdeckung vergleichen.** |

**Karten** (`eval/cloud_to_grid.py`, `eval/compare_maps.py`)
1. Punktwolke mit der Transformation der *Trajektorie* in den Ground-Truth-Rahmen bringen. Die Karte wird nicht extra angepasst.
2. Schicht 1,00 m ± 5 cm auf 5-cm-Zellen projizieren; belegt ab 2 Punkten.
3. Nur im Bereich bewerten, den die Kamera entlang der Ground Truth sehen konnte (69°, 3 m).
4. Präzision, Trefferquote und F1 mit 10 cm Toleranz, dazu strenge IoU und Chamfer-Abstand (bei 1 m gekappt).
5. **Zufallsniveau:** F1 derselben Karte, um 1 m verschoben. Werte darunter oder nahe daran bedeuten keine Übereinstimmung.
6. `*_reg`: nach starrer Nachregistrierung. Steigt F1 stark, liegt der Fehler in der Lage; bleibt er niedrig, ist die Karte in sich verzerrt.
