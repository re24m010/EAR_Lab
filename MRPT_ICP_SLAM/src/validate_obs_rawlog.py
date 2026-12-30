"""Validierung eines mit ``rawlog_obs_writer.py`` erzeugten Observations-only-Rawlogs.

Drei unabhängige Ebenen (documentation/mrpt_setup.md, Abschnitt 10):

A. Exaktes Zurücklesen der Binärdatei (``mrpt_rawlog_format.lese_objektfolge``):
   Objektfolge, Klassen, Versionen, Endmarken, Zeitstempel, Sensorpose,
   Strahlwinkel, Entfernungen (bitgleich float32), Gültigkeitsmasken, Odometrie.
   Soll-Werte werden unabhängig vom Writer aus ``results/data`` (Scans, Metadaten)
   bzw. aus dem Index der validierten CARMEN-Referenz bestimmt.
B. Kalibrierung des Lesers an einer von MRPT selbst geschriebenen Datei
   (``--referenz``: das validierte CARMEN-Rawlog): Der Leser muss dort alle
   Laserscans fehlerfrei und mit den erwarteten Werten dekodieren.
C. Offizielle MRPT-Werkzeuge (``rawlog-edit`` 2.14.12):
   ``--info``, ``--list-timestamps``, ``--export-txt``. Toleranzen ergeben sich aus
   deren Ausgabeformat: Zeit ``%.6f`` bzw. ``std::fixed`` (6 Nachkommastellen),
   Entfernungen ``%.03f``, Odometrie ``%18.5f``.

Aufruf:
  python src/validate_obs_rawlog.py --name corridor1-3_obs20 --referenz corridor1-3_test20
Ausgabe: <dir>/<name>_validation.json und _validation.md (Schlüssel wie bei validate_rawlog.py;
zusätzlich ``n_steps_erwartet`` = Anzahl der Beobachtungen = Schritte von icp-slam).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from dataset import load_scans
from mrpt_rawlog_format import (KLASSE_ODOMETRIE, KLASSE_POSE2D, KLASSE_POSE3D, KLASSE_SCAN, STD_ERROR_STANDARD,
                                FormatFehler, lese_objektfolge, lese_scans_an_kopfpositionen, ns_zu_ticks,
                                ticks_zu_ns)
from project_config import project_path
from transforms import wrap_angle
from validate_rawlog import RAWLOG_EDIT, run_rawlog_edit

# Toleranzen der offiziellen Textausgaben (Rundung der Ausgabe + Abschneiden auf 100-ns-Ticks)
TOL_ZEIT_TEXT_S = 1e-6        # 6 Nachkommastellen: Rundung <= 5e-7 s, Ticks < 1e-7 s, double bei 1,56e9 s ~ 2,4e-7 s
TOL_ENTF_TEXT_M = 5e-4 + 1e-6  # %.03f
TOL_ODO_TEXT = 5e-6 + 1e-9     # %18.5f
TOL_WINKEL_RAD = 1e-6          # float32-Öffnungswinkel
TOL_ODO_REFERENZ = 1e-9        # CSV-Darstellung der CARMEN-Referenz


def daten_zeilen(pfad: Path) -> list[list[str]]:
    return [ln.split() for ln in pfad.read_text().splitlines() if ln.strip() and not ln.startswith("%")]


def lese_csv(pfad: Path) -> pd.DataFrame:
    """CSV mit exakter Rückumwandlung der Gleitkommazahlen. Der Standardparser von pandas weicht um bis
    zu 1 ULP ab (am 27.11.2026 gemessen: 7,1e-15) und ist für Prüfungen auf Gleichheit ungeeignet."""
    return pd.read_csv(pfad, float_precision="round_trip")


def export_txt(rawlog: Path) -> None:
    """``rawlog-edit --export-txt`` im Ordner des Rawlogs mit bloßem Dateinamen aufrufen.

    Grund: In MRPT 2.14.12 bildet ``op_export_txt`` das Präfix der Ausgabedateien als
    ``extractFileDirectory(in) + extractFileName(in)``; ``extractFileDirectory`` liefert über
    ``fs::path::parent_path()`` den Ordner ohne abschließendes Trennzeichen
    (``libs/system/src/filesystem.cpp``). Mit vollem Pfad landen die Dateien deshalb als
    ``<übergeordneter Ordner>/<ordner><name>_LASER.txt`` (am 27.11.2026 beobachtet). Mit leerem
    Ordneranteil entstehen sie korrekt im Arbeitsverzeichnis."""
    r = subprocess.run([str(RAWLOG_EDIT), "-i", rawlog.name, "--export-txt"], cwd=rawlog.parent,
                       capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=300)
    if r.returncode != 0:
        raise RuntimeError(f"rawlog-edit --export-txt fehlgeschlagen ({r.returncode}):\n{r.stdout}{r.stderr}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--name", required=True)
    ap.add_argument("--dir", default=None, help="Standard: results/rawlog/<name>")
    ap.add_argument("--referenz", default=None, help="Name des validierten CARMEN-Rawlogs (z. B. corridor1-3_test20)")
    args = ap.parse_args()

    d = project_path(args.dir or f"results/rawlog/{args.name}")
    rawlog = d / f"{args.name}.rawlog"
    bericht_json = d / f"{args.name}_validation.json"
    if bericht_json.exists():
        raise SystemExit(f"{bericht_json} existiert bereits – vorhandene Ergebnisse werden nicht überschrieben")
    meta = json.loads((d / f"{args.name}_meta.json").read_text(encoding="utf-8"))
    idx = lese_csv(d / f"{args.name}_index.csv")
    n = len(idx)
    sel = idx["scan_index"].to_numpy()
    stamps = idx["stamp_ns"].to_numpy(dtype=np.int64)

    # Soll-Werte unabhängig vom Writer
    scans = load_scans(project_path("results/data"))
    soll_r = scans.ranges[sel].astype(np.float32)
    soll_v = scans.valid_mask()[sel]
    sm = scans.meta
    n_strahlen = scans.ranges.shape[1]
    soll_gier = float(sm["angle_min"]) + float(sm["angle_increment"]) * (n_strahlen - 1) / 2.0
    soll_max = np.float32(sm["range_max"])

    checks: dict = {}

    def check(name: str, ok: bool, **details) -> None:
        checks[name] = {"ok": bool(ok), **details}

    rawlog_sha = hashlib.sha256(rawlog.read_bytes()).hexdigest()
    check("rawlog_unveraendert_seit_erzeugung", rawlog_sha == meta["rawlog_sha256"])
    check("index_stempel_wie_originaldaten", bool(np.array_equal(stamps, scans.stamp_ns[sel])))

    # ------------------------------------------------------------ A. exaktes Zurücklesen
    try:
        objekte = lese_objektfolge(rawlog)
        check("A_datei_vollstaendig_lesbar", True, objekte=len(objekte))
    except FormatFehler as e:
        check("A_datei_vollstaendig_lesbar", False, fehler=str(e))
        objekte = []
    odo = objekte[0::2]
    sc = objekte[1::2]
    check("A_objektanzahl", len(objekte) == 2 * n, gefunden=len(objekte), erwartet=2 * n)
    reihenfolge_ok = (len(objekte) == 2 * n and all(o["klasse"] == KLASSE_ODOMETRIE for o in odo)
                      and all(o["klasse"] == KLASSE_SCAN for o in sc))
    check("A_reihenfolge_odometrie_dann_scan", reihenfolge_ok)
    if reihenfolge_ok:
        check("A_klassenversionen",
              all(o["version"] == 2 and o["odometrie"]["version"] == 1 and o["odometrie"]["klasse"] == KLASSE_POSE2D
                  for o in odo)
              and all(o["version"] == 7 and o["sensor_pose"]["version"] == 3 and o["sensor_pose"]["klasse"] == KLASSE_POSE3D
                      for o in sc))
        soll_ticks = np.array([ns_zu_ticks(t) for t in stamps], dtype=np.uint64)
        t_odo = np.array([o["ticks"] for o in odo], dtype=np.uint64)
        t_sc = np.array([o["ticks"] for o in sc], dtype=np.uint64)
        dt_ns = np.abs(np.array([ticks_zu_ns(t) for t in t_sc]) - stamps)
        check("A_zeitstempel_scan", bool(np.array_equal(t_sc, soll_ticks)), max_abweichung_zum_bagstempel_ns=int(dt_ns.max()))
        check("A_zeitstempel_odometrie_gleich_scan", bool(np.array_equal(t_odo, t_sc)))
        check("A_zeitstempel_streng_steigend", bool(np.all(np.diff(t_sc.astype(np.int64)) > 0)))
        check("A_labels", all(o["label"] == "ODOMETRY" for o in odo) and all(o["label"] == "LASER" for o in sc))

        # Sensorpose: reine Drehung um soll_gier
        rots = np.array([o["sensor_pose"]["rot"] for o in sc])
        xyz = np.array([o["sensor_pose"]["xyz"] for o in sc])
        gier = np.arctan2(rots[:, 1, 0], rots[:, 0, 0])
        orth = np.abs(np.einsum("kij,kil->kjl", rots, rots) - np.eye(3)).max()
        check("A_sensorpose", bool(np.all(xyz == 0) and np.abs(gier - soll_gier).max() < 1e-12 and orth < 1e-12
                                    and np.all(np.abs(rots[:, 2, :2]) == 0) and np.all(rots[:, 2, 2] == 1)),
              gier_grad=float(np.degrees(gier[0])), soll_gier_grad=float(np.degrees(soll_gier)),
              max_orthogonalitaetsfehler=float(orth))

        # Strahlwinkel nach MRPT-Modell (rightToLeft: -aperture/2 + i*aperture/(N-1)) + Sensor-Gier
        ap_ = np.array([o["oeffnungswinkel"] for o in sc])
        n_mrpt = {o["entfernungen"].size for o in sc}
        rtl = all(o["rechts_nach_links"] for o in sc)
        if n_mrpt == {n_strahlen} and rtl and np.all(ap_ == ap_[0]):
            modell = gier[0] - ap_[0] / 2 + np.arange(n_strahlen) * ap_[0] / (n_strahlen - 1)
            wf = float(np.abs(modell - scans.angles).max())
            check("A_strahlwinkel", wf <= TOL_WINKEL_RAD, max_winkelfehler_rad=wf, strahlen=n_strahlen)
        else:
            check("A_strahlwinkel", False, strahlenzahlen=sorted(n_mrpt), rightToLeft=rtl)

        r = np.array([o["entfernungen"] for o in sc])
        v = np.array([o["gueltig"] for o in sc]) != 0
        check("A_gueltigkeitsmaske", bool(np.array_equal(v, soll_v)), abweichungen=int((v != soll_v).sum()),
              gueltige_strahlen=int(v.sum()))
        check("A_entfernungen_bitgleich", bool(np.array_equal(r[soll_v], soll_r[soll_v])))
        check("A_ungueltige_als_maxrange", bool(np.all(r[~soll_v] == soll_max)), ungueltige=int((~soll_v).sum()))
        check("A_skalare_felder",
              all(o["max_reichweite"] == soll_max and o["std_error"] == STD_ERROR_STANDARD and o["beam_aperture"] == 0
                  and o["delta_pitch"] == 0 and not o["hat_intensitaet"] for o in sc)
              and all(not o["hat_encoder"] and not o["hat_geschwindigkeit"] for o in odo))

        pose = np.array([[o["odometrie"]["x"], o["odometrie"]["y"], o["odometrie"]["phi"]] for o in odo])
        soll_pose = idx[["odom_laser_x", "odom_laser_y", "odom_laser_yaw"]].to_numpy()
        e = np.abs(pose - soll_pose)
        e[:, 2] = np.abs(wrap_angle(pose[:, 2] - soll_pose[:, 2]))
        check("A_odometrie_wie_index", float(e.max()) == 0.0, max_abweichung=float(e.max()))
    else:
        pose = None

    # ------------------------------------------------------------ B. Kalibrierung + Referenz
    if args.referenz:
        rd = project_path(f"results/rawlog/{args.referenz}")
        ref_idx = lese_csv(rd / f"{args.referenz}_index.csv")
        ref_val = json.loads((rd / f"{args.referenz}_validation.json").read_text(encoding="utf-8"))
        check("B_referenz_ist_validiert", bool(ref_val.get("all_ok")), referenz=args.referenz)
        with np.load(rd / f"{args.referenz}_expected_ranges.npz") as z:
            ref_r, ref_v = z["ranges"].astype(np.float32), z["valid"]
        try:
            mrpt_scans = lese_scans_an_kopfpositionen(rd / f"{args.referenz}.rawlog")
            mr = np.array([o["entfernungen"][:ref_r.shape[1]] for o in mrpt_scans])
            mv = np.array([o["gueltig"][:ref_r.shape[1]] for o in mrpt_scans]) != 0
            ok = (len(mrpt_scans) == len(ref_idx) and np.array_equal(mv, ref_v)
                  and np.array_equal(mr[ref_v], ref_r[ref_v]))
            check("B_leser_kalibriert_an_mrpt_datei", ok, scans=len(mrpt_scans),
                  hinweis="Leser dekodiert die von MRPT (RawLogViewer) geschriebenen Laserscans exakt")
        except FormatFehler as e:
            check("B_leser_kalibriert_an_mrpt_datei", False, fehler=str(e))
        m_ = min(len(ref_idx), n)
        check("B_gleiche_scans_wie_referenz",
              bool(np.array_equal(ref_idx["scan_index"].to_numpy()[:m_], sel[:m_])
                   and np.array_equal(ref_idx["stamp_ns"].to_numpy()[:m_], stamps[:m_])), verglichen=m_)
        if pose is not None:
            rp = ref_idx[["odom_laser_x", "odom_laser_y", "odom_laser_yaw"]].to_numpy()[:m_]
            e = np.abs(pose[:m_] - rp)
            e[:, 2] = np.abs(wrap_angle(pose[:m_, 2] - rp[:, 2]))
            check("B_odometrie_wie_carmen_referenz", float(e.max()) <= TOL_ODO_REFERENZ, max_abweichung=float(e.max()))
            check("B_entfernungen_wie_carmen_referenz",
                  bool(np.array_equal(soll_v[:m_], ref_v[:m_]) and np.array_equal(soll_r[:m_][ref_v[:m_]], ref_r[:m_][ref_v[:m_]])))

    # ------------------------------------------------------------ C. offizielle Werkzeuge
    info = run_rawlog_edit(["-i", str(rawlog), "--info"])
    (d / f"{args.name}_rawlog-edit_info.txt").write_text(info, encoding="utf-8")

    def feld(muster: str) -> str | None:
        m = re.search(muster + r"\s*:\s*(.+)", info)
        return m.group(1).strip() if m else None

    check("C_info_objektanzahl", feld("Overall number of objects") == str(2 * n), gefunden=feld("Overall number of objects"))
    check("C_info_format", feld("Actions/SensoryFrame format") == "No" and feld("Observations format") == "Yes",
          actions_sf=feld("Actions/SensoryFrame format"), observations=feld("Observations format"))
    check("C_info_sensorlabels", feld("All sensor labels") == "LASER, ODOMETRY", gefunden=feld("All sensor labels"))
    t_frueh = feld("Earliest timestamp")
    t_spaet = feld("Latest timestamp")
    dt_info = max(abs(float(t_frueh.split()[0]) - stamps[0] * 1e-9), abs(float(t_spaet.split()[0]) - stamps[-1] * 1e-9))
    check("C_info_zeitspanne", dt_info <= TOL_ZEIT_TEXT_S, max_abweichung_s=dt_info)

    ts_datei = d / f"{args.name}_timestamps.txt"
    run_rawlog_edit(["-i", str(rawlog), "--list-timestamps", "--text-file-output", str(ts_datei)])
    zeilen = daten_zeilen(ts_datei)
    check("C_timestamps_anzahl", len(zeilen) == 2 * n, gefunden=len(zeilen))
    if len(zeilen) == 2 * n:
        klassen_ok = all(z[1] == "ODOMETRY" and z[2] == KLASSE_ODOMETRIE for z in zeilen[0::2]) and \
            all(z[1] == "LASER" and z[2] == KLASSE_SCAN for z in zeilen[1::2])
        check("C_timestamps_label_klasse_reihenfolge", klassen_ok)
        t = np.array([float(z[0]) for z in zeilen])
        dt = np.abs(t - np.repeat(stamps, 2) * 1e-9)
        check("C_timestamps_werte", float(dt.max()) <= TOL_ZEIT_TEXT_S, max_abweichung_s=float(dt.max()))

    laser_txt, odo_txt = d / f"{args.name}_LASER.txt", d / f"{args.name}_ODOMETRY.txt"
    if laser_txt.exists() or odo_txt.exists():
        raise SystemExit("Exportdateien existieren bereits – vorhandene Ergebnisse werden nicht überschrieben")
    export_txt(rawlog)
    laser_txt, odo_txt = d / f"{args.name}_LASER.txt", d / f"{args.name}_ODOMETRY.txt"
    lz = daten_zeilen(laser_txt) if laser_txt.exists() else []
    oz = daten_zeilen(odo_txt) if odo_txt.exists() else []
    check("C_export_anzahl", len(lz) == n and len(oz) == n, laser=len(lz), odometrie=len(oz))
    if len(lz) == n and all(len(z) == 1 + 2 * n_strahlen for z in lz):
        arr = np.array(lz, dtype=float)
        te, er, ev = arr[:, 0], arr[:, 1:1 + n_strahlen], arr[:, 1 + n_strahlen:] != 0
        soll_r_mrpt = np.where(soll_v, soll_r, soll_max).astype(np.float64)
        check("C_export_laser_zeit", float(np.abs(te - stamps * 1e-9).max()) <= TOL_ZEIT_TEXT_S,
              max_abweichung_s=float(np.abs(te - stamps * 1e-9).max()))
        check("C_export_laser_gueltigkeit", bool(np.array_equal(ev, soll_v)), abweichungen=int((ev != soll_v).sum()))
        check("C_export_laser_entfernungen", float(np.abs(er - soll_r_mrpt).max()) <= TOL_ENTF_TEXT_M,
              max_abweichung_m=float(np.abs(er - soll_r_mrpt).max()))
    else:
        check("C_export_laser_format", False, spalten=sorted({len(z) for z in lz}))
    if len(oz) == n:
        arr = np.array(oz, dtype=float)
        soll_pose = idx[["odom_laser_x", "odom_laser_y", "odom_laser_yaw"]].to_numpy()
        e = np.abs(arr[:, 1:4] - soll_pose)
        e[:, 2] = np.abs(wrap_angle(arr[:, 3] - soll_pose[:, 2]))
        check("C_export_odometrie_zeit", float(np.abs(arr[:, 0] - stamps * 1e-9).max()) <= TOL_ZEIT_TEXT_S,
              max_abweichung_s=float(np.abs(arr[:, 0] - stamps * 1e-9).max()))
        check("C_export_odometrie_pose", float(e.max()) <= TOL_ODO_TEXT, max_abweichung=float(e.max()),
              hinweis="absolute Pose im Laser-Frame, Ausgabe %18.5f")
        check("C_export_odometrie_ohne_encoder_und_geschwindigkeit", bool(np.all(arr[:, 4] == 0) and np.all(arr[:, 7] == 0)))

    alle_ok = all(c["ok"] for c in checks.values())
    bericht = {"name": args.name, "rawlog": rawlog.name, "rawlog_sha256": rawlog_sha,
               "rawlog_size_bytes": rawlog.stat().st_size, "n_scans": n, "n_steps_erwartet": 2 * n,
               "referenz": args.referenz,
               "toleranzen": {"zeit_text_s": TOL_ZEIT_TEXT_S, "entfernung_text_m": TOL_ENTF_TEXT_M,
                              "odometrie_text": TOL_ODO_TEXT, "winkel_rad": TOL_WINKEL_RAD,
                              "odometrie_referenz": TOL_ODO_REFERENZ},
               "all_ok": alle_ok, "checks": checks}
    bericht_json.write_text(json.dumps(bericht, indent=2, ensure_ascii=False), encoding="utf-8")
    zeilen_md = [f"# Validierung Observations-only-Rawlog: {args.name}", "",
                 f"- Rawlog: `{rawlog.name}` ({rawlog.stat().st_size} B, SHA-256 `{rawlog_sha}`)",
                 f"- Referenz: `{args.referenz}`" if args.referenz else "- Referenz: keine",
                 f"- Ergebnis: **{'ALLE PRÜFUNGEN BESTANDEN' if alle_ok else 'FEHLGESCHLAGEN'}** "
                 f"({sum(c['ok'] for c in checks.values())}/{len(checks)})", "",
                 "| Prüfung | ok | Details |", "|---|---|---|"]
    for k, c in checks.items():
        det = {a: b for a, b in c.items() if a != "ok"}
        zeilen_md.append(f"| {k} | {'ja' if c['ok'] else '**NEIN**'} | {det if det else ''} |")
    (d / f"{args.name}_validation.md").write_text("\n".join(zeilen_md) + "\n", encoding="utf-8")
    print("\n".join(zeilen_md))
    return 0 if alle_ok else 1


if __name__ == "__main__":
    sys.exit(main())
