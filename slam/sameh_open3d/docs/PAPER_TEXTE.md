# Paper- und Folientexte zu Open3D (Sameh Arafa)

Alle Zahlen stammen aus dem Hauptlauf und den Studienläufen auf `cafe1-1`, ausgewertet mit der gemeinsamen Auswertung (`eval/run_all.py`) und `eval_study.py`. Zitierschlüssel wie in `paper/references.bib`, neue Quellen sind nicht nötig. Die Texte passen zu den Platzhaltern in `paper/main.tex`.

## Methods – „Compared Methods“, ersetzt den Platzhalter SAMEH
```latex
Open3D~0.19.0 runs as the offline reconstruction system of~\cite{choi2015robust}: dense hybrid RGB-D odometry ($\lambda=0.968$) builds fragments of 100 images, colored ICP links consecutive fragments, feature-based RANSAC searches all other fragment pairs for loop closures, and a pose graph is optimized within and across fragments. We use depth up to 3.5\,m and a TSDF voxel size of 1.2\,cm; other registration parameters are defaults. Depth pixels at object edges are removed beforehand.
```

## Results – „Trajectories“, neuer Absatz
```latex
Open3D also provides a pose for all 1708 images. Its ATE is 0.37\,m and its path, like that of RTAB-Map, is too short ($s=1.10$); without the scale error, 0.09\,m would remain. The rotational RPE is higher (1.06\textdegree{} versus 0.60\textdegree). At 9 of the 17 fragment boundaries, the pose jumps by more than the largest step within a fragment (3.5\,cm), at most by 24\,cm. Processing takes 1370\,s on a four-thread CPU, 24 times the duration of the recording, so this configuration is suitable only for offline use.
```

## Discussion – „Loop Closure Without Effect“, ein Satz
```latex
Open3D accepts no loop closure between fragments either; the only candidate was rejected during optimization, and disabling the search leaves the trajectory unchanged.
```

## Discussion – „Cause of the Scale Error“, neuer Absatz
```latex
Open3D confirms this cause with a different front end: with the same correction, its ATE drops from 0.37 to 0.11\,m and the scale to $s=1.01$. Since both methods use the same camera and the same $a$, this supports the sensor as the cause but is not independent evidence.
```

## Maps – ersetzt den Anteil SAMEH im Platzhalter
```latex
Open3D reaches an F1 of 0.49 (chance level 0.25). Recall is higher than for RTAB-Map (0.54 versus 0.39) at similar precision (0.45 versus 0.46), because the fused map is denser. Correcting the depth raises F1 only to 0.51, although the trajectory improves clearly.
```

## Anhang – Parameterstudie Open3D (bei Bedarf)
```latex
For Open3D, a repeated run gave an ATE of 0.378\,m instead of 0.370\,m, since RANSAC is randomized. Fragments of 50 images did not change the ATE (0.371\,m). Purely photometric odometry reduced it to 0.260\,m ($s=1.06$), which is consistent with a smaller influence of the biased depth. We keep the hybrid default, because selecting a variant by its error on the same sequence would bias the comparison.
```

## Limitations – ein Satz
```latex
Open3D is an offline method and was run on a different computer than the other methods, so runtimes are not directly comparable.
```

## Abstract – ein Satz
```latex
Open3D also tracks the entire run and underestimates the distance; the same correction reduces its error by a similar factor.
```

## Conclusion – Satz zum Ergebnis
```latex
The main error lies not in SLAM but in the depth measurement: with corrected depth, the ATE of Open3D also drops, from 0.37 to 0.11\,m.
```

## Folien (Deutsch)
- **Ergebnis:** Open3D verliert kein Bild und erreicht 0,37 m ATE. Der Weg ist rund 10 % zu kurz, mit korrigierter Tiefe sinkt der Fehler auf 0,11 m.
- **Größtes technisches Problem:** Die Posen lagen im Kamera-Frame statt in `base_link`. Gelöst durch die vollständige Umrechnung `T_bc · T · T_bc⁻¹`; seitdem startet die Bahn bei null und der Boden liegt ungefähr bei z = 0.
- **Folie 3, Zelle „Globale Korrektur“:** Posengraph über Fragmente (hier ohne gefundene Schleife).

## Einfach erklärt (für die Präsentation)
1. Open3D vergleicht jedes Bild direkt mit dem nächsten: Es verschiebt die Kamera so lange, bis Farbe und Tiefe beider Bilder zusammenpassen. RTAB-Map nutzt dagegen nur einzelne auffällige Punkte.
2. Je 100 Bilder werden zu einem kleinen 3D-Stück (Fragment). Die Stücke werden danach wie Puzzleteile aneinandergelegt. An den Nahtstellen entstehen kleine Sprünge.
3. Weil die Kamera Entfernungen etwa 10 % zu kurz misst, wird auch der geschätzte Weg zu kurz. Das trifft beide Kameraverfahren und liegt damit am Sensor, nicht am Algorithmus.
4. Open3D sucht auch nach Orten, an denen der Roboter schon war. Auf dem Rückweg schaut die Kamera aber in die Gegenrichtung und sieht andere Flächen, deshalb wird keine Schleife gefunden.

**Wahrscheinliche Fragen**
- *Warum ist Open3D genauer als RTAB-Map?* Gemessen ist nur, dass der Maßstabsfehler kleiner ist (1,10 statt 1,15). Eine Vermutung: Wir nutzen Tiefe nur bis 3,5 m, und der Tiefenfehler ist in der Nähe kleiner. Direkt getestet wurde das für Open3D nicht.
- *Warum nehmt ihr nicht die bessere Variante nur mit Farbe?* Weil wir sonst die Einstellung nach dem Ergebnis auf derselben Fahrt auswählen würden.
- *Ist das echtes SLAM?* Ja, mit Posengraph und Suche nach Loop Closures, aber offline: Es braucht die ganze Aufnahme und 23 Minuten Rechenzeit.
