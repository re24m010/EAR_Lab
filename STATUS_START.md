# Statusbericht zu Beginn (Phase 0, 23.12.2026)

## System
| Punkt | Befund |
|---|---|
| Betriebssystem | Windows 11 Pro, 10.0.26300 |
| CPU / RAM | AMD Ryzen 7 7800X3D (8 Kerne, 16 Threads), 31,2 GB |
| GPU | NVIDIA RTX 4080 SUPER, 16 GB |
| Freier Speicher | 1334 GB |
| Python | mehrere Versionen; Projekt nutzt eine eigene `.venv` (3.12.11, angelegt mit uv) |
| LaTeX | MiKTeX mit pdflatex und latexmk vorhanden |
| Nicht vorhanden | ffmpeg, Docker, 7-Zip (Entpacken über py7zr) |

## Datensatz `cafe1-1` (Desktop)
Vollständig: 1708 Farbbilder, 1708 zugeordnete Tiefenbilder, 2281 Ground-Truth-Posen, `odom.txt`, `sensors.yaml`, `trans_matrix.yaml`. Alle indizierten Dateien existieren (`python data/download_openloris.py --check`). `cafe1-2` lag nur als Archiv vor und wurde nach `data/raw/cafe1-2` entpackt.

## Was vorhanden war
| Ordner | Zustand |
|---|---|
| `RTABMap_OpenLORIS_VSCode/` | RTAB-Map 0.25.1 mit angepasstem `rgbd_dataset`-Werkzeug, **fertig gebaut und lauffähig**. Voller Lauf vom 13.12. (jedes Bild ein Graphknoten, 1529 s) und eine 3-DoF-Variante (Odometrie bricht nach Frame 658 ab, 39 % Abdeckung). |
| `DROIDSLAM_OpenLORIS/` | DROID-SLAM unter Windows lauffähig, volle Sequenz und 300 Frames gerechnet. |
| `SLAM_Comparison/` | Vergleichsskript und englischer Paper-Entwurf; durch die neue Struktur abgelöst. |
| `Desktop/open3d_probelauf` | Sameh: Open3D, nur 300 Frames, keine Punktwolke der ganzen Sequenz. |
| Gruppen-Repo, Branch `Ali` | Datenaufbereitung für MRPT-ICP auf **corridor1-3**, nicht auf cafe1-1. |
| Gruppen-Repo, Branch von Stefan | leer |

## Woran RTAB-Map unter Windows gehangen ist
Aus `README_build_history.md` und den Logs, jeweils gelöst:
1. vcpkg-Bootstrap fand `powershell.exe` nicht (nicht im PATH).
2. CMake fand `psapi.lib` nicht: MSVC-Umgebung fehlte, danach direkt gegen `Psapi.lib` gelinkt.
3. CMake-Export der vcpkg-Include-Pfade abgelehnt: `INSTALL_INTERFACE` entfernt.
4. Paket-ZIP durch noch offene Datei gesperrt.
5. *Neu in dieser Sitzung:* Absturz `0xC00000FD` (Stack Overflow) beim Graph-Export mit mehr als 1000 Knoten. Windows reserviert 1 MB Stack, Linux 8 MB. Gelöst durch Kopien der EXE mit 64 MB Stack-Reserve.

## Fachliche Fehler im bisherigen Stand
| Bisherige Aussage | Befund |
|---|---|
| „173 Loop Closures“ | Verbindungen zwischen fast aufeinanderfolgenden Bildern (Median 1,17 s, maximal 4,67 s Abstand). Es gibt **keine** echte Loop Closure. |
| Skalenfehler nicht auf die Tiefe zurückführbar | Doch: siehe `analysis/depth_bias.py` und Paper, Abschnitt IV. |
| Weglänge 25,5 m gegen 29,3 m Ground Truth | Ground Truth zittert mit 40 Hz; auf 0,5-s-Raster sind es 26,8 m. |
| Kartenschicht bei 0,30 m | Der LiDAR misst in 0,998 m Höhe; für den Vergleich mit Ali und Stefan muss die Schicht dort liegen. |
| Ground Truth beschreibt `base_link` | Sie passt besser zum Laser-Frame, siehe `docs/ANNAHMEN.md`. |
