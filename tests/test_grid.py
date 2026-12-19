import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import tango_chart_maker as g

FPS = g.SR / g.HOP


def synth():
    fine = np.arange(8) * 0.5
    pb = np.zeros(int(6 * FPS))
    pb[int(round(0.3 * FPS))] = 0.9
    pb[int(round(1.2 * FPS))] = 0.7
    pb[int(round(2.0 * FPS))] = 0.1  # SNAP_MIN 미만: 제외
    return {"fine": fine, "pulses": fine[0::2], "bar_phase": 0, "pb": pb, "duration": 4.0}


class GridDataTest(unittest.TestCase):
    def test_slots(self):
        d = g.grid_data(synth())
        self.assertEqual(d["type"], "grid")
        self.assertEqual(d["fine"], [0, 500, 1000, 1500, 2000, 2500, 3000, 3500])
        self.assertEqual(d["pulses"], [0, 1000, 2000, 3000])
        self.assertEqual(d["slots"][:4], [[0, 0], [250, 1], [500, 2], [750, 3]])
        self.assertEqual(d["slots"][-1], [3000, 0])
        self.assertEqual(len(d["slots"]), 13)

    def test_attacks_and_snap(self):
        d = g.grid_data(synth())
        ms = [a[0] for a in d["attacks"]]
        self.assertEqual(len(ms), 2)
        self.assertTrue(abs(ms[0] - 300) < 15 and abs(ms[1] - 1200) < 15)
        self.assertEqual(d["attacks"][0][1], 0.9)
        self.assertLessEqual(d["snap"]["win_ms"], 60)
        self.assertEqual(d["snap"]["win_ms"], 60)  # min(60, 0.3*250=75)
        self.assertEqual(d["snap"]["near"], g.SNAP_NEAR)


if __name__ == "__main__":
    unittest.main()
