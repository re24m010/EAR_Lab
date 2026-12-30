"""Startet MRPT icp-slam (2.14.12) für eine Konfiguration und protokolliert die Herkunft der Ergebnisse.

Sicherheitsregeln (Entscheidungen vom 27.11.2026, documentation/mrpt_setup.md, Abschnitte 9 und 10):
  * icp-slam löscht beim Start ALLE Dateien in logOutput_dir (ICP_SLAM_App.cpp:
    deleteFilesInDirectory(OUT_DIR)). Das Skript startet deshalb nicht, wenn der
    Ausgabeordner schon existiert – vorhandene Ergebnisse werden nie überschrieben.
  * Für das Rawlog muss ein bestandener Validierungsbericht (<stem>_validation.json,
    von validate_rawlog.py bzw. validate_obs_rawlog.py) mit passender SHA-256 vorliegen.
  * Die Konfigurationsdatei wird nicht verändert; ihre Pfade sind relativ zum Projektordner
    (Arbeitsverzeichnis von icp-slam).

Verhalten von icp-slam (ICP_SLAM_App.cpp, CBaseGUIWindow.cpp, 2.14.12):
  * Mit SHOW_PROGRESS_3D_REAL_TIME=1 (offizieller Wert, in Konfiguration A unverändert) wartet
    das Programm nach dem Speichern der Karten auf einen Tastendruck im 3D-Fenster
    (win3D->waitForKey()). Die Protokolle log_estimated_path.txt, log_odometry_path.txt und
    log_times.txt sind gepuffert und werden erst geschrieben, wenn run() endet – also NACH dem
    Warten. Ein Beenden des Prozesses von außen verliert sie (Funktionstest vom 27.11.2026).
    waitForKey() endet auch, wenn das Fenster geschlossen wird (``if (!isOpen()) return 0;``).
    Das Skript wartet daher, bis alle laut Konfiguration erwarteten Kartendateien geschrieben und
    größenstabil sind, und schließt dann genau das Fenster „ICP-SLAM @ MRPT C++ Library“ dieses
    Prozesses mit WM_CLOSE (wie ein Klick auf „X“). Danach muss icp-slam normal mit Code 0 enden.
  * Bei Fehlern gibt icp-slam „Press any key“ aus und wartet auf die Konsole; das Skript bricht
    dann ab und meldet den Fehler.

Aufruf:
  python src/run_icp_slam.py --config config/icp_slam/obs200_A_classic.ini
Ausgabe (im logOutput_dir, nach dem Lauf): run_console.txt, run_meta.json
"""

from __future__ import annotations

import argparse
import ctypes
import json
import platform
import subprocess
import sys
import threading
import time
from ctypes import wintypes
from datetime import datetime
from pathlib import Path

from icp_slam_io import find_map_files, load_step_log, read_mrpt_ini, sha256_file
from project_config import PROJECT_ROOT

ICP_SLAM = PROJECT_ROOT / "tools" / "MRPT" / "bin" / "icp-slam.exe"
SEKTION = "MappingApplication"
FENSTERTITEL = "ICP-SLAM @ MRPT C++ Library"     # ICP_SLAM_App.cpp: CDisplayWindow3D-Titel
ENDMARKE_KONSOLE = "Dumping final metric maps"
FEHLERMARKEN = ("Press any key", "Exception", "ERROR")
WM_CLOSE = 0x0010


def git_stand() -> dict:
    def git(*a: str) -> str:
        r = subprocess.run(["git", *a], cwd=PROJECT_ROOT, capture_output=True, text=True)
        return r.stdout.strip() if r.returncode == 0 else ""
    return {"commit": git("rev-parse", "HEAD"), "dirty_files": git("status", "--porcelain").splitlines()}


def pruefe_validierung(rawlog: Path) -> dict:
    bericht = rawlog.parent / f"{rawlog.stem}_validation.json"
    if not bericht.exists():
        raise SystemExit(f"kein Validierungsbericht {bericht}; zuerst validieren")
    v = json.loads(bericht.read_text(encoding="utf-8"))
    sha = sha256_file(rawlog)
    if not v.get("all_ok"):
        raise SystemExit(f"Validierungsbericht {bericht.name} ist nicht vollständig bestanden – kein SLAM-Lauf")
    if v.get("rawlog_sha256") != sha:
        raise SystemExit(f"SHA-256 des Rawlogs {sha} weicht vom validierten Wert {v.get('rawlog_sha256')} ab")
    # Observations-only-Rawlog: icp-slam zählt jede Beobachtung als Schritt (Odometrie + Scan = 2 je Scan);
    # Actions/SF-Rawlog: ein Schritt je Scan.
    return {"report": str(bericht.relative_to(PROJECT_ROOT)), "rawlog_sha256": sha,
            "n_scans": v.get("n_scans"), "n_steps_expected": v.get("n_steps_erwartet", v.get("n_scans")),
            "n_checks": len(v.get("checks", {}))}


def kartendateien_fertig(out_dir: Path, n_punktkarten: int, n_grids: int) -> list[Path]:
    """Alle laut Kartenkonfiguration erwarteten Enddateien, oder [] solange unvollständig."""
    dateien = [out_dir / "_finalmap_.simplemap"]
    k = find_map_files(out_dir)
    if (not all(f.exists() for f in dateien) or len(k["points"]) != n_punktkarten
            or len(k["grid_png"]) != n_grids or len(k["grid_limits"]) != n_grids):
        return []
    return dateien + k["points"] + k["grid_png"] + k["grid_limits"]


def schliesse_mrpt_fenster(pid: int) -> list[str]:
    """Sendet WM_CLOSE an die sichtbaren Fenster des Prozesses pid mit dem icp-slam-Fenstertitel."""
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    treffer: list[tuple[int, str]] = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def pruefe(hwnd, _):
        p = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid and user32.IsWindowVisible(hwnd):
            n = user32.GetWindowTextLengthW(hwnd)
            puffer = ctypes.create_unicode_buffer(n + 1)
            user32.GetWindowTextW(hwnd, puffer, n + 1)
            if FENSTERTITEL in puffer.value:
                treffer.append((hwnd, puffer.value))
        return True

    user32.EnumWindows(pruefe, 0)
    for hwnd, _ in treffer:
        user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
    return [t for _, t in treffer]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", required=True, help="icp-slam-.ini (relativ zum Projektordner)")
    ap.add_argument("--timeout", type=float, default=3600.0, help="Obergrenze für den gesamten Lauf [s]")
    ap.add_argument("--stable-s", type=float, default=3.0,
                    help="so lange müssen die Kartendateien größenstabil sein, bevor das Fenster geschlossen wird [s]")
    ap.add_argument("--exit-timeout", type=float, default=60.0,
                    help="Wartezeit auf das normale Programmende nach dem Schließen des Fensters [s]")
    args = ap.parse_args()

    cfg_pfad = (PROJECT_ROOT / args.config).resolve()
    sekt = read_mrpt_ini(cfg_pfad)[SEKTION]
    rawlog = (PROJECT_ROOT / sekt["rawlog_file"]).resolve()
    out_dir = (PROJECT_ROOT / sekt["logOutput_dir"]).resolve()
    n_punktkarten = int(sekt.get("pointsMap_count", "0"))
    n_grids = int(sekt.get("occupancyGrid_count", "0"))

    # --- Vorbedingungen
    if not ICP_SLAM.exists():
        raise SystemExit(f"{ICP_SLAM} nicht gefunden")
    if PROJECT_ROOT / "results" not in out_dir.parents:
        raise SystemExit(f"logOutput_dir {out_dir} muss innerhalb von results/ liegen")
    if out_dir.exists():
        raise SystemExit(f"Ausgabeordner {out_dir} existiert bereits; icp-slam würde seine Dateien löschen. "
                         "Neue Konfiguration mit neuem logOutput_dir verwenden.")
    if not rawlog.exists():
        raise SystemExit(f"Rawlog {rawlog} nicht gefunden")
    validierung = pruefe_validierung(rawlog)

    meta: dict = {
        "config": str(cfg_pfad.relative_to(PROJECT_ROOT)), "config_sha256": sha256_file(cfg_pfad),
        "rawlog": str(rawlog.relative_to(PROJECT_ROOT)), "validation": validierung,
        "output_dir": str(out_dir.relative_to(PROJECT_ROOT)),
        "icp_slam_exe": str(ICP_SLAM.relative_to(PROJECT_ROOT)), "icp_slam_sha256": sha256_file(ICP_SLAM),
        "host": {"platform": platform.platform(), "processor": platform.processor(), "python": sys.version.split()[0]},
        "git": git_stand(),
    }

    # --- Lauf
    # icp-slam legt nur die letzte Ordnerebene an (createDirectory ist nicht rekursiv; erster Versuch am
    # 27.11.2026 scheiterte mit „create_directory: … Pfad nicht finden“). Nur der übergeordnete Ordner
    # wird angelegt – der Ausgabeordner selbst darf weiterhin nicht existieren (oben geprüft).
    out_dir.parent.mkdir(parents=True, exist_ok=True)
    cmd = [str(ICP_SLAM), str(cfg_pfad)]
    zeilen: list[str] = []
    gesehen = {"ende": False, "fehler": None, "taste": False}

    proc = subprocess.Popen(cmd, cwd=PROJECT_ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")

    def leser() -> None:
        assert proc.stdout is not None
        for ln in proc.stdout:
            zeilen.append(ln.rstrip("\n"))
            if ENDMARKE_KONSOLE in ln:
                gesehen["ende"] = True
            if "Press any key" in ln:
                gesehen["taste"] = True
            if ln.strip().startswith(("Message:", "create_directory:")):
                gesehen["fehler"] = ln.strip()     # eigentlicher MRPT-Fehlertext, keine Backtrace-Zeile
            if gesehen["fehler"] is None and any(m in ln for m in FEHLERMARKEN):
                gesehen["fehler"] = ln.strip()

    th = threading.Thread(target=leser, daemon=True)
    gestartet = datetime.now()
    t0 = time.perf_counter()
    th.start()

    grund = "beendet"
    geschlossene_fenster: list[str] = []
    t_fenster = None
    letzte_groessen: dict | None = None
    stabil_seit = None
    while proc.poll() is None:
        time.sleep(0.5)
        if gesehen["taste"]:
            grund = "abbruch_fehlermeldung_press_any_key"
            proc.kill()
            break
        if time.perf_counter() - t0 > args.timeout:
            grund = "zeitueberschreitung"
            proc.kill()
            break
        if t_fenster is not None:
            if time.perf_counter() - t_fenster > args.exit_timeout:
                grund = "kein_programmende_nach_fensterschliessen"
                proc.kill()
                break
            continue
        # Konsolenausgabe kann gepuffert sein; das Ende der Verarbeitung wird an den Dateien erkannt.
        dateien = kartendateien_fertig(out_dir, n_punktkarten, n_grids) if out_dir.exists() else []
        if dateien:
            groessen = {str(f): f.stat().st_size for f in dateien}
            if groessen == letzte_groessen:
                if stabil_seit is None:
                    stabil_seit = time.perf_counter()
                elif time.perf_counter() - stabil_seit >= args.stable_s:
                    geschlossene_fenster = schliesse_mrpt_fenster(proc.pid)
                    t_fenster = time.perf_counter()
                    if not geschlossene_fenster:
                        grund = "fenster_nicht_gefunden"
                        proc.kill()
                        break
                    grund = "beendet_nach_fensterschliessen"
            else:
                stabil_seit = None
            letzte_groessen = groessen
    try:
        proc.wait(timeout=30)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
    th.join(timeout=10)
    dauer = time.perf_counter() - t0

    # --- Protokoll
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "run_console.txt").write_text("\n".join(zeilen) + "\n", encoding="utf-8")
    erzeugt = sorted(p for p in out_dir.iterdir() if p.is_file() and not p.name.startswith("run_"))
    n_schritte = None
    pfad = out_dir / "log_estimated_path.txt"
    if pfad.exists() and pfad.stat().st_size > 0:
        n_schritte = int(load_step_log(pfad).shape[0])
    ok = (grund in ("beendet", "beendet_nach_fensterschliessen") and proc.returncode == 0
          and bool(kartendateien_fertig(out_dir, n_punktkarten, n_grids))
          and n_schritte == validierung["n_steps_expected"])
    versionszeile = next((ln.strip() for ln in zeilen if "MRPT C++ Library" in ln), None)
    meta.update({
        "command": cmd, "cwd": str(PROJECT_ROOT), "started": gestartet.isoformat(timespec="seconds"),
        "wall_time_s": round(dauer, 3), "end_reason": grund, "return_code": proc.returncode,
        "closed_windows": geschlossene_fenster, "final_marker_seen": gesehen["ende"],
        "first_error_line": gesehen["fehler"], "mrpt_version_line": versionszeile,
        "n_steps": n_schritte, "ok": ok,
        "hinweis_laufzeit": "enthält 3D-Visualisierung und Wartezeiten; Kartenaufbauzeit je Schritt steht in log_times.txt",
        "files": {p.name: {"bytes": p.stat().st_size, "sha256": sha256_file(p)} for p in erzeugt},
    })
    (out_dir / "run_meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"Konfiguration: {meta['config']}")
    print(f"Ausgabe:       {meta['output_dir']}")
    print(f"Ende:          {grund} (Rückgabecode {proc.returncode}), Gesamtdauer {dauer:.1f} s")
    print(f"Schritte:      {n_schritte} (erwartet {validierung['n_steps_expected']})")
    print(f"Dateien:       {', '.join(meta['files'])}")
    print(f"Ergebnis:      {'OK' if ok else 'FEHLGESCHLAGEN – siehe run_console.txt'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
