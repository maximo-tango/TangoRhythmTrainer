import os
import sys
import unittest
from unittest import mock

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from attack_helpers import FF, PF, frame_ms, g, hell_analysis, random_hell_case
import attack_oracle_b as B

PEAKS = {50: 0.9, 80: 0.9, 110: 0.9, 140: 0.9}      # 프레임 50·110 은 박자 hard 노트, 80·140 은 Hell 에만 있는 봉우리


def hard_charts(a, frames=(50, 110)):
    """(옛 계산의 박자 hard, 새 계산의 박자 hard = 리듬 점프)"""
    pre = [[frame_ms(k), i % 2, 0, "p", 1 - i % 2] for i, k in enumerate(frames)]
    return g.legacy_refine_notes(pre, a), g.refine_notes_attack(pre, a)[0]


class HellNotesAttackTest(unittest.TestCase):
    def test_new_times_labels_and_todays_chart(self):
        a = hell_analysis(PEAKS)
        legacy, jump = hard_charts(a)
        self.assertEqual(([n[0] for n in legacy], [n[0] for n in jump]), ([559, 1255], [569, 1266]))
        notes, labels, today = g.hell_notes_attack(a, legacy, jump, a["sound_end"])
        self.assertEqual(notes, [[569, 0, 0, "p", 0], [918, 1, 0, "q", 0], [1266, 0, 0, "h", 0], [1614, 1, 0, "q", 0]])
        self.assertEqual(labels, [("base", ""), ("fallback", ""), ("base", ""), ("fallback", "")])
        self.assertEqual(today, [[559, 0, 0, "p", 0], [907, 1, 0, "q", 0], [1255, 0, 0, "h", 0], [1604, 1, 0, "q", 0]])
        self.assertEqual(today, g.to_notes(g.cut_tail(g.legacy_hell_steps(a, legacy), a["sound_end"])))

    def test_selection_ignores_the_new_times(self):
        a = hell_analysis(PEAKS)
        legacy, jump = hard_charts(a)
        want = g.hell_notes_attack(a, legacy, jump, a["sound_end"])
        with mock.patch.object(g, "attack_time", lambda ctx, t: (t + 0.3, "x")):
            got = g.hell_notes_attack(a, legacy, [[n[0] + 777, *n[1:]] for n in jump], a["sound_end"])
        self.assertEqual([n[1:] for n in got[0]], [n[1:] for n in want[0]])     # 발·종류·강박은 그대로
        self.assertEqual(got[2], want[2])                                       # 오늘의 채보도 그대로
        self.assertNotEqual([n[0] for n in got[0]], [n[0] for n in want[0]])

    def test_peak_notes_are_checked_at_the_unrounded_frame_time_as_non_melody(self):
        a = hell_analysis(PEAKS)
        legacy, jump = hard_charts(a)
        with mock.patch.object(g, "attack_checked", wraps=g.attack_checked) as checked:
            g.hell_notes_attack(a, legacy, jump, a["sound_end"])
        self.assertEqual([c.args[1:] for c in checked.call_args_list], [(80 / PF, False), (140 / PF, False)])

    def test_base_notes_take_the_jump_chart_time(self):
        a = hell_analysis(PEAKS)
        legacy, jump = hard_charts(a)
        jump = [[600, *jump[0][1:]], [1300, *jump[1][1:]]]
        notes, labels, _ = g.hell_notes_attack(a, legacy, jump, a["sound_end"])
        self.assertEqual([n[0] for n in notes], [600, 918, 1300, 1614])
        self.assertEqual([lab for lab, _ in labels], ["base", "fallback", "base", "fallback"])

    def gap_case(self, t0, t2):
        a = hell_analysis(PEAKS)
        legacy, jump = hard_charts(a)
        jump = [[t0, *jump[0][1:]], [t2, *jump[1][1:]]]
        notes, labels, _ = g.hell_notes_attack(a, legacy, jump, a["sound_end"])
        return [n[0] for n in notes], [lab for lab, _ in labels]

    def test_85ms_rule(self):
        # 정확히 85ms 는 그대로 둔다 (정수 ms 로 견준다)
        self.assertEqual(self.gap_case(833, 1266), ([833, 918, 1266, 1614], ["base", "fallback", "base", "fallback"]))
        # 84ms: 두 노트 모두 옛 시각으로
        self.assertEqual(self.gap_case(834, 1266), ([559, 907, 1266, 1614], ["old(gap85)", "old(gap85)", "base", "fallback"]))
        # 순서가 뒤바뀐 쌍도 둘 다 옛 시각으로
        self.assertEqual(self.gap_case(950, 1266), ([559, 907, 1266, 1614], ["old(gap85)", "old(gap85)", "base", "fallback"]))
        # 한 번 되돌린 뒤에 새로 가까워진 쌍은 다음 바퀴에서: 918·990 → 907·1255, 그러면 830 과 907 이 77ms
        self.assertEqual(self.gap_case(830, 990), ([559, 907, 1255, 1614], ["old(gap85)", "old(gap85)", "old(gap85)", "fallback"]))

    def test_85ms_rule_for_a_pair_swapped_by_more_than_85ms(self):
        # 1010 과 918: 뒤 − 앞 = −92ms. 차이의 크기가 아니라 뒤 − 앞으로 견준다
        self.assertEqual(self.gap_case(1010, 1266), ([559, 907, 1266, 1614], ["old(gap85)", "old(gap85)", "base", "fallback"]))

    def test_85ms_rule_uses_integer_ms(self):
        a = hell_analysis({6202: 0.9, 6211: 0.9}, n_pb=6400)
        legacy, _ = hard_charts(a, frames=(6202, 6211))
        self.assertEqual([n[0] for n in legacy], [71983, 72088])
        jump = [[72010, 0, 0, "p", 1], [72095, 1, 0, "p", 0]]       # 초로 빼면 0.08499999999999375 가 되는 쌍
        notes, labels, _ = g.hell_notes_attack(a, legacy, jump, a["sound_end"])
        self.assertEqual(([n[0] for n in notes], [lab for lab, _ in labels]), ([72010, 72095], ["base", "base"]))

    def test_guarded_peak_note_ends_on_its_frame_time(self):
        a = hell_analysis(PEAKS, end=1.61)                           # 옛 시각 1.6036 은 들리고 새 시각 1.6144 는 곡 끝 뒤
        legacy, jump = hard_charts(a)
        notes, labels, today = g.hell_notes_attack(a, legacy, jump, a["sound_end"])
        self.assertEqual((notes[-1][0], labels[-1], today[-1][0]), (1625, ("fallback>frame", ""), 1604))

    def test_cut_at_the_music_end_uses_old_times(self):
        a = hell_analysis(PEAKS)
        legacy, jump = hard_charts(a)
        notes, _, today = g.hell_notes_attack(a, legacy, jump, 1.255)   # 셋째 노트의 옛 시각이 1.2554초
        self.assertEqual(([n[0] for n in notes], [n[0] for n in today]), ([569, 918], [559, 907]))

    def test_candidate_exactly_at_the_music_end_is_cut(self):
        a = hell_analysis(PEAKS, end=(8 * 140 - 15) / FF)            # 140번 봉우리의 옛 시각과 비트까지 같은 음악 끝
        legacy, jump = hard_charts(a)
        notes, _, today = g.hell_notes_attack(a, legacy, jump, a["sound_end"])
        self.assertEqual(([n[0] for n in notes], [n[0] for n in today]), ([569, 918, 1266], [559, 907, 1255]))
        self.assertEqual(today, g.to_notes(g.cut_tail(g.legacy_hell_steps(a, legacy), a["sound_end"])))

    def thresholds(self, peaks, bump, frames=()):
        a = hell_analysis(peaks, bump=bump)
        pre = [[frame_ms(k), i % 2, 0, "p", 0] for i, k in enumerate(frames)]
        legacy, jump = g.legacy_refine_notes(pre, a), g.refine_notes_attack(pre, a)[0]
        got = g.hell_notes_attack(a, legacy, jump, a["sound_end"])
        self.assertEqual(got[2], g.to_notes(g.cut_tail(g.legacy_hell_steps(a, legacy), a["sound_end"])))
        return [n[0] for n in got[0]]

    def test_thresholds_are_inclusive(self):
        self.assertEqual(self.thresholds({80: 0.9}, bump=g.HELL_RISE), [918])               # 오름이 정확히 HELL_RISE
        self.assertEqual(self.thresholds({80: 0.9}, bump=0.079), [])
        self.assertEqual(self.thresholds({80: g.HELL_MIN}, bump=3.0), [918])                # pb 가 정확히 HELL_MIN
        self.assertEqual(self.thresholds({80: 0.149}, bump=3.0), [])
        self.assertEqual(self.thresholds({50: 0.1}, bump=g.HELL_BASE_RISE, frames=(50,)), [569])   # 박자 hard 노트, 오름이 정확히 HELL_BASE_RISE
        self.assertEqual(self.thresholds({50: 0.1}, bump=0.049, frames=(50,)), [])

    def test_kinds_outside_the_beat_grid(self):
        a = hell_analysis(PEAKS, fine=[1.0, 1.5])                    # 첫 박보다 앞의 노트 둘, 마지막 박보다 뒤의 노트 하나
        legacy, jump = hard_charts(a)
        notes, _, _ = g.hell_notes_attack(a, legacy, jump, a["sound_end"])
        self.assertEqual([n[3:] for n in notes], [["q", 0], ["q", 0], ["h", 0], ["p", 0]])

    def test_equal_candidates_keep_the_later_frame(self):
        a = hell_analysis({80: 0.9, 81: 0.9})                        # 점수와 옛 시각이 같은 두 봉우리
        notes, labels, today = g.hell_notes_attack(a, [], [], a["sound_end"])
        self.assertEqual(([n[0] for n in notes], [n[0] for n in today]), ([929], [907]))   # 81번 프레임 − 11ms

    def test_equals_oracle_and_todays_selection_on_random_cases(self):
        rng = np.random.default_rng(17)
        seen, n_notes = set(), 0
        for it in range(120):
            a, pre = random_hell_case(rng)
            legacy, jump = g.legacy_refine_notes(pre, a), g.refine_notes_attack(pre, a)[0]
            end = a["sound_end"]
            got = g.hell_notes_attack(a, legacy, jump, end)
            self.assertEqual(got, B.hell_notes_attack(a, a["attack"], legacy, jump, end))
            self.assertEqual(got[2], g.to_notes(g.cut_tail(g.legacy_hell_steps(a, legacy), end)))
            g.final_check(got[0], True, None, "hell")
            seen.update(lab for lab, _ in got[1])
            n_notes += len(got[0])
        self.assertGreater(n_notes, 3000)
        for lab in ("base", "old(gap85)", "attack", "far", "near", "fallback"):
            self.assertIn(lab, seen)


class LegacyUnchangedTest(unittest.TestCase):
    """옛 계산은 이름만 바뀌었다. 값은 고치기 전 생성기의 refine_time·attack_rise·refine_notes 로 낸 것이다"""

    def slope(self, points, n=4000):
        s = np.zeros(n)
        for k, v in points.items():
            s[k] = v
        return {"fine_slope": s}

    def test_refine_time_branches(self):                             # t = 1.0 의 창은 664 ~ 695칸
        f = g.legacy_refine_time
        self.assertEqual(f(self.slope({680: 1.0}), 1.0), 680 / FF)           # 창 안의 봉우리 → 0.98685
        self.assertEqual(f(self.slope({664: 1.0}), 1.0), 1.0)                # 창의 앞 끝은 봉우리가 아니다
        self.assertEqual(f(self.slope({695: 1.0}), 1.0), 1.0)                # 창의 뒤 끝도
        self.assertEqual(f(self.slope({665: 1.0}), 1.0), 665 / FF)
        self.assertEqual(f(self.slope({694: 1.0}), 1.0), 694 / FF)
        self.assertEqual(f(self.slope({664: 1.0, 680: 0.9}), 1.0), 1.0)      # 끝이 더 세면 안쪽 봉우리로도 가지 않는다
        self.assertEqual(f(self.slope({696: 1.0, 680: 0.5}), 1.0), 680 / FF)  # 창 밖은 보지 않는다
        self.assertEqual(f(self.slope({680: 0.029}), 1.0), 1.0)              # REFINE_MIN_RISE 0.03 미만
        self.assertEqual(f(self.slope({680: 0.03}), 1.0), 680 / FF)
        self.assertEqual(f(self.slope({3: 1.0}), 0.001), 3 / FF)
        self.assertEqual(f({"fine_slope": np.ones(2)}, 0.001), 0.001)        # 창이 3칸보다 좁다

    def test_attack_rise(self):
        self.assertEqual([g.attack_rise(self.slope(p), 1.0) for p in ({664: 1.0}, {695: 1.0}, {696: 1.0, 680: 0.5}, {})], [1.0, 1.0, 0.5, 0.0])

    def test_refine_notes(self):
        a = self.slope({680: 1.0, 700: 1.0, 1100: 1.0})                      # 987ms, 1016ms, 1596ms
        f = g.legacy_refine_notes
        self.assertEqual(f([[1000, 0, 0, "p", 0], [1030, 1, 0, "p", 0]], a), [[987, 0, 0, "p", 0], [1030, 1, 0, "p", 0]])       # 40ms 안으로 붙으면 그대로
        self.assertEqual(f([[1000, 0, 1020, "m", 0], [1600, 1, 0, "p", 0]], a), [[1000, 0, 1020, "m", 0], [1596, 1, 0, "p", 0]])  # 길이 40ms 미만이면 그대로
        self.assertEqual(f([[1000, 0, 1610, "m", 0], [1600, 1, 0, "p", 0]], a), [[987, 0, 1596, "m", 0], [1596, 1, 0, "p", 0]])   # 끝은 다음 노트 시작에서


if __name__ == "__main__":
    unittest.main()
