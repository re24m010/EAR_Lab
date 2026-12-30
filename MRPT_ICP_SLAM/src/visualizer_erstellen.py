"""Interaktiver Visualizer der Roboterfahrt auf cafe1-1 (eine HTML-Datei, läuft ohne Installation im Browser).

Enthält ausschließlich gemessene bzw. berechnete Daten dieses Projekts, nichts wird simuliert oder interpoliert:
  * Laserscans aus der ROS-Bag (720 Strahlen je Scan, gerundet auf 1 mm),
  * ICP-Posen, Zeitpunkte der ICP-Korrekturen und Karteneinträge aus dem Lauf cafe_full_B_run1 (Konsolenprotokoll),
  * Ground Truth mit identischen Zeitstempeln, Radodometrie im Laser-Frame,
  * fertiges Occupancy Grid (results/ali_mrpt_icp).
ICP-Bahn und Radodometrie sind wie in der Gruppenauswertung starr (SE(2), ohne Skalierung) auf die Ground Truth ausgerichtet;
Scans und Karte werden mit derselben Transformation wie die ICP-Bahn gezeichnet.

Die Ausgabe enthält abgeleitete Datensatzdaten (CC BY-ND 4.0) und bleibt lokal.

  python src/visualizer_erstellen.py      -> visualizer/cafe1-1_mrpt_icp.html
"""

from __future__ import annotations

import base64
import io
import json
import re
import sys

import numpy as np
import pandas as pd
from PIL import Image

from cafe_export import scan_posen
from dataset import load_scans
from eval_gruppe import SEQ_T1, auswerten, lade_gt_projekt
from icp_slam_io import find_map_files, load_grid
from project_config import PROJECT_ROOT, project_path
from transforms import wrap_angle

LAUF = PROJECT_ROOT / "results/icp_slam/cafe_full_B_run1"
NAME = "cafe1-1_full"
MAX_KARTE = 30.0        # maxDistanceInsertion der Konfiguration


def b64(a: np.ndarray, typ: str) -> str:
    return base64.b64encode(np.ascontiguousarray(a, dtype=typ).tobytes()).decode()


def protokoll() -> tuple[list[int], list[list[float]]]:
    """(Scanindizes der Karteneinträge, [Scanindex, Güte in %] der ICP-Korrekturen); Schritt 2k+1 = Scan k."""
    schritt, karte, icp = 0, [], []
    for z in (LAUF / "run_console.txt").read_text(encoding="utf-8").splitlines():
        if "Map building executed" in z:
            schritt += 1
        elif "Updating map from pose" in z:
            karte.append((schritt - 1) // 2)
        elif m := re.search(r"Fit:([\d.]+)%", z):
            icp.append([(schritt - 1) // 2, min(float(m[1]), 100.0)])
    return karte, icp


def ausgerichtet(p: np.ndarray, A: np.ndarray) -> np.ndarray:
    return np.c_[p[:, :2] @ A[:2, :2].T + A[:2, 2], wrap_angle(p[:, 2] + np.arctan2(A[1, 0], A[0, 0]))]


def main() -> int:
    idx = pd.read_csv(project_path(f"results/rawlog/{NAME}/{NAME}_index.csv"), float_precision="round_trip")
    sel, ns = idx["scan_index"].to_numpy(), idx["stamp_ns"].to_numpy(np.int64)
    scans = load_scans(project_path("results/cafe1-1/data"))
    gueltig = scans.valid_mask()[sel]
    r = np.where(gueltig, scans.ranges[sel], 0.0)
    assert np.array_equal(scans.stamp_ns[sel], ns)

    t_gt, gt = lade_gt_projekt()
    t = ns * 1e-9
    j = np.searchsorted(t_gt, t - 1e-4)
    assert np.abs(t_gt[j] - t).max() < 1e-6, "Ground Truth muss zu jedem Scan einen gleichen Zeitstempel haben"
    icp = scan_posen(LAUF, idx)
    odo = idx[["odom_laser_x", "odom_laser_y", "odom_laser_yaw"]].to_numpy()
    m_icp, s_icp = auswerten(t_gt, gt, t, icp, SEQ_T1)
    m_odo, s_odo = auswerten(t_gt, gt, t, odo, SEQ_T1)
    soll = json.loads((PROJECT_ROOT / "results/cafe1-1/auswertung_baseline.json").read_text(encoding="utf-8"))["full"]
    assert abs(m_icp["ate2d_rmse_m"] - soll["ate2d_rmse_m"]) < 1e-6 and len(s_icp["fehler"]) == len(t)

    karte, korrektur = protokoll()
    k = find_map_files(LAUF)
    grid = load_grid(k["grid_png"][0], k["grid_limits"][0])

    # Kontrolle: Punkte der 26 eingetragenen Scans gegen das fertige MRPT-Grid (MRPT-Kartenframe)
    belegt = np.rint(grid.cells * 255) < 127
    treffer = np.zeros_like(belegt)
    for i in karte:
        ok = gueltig[i] & (r[i] < MAX_KARTE)
        w = icp[i, 2] + scans.angles[ok]
        treffer[np.floor((icp[i, 1] + r[i][ok] * np.sin(w) - grid.y_min) / 0.05).astype(int),
                np.floor((icp[i, 0] + r[i][ok] * np.cos(w) - grid.x_min) / 0.05).astype(int)] = True
    anteil = float((belegt & treffer).sum() / belegt.sum())
    nachbar = np.zeros_like(treffer)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            nachbar |= np.roll(treffer, (dy, dx), (0, 1))
    anteil1 = float((belegt & nachbar).sum() / belegt.sum())

    px = np.rint(grid.cells * 255)[::-1]
    rgba = np.zeros((*px.shape, 4), np.uint8)
    rgba[px < 127] = (20, 50, 60, 255)
    rgba[px > 128] = (255, 255, 255, 255)
    puffer = io.BytesIO()
    Image.fromarray(rgba).save(puffer, "PNG", optimize=True)

    schritt_gt = np.linalg.norm(np.diff(gt[:, :2], axis=0), axis=1)
    sprung = int(np.argmax(schritt_gt)) + 1
    A = s_icp["A"]
    daten = {
        "n": len(t), "strahlen": r.shape[1], "winkel0": float(scans.angles[0]), "dwinkel": float(scans.angles[1] - scans.angles[0]),
        "maxKarte": MAX_KARTE, "karte": karte, "icp": korrektur,
        "ate": m_icp["ate2d_rmse_m"], "ateOdo": m_odo["ate2d_rmse_m"], "sprung": float(t_gt[sprung] - t[0]), "sprungCm": float(100 * schritt_gt[sprung - 1]),
        "wende": float(t[int(np.argmax(gt[j, 0]))] - t[0]),
        "A": [float(v) for v in (A[0, 0], A[1, 0], A[0, 2], A[1, 2])],
        "grid": {"png": base64.b64encode(puffer.getvalue()).decode(), "x": grid.x_min, "y": grid.y_min, "w": grid.x_max - grid.x_min, "h": grid.y_max - grid.y_min},
        "t": b64(t - t[0], "<f4"), "r": b64(np.rint(r * 1000), "<u2"),
        "pIcp": b64(ausgerichtet(icp, A), "<f4"), "pGt": b64(gt[j], "<f4"), "pOdo": b64(ausgerichtet(odo, s_odo["A"]), "<f4"),
        "eIcp": b64(s_icp["fehler"], "<f4"), "eOdo": b64(s_odo["fehler"], "<f4")}
    vorlage = (PROJECT_ROOT / "visualizer/vorlage.html").read_text(encoding="utf-8")
    assert vorlage.count("/*DATEN*/null") == 1
    ziel = PROJECT_ROOT / "visualizer/cafe1-1_mrpt_icp.html"
    ziel.write_text(vorlage.replace("/*DATEN*/null", json.dumps(daten, separators=(",", ":"))), encoding="utf-8", newline="\n")
    print(f"{ziel} ({ziel.stat().st_size / 1e6:.1f} MB)")
    print(f"{len(t)} Scans, {len(karte)} Karteneinträge, {len(korrektur)} ICP-Korrekturen, ATE {m_icp['ate2d_rmse_m']:.4f} m, "
          f"Radodometrie {m_odo['ate2d_rmse_m']:.4f} m")
    print(f"Kontrolle Kartenaufbau: {100 * anteil:.1f} % der belegten Zellen des MRPT-Grids werden von den {len(karte)} Scans getroffen, "
          f"{100 * anteil1:.1f} % mit einer Zelle Toleranz")
    return 0


if __name__ == "__main__":
    sys.exit(main())
