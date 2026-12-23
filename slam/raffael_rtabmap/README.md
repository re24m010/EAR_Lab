# RTAB-Map 0.25.1 unter Windows ohne ROS

## Dateien
| Datei | Zweck |
|---|---|
| `run_rtabmap.py` | ein Lauf: Daten vorbereiten, SLAM, Trajektorie, Punktwolke, Kennzahlen |
| `run_study.py` | Parameterstudie mit Wiederholungen nach `experiments/` |
| `configs.json` | alle Konfigurationen als Abweichung vom Standard, mit Begründung |
| `patches/rtabmap_018eeb2_windows_openloris.patch` | Änderungen am RTAB-Map-Quellcode |
| `build_windows/` | Build-Skripte |

## Bauen (einmalig; der erste Build lädt und baut viele Bibliotheken über vcpkg)
Voraussetzungen: Visual Studio 2022 Build Tools (C++), CMake, Git.

```powershell
mkdir rtabmap_build\scripts
git clone https://github.com/introlab/rtabmap.git rtabmap_build\rtabmap
git -C rtabmap_build\rtabmap checkout 018eeb2b3dac94ffc5d162f718d15affb594d21b
git -C rtabmap_build\rtabmap apply --ignore-whitespace (Resolve-Path slam\raffael_rtabmap\patches\rtabmap_018eeb2_windows_openloris.patch)
copy slam\raffael_rtabmap\build_windows\*.ps1 rtabmap_build\scripts\
powershell -ExecutionPolicy Bypass -File rtabmap_build\scripts\build.ps1
$env:RTABMAP_BIN = "$PWD\rtabmap_build\build\bin"
```

`RTABMAP_BIN` muss auf den Ordner mit `rtabmap-rgbd_dataset.exe` und `rtabmap-export.exe` zeigen. Ohne die Variable wird `RTABMap_OpenLORIS_VSCode/build/bin` verwendet.

Geprüft: Der Patch lässt sich auf den genannten Commit anwenden. Die vorhandenen Programme wurden mit denselben Skripten gebaut. Ein vollständiger Neubau auf einem leeren Rechner wurde **nicht** getestet.

## Ausführen
```powershell
.venv\Scripts\python slam\raffael_rtabmap\run_rtabmap.py --out results\raffael_rtabmap --tag full
.venv\Scripts\python slam\raffael_rtabmap\run_rtabmap.py --out results\raffael_rtabmap --tag 300 --frames 300
.venv\Scripts\python slam\raffael_rtabmap\run_study.py --configs default noloop maxdepth4 --repeats 2 --jobs 4
```
Der volle Lauf braucht auf einem Ryzen 7 7800X3D 69 s (40 ms je Bild) ohne GPU.

## Probleme unter Windows und Lösungen
| Problem | Lösung |
|---|---|
| vcpkg-Bootstrap findet `powershell.exe` nicht | Pfad nur für den Build-Prozess ergänzt |
| `psapi.lib` nicht gefunden | MSVC-Umgebung über `VsDevCmd.bat` laden, direkt gegen `Psapi.lib` linken |
| CMake lehnt den Export der vcpkg-Pfade ab | `INSTALL_INTERFACE` der Abhängigkeiten entfernt |
| Werkzeug kennt nur TUM/EuRoC-Kalibrierungen | OpenLORIS-Intrinsik, `--max_frames`, `--openloris_local_transform` ergänzt |
| Absturz `0xC00000FD` beim Graph-Export mit über 1000 Knoten | Windows reserviert 1 MB Stack (Linux 8 MB); Kopie der EXE mit 64 MB Stack-Reserve |
| Exportierte Posen gedreht | `rgbd_dataset` schreibt Format 1 in Kamerakonvention; Drehung wird exakt zurückgerechnet |
| Konsolenlog endet vor dem letzten Bild | Kennzahlen kommen aus der Datenbank |
| Verlorene Bilder fehlen in der Datenbank | Verluste = Bilder ohne Pose, nicht „0 Inlier“ |
