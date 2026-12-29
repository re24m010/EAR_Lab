# Ergebnisse der Teammitglieder ablegen

Ordner anlegen: `results/sameh_open3d/`, `results/ali_mrpt_icp/` oder `results/stefan_rbpf/`. **Nur Dateien ablegen, nichts am Code ändern.** Gemeinsame Sequenz ist `cafe1-1`, die ganze Fahrt.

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

- **`frame`** sagt, wessen Pose gespeichert ist: `base_link` (Roboter), `laser` oder `d400_color` (Farbkamera, z nach vorne). Ein falscher Eintrag verfälscht die ATE um mehrere Zentimeter.
- Der Weltursprung ist egal, die Auswertung richtet selbst aus. Bitte **nicht** selbst skalieren oder ausrichten.
- Danach `.venv\Scripts\python eval\run_all.py --paper`: Tabellen, Abbildungen und Paper übernehmen die Werte automatisch. Die Folien erzeugt `.venv\Scripts\python slides\build_slides.py` (überschreibt `slides/praesentation.pptx`).
