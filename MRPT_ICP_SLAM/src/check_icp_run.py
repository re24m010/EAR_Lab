"""Prüft einen einzelnen icp-slam-Lauf auf einem Observations-only-Rawlog (Funktionstest).

Prüfungen:
  1. Lauf vollständig (run_meta.json: ok), Schrittzahl = Anzahl Beobachtungen (2 je Scan), Schritte 0..2n-1
  2. MRPT-Interpretation der Odometrie: icp-slam summiert die absoluten Odometrieposen selbst auf
     (ICP_SLAM_App.cpp: ``odoPose = odoPose + (o->odometry - lastOdo)``, erste Odometrie setzt nur den
     Bezug). log_odometry_path.txt muss daher in Schritt 2k und 2k+1 gleich (odo_0)⁻¹ ⊕ odo_k sein.
     Toleranz 1e-6 (Ausgabe mit %f, 6 Nachkommastellen).
  3. Geschätzte Trajektorie endlich; Startpose = absolute Odometriepose des ersten Scans.
     Begründung (CRobot2DPoseEstimator::getLatestRobotPose, 2.14.12): Vor der ersten Lokalisierung sind
     m_last_loc und m_loc_odo_ref null, die Pose ist 0 ⊕ (odo ⊖ 0) = odo. Der MRPT-Kartenframe ist damit
     der Odometrie-Frame (Laser-Frame der Radodometrie). Erste Fassung dieser Prüfung erwartete (0, 0, 0)
     wie im Actions/SF-Format – falsche Erwartung, korrigiert am 27.11.2026.
  4. Punktkarte vorhanden und nicht leer
  5. Warnungen/Fehler aus der Konsole (beschreibend; die zwei Warnungen beim ersten Scan sind erwartet:
     noch keine Lokalisierung und noch leere Karte)
Ausgabe: <lauf>/pruefung_lauf.json und pruefung_lauf.md (überschreibt nichts)

Aufruf:
  python src/check_icp_run.py --run results/icp_slam/obs20_A_classic --name corridor1-3_obs20
"""

from __future__ import annotations

import argparse
import json
import sys

import numpy as np
import pandas as pd

from icp_slam_io import find_map_files, load_step_log
from project_config import PROJECT_ROOT, project_path
from transforms import se2_relative, wrap_angle

TOL_TEXT = 1e-6


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", required=True)
    ap.add_argument("--name", required=True, help="Name des Rawlogs (results/rawlog/<name>)")
    args = ap.parse_args()
    lauf = (PROJECT_ROOT / args.run).resolve()
    if (lauf / "pruefung_lauf.json").exists():
        raise SystemExit("pruefung_lauf.json existiert bereits – wird nicht überschrieben")
    idx = pd.read_csv(project_path(f"results/rawlog/{args.name}/{args.name}_index.csv"), float_precision="round_trip")
    n = len(idx)
    meta = json.loads((lauf / "run_meta.json").read_text(encoding="utf-8"))
    checks: dict = {}

    def check(name: str, ok: bool, **details) -> None:
        checks[name] = {"ok": bool(ok), **details}

    check("lauf_vollstaendig", meta["ok"], end_reason=meta["end_reason"], return_code=meta["return_code"])
    est = load_step_log(lauf / "log_estimated_path.txt")
    odo = load_step_log(lauf / "log_odometry_path.txt")
    check("schrittzahl", est.shape[0] == 2 * n and odo.shape[0] == 2 * n, geschaetzt=int(est.shape[0]),
          odometrie=int(odo.shape[0]), erwartet=2 * n)
    if est.shape[0] == 2 * n and odo.shape[0] == 2 * n:
        check("schrittnummern", bool(np.array_equal(est[:, 0], np.arange(2 * n))
                                     and np.array_equal(odo[:, 0], np.arange(2 * n))))
        p = idx[["odom_laser_x", "odom_laser_y", "odom_laser_yaw"]].to_numpy()
        soll = se2_relative(np.broadcast_to(p[0], p.shape), p)
        soll2 = np.repeat(soll, 2, axis=0)
        e = np.abs(odo[:, 1:] - soll2)
        e[:, 2] = np.abs(wrap_angle(odo[:, 3] - soll2[:, 2]))
        check("mrpt_odometrie_wie_erwartet", float(e.max()) <= TOL_TEXT, max_abweichung=float(e.max()),
              weg_m=float(np.linalg.norm(np.diff(soll[:, :2], axis=0), axis=1).sum()),
              hinweis="bestätigt: MRPT liest die Werte als absolute Odometrieposen")
        check("trajektorie_endlich", bool(np.all(np.isfinite(est[:, 1:]))))
        e0 = np.abs(est[0, 1:] - p[0])
        e0[2] = abs(wrap_angle(est[0, 3] - p[0, 2]))
        check("startpose_gleich_erster_odometriepose", float(e0.max()) <= TOL_TEXT,
              startpose=est[0, 1:].tolist(), odometrie_scan_1=p[0].tolist())
        # beschreibend: Abstand Schätzung – absolute Odometrie (gleicher Frame) an den Scan-Schritten
        d = np.linalg.norm(est[1::2, 1:3] - p[:, :2], axis=1)
        dyaw = np.abs(wrap_angle(est[1::2, 3] - p[:, 2]))
        beschreibung = {"max_abstand_schaetzung_odometrie_m": float(d.max()),
                        "ende_abstand_schaetzung_odometrie_m": float(d[-1]),
                        "max_gierdifferenz_grad": float(np.degrees(dyaw.max()))}
    else:
        beschreibung = {}
    pts = find_map_files(lauf)["points"]
    n_pts = int(np.loadtxt(pts[0], ndmin=2).shape[0]) if len(pts) == 1 else 0
    check("punktkarte_vorhanden", n_pts > 0, punkte=n_pts, datei=[q.name for q in pts])
    konsole = (lauf / "run_console.txt").read_text(encoding="utf-8").splitlines()
    warnungen = [z.split("] ", 1)[-1] for z in konsole if "|WARN" in z]
    fehler = [z for z in konsole if "|ERROR" in z or "MRPT exception" in z]
    check("keine_fehler_in_konsole", not fehler, fehler=fehler[:5])
    beschreibung["warnungen"] = {w: warnungen.count(w) for w in sorted(set(warnungen))}

    alle_ok = all(c["ok"] for c in checks.values())
    bericht = {"lauf": str(lauf.relative_to(PROJECT_ROOT)), "rawlog": args.name, "n_scans": n,
               "all_ok": alle_ok, "checks": checks, "beschreibend": beschreibung}
    (lauf / "pruefung_lauf.json").write_text(json.dumps(bericht, indent=2, ensure_ascii=False), encoding="utf-8")
    md = [f"# Prüfung icp-slam-Lauf: {bericht['lauf']}", "",
          f"- Rawlog: `{args.name}` ({n} Scans, {2 * n} Beobachtungen)",
          f"- Ergebnis: **{'ALLE PRÜFUNGEN BESTANDEN' if alle_ok else 'FEHLGESCHLAGEN'}** "
          f"({sum(c['ok'] for c in checks.values())}/{len(checks)})", "",
          "| Prüfung | ok | Details |", "|---|---|---|"]
    for k, c in checks.items():
        md.append(f"| {k} | {'ja' if c['ok'] else '**NEIN**'} | {({a: b for a, b in c.items() if a != 'ok'}) or ''} |")
    md += ["", "## Beschreibend", "", "```", json.dumps(beschreibung, indent=2, ensure_ascii=False), "```"]
    (lauf / "pruefung_lauf.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
    return 0 if alle_ok else 1


if __name__ == "__main__":
    sys.exit(main())
