"""Erzeugt die icp-slam-Konfigurationen für cafe1-1 aus der validierten Konfiguration B (offizielle Baseline + Grid).

Gegenüber ``obs2801_B_classic_grid.ini`` ändern sich nur Pfade und die 3D-Anzeige (SHOW_PROGRESS_3D_REAL_TIME = 0;
dass sie das Ergebnis nicht beeinflusst, wird im 10-s-Test geprüft). Studienvarianten ändern zusätzlich genau die in
STUDIE genannten Schlüssel.

  python src/cafe_configs.py       (überschreibt nichts; vorhandene Dateien müssen identisch sein)
"""

from __future__ import annotations

import re
import sys

from project_config import PROJECT_ROOT

VORLAGE = PROJECT_ROOT / "config" / "icp_slam" / "obs2801_B_classic_grid.ini"
ZIEL = PROJECT_ROOT / "config" / "icp_slam" / "cafe1-1"

# Kleine Parameterstudie: je Variante ein Faktor gegenüber der Baseline
STUDIE = {
    "loc0.05": {"localizationLinDistance": "0.05"},
    "loc0.5": {"localizationLinDistance": "0.5"},
    "ins0.5": {"insertionLinDistance": "0.5"},
    "ins2.0": {"insertionLinDistance": "2.0"},
    "dec1": {"corresponding_points_decimation": "1"},
    "dec10": {"corresponding_points_decimation": "10"},
    "thr0.15": {"thresholdDist": "0.15"},
    "thr0.6": {"thresholdDist": "0.6"},
    "lm": {"ICP_algorithm": "icpLevenbergMarquardt"},
    "gridmatch": {"matchAgainstTheGrid": "1"},
}


def setze(text: str, schluessel: str, wert: str) -> str:
    neu, n = re.subn(rf"(?m)^({re.escape(schluessel)}\s*=[ \t]*)(\S+)", lambda m: m.group(1) + wert, text)
    if n != 1:
        raise ValueError(f"{schluessel}: {n} Treffer statt 1")
    return neu


def konfiguration(vorlage: str, rawlog: str, lauf: str, aenderungen: dict[str, str]) -> str:
    text = vorlage
    werte = {"rawlog_file": f"results/rawlog/{rawlog}/{rawlog}.rawlog", "logOutput_dir": f"results/icp_slam/{lauf}",
             "SHOW_PROGRESS_3D_REAL_TIME": "0", **aenderungen}
    for k, v in werte.items():
        text = setze(text, k, v)
    return text


def laeufe() -> dict[str, tuple[str, dict[str, str]]]:
    out: dict[str, tuple[str, dict[str, str]]] = {
        "cafe_10s_B_anzeige": ("cafe1-1_10s", {"SHOW_PROGRESS_3D_REAL_TIME": "1"}),
        "cafe_10s_B": ("cafe1-1_10s", {})}
    for r in (1, 2, 3):
        out[f"cafe_full_B_run{r}"] = ("cafe1-1_full", {})
    for name, aend in STUDIE.items():
        for r in (1, 2):
            out[f"cafe_study_{name}_run{r}"] = ("cafe1-1_full", aend)
    return out


def main() -> int:
    vorlage = VORLAGE.read_text(encoding="utf-8")
    ZIEL.mkdir(parents=True, exist_ok=True)
    for lauf, (rawlog, aend) in laeufe().items():
        text, pfad = konfiguration(vorlage, rawlog, lauf, aend), ZIEL / f"{lauf}.ini"
        if pfad.exists():
            if pfad.read_text(encoding="utf-8") != text:
                raise SystemExit(f"{pfad} existiert mit anderem Inhalt – wird nicht überschrieben")
            continue
        pfad.write_text(text, encoding="utf-8", newline="\n")
    print(f"{len(laeufe())} Konfigurationen in {ZIEL}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
