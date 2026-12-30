"""Tests für die cafe1-1-Erweiterung (synthetische Daten)."""
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from cafe_configs import STUDIE, VORLAGE, konfiguration, laeufe  # noqa: E402
from cafe_export import dreiwertig, schreibe_tum  # noqa: E402
from cafe_pipeline import scan_auswahl  # noqa: E402
from eval_gruppe import SEQ_T0, SEQ_T1, auswerten, grid_umrechnen, kartenmetriken, matrizen  # noqa: E402
from icp_slam_io import ini_diff, read_mrpt_ini  # noqa: E402


class TestCafe(unittest.TestCase):
    def test_scanauswahl_grenzen_einschliesslich(self):
        t = np.arange(10, dtype=np.int64) * 25_000_000 + 10**9
        self.assertEqual(scan_auswahl(t, "1.025", "1.100"), (1, 4))
        self.assertEqual(scan_auswahl(t, "1.025", "1.200", 0.05), (1, 3))

    def test_konfigurationen_aendern_nur_genannte_schluessel(self):
        with tempfile.TemporaryDirectory() as d:
            for lauf, (rawlog, aend) in laeufe().items():
                p = Path(d) / "c.ini"
                p.write_text(konfiguration(VORLAGE.read_text(encoding="utf-8"), rawlog, lauf, aend), encoding="utf-8")
                diff = ini_diff(read_mrpt_ini(VORLAGE), read_mrpt_ini(p))
                erlaubt = {"rawlog_file", "logOutput_dir", "SHOW_PROGRESS_3D_REAL_TIME", *aend}
                self.assertFalse(diff["added"] or diff["removed"])
                self.assertLessEqual({k.split(".", 1)[1] for k in diff["changed"]}, erlaubt)
                neu = read_mrpt_ini(p)["MappingApplication"]
                self.assertEqual(neu["rawlog_file"], f"results/rawlog/{rawlog}/{rawlog}.rawlog")
                self.assertEqual(neu["logOutput_dir"], f"results/icp_slam/{lauf}")
        self.assertTrue(STUDIE)

    def test_tum_zeitstempel_exakt(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "t.tum"
            schreibe_tum(p, np.array([1560004885446172123]), np.array([[1.0, -2.0, np.pi / 2]]), "x")
            z = p.read_text().splitlines()[1].split()
            self.assertEqual(z[0], "1560004885.446172123")
            self.assertAlmostEqual(float(z[6]), np.sqrt(0.5), places=8)

    def test_dreiwertig(self):
        g = dreiwertig(np.array([[0.2, 127 / 255, 0.8]]))
        self.assertEqual(g.tolist(), [[0, 205, 254]])

    def test_ate_null_bei_starrer_bewegung(self):
        t = np.arange(SEQ_T0, SEQ_T1, 0.025)
        s = t - SEQ_T0
        gt = np.c_[np.cos(s / 9) * 4, np.sin(s / 5) * 2, s / 20]
        T = matrizen(np.array([[3.0, -1.0, 0.7]]))[0]
        M = np.linalg.inv(T) @ matrizen(gt)
        est = np.c_[M[:, 0, 2], M[:, 1, 2], np.arctan2(M[:, 1, 0], M[:, 0, 0])]
        m, r = auswerten(t, gt, t, est, SEQ_T1)
        self.assertLess(m["ate2d_rmse_m"], 1e-6)
        self.assertLess(m["rpe_t_rmse_m"], 1e-6)
        self.assertAlmostEqual(m["scale_sim2"], 1.0, places=6)
        np.testing.assert_allclose(r["A"], T, atol=1e-6)

    def test_ate_bekannter_fehler_und_massstab(self):
        t = np.arange(SEQ_T0, SEQ_T1, 0.025)
        x = np.linspace(-5, 5, len(t))
        gt = np.c_[x, np.zeros_like(x), np.zeros_like(x)]
        m, _ = auswerten(t, gt, t, gt * [0.8, 1, 1], SEQ_T1)
        self.assertAlmostEqual(m["ate2d_rmse_m"], float(np.sqrt(np.mean((0.2 * x) ** 2))), places=6)
        self.assertAlmostEqual(m["scale_sim2"], 1.25, places=6)

    def test_grid_ausrichtung(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "g.png"
            bild = np.full((4, 6), 205, np.uint8)
            bild[0, 5] = 0      # Bildzeile 0 = oberste Zeile = größtes y
            Image.fromarray(bild).save(p)
            p.with_suffix(".yaml").write_text("image: g.png\nresolution: 0.05\norigin: [1.0, 2.0, 0.0]\nnegate: 0\n"
                                              "occupied_thresh: 0.65\nfree_thresh: 0.196\n")
            g = grid_umrechnen(p, np.eye(3), [1.0, 2.0], (4, 6))
            self.assertEqual(np.argwhere(g == 100).tolist(), [[3, 5]])

    def test_kartenmetriken_toleranz(self):
        a = np.zeros((60, 60), bool)
        a[30, 10:50] = True
        self.assertEqual(kartenmetriken(a, np.roll(a, 2, 0))["f1"], 1.0)
        self.assertEqual(kartenmetriken(a, np.roll(a, 3, 0))["f1"], 0.0)


if __name__ == "__main__":
    unittest.main()
