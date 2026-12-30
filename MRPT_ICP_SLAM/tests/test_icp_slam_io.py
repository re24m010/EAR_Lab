"""Unit-Tests für src/icp_slam_io.py und die freigegebenen icp-slam-Konfigurationen.

Aufruf:  python -m unittest discover -s tests -v
Kein MRPT-Lauf und kein Datensatz nötig.
"""

import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from icp_slam_io import (  # noqa: E402
    classify_grid, find_map_files, ini_diff, load_grid, load_step_log, read_mrpt_ini,
)

CFG = ROOT / "config" / "icp_slam"
# Paare (A, B) und einzelne A-Konfigurationen. test200_* = erste Fassung für das CARMEN-Rawlog
# (dort nicht lauffähig, siehe mrpt_setup.md 9.8), obs* = Observations-only-Rawlog (Abschnitt 10).
PAARE = [("test200_A_classic", "test200_B_classic_grid"), ("obs200_A_classic", "obs200_B_classic_grid")]
NUR_A = ["obs20_A_classic"]


class TestIniLeser(unittest.TestCase):
    def test_kommentare_leerzeichen_sektionen(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.ini"
            p.write_text("# Kopf\n[S]\na = 1   // Kommentar\nrawlog_file=../a b/c.rawlog\n; anderes\n"
                         "// Zeilenkommentar\n[T]\nb=x\n", encoding="utf-8")
            ini = read_mrpt_ini(p)
        self.assertEqual(ini["S"], {"a": "1", "rawlog_file": "../a b/c.rawlog"})
        self.assertEqual(ini["T"], {"b": "x"})

    def test_doppelter_schluessel_abgelehnt(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.ini"
            p.write_text("[S]\na=1\na=2\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                read_mrpt_ini(p)

    def test_ini_diff(self):
        d = ini_diff({"S": {"a": "1", "b": "2"}}, {"S": {"a": "1", "b": "3"}, "T": {"c": "4"}})
        self.assertEqual(d["changed"], {"S.b": ["2", "3"]})
        self.assertEqual(d["added"], {"T.c": "4"})
        self.assertEqual(d["removed"], {})


@unittest.skipUnless((CFG / "obs200_B_classic_grid.ini").exists(), "Konfigurationen fehlen")
class TestFreigegebeneKonfigurationen(unittest.TestCase):
    """Sichert die Entscheidungen vom 27.11.2026 ab (documentation/mrpt_setup.md, Abschnitte 9 und 10)."""

    @classmethod
    def setUpClass(cls):
        cls.offiziell = read_mrpt_ini(CFG / "icp-slam_demo_classic.official.ini")

    def lies(self, name):
        return read_mrpt_ini(CFG / f"{name}.ini")

    def test_A_unterscheidet_sich_nur_in_pfaden(self):
        for name in [a for a, _ in PAARE] + NUR_A:
            with self.subTest(name):
                d = ini_diff(self.offiziell, self.lies(name))
                self.assertEqual(set(d["changed"]), {"MappingApplication.rawlog_file", "MappingApplication.logOutput_dir"})
                self.assertFalse(d["added"])
                self.assertFalse(d["removed"])

    def test_B_unterscheidet_sich_von_A_nur_durch_grid(self):
        for a, b in PAARE:
            with self.subTest(b):
                d = ini_diff(self.lies(a), self.lies(b))
                self.assertEqual(set(d["changed"]), {"MappingApplication.logOutput_dir", "MappingApplication.occupancyGrid_count"})
                self.assertFalse(d["removed"])
                for k in d["added"]:
                    self.assertTrue(k.startswith("MappingApplication_occupancyGrid_00_"), k)

    def test_B_werte(self):
        for _, b in PAARE:
            with self.subTest(b):
                ini = self.lies(b)
                m = ini["MappingApplication"]
                self.assertEqual(m["occupancyGrid_count"], "1")
                self.assertEqual(m["pointsMap_count"], "1")
                self.assertEqual(m["matchAgainstTheGrid"], "0")
                self.assertEqual(float(ini["MappingApplication_occupancyGrid_00_creationOpts"]["resolution"]), 0.05)
                i = ini["MappingApplication_occupancyGrid_00_insertOpts"]
                self.assertEqual(i["considerInvalidRangesAsFreeSpace"], "0")
                self.assertEqual(float(i["maxDistanceInsertion"]), 30.0)

    def test_gleiches_rawlog_verschiedene_ausgabeordner(self):
        for a, b in PAARE:
            with self.subTest(a):
                ma, mb = self.lies(a)["MappingApplication"], self.lies(b)["MappingApplication"]
                self.assertEqual(ma["rawlog_file"], mb["rawlog_file"])
                self.assertNotEqual(ma["logOutput_dir"], mb["logOutput_dir"])
                for v in (ma["logOutput_dir"], mb["logOutput_dir"]):
                    self.assertTrue(v.startswith("results/icp_slam/"), v)


class TestAusgaben(unittest.TestCase):
    def test_schrittprotokoll(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "log_estimated_path.txt"
            p.write_text("0 0.000000 0.000000 0.000000\n1 0.031371 0.000047 0.000627\n")
            arr = load_step_log(p)
        self.assertEqual(arr.shape, (2, 4))
        self.assertAlmostEqual(arr[1, 1], 0.031371)

    def test_kartendateien_mit_namensraum(self):
        """MRPT 2.14.12 schreibt Klassennamen mit bereinigtem Namensraum (am 27.11.2026 beobachtet)."""
        with tempfile.TemporaryDirectory() as d:
            for n in ("_finalmaps_.txt_mrpt__maps__CSimplePointsMap_01.txt",
                      "_finalmaps_.txt_mrpt__maps__COccupancyGridMap2D_00.png",
                      "_finalmaps_.txt_mrpt__maps__COccupancyGridMap2D_00_limits.txt"):
                (Path(d) / n).write_text("0 0 0\n")
            f = find_map_files(Path(d))
        self.assertEqual([p.name for p in f["points"]], ["_finalmaps_.txt_mrpt__maps__CSimplePointsMap_01.txt"])
        self.assertEqual(len(f["grid_png"]), 1)
        self.assertEqual(len(f["grid_limits"]), 1)

    def test_grid_ausrichtung_und_klassen(self):
        """Eine dunkle (belegte) Zelle im UNTEREN linken Bildpixel muss Zelle (ix=0, iy=0) = (x_min, y_min) sein,
        weil MRPT Gridzeile y in Bildzeile size_y-1-y schreibt (getAsImage, verticalFlip=false)."""
        from PIL import Image
        bild = np.full((4, 6), 128, dtype=np.uint8)   # 4 Zeilen (y), 6 Spalten (x), unbeobachtet
        bild[3, 0] = 0                                 # unten links belegt
        bild[0, 5] = 255                               # oben rechts frei
        with tempfile.TemporaryDirectory() as d:
            png = Path(d) / "_finalmaps_.txt_COccupancyGridMap2D_01.png"
            lim = Path(d) / "_finalmaps_.txt_COccupancyGridMap2D_01_limits.txt"
            Image.fromarray(bild).save(png)
            lim.write_text("% Grid limits: [x_min x_max y_min y_max]\n-1.0 0.2 2.0 2.2\n")
            (Path(d) / "_finalmaps_.txt_CSimplePointsMap_00.txt").write_text("0 0 0\n")
            f = find_map_files(Path(d))
            g = load_grid(png, lim)
        self.assertEqual([p.name for p in f["grid_png"]], [png.name])
        self.assertEqual([p.name for p in f["grid_limits"]], [lim.name])
        self.assertEqual(len(f["points"]), 1)
        self.assertEqual((g.size_x, g.size_y), (6, 4))
        self.assertAlmostEqual(g.resolution_x, 0.2)
        self.assertAlmostEqual(g.resolution_y, 0.05)
        self.assertEqual(g.cells[0, 0], 0.0)          # belegt bei (x_min, y_min)
        self.assertEqual(g.cells[3, 5], 1.0)          # frei bei (x_max, y_max)
        x, y = g.cell_center(0, 0)
        self.assertAlmostEqual(x, -0.9)
        self.assertAlmostEqual(y, 2.025)
        c = classify_grid(g.cells)
        self.assertEqual((c["occupied_p_lt_0.5"], c["free_p_gt_0.5"], c["unobserved"]), (1, 1, 22))


if __name__ == "__main__":
    unittest.main()
