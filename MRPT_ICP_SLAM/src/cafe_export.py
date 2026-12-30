"""Exportiert einen icp-slam-Lauf auf cafe1-1 im Ablageformat der Gruppe (docs/ERGEBNISSE_ABLEGEN.md, Raffael).

* trajectory_full.tum / trajectory_300.tum: Laserpose je Scan (Schritt 2k+1, nach Verarbeitung des Scans) im
  MRPT-Kartenframe, Original-Zeitstempel der Bag, nicht ausgerichtet und nicht skaliert.
* grid_full.png/.yaml: Occupancy Grid im selben Weltrahmen (ROS map_server, 0,05 m, +y oben), dreiwertig:
  belegt (0) bei p(belegt) > 0,5, frei (254) bei p(belegt) < 0,5, unbeobachtet (205).
  Grund: MRPT speichert Wahrscheinlichkeiten; bei wenigen Keyframes erreichen Wandzellen die Schwelle 0,65 des
  map_server teils nicht und gingen sonst verloren (Anzahl steht in export_info.json).
* meta.json: Pflichtfelder der Gruppe.

  python src/cafe_export.py --run results/icp_slam/cafe_full_B_run1 --name cafe1-1_full --out results/ali_mrpt_icp
"""

from __future__ import annotations

import argparse
import json
import platform
import re
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import numpy as np
import pandas as pd

from extract_data import ns_to_tum_time
from icp_slam_io import find_map_files, load_grid, load_step_log, sha256_file
from project_config import PROJECT_ROOT, load_config, project_path


def scan_posen(lauf: Path, index: pd.DataFrame) -> np.ndarray:
    est = load_step_log(lauf / "log_estimated_path.txt")
    if len(est) != 2 * len(index):
        raise ValueError(f"{len(est)} Schritte, erwartet {2 * len(index)}")
    return est[1::2, 1:]


def schreibe_tum(pfad: Path, stamp_ns: np.ndarray, posen: np.ndarray, kopf: str) -> None:
    with open(pfad, "w", encoding="utf-8", newline="\n") as f:
        f.write(f"# {kopf}\n")
        for t, (x, y, g) in zip(ns_to_tum_time(stamp_ns), posen):
            f.write(f"{t} {x:.6f} {y:.6f} 0.000000 0.000000000 0.000000000 {np.sin(g / 2):.9f} {np.cos(g / 2):.9f}\n")


def dreiwertig(cells: np.ndarray) -> np.ndarray:
    """MRPT-Zellwerte (1 = frei, 0 = belegt) -> map_server-Grauwerte; Zeile 0 bleibt y_min."""
    px = np.rint(cells * 255.0)
    bild = np.full(px.shape, 205, np.uint8)
    bild[px < 127], bild[px > 128] = 0, 254
    return bild


def cpu_name() -> str:
    r = subprocess.run(["powershell", "-NoProfile", "-Command",
                        "$c=Get-CimInstance Win32_Processor; \"$($c.Name.Trim()), $($c.NumberOfCores) Kerne\""],
                       capture_output=True, text=True)
    return r.stdout.strip() or platform.processor()


def main() -> int:
    from PIL import Image
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    lauf, out = (PROJECT_ROOT / a.run).resolve(), (PROJECT_ROOT / a.out).resolve()
    if out.exists():
        raise SystemExit(f"{out} existiert bereits – wird nicht überschrieben")
    if not json.loads((lauf / "pruefung_lauf.json").read_text(encoding="utf-8"))["all_ok"]:
        raise SystemExit("Lauf ist nicht vollständig geprüft")
    meta = json.loads((lauf / "run_meta.json").read_text(encoding="utf-8"))
    z = load_config(PROJECT_ROOT / "config" / "dataset_cafe1-1.json")["common_time_range_s"]
    idx = pd.read_csv(project_path(f"results/rawlog/{a.name}/{a.name}_index.csv"), float_precision="round_trip")
    ns, posen = idx["stamp_ns"].to_numpy(np.int64), scan_posen(lauf, idx)
    start, ende, ende300 = (int(Decimal(z[k]) * 10**9) for k in ("start", "end", "end_300"))
    if ns[0] < start or ns[-1] > ende:
        raise SystemExit("Posen außerhalb des gemeinsamen Zeitbereichs")

    karte = find_map_files(lauf)
    grid = load_grid(karte["grid_png"][0], karte["grid_limits"][0])
    if abs(grid.resolution_x - 0.05) > 1e-6 or abs(grid.resolution_y - 0.05) > 1e-6:
        raise SystemExit("Grid-Auflösung ist nicht 0,05 m")
    bild = dreiwertig(grid.cells)
    konsole = (lauf / "run_console.txt").read_text(encoding="utf-8")
    zeiten = np.loadtxt(lauf / "log_times.txt", ndmin=2)[:, 0]

    out.mkdir(parents=True)
    kopf = "timestamp x y z qx qy qz qw (MRPT ICP-SLAM, Laserpose, MRPT-Kartenframe)"
    schreibe_tum(out / "trajectory_full.tum", ns, posen, kopf)
    k = ns <= ende300
    schreibe_tum(out / "trajectory_300.tum", ns[k], posen[k], kopf)
    Image.fromarray(bild[::-1]).save(out / "grid_full.png")
    (out / "grid_full.yaml").write_text(
        f"image: grid_full.png\nresolution: 0.05\norigin: [{grid.x_min:.3f}, {grid.y_min:.3f}, 0.0]\nnegate: 0\n"
        "occupied_thresh: 0.65\nfree_thresh: 0.196\n", encoding="utf-8", newline="\n")
    abgabe = {"label": "MRPT ICP", "sensor": "2D-LiDAR", "frame": "laser", "member": "Ali",
              "runtime_s": meta["wall_time_s"], "hardware": cpu_name(), "tracking_losses": 0,
              "note": "MRPT 2.14.12 icp-slam (Windows, ohne ROS), offizielle icp-slam_demo_classic.ini + Occupancy Grid 0,05 m; "
                      "Radodometrie als Startwert; runtime_s ohne 3D-Anzeige; tracking_losses = Scans ohne Pose"}
    (out / "meta.json").write_text(json.dumps(abgabe, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    p_belegt = 1 - grid.cells
    info = {"lauf": a.run, "posen_full": int(len(ns)), "posen_300": int(k.sum()),
            "t_erste_ns": int(ns[0]), "t_letzte_ns": int(ns[-1]), "t_letzte_300_ns": int(ns[k][-1]),
            "grid": {"form_hw": list(bild.shape), "belegt": int((bild == 0).sum()), "frei": int((bild == 254).sum()),
                     "belegt_bei_schwelle_0.65": int((p_belegt > 0.65).sum())},
            "kartenaufbau_summe_ms": float(zeiten.sum()), "kartenaufbau_max_ms": float(zeiten.max()),
            "warnungen": len(re.findall(r"\|WARN", konsole)),
            "sha256": {p.name: sha256_file(p) for p in sorted(out.iterdir())}}
    (out / "export_info.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({**abgabe, **info}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
