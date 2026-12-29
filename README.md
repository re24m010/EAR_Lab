# RTAB-Map auf OpenLORIS-Scene `cafe1-1`

RTAB-Map 0.25.1 (RGB-D), nativ unter Windows und ohne ROS.

## Voraussetzungen
- Windows 10/11, 64 Bit (getestet mit Windows 11, Ryzen 7 7800X3D; keine GPU nötig)
- Python 3.12
- Git, CMake, Visual Studio 2022 Build Tools mit C++ (nur zum Bauen von RTAB-Map)
- Rund 7,5 GB Download für den Datensatz
- Optional: LaTeX mit `latexmk` für das Paper

Python-Pakete stehen in [requirements.txt](requirements.txt).

## Installation
Alle Befehle in PowerShell im Projektordner.

**1. Python-Umgebung und Datensatz**
```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python data\download_openloris.py
```
Liegt der Datensatz schon woanders: `$env:OPENLORIS_DIR = "D:\daten"` (Ordner, der `cafe1-1` enthält).

**2. RTAB-Map bauen** (einmalig; der erste Build dauert lange, weil vcpkg viele Bibliotheken baut)
```powershell
mkdir rtabmap_build\scripts
git clone https://github.com/introlab/rtabmap.git rtabmap_build\rtabmap
git -C rtabmap_build\rtabmap checkout 018eeb2b3dac94ffc5d162f718d15affb594d21b
git -C rtabmap_build\rtabmap apply --ignore-whitespace (Resolve-Path slam\raffael_rtabmap\patches\rtabmap_018eeb2_windows_openloris.patch)
copy slam\raffael_rtabmap\build_windows\*.ps1 rtabmap_build\scripts\
powershell -ExecutionPolicy Bypass -File rtabmap_build\scripts\build.ps1
$env:RTABMAP_BIN = "$PWD\rtabmap_build\build\bin"
```
Bei Build-Fehlern: [bekannte Probleme und Lösungen](slam/raffael_rtabmap/README.md#probleme-unter-windows-und-lösungen).

## Ausführen
```powershell
# SLAM rechnen (ca. 70 s)
.venv\Scripts\python slam\raffael_rtabmap\run_rtabmap.py --out results\raffael_rtabmap --tag full

# Auswerten: alle Tabellen und Abbildungen (ca. 30 s)
.venv\Scripts\python eval\run_all.py
```
Die Auswertung läuft auch ohne gebautes RTAB-Map, weil die SLAM-Ergebnisse im Repo liegen. Mit `--paper` wird zusätzlich das PDF gebaut.

## Ergebnisse
| Lauf | ATE (m) | RPE (m je 1 s) | Maßstab |
|---|---|---|---|
| RTAB-Map | 0,530 | 0,078 | 1,152 |
| RTAB-Map, Tiefe korrigiert | 0,151 | 0,038 | 1,032 |

Alle 1708 Bilder verfolgt. Der Weg ist rund 13 % zu kurz, hauptsächlich weil die Tiefenkamera zu kurz misst.

![Trajektorien](figures/folien/trajektorien_full.png)

Mehr dazu: [Paper](paper/main.pdf), [Folien](slides/praesentation.pptx), alle Werte in [results/_summary/](results/_summary/).
