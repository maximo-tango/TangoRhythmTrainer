import os
import sys
import time
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from attack_helpers import SR, g, random_pb, tones
import attack_oracle_a as A

EVERY_SECOND = np.arange(0.5, 10, 1.0)


class ConstantsTest(unittest.TestCase):
    def test_values_are_the_specified_ones(self):
        want = {"ATTACK_HOP": 32, "ATTACK_N_FFT": 256, "ATTACK_BIN_LO": 1, "ATTACK_BIN_HI": 59, "ATTACK_EXPO": 0.3,
                "ATTACK_STEP_MS": 20.0, "ATTACK_SMOOTH_MS": 6.0, "ATTACK_LOOK_BACK_MS": 70.0, "ATTACK_FRONT_MS": 3.0,
                "ATTACK_TOP_MAX_MS": 80.0, "ATTACK_HYST": 0.3, "ATTACK_FRACTION": 0.35, "ATTACK_MIN_STEP": 0.12,
                "ATTACK_PB_MIN": 0.15, "ATTACK_PB_NEAR": 2, "ATTACK_NO_RISE_MS": 28.0, "ATTACK_BAND_FAR_MS": 35.0,
                "ATTACK_BAND_NEAR_MS": 20.0, "ATTACK_SHIFT_MS": 17.0, "ATTACK_PLAIN_MS": 11.0, "KEEP_GAP_MS": 120,
                "ATTACK_FPS": 22050 / 32}
        self.assertEqual({k: getattr(g, k) for k in want}, want)

    def test_coupled_constants(self):
        self.assertEqual((g.SNAP_MIN, g.SNAP_PEAK), (A.ATTACK_SNAP_MIN, A.ATTACK_SNAP_PEAK))     # 0.20, 3: 생성기의 값을 그대로 쓴다
        self.assertFalse(hasattr(g, "ATTACK_SNAP_MIN") or hasattr(g, "ATTACK_SNAP_PEAK"))
        self.assertLessEqual(g.ATTACK_PB_MIN, g.HELL_MIN)
        margin = g.MIN_GAP_MS - ((g.ATTACK_PB_NEAR + 0.5) * 1000 * g.HOP / g.SR - g.ATTACK_BAND_NEAR_MS + g.ATTACK_SHIFT_MS)
        self.assertAlmostEqual(margin, 123.98, places=2)
        self.assertGreaterEqual(margin, g.KEEP_GAP_MS)


class AttackPrepareTest(unittest.TestCase):
    def test_shape(self):
        y = tones(10, EVERY_SECOND)
        pb = np.zeros(len(y) // g.HOP + 1, dtype=np.float32)
        ctx = g.attack_prepare(y, pb)
        self.assertEqual(sorted(ctx), ["D", "L", "h", "n", "pb", "ref"])
        self.assertEqual(ctx["n"], len(y) // 32 + 1)
        self.assertEqual(ctx["h"], 14)
        self.assertEqual((len(ctx["L"]), len(ctx["D"])), (ctx["n"], ctx["n"]))
        self.assertEqual(ctx["pb"].dtype, np.float64)
        self.assertAlmostEqual(ctx["ref"], 20.8606, places=3)

    def test_equals_oracle(self):
        rng = np.random.default_rng(1)
        for y in (tones(10, EVERY_SECOND), tones(6, [0.3, 1.1, 2.0, 4.5], amp=0.9, tau=0.6, freq=220.0),
                  (rng.normal(0, 0.1, 5 * SR)).astype(np.float32), np.zeros(3 * SR, np.float32)):
            pb = random_pb(rng, len(y) // g.HOP + 1)
            c, o = g.attack_prepare(y, pb), A.attack_prepare(y, pb)
            for k in ("L", "D", "pb"):
                self.assertTrue(np.array_equal(c[k], o[k]), k)
            self.assertEqual((c["h"], c["n"], c["ref"]), (o["h"], o["n"], o["ref"]))

    def test_float64_waveform_gives_the_oracle_curve(self):
        y = tones(3, [0.5, 1.5]).astype(np.float64) * 0.7            # float64 로 받아도 float32 로 바꿔서 계산한다
        c, o = g.attack_prepare(y, np.zeros(300)), A.attack_prepare(y, np.zeros(300))
        self.assertTrue(np.array_equal(c["L"], o["L"]) and np.array_equal(c["D"], o["D"]) and c["ref"] == o["ref"])

    def test_nonfinite_fails_clearly(self):
        for bad in (np.nan, np.inf, 1e18):
            y = tones(3, [0.5, 1.5])
            if bad == 1e18:
                y = y * np.float32(1e18)
            else:
                y[1000] = bad
            with self.assertRaises(ValueError) as cm, np.errstate(over="ignore", invalid="ignore"):
                g.attack_prepare(y, np.zeros(300))
            self.assertIn("유한", str(cm.exception))

    def test_three_minutes_under_three_seconds(self):
        y = np.random.default_rng(3).normal(0, 0.1, 180 * SR).astype(np.float32)     # 3분짜리 소리
        t0 = time.process_time()                # 이 계산이 쓴 CPU 시간으로 잰다(다른 프로그램이 함께 돌아 느려진 것은 세지 않는다)
        g.attack_prepare(y, np.zeros(len(y) // g.HOP + 1))
        self.assertLess(time.process_time() - t0, 3.0)

    def test_silence_short_and_empty_pass(self):
        for y, n in ((np.zeros(3 * SR, np.float32), 2068), (np.zeros(1000, np.float32), 1), (np.zeros(0, np.float32), 1)):
            ctx = g.attack_prepare(y, np.zeros(8))
            self.assertEqual((ctx["n"], len(ctx["L"]), len(ctx["D"]), ctx["ref"]), (n, n, n, 1e-12))

    def test_decaying_sound_passes_with_negative_reference(self):
        ctx = g.attack_prepare(tones(12, [0.0], tau=2.0), np.zeros(1034))
        self.assertLess(ctx["ref"], 0)


if __name__ == "__main__":
    unittest.main()
