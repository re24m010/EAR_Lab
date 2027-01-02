# Open3D auf OpenLORIS-Scene `cafe1-1`

Open3D 0.19.0 Reconstruction System (Choi et al. 2015), RGB-D, offline, ohne ROS und ohne GPU. Teilprojekt von Sameh Arafa.

## Voraussetzungen
- Windows 10/11 oder Linux, Python 3.12 (Open3D 0.19.0 gibt es nicht für neuere Versionen), Git, 8 GB RAM, rund 20 GB Speicher
- Datensatz wie im Branch `raffael`: `data\raw\cafe1-1\`
- Getestet unter Windows 11 (Ryzen 9 6900HX, nur CPU): volle Fahrt in 1403 s; unter Linux (Xeon, 4 Threads) in 1370 s

## Installation (PowerShell, im Projektordner)
```powershell
py -3.12 -m venv .venv_open3d
.venv_open3d\Scripts\python -m pip install -r slam\sameh_open3d\requirements.txt
git clone --depth 1 --branch v0.19.0 https://github.com/isl-org/Open3D.git open3d_src
```
Die Beispielskripte werden in `open3d_src\examples\python` oder `%USERPROFILE%\SLAM\Open3D\examples\python` gesucht, sonst `OPEN3D_EXAMPLES` setzen.

**Nicht ändern:** Open3D 0.20.0 lieferte leere Karten, OpenCV 5.1 stürzte in `findEssentialMat` ab. Beides fängt das Skript ab.

## Ausführen
```powershell
# Hauptlauf und 300-Bilder-Lauf
.venv_open3d\Scripts\python slam\sameh_open3d\run_open3d.py --out results\sameh_open3d --tag full
.venv_open3d\Scripts\python slam\sameh_open3d\run_open3d.py --out results\sameh_open3d --tag 300 --frames 300
# Diagnoselauf mit korrigierter Tiefe
.venv_open3d\Scripts\python slam\sameh_open3d\run_open3d.py --out results\sameh_open3d_corr --config depthcorr --tag full
# Auswertung mit der gemeinsamen Umgebung des Branches raffael
.venv\Scripts\python eval\run_all.py
.venv\Scripts\python slam\sameh_open3d\eval_study.py
.venv\Scripts\python slam\sameh_open3d\plot_open3d.py
```
Alle Konfigurationen stehen in `configs.json`. Für `results\sameh_open3d_corr` sind in `eval/common.py` zwei Zeilen ergänzt (Name und Linienstil); im Branch `raffael` fehlen sie noch: `git apply slam/sameh_open3d/eval_open3d_corr.patch`.

## Ablauf
1. **Vorbereiten:** Farbe und Tiefe zuordnen (höchstens 20 ms), Tiefenpixel an Kanten entfernen.
2. **Fragmente:** je 100 Bilder; RGB-D-Odometrie zwischen Nachbarbildern, Loop Closure zwischen Schlüsselbildern (jedes 5.), Posengraph.
3. **Registrieren:** benachbarte Fragmente mit farbigem ICP, alle übrigen Paare mit FPFH-Merkmalen und RANSAC (mögliche Loop Closures), Posengraph.
4. **Verfeinern und fusionieren:** farbiges ICP in drei Stufen, danach TSDF-Volumen.
5. **Export:** Posen und Punktwolke in `base_link`, `T_base0_base(i) = T_bc · T_cam0_cam(i) · T_bc⁻¹`.

## Ergebnisse
Siehe [docs/ARBEITSPROTOKOLL.md](docs/ARBEITSPROTOKOLL.md) und [docs/PAPER_TEXTE.md](docs/PAPER_TEXTE.md).
