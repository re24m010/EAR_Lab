"""Trajektorienmetriken in SE(2): Ausrichtung, APE/ATE und RPE.

Definitionen (in Anlehnung an Sturm et al., IROS 2012, und Umeyama, PAMI 1991):

* Ausrichtung „startpose“: T = gt_0 ⊕ est_0⁻¹ am ersten gemeinsamen gültigen Paar; misst die
  akkumulierte Drift ab dem Start.
* Ausrichtung „se2“: Least-Squares-Starrkörpertransformation ohne Skalierung (Umeyama/Kabsch) über alle
  gültigen Positionen; misst die globale Formtreue unabhängig vom Startfehler.
* APE (= ATE): je Pose Positionsfehler ‖p_gt − p_est,ausgerichtet‖ und Gierfehler |wrap(ψ_gt − ψ_est)|.
* RPE: für Posenpaare (i, j) mit Wegabstand Δ entlang der Referenz:
  E = (gt_i⁻¹ ⊕ gt_j)⁻¹ ⊕ (est_i⁻¹ ⊕ est_j); Translation ‖E_xy‖, Rotation |E_ψ|. Unabhängig von der Ausrichtung.
"""

from __future__ import annotations

import numpy as np

from transforms import align_rigid_2d, se2_compose, se2_inverse, se2_relative, wrap_angle


def kennzahlen(werte: np.ndarray) -> dict:
    w = np.asarray(werte, dtype=float)
    if w.size == 0:
        return {"n": 0}
    return {"n": int(w.size), "rmse": float(np.sqrt(np.mean(w ** 2))), "mittel": float(w.mean()),
            "median": float(np.median(w)), "max": float(w.max()), "std": float(w.std())}


def ausrichtung(est: np.ndarray, gt: np.ndarray, maske: np.ndarray, art: str) -> np.ndarray:
    """SE(2)-Transformation T (tx, ty, θ), sodass T ⊕ est möglichst auf gt liegt."""
    i = np.flatnonzero(maske)
    if i.size == 0:
        raise ValueError("keine gültigen Paare")
    if art == "startpose":
        return se2_compose(gt[i[0]], se2_inverse(est[i[0]]))
    if art == "se2":
        return align_rigid_2d(est[i, :2], gt[i, :2])
    raise ValueError(f"unbekannte Ausrichtung {art!r}")


def ape(est: np.ndarray, gt: np.ndarray, maske: np.ndarray, art: str) -> dict:
    T = ausrichtung(est, gt, maske, art)
    ausgerichtet = se2_compose(np.broadcast_to(T, est.shape), est)
    e_pos = np.linalg.norm(ausgerichtet[:, :2] - gt[:, :2], axis=1)
    e_rot = np.degrees(np.abs(wrap_angle(ausgerichtet[:, 2] - gt[:, 2])))
    return {"transformation": {"tx": float(T[0]), "ty": float(T[1]), "theta_grad": float(np.degrees(T[2]))},
            "translation_m": kennzahlen(e_pos[maske]), "rotation_grad": kennzahlen(e_rot[maske]),
            "fehler_pos": e_pos, "fehler_rot": e_rot, "ausgerichtet": ausgerichtet}


def rpe_paare(gt: np.ndarray, maske: np.ndarray, delta_m: float) -> tuple[np.ndarray, np.ndarray]:
    """Indexpaare (i, j) gültiger Posen mit Wegabstand ≥ delta_m entlang der Referenz (jeweils erstes j)."""
    i = np.flatnonzero(maske)
    s = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(gt[i, :2], axis=0), axis=1))])
    j_pos = np.searchsorted(s, s + delta_m, side="left")
    ok = j_pos < i.size
    return i[ok], i[j_pos[ok]]


def rpe(est: np.ndarray, gt: np.ndarray, maske: np.ndarray, delta_m: float) -> dict:
    a, b = rpe_paare(gt, maske, delta_m)
    rel_gt = se2_relative(gt[a], gt[b])
    rel_est = se2_relative(est[a], est[b])
    e = se2_relative(rel_gt, rel_est)
    e_t = np.linalg.norm(e[:, :2], axis=1)
    e_r = np.degrees(np.abs(wrap_angle(e[:, 2])))
    weg = np.linalg.norm(rel_gt[:, :2], axis=1)
    return {"delta_m": delta_m, "paare": int(a.size), "translation_m": kennzahlen(e_t),
            "rotation_grad": kennzahlen(e_r),
            "translation_prozent_des_abstands": kennzahlen(100 * e_t / np.maximum(weg, 1e-9)),
            "fehler_t": e_t, "fehler_r": e_r, "i": a}


def ausreisser_paare(t: np.ndarray, posen: np.ndarray, max_geschwindigkeit: float) -> np.ndarray:
    """Indizes der Posen an Schritten mit unplausibler Geschwindigkeit (Definition wie check_data.py:
    Positionsschritt / Zeitschritt > max_geschwindigkeit); jeweils beide Posen des Schritts."""
    v = np.linalg.norm(np.diff(posen[:, :2], axis=0), axis=1) / np.diff(t)
    schlecht = np.flatnonzero(v > max_geschwindigkeit)
    return np.unique(np.concatenate([schlecht, schlecht + 1])) if schlecht.size else np.array([], dtype=int)
