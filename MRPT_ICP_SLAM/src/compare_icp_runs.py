"""Vergleicht zwei icp-slam-Läufe: Baseline A (Punktkarte) und B (Punktkarte + Occupancy Grid).

Erwartung (Entscheidung vom 27.11.2026): B unterscheidet sich von A nur durch das zusätzliche Grid;
ICP richtet weiterhin gegen die Punktkarte aus (matchAgainstTheGrid = 0). Geschätzte Trajektorie,
Odometriepfad und Punktkarte müssen daher identisch sein.

Prüfungen:
  1. beide Läufe vollständig (run_meta.json: ok), gleiches Rawlog, gleiches icp-slam-Programm
  2. Konfigurationsunterschied A -> B entspricht genau dem freigegebenen
  3. geschätzte Trajektorie: Protokolldatei byte-identisch, numerische Maximalabweichungen
  4. Odometriepfad identisch
  5. Punktkarte identisch
  6. B enthält genau ein Occupancy Grid mit 0,05 m Auflösung; A enthält keines
  7. Kartenaufbauzeit je Schritt und Speicher (beschreibend; dürfen sich unterscheiden)
Ausgabe: <out>/comparison.json, comparison.md, comparison.png (Abbildung, nur lokal)

Aufruf:
  python src/compare_icp_runs.py --a results/icp_slam/obs200_A_classic
      --b results/icp_slam/obs200_B_classic_grid --out results/icp_slam/compare_obs200_A_vs_B
"""

from __future__ import annotations

import argparse
import json
import sys

import numpy as np

from icp_slam_io import (classify_grid, find_map_files, ini_diff, load_grid, load_step_log,
                         read_mrpt_ini, sha256_file)
from project_config import PROJECT_ROOT
from transforms import wrap_angle

ERWARTET_GEAENDERT = {"MappingApplication.logOutput_dir", "MappingApplication.occupancyGrid_count"}
GRID_SEKTIONEN = ("MappingApplication_occupancyGrid_00_creationOpts", "MappingApplication_occupancyGrid_00_insertOpts")
ERWARTETE_B_WERTE = {
    "MappingApplication.occupancyGrid_count": "1",
    "MappingApplication.pointsMap_count": "1",
    "MappingApplication.matchAgainstTheGrid": "0",
    "MappingApplication_occupancyGrid_00_creationOpts.resolution": "0.05",
    "MappingApplication_occupancyGrid_00_insertOpts.maxDistanceInsertion": "30",
    "MappingApplication_occupancyGrid_00_insertOpts.considerInvalidRangesAsFreeSpace": "0",
}
AUFLOESUNG = 0.05


def flach(ini: dict) -> dict[str, str]:
    return {f"{s}.{k}": v for s, kv in ini.items() for k, v in kv.items()}


def pfad_diff(a: np.ndarray, b: np.ndarray) -> dict:
    if a.shape != b.shape:
        return {"gleiche_form": False, "form_a": list(a.shape), "form_b": list(b.shape)}
    return {"gleiche_form": True, "gleiche_schritte": bool(np.array_equal(a[:, 0], b[:, 0])),
            "max_abs_dx_m": float(np.abs(a[:, 1] - b[:, 1]).max()),
            "max_abs_dy_m": float(np.abs(a[:, 2] - b[:, 2]).max()),
            "max_positionsdifferenz_m": float(np.linalg.norm(a[:, 1:3] - b[:, 1:3], axis=1).max()),
            "max_abs_dgier_rad": float(np.abs(wrap_angle(a[:, 3] - b[:, 3])).max())}


def zeiten(lauf) -> dict:
    t = np.loadtxt(lauf / "log_times.txt", ndmin=2)
    sp = np.loadtxt(lauf / "log_MemoryUsage.txt", ndmin=2) if (lauf / "log_MemoryUsage.txt").exists() else None
    return {"schritte": int(t.shape[0]), "ms_summe": float(t[:, 0].sum()), "ms_mittel": float(t[:, 0].mean()),
            "ms_median": float(np.median(t[:, 0])), "ms_max": float(t[:, 0].max()),
            "kartengroesse_ende": int(t[-1, 1]),
            "speicher_ende_MiB": float(sp[-1, 1] / 2**20) if sp is not None else None}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--a", required=True)
    ap.add_argument("--b", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    ra, rb, out = ((PROJECT_ROOT / p).resolve() for p in (args.a, args.b, args.out))
    if out.exists():
        raise SystemExit(f"{out} existiert bereits – vorhandene Ergebnisse werden nicht überschrieben")

    checks: dict = {}

    def check(name: str, ok: bool, **details) -> None:
        checks[name] = {"ok": bool(ok), **details}

    # 1. Herkunft
    ma = json.loads((ra / "run_meta.json").read_text(encoding="utf-8"))
    mb = json.loads((rb / "run_meta.json").read_text(encoding="utf-8"))
    check("laeufe_vollstaendig", ma["ok"] and mb["ok"], a=ma["end_reason"], b=mb["end_reason"])
    check("gleiches_rawlog", ma["validation"]["rawlog_sha256"] == mb["validation"]["rawlog_sha256"], rawlog=ma["rawlog"])
    check("gleiches_icp_slam_programm", ma["icp_slam_sha256"] == mb["icp_slam_sha256"])

    # 2. Konfigurationsunterschied
    ia, ib = read_mrpt_ini(PROJECT_ROOT / ma["config"]), read_mrpt_ini(PROJECT_ROOT / mb["config"])
    d = ini_diff(ia, ib)
    hinzu_ok = all(k.split(".", 1)[0] in GRID_SEKTIONEN for k in d["added"])
    check("konfigurationsdiff_wie_freigegeben",
          set(d["changed"]) == ERWARTET_GEAENDERT and hinzu_ok and not d["removed"],
          geaendert=d["changed"], hinzugefuegt=d["added"], entfernt=d["removed"])
    fb = flach(ib)
    falsch = {k: fb.get(k) for k, v in ERWARTETE_B_WERTE.items() if fb.get(k) != v}
    check("konfiguration_B_werte", not falsch, abweichend=falsch)
    check("konfiguration_A_matchAgainstTheGrid_0", flach(ia).get("MappingApplication.matchAgainstTheGrid") == "0")

    # 3./4. Trajektorien
    for log in ("log_estimated_path.txt", "log_odometry_path.txt"):
        pa, pb = load_step_log(ra / log), load_step_log(rb / log)
        identisch = (ra / log).read_bytes() == (rb / log).read_bytes()
        check(f"{log}_identisch", identisch, schritte=[int(pa.shape[0]), int(pb.shape[0])], **pfad_diff(pa, pb))

    # 5./6. Karten
    fa, fbk = find_map_files(ra), find_map_files(rb)
    sha_a = [sha256_file(p) for p in fa["points"]]
    sha_b = [sha256_file(p) for p in fbk["points"]]
    n_pkt = [int(np.loadtxt(p, ndmin=2).shape[0]) for p in fa["points"] + fbk["points"]]
    check("punktkarte_identisch", len(sha_a) == 1 and sha_a == sha_b,
          dateien_a=[p.name for p in fa["points"]], dateien_b=[p.name for p in fbk["points"]], punkte=n_pkt)
    check("A_ohne_grid", not fa["grid_png"])
    grid_info: dict = {}
    if len(fbk["grid_png"]) == 1 and len(fbk["grid_limits"]) == 1:
        g = load_grid(fbk["grid_png"][0], fbk["grid_limits"][0])
        grid_info = {"png": fbk["grid_png"][0].name, "size_x": g.size_x, "size_y": g.size_y,
                     "grenzen_m": [g.x_min, g.x_max, g.y_min, g.y_max],
                     "aufloesung_x": g.resolution_x, "aufloesung_y": g.resolution_y, **classify_grid(g.cells)}
        check("B_grid_aufloesung_0.05",
              abs(g.resolution_x - AUFLOESUNG) < 1e-4 and abs(g.resolution_y - AUFLOESUNG) < 1e-4, **grid_info)
    else:
        check("B_grid_aufloesung_0.05", False, gefunden=[p.name for p in fbk["grid_png"]])

    # 7. Zeiten (beschreibend)
    zt = {"A": zeiten(ra), "B": zeiten(rb)}

    alle_ok = all(c["ok"] for c in checks.values())
    out.mkdir(parents=True)
    bericht = {"a": str(ra.relative_to(PROJECT_ROOT)), "b": str(rb.relative_to(PROJECT_ROOT)),
               "all_ok": alle_ok, "checks": checks, "zeiten": zt, "grid_B": grid_info}
    (out / "comparison.json").write_text(json.dumps(bericht, indent=2, ensure_ascii=False), encoding="utf-8")

    md = ["# icp-slam-Vergleich A gegen B", "",
          f"- A: `{bericht['a']}` (Konfiguration `{ma['config']}`)",
          f"- B: `{bericht['b']}` (Konfiguration `{mb['config']}`)",
          f"- Ergebnis: **{'ALLE PRÜFUNGEN BESTANDEN' if alle_ok else 'UNTERSCHIEDE GEFUNDEN'}**", "",
          "| Prüfung | ok | Details |", "|---|---|---|"]
    for k, v in checks.items():
        det = {a: b for a, b in v.items() if a != "ok"}
        md.append(f"| {k} | {'ja' if v['ok'] else '**NEIN**'} | {det if det else ''} |")
    md += ["", "## Kartenaufbauzeit je Schritt (log_times.txt, beschreibend)", "",
           "| Lauf | Schritte | Summe [ms] | Mittel [ms] | Median [ms] | Max [ms] | Kartengröße Ende | Speicher [MiB] |",
           "|---|---|---|---|---|---|---|---|"]
    for r, t in zt.items():
        md.append(f"| {r} | {t['schritte']} | {t['ms_summe']:.1f} | {t['ms_mittel']:.2f} | {t['ms_median']:.2f} | "
                  f"{t['ms_max']:.2f} | {t['kartengroesse_ende']} | {t['speicher_ende_MiB']} |")
    (out / "comparison.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))

    # Abbildung (abgeleitete Daten -> nur lokal, siehe .gitignore)
    if grid_info:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        g = load_grid(fbk["grid_png"][0], fbk["grid_limits"][0])
        pa, pb = load_step_log(ra / "log_estimated_path.txt"), load_step_log(rb / "log_estimated_path.txt")
        pkt = np.loadtxt(fa["points"][0], ndmin=2)
        fig, ax = plt.subplots(figsize=(8, 8))
        ax.imshow(g.cells, cmap="gray", vmin=0, vmax=1, origin="lower",
                  extent=(g.x_min, g.x_max, g.y_min, g.y_max), interpolation="nearest")
        ax.plot(pkt[:, 0], pkt[:, 1], ".", ms=1, color="tab:orange", label="A: Punktkarte")
        ax.plot(pa[:, 1], pa[:, 2], "-", color="tab:blue", lw=2, label="A: geschätzte Trajektorie")
        ax.plot(pb[:, 1], pb[:, 2], "--", color="tab:red", lw=1, label="B: geschätzte Trajektorie")
        ax.set_aspect("equal")
        ax.set_xlabel("x [m] (MRPT-Kartenframe = Odometrie-Frame, Laser)")
        ax.set_ylabel("y [m]")
        ax.set_title("icp-slam: Occupancy Grid aus B (0,05 m) mit Punktkarte und Trajektorien")
        ax.legend(loc="best", fontsize=8)
        fig.tight_layout()
        fig.savefig(out / "comparison.png", dpi=150)
        plt.close(fig)
    return 0 if alle_ok else 1


if __name__ == "__main__":
    sys.exit(main())
