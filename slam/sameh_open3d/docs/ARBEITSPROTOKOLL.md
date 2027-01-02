# Arbeitsprotokoll Open3D

## Verlauf
1. **27.11.2026, Probeläufe (Windows-Laptop, 300 Bilder):** Installation, erster Lauf mit starkem Kartenrauschen. Danach Tiefengrenze 3,5 m, gröbere Voxel und Kantenfilter festgelegt.
2. **01.01.2027, volle Fahrt:** neues Skript `run_open3d.py`, alle 1708 Bilder, Wiederholung und Parameterstudie. Gerechnet auf einem Linux-Cloud-Rechner (Intel Xeon 2,3 GHz, 4 Threads, keine GPU). Datensatz von Hugging Face, SHA-256 `6f42810f…43899`, mit `data/download_openloris.py` als vollständig geprüft.
3. **02.01.2027, volle Fahrt auf dem Windows-Laptop:** dasselbe Skript, alle 1708 Bilder mit Pose, keine Verluste (siehe „Laufzeit“).

## Probleme und Lösungen
| Problem | Ursache | Lösung |
|---|---|---|
| Leere Karten | Open3D 0.20.0 | Version 0.19.0 mit Python 3.12 |
| Absturz in `findEssentialMat` | OpenCV 5.1 | OpenCV < 5, eigene Umgebung |
| Fächerförmige Schlieren in der Karte | weite Tiefe und fliegende Pixel an Kanten | Tiefe bis 3,5 m, Kantenfilter 3 %, Voxel 1,2 cm |
| Trajektorie des Probelaufs mit y ≈ 0,915 m und Quaternionen um 0,5 | `cam_to_base.py` rechnete nur `T · T_bc⁻¹`; die Welt blieb im Kamera-Frame | vollständig `T_bc · T · T_bc⁻¹`. Nachgerechnet: Der alte Startpunkt ist genau die Translation von `T_bc⁻¹` |

## Ergebnisse (volle Fahrt)
Gemeinsame Auswertung des Branches `raffael`, Commit `d955f23`. Die Kennzahlen von RTAB-Map werden dabei exakt reproduziert.

| Lauf | ATE (m) | Max. (m) | RPE (m / °) | s | ATE ohne Maßstabsfehler (m) |
|---|---|---|---|---|---|
| **Hauptlauf (Abgabe)** | **0,370** | 0,582 | 0,074 / 1,06 | 1,103 | 0,087 |
| Wiederholung | 0,378 | 0,620 | 0,074 / 1,04 | 1,106 | 0,087 |
| ohne Loop Closure zwischen Fragmenten (Fragmente des Hauptlaufs) | 0,370 | 0,582 | 0,074 / 1,06 | 1,103 | 0,087 |
| Fragmente mit 50 Bildern | 0,371 | 0,553 | 0,076 / 1,18 | 1,100 | 0,122 |
| Odometrie nur mit Farbe | 0,260 | 0,396 | 0,058 / 0,80 | 1,064 | 0,117 |
| Tiefe korrigiert (a = 0,0254 1/m) | 0,106 | 0,199 | 0,041 / 0,78 | 1,013 | 0,094 |

- **Abgabe:** Lauf 1, vorher festgelegt. Keine Variante wurde nach ihrem Ergebnis ausgewählt.
- **300 Bilder (eigener Lauf):** ATE 0,130 m, RPE 0,083 m, s = 1,128.
- **Laufzeit Hauptlauf:** 1370 s (Fragmente 785, Registrieren 450, Verfeinern 76, Fusion 59), ohne 10 s Datenvorbereitung. Keine Verluste.
- **Laufzeit Laptop:** 1403 s (Fragmente 788, Registrieren 409, Verfeinern 82, Fusion 124), ohne 8 s Datenvorbereitung. AMD Ryzen 9 6900HX, 16 Threads, nur CPU, Windows 11. Kein Kandidat für eine Loop Closure zwischen Fragmenten. Die Genauigkeit dieses Laufs wurde nicht ausgewertet, alle Kennzahlen stammen aus dem Cloud-Lauf.
- **Karte bei 1,00 m Höhe:** F1 0,49 (Zufall 0,25), mit korrigierter Tiefe 0,51.
- **Loop Closures (Hauptlauf):** 1 Kandidat (Fragmente 12 und 17, laut Ground Truth 6 m auseinander), vom Posengraphen verworfen. Mit 50er-Fragmenten 2 Schleifen, aber höchstens 3,4 s Abstand, also keine Wiederbesuche.

## Was die Daten nicht hergeben
- Die Sprünge an den Fragmentgrenzen erklären die höhere Rotations-RPE **nicht**: 1-s-Fenster mit Grenze haben 1,08°, ohne Grenze 1,00°. Die Ursache ist offen.
- Der Korrekturwert a stammt aus der Radodometrie derselben Fahrt (Raffael). Der korrigierte Lauf ist deshalb eine Diagnose, kein rein visuelles Ergebnis.
- Mit korrigierter Tiefe wächst der Höhendrift von 0,50 auf 0,78 m. Die ATE in der Ebene zeigt das nicht.
- „Keine Verluste“ heißt: Die Odometrie meldete für jedes Bildpaar Erfolg. Das schließt ungenaue Schätzungen nicht aus.
- `cafe1-2` wurde mit Open3D nicht gerechnet.
