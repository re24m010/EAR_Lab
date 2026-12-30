"""Unit-Tests für src/mrpt_rawlog_format.py (MRPT-2.14.12-Binärformat, Observations-only).

Aufruf:  python -m unittest discover -s tests -v
Der Kalibrierungstest an einer von MRPT geschriebenen Datei läuft nur, wenn das lokale
(nicht versionierte) Rawlog results/rawlog/corridor1-3_test20/corridor1-3_test20.rawlog existiert.
"""

import struct
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mrpt_rawlog_format import (  # noqa: E402
    ENDMARKE, KLASSE_ODOMETRIE, KLASSE_SCAN, TICKS_UNIX_EPOCHE, FormatFehler, lese_objektfolge,
    lese_objektfolge_bytes, lese_scans_an_kopfpositionen, ns_zu_ticks, odometrie_bytes, rotation_gier,
    scan_bytes, schreibe_gzip, ticks_zu_ns,
)

MRPT_RAWLOG_20 = ROOT / "results" / "rawlog" / "corridor1-3_test20" / "corridor1-3_test20.rawlog"


def beispiel_scan(ticks=TICKS_UNIX_EPOCHE + 5):
    r = np.array([1.5, 2.25, 60.0], dtype=np.float32)
    v = np.array([True, True, False])
    return scan_bytes(entfernungen=r, gueltig=v, oeffnungswinkel=np.float32(0.5), max_reichweite=np.float32(60),
                      sensor_gier=-0.002, ticks=ticks, label="LASER"), r, v


class TestZeit(unittest.TestCase):
    def test_epoche(self):
        self.assertEqual(ns_zu_ticks(0), 116444736000000000)

    def test_wert_aus_dem_datensatz(self):
        # Scan 1 von corridor1-3: Abschneiden auf 100 ns (51 ns Verlust)
        self.assertEqual(ns_zu_ticks(1560200074237828751), 132046736742378287)
        self.assertEqual(ticks_zu_ns(132046736742378287), 1560200074237828700)


class TestSchreibenUndLesen(unittest.TestCase):
    def test_scan_kopf_wie_mrpt(self):
        """Objektkopf wie in der von MRPT geschriebenen Datei: 0xA2 + Klassenname mit Namensraum + Version 7."""
        b, _, _ = beispiel_scan()
        self.assertEqual(b[:35], b"\xa2" + KLASSE_SCAN.encode())
        self.assertEqual(b[35], 7)
        self.assertEqual(b[-1], ENDMARKE)

    def test_scan_rundreise(self):
        b, r, v = beispiel_scan()
        (o,) = lese_objektfolge_bytes(b)
        self.assertEqual(o["klasse"], KLASSE_SCAN)
        self.assertTrue(np.array_equal(o["entfernungen"], r))
        self.assertTrue(np.array_equal(o["gueltig"] != 0, v))
        self.assertEqual(o["oeffnungswinkel"], np.float32(0.5))
        self.assertTrue(o["rechts_nach_links"])
        self.assertEqual(o["ticks"], TICKS_UNIX_EPOCHE + 5)
        self.assertEqual(o["label"], "LASER")
        self.assertFalse(o["hat_intensitaet"])
        self.assertTrue(np.array_equal(o["sensor_pose"]["rot"], rotation_gier(-0.002)))
        self.assertEqual(o["sensor_pose"]["xyz"], (0.0, 0.0, 0.0))

    def test_odometrie_rundreise(self):
        b = odometrie_bytes(x=36.5, y=-4.25, phi=-1.75, ticks=TICKS_UNIX_EPOCHE + 7, label="ODOMETRY")
        (o,) = lese_objektfolge_bytes(b)
        self.assertEqual(o["klasse"], KLASSE_ODOMETRIE)
        self.assertEqual(o["version"], 2)
        self.assertEqual((o["odometrie"]["x"], o["odometrie"]["y"], o["odometrie"]["phi"]), (36.5, -4.25, -1.75))
        self.assertEqual(o["odometrie"]["version"], 1)
        self.assertEqual(o["ticks"], TICKS_UNIX_EPOCHE + 7)
        self.assertFalse(o["hat_encoder"])
        self.assertFalse(o["hat_geschwindigkeit"])

    def test_gzip_reproduzierbar_und_lesbar(self):
        b1 = odometrie_bytes(x=1.0, y=2.0, phi=0.5, ticks=TICKS_UNIX_EPOCHE + 1, label="ODOMETRY")
        b2, _, _ = beispiel_scan(TICKS_UNIX_EPOCHE + 1)
        with tempfile.TemporaryDirectory() as d:
            p1, p2 = Path(d) / "a.rawlog", Path(d) / "b.rawlog"
            schreibe_gzip(p1, [b1, b2])
            schreibe_gzip(p2, [b1, b2])
            self.assertEqual(p1.read_bytes(), p2.read_bytes())
            self.assertEqual([o["klasse"] for o in lese_objektfolge(p1)], [KLASSE_ODOMETRIE, KLASSE_SCAN])
            with self.assertRaises(FileExistsError):
                schreibe_gzip(p1, [b1])          # vorhandene Dateien werden nie überschrieben

    def test_abgeschnittene_datei(self):
        b, _, _ = beispiel_scan()
        with self.assertRaises(FormatFehler):
            lese_objektfolge_bytes(b[:-10])

    def test_fehlende_endmarke(self):
        b, _, _ = beispiel_scan()
        with self.assertRaises(FormatFehler):
            lese_objektfolge_bytes(b[:-1] + b"\x00")

    def test_unbekannte_klasse(self):
        name = b"mrpt::obs::CSensoryFrame"
        with self.assertRaises(FormatFehler):
            lese_objektfolge_bytes(bytes([len(name) | 0x80]) + name + b"\x02" + struct.pack("<I", 0) + b"\x88")


@unittest.skipUnless(MRPT_RAWLOG_20.exists(), "von MRPT geschriebenes Rawlog nicht vorhanden (nur lokal)")
class TestKalibrierungAnMrptDatei(unittest.TestCase):
    def test_leser_dekodiert_mrpt_laserscans(self):
        scans = lese_scans_an_kopfpositionen(MRPT_RAWLOG_20)
        self.assertEqual(len(scans), 20)
        for o in scans:
            self.assertEqual(o["version"], 7)
            self.assertEqual(o["entfernungen"].size, 721)
            self.assertEqual(o["sensor_pose"]["version"], 3)
            self.assertEqual(o["label"], "")       # der CARMEN-Import setzt kein Label


if __name__ == "__main__":
    unittest.main()
