"""Schreibt einen Block von corridor1-3-Laserscans als MRPT-Rawlog im Observations-only-Format.

Hintergrund (documentation/mrpt_setup.md, Abschnitte 9.8 und 10): Das über den
RawLogViewer-CARMEN-Import erzeugte Rawlog (Actions/SF-Format) enthält Odometrie-
Aktionen ohne Zeitstempel; icp-slam 2.14.12 bricht damit ab
(``CMetricMapBuilderICP.cpp:145``). Der Windows-Build enthält weder Python-Bindings
noch ein Programm, das Scans/Odometrie aus Python-Daten in ein Rawlog schreibt.
Daher schreibt dieses Skript das Binärformat selbst (``mrpt_rawlog_format.py``).

Inhalt (keine erzeugten Messwerte, gleiche Datengrundlage wie ``carmen_export.py``):

* Auswahl der Scans wie im CARMEN-Export: ab dem ersten Scan innerhalb der
  Odometrie-Zeitspanne, keine Extrapolation.
* Pro Scan zwei Beobachtungen in dieser Reihenfolge, beide mit dem
  **Original-Zeitstempel des Scans** (Bag-Header, auf 100 ns abgeschnitten):
  1. ``CObservationOdometry`` (Label ``ODOMETRY``): **absolute** Odometriepose im
     Laser-Frame, wie MRPT sie erwartet (``CRobot2DPoseEstimator::processUpdateNewOdometry``:
     „newGlobalOdometry“). Werte identisch zum validierten CARMEN-Export:
     /odom (20 Hz) SE(2)-interpoliert auf den Scanzeitpunkt, ⊕ T_base_laser.
     Ohne Encoder und ohne Geschwindigkeiten (MRPT extrapoliert dann nicht).
  2. ``CObservation2DRangeScan`` (Label ``LASER``): die 720 Originalstrahlen als
     float32. ``aperture`` = Winkelschritt · 719, ``rightToLeft`` = true. Der MRPT-
     Strahlenfächer ist symmetrisch um 0; der Originalfächer reicht von −90° bis
     +89,75° (Mitte −0,125°). Die Sensorpose ist deshalb eine reine Drehung um
     (angle_min + angle_max)/2 = −0,125°; damit liegt jeder Strahl exakt auf seinem
     Originalwinkel. Translation 0: Die Posen beschreiben den Laser-Frame
     (GT-Interpretation „laser“). Es gibt keinen zusätzlichen Strahl.
     Ungültige Strahlen (+inf bzw. außerhalb [range_min, range_max]) erhalten
     Gültigkeit 0; als Zahlenwert wird ``maxRange`` eingetragen (wie beim CARMEN-
     Import), MRPT wertet ihn wegen der Gültigkeit 0 nicht aus.

Ausgaben (neuer Ordner, wird nicht überschrieben): ``<name>.rawlog`` (gzip),
``<name>_index.csv`` (Zuordnung Scan ↔ Schritt ↔ Zeit ↔ Odometrie), ``<name>_meta.json``.

Aufruf:
  python src/rawlog_obs_writer.py --count 20 --name corridor1-3_obs20
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime

import numpy as np
import pandas as pd

from dataset import gt_pose_for_scans, load_poses, load_scans, load_tf_static, lookup_static, odom_se2
from mrpt_rawlog_format import (KLASSE_ODOMETRIE, KLASSE_SCAN, VERSION, ns_zu_ticks, odometrie_bytes,
                                scan_bytes, schreibe_gzip)
from project_config import DEFAULT_CONFIG, load_config, project_path
from transforms import interpolate_se2, se2_compose, wrap_angle

LABEL_LASER = "LASER"
LABEL_ODOMETRIE = "ODOMETRY"
MAX_WINKELFEHLER_RAD = 1e-6


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", default=str(DEFAULT_CONFIG))
    ap.add_argument("--count", type=int, required=True, help="Anzahl der Scans")
    ap.add_argument("--start-index", type=int, default=None,
                    help="erster Scan (Standard: erster Scan innerhalb der Odometrie-Zeitspanne)")
    ap.add_argument("--name", required=True)
    ap.add_argument("--out-dir", default=None, help="Standard: results/rawlog/<name>")
    args = ap.parse_args()

    cfg = load_config(args.config)
    data_dir = project_path(cfg["output"]["data_dir"])
    out_dir = project_path(args.out_dir or f"results/rawlog/{args.name}")
    if out_dir.exists():
        raise SystemExit(f"{out_dir} existiert bereits – vorhandene Ergebnisse werden nicht überschrieben")

    scans = load_scans(data_dir)
    odom = load_poses(data_dir, "odom")
    gt = load_poses(data_dir, "gt")
    ext = lookup_static(load_tf_static(data_dir), cfg["frames"]["base"], cfg["frames"]["laser"]).se2()

    # --- Scanauswahl (gleiche Regel wie carmen_export.py)
    t_scan = scans.stamp_ns
    o_ns = odom["stamp_ns"].to_numpy()
    abgedeckt = (t_scan >= o_ns[0]) & (t_scan <= o_ns[-1])
    start = int(np.argmax(abgedeckt)) if args.start_index is None else args.start_index
    sel = np.arange(start, start + args.count)
    if sel[-1] >= len(t_scan) or not abgedeckt[sel].all():
        raise SystemExit(f"Auswahl {sel[0]}..{sel[-1]} liegt nicht vollständig in der Odometrie-Zeitspanne")
    if np.any(np.diff(t_scan[sel]) <= 0):
        raise SystemExit("Scan-Zeitstempel sind nicht streng monoton steigend")

    # --- Strahlgeometrie: MRPT-Modell (aperture, rightToLeft) + reine Drehung der Sensorpose
    m = scans.meta
    n_strahlen = scans.ranges.shape[1]
    schritt = float(m["angle_increment"])
    winkel_min = float(m["angle_min"])
    oeffnung = np.float32(schritt * (n_strahlen - 1))
    sensor_gier = winkel_min + schritt * (n_strahlen - 1) / 2.0
    modell = sensor_gier - float(oeffnung) / 2 + np.arange(n_strahlen) * float(oeffnung) / (n_strahlen - 1)
    winkelfehler = float(np.abs(modell - scans.angles).max())
    if winkelfehler > MAX_WINKELFEHLER_RAD:
        raise SystemExit(f"Strahlwinkel passen nicht zum MRPT-Modell (max. {winkelfehler:.2e} rad)")
    max_reichweite = np.float32(m["range_max"])

    entf = scans.ranges[sel].astype(np.float32)
    gueltig = scans.valid_mask()[sel]
    entf_mrpt = np.where(gueltig, entf, max_reichweite).astype(np.float32)

    # --- Odometrie: identische Rechnung wie carmen_export.py, danach Gierwinkel auf (-pi, pi]
    basis, ok = interpolate_se2(o_ns * 1e-9, odom_se2(odom), t_scan[sel] * 1e-9)
    assert ok.all()
    laser = se2_compose(basis, np.broadcast_to(ext, basis.shape))
    laser[:, 2] = wrap_angle(laser[:, 2])

    ticks = [ns_zu_ticks(t) for t in t_scan[sel]]
    objekte: list[bytes] = []
    for k in range(len(sel)):
        objekte.append(odometrie_bytes(x=float(laser[k, 0]), y=float(laser[k, 1]), phi=float(laser[k, 2]),
                                       ticks=ticks[k], label=LABEL_ODOMETRIE))
        objekte.append(scan_bytes(entfernungen=entf_mrpt[k], gueltig=gueltig[k], oeffnungswinkel=oeffnung,
                                  max_reichweite=max_reichweite, sensor_gier=sensor_gier, ticks=ticks[k],
                                  label=LABEL_LASER))

    out_dir.mkdir(parents=True)
    rawlog = out_dir / f"{args.name}.rawlog"
    schreibe_gzip(rawlog, objekte)
    sha = hashlib.sha256(rawlog.read_bytes()).hexdigest()

    gt_idx, hat_gt = gt_pose_for_scans(scans, gt)
    index = pd.DataFrame({
        "entry": np.arange(len(sel)), "scan_index": sel, "stamp_ns": t_scan[sel],
        "mrpt_ticks": ticks, "t_rel_s": (t_scan[sel] - t_scan[sel[0]]) * 1e-9,
        "schritt_odometrie": 2 * np.arange(len(sel)), "schritt_scan": 2 * np.arange(len(sel)) + 1,
        "has_gt": hat_gt[sel], "gt_row": gt_idx[sel], "n_valid": gueltig.sum(axis=1),
        "odom_laser_x": laser[:, 0], "odom_laser_y": laser[:, 1], "odom_laser_yaw": laser[:, 2],
    })
    index.to_csv(out_dir / f"{args.name}_index.csv", index=False, float_format="%.17g")

    meta = {
        "name": args.name, "sequence": cfg["sequence"], "erzeugt": datetime.now().isoformat(timespec="seconds"),
        "werkzeug": "src/rawlog_obs_writer.py", "format": "MRPT-Rawlog, Observations-only, gzip (mtime 0)",
        "rawlog_datei": rawlog.name, "rawlog_sha256": sha, "rawlog_bytes": rawlog.stat().st_size,
        "klassen_versionen": {KLASSE_ODOMETRIE: VERSION[KLASSE_ODOMETRIE], KLASSE_SCAN: VERSION[KLASSE_SCAN]},
        "scan_indizes": [int(sel[0]), int(sel[-1])], "anzahl_scans": len(sel), "anzahl_beobachtungen": 2 * len(sel),
        "reihenfolge": "je Scan: CObservationOdometry, dann CObservation2DRangeScan (gleicher Zeitstempel)",
        "zeitstempel": "Bag-Header-Stempel des Scans, ns // 100 + 116444736000000000 (MRPT-Ticks seit 1601)",
        "laser": {"label": LABEL_LASER, "strahlen": int(n_strahlen), "aperture_rad_float32": float(oeffnung),
                  "rightToLeft": True, "sensor_pose": {"x": 0.0, "y": 0.0, "z": 0.0, "gier_rad": sensor_gier,
                                                       "gier_grad": float(np.degrees(sensor_gier))},
                  "max_reichweite": float(max_reichweite), "ungueltig_als": "maxRange mit Gültigkeit 0",
                  "max_winkelfehler_rad": winkelfehler, "stdError": 0.01},
        "odometrie": {"label": LABEL_ODOMETRIE, "art": "absolute Pose im Laser-Frame",
                      "quelle": "/odom 20 Hz, SE(2)-interpoliert auf Scanzeitpunkte (wie carmen_export.py)",
                      "hasEncodersInfo": False, "hasVelocities": False},
        "extrinsik_base_zu_laser_se2": {"x": float(ext[0]), "y": float(ext[1]), "gier_grad": float(np.degrees(ext[2]))},
        "gt_interpretation": cfg["ground_truth"]["child_frame_interpretation"],
        "scans_ohne_gt_im_block": [int(s) for s in sel[~hat_gt[sel]]],
    }
    (out_dir / f"{args.name}_meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"geschrieben: {rawlog} ({rawlog.stat().st_size} B, SHA-256 {sha})")
    print(f"Scans {sel[0]}..{sel[-1]} ({len(sel)}), Beobachtungen {2 * len(sel)}, "
          f"Sensor-Gier {np.degrees(sensor_gier):.4f}°, max. Winkelfehler {winkelfehler:.2e} rad")
    return 0


if __name__ == "__main__":
    sys.exit(main())
