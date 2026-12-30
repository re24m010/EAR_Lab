"""Bereinigter Snapshot für den öffentlichen Gruppen-Branch ``Ali`` (Ordner MRPT_ICP_SLAM/).

Kopiert nur eine Positivliste aus dem Arbeitsordner (keine Git-Historie). Abgeleitete Daten (CC BY-ND 4.0), Laufprotokolle mit
lokalen Pfaden und interne Notizen bleiben draußen. Danach prüft das Skript den Zielordner. Es führt keine Git-Befehle aus.

  python src/snapshot_erstellen.py --ziel ../EAR_Lab_Ali_snapshot/MRPT_ICP_SLAM
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

from project_config import PROJECT_ROOT

MUSTER = [
    ".gitattributes", "requirements.txt", "config/*.json", "config/icp_slam/*.ini", "config/icp_slam/cafe1-1/*.ini",
    "src/*.py", "src/*.ps1", "tests/*.py", "visualizer/vorlage.html",
    "documentation/cafe1-1.md", "documentation/data_preparation.md", "documentation/ergebnisbericht_baseline.md",
    "documentation/mrpt_setup.md", "documentation/paper_texts_en.tex", "documentation/gegenpruefung_raffael.md",
    "documentation/pruefbericht_cafe1-1.md", "results/cafe1-1/gegenpruefung/vergleich.json",
    "results/checks/data_checks.*", "results/cafe1-1/checks/data_checks.*", "results/cafe1-1/auswertung_baseline.json",
    "results/cafe1-1/parameterstudie/parameterstudie.*", "results/icp_slam/auswertung_obs2801/auswertung.md",
    "results/icp_slam/compare_obs2801_A_vs_B/comparison.md",
]
README = "documentation/snapshot_README.md"
GITIGNORE = "documentation/snapshot_gitignore.txt"
TEXT = {".py", ".ps1", ".md", ".json", ".ini", ".txt", ".tex", ".html", ""}
ERLAUBT_MAX = 200_000


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ziel", required=True)
    ziel = (PROJECT_ROOT / ap.parse_args().ziel).resolve()
    if ziel.name != "MRPT_ICP_SLAM" or ziel.parent.name != "EAR_Lab_Ali_snapshot":
        raise SystemExit("Ziel muss .../EAR_Lab_Ali_snapshot/MRPT_ICP_SLAM sein")
    lokal = re.compile(r"D:(\\\\|\\|/)Meine Studium(\\\\|\\|/)Semester_3(\\\\|\\|/)(EAR_LAB(\\\\|\\|/))?")
    n = 0
    quellen = [(p, p.relative_to(PROJECT_ROOT)) for m in MUSTER for p in sorted(PROJECT_ROOT.glob(m)) if p.is_file()]
    quellen += [(PROJECT_ROOT / README, Path("README.md")), (PROJECT_ROOT / GITIGNORE, Path(".gitignore"))]
    for q, rel in quellen:
        z = ziel / rel
        z.parent.mkdir(parents=True, exist_ok=True)
        if q.suffix in TEXT or q.name.startswith("."):
            roh = q.read_bytes().decode("utf-8")
            z.write_bytes(lokal.sub("", roh).encode("utf-8"))
        else:
            shutil.copyfile(q, z)
        n += 1
    fehler = []
    for p in ziel.rglob("*"):
        if not p.is_file() or "__pycache__" in p.parts:
            continue
        b = p.read_bytes()
        if p.suffix not in TEXT and not p.name.startswith("."):
            fehler.append(f"Dateityp: {p}")
        if b"\0" in b or len(b) > ERLAUBT_MAX:
            fehler.append(f"binär oder zu groß: {p}")
        if re.search(rb"Meine Studium|C:.{1,2}Users|@gmail|@technikum", b) and p.name != "snapshot_erstellen.py":
            fehler.append(f"lokaler Pfad oder Adresse: {p}")
    print(f"{n} Dateien nach {ziel}")
    print("PRÜFUNG", "BESTANDEN" if not fehler else "FEHLGESCHLAGEN\n" + "\n".join(fehler))
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
