"""Wissenschaftliche Auswertung der icp-slam-Baseline (Läufe A und B) gegen Radodometrie und Ground Truth.

Grundlagen (documentation/mrpt_setup.md, Abschnitte 10 und 11):
* MRPT-Kartenframe = Odometrie-Frame (Laser). Geschätzte Posen sind Laserposen; ausgewertet wird je Scan der
  Schritt 2k+1 (nach Verarbeitung des Scans) aus log_estimated_path.txt.
* Radodometrie = absolute Laser-Odometrie aus dem Rawlog-Index (identisch zum Inhalt des Rawlogs).
* Ground Truth: /gt mit exakt gleichem Zeitstempel wie der Scan (keine Interpolation). Zwei Interpretationen:
  „laser“ (/gt beschreibt den Laser-Frame, Ergebnis der Datenprüfung) und „base_link“ (wie in der Bag
  deklariert; Laserpose = /gt ⊕ T_base_laser). Scans ohne GT-Pose werden ausgelassen.
* Bekannte GT-Ausreißer (Schritte > max_plausible_speed_mps, Definition wie check_data.py) werden in einer
  Sensitivitätsvariante ausgeschlossen; Hauptergebnis mit allen gültigen GT-Posen.
* Metriken: src/trajektorien_metriken.py (APE mit Startposen- und SE(2)-Ausrichtung ohne Skalierung, RPE).

Ausgabe (neuer Ordner, wird nicht überschrieben): auswertung.json, auswertung.md, Abbildungen *.png.
Aufruf:
  python src/auswertung_baseline.py --a results/icp_slam/obs2801_A_classic --b results/icp_slam/obs2801_B_classic_grid
      --name corridor1-3_obs2801 --out results/icp_slam/auswertung_obs2801
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from dataset import gt_base_and_laser_poses, gt_se2, load_poses, load_scans, load_tf_static, lookup_static
from icp_slam_io import classify_grid, find_map_files, load_grid, load_step_log
from project_config import PROJECT_ROOT, load_config, project_path
from trajektorien_metriken import ape, ausreisser_paare, rpe
from transforms import path_length, se2_compose

# Referenzpalette (dataviz-Skill, references/palette.md), feste Reihenfolge; GT als neutrale Referenz
FARBE = {"gt": "#191919", "icp": "#257de0", "odo": "#f47230", "text2": "#666666", "raster": "#e6e6e6"}
INTERPRETATIONEN = ("laser", "base_link")
AUSRICHTUNGEN = ("startpose", "se2")
RPE_DELTAS_M = (1.0, 5.0)
MAX_EINFUEGEDISTANZ_M = 30.0


def ohne_arrays(d):
    """Entfernt numpy-Arrays (Einzelfehler) aus Ergebnis-Dicts für die JSON-Ausgabe."""
    if isinstance(d, dict):
        return {k: ohne_arrays(v) for k, v in d.items() if not isinstance(v, np.ndarray)}
    return d


def zeitstatistik(lauf: Path, meta: dict) -> dict:
    t = np.loadtxt(lauf / "log_times.txt", ndmin=2)
    sp = np.loadtxt(lauf / "log_MemoryUsage.txt", ndmin=2)
    scan = t[1::2, 0]
    einfuegen = np.flatnonzero(np.diff(np.concatenate([[0], t[:, 1]])) > 0)
    return {"schritte": int(t.shape[0]), "kartenaufbau_ms_summe": float(t[:, 0].sum()),
            "scan_schritte_ms": {"mittel": float(scan.mean()), "median": float(np.median(scan)),
                                 "p95": float(np.percentile(scan, 95)), "max": float(scan.max())},
            "odometrie_schritte_ms_max": float(t[0::2, 0].max()),
            "keyframes": int(t[-1, 1]), "keyframe_schritte": einfuegen.tolist(),
            "speicher_MiB": {"start": float(sp[0, 1] / 2**20), "ende": float(sp[-1, 1] / 2**20),
                             "max": float(sp[:, 1].max() / 2**20)},
            "gesamtdauer_s_inkl_visualisierung": meta["wall_time_s"]}


def tabelle_ape(ergebnis: dict) -> list[str]:
    z = ["| GT-Interpretation | Trajektorie | Ausrichtung | n | RMSE [m] | Mittel [m] | Median [m] | Max [m] | "
         "Gier-RMSE [°] | Gier-Max [°] |", "|---|---|---|---|---|---|---|---|---|---|"]
    for interp, je in ergebnis.items():
        for traj, aus in je.items():
            for art, r in aus.items():
                t, w = r["translation_m"], r["rotation_grad"]
                z.append(f"| {interp} | {traj} | {art} | {t['n']} | {t['rmse']:.3f} | {t['mittel']:.3f} | "
                         f"{t['median']:.3f} | {t['max']:.3f} | {w['rmse']:.2f} | {w['max']:.2f} |")
    return z


def tabelle_rpe(ergebnis: dict) -> list[str]:
    z = ["| GT-Interpretation | Trajektorie | Δ [m] | Paare | Transl.-RMSE [m] | Transl.-Median [m] | Transl.-Max [m] | "
         "Rot.-RMSE [°] | Rot.-Median [°] | Rot.-Max [°] |", "|---|---|---|---|---|---|---|---|---|---|"]
    for interp, je in ergebnis.items():
        for traj, deltas in je.items():
            for d, r in deltas.items():
                t, w = r["translation_m"], r["rotation_grad"]
                z.append(f"| {interp} | {traj} | {d} | {r['paare']} | {t['rmse']:.3f} | {t['median']:.3f} | "
                         f"{t['max']:.3f} | {w['rmse']:.2f} | {w['median']:.2f} | {w['max']:.2f} |")
    return z


def main() -> int:
    ap_ = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap_.add_argument("--a", required=True, help="Lauf A (Punktkarte)")
    ap_.add_argument("--b", required=True, help="Lauf B (Punktkarte + Occupancy Grid)")
    ap_.add_argument("--name", required=True, help="Rawlog-Name (results/rawlog/<name>)")
    ap_.add_argument("--out", required=True)
    args = ap_.parse_args()
    ra, rb = (PROJECT_ROOT / args.a).resolve(), (PROJECT_ROOT / args.b).resolve()
    out = (PROJECT_ROOT / args.out).resolve()
    if out.exists():
        raise SystemExit(f"{out} existiert bereits – vorhandene Ergebnisse werden nicht überschrieben")

    cfg = load_config()
    data_dir = project_path(cfg["output"]["data_dir"])
    idx = pd.read_csv(project_path(f"results/rawlog/{args.name}/{args.name}_index.csv"), float_precision="round_trip")
    n = len(idx)
    ma = json.loads((ra / "run_meta.json").read_text(encoding="utf-8"))
    mb = json.loads((rb / "run_meta.json").read_text(encoding="utf-8"))
    if not (ma["ok"] and mb["ok"]):
        raise SystemExit("mindestens ein Lauf ist nicht vollständig (run_meta.json: ok = false)")

    # --- Trajektorien (Laserposen)
    schritte = load_step_log(ra / "log_estimated_path.txt")
    if schritte.shape[0] != 2 * n:
        raise SystemExit(f"{schritte.shape[0]} Schritte statt {2 * n}")
    icp = schritte[1::2, 1:]
    odo = idx[["odom_laser_x", "odom_laser_y", "odom_laser_yaw"]].to_numpy()
    traj = {"ICP-SLAM": icp, "Radodometrie": odo}

    gt = load_poses(data_dir, "gt")
    ext = lookup_static(load_tf_static(data_dir), cfg["frames"]["base"], cfg["frames"]["laser"]).se2()
    gt_row = idx["gt_row"].to_numpy()
    hat_gt = idx["has_gt"].to_numpy(bool) & (gt_row >= 0)
    # Ausreißer (Definition wie check_data.py: rohe /gt-Posen, alle GT-Zeilen in zeitlicher Reihenfolge)
    gt_t = gt["t"].to_numpy()
    aus_zeilen = ausreisser_paare(gt_t, gt_se2(gt), cfg["checks"]["max_plausible_speed_mps"])
    ist_aus = np.isin(gt_row, aus_zeilen) & hat_gt
    masken = {"alle_gueltigen_gt": hat_gt, "ohne_gt_ausreisser": hat_gt & ~ist_aus}

    gt_laser = {}
    for interp in INTERPRETATIONEN:
        _, laser = gt_base_and_laser_poses(gt, ext, interp)
        p = np.full((n, 3), np.nan)
        p[hat_gt] = laser[gt_row[hat_gt]]
        gt_laser[interp] = p

    abdeckung = {
        "scans_im_datensatz": 2802, "scans_im_rawlog": n,
        "scan_indizes": [int(idx["scan_index"].iloc[0]), int(idx["scan_index"].iloc[-1])],
        "ausgelassen": "Scan 0 (23,8 ms vor der ersten Odometriemessung; keine Extrapolation)",
        "geschaetzte_posen_endlich": int(np.isfinite(icp).all(axis=1).sum()),
        "scans_mit_gt": int(hat_gt.sum()), "scans_ohne_gt": idx.loc[~hat_gt, "scan_index"].astype(int).tolist(),
        "gt_ausreisser_ereignisse": int((np.linalg.norm(np.diff(gt_se2(gt)[:, :2], axis=0), axis=1) / np.diff(gt_t)
                                         > cfg["checks"]["max_plausible_speed_mps"]).sum()),
        "gt_posen_an_ausreissern": int(aus_zeilen.size),
        "scans_an_gt_ausreissern": idx.loc[ist_aus, "scan_index"].astype(int).tolist(),
        "posen_ohne_ausreisser": int(masken["ohne_gt_ausreisser"].sum()),
        "anteil_scans_mit_gt": float(hat_gt.mean()),
        "weglaenge_m": {"gt_laser": path_length(gt_laser["laser"][hat_gt, :2]),
                        "icp_slam": path_length(icp[:, :2]), "radodometrie": path_length(odo[:, :2])},
        "dauer_s": float((idx["stamp_ns"].iloc[-1] - idx["stamp_ns"].iloc[0]) * 1e-9),
    }

    # --- APE und RPE
    ape_erg: dict = {m: {i: {t: {} for t in traj} for i in INTERPRETATIONEN} for m in masken}
    rpe_erg: dict = {m: {i: {t: {} for t in traj} for i in INTERPRETATIONEN} for m in masken}
    roh: dict = {}
    for mname, maske in masken.items():
        for interp in INTERPRETATIONEN:
            for tname, est in traj.items():
                for art in AUSRICHTUNGEN:
                    r = ape(est, gt_laser[interp], maske, art)
                    ape_erg[mname][interp][tname][art] = ohne_arrays(r)
                    roh[(mname, interp, tname, art)] = r
                for d in RPE_DELTAS_M:
                    r = rpe(est, gt_laser[interp], maske, d)
                    rpe_erg[mname][interp][tname][f"{d:g}"] = ohne_arrays(r)
                    roh[(mname, interp, tname, f"rpe{d:g}")] = r

    # --- Laufzeit, Speicher, Karten
    zeit = {"A": zeitstatistik(ra, ma), "B": zeitstatistik(rb, mb)}
    karten_a, karten_b = find_map_files(ra), find_map_files(rb)
    punkte = np.loadtxt(karten_a["points"][0], ndmin=2)
    g = load_grid(karten_b["grid_png"][0], karten_b["grid_limits"][0])
    grid_info = {"size_x": g.size_x, "size_y": g.size_y, "aufloesung_m": [g.resolution_x, g.resolution_y],
                 "grenzen_m": [g.x_min, g.x_max, g.y_min, g.y_max], **classify_grid(g.cells)}

    # --- Einfluss der Strahlen ≥ 30 m auf das Grid (nur Keyframes werden eingefügt)
    scans = load_scans(data_dir)
    kf_schritte = np.array(zeit["B"]["keyframe_schritte"])
    if np.any(kf_schritte % 2 == 0):
        raise SystemExit("Keyframe an einem Odometrie-Schritt – unerwartet")
    kf_scans = (kf_schritte - 1) // 2
    sel = idx["scan_index"].to_numpy()
    r_kf = scans.ranges[sel[kf_scans]].astype(float)
    v_kf = scans.valid_mask()[sel[kf_scans]]
    weit = v_kf & (r_kf >= MAX_EINFUEGEDISTANZ_M)
    posen_b = load_step_log(rb / "log_estimated_path.txt")[kf_schritte, 1:]
    endpunkte = []
    for k in range(len(kf_scans)):
        a_ = scans.angles[weit[k]]
        rr = r_kf[k, weit[k]]
        lokal = np.column_stack([rr * np.cos(a_), rr * np.sin(a_), np.zeros_like(rr)])
        endpunkte.append(se2_compose(np.broadcast_to(posen_b[k], lokal.shape), lokal)[:, :2])
    endpunkte = np.vstack(endpunkte) if endpunkte else np.zeros((0, 2))
    ix = np.floor((endpunkte[:, 0] - g.x_min) / g.resolution_x).astype(int)
    iy = np.floor((endpunkte[:, 1] - g.y_min) / g.resolution_y).astype(int)
    im_grid = (ix >= 0) & (ix < g.size_x) & (iy >= 0) & (iy < g.size_y)
    zellen = set(zip(ix[im_grid], iy[im_grid]))
    px = np.rint(g.cells * 255)
    kl = {"belegt": 0, "frei": 0, "unbeobachtet": 0}
    for cx, cy in zellen:
        v = px[cy, cx]
        kl["belegt" if v < 127 else "frei" if v > 128 else "unbeobachtet"] += 1
    alle_r = scans.ranges[sel].astype(float)
    alle_v = scans.valid_mask()[sel]
    weit30 = {
        "keyframes": int(len(kf_scans)), "gueltige_strahlen_in_keyframes": int(v_kf.sum()),
        "strahlen_ab_30m_in_keyframes": int(weit.sum()),
        "anteil_in_keyframes": float(weit.sum() / max(v_kf.sum(), 1)),
        "keyframes_mit_strahl_ab_30m": int(weit.any(axis=1).sum()),
        "max_distanz_in_keyframes_m": float(r_kf[v_kf].max()),
        "endpunkt_zellen_ab_30m": len(zellen), "endpunkt_zellen_ausserhalb_grid": int((~im_grid).sum()),
        "klassen_dieser_zellen_im_grid": kl,
        "zum_vergleich_alle_scans": {"gueltige_strahlen": int(alle_v.sum()),
                                     "ab_30m": int((alle_v & (alle_r >= MAX_EINFUEGEDISTANZ_M)).sum())},
        "hinweis": "Strahlen ≥ 30 m tragen im Grid Freiraum nur bis 30 m ein und keine belegte Zelle "
                   "(COccupancyGridMap2D_insert.cpp); die Punktkarte enthält ihre Endpunkte.",
    }

    # --- Ergebnisse schreiben
    out.mkdir(parents=True)
    ergebnis = {"lauf_a": str(ra.relative_to(PROJECT_ROOT)), "lauf_b": str(rb.relative_to(PROJECT_ROOT)),
                "rawlog": args.name, "kartenframe": "MRPT-Kartenframe = Odometrie-Frame (Laser)",
                "abdeckung": abdeckung, "ape": ape_erg, "rpe": rpe_erg, "zeit_speicher": zeit,
                "punktkarte": {"punkte": int(punkte.shape[0]),
                               "grenzen_m": [float(punkte[:, 0].min()), float(punkte[:, 0].max()),
                                             float(punkte[:, 1].min()), float(punkte[:, 1].max())]},
                "occupancy_grid": grid_info, "strahlen_ab_30m": weit30}
    (out / "auswertung.json").write_text(json.dumps(ergebnis, indent=2, ensure_ascii=False), encoding="utf-8")

    md = [f"# Auswertung icp-slam-Baseline: {args.name}", "",
          f"- Lauf A: `{ergebnis['lauf_a']}`, Lauf B: `{ergebnis['lauf_b']}`",
          f"- {ergebnis['kartenframe']}; Trajektorien: geschätzte Laserposen nach jedem Scan", "",
          "## Abdeckung", "", "```", json.dumps(abdeckung, indent=2, ensure_ascii=False), "```", ""]
    for mname in masken:
        md += [f"## APE ({mname})", ""] + tabelle_ape(ape_erg[mname]) + ["", f"## RPE ({mname})", ""]
        md += tabelle_rpe(rpe_erg[mname]) + [""]
    md += ["## Laufzeit und Speicher", "", "```", json.dumps(zeit, indent=2, ensure_ascii=False), "```", "",
           "## Karten", "", f"- Punktkarte (A): {ergebnis['punktkarte']}", f"- Occupancy Grid (B): {grid_info}", "",
           "## Strahlen ≥ 30 m", "", "```", json.dumps(weit30, indent=2, ensure_ascii=False), "```"]
    (out / "auswertung.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    abbildungen(out, traj, gt_laser, hat_gt, ist_aus, idx, roh, punkte, g, icp, endpunkte, kf_scans)
    print("\n".join(md[:12]))
    print(f"Ausgabe: {out}")
    return 0


def _achsen(ax):
    ax.grid(True, color=FARBE["raster"], lw=0.6)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(FARBE["text2"])
    ax.tick_params(colors=FARBE["text2"], labelsize=8)


def abbildungen(out, traj, gt_laser, hat_gt, ist_aus, idx, roh, punkte, g, icp, endpunkte, kf_scans):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 9, "axes.titlesize": 10, "axes.labelcolor": FARBE["text2"]})
    t = (idx["stamp_ns"].to_numpy() - idx["stamp_ns"].iloc[0]) * 1e-9

    # 1) Trajektorien im gt_map-Frame (SE(2)-Ausrichtung, GT-Interpretation laser)
    fig, ax = plt.subplots(figsize=(7.5, 6.5))
    gtl = gt_laser["laser"]
    ax.plot(gtl[hat_gt, 0], gtl[hat_gt, 1], "-", color=FARBE["gt"], lw=2, label="Ground Truth (laser)")
    ax.plot(*roh[("alle_gueltigen_gt", "laser", "ICP-SLAM", "se2")]["ausgerichtet"][:, :2].T, "-",
            color=FARBE["icp"], lw=1.5, label="ICP-SLAM (A = B)")
    ax.plot(*roh[("alle_gueltigen_gt", "laser", "Radodometrie", "se2")]["ausgerichtet"][:, :2].T, "--",
            color=FARBE["odo"], lw=1.5, label="Radodometrie")
    ax.plot(gtl[ist_aus, 0], gtl[ist_aus, 1], "o", mfc="none", mec=FARBE["gt"], ms=8, mew=1,
            label="GT-Posen an Ausreißern")
    ax.plot(*gtl[np.flatnonzero(hat_gt)[0], :2], "s", color=FARBE["gt"], ms=8, label="Start")
    ax.set_aspect("equal")
    ax.set_xlabel("x [m] (gt_map)")
    ax.set_ylabel("y [m] (gt_map)")
    ax.set_title("Trajektorien, SE(2)-ausgerichtet ohne Skalierung (GT-Interpretation „laser“)")
    ax.legend(loc="best", fontsize=8, frameon=False)
    _achsen(ax)
    fig.tight_layout()
    fig.savefig(out / "abb1_trajektorien.png", dpi=160)
    plt.close(fig)

    # 2) APE über der Zeit (beide Ausrichtungen, laser)
    fig, axs = plt.subplots(2, 1, figsize=(8, 5.5), sharex=True)
    for ax, art, titel in zip(axs, ("startpose", "se2"), ("Startposen-Ausrichtung", "SE(2)-Ausrichtung")):
        for tname, farbe, stil in (("ICP-SLAM", FARBE["icp"], "-"), ("Radodometrie", FARBE["odo"], "--")):
            e = roh[("alle_gueltigen_gt", "laser", tname, art)]["fehler_pos"].copy()
            e[~hat_gt] = np.nan
            ax.plot(t, e, stil, color=farbe, lw=1.5, label=tname)
        ax.set_ylabel("Positionsfehler [m]")
        ax.set_title(f"APE über der Zeit – {titel} (GT „laser“)")
        ax.set_ylim(bottom=0)
        _achsen(ax)
    axs[0].legend(loc="upper left", fontsize=8, frameon=False)
    axs[1].set_xlabel("Zeit seit Scan 1 [s]")
    fig.tight_layout()
    fig.savefig(out / "abb2_ape_zeit.png", dpi=160)
    plt.close(fig)

    # 3) RPE-Verteilungen (Δ = 1 m und 5 m)
    fig, axs = plt.subplots(1, 2, figsize=(8, 3.8))
    for ax, schluessel, einheit in ((axs[0], "fehler_t", "Translation [m]"), (axs[1], "fehler_r", "Rotation [°]")):
        daten, beschr, farben = [], [], []
        for d in ("1", "5"):
            for tname, farbe in (("ICP-SLAM", FARBE["icp"]), ("Radodometrie", FARBE["odo"])):
                daten.append(roh[("alle_gueltigen_gt", "laser", tname, f"rpe{d}")][schluessel])
                beschr.append(f"{'ICP' if tname == 'ICP-SLAM' else 'Odo'}\nΔ={d} m")
                farben.append(farbe)
        bp = ax.boxplot(daten, patch_artist=True, widths=0.55, showfliers=True,
                        flierprops={"marker": ".", "markersize": 3, "markerfacecolor": FARBE["text2"],
                                    "markeredgecolor": "none"},
                        medianprops={"color": FARBE["gt"], "lw": 1.5})
        for patch, farbe in zip(bp["boxes"], farben):
            patch.set_facecolor(farbe)
            patch.set_edgecolor("white")
        ax.set_xticks(range(1, len(beschr) + 1), beschr)
        ax.set_ylabel(einheit)
        _achsen(ax)
    fig.suptitle("RPE (GT „laser“, alle gültigen GT-Posen)", fontsize=10)
    fig.tight_layout()
    fig.savefig(out / "abb3_rpe.png", dpi=160)
    plt.close(fig)

    # 4) Punktkarte und Occupancy Grid (MRPT-Kartenframe = Odometrie-Frame)
    for name, mit_grid in (("abb4_punktkarte.png", False), ("abb5_occupancy_grid.png", True)):
        fig, ax = plt.subplots(figsize=(7.5, 7))
        if mit_grid:
            ax.imshow(g.cells, cmap="gray", vmin=0, vmax=1, origin="lower", interpolation="nearest",
                      extent=(g.x_min, g.x_max, g.y_min, g.y_max))
            if len(endpunkte):
                ax.plot(endpunkte[:, 0], endpunkte[:, 1], "x", color=FARBE["odo"], ms=3, mew=0.8,
                        label="Endpunkte ≥ 30 m (nicht eingetragen)")
            ax.set_title(f"Occupancy Grid (B), 0,05 m, {len(kf_scans)} Keyframes")
        else:
            ax.plot(punkte[:, 0], punkte[:, 1], ".", color=FARBE["gt"], ms=0.8, label="Punktkarte (A)")
            ax.set_title(f"2D-Punktkarte (A), {punkte.shape[0]} Punkte")
            _achsen(ax)
        ax.plot(icp[:, 0], icp[:, 1], "-", color=FARBE["icp"], lw=1.5, label="ICP-SLAM-Trajektorie")
        ax.set_aspect("equal")
        ax.set_xlabel("x [m] (MRPT-Kartenframe = Odometrie-Frame)")
        ax.set_ylabel("y [m]")
        ax.legend(loc="best", fontsize=8, frameon=not mit_grid)
        fig.tight_layout()
        fig.savefig(out / name, dpi=200)
        plt.close(fig)


if __name__ == "__main__":
    sys.exit(main())
