"""Vergleicht unsere Auswertung (eval_gruppe.py) mit dem Lauf von Raffaels unverändertem ``eval/run_all.py``.

Voraussetzung: Arbeitskopie ``../EAR_Lab_gegenpruefung`` mit Datensatz, ``results/ali_mrpt_icp/`` und fertigem run_all-Lauf.
Verglichen wird dreifach:
  A  unsere gespeicherten Werte (results/cafe1-1/auswertung_baseline.json) gegen die Original-CSV-Dateien (6 gültige Stellen)
  B  Raffaels veröffentlichte Tabellen (git HEAD) gegen dieselben Tabellen aus dem Neulauf (gleiche Umgebung?)
  C  Eingangsdaten: groundtruth.txt und odom.txt des RGB-D-Pakets gegen unsere Extraktion aus der ROS-Bag

  python src/gegenpruefung_vergleich.py --out results/cafe1-1/gegenpruefung      (neuer Ordner)
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import subprocess
import sys

import numpy as np
import pandas as pd

from project_config import PROJECT_ROOT

KOPIE = PROJECT_ROOT.parent / "EAR_Lab_gegenpruefung"
NAME = "ali_mrpt_icp"
REL_TOL = 1e-5      # Original-CSV hat 6 gültige Stellen (Rundung bis 5e-6 relativ)


def zeilen(text: str) -> list[dict]:
    return list(csv.DictReader(io.StringIO(text)))


def zahl(x) -> float | None:
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def rel(a: float, b: float) -> float:
    return abs(a - b) / max(abs(b), 1e-12) if a != b else 0.0


def head(pfad: str) -> str:
    return subprocess.run(["git", "show", f"HEAD:{pfad}"], cwd=KOPIE, capture_output=True, check=True).stdout.decode("utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True)
    out = (PROJECT_ROOT / ap.parse_args().out).resolve()
    if out.exists():
        raise SystemExit(f"{out} existiert bereits – wird nicht überschrieben")
    unsere = json.loads((PROJECT_ROOT / "results/cafe1-1/auswertung_baseline.json").read_text(encoding="utf-8"))
    summ = KOPIE / "results/_summary"
    A = []
    for tag in ("full", "300"):
        z = next(r for r in zeilen((summ / f"trajectories_{tag}.csv").read_text(encoding="utf-8")) if r["name"] == NAME)
        for k, v in unsere[tag].items():
            A.append((f"Trajektorie {tag}", k, v, zahl(z[k])))
    for r in zeilen((summ / "maps.csv").read_text(encoding="utf-8")):
        if r["name"] == NAME:
            for k, v in unsere["karte"][r["reference"]].items():
                A.append((f"Karte {r['reference']}", k, v, zahl(r[k])))
    nur_original = {r["reference"]: {k: float(v) for k, v in r.items() if k.endswith("_reg") or k.startswith("reg_")}
                    for r in zeilen((summ / "maps.csv").read_text(encoding="utf-8")) if r["name"] == NAME}

    B = []
    for datei, schluessel in (("trajectories_full.csv", ["name"]), ("trajectories_300.csv", ["name"]), ("maps.csv", ["name", "reference"]),
                              ("repeats.csv", ["sequence", "config"]), ("slab_sensitivity.csv", ["name", "height_m", "thickness_m", "min_points"])):
        alt = {tuple(r[s] for s in schluessel): r for r in zeilen(head(f"results/_summary/{datei}"))}
        neu = {tuple(r[s] for s in schluessel): r for r in zeilen((summ / datei).read_text(encoding="utf-8"))}
        for key, r in alt.items():
            for k, v in r.items():
                a, b = zahl(v), zahl(neu.get(key, {}).get(k))
                if a is not None:
                    B.append((datei, "/".join(key), k, a, b))

    d = KOPIE / "data/raw/cafe1-1"
    C = {}
    for datei, eigene in (("groundtruth.txt", "gt_tum.txt"), ("odom.txt", "odom_tum.txt")):
        p, q = np.loadtxt(d / datei)[:, :8], np.loadtxt(PROJECT_ROOT / "results/cafe1-1/data" / eigene)
        C[datei] = {"zeilen_paket": len(p), "zeilen_bag": len(q)}
        if len(p) == len(q):
            C[datei] |= {"max_dt_s": float(np.abs(p[:, 0] - q[:, 0]).max()), "max_dpose": float(np.abs(p[:, 1:] - q[:, 1:]).max())}

    a_abw = [r for r in A if r[3] is None or rel(r[2], r[3]) > REL_TOL]
    b_abw = [r for r in B if r[4] is None or (rel(r[4], r[3]) > REL_TOL and abs(r[4] - r[3]) > 1e-9)]
    out.mkdir(parents=True)
    bericht = {"A_unsere_gegen_original": [dict(zip(("bereich", "kennzahl", "unsere", "original"), r)) for r in A],
               "A_abweichungen": len(a_abw), "A_max_rel": max(rel(r[2], r[3]) for r in A if r[3] is not None),
               "B_verglichen": len(B), "B_abweichungen": [dict(zip(("datei", "zeile", "kennzahl", "veroeffentlicht", "neulauf"), r)) for r in b_abw],
               "C_eingangsdaten": C, "nur_original": nur_original}
    (out / "vergleich.json").write_text(json.dumps(bericht, indent=2, ensure_ascii=False), encoding="utf-8")
    print(pd.DataFrame(A, columns=["bereich", "kennzahl", "unsere", "original"]).to_string())
    print(f"A: {len(A)} Werte, {len(a_abw)} Abweichungen, max. rel. {bericht['A_max_rel']:.1e}")
    print(f"B: {len(B)} Werte, {len(b_abw)} Abweichungen")
    for r in b_abw[:25]:
        print("  ", r)
    print("C:", json.dumps(C)), print("nur Original:", json.dumps(nur_original))
    return 0


if __name__ == "__main__":
    sys.exit(main())
