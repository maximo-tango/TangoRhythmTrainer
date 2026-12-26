import os
import sys
import unittest
from unittest import mock

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from attack_helpers import AF, PF, SR, curve_ctx, g, pb_with, ramp, random_curve, random_pb, swells, tones
import attack_oracle_a as A

EVERY_SECOND = np.arange(0.5, 10, 1.0)


def ms(x):
    return int(round(x * 1000))


def note_frames(onsets):
    return [int(round((o + 0.03) * PF)) for o in onsets]


class AttackFramePeakTest(unittest.TestCase):
    K = 20

    def peak(self, peaks, t=None):
        r = g.attack_frame_peak(pb_with(60, peaks), self.K / PF if t is None else t)
        return None if r is None else int(round(r * PF))

    def test_own_frame(self):
        self.assertEqual(self.peak({20: 0.15}), 20)
        self.assertEqual(self.peak({20: 0.149}), None)

    def test_own_weak_bump_wins_over_strong_peak_two_frames_away(self):
        self.assertEqual(self.peak({20: 0.16, 22: 0.9}), 20)
        self.assertEqual(self.peak({20: 0.16, 18: 0.9}), 20)

    def test_equal_height_neighbour_still_own_frame(self):
        self.assertEqual(self.peak({20: 0.5, 21: 0.5}), 20)

    def test_neighbouring_generator_grade_peak(self):
        self.assertEqual(self.peak({19: 0.25}), 19)
        self.assertEqual(self.peak({22: 0.20}), 22)
        self.assertEqual(self.peak({23: 0.9}), None)          # 3프레임 떨어진 봉우리는 쓰지 않는다

    def test_weak_neighbour_is_no_peak(self):
        self.assertEqual(self.peak({19: 0.19}), None)          # SNAP_MIN(0.20) 미만
        self.assertEqual(self.peak({21: 0.25, 24: 0.3}), None)  # 21 은 앞뒤 3프레임 안에서 가장 크지 않다

    def test_highest_of_several_and_ties_take_the_later_frame(self):
        self.assertEqual(self.peak({18: 0.3, 22: 0.5}), 22)
        self.assertEqual(self.peak({18: 0.5, 22: 0.3}), 18)
        self.assertEqual(self.peak({18: 0.4, 22: 0.4}), 22)
        self.assertEqual(self.peak({19: 0.4, 21: 0.4}), 21)

    def test_frame_index_is_rounded_not_truncated(self):
        self.assertEqual(self.peak({21: 0.5}, t=20.6 / PF), 21)
        self.assertEqual(self.peak({20: 0.5}, t=20.4 / PF), 20)
        self.assertEqual(self.peak({21: 0.16, 23: 0.9}, t=20.6 / PF), 21)   # 반올림이면 21번(자기 프레임의 약한 혹), 버림이면 20번이라 봉우리가 없다

    def test_ends_of_pb(self):
        pb = pb_with(60, {0: 0.9, 59: 0.9, 2: 0.9, 57: 0.9})
        self.assertIsNone(g.attack_frame_peak(pb, 0.0))          # 맨 처음 프레임은 자기 봉우리가 아니다
        self.assertIsNone(g.attack_frame_peak(pb, 59 / PF))       # 맨 끝 프레임도
        self.assertIsNone(g.attack_frame_peak(pb, 1 / PF))        # 옆 봉우리는 앞뒤 3프레임이 다 있는 곳(3 ~ 56)에서만
        self.assertIsNone(g.attack_frame_peak(pb, 58 / PF))
        self.assertEqual(g.attack_frame_peak(pb, 2 / PF), 2 / PF)  # 자기 프레임 봉우리는 1 ~ 58 에서

    def test_peak_picking_does_not_follow_the_hell_constants(self):
        with mock.patch.object(g, "HELL_MIN", 0.9), mock.patch.object(g, "HELL_PEAK", 0):   # 값이 같아도 따로 둔 상수다
            self.assertEqual(self.peak({20: 0.15}), 20)
            self.assertEqual(self.peak({22: 0.20}), 22)

    def test_peak_picking_follows_the_generator_snap_constants(self):
        with mock.patch.object(g, "SNAP_MIN", 0.5):                # 옆 봉우리는 생성기의 SNAP_MIN·SNAP_PEAK 를 그대로 쓴다
            self.assertEqual((self.peak({22: 0.4}), self.peak({22: 0.5})), (None, 22))
        with mock.patch.object(g, "SNAP_PEAK", 5):
            self.assertEqual((self.peak({21: 0.25, 26: 0.3}), self.peak({21: 0.25, 27: 0.3})), (None, 21))


class AttackLocateTest(unittest.TestCase):
    """세기 곡선이 300칸부터 10칸 동안 0 → 10 으로 곧게 오른다. 35% 높이를 지나는 곳은 303.5칸 = 0.440454초"""

    def ctx(self, peak_frame, **kw):
        return curve_ctx(ramp(), pb_with(60, {peak_frame: 0.9}), **kw)

    def test_locate(self):
        self.assertAlmostEqual(g.attack_locate(self.ctx(40), 40 / PF), 303.5 / AF, places=9)

    def test_inside_limits_is_attack(self):
        x, lab = g.attack_time(self.ctx(40), 40 / PF)
        self.assertEqual((ms(x), lab), (457, "attack"))
        self.assertAlmostEqual(x, 303.5 / AF + 0.017, places=9)

    def test_far_and_near_limits(self):
        x, lab = g.attack_time(self.ctx(41), 41 / PF)
        self.assertEqual((ms(x), lab), (458, "far"))
        self.assertAlmostEqual(x, 41 / PF - 0.035 + 0.017, places=9)
        x, lab = g.attack_time(self.ctx(39), 39 / PF)
        self.assertEqual((ms(x), lab), (450, "near"))
        self.assertAlmostEqual(x, 39 / PF - 0.020 + 0.017, places=9)

    def test_weak_rise_is_fallback(self):
        self.assertEqual(g.attack_time(self.ctx(40, ref=50.0), 40 / PF)[1], "attack")   # 가장 센 계단 8.57 >= 0.12 x 50
        x, lab = g.attack_time(self.ctx(40, ref=80.0), 40 / PF)                          # 8.57 < 0.12 x 80
        self.assertEqual((ms(x), lab), (453, "fallback"))
        self.assertAlmostEqual(x, 40 / PF - 0.011, places=9)

    def test_no_rise_is_fallback(self):
        ctx = curve_ctx(np.full(600, 5.0), pb_with(60, {40: 0.9}))
        self.assertEqual((ms(g.attack_time(ctx, 40 / PF)[0]), g.attack_time(ctx, 40 / PF)[1]), (453, "fallback"))

    def test_no_peak_is_grid_and_floor_is_zero(self):
        ctx = curve_ctx(ramp(), np.zeros(60))
        self.assertEqual(g.attack_time(ctx, 0.5), (0.489, "grid"))
        self.assertEqual(g.attack_time(ctx, 0.005), (0.0, "grid"))

    def test_window_narrower_than_three_steps(self):
        self.assertIsNone(g.attack_locate(self.ctx(40), 0.004))

    def test_window_past_the_end_of_the_curve(self):
        ctx = curve_ctx(ramp(), pb_with(100, {86: 0.9}))             # 세기 곡선은 600칸(0.871초)뿐인데 봉우리는 0.998초
        self.assertIsNone(g.attack_locate(ctx, 1.0))
        x, lab = g.attack_time(ctx, 86 / PF)
        self.assertEqual((ms(x), lab), (987, "fallback"))

    def test_answer_exactly_on_a_limit_is_attack(self):
        ctx = self.ctx(40)
        for before_ms in (g.ATTACK_BAND_FAR_MS, g.ATTACK_BAND_NEAR_MS):   # 한도와 똑같은 답은 한도 안이다
            with mock.patch.object(g, "attack_locate", lambda ctx, T, d=before_ms: T - d / 1000):
                self.assertEqual(g.attack_time(ctx, 40 / PF)[1], "attack")

    def test_largest_step_not_positive_is_no_rise(self):
        ctx = curve_ctx(10 - 0.001 * np.arange(600), np.zeros(3), ref=-1.0)
        self.assertEqual([g.attack_locate(ctx, k / PF) for k in range(80)], [None] * 80)


class AttackTimeSoundTest(unittest.TestCase):
    def test_note_every_second(self):
        y = tones(10, EVERY_SECOND)
        ctx = g.attack_prepare(y, pb_with(len(y) // g.HOP + 1, {k: 0.9 for k in note_frames(EVERY_SECOND)}))
        got = [g.attack_time(ctx, k / PF) for k in note_frames(EVERY_SECOND)]
        self.assertEqual([ms(x) for x, _ in got], [516, 1515, 2513, 3512, 4512, 5512, 6512, 7517, 8515, 9514])
        self.assertEqual([lab for _, lab in got], ["far", "far", "far", "attack", "attack", "attack", "attack", "far", "far", "far"])
        for (x, lab), k in zip(got, note_frames(EVERY_SECOND)):
            self.assertTrue(k / PF - 0.018 - 1e-9 <= x <= k / PF - 0.003 + 1e-9)

    def test_slow_attack_is_placed_at_the_far_limit(self):
        y = swells(10, EVERY_SECOND)                                   # 음마다 0.12초에 걸쳐 천천히 커진다
        frames = [int(round((o + 0.12) * PF)) for o in EVERY_SECOND]
        ctx = g.attack_prepare(y, pb_with(len(y) // g.HOP + 1, {k: 0.9 for k in frames}))
        got = [g.attack_time(ctx, k / PF) for k in frames]
        self.assertEqual([ms(x) for x, _ in got], [597, 1607, 2606, 3604, 4603, 5601, 6600, 7598, 8597, 9607])
        self.assertEqual({lab for _, lab in got}, {"far"})              # 커지기 시작한 곳이 봉우리보다 35ms 넘게 앞이다

    def test_single_note_at_the_start_is_measured(self):
        y = tones(10, [0.02], tau=1.0)
        ctx = g.attack_prepare(y, pb_with(len(y) // g.HOP + 1, {4: 0.9}))
        self.assertLess(ctx["ref"], 0)
        x, lab = g.attack_time(ctx, 4 / PF)
        self.assertEqual((ms(x), lab), (32, "attack"))

    def test_silence_and_short_input_give_grid(self):
        for y in (np.zeros(3 * SR, np.float32), np.zeros(1000, np.float32), np.zeros(0, np.float32)):
            self.assertEqual(g.attack_time(g.attack_prepare(y, np.zeros(8)), 0.5), (0.489, "grid"))

    def test_decaying_sound_gives_an_answer_at_every_frame(self):
        y = tones(12, [0.0], tau=2.0)
        n_pb = len(y) // g.HOP + 1
        ctx = g.attack_prepare(y, np.full(n_pb, 0.9))            # 모든 프레임이 봉우리
        for k in range(n_pb):
            x, lab = g.attack_time(ctx, k / PF)
            self.assertTrue(np.isfinite(x) and x >= 0)

    def test_scale_and_dtype_do_not_change_ms(self):
        y = tones(10, EVERY_SECOND)
        pb = pb_with(len(y) // g.HOP + 1, {k: 0.9 for k in note_frames(EVERY_SECOND)})
        want = [516, 1515, 2513, 3512, 4512, 5512, 6512, 7517, 8515, 9514]
        for yy in (y, y * np.float32(0.01), y * np.float32(10), y.astype(np.float64)):
            ctx = g.attack_prepare(yy, pb)
            self.assertEqual([ms(g.attack_time(ctx, k / PF)[0]) for k in note_frames(EVERY_SECOND)], want)


class AttackTimeAgainstOracleTest(unittest.TestCase):
    def test_random_curves(self):
        rng = np.random.default_rng(7)
        calls = 0
        for it in range(120):
            n = int(rng.integers(40, 3000))
            L = random_curve(rng, n)
            pb = random_pb(rng, n // 8 + 2)
            for ref in (None, 1e-12, -0.5, float(rng.uniform(0, 1))):
                ctx = curve_ctx(L, pb, ref=ref)
                for t in list(rng.uniform(0, n / AF + 0.05, 6)) + [k / PF for k in rng.integers(0, len(pb), 6)]:
                    self.assertEqual(g.attack_time(ctx, t), A.attack_time(ctx, t))
                    self.assertEqual(g.attack_frame_peak(ctx["pb"], t), A.attack_frame_peak(ctx["pb"], t))
                    calls += 1
        self.assertEqual(calls, 120 * 4 * 12)


if __name__ == "__main__":
    unittest.main()
