# Paper- und Folientexte zu Open3D (Sameh Arafa)

Alle Zahlen stammen aus dem Hauptlauf und den Studienläufen auf `cafe1-1`, ausgewertet mit der gemeinsamen Auswertung (`eval/run_all.py`) und `eval_study.py`. Zitierschlüssel wie in `paper/references.bib`, neu ist nur `schoeps2019badslam`. Die Texte stehen so in `paper/main.tex` (Stand 02.01.2027).

## Methods – „Compared Methods“, eigener Absatz
```latex
\emph{Open3D}~\cite{zhou2018open3d} is the dense counterpart to RTAB-Map: it uses the same camera but aligns whole images instead of sparse features, so an error common to both points to the sensor. Version~0.19.0 runs as the offline reconstruction system of~\cite{choi2015robust}. Between consecutive images, hybrid RGB-D odometry~\cite{park2017colored} minimizes $E=(1-\lambda)E_\mathrm{photo}+\lambda E_\mathrm{geo}$ with $\lambda=0.968$, the weighted sum of squared intensity and depth differences over pixels with valid depth. Every 100 images form a fragment with its own pose graph, which also contains edges between keyframes. Consecutive fragments are linked by colored ICP~\cite{park2017colored}; all other pairs are tested for loop closures using RANSAC on geometric features. In the pose graph of the fragments, each loop closure has a weight (line process), and edges that contradict the others are discarded~\cite{choi2015robust}. The images are then fused in a TSDF volume with 1.2\,cm voxels. To reduce noise, depth is limited to 3.5\,m and pixels at object edges are removed. These settings were fixed on a 300-image test before the full run; all others are defaults.
```

## Results – „Trajectories“, Absatz
```latex
Open3D also estimates a pose for all 1708 images. Its ATE is 0.37\,m (0.38\,m in a repeated run), or 1.4\% of the path length. Like that of RTAB-Map, its path is too short ($s=1.10$); without the scale error, 0.09\,m would remain. The translational RPE is similar (0.074 versus 0.078\,m), whereas the rotational RPE is higher (1.06\textdegree{} versus 0.60\textdegree); the cause remains open (see Appendix). Processing takes 1370\,s on a server (Xeon, 2.3\,GHz, 4 threads) and 1403\,s on a laptop (Ryzen~9 6900HX), both without a GPU. This is 24 to 25 times the duration of the recording and allows only offline use.
```

## Discussion – „Loop Closure Without Effect“
```latex
In the evaluated Open3D run, the only loop closure candidate links fragments about 6\,m apart according to the ground truth and is correctly discarded. Without the search, the trajectory is unchanged.
```

## Discussion – „Cause of the Scale Error“, Absatz
```latex
Open3D shows the same effect with a different front end. Its geometric term compares depths directly, and its photometric term needs depth for reprojection, so depth that is too short also shortens the estimated translation. With the same correction, the ATE drops from 0.37 to 0.11\,m and the scale to $s=1.01$. Since both methods share the camera and the value of $a$, this supports the sensor as the cause but is not independent evidence. Calibrating the depth distortion also clearly improved direct RGB-D SLAM in~\cite{schoeps2019badslam}. The smaller scale error of Open3D may result from its depth limit of 3.5\,m, which we did not test.
```

## Maps – Absatz zu Open3D
```latex
Open3D reaches an F1 of 0.49 (\fig{fig:maps}). Its map is denser, which raises recall (0.54 versus 0.39) at similar precision (0.45 versus 0.46) but also the chance level (0.25). The margin above chance is thus similar for both methods. Correcting the depth raises F1 only to 0.51, although the trajectory improves clearly. A possible reason is the height drift, which grows from 0.50 to 0.78\,m: it is invisible in the planar ATE but shifts the slice.
```

## Anhang – Parameterstudie, Fragmentgrenzen, Laptop-Lauf
```latex
For Open3D, a repeated run gave an ATE of 0.378 instead of 0.370\,m, as RANSAC is randomized. Fragments of 50 images did not change the ATE (0.371\,m). Odometry with only the photometric term reduced it to 0.260\,m ($s=1.06$), which is consistent with a smaller influence of the biased depth. We keep the hybrid default, because selecting a variant by its error on the same sequence would bias the comparison. Consecutive fragments share no images, so only point cloud registration links them. At 9 of the 17 boundaries, the pose jumps by more than the largest step within a fragment (3.5\,cm), at most by 24\,cm. This does not explain the higher rotational RPE: 1\,s windows with and without a boundary differ little (1.08\textdegree{} versus 1.00\textdegree). The laptop run also provided all 1708 poses but found no loop closure candidate; its accuracy was not evaluated.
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
