# Literatur

Alle Einträge wurden über Crossref oder arXiv abgefragt (23.12.2026). Schlüssel wie in `paper/references.bib`.

| Schlüssel | Relevanz für uns |
|---|---|
| shi2020openloris | Datensatz: Plattform, Sensoren, Ground Truth, Vergleichswerte für „Café“ (Odometrie 0,346 m, ORB-SLAM2 RGB-D 0,434 m bei 48,6 % Abdeckung). |
| cadena2016slam | Überblick: SLAM als Schätzproblem, Front-End und Back-End, offene Fragen zur Robustheit. |
| labbe2019rtabmap | RTAB-Map als Gesamtsystem für RGB-D, Stereo und LiDAR. |
| labbe2013appearance | Schleifenerkennung mit Bag of Words und Speicherverwaltung für Echtzeitbetrieb. |
| shi1994good, rublee2011orb | Ecken (GFTT) und ORB-Deskriptoren: Merkmale der RTAB-Map-Odometrie. |
| fischler1981ransac | Robuste Schätzung aus Korrespondenzen mit Ausreißern (PnP). |
| kuemmerle2011g2o, grisetti2010tutorial | Posengraph-Optimierung als nichtlineares Ausgleichsproblem. |
| grisetti2007rbpf, doucet2000rbpf | Rao-Blackwellisiertes Partikelfilter für Grid-SLAM (Stefan). |
| besl1992icp | Iterative Closest Point (Ali). |
| steinbruecker2011rgbd, park2017colored, choi2015robust, zhou2018open3d | Dichte RGB-D-Odometrie, farbige Registrierung, robuste Fragmentoptimierung, Bibliothek (Sameh). |
| teed2021droid | DROID-SLAM, zweites visuelles Verfahren mit derselben Tiefe. |
| murartal2017orbslam2, campos2021orbslam3 | Verworfene Alternativen; ORB-SLAM2 liefert Vergleichswerte im Datensatzpaper. |
| kohlbrecher2011hector | LiDAR-SLAM, auf dem die Ground Truth im Café beruht. |
| sturm2012tum, umeyama1991, zhang2018tutorial, grupp2017evo | ATE und RPE, starre Ausrichtung, Empfehlungen zur Auswertung, Software. |
| filatov2017, filipenko2018 | Kartenmetriken ohne Ground Truth; Vergleich verschiedener SLAM-Systeme im Innenraum. |
| garigipati2022 | Vergleich von LiDAR- und visuellen Verfahren: innen kleinerer RPE der visuellen, LiDAR besser draußen und bei bewegten Objekten. |
| keselman2017realsense, schoeps2020camera, rustler2025stereo | Stereotiefe der RealSense-Kameras; konstanter Disparitätsfehler als systematischer Tiefenfehler; Messvergleich mit D435 (dort eher zu große Tiefen, also anders als bei uns). |
| moravec1985grids | Ursprung der Occupancy Grids. |
| teichman2013clams | Tiefenkalibrierung aus SLAM-Daten: Vorbild für den Ausblick. |
| saputra2018dynamic | SLAM in dynamischen Szenen. |
