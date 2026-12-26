"""점과 선: 선 구간 찾기(line_steps), 종합의 이어진 긴 노트, 박자 hard 솎기, 손으로 적은 구간, 탭 기록에서 구간 뽑기"""
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
import tango_chart_maker as T  # noqa: E402
import taps_lines  # noqa: E402

BEAT = 0.5


def song(soft, steps=24, meter=2, **extra):
    """soft = 때림이 약하고 이어지는 소리가 큰 걸음들. 모든 박에 어택이 있다(약하거나 세거나)"""
    n = steps * meter
    fine = 1.0 + np.arange(n + 1) * BEAT
    dur = float(fine[-1] + 1.0)
    fps, mfps = T.SR / T.HOP, T.SR / T.MEL_HOP
    pb, hi = np.zeros(int(dur * fps)), np.full(int(dur * mfps), 0.2)
    for i, t in enumerate(fine):
        s = i // meter in soft
        pb[int(round(t * fps))] = 0.3 if s else 1.0
        hi[int(t * mfps):int((t + BEAT) * mfps)] = 0.9 if s else 0.2
    return {"fine": fine, "pulses": fine[::meter], "bar_phase": 0, "meter": meter, "pb": pb, "hit": pb,
            "rms": np.ones_like(pb), "rms_hp": np.ones_like(pb), "melody_bands": {"high": (None, hi)},
            "duration": dur, "sound_start": 0.0, "sound_end": dur, **extra}


def on(a):
    return np.where(T.line_steps(a))[0].tolist()


class TestLineSteps(unittest.TestCase):
    def test_soft_attacks_with_loud_sustain_make_a_passage(self):
        got = on(song(range(8, 16)))
        self.assertGreaterEqual(len(got), 6)
        self.assertTrue(set(got) <= set(range(7, 17)))
        self.assertEqual(got, list(range(got[0], got[-1] + 1)))

    def test_both_signals_are_needed(self):
        a = song(range(8, 16))
        a["melody_bands"]["high"][1][:] = 0.2
        self.assertEqual(on(a), [])
        a = song(range(8, 16))
        a["pb"][a["pb"] > 0] = 1.0
        self.assertEqual(on(a), [])

    def test_short_passages_are_dropped(self):
        a = song([])
        for run, want in ((3, 0), (4, 4)):
            flags = np.zeros(2 * 24, bool)
            flags[10:10 + 2 * run] = True
            self.assertEqual(int(T.beats_to_line_steps(a, flags).sum()), want)

    def test_one_beat_hole_is_filled_but_not_two(self):
        a = song([])
        flags = np.zeros(48, bool)
        flags[10:22] = True
        flags[15] = False
        self.assertEqual(int(T.beats_to_line_steps(a, flags).sum()), 6)
        flags[16] = False
        self.assertEqual(int(T.beats_to_line_steps(a, flags).sum()), 0)

    def test_variacion_stays_points(self):
        a = song(range(4, 20), variacion=[(1.0, 13.0)])
        self.assertTrue(all(j >= 12 for j in on(a)))
        self.assertTrue(on(a))

    def test_nothing_after_the_music_ends(self):
        a = song(range(8, 24), sound_end=17.2)
        self.assertTrue(on(a))
        self.assertTrue(all(a["pulses"][j + 1] <= 17.3 for j in on(a)))

    def test_hole_filling_does_not_enter_a_variacion(self):
        a = song([])
        flags, ok = np.ones(48, bool), np.ones(48, bool)
        ok[20] = False
        self.assertFalse(T.beats_to_line_steps(a, flags, ok)[10])

    def test_one_loud_attack_inside_does_not_break_a_passage(self):
        a = song(range(6, 18))
        a["pb"][int(round(a["fine"][24] * T.SR / T.HOP))] = 1.0      # 다섯 박 평균이라 한 번의 센 어택은 견딘다
        self.assertTrue(set(range(8, 16)) <= set(on(a)))

    def test_vals(self):
        self.assertGreaterEqual(len(on(song(range(8, 16), meter=3))), 6)


class TestByHand(unittest.TestCase):
    def test_lines_add_even_one_step_and_beat_variacion(self):
        self.assertEqual(on(song([], lines=[(2.9, 3.9)], variacion=[(0, 30)])), [2])

    def test_points_win_and_leave_the_rest(self):
        a = song([], lines=[(4.9, 12.9)], points=[(6.9, 8.9)])
        self.assertEqual(on(a), [4, 5, 8, 9, 10, 11])

    def test_lines_only_switches_the_search_off(self):
        self.assertEqual(on(song(range(8, 16), lines=[(1.9, 2.9)], lines_only=True)), [1])


    def test_no_scrap_at_the_end_of_the_music(self):
        self.assertEqual(on(song([], lines=[(4.9, 30)], sound_end=7.05)), [4, 5])


class TestCharts(unittest.TestCase):
    def setUp(self):
        self.a = song([], lines=[(4.9, 8.9)])          # 걸음 4·5·6·7 = 5~9초
        t = np.arange(1.0, 25.0, 0.25)
        kind = ["p", "q", "h", "q"]
        self.hard = [(float(x), kind[i % 4], i % 8 == 0) for i, x in enumerate(t)]

    def musical(self, **kw):
        from unittest import mock
        with mock.patch.object(T, "beat_steps_hard", return_value=list(self.hard)):
            return T.musical_steps(dict(self.a, **kw))[0]

    def test_chain_of_one_step_holds(self):
        held = [s for s in self.musical() if s[1] == "m"]
        self.assertEqual(len(held), 4)
        np.testing.assert_allclose([s[0] for s in held], [5, 6, 7, 8], atol=0.02)
        self.assertEqual([s[3] for s in held[:-1]], [s[0] for s in held[1:]])

    def test_points_outside_are_untouched_and_resume_where_the_line_ends(self):
        out = [s for s in self.musical() if s[1] != "m"]
        self.assertEqual(out, [s for s in self.hard if s[0] < 4.85 or s[0] >= 8.95])
        last = [s for s in self.musical() if s[1] == "m"][-1]
        self.assertEqual(last[3], 9.0)

    def offbeat(self, shift, near=()):
        """어택이 격자에서 shift 초 벗어나 있고, 점도 그 자리에 있는 곡"""
        hit = np.zeros_like(self.a["pb"])
        for t in self.a["pulses"]:
            hit[int(round((t + shift) * T.SR / T.HOP))] = 1.0
        self.hard = [(t + shift, k, acc) for t, k, acc in self.hard] + list(near)
        self.hard.sort()
        return self.musical(hit=hit)

    def test_starts_snap_to_attacks_and_the_last_line_ends_at_the_point(self):
        for shift in (-0.045, 0.045):
            self.setUp()
            steps = self.offbeat(shift)
            held = [s for s in steps if s[1] == "m"]
            np.testing.assert_allclose([s[0] for s in held], np.array([5, 6, 7, 8]) + shift, atol=0.012)
            self.assertAlmostEqual(held[-1][3], 9 + shift, places=6)
            self.assertTrue(any(s[1] == "p" and abs(s[0] - (9 + shift)) < 1e-6 for s in steps))

    def test_no_point_right_before_a_line(self):
        steps = self.offbeat(-0.045, near=[(4.86, "q", False)])
        self.assertFalse(any(4.81 <= s[0] < 4.95 for s in steps))

    def test_accent_follows_the_bar(self):
        held = [s for s in self.musical(bar_phase=1) if s[1] == "m"]
        self.assertEqual([s[2] for s in held], [False, True, False, True])

    def test_an_inaudible_start_is_dropped_without_stretching_the_one_before(self):
        rms = np.ones_like(self.a["pb"])
        fps = T.SR / T.HOP
        rms[int(6.9 * fps):int(7.3 * fps)] = 0.0
        held = [s for s in self.musical(rms_hp=rms) if s[1] == "m"]
        self.assertEqual(len(held), 3)
        self.assertAlmostEqual(held[1][3], 7.0, delta=0.02)

    def test_hard_keeps_only_walking_steps_inside(self):
        out = T.thin_in_lines(self.a, list(self.hard))
        inside = [s for s in out if 4.9 < s[0] < 8.92]
        self.assertEqual([(s[0], s[1]) for s in inside], [(5.0, "p"), (6.0, "p"), (7.0, "p"), (8.0, "p")])
        self.assertEqual([s for s in out if not 4.9 < s[0] < 8.92], [s for s in self.hard if not 4.9 < s[0] < 8.92])

    def test_no_passage_changes_nothing(self):
        self.assertEqual(T.thin_in_lines(song([]), list(self.hard)), self.hard)


class TestMetaReachesTheCharts(unittest.TestCase):
    def test_process_reads_the_ranges(self):
        import tempfile
        from unittest import mock
        seen = {}

        def stop(a, is_hell):
            seen.update(a)
            raise RuntimeError("stop")
        own = {"lines": [["0:01", "0:02.5"]], "points": [[3, 4]], "variacion": [["1:00", "1:01"]], "lines_only": True}
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.mp3"
            p.write_bytes(b"x")
            sid = T.slugify(T.read_info(p)["title"])
            with mock.patch.object(T, "analyze", return_value={}), mock.patch.object(T, "build_charts", side_effect=stop), \
                    self.assertRaisesRegex(RuntimeError, "stop"):
                T.process(p, Path(d), {sid: own}, {}, {}, False)
        self.assertEqual((seen["lines"], seen["points"], seen["variacion"], seen["lines_only"]),
                         ([(1.0, 2.5)], [(3.0, 4.0)], [(60.0, 61.0)], True))


class TestTapsToRanges(unittest.TestCase):
    pulses = np.arange(0, 20.0)

    def steps(self, ranges):
        return [int(p) for p in self.pulses if any(a <= p < b for a, b in ranges)]

    def test_chain_becomes_one_range_and_taps_are_ignored(self):
        taps = [[1000, 0, 1080], [2030, 0, 2700], [3020, 0, 3690], [4000, 0, 5600], [6010, 0, 6090], [9000, 0, 9900]]
        r = taps_lines.ranges(taps, 0.0)
        self.assertEqual(len(r), 2)
        self.assertEqual(self.steps(r), [2, 3, 4, 5, 9])

    def test_a_late_lift_does_not_add_a_step(self):
        self.assertEqual(self.steps(taps_lines.ranges([[2000, 0, 3050]], 0.0)), [2])
        self.assertEqual(self.steps(taps_lines.ranges([[2000, 0, 3650]], 0.0)), [2, 3])

    def test_delay_is_removed(self):
        self.assertEqual(self.steps(taps_lines.ranges([[2400, 0, 3300]], 0.4)), [2])

    def test_delay_is_the_middle_distance_to_the_nearest_attack(self):
        self.assertAlmostEqual(taps_lines.delay([[1050, 0, 1100], [2060, 0, 2100], [3055, 0, 3100]], np.array([1.0, 2.0, 3.0])), 0.055)


if __name__ == "__main__":
    unittest.main()
