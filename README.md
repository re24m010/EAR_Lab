# RTAB-Map auf OpenLORIS-Scene `cafe1-1`

RTAB-Map 0.25.1 (RGB-D), nativ unter Windows und ohne ROS.

## Voraussetzungen
- Windows 10/11, 64 Bit (getestet mit Windows 11, Ryzen 7 7800X3D; keine GPU nötig)
- Git
- Python 3.12, entweder normal installiert oder über [uv](https://docs.astral.sh/uv/)
- CMake und Visual Studio 2022 Build Tools mit C++ (nur zum Bauen von RTAB-Map)
- Rund 7,5 GB Download für den Datensatz
- Optional: LaTeX mit `latexmk` für das Paper

Python-Pakete stehen in [requirements.txt](requirements.txt).

## Was wo liegen muss
Der Klon kann überall liegen, zum Beispiel auf dem Desktop. Diese drei Teile sind **nicht im Repo** und kommen bei der Installation dazu:

```
Desktop\EAR_Lab\                     <- Projektordner (Klon, Branch raffael)
├── .venv\                           <- Python-Umgebung            (Schritt 2)
├── data\raw\cafe1-1\                <- Datensatz                  (Schritt 3)
│   ├── color\  aligned_depth\
│   ├── color.txt  aligned_depth.txt
│   ├── groundtruth.txt  odom.txt
│   └── sensors.yaml  trans_matrix.yaml
└── rtabmap_build\build\bin\         <- gebautes RTAB-Map          (Schritt 4)
    ├── rtabmap-rgbd_dataset.exe
    ├── rtabmap-export.exe
    └── alle .dll-Dateien
```

Der Datensatz darf stattdessen auch direkt auf dem Desktop liegen (`Desktop\cafe1-1\`), er wird dort automatisch gefunden. Für jeden anderen Ort: `$env:OPENLORIS_DIR = "D:\daten"` (Ordner, der `cafe1-1` enthält).

## Installation
Alle Befehle in PowerShell.

**1. Klonen**
```powershell
cd $HOME\Desktop
git clone -b raffael https://github.com/re24m010/EAR_Lab.git
cd EAR_Lab
```

**2. Python-Umgebung**
```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```
Falls `py` nicht gefunden wird, die erste Zeile durch `uv venv --python 3.12 --seed .venv` ersetzen.

**3. Datensatz** (entfällt, wenn er schon da ist)
```powershell
.venv\Scripts\python data\download_openloris.py
```
Prüfen, ob alles vollständig ist: `.venv\Scripts\python data\download_openloris.py --check`

**4. RTAB-Map bauen** (einmalig; der erste Build dauert lange, weil vcpkg viele Bibliotheken baut)
```powershell
mkdir rtabmap_build\scripts
git clone https://github.com/introlab/rtabmap.git rtabmap_build\rtabmap
git -C rtabmap_build\rtabmap checkout 018eeb2b3dac94ffc5d162f718d15affb594d21b
git -C rtabmap_build\rtabmap apply --ignore-whitespace (Resolve-Path slam\raffael_rtabmap\patches\rtabmap_018eeb2_windows_openloris.patch)
copy slam\raffael_rtabmap\build_windows\*.ps1 rtabmap_build\scripts\
powershell -ExecutionPolicy Bypass -File rtabmap_build\scripts\build.ps1
```
Bei Build-Fehlern: [bekannte Probleme und Lösungen](slam/raffael_rtabmap/README.md#probleme-unter-windows-und-lösungen). Schritt 4 ist nur nötig, um SLAM neu zu rechnen; die Auswertung läuft auch mit den gespeicherten Ergebnissen.

## Ausführen
```powershell
# SLAM rechnen (ca. 70 s), überschreibt die Ergebnisse in results\raffael_rtabmap
.venv\Scripts\python slam\raffael_rtabmap\run_rtabmap.py --out results\raffael_rtabmap --tag full

# Auswerten: alle Tabellen und Abbildungen (ca. 30 s)
.venv\Scripts\python eval\run_all.py

# Folien neu erzeugen, überschreibt die .pptx-Dateien in slides\
.venv\Scripts\python slides\make_media.py
.venv\Scripts\python slides\build_slides.py
.venv\Scripts\python slides\build_rtabmap.py

# Visualizer neu erzeugen (ca. 10 s, braucht den Datensatz)
.venv\Scripts\python visualizer\build_visualizer.py
```
Mit `eval\run_all.py --paper` wird zusätzlich das PDF gebaut.

## Visualizer
Spielt die Fahrt ab und zeigt, wie RTAB-Map die 3D-Karte aufbaut. Nach dem Klonen einfach `visualizer\rtabmap_visualizer.html` per Doppelklick in Edge oder Chrome öffnen, ohne Installation und ohne Datensatz. Ohne Klon: [Datei öffnen](visualizer/rtabmap_visualizer.html), herunterladen und lokal öffnen (GitHub selbst zeigt sie nicht an).

Leertaste: Start/Pause, `1`–`4`: Ansicht, `K`: Originaltiefe/korrigierte Tiefe, `F`: Vollbild, Maus: drehen und zoomen.

Kamerabilder: OpenLORIS-Scene, `cafe1-1` (Shi et al., 2020), [CC BY-ND 4.0](https://creativecommons.org/licenses/by-nd/4.0/), nur verkleinert.

## Open3D (Sameh Arafa)
Open3D 0.19.0 Reconstruction System auf derselben Fahrt, alle 1708 Bilder, kein Ausfall. Installation und Ausführung: [slam/sameh_open3d/README.md](slam/sameh_open3d/README.md). Mehr dazu: [Arbeitsprotokoll](slam/sameh_open3d/docs/ARBEITSPROTOKOLL.md), [Paper- und Folientexte](slam/sameh_open3d/docs/PAPER_TEXTE.md), [Parameterstudie](experiments_sameh/study.md).

| Lauf | ATE (m) | RPE (m je 1 s) | Maßstab |
|---|---|---|---|
| Open3D | 0,370 | 0,074 | 1,103 |
| Open3D, Tiefe korrigiert | 0,106 | 0,041 | 1,013 |

![Karte Open3D über der Referenz](figures/folien/karte_overlay_sameh_open3d.png)

## Ergebnisse RTAB-Map
| Lauf | ATE (m) | RPE (m je 1 s) | Maßstab |
|---|---|---|---|
| RTAB-Map | 0,530 | 0,078 | 1,152 |
| RTAB-Map, Tiefe korrigiert | 0,151 | 0,038 | 1,032 |

Alle 1708 Bilder verfolgt. Der Weg ist rund 13 % zu kurz, hauptsächlich weil die Tiefenkamera zu kurz misst.

![Trajektorien](figures/folien/trajektorien_full.png)

Mehr dazu: [Paper](paper/main.pdf), [Folien](slides/praesentation.pptx), [Folien nur zu RTAB-Map (Entwurf)](slides/praesentation_rtabmap.pptx), alle Werte in [results/_summary/](results/_summary/).
