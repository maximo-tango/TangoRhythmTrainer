import os
import sys
import unittest
from unittest import mock

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from attack_helpers import PF, curve_ctx, flat_analysis, g, ramp, random_analysis, random_frame_notes
import attack_oracle_b as B


def fake_times(table):
    """attack_time 대신 쓸 것: {프레임 시각 ms: (옮기는 양 초, 이름표)}"""
    def fake(ctx, t):
        d, lab = table[int(round(t * 1000))]
        return t + d, lab
    return fake


class CheckedTest(unittest.TestCase):
    def test_plain_position(self):
        self.assertEqual(g.ATTACK_PLAIN_MS, 11.0)
        self.assertEqual(g.KEEP_GAP_MS, 120)
        self.assertEqual(g.attack_plain(0.5), 0.489)
        self.assertEqual(g.attack_plain(0.005), 0.0)

    def test_audible_guard_levels(self):
        fake = fake_times({1000: (-0.040, "far"), 1200: (-0.040, "far")})
        with mock.patch.object(g, "attack_time", fake):
            a = flat_analysis(300, start=1.0)
            self.assertEqual(g.attack_checked(a, 1.2, False), (1.16, "far"))
            x, lab = g.attack_checked(a, 1.0, False)               # 새 시각 0.960 은 곡 시작 30ms 보다 앞이라 안 들림
            self.assertEqual((round(x, 9), lab), (0.989, "far>plain"))
            self.assertEqual(g.attack_checked(flat_analysis(300, start=1.025), 1.0, False), (1.0, "far>frame"))

    def test_audible_sees_the_unrounded_time(self):
        with mock.patch.object(g, "attack_time", fake_times({1200: (-0.0396, "far")})):   # 새 시각 1.1604초, ms 로는 1160
            self.assertEqual(g.attack_checked(flat_analysis(300, end=1.1602), 1.2, False), (1.2, "far>frame"))
            x, lab = g.attack_checked(flat_analysis(300, start=1.1902), 1.2, False)       # 들림 경계 1.1602초
            self.assertEqual((round(x, 9), lab), (1.1604, "far"))

    def test_gap_levels(self):
        fake = fake_times({1200: (-0.040, "far")})
        with mock.patch.object(g, "attack_time", fake):
            a = flat_analysis(300)
            x, lab = g.attack_checked(a, 1.2, False, level=1)
            self.assertEqual((round(x, 9), lab), (1.189, "gap>plain"))
            self.assertEqual(g.attack_checked(a, 1.2, False, level=2), (1.2, "gap>frame"))
            self.assertEqual(g.attack_checked(flat_analysis(300, end=1.185), 1.2, False, level=1), (1.2, "gap>frame"))

    def test_melody_flag_reaches_audible(self):
        fake = fake_times({1200: (-0.040, "far")})
        with mock.patch.object(g, "attack_time", fake):
            a = flat_analysis(300, hp=0.05)                        # 조용하고 어택도 없다: 멜로디만 들린다고 본다
            self.assertEqual(g.attack_checked(a, 1.2, True), (1.16, "far"))
            self.assertEqual(g.attack_checked(a, 1.2, False), (1.2, "far>frame"))


class RefineNotesAttackTest(unittest.TestCase):
    def run_rules(self, notes, table, **kw):
        with mock.patch.object(g, "attack_time", fake_times(table)):
            return g.refine_notes_attack(notes, flat_analysis(300, **kw))

    def test_level_0(self):
        out, labs = self.run_rules([[1000, 0, 0, "p", 1], [1300, 1, 0, "h", 0]], {1000: (-0.010, "attack"), 1300: (-0.010, "far")})
        self.assertEqual(out, [[990, 0, 0, "p", 1], [1290, 1, 0, "h", 0]])
        self.assertEqual(labs, [("attack", ""), ("far", "")])

    def test_gap_uses_plain_position(self):
        out, labs = self.run_rules([[1000, 0, 0, "p", 0], [1150, 1, 0, "p", 0]], {1000: (0.015, "near"), 1150: (-0.030, "far")})
        self.assertEqual([n[0] for n in out], [1015, 1139])        # 1120 은 105ms 라 안 됨, 1139 는 124ms
        self.assertEqual(labs, [("near", ""), ("gap>plain", "")])

    def test_gap_falls_back_to_frame_time(self):
        out, labs = self.run_rules([[1000, 0, 0, "p", 0], [1150, 1, 0, "p", 0]], {1000: (0.020, "near"), 1150: (-0.020, "far")})
        self.assertEqual([n[0] for n in out], [1020, 1150])        # 1130 은 110ms, 1139 는 119ms
        self.assertEqual(labs, [("near", ""), ("gap>frame", "")])

    def test_level_1_label_when_plain_is_not_audible(self):
        out, labs = self.run_rules([[1000, 0, 0, "p", 0], [1150, 1, 0, "p", 0]], {1000: (0.015, "near"), 1150: (-0.030, "far")}, end=1.135)
        self.assertEqual([n[0] for n in out], [1015, 1150])
        self.assertEqual(labs[1], ("gap>frame", ""))

    def test_first_note_is_exempt_from_the_gap_rule(self):
        out, labs = self.run_rules([[50, 0, 0, "p", 0], [400, 1, 0, "p", 0]], {50: (-0.040, "far"), 400: (0.0, "attack")})
        self.assertEqual((out[0][0], labs[0]), (10, ("far", "")))

    def test_short_hold_moves_start_and_end_down_together(self):
        out, labs = self.run_rules([[1000, 0, 1100, "m", 0], [1400, 1, 0, "p", 0]],
                                   {1000: (0.020, "near"), 1100: (-0.045, "far"), 1400: (0.0, "attack")})
        self.assertEqual(out[0], [989, 0, 1089, "m", 0])           # 단계 0 은 1020 ~ 1055 = 35ms
        self.assertEqual(labs[0], ("gap>plain", "gap>plain"))

    def test_rule_4_cuts_the_hold_at_the_next_start(self):
        out, _ = self.run_rules([[1000, 0, 1400, "m", 0], [1380, 1, 0, "p", 0]],
                                {1000: (-0.010, "attack"), 1400: (-0.010, "attack"), 1380: (-0.010, "attack")})
        self.assertEqual(out, [[990, 0, 1370, "m", 0], [1370, 1, 0, "p", 0]])

    def test_hold_whose_new_end_rounds_to_zero_stays_a_hold(self):
        a = flat_analysis(300, attack=curve_ctx(ramp(), np.zeros(300)))      # 봉우리 없음: 모든 답이 t - 11ms
        out, labs = g.refine_notes_attack([[5, 0, 11, "m", 0], [400, 1, 0, "p", 1]], a)
        self.assertEqual(out, [[5, 0, 11, "m", 0], [389, 1, 0, "p", 1]])
        self.assertEqual(labs, [("gap>frame", "gap>frame"), ("grid", "")])

    def test_hold_already_short_at_frame_level_is_kept(self):
        frame = [[1000, 0, 1030, "m", 0], [1400, 1, 0, "p", 0]]
        out, labs = self.run_rules(frame, {1000: (0.0, "attack"), 1030: (0.0, "attack"), 1400: (0.0, "attack")})
        self.assertEqual((out[0], labs[0]), ([1000, 0, 1030, "m", 0], ("gap>frame", "gap>frame")))
        g.final_check(out, False, frame, "시험")

    def test_hold_end_is_checked_as_melody_whatever_the_kind(self):
        table = {1000: (0.0, "attack"), 1400: (-0.010, "far"), 1600: (0.0, "attack")}
        with mock.patch.object(g, "attack_time", fake_times(table)):   # 조용하고 어택 없는 곳: 멜로디로 볼 때만 들린다
            out, labs = g.refine_notes_attack([[1000, 0, 1400, "p", 0], [1600, 1, 0, "p", 0]], flat_analysis(300, hp=0.05))
        self.assertEqual(out, [[1000, 0, 1390, "p", 0], [1600, 1, 0, "p", 0]])
        self.assertEqual(labs, [("attack>frame", "far"), ("attack>frame", "")])

    def test_empty_chart_and_single_note(self):
        a = flat_analysis(300, attack=curve_ctx(ramp(), np.zeros(300)))
        self.assertEqual(g.refine_notes_attack([], a), ([], []))
        self.assertEqual(g.refine_notes_attack([[1000, 0, 0, "p", 1]], a), ([[989, 0, 0, "p", 1]], [("grid", "")]))
        g.final_check([[989, 0, 0, "p", 1]], False, [[1000, 0, 0, "p", 1]], "한 노트")

    def test_equals_oracle_on_random_charts(self):
        rng = np.random.default_rng(11)
        seen = set()
        for it in range(240):
            a = random_analysis(rng, 1200)
            pre = random_frame_notes(rng, 1200 / PF, tight=it % 2 == 1)
            got, want = g.refine_notes_attack(pre, a), B.refine_notes_attack(pre, a, a["attack"])
            self.assertEqual(got, want)
            seen.update(lab for pair in got[1] for lab in pair)
        for lab in ("attack", "far", "near", "fallback", "grid", "gap>plain", "gap>frame", "grid>frame", "far>plain"):
            self.assertIn(lab, seen)


class FinalCheckTest(unittest.TestCase):
    OK = [[1000, 0, 0, "p", 0], [1120, 1, 0, "p", 0], [1300, 0, 1340, "m", 0], [1420, 1, 0, "p", 0]]

    def test_passes(self):
        g.final_check(self.OK, False, [list(n) for n in self.OK], "곡.beat")
        g.final_check([[1000, 0, 0, "p", 0], [1085, 1, 0, "q", 0]], True)
        g.final_check([], False, [])

    def test_gap(self):
        with self.assertRaises(ValueError) as cm:
            g.final_check([[1000, 0, 0, "p", 0], [1119, 1, 0, "p", 0]], False, None, "곡.beat")
        self.assertIn("곡.beat", str(cm.exception))
        with self.assertRaises(ValueError):
            g.final_check([[1000, 0, 0, "p", 0], [1084, 1, 0, "q", 0]], True)

    def test_negative_time(self):
        with self.assertRaises(ValueError):
            g.final_check([[-1, 0, 0, "p", 0]], False)

    def test_short_hold(self):
        notes = [[1000, 0, 1039, "m", 0], [1200, 1, 0, "p", 0]]
        with self.assertRaises(ValueError):
            g.final_check(notes, False, [[1000, 0, 1100, "m", 0], [1200, 1, 0, "p", 0]])
        g.final_check(notes, False, [[1000, 0, 1030, "m", 0], [1200, 1, 0, "p", 0]])   # 프레임 시각에서 이미 짧던 것

    def test_hold_flag_must_match_the_frame_chart(self):
        frame = [[5, 0, 11, "m", 0], [400, 1, 0, "p", 1]]
        with self.assertRaises(ValueError):
            g.final_check([[0, 0, 0, "m", 0], [389, 1, 0, "p", 1]], False, frame)
        with self.assertRaises(ValueError):
            g.final_check([[5, 0, 11, "m", 0], [389, 1, 450, "p", 1]], False, frame)

    def test_hold_of_exactly_40ms_at_frame_level_is_not_exempt(self):
        notes = [[1000, 0, 1039, "m", 0], [1200, 1, 0, "p", 0]]
        with self.assertRaises(ValueError):
            g.final_check(notes, False, [[1000, 0, 1040, "m", 0], [1200, 1, 0, "p", 0]])
        g.final_check(notes, False, [[1000, 0, 1039, "m", 0], [1200, 1, 0, "p", 0]])

    def test_hell_chart_is_checked_for_same_foot_too(self):
        with self.assertRaises(RuntimeError):
            g.final_check([[1000, 0, 0, "p", 0], [1200, 0, 0, "p", 0]], True)

    def test_overlap_and_same_foot(self):
        with self.assertRaises(RuntimeError):
            g.final_check([[1000, 0, 0, "p", 0], [1200, 0, 0, "p", 0]], False)
        with self.assertRaises(RuntimeError):
            g.final_check([[1000, 0, 1300, "m", 0], [1200, 1, 0, "p", 0]], False)

    def test_equals_oracle_on_random_charts(self):
        rng = np.random.default_rng(13)
        outcomes = set()
        for it in range(300):
            a = random_analysis(rng, 600)
            pre = random_frame_notes(rng, 600 / PF, tight=it % 3 == 0)
            notes = B.refine_notes_attack(pre, a, a["attack"])[0]
            if it % 4 == 0 and len(notes) > 2:                                # 일부러 망가뜨린 채보
                j = int(rng.integers(1, len(notes)))
                notes[j][0] = notes[j - 1][0] + int(rng.integers(-5, 130))
            res = []
            for f in (g.final_check, B.final_check):
                try:
                    f([list(n) for n in notes], False, pre, "x")
                    res.append("ok")
                except (ValueError, RuntimeError) as e:
                    res.append(type(e).__name__ + str(e))
            self.assertEqual(res[0], res[1])
            outcomes.add(res[0][:5])
        self.assertTrue({"ok", "Value"} <= outcomes)


if __name__ == "__main__":
    unittest.main()
