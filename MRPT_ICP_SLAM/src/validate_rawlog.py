"""Validate a RawLogViewer-imported rawlog against the source data.

Independent read-back with official MRPT tools only:
  1. rawlog-edit --info              structure, object count, format, time span
  2. rawlog-edit --list-timestamps   per-observation timestamps and classes
  3. RawLogViewer "Generate odometry and laser text files..." (done by the user
     in the GUI after re-opening the saved .rawlog):
       <stem>_ODO.txt, <stem>_ODO_times.txt,
       <stem>_LASER_<label>.txt, ..._times.txt, ..._poses.txt

Compared with the expectations written by carmen_export.py
(<name>_index.csv, <name>_expected_ranges.npz, <name>_meta.json).

Usage:
  python src/validate_rawlog.py --name corridor1-3_test20
Output: <dir>/<name>_validation.json and _validation.md
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from project_config import PROJECT_ROOT, project_path
from transforms import wrap_angle

RAWLOG_EDIT = PROJECT_ROOT / "tools" / "MRPT" / "bin" / "rawlog-edit.exe"

# Tolerances (justified in documentation/mrpt_setup.md)
TOL_RANGE = 1e-6   # m: export prints %f (6 decimals) of the exact float32 value
TOL_TIME = 2e-6    # s: float32 parse of relative time (<1e-7 s) + %f rounding (5e-7 s)
TOL_ODO = 2e-6     # m / rad: %f rounding of double increments


def run_rawlog_edit(args: list[str]) -> str:
    r = subprocess.run([str(RAWLOG_EDIT), *args], capture_output=True, text=True,
                       stdin=subprocess.DEVNULL, timeout=300)
    out = r.stdout + r.stderr
    if r.returncode != 0:
        raise RuntimeError(f"rawlog-edit {args} failed ({r.returncode}):\n{out}")
    return out


def find_one(directory: Path, pattern: str) -> Path:
    hits = sorted(directory.glob(pattern))
    if len(hits) != 1:
        raise FileNotFoundError(f"expected exactly one '{pattern}' in {directory}, found {[h.name for h in hits]}")
    return hits[0]


def load_matrix(path: Path) -> np.ndarray:
    rows = [list(map(float, ln.split())) for ln in path.read_text().splitlines() if ln.strip()]
    return np.array(rows, dtype=float)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--name", default="corridor1-3_test20")
    ap.add_argument("--dir", default=None, help="default: results/rawlog/<name>")
    ap.add_argument("--rawlog", default=None, help="default: <dir>/<name>.rawlog")
    args = ap.parse_args()

    d = project_path(args.dir or f"results/rawlog/{args.name}")
    rawlog = Path(args.rawlog) if args.rawlog else d / f"{args.name}.rawlog"
    meta = json.loads((d / f"{args.name}_meta.json").read_text(encoding="utf-8"))
    idx = pd.read_csv(d / f"{args.name}_index.csv")
    with np.load(d / f"{args.name}_expected_ranges.npz") as z:
        exp_ranges, exp_valid = z["ranges"].astype(np.float64), z["valid"]
    n = len(idx)
    checks: dict = {}

    def check(name: str, ok: bool, **details):
        checks[name] = {"ok": bool(ok), **details}

    # --- provenance
    carmen = d / meta["carmen_file"]
    check("carmen_file_unchanged", hashlib.sha256(carmen.read_bytes()).hexdigest() == meta["carmen_sha256"])
    rawlog_sha = hashlib.sha256(rawlog.read_bytes()).hexdigest()

    # --- 1. rawlog-edit --info
    info = run_rawlog_edit(["-i", str(rawlog), "--info"])
    (d / f"{args.name}_rawlog-edit_info.txt").write_text(info, encoding="utf-8")
    m_obj = re.search(r"Overall number of objects\s*:\s*(\d+)", info)
    m_sf = re.search(r"Actions/SensoryFrame format\s*:\s*(\w+)", info)
    n_obj = int(m_obj.group(1)) if m_obj else None
    check("info_object_count", n_obj == 2 * n, found=n_obj, expected=2 * n,
          note="one CActionCollection + one CSensoryFrame per scan")
    check("info_actions_sf_format", bool(m_sf and m_sf.group(1) == "Yes"))

    # --- 2. rawlog-edit --list-timestamps
    ts_file = d / f"{args.name}_timestamps.txt"
    run_rawlog_edit(["-i", str(rawlog), "--list-timestamps", "--text-file-output", str(ts_file)])
    rows = [ln.split() for ln in ts_file.read_text().splitlines() if ln.strip()]
    t_list = np.array([float(r[0]) for r in rows])
    classes = sorted({r[-1] for r in rows})
    check("timestamps_count", len(rows) == n, found=len(rows), expected=n)
    # MRPT 2.x prints the fully qualified class name (namespace included)
    check("timestamps_classes", classes == ["mrpt::obs::CObservation2DRangeScan"], found=classes)
    dt = np.abs(t_list - idx["t_rel_s"].to_numpy()) if len(rows) == n else np.array([np.inf])
    check("timestamps_match_relative_time", float(dt.max()) <= TOL_TIME, max_abs_err_s=float(dt.max()))
    check("timestamps_strictly_increasing", bool(np.all(np.diff(t_list) > 0)))

    # --- 3. RawLogViewer text exports
    # RawLogViewer names: <stem>_LASER_<label>.txt, ..._times.txt, ..._poses.txt (label is empty here)
    laser_files = sorted(d.glob("*_LASER_*.txt"))
    rng_files = [p for p in laser_files if not p.stem.endswith(("_times", "_poses"))]
    if len(rng_files) != 1:
        raise FileNotFoundError(f"expected one laser range export in {d}, found {[p.name for p in rng_files]}")
    rng_file = rng_files[0]
    exp_times_file = find_one(d, "*_LASER_*_times.txt")
    poses_file = find_one(d, "*_LASER_*_poses.txt")
    rng = load_matrix(rng_file)
    check("laser_shape", rng.shape == (n, 721), found=list(rng.shape), expected=[n, 721])
    if rng.shape == (n, 721):
        got_valid = rng[:, :720] != 0.0   # export writes 0 for invalid rays
        check("laser_validity_identical", bool(np.array_equal(got_valid, exp_valid)),
              mismatches=int((got_valid != exp_valid).sum()))
        err = np.abs(rng[:, :720] - np.where(exp_valid, exp_ranges, 0.0))
        check("laser_ranges_match", float(err.max()) <= TOL_RANGE, max_abs_err_m=float(err.max()))
        check("laser_extra_ray_invalid", bool(np.all(rng[:, 720] == 0.0)))
        check("laser_valid_counts", bool(np.array_equal(got_valid.sum(axis=1), idx["n_valid"].to_numpy())))
        # Geometry: points from MRPT's ray model (aperture pi, 721 rays, rightToLeft:
        # angle_i = -pi/2 + i*pi/720, CSinCosLookUpTableFor2DScans.cpp) and the exported
        # ranges, compared with points from the original bag angles and ranges.
        from dataset import load_scans
        orig = load_scans(project_path("results/data"))
        a_mrpt = -np.pi / 2 + np.arange(721) * np.pi / 720
        p_mrpt = np.stack([rng[:, :720] * np.cos(a_mrpt[:720]), rng[:, :720] * np.sin(a_mrpt[:720])], -1)
        p_orig = np.stack([exp_ranges * np.cos(orig.angles), exp_ranges * np.sin(orig.angles)], -1)
        gerr = np.linalg.norm(p_mrpt - p_orig, axis=-1)[exp_valid]
        check("geometry_points_match", float(gerr.max()) <= 1e-5, max_point_err_m=float(gerr.max()),
              n_points=int(exp_valid.sum()), max_range_m=float(exp_ranges[exp_valid].max()))
    lt = load_matrix(exp_times_file).ravel()
    lerr = np.abs(lt - idx["t_rel_s"].to_numpy()) if len(lt) == n else np.array([np.inf])
    check("laser_times_match", float(lerr.max()) <= TOL_TIME, max_abs_err_s=float(lerr.max()))
    sp = load_matrix(poses_file)
    check("sensor_pose_zero", bool(np.all(np.abs(sp) < 1e-9)), note="importer fixes sensorPose = 0; laser-frame odometry")

    odo = load_matrix(find_one(d, "*_ODO.txt"))
    exp_inc = idx[["incr_dx", "incr_dy", "incr_dyaw"]].to_numpy()
    check("odometry_count", odo.shape == (n, 3), found=list(odo.shape), expected=[n, 3])
    if odo.shape == (n, 3):
        e = np.abs(odo - exp_inc)
        e[:, 2] = np.abs(wrap_angle(odo[:, 2] - exp_inc[:, 2]))
        check("odometry_increments_match", float(e.max()) <= TOL_ODO,
              max_abs_err=[float(v) for v in e.max(axis=0)], first_increment_zero=bool(np.all(odo[0] == 0)))
        # integrated odometry vs. expected laser-frame path (relative to first pose)
        from transforms import se2_compose, se2_relative
        acc = np.zeros(3)
        path = []
        for inc in odo:
            acc = se2_compose(acc, inc)
            path.append(acc)
        path = np.array(path)
        ref = se2_relative(np.broadcast_to(idx[["odom_laser_x", "odom_laser_y", "odom_laser_yaw"]].to_numpy()[0], (n, 3)),
                           idx[["odom_laser_x", "odom_laser_y", "odom_laser_yaw"]].to_numpy())
        pe = np.linalg.norm(path[:, :2] - ref[:, :2], axis=1)
        seg = np.linalg.norm(np.diff(ref[:, :2], axis=0), axis=1)
        path_len = float(seg.sum())
        # Revised 27.11.2026 (documentation/mrpt_setup.md 9.8): the export prints %f (6 decimals), and
        # the rounding error of the increments accumulates with path length. With a fixed 1e-5 m tolerance
        # the check failed for test200 (1.29e-5 m on 6.37 m) although every exported increment equals the
        # expected increment rounded to 6 decimals. Therefore:
        # (a) strict: integrated export vs. integrated expected increments rounded to 6 decimals (1e-5 m);
        # (b) the deviation from the exact path must stay below the worst-case %f rounding bound:
        #     translation n*5e-7*sqrt(2) + yaw: 5e-7 rad per step acting on the remaining path length.
        path_rounded = [np.zeros(3)]
        for inc in np.round(exp_inc[1:], 6):
            path_rounded.append(se2_compose(path_rounded[-1], inc))
        path_rounded = np.array(path_rounded)
        pr = np.linalg.norm(path[:, :2] - path_rounded[:, :2], axis=1)
        remaining = path_len - np.concatenate([[0.0], np.cumsum(seg)])
        bound = float(n * 5e-7 * np.sqrt(2) + 5e-7 * remaining.sum())
        check("odometry_integrated_path_match", float(pr.max()) <= 1e-5,
              max_pos_err_vs_rounded_expected_m=float(pr.max()), path_length_m=path_len,
              note="reference: expected increments rounded to 6 decimals, as printed by the export")
        check("odometry_integrated_path_exact_within_rounding_bound", float(pe.max()) <= bound,
              max_pos_err_vs_exact_m=float(pe.max()), rounding_bound_m=bound)

    all_ok = all(c["ok"] for c in checks.values())
    report = {"name": args.name, "rawlog": rawlog.name, "rawlog_sha256": rawlog_sha,
              "rawlog_size_bytes": rawlog.stat().st_size, "n_scans": n,
              "tolerances": {"range_m": TOL_RANGE, "time_s": TOL_TIME, "odometry": TOL_ODO},
              "all_ok": all_ok, "checks": checks}
    (d / f"{args.name}_validation.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    lines = [f"# Rawlog validation: {args.name}", "",
             f"- rawlog: `{rawlog.name}` ({rawlog.stat().st_size} B, sha256 `{rawlog_sha}`)",
             f"- result: **{'ALL CHECKS PASSED' if all_ok else 'FAILED'}**", "",
             "| check | ok | details |", "|---|---|---|"]
    for k, v in checks.items():
        det = {a: b for a, b in v.items() if a != "ok"}
        lines.append(f"| {k} | {'yes' if v['ok'] else '**NO**'} | {det if det else ''} |")
    (d / f"{args.name}_validation.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
