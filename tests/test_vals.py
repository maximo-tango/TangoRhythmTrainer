"""발스(3박자): 걸음이 마디 첫 박에 오고, 칸이 셋씩 나뉘는지. 다른 곡은 예전 그대로인지는 채보 지문으로 따로 본다."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import tango_chart_maker as T  # noqa: E402

BEAT = 0.29
START = 0.6


def synth(path, beats=120):
    """쿵(저음)-짝-짝 발스"""
    sr = 22050
    y = np.zeros(int((START + beats * BEAT + 1.5) * sr))
    t = np.arange(int(0.2 * sr)) / sr
    bass = 0.6 * np.sin(2 * np.pi * 90 * t) * np.exp(-t * 14)
    chord = sum(np.sin(2 * np.pi * f * t) for f in (520, 660, 1040)) * np.exp(-t * 25) * 0.16
    for i in range(beats):
        k = int((START + i * BEAT) * sr)
        y[k:k + len(t)] += chord + (bass if i % 3 == 0 else 0)
    sf.write(path, y + 1e-4 * np.random.default_rng(0).standard_normal(len(y)), sr)


class TestDownbeats(unittest.TestCase):
    def test_every_third_strong_beat(self):
        s = np.array([0.2, 1.0, 0.3] * 20)
        self.assertEqual(T.vals_downbeats(s).tolist(), list(range(1, 60, 3)))

    def test_one_weak_bar_does_not_move_the_downbeat(self):
        s = np.array([1.0, 0.3, 0.2] * 20)
        s[30:33] = [0.1, 0.9, 0.2]
        self.assertEqual(T.vals_downbeats(s).tolist(), list(range(0, 60, 3)))

    def test_follows_a_lasting_shift(self):
        # 박 추적이 한 박을 빠뜨리면 그 뒤로 첫 박 자리가 옮겨 간다
        s = np.array([1.0, 0.3, 0.2] * 12 + [0.3, 0.2, 1.0] * 12)
        d = T.vals_downbeats(s)
        self.assertTrue((d[d < 33] % 3 == 0).all())
        self.assertTrue((d[d > 39] % 3 == 2).all())
        self.assertTrue(set(np.diff(d).tolist()) <= {2, 3, 4, 5})


class TestValsChart(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "v.wav"
            synth(p)
            cls.a = T.analyze(p, meter=3)
        cls.charts, _, cls.made = T.build_charts(cls.a, False)
        cls.bars = START + np.arange(0, 120, 3) * BEAT

    def near(self, t, grid):
        return float(np.min(np.abs(np.asarray(grid) - t)))

    def test_pulses_are_bar_downbeats(self):
        self.assertAlmostEqual(float(np.median(np.diff(self.a["pulses"]))), 3 * BEAT, delta=0.01)
        self.assertTrue(all(self.near(p, self.bars) < 0.06 for p in self.a["pulses"][1:-2]))

    def test_easy_steps_on_every_downbeat_with_accent(self):
        steps = [n for n in self.charts["beat"] if n[3] == "p"]
        self.assertGreaterEqual(len(steps), 36)
        self.assertTrue(all(n[4] == 1 and self.near(n[0] / 1000, self.bars) < 0.06 for n in steps))

    def test_easy_has_at_most_one_note_between_downbeats(self):
        run = 0
        for n in self.charts["beat"]:
            run = 0 if n[3] == "p" else run + 1
            self.assertLessEqual(run, 1)
        self.assertGreaterEqual(sum(n[3] == "h" for n in self.charts["beat"]), 20)

    def test_all_notes_are_on_quarter_beats(self):
        beats = START + np.arange(120) * BEAT
        for mode in ("beat", "beat_hard", "musical"):
            self.assertGreaterEqual(len(self.charts[mode]), 36, mode)
            self.assertTrue(all(self.near(n[0] / 1000, beats) < 0.06 for n in self.charts[mode]), mode)
        self.assertGreaterEqual(sum(n[3] == "h" for n in self.charts["beat_hard"]), 30)
        for n in self.charts["beat_hard"]:
            self.assertIn(n[3], "ph")
            self.assertEqual(n[4], int(n[3] == "p"))

    def test_grid_has_three_slots_per_bar(self):
        g = T.grid_data(self.a)
        self.assertEqual([q for _, q in g["slots"][:6]], [0, 2, 2, 0, 2, 2])
        self.assertEqual(g["bar_pulses"], 1)


    def test_hell_accents_every_downbeat(self):
        hell = T.build_charts(self.a, True)[0]["hell"]
        down = [n for n in hell if self.near(n[0] / 1000, self.bars) < 0.05]
        self.assertGreaterEqual(len(down), 36)
        self.assertGreaterEqual(sum(n[4] for n in down), len(down) - 2)
        self.assertEqual(sum(n[4] for n in hell), sum(n[4] for n in down))

    def test_holds_are_one_or_two_bars(self):
        self.assertEqual(T.hold_beats(self.a), (6, 3))
        a = dict(self.a)
        with mock.patch.object(T, "melody_runs", return_value=[(1.0, float(a["fine"][30]), float(a["fine"][33]), 3)]):
            notes = T.build_charts(a, False)[0]["musical"]
        held = [n for n in notes if n[3] == "m"]
        self.assertEqual(len(held), 1)
        self.assertAlmostEqual((held[0][2] - held[0][0]) / 1000, 3 * BEAT, delta=0.05)

    def test_a_hold_too_close_to_the_previous_one_is_dropped(self):
        f = self.a["fine"]
        runs = [(2.0, float(f[30]), float(f[33]), 3), (1.0, float(f[33]) + 0.1, float(f[36]), 3)]
        with mock.patch.object(T, "melody_runs", return_value=runs), mock.patch.object(T, "nearest_attack", return_value=None), \
                mock.patch.object(T, "MELODY_GAP_BEATS", 0.1):
            steps = T.musical_steps(self.a)[0]
        self.assertEqual(sum(st[1] == "m" for st in steps), 1)


class TestBarSlots(unittest.TestCase):
    """둘째·셋째 박은 마디의 3분의 1 이 아니라 실제로 찾은 박 자리에"""
    def a(self, fine, down):
        fine = np.array(fine, dtype=float)
        return {"fine": fine, "pulses": fine[down], "meter": 3}

    def test_uses_tracked_beats(self):
        a = self.a([0, .35, .62, .9, 1.2, 1.5, 1.8], [0, 3, 6])
        self.assertEqual(T.vals_slots(a, 0), [0.0, .35, .62])

    def test_short_and_long_bars(self):
        a = self.a([0, .3, .6, .9, 1.2, 1.5, 1.8], [0, 2, 6])
        self.assertEqual(T.vals_slots(a, 0), [0.0, .3, None])
        self.assertEqual(T.vals_slots(a, 1), [.6, .9, 1.2])

    def test_last_pulse_has_only_its_own_beat(self):
        self.assertEqual(T.vals_slots(self.a([0, .3, .6, .9], [0, 3]), 1), [.9, None, None])


class TestProcess(unittest.TestCase):
    def test_genre_reaches_the_analysis(self):
        for genre, want in (("vals", {"meter": 3}), ("milonga", {})):
            with tempfile.TemporaryDirectory() as d:
                p = Path(d) / "x.wav"
                synth(p, beats=6)
                sid = T.slugify(T.read_info(p)["title"])
                with mock.patch.object(T, "analyze", side_effect=RuntimeError("stop")) as m, self.assertRaisesRegex(RuntimeError, "stop"):
                    T.process(p, Path(d), {sid: {"genre": genre}}, {}, {}, False)
                self.assertEqual(m.call_args.kwargs, want)


class TestMeterChoice(unittest.TestCase):
    def test_only_vals_uses_three(self):
        self.assertEqual([T.meter_of({"genre": g}) for g in ("vals", "milonga", "tango", None)], [3, 2, 2, 2])
        self.assertEqual(T.meter_of({}), 2)


if __name__ == "__main__":
    unittest.main()
