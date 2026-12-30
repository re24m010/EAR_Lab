"""Abbildungen für die Folien zu MRPT ICP auf cafe1-1 (nur lokal, CC BY-ND). Stil wie Raffaels eval/common.py.

  python src/cafe_abbildungen.py      -> praesentation/abb_*.png (werden bei jedem Aufruf neu erzeugt)
"""

from __future__ import annotations

import json
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FuncFormatter

from eval_gruppe import RAFFAEL, RES, SEQ_T0, SEQ_T1, bewerte_datei, grid_umrechnen, lade_gt_projekt, referenzen
from project_config import PROJECT_ROOT

ZIEL, ERG = PROJECT_ROOT / "praesentation", PROJECT_ROOT / "results" / "ali_mrpt_icp"
TINTE, GRUEN, GRAU = "#14323C", "#1b9e6b", "#5A6B70"
KOMMA = FuncFormatter(lambda v, _: f"{v:g}".replace(".", ",").replace("-", "\u2212"))
plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Calibri", "Arial"], "font.size": 15,
                     "text.color": TINTE, "axes.labelcolor": TINTE, "xtick.color": GRAU, "ytick.color": GRAU,
                     "axes.edgecolor": "#C9D3D5", "axes.spines.top": False, "axes.spines.right": False})


def speichern(fig, name: str) -> None:
    fig.savefig(ZIEL / name, dpi=200, bbox_inches="tight", pad_inches=0.05)
    plt.close(fig)
    print(ZIEL / name)


def main() -> int:
    ZIEL.mkdir(exist_ok=True)
    gt = lade_gt_projekt()
    _, icp = bewerte_datei(ERG / "trajectory_full.tum", "laser", gt, "full")
    _, odo = bewerte_datei(RAFFAEL / "results/odometrie/trajectory_full.tum", "base_link", gt, "full")
    _, rta = bewerte_datei(RAFFAEL / "results/raffael_rtabmap/trajectory_full.tum", "base_link", gt, "full")
    k = (gt[0] >= SEQ_T0) & (gt[0] <= SEQ_T1)
    g = gt[1][k]

    fig, ax = plt.subplots(figsize=(7.6, 4.3))
    ax.plot(g[:, 0], g[:, 1], color="#B8C2C4", lw=5, label="Ground Truth", solid_capstyle="round")
    for s, n, f, ls in ((rta, "RTAB-Map", "#0b4f8a", (0, (6, 2))), (odo, "Radodometrie", "#333333", ":"), (icp, "MRPT ICP", GRUEN, "-")):
        ax.plot(s["est"][:, 0], s["est"][:, 1], color=f, ls=ls, lw=2, label=n)
    ax.set_aspect("equal")
    ax.set(xlabel="x (m)", ylabel="y (m)")
    ax.xaxis.set_major_formatter(KOMMA), ax.yaxis.set_major_formatter(KOMMA)
    ax.grid(color="#E6EBEC", lw=0.8), ax.set_axisbelow(True)
    ax.legend(ncol=2, loc="upper center", bbox_to_anchor=(0.5, 1.45), frameon=False)
    speichern(fig, "abb_trajektorien.png")

    ref, maske, lo = referenzen()
    karte = grid_umrechnen(ERG / "grid_full.png", icp["A"], lo, maske.shape)
    bild = np.ones((*maske.shape, 3))
    bild[maske] = matplotlib.colors.to_rgb("#EEF3F3")
    bild[(ref["corr"] == 100) & maske] = matplotlib.colors.to_rgb("#F0A878")
    bild[karte == 100] = matplotlib.colors.to_rgb("#AEBBBE")
    bild[(karte == 100) & maske] = matplotlib.colors.to_rgb(TINTE)
    H, W = maske.shape
    fig, ax = plt.subplots(figsize=(7.6, 5.0))
    ax.imshow(bild, origin="lower", extent=[lo[0], lo[0] + W * RES, lo[1], lo[1] + H * RES], interpolation="nearest")
    ax.plot(g[:, 0], g[:, 1], color=GRUEN, lw=1.6)
    ax.xaxis.set_major_formatter(KOMMA), ax.yaxis.set_major_formatter(KOMMA)
    ax.set(xlabel="x (m)", ylabel="y (m)")
    griffe = [plt.Line2D([], [], marker="s", ls="", ms=10, color=c) for c in (TINTE, "#AEBBBE", "#F0A878")] + [plt.Line2D([], [], color=GRUEN)]
    ax.legend(griffe, ["Laserkarte, bewertet", "Laserkarte, außerhalb der Kamerasicht", "Referenz (korrigierte Tiefe)", "Fahrweg (GT)"], ncol=2,
              loc="upper center", bbox_to_anchor=(0.5, 1.22), frameon=False, fontsize=13, handletextpad=0.4, columnspacing=1.2)
    speichern(fig, "abb_karte.png")

    namen = {"baseline": "Baseline (offizielle Werte)", "loc0.05": "ICP alle 0,05 m (statt 0,2 m)", "loc0.5": "ICP alle 0,5 m",
             "ins0.5": "Karteneintrag alle 0,5 m (statt 1,2 m)", "ins2.0": "Karteneintrag alle 2,0 m", "dec1": "jeder Scanpunkt (statt jeder 5.)",
             "dec10": "jeder 10. Scanpunkt", "thr0.15": "Zuordnung bis 0,15 m (statt 0,3 m)", "thr0.6": "Zuordnung bis 0,6 m",
             "lm": "Levenberg-Marquardt", "gridmatch": "ICP gegen das Grid"}
    z = json.loads((PROJECT_ROOT / "results/cafe1-1/parameterstudie/parameterstudie.json").read_text(encoding="utf-8"))
    odo_ate = z[0]["ate2d_rmse_m"]
    z = sorted(z[1:], key=lambda r: -r["ate2d_rmse_m"])
    fig, ax = plt.subplots(figsize=(7.0, 5.4))
    for i, r in enumerate(z):
        basis = r["variante"] == "baseline"
        ax.barh(i, r["ate2d_rmse_m"], height=0.55, color=GRUEN if basis else "#9DB4B8")
        ax.text(r["ate2d_rmse_m"] + 0.0015, i, f"{r['ate2d_rmse_m']:.3f}".replace(".", ","), va="center", fontsize=14, fontweight="bold" if basis else None)
    ax.axvline(odo_ate, color=GRAU, lw=1.5, ls=(0, (6, 4)))
    ax.text(odo_ate, len(z) - 0.15, f"Radodometrie {odo_ate:.3f}".replace(".", ","), ha="center", va="bottom", color=GRAU, fontsize=14)
    ax.set_yticks(range(len(z)), [namen[r["variante"]] for r in z], color=TINTE)
    ax.set(xlim=(0, 0.148), xlabel="ATE (m)")
    ax.xaxis.set_major_formatter(KOMMA), ax.tick_params(axis="y", length=0), ax.spines["left"].set_visible(False)
    speichern(fig, "abb_parameterstudie.png")

    # Sichtwinkel: aufgezeichneter Scan 180°, Sensorangabe im Datensatzpaper 270°, Farbkamera 69°
    from matplotlib.patches import Wedge
    fig, ax = plt.subplots(figsize=(4.6, 4.4))
    ax.add_patch(Wedge((0, 0), 1.0, -45, 225, facecolor="none", edgecolor=GRAU, lw=1.5, ls=(0, (6, 4))))
    ax.add_patch(Wedge((0, 0), 0.96, 0, 180, facecolor="#BFE3D3", edgecolor=GRUEN, lw=2))
    ax.add_patch(Wedge((0, 0), 0.62, 90 - 34.5, 90 + 34.5, facecolor="#F0A878", edgecolor="#C8560F", lw=1.5))
    ax.plot(0, 0, "o", color=TINTE, ms=11)
    ax.text(0, 0.42, "Kamera\n69°", ha="center", va="center", fontsize=15)
    ax.text(0, 0.78, "Laser (Bag)\n180°", ha="center", va="center", fontsize=15, fontweight="bold")
    ax.text(0, -0.60, "Paper: 270°\n(nicht enthalten)", ha="center", va="center", fontsize=14, color=GRAU)
    ax.set(xlim=(-1.05, 1.05), ylim=(-0.75, 1.05), aspect="equal"), ax.axis("off")
    speichern(fig, "abb_sichtwinkel.png")
    return 0


if __name__ == "__main__":
    sys.exit(main())
