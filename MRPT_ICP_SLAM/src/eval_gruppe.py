"""Gemeinsame Auswertungsmethodik der Gruppe (Raffael, Branch ``raffael``, ``eval/``) ohne evo/scipy/OpenCV.

Die Projektumgebung enthält evo, scipy und OpenCV nicht. Dieses Modul rechnet die veröffentlichten Definitionen
(``eval/common.py``, ``eval/eval_trajectories.py``, ``eval/cloud_to_grid.py``, ``eval/compare_maps.py``) mit NumPy
nach. ``--selbsttest`` prüft die Nachrechnung an Raffaels eigenen Trajektorien und Karten gegen seine CSV-Tabellen.

ATE:  Zuordnung nächster Nachbar ≤ 20 ms, Projektion auf die Ebene, SE(2)-Umeyama ohne Skalierung, RMSE.
RPE:  Relativbewegung über 1 s, alle Startpunkte.
Karte: belegte Zellen (0,05 m) im Kamerasichtbereich gegen die Referenzkarten raw/corr, F1 mit 10 cm Toleranz.
       Die Nachregistrierung (``*_reg``) der Originalsoftware ist hier nicht enthalten.

  python src/eval_gruppe.py --selbsttest
  python src/eval_gruppe.py --ergebnis results/ali_mrpt_icp
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np

from project_config import PROJECT_ROOT, load_config, project_path
from transforms import align_rigid_2d, quat_to_rotmat, rpy_to_quat

RAFFAEL = PROJECT_ROOT.parent / "EAR_Lab_raffael"
SEQ_T0, SEQ_T1 = 1560004885.446172, 1560004942.385186      # erstes/letztes Farbbild (eval_trajectories.py)
MAX_DIFF, RPE_DT, RES, TOL, CAP = 0.02, 1.0, 0.05, 0.10, 1.0


def t_base_laser() -> np.ndarray:
    """Extrinsik wie in eval/common.py (gerundete Werte aus corridor1-3)."""
    m = np.eye(4)
    m[:3, :3] = quat_to_rotmat(rpy_to_quat(*np.radians([0.91, 2.10, 0.11])))
    m[:3, 3] = [0.1435, -0.0964, 0.9980]
    return m


def eben(T: np.ndarray) -> np.ndarray:
    g = np.arctan2(T[1, 0], T[0, 0])
    m = np.eye(4)
    m[:2, :2] = [[np.cos(g), -np.sin(g)], [np.sin(g), np.cos(g)]]
    m[:2, 3] = T[:2, 3]
    return m


def waagrecht(T0: np.ndarray) -> np.ndarray:
    """Hochachse der ersten base_link-Pose -> z, Boden -> z = 0."""
    up = T0[:3, 2]
    achse = np.cross(up, [0, 0, 1.0])
    s, L = np.linalg.norm(achse), np.eye(4)
    if s > 1e-12:
        k, w = achse / s, np.arctan2(s, up[2])
        K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
        L[:3, :3] = np.eye(3) + np.sin(w) * K + (1 - np.cos(w)) * K @ K
    elif up[2] < 0:
        L[:3, :3] = np.diag([1, -1, -1.0])
    L[2, 3] = -(L[:3, :3] @ T0[:3, 3])[2]
    return L


def lade_tum(pfad: Path) -> np.ndarray:
    a = np.loadtxt(pfad, comments="#")
    a = a[np.argsort(a[:, 0], kind="stable")]
    return a[np.r_[True, np.diff(a[:, 0]) > 0]]


def se3(a: np.ndarray) -> np.ndarray:
    T = np.tile(np.eye(4), (len(a), 1, 1))
    T[:, :3, :3], T[:, :3, 3] = quat_to_rotmat(a[:, 4:8]), a[:, 1:4]
    return T


def lade_schaetzung(pfad: Path, frame: str, ziel: str = "laser") -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(t, (x, y, Gier) im Zielframe, Nivellierung L)"""
    a = lade_tum(pfad)
    T = se3(a)
    planar = np.ptp(a[:, 3]) < 1e-6 and np.abs(a[:, 4:6]).max() < 1e-6
    ext = {"base_link": np.eye(4), "laser": t_base_laser()}
    if planar:
        ext = {k: eben(v) for k, v in ext.items()}
    B = T @ np.linalg.inv(ext[frame])
    L = waagrecht(B[0])
    X = L @ B @ (ext[ziel] if planar else eben(ext[ziel]))
    return a[:, 0], np.c_[X[:, 0, 3], X[:, 1, 3], np.arctan2(X[:, 1, 0], X[:, 0, 0])], L


def lade_gt(pfad: Path) -> tuple[np.ndarray, np.ndarray]:
    a = np.loadtxt(pfad, comments="#")
    R = quat_to_rotmat(a[:, 4:8])
    return a[:, 0], np.c_[a[:, 1:3], np.arctan2(R[:, 1, 0], R[:, 0, 0])]


def matrizen(p: np.ndarray) -> np.ndarray:
    M = np.tile(np.eye(3), (len(p), 1, 1))
    c, s = np.cos(p[:, 2]), np.sin(p[:, 2])
    M[:, 0, 0], M[:, 0, 1], M[:, 1, 0], M[:, 1, 1], M[:, :2, 2] = c, -s, s, c, p[:, :2]
    return M


def zuordnen(t1: np.ndarray, t2: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Wie evo.sync: zu jedem Stempel der kürzeren Folge der nächste der längeren, höchstens MAX_DIFF."""
    kurz, lang, tausch = (t1, t2, False) if len(t2) > len(t1) else (t2, t1, True)
    j = np.array([int(np.argmin(np.abs(lang - t))) for t in kurz])
    i = np.flatnonzero(np.abs(lang[j] - kurz) <= MAX_DIFF)
    return (j[i], i) if tausch else (i, j[i])


def weglaenge(t: np.ndarray, p: np.ndarray, schritt: float = 0.5) -> float:
    g = np.arange(t[0], t[-1], schritt)
    return float(np.linalg.norm(np.diff(np.c_[np.interp(g, t, p[:, 0]), np.interp(g, t, p[:, 1])], axis=0), axis=1).sum())


def auswerten(t_gt_voll, gt_voll, t_est, est, t1: float) -> tuple[dict, dict]:
    k = (t_gt_voll >= SEQ_T0 - 0.03) & (t_gt_voll <= t1 + 0.03)
    tg, g = t_gt_voll[k], gt_voll[k]
    i, j = zuordnen(tg, t_est)
    G, E, tt = g[i], est[j], tg[i]
    T = align_rigid_2d(E[:, :2], G[:, :2])
    A = matrizen(T[None])[0]
    ausg = E[:, :2] @ A[:2, :2].T + A[:2, 2]
    e = np.linalg.norm(ausg - G[:, :2], axis=1)
    a0, b0 = E[:, :2] - E[:, :2].mean(0), G[:, :2] - G[:, :2].mean(0)
    skala = float((b0 * (a0 @ A[:2, :2].T)).sum() / (a0 ** 2).sum())
    q = np.searchsorted(tt, tt + RPE_DT)
    ok = q < len(tt)
    ok[ok] &= np.abs(tt[q[ok]] - tt[ok] - RPE_DT) < 0.05
    m, n = np.flatnonzero(ok), q[ok]
    P, Q = matrizen(E), matrizen(G)
    D = np.linalg.inv(np.linalg.inv(Q[m]) @ Q[n]) @ (np.linalg.inv(P[m]) @ P[n])
    et, er = np.linalg.norm(D[:, :2, 2], axis=1), np.abs(np.degrees(np.arctan2(D[:, 1, 0], D[:, 0, 0])))
    w = np.clip(np.searchsorted(t_est, tg), 1, len(t_est) - 1)
    luecke = np.minimum(np.abs(t_est[w] - tg), np.abs(t_est[w - 1] - tg))
    return {"poses": len(t_est), "poses_matched": len(i),
            "ate2d_rmse_m": float(np.sqrt((e ** 2).mean())), "ate2d_mean_m": float(e.mean()),
            "ate2d_median_m": float(np.median(e)), "ate2d_std_m": float(e.std()), "ate2d_max_m": float(e.max()),
            "rpe_pairs": len(m), "rpe_t_rmse_m": float(np.sqrt((et ** 2).mean())), "rpe_t_median_m": float(np.median(et)),
            "rpe_r_rmse_deg": float(np.sqrt((er ** 2).mean())), "rpe_r_median_deg": float(np.median(er)),
            "scale_sim2": skala, "coverage_pct": float(100 * (luecke <= 0.1).mean()),
            "path_est_m": weglaenge(t_est[j], E), "path_gt_m": weglaenge(tt, G)}, \
        {"t": tt, "fehler": e, "est": ausg, "gt": G, "A": A}


def bewerte_datei(pfad: Path, frame: str, gt: tuple, tag: str) -> tuple[dict, dict]:
    t, p, L = lade_schaetzung(pfad, frame)
    t1 = SEQ_T1 if tag == "full" else SEQ_T0 + 299 / 30
    m, s = auswerten(*gt, t, p, t1)
    tb, pb, _ = lade_schaetzung(pfad, frame, "base_link")
    m["ate2d_rmse_if_gt_is_base_link_m"] = auswerten(*gt, tb, pb, t1)[0]["ate2d_rmse_m"]
    s["L"] = L
    return m, s


# ---------------------------------------------------------------- Karten
def naechster_abstand(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Abstand jeder belegten Zelle von a zur nächsten belegten Zelle von b [m], bei CAP gekappt."""
    p, q = np.argwhere(a).astype(np.float32), np.argwhere(b).astype(np.float32)
    d = [np.sqrt(((p[i:i + 500, None] - q[None]) ** 2).sum(-1).min(1)) for i in range(0, len(p), 500)]
    return np.minimum(np.concatenate(d) * RES, CAP)


def kartenmetriken(a: np.ndarray, b: np.ndarray) -> dict:
    da, db = naechster_abstand(a, b), naechster_abstand(b, a)
    p, r = float((da <= TOL + 1e-6).mean()), float((db <= TOL + 1e-6).mean())
    return {"iou": float((a & b).sum() / (a | b).sum()), "precision": p, "recall": r, "f1": 2 * p * r / max(p + r, 1e-9),
            "chamfer_m": float(da.mean() + db.mean()) / 2}


def kartenvergleich(grid: np.ndarray, ref: np.ndarray, maske: np.ndarray) -> dict:
    a, b, k = (grid == 100) & maske, (ref == 100) & maske, 1 / RES
    zufall = [kartenmetriken(np.roll(grid == 100, (round(k * np.sin(t)), round(k * np.cos(t))), (0, 1)) & maske, b)["f1"]
              for t in np.arange(8) * np.pi / 4]
    return {"occupied": int(a.sum()), "occupied_ref": int(b.sum()), **kartenmetriken(a, b), "f1_chance": float(np.mean(zufall))}


def lies_yaml(pfad: Path) -> dict:
    out = {}
    for z in Path(pfad).read_text(encoding="utf-8").splitlines():
        if ":" in z and not z.startswith("#"):
            k, v = z.split(":", 1)
            out[k.strip()] = v.strip()
    return {"image": out["image"], "resolution": float(out["resolution"]), "origin": json.loads(out["origin"]),
            "negate": int(out["negate"]), "occ": float(out["occupied_thresh"]), "free": float(out["free_thresh"])}


def grid_umrechnen(png: Path, A: np.ndarray, lo: list, form: tuple) -> np.ndarray:
    """warp_grid aus eval/cloud_to_grid.py: Grid starr in den GT-Rahmen, nächster Nachbar."""
    from PIL import Image
    y, bild = lies_yaml(png.with_suffix(".yaml")), np.asarray(Image.open(png).convert("L"))[::-1]
    H, W = form
    X, Y = np.meshgrid(lo[0] + (np.arange(W) + .5) * RES, lo[1] + (np.arange(H) + .5) * RES)
    p = (np.c_[X.ravel(), Y.ravel()] - A[:2, 2]) @ A[:2, :2] - np.array(y["origin"][:2])
    ij = np.floor(p / y["resolution"]).astype(int)
    ok = (ij >= 0).all(1) & (ij[:, 0] < bild.shape[1]) & (ij[:, 1] < bild.shape[0])
    v = (255 - bild[ij[ok, 1], ij[ok, 0]].astype(float)) / 255
    g = np.full(H * W, -1, np.int8)
    g[ok] = np.where(v > y["occ"], 100, np.where(v < y["free"], 0, -1))
    return g.reshape(H, W)


def referenzen() -> tuple[dict, np.ndarray, list]:
    d = RAFFAEL / "results" / "_reference"
    return ({k: np.load(d / k / "grid.npy") for k in ("raw", "corr")}, np.load(d / "visible_mask.npy"),
            lies_yaml(d / "raw" / "grid.yaml")["origin"])


def lade_gt_projekt() -> tuple:
    return lade_gt(project_path(load_config(PROJECT_ROOT / "config" / "dataset_cafe1-1.json")["output"]["data_dir"]) / "gt_tum.txt")


def selbsttest() -> bool:
    gt, alles_ok = lade_gt_projekt(), True
    felder = ["poses_matched", "ate2d_rmse_m", "ate2d_max_m", "rpe_pairs", "rpe_t_rmse_m", "rpe_r_rmse_deg", "scale_sim2",
              "coverage_pct", "path_gt_m", "ate2d_rmse_if_gt_is_base_link_m"]
    for tag in ("full", "300"):
        with open(RAFFAEL / f"results/_summary/trajectories_{tag}.csv", encoding="utf-8") as f:
            for z in csv.DictReader(f):
                m, _ = bewerte_datei(RAFFAEL / f"results/{z['name']}/trajectory_{tag}.tum", "base_link", gt, tag)
                abw = max(abs(m[k] - float(z[k])) / max(abs(float(z[k])), 1e-9) for k in felder)
                alles_ok &= abw < 1e-4
                print(f"{tag:>4} {z['name']:<22} ATE {m['ate2d_rmse_m']:.6f} (Raffael {z['ate2d_rmse_m']})  "
                      f"RPE {m['rpe_t_rmse_m']:.6f} ({z['rpe_t_rmse_m']})  max. rel. Abweichung {abw:.1e}")
    ref, maske, _ = referenzen()
    with open(RAFFAEL / "results/_summary/maps.csv", encoding="utf-8") as f:
        for z in csv.DictReader(f):
            if z["name"].startswith("_"):
                continue
            m = kartenvergleich(np.load(RAFFAEL / f"results/{z['name']}/grid.npy"), ref[z["reference"]], maske)
            abw = max(abs(m[k] - float(z[k])) for k in ("occupied", "iou", "precision", "recall", "f1", "f1_chance", "chamfer_m"))
            alles_ok &= abw < 1e-5
            print(f"Karte {z['name']:<22} {z['reference']:<4} F1 {m['f1']:.6f} (Raffael {z['f1']})  max. Abweichung {abw:.1e}")
    print("SELBSTTEST", "BESTANDEN" if alles_ok else "FEHLGESCHLAGEN")
    return alles_ok


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--selbsttest", action="store_true")
    ap.add_argument("--ergebnis", help="Ordner mit trajectory_*.tum, grid_full.*, meta.json")
    ap.add_argument("--json", help="Kennzahlen zusätzlich als JSON schreiben (neue Datei)")
    a = ap.parse_args()
    if a.selbsttest:
        return 0 if selbsttest() else 1
    d = (PROJECT_ROOT / a.ergebnis).resolve()
    frame, gt, out = json.loads((d / "meta.json").read_text(encoding="utf-8"))["frame"], lade_gt_projekt(), {}
    for tag in ("full", "300"):
        out[tag], s = bewerte_datei(d / f"trajectory_{tag}.tum", frame, gt, tag)
        if tag == "full":
            ref, maske, lo = referenzen()
            g = grid_umrechnen(d / "grid_full.png", s["A"], lo, maske.shape)
            out["karte"] = {k: kartenvergleich(g, r, maske) for k, r in ref.items()}
    print(json.dumps(out, indent=2))
    if a.json:
        with open(PROJECT_ROOT / a.json, "x", encoding="utf-8") as f:
            json.dump(out, f, indent=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
