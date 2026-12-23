# EAR Lab: Vergleich von vier SLAM-Verfahren auf OpenLORIS `cafe1-1`

Vergleich von RTAB-Map (Raffael), Open3D (Sameh), MRPT ICP (Ali) und RBPF (Stefan) auf derselben Sequenz: Trajektorie gegen Ground Truth, Karte gegen Referenzkarte, Interpretation im Kontext der Theorie.

**Stand:** RTAB-Map vollständig. Von Open3D liegt ein 300-Frame-Lauf vor, MRPT ICP und RBPF fehlen noch. Die Auswertung läuft auch ohne diese Daten.

## Schnellstart (Windows, PowerShell, im Projektordner)
Voraussetzung: Python 3.12.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python data\download_openloris.py
.venv\Scripts\python eval\run_all.py
```

- Der Download umfasst 7,5 GB. Liegt `cafe1-1` schon auf dem Desktop, wird es dort gefunden; ein anderer Ort geht mit `$env:OPENLORIS_DIR = "D:\daten"` (Ordner, der `cafe1-1` enthält).
- `run_all.py` erzeugt alle Tabellen und Abbildungen neu (ca. 30 s). Mit `--analysis` rechnet es auch die Ursachenanalysen neu (braucht zusätzlich `cafe1-2`), mit `--paper` das PDF (braucht LaTeX mit `latexmk`).

SLAM selbst ausführen: [slam/raffael_rtabmap/README.md](slam/raffael_rtabmap/README.md).

## So legt ihr eure Ergebnisse ab
Ordner anlegen: `results/sameh_open3d/`, `results/ali_mrpt_icp/` oder `results/stefan_rbpf/`. **Nur Dateien ablegen, nichts am Code ändern.**

| Datei | Pflicht | Inhalt |
|---|---|---|
| `trajectory_full.tum` | ja | ganze Sequenz `cafe1-1`, eine Zeile je Pose: `t x y z qx qy qz qw`, Leerzeichen, **Originalzeitstempel** (1560004885,4… s), Meter, kein Kopf oder mit `#` |
| `trajectory_300.tum` | ja | dasselbe für die ersten 300 Farbbilder (t ≤ 1560004895,41) |
| `pointcloud.ply` | Open3D | Punktwolke im **selben Weltrahmen** wie `trajectory_full.tum`, Meter |
| `grid_full.png` + `grid_full.yaml` | LiDAR | Occupancy Grid im ROS-`map_server`-Format, 5 cm, im selben Weltrahmen wie die Trajektorie |
| `meta.json` | ja | siehe unten |

```json
{
  "label": "MRPT ICP",
  "sensor": "2D-LiDAR",
  "frame": "laser",
  "runtime_s": 123.4,
  "hardware": "CPU-Modell, Kerne",
  "tracking_losses": 0,
  "note": "Version und wichtigste Parameter"
}
```

- **`frame`** sagt, wessen Pose ihr gespeichert habt: `base_link` (Roboter), `laser` oder `d400_color` (Farbkamera, z nach vorne). Ein falscher Eintrag verfälscht die ATE um mehrere Zentimeter.
- Der Weltursprung ist egal, die Auswertung richtet selbst aus. Bitte **nicht** selbst skalieren oder ausrichten.
- Danach `.venv\Scripts\python eval\run_all.py`: Tabellen, Abbildungen und Paper übernehmen eure Werte automatisch.

## Ordner
| Ordner | Inhalt |
|---|---|
| `data/` | Datensatzbeschreibung, Download, Lesefunktionen (Rohdaten nicht im Repo) |
| `slam/` | SLAM-Code je Verfahren: `raffael_rtabmap/`, `raffael_droidslam/` (Zusatzvergleich) |
| `experiments/` | Einzelläufe der Parameterstudie |
| `analysis/` | Ursachenanalysen: Tiefenfehler, Ground-Truth-Frame, Wiederbesuche |
| `results/` | Ergebnisse je Verfahren; `_summary/` CSV-Tabellen, `_reference/` Referenzkarte |
| `eval/` | Auswertungs-Toolbox, Einstieg `run_all.py` |
| `figures/` | Abbildungen für das englische Paper (PDF, PNG, 300 dpi); `figures/folien/` dieselben auf Deutsch für die Folien |
| `paper/`, `slides/` | LaTeX-Paper (Englisch), Präsentation (Deutsch) |
| `docs/` | Annahmen, Methodenwahl, Auswertungsmethodik, Literatur |
| `_archive/` | überholte Versuche (nicht im Repo) |

Nicht im Repo, nur lokal: `RTABMap_OpenLORIS_VSCode/` (gebautes RTAB-Map), `DROIDSLAM_OpenLORIS/`, `SLAM_Comparison/` (alter Stand).

## Lizenzen
Datensatz: CC BY-ND 4.0. RTAB-Map und DROID-SLAM: BSD-3-Klausel. Der Patch in `slam/raffael_rtabmap/patches/` steht unter der Lizenz von RTAB-Map.
