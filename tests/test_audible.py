import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import tango_chart_maker as g

FPS = g.SR / g.HOP
N = int(6 * FPS)


def synth(hp=0.005, pb=0.0, start=0.0, end=99.0):
    return {
        "rms_hp": np.full(N, hp),
        "pb": np.full(N, pb),
        "sound_start": start,
        "sound_end": end,
    }


class AudibleTest(unittest.TestCase):
    def test_silence_dropped(self):
        self.assertFalse(g.audible(synth(0.005, 1.0), 1.0))

    def test_noise_click_in_pause_dropped(self):
        self.assertFalse(g.audible(synth(0.025, 1.5), 1.0))

    def test_soft_real_attack_kept(self):
        self.assertTrue(g.audible(synth(0.09, 0.86), 1.0))

    def test_quiet_weak_attack_dropped(self):
        self.assertFalse(g.audible(synth(0.05, 0.2), 1.0))

    def test_melody_ignores_attack_rule(self):
        a = synth(0.05, 0.0)
        self.assertTrue(g.audible(a, 1.0, melody=True))
        self.assertFalse(g.audible(a, 1.0))

    def test_before_sound_start_dropped(self):
        a = synth(0.5, 1.0, start=2.0)
        self.assertFalse(g.audible(a, 1.9))
        self.assertTrue(g.audible(a, 1.98))

    def test_keep_audible_filters_steps(self):
        a = synth(0.5, 1.0, start=2.0)
        steps = [(1.0, "p", True), (3.0, "p", True)]
        self.assertEqual(g.keep_audible(a, steps), [(3.0, "p", True)])

    def test_sound_bounds_ignores_single_click(self):
        rms = np.zeros(int(8 * FPS))
        rms[: int(3 * FPS)] = 1.0
        rms[int(6 * FPS)] = 0.5
        s, e = g.sound_bounds(rms)
        self.assertAlmostEqual(e, 3.0, delta=0.2)

    def test_sound_bounds_keeps_early_attack(self):
        rms = np.zeros(int(4 * FPS))
        rms[int(0.05 * FPS):] = 1.0
        s, e = g.sound_bounds(rms)
        self.assertLessEqual(s, 0.08)

    def test_hp_rms_bass_only_is_low(self):
        t = np.arange(g.SR * 4) / g.SR
        y = np.sin(2 * np.pi * 100 * t)
        y[: g.SR * 2] += np.sin(2 * np.pi * 1000 * t[: g.SR * 2])
        h = g.hp_rms(y, 1.0)
        mid = h.shape[0] // 2
        with_hi = h[int(0.3 * FPS):int(1.7 * FPS)].mean()
        bass = h[int(2.3 * FPS):int(3.7 * FPS)].mean()
        self.assertLess(bass, with_hi / 5)


if __name__ == "__main__":
    unittest.main()
