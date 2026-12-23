# DROID-SLAM (Zusatzvergleich, kein Pflichtverfahren)

Zweck: ein zweites visuelles Verfahren mit derselben Tiefe, um Verfahrens- von Sensorfehlern zu trennen. Der Lauf stammt vom 14.12.2026 (RTX 4080 SUPER, 93 s) und wurde nicht wiederholt; Ergebnisse unter `results/raffael_droidslam/`.

- `README_original_en.md`: Installation, Windows-Korrekturen, Parameter. **Die ATE- und RPE-Werte dort sind veraltet** (anderer Bezugspunkt der Ground Truth); gültig ist `results/_summary/trajectories_full.csv`.
- `droid_2dfd39f_windows.patch`: Änderungen gegenüber princeton-vl/DROID-SLAM, Commit `2dfd39f`.
- `scripts/`: Build- und Laufskripte. Sie erwarten die Ordnerstruktur des lokalen Ordners `DROIDSLAM_OpenLORIS/` (nicht im Repo).
