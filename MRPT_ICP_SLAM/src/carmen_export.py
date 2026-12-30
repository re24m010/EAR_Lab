"""Export a block of corridor1-3 laser scans as a CARMEN log for MRPT.

The CARMEN file is imported with the official MRPT RawLogViewer
(File > Import > "a CARMEN log..."), which writes the binary .rawlog itself.
The format choices follow the importer source of MRPT 2.14.12
(apps/RawLogViewer/main_imports_exports.cpp, OnImportCARMEN) and are
documented in documentation/mrpt_setup.md:

* FLASER only, aperture fixed to pi, rays at -pi/2 + i*pi/(N-1)
  (libs/obs/src/CSinCosLookUpTableFor2DScans.cpp). Our 720 beams cover
  -90 .. +89.75 deg in 0.25 deg steps, so we write N = 721 rays and mark the
  extra ray at +90 deg invalid: then pi/720 = 0.25 deg and every original
  beam keeps its exact angle.
* Sensor pose is fixed to (0, 0, 0) by the importer. We therefore express the
  wheel odometry in the LASER frame (odom_laser = odom_base (+) T_base_laser,
  planar part of /tf_static). ICP-SLAM then estimates laser poses directly,
  which matches the documented /gt interpretation ("laser").
* A ray is valid iff range < maxRange (entered in the import dialog).
  Invalid beams (+inf in the bag) and the extra ray are written as maxRange.
* The importer parses the timestamp as 32-bit float, so absolute UNIX time
  would be quantised to 128 s. We write time relative to the first exported
  scan (t - t0); t0 is stored in the index/meta files.
* Odometry (20 Hz) is interpolated to the scan stamps (40 Hz), no
  extrapolation: only scans inside the odometry time range are exported.

Outputs (out-dir): <name>.carmen.log, <name>_index.csv, <name>_meta.json

Usage:
  python src/carmen_export.py --count 20 --name corridor1-3_test20
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime

import numpy as np
import pandas as pd

from dataset import (
    gt_pose_for_scans, load_poses, load_scans, load_tf_static, lookup_static, odom_se2,
)
from project_config import DEFAULT_CONFIG, load_config, project_path
from transforms import interpolate_se2, se2_compose, se2_relative

N_RAYS_MRPT = 721  # 720 original beams + 1 invalid ray at +90 deg


def fmt_float32(v: np.float32) -> str:
    """Shortest decimal string that round-trips the float32 value exactly."""
    return np.format_float_positional(np.float32(v), unique=True, trim="-")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", default=str(DEFAULT_CONFIG))
    ap.add_argument("--count", type=int, default=20, help="number of scans to export")
    ap.add_argument("--start-index", type=int, default=None,
                    help="first scan index (default: first scan covered by odometry)")
    ap.add_argument("--max-range", type=float, default=60.0,
                    help="value to enter in the RawLogViewer import dialog")
    ap.add_argument("--name", default="corridor1-3_test20")
    ap.add_argument("--out-dir", default=None, help="default: results/rawlog/<name>")
    args = ap.parse_args()

    cfg = load_config(args.config)
    data_dir = project_path(cfg["output"]["data_dir"])
    out_dir = project_path(args.out_dir or f"results/rawlog/{args.name}")
    out_dir.mkdir(parents=True, exist_ok=True)

    scans = load_scans(data_dir)
    odom = load_poses(data_dir, "odom")
    gt = load_poses(data_dir, "gt")
    ext = lookup_static(load_tf_static(data_dir), cfg["frames"]["base"], cfg["frames"]["laser"]).se2()

    # --- scan selection: inside odometry coverage, no extrapolation
    t_scan = scans.stamp_ns
    o_ns = odom["stamp_ns"].to_numpy()
    covered = (t_scan >= o_ns[0]) & (t_scan <= o_ns[-1])
    start = int(np.argmax(covered)) if args.start_index is None else args.start_index
    sel = np.arange(start, start + args.count)
    if sel[-1] >= len(t_scan) or not covered[sel].all():
        raise SystemExit(f"selection {sel[0]}..{sel[-1]} not fully covered by odometry")

    # --- geometry checks against the MRPT ray model
    m = scans.meta
    n_beams = scans.ranges.shape[1]
    inc = m["angle_increment"]
    mrpt_angles = -np.pi / 2 + np.arange(N_RAYS_MRPT) * np.pi / (N_RAYS_MRPT - 1)
    ang_err = np.abs(mrpt_angles[:n_beams] - scans.angles).max()
    if ang_err > 1e-6:
        raise SystemExit(f"beam angles do not match MRPT ray model (max err {ang_err:.2e} rad)")

    ranges = scans.ranges[sel]
    valid = scans.valid_mask()[sel]
    if (ranges[valid] >= args.max_range).any():
        raise SystemExit("a valid range is >= max-range; it would be marked invalid by MRPT")

    # --- odometry: interpolate base pose to scan stamps, express in laser frame
    base, ok = interpolate_se2(o_ns * 1e-9, odom_se2(odom), t_scan[sel] * 1e-9)
    assert ok.all()
    laser = se2_compose(base, np.broadcast_to(ext, base.shape))
    incr = np.zeros_like(laser)
    incr[1:] = se2_relative(laser[:-1], laser[1:])

    t0 = int(t_scan[sel[0]])
    t_rel = (t_scan[sel] - t0) * 1e-9

    # --- write CARMEN log
    carmen = out_dir / f"{args.name}.carmen.log"
    sentinel = fmt_float32(np.float32(args.max_range))
    with open(carmen, "w", encoding="ascii", newline="\n") as f:
        f.write(f"# OpenLORIS-Scene {cfg['sequence']} - CARMEN FLASER export for MRPT RawLogViewer\n")
        f.write(f"# generated {datetime.now().isoformat(timespec='seconds')} by src/carmen_export.py\n")
        f.write(f"# scans {sel[0]}..{sel[-1]} ({len(sel)}), t0_ns = {t0}, timestamps relative to t0 [s]\n")
        f.write(f"# {N_RAYS_MRPT} rays (720 original + 1 invalid at +90 deg), invalid = {sentinel} "
                f"(enter max range {args.max_range:g} in the import dialog)\n")
        f.write("# odometry = wheel odometry interpolated to scan stamps, expressed in the laser frame\n")
        for k in range(len(sel)):
            vals = [fmt_float32(r) if v else sentinel for r, v in zip(ranges[k], valid[k])]
            vals.append(sentinel)  # extra ray at +90 deg
            x, y, th = laser[k]
            pose = f"{x:.9f} {y:.9f} {th:.9f}"
            ts = f"{t_rel[k]:.9f}"
            f.write(f"FLASER {N_RAYS_MRPT} {' '.join(vals)} {pose} {pose} {ts} openloris {ts}\n")
    digest = hashlib.sha256(carmen.read_bytes()).hexdigest()

    # --- index file (ground truth for the validation)
    gt_idx, has_gt = gt_pose_for_scans(scans, gt)
    index = pd.DataFrame({
        "entry": np.arange(len(sel)), "scan_index": sel, "stamp_ns": t_scan[sel],
        "t_rel_s": t_rel, "has_gt": has_gt[sel], "gt_row": gt_idx[sel],
        "n_valid": valid.sum(axis=1),
        "odom_laser_x": laser[:, 0], "odom_laser_y": laser[:, 1], "odom_laser_yaw": laser[:, 2],
        "incr_dx": incr[:, 0], "incr_dy": incr[:, 1], "incr_dyaw": incr[:, 2],
    })
    index.to_csv(out_dir / f"{args.name}_index.csv", index=False)
    np.savez_compressed(out_dir / f"{args.name}_expected_ranges.npz",
                        ranges=ranges, valid=valid, scan_index=sel)

    meta = {
        "name": args.name, "sequence": cfg["sequence"], "generated": datetime.now().isoformat(timespec="seconds"),
        "carmen_file": carmen.name, "carmen_sha256": digest,
        "scan_indices": [int(sel[0]), int(sel[-1])], "count": len(sel),
        "start_rule": "first scan inside odometry time range" if args.start_index is None else "explicit",
        "t0_ns": t0, "duration_s": float(t_rel[-1]),
        "n_rays_mrpt": N_RAYS_MRPT, "aperture_rad": float(np.pi), "max_range_dialog": args.max_range,
        "invalid_written_as": sentinel, "beam_angle_max_error_rad": float(ang_err),
        "extrinsic_base_to_laser_se2": {"x": float(ext[0]), "y": float(ext[1]), "yaw_deg": float(np.degrees(ext[2]))},
        "odometry": "interpolated (SE2, unwrapped yaw) from /odom 20 Hz to scan stamps, laser frame",
        "ground_truth_interpretation": cfg["ground_truth"]["child_frame_interpretation"],
        "scans_without_gt_in_block": [int(s) for s in sel[~has_gt[sel]]],
        "importer_source": "MRPT 2.14.12 apps/RawLogViewer/main_imports_exports.cpp OnImportCARMEN",
    }
    (out_dir / f"{args.name}_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    print(f"wrote {carmen} ({carmen.stat().st_size} B, sha256 {digest[:16]}...)")
    print(f"scans {sel[0]}..{sel[-1]}, t0_ns {t0}, duration {t_rel[-1]:.4f} s, "
          f"valid beams/scan {valid.sum(axis=1).min()}..{valid.sum(axis=1).max()}")
    print(f"beam-angle check vs MRPT model: max error {ang_err:.2e} rad")
    print(f"scans without GT in block: {meta['scans_without_gt_in_block'] or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
