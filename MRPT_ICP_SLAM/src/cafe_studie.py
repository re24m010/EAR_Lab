"""Wertet Baseline und Parameterstudie auf cafe1-1 mit der gemeinsamen Gruppenmethodik aus (eval_gruppe.py).

  python src/cafe_studie.py --out results/cafe1-1/parameterstudie      (neuer Ordner; nur aggregierte Kennzahlen)
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

from cafe_configs import STUDIE
from cafe_export import dreiwertig, scan_posen, schreibe_tum
from eval_gruppe import bewerte_datei, grid_umrechnen, kartenvergleich, lade_gt_projekt, referenzen
from icp_slam_io import find_map_files, load_grid, sha256_file
from project_config import PROJECT_ROOT, project_path

NAME = "cafe1-1_full"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = (PROJECT_ROOT / a.out).resolve()
    if out.exists():
        raise SystemExit(f"{out} existiert bereits – wird nicht überschrieben")
    idx = pd.read_csv(project_path(f"results/rawlog/{NAME}/{NAME}_index.csv"), float_precision="round_trip")
    ns, odo = idx["stamp_ns"].to_numpy(np.int64), idx[["odom_laser_x", "odom_laser_y", "odom_laser_yaw"]].to_numpy()
    gt, (ref, maske, lo) = lade_gt_projekt(), referenzen()

    def lauf_auswerten(lauf: Path | None, tmp: Path) -> dict:
        name = lauf.name if lauf else "odometrie_laser"
        tum = tmp / f"{name}.tum"
        schreibe_tum(tum, ns, scan_posen(lauf, idx) if lauf else odo, name)
        m, s = bewerte_datei(tum, "laser", gt, "full")
        r = {k: m[k] for k in ("ate2d_rmse_m", "ate2d_max_m", "rpe_t_rmse_m", "rpe_r_rmse_deg", "scale_sim2", "coverage_pct")}
        if lauf:
            k = find_map_files(lauf)
            g = load_grid(k["grid_png"][0], k["grid_limits"][0])
            png = tmp / f"{name}.png"
            Image.fromarray(dreiwertig(g.cells)[::-1]).save(png)
            png.with_suffix(".yaml").write_text(f"image: x\nresolution: 0.05\norigin: [{g.x_min}, {g.y_min}, 0.0]\nnegate: 0\n"
                                                "occupied_thresh: 0.65\nfree_thresh: 0.196\n")
            karte = grid_umrechnen(png, s["A"], lo, maske.shape)
            for n, q in ref.items():
                v = kartenvergleich(karte, q, maske)
                r.update({f"f1_{n}": v["f1"], f"f1_zufall_{n}": v["f1_chance"], f"chamfer_{n}_m": v["chamfer_m"]})
            r["keyframes"] = int(np.loadtxt(lauf / "log_times.txt", ndmin=2)[-1, 1])
            r["sha_trajektorie"] = sha256_file(lauf / "log_estimated_path.txt")
        return r

    varianten = {"baseline": [f"cafe_full_B_run{r}" for r in (1, 2, 3)],
                 **{n: [f"cafe_study_{n}_run{r}" for r in (1, 2)] for n in STUDIE}}
    zeilen = []
    with tempfile.TemporaryDirectory() as d, ThreadPoolExecutor(3) as ex:
        tmp = Path(d)
        zeilen.append({"variante": "radodometrie (kein ICP)", "aenderung": "", "n": 1, **lauf_auswerten(None, tmp)})
        erste = ex.map(lambda v: lauf_auswerten(PROJECT_ROOT / "results/icp_slam" / v[0], tmp), varianten.values())
        for (name, laeufe), r in zip(varianten.items(), erste):
            sha = {sha256_file(PROJECT_ROOT / "results/icp_slam" / q / "log_estimated_path.txt") for q in laeufe}
            r.pop("sha_trajektorie")
            zeilen.append({"variante": name, "aenderung": ", ".join(f"{k}={v}" for k, v in STUDIE.get(name, {}).items()),
                           "n": len(laeufe), "wiederholungen_identisch": len(sha) == 1, **r})
    out.mkdir(parents=True)
    (out / "parameterstudie.json").write_text(json.dumps(zeilen, indent=2, ensure_ascii=False), encoding="utf-8")
    md = ["# Parameterstudie MRPT ICP-SLAM auf cafe1-1", "", "Erzeugt mit `src/cafe_studie.py`; Methodik `src/eval_gruppe.py`.", "",
          "| Variante | Änderung | n | identisch | ATE RMSE [m] | ATE Max [m] | RPE 1 s [m] | RPE 1 s [°] | s | F1 raw | F1 corr | Karteneinträge |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for z in zeilen:
        f = lambda k: f"{z[k]:.3f}" if k in z else "–"
        md.append(f"| {z['variante']} | {z['aenderung'] or '–'} | {z['n']} | {'ja' if z.get('wiederholungen_identisch') else '–'} | "
                  + " | ".join(f(k) for k in ("ate2d_rmse_m", "ate2d_max_m", "rpe_t_rmse_m", "rpe_r_rmse_deg", "scale_sim2", "f1_raw", "f1_corr"))
                  + f" | {z.get('keyframes', '–')} |")
    (out / "parameterstudie.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    sys.exit(main())
