"""Unit-Tests für src/trajektorien_metriken.py mit synthetischen Trajektorien (keine Datensatzdaten).

Aufruf:  python -m unittest discover -s tests -v
"""

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from trajektorien_metriken import ape, ausreisser_paare, rpe, rpe_paare  # noqa: E402
from transforms import se2_compose  # noqa: E402


def bogen(n=200):
    t = np.linspace(0, 1, n)
    return np.column_stack([10 * t, 3 * np.sin(3 * t), np.arctan2(9 * np.cos(3 * t), 10)])


class TestMetriken(unittest.TestCase):
    def setUp(self):
        self.gt = bogen()
        self.maske = np.ones(len(self.gt), bool)
        # gleiche Form, anderer Bezugsrahmen (wie MRPT-Odometrie-Frame vs. gt_map)
        self.T = np.array([36.7, -4.4, -1.87])
        self.est = se2_compose(np.broadcast_to(self.T, self.gt.shape), self.gt)

    def test_starrkoerper_versatz_ergibt_null_fehler(self):
        for art in ("startpose", "se2"):
            r = ape(self.est, self.gt, self.maske, art)
            self.assertLess(r["translation_m"]["max"], 1e-9, art)
            self.assertLess(r["rotation_grad"]["max"], 1e-7, art)
        r = rpe(self.est, self.gt, self.maske, 1.0)
        self.assertLess(r["translation_m"]["max"], 1e-9)
        self.assertGreater(r["paare"], 0)

    def test_konstanter_versatz_bekannte_rmse(self):
        est = self.gt.copy()
        est[:, 0] += 0.3                                  # 0,3 m Versatz in x
        r = ape(est, self.gt, self.maske, "startpose")    # Start wird exakt angeglichen -> überall 0
        self.assertLess(r["translation_m"]["max"], 1e-9)
        est2 = self.gt.copy()
        est2[100:, 0] += 0.3                              # Sprung zur Hälfte
        r = ape(est2, self.gt, self.maske, "startpose")
        self.assertAlmostEqual(r["translation_m"]["rmse"], 0.3 * np.sqrt(0.5), places=9)
        self.assertAlmostEqual(r["translation_m"]["max"], 0.3, places=9)

    def test_se2_nicht_schlechter_als_startpose(self):
        rng = np.random.default_rng(1)
        est = self.gt + rng.normal(0, [0.05, 0.05, 0.005], self.gt.shape)
        a = ape(est, self.gt, self.maske, "startpose")["translation_m"]["rmse"]
        b = ape(est, self.gt, self.maske, "se2")["translation_m"]["rmse"]
        self.assertLessEqual(b, a + 1e-12)              # Least-Squares minimiert die RMSE

    def test_maske_schliesst_posen_aus(self):
        est = self.gt.copy()
        est[50, :2] += 100.0
        m = self.maske.copy()
        m[50] = False
        r = ape(est, self.gt, m, "startpose")
        self.assertLess(r["translation_m"]["max"], 1e-9)
        self.assertEqual(r["translation_m"]["n"], len(self.gt) - 1)

    def test_rpe_paare_wegabstand(self):
        a, b = rpe_paare(self.gt, self.maske, 1.0)
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(self.gt[:, :2], axis=0), axis=1))])
        self.assertTrue(np.all(s[b] - s[a] >= 1.0))
        self.assertTrue(np.all(s[b - 1] - s[a] < 1.0))

    def test_rpe_erkennt_lokalen_drehfehler(self):
        est = self.gt.copy()
        est[120:, :] = se2_compose(np.broadcast_to([0.0, 0.0, 0.0], est[120:].shape), est[120:])
        est[120:, 2] += np.radians(2)                    # Gierfehler ab Pose 120
        r = rpe(est, self.gt, self.maske, 1.0)
        self.assertAlmostEqual(r["rotation_grad"]["max"], 2.0, places=6)

    def test_ausreisser_wie_check_data(self):
        t = np.arange(10) * 0.025
        p = np.zeros((10, 3))
        p[:, 0] = np.arange(10) * 0.03                  # 1,2 m/s
        p[5, 0] += 0.15                                 # Sprung hin und zurück
        self.assertEqual(ausreisser_paare(t, p, 3.0).tolist(), [4, 5, 6])


if __name__ == "__main__":
    unittest.main()
