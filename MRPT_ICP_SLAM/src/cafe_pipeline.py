"""Hilfsprogramm für cafe1-1: ruft die validierten Corridor-Werkzeuge unverändert mit cafe1-1-Daten auf.

``validate_obs_rawlog.py`` liest die Solldaten fest aus ``results/data`` (corridor1-3). Der Validator soll
unverändert bleiben; deshalb wird hier nur sein Datenlader auf den Datenordner aus der Konfiguration
umgelenkt. Prüfungen und Toleranzen sind dieselben.

  python src/cafe_pipeline.py rawlog   --name cafe1-1_10s  --dauer 10
  python src/cafe_pipeline.py rawlog   --name cafe1-1_full
  python src/cafe_pipeline.py validate --name cafe1-1_full
"""

from __future__ import annotations

import argparse
import sys
from decimal import Decimal

import numpy as np

import dataset
from project_config import PROJECT_ROOT, load_config, project_path

CONFIG = PROJECT_ROOT / "config" / "dataset_cafe1-1.json"


def scan_auswahl(stamp_ns: np.ndarray, start_s: str, ende_s: str, dauer_s: float | None = None) -> tuple[int, int]:
    """(erster Index, Anzahl) der Scans mit start <= t <= ende; optional nur die ersten dauer_s Sekunden."""
    a, b = int(Decimal(start_s) * 10**9), int(Decimal(ende_s) * 10**9)
    if dauer_s is not None:
        b = min(b, a + int(round(dauer_s * 1e9)))
    i = np.flatnonzero((stamp_ns >= a) & (stamp_ns <= b))
    if i.size == 0 or not np.array_equal(i, np.arange(i[0], i[0] + i.size)):
        raise ValueError("keine zusammenhängende Scanauswahl im Zeitbereich")
    return int(i[0]), int(i.size)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("schritt", choices=["rawlog", "validate"])
    ap.add_argument("--name", required=True)
    ap.add_argument("--dauer", type=float, default=None, help="nur die ersten n Sekunden")
    a = ap.parse_args()
    cfg = load_config(CONFIG)
    daten = project_path(cfg["output"]["data_dir"])
    if a.schritt == "rawlog":
        import rawlog_obs_writer
        z = cfg["common_time_range_s"]
        stempel = dataset.load_scans(daten).stamp_ns
        start, n = scan_auswahl(stempel, z["start"], z["end"], a.dauer)
        # keine Extrapolation: Scans nach der letzten Odometriemessung entfallen (gleiche Regel wie bei corridor1-3)
        letzte_odo = int(dataset.load_poses(daten, "odom")["stamp_ns"].iloc[-1])
        n_ok = int((stempel[start:start + n] <= letzte_odo).sum())
        print(f"Scans im Zeitbereich: {n}, davon nach der letzten Odometriemessung (entfallen): {n - n_ok}")
        n = n_ok
        sys.argv = ["rawlog_obs_writer.py", "--config", str(CONFIG), "--start-index", str(start), "--count", str(n),
                    "--name", a.name]
        return rawlog_obs_writer.main()
    import validate_obs_rawlog
    validate_obs_rawlog.load_scans = lambda _pfad: dataset.load_scans(daten)
    sys.argv = ["validate_obs_rawlog.py", "--name", a.name]
    return validate_obs_rawlog.main()


if __name__ == "__main__":
    sys.exit(main())
