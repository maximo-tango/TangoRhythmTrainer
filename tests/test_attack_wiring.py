import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import librosa
import numpy as np
import soundfile as sf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from attack_helpers import g, tones


def made_wav(folder, name="made.wav", sec=12):
    """0.5초마다 음이 하나씩 나오는 만든 소리"""
    path = os.path.join(folder, name)
    sf.write(path, tones(sec, np.arange(0.5, sec, 0.5)), g.SR, subtype="FLOAT")
    return path


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def frame_charts(a):
    end = a["sound_end"]
    return {"beat": g.to_notes(g.cut_tail(g.beat_steps(a), end)),
            "beat_hard": g.to_notes(g.cut_tail(g.beat_steps_hard(a, g.DENSITY_BIAS["beat_hard"]), end)),
            "musical": g.to_notes(g.cut_tail(g.musical_steps(a, g.DENSITY_BIAS["musical"])[0], end))}


def snapshot(folder):
    return {str(p.relative_to(folder)): p.read_bytes() for p in sorted(Path(folder).rglob("*")) if p.is_file()}


class AnalysisAndChartsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.wav = made_wav(cls.tmp.name)
        cls.a = g.analyze(cls.wav)
        cls.a["variacion"] = []
        cls.pre = frame_charts(cls.a)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_attack_curves_come_from_the_whole_waveform(self):
        y, _ = librosa.load(self.wav, sr=g.SR, mono=True, offset=g.gapless_skip(self.wav))
        got, want = self.a["attack"], g.attack_prepare(y, self.a["pb"])
        for k in ("L", "D", "pb"):
            self.assertTrue(np.array_equal(got[k], want[k]), k)
        self.assertEqual((got["h"], got["n"], got["ref"]), (want["h"], len(y) // 32 + 1, want["ref"]))
        self.assertIn("fine_slope", self.a)                    # 옛 계산용 곡선도 그대로 만든다

    def test_ordinary_song(self):
        charts, labels, made = g.build_charts(self.a, False)
        self.assertEqual((sorted(charts), sorted(labels)), (["beat", "beat_hard", "musical"],) * 2)
        self.assertEqual(sorted(made), ["hard_bias", "holds", "melody_s", "mus_bias"])
        self.assertGreater(len(charts["beat"]), 10)
        self.assertTrue(any(n[2] for n in charts["musical"]))  # 긴 노트가 있다
        for mode, frame in self.pre.items():
            self.assertEqual((charts[mode], labels[mode]), g.refine_notes_attack(frame, self.a))

    def test_hell_song(self):
        charts, labels, _ = g.build_charts(self.a, True)
        self.assertEqual((sorted(charts), sorted(labels)), (["beat", "hell", "jump"],) * 2)
        jump = g.refine_notes_attack(self.pre["beat_hard"], self.a)[0]
        self.assertEqual(charts["jump"], jump)
        want = g.hell_notes_attack(self.a, g.legacy_refine_notes(self.pre["beat_hard"], self.a), jump, self.a["sound_end"])
        self.assertEqual((charts["hell"], labels["hell"]), (want[0], want[1]))
        self.assertGreater(len(charts["hell"]), 10)

    def test_new_times_are_computed_once_from_the_frame_charts(self):
        with mock.patch.object(g, "refine_notes_attack", wraps=g.refine_notes_attack) as rna, \
                mock.patch.object(g, "hell_notes_attack", wraps=g.hell_notes_attack) as hna:
            charts, _, _ = g.build_charts(self.a, True)
        self.assertEqual([c.args[0] for c in rna.call_args_list], [self.pre["beat"], self.pre["beat_hard"]])
        (a, legacy, jump, end), = [c.args for c in hna.call_args_list]
        self.assertEqual(legacy, g.legacy_refine_notes(self.pre["beat_hard"], self.a))   # 고르기는 옛 시각으로
        self.assertEqual((jump, end), (charts["jump"], self.a["sound_end"]))

    def test_every_chart_goes_through_the_final_check(self):
        with mock.patch.object(g, "final_check", wraps=g.final_check) as fc:
            charts, _, _ = g.build_charts(self.a, True)
        self.assertEqual([(c.args[1], c.args[2]) for c in fc.call_args_list],
                         [(False, self.pre["beat"]), (False, self.pre["beat_hard"]), (True, None)])
        self.assertEqual(fc.call_args_list[-1].args[0], charts["hell"])

    def test_empty_hell_chart_is_refused(self):
        with mock.patch.object(g, "hell_notes_attack", return_value=([], [], [])):
            with self.assertRaises(RuntimeError):
                g.build_charts(self.a, True)


class ProcessAndMainTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = self.tmp.name
        self.src, self.out, self.lab = (os.path.join(t, n) for n in ("src", "out", "labels"))
        os.makedirs(self.src)
        self.wav = made_wav(self.src)

    def tearDown(self):
        self.tmp.cleanup()

    def process(self, meta=None, out=None, **kw):
        catalog = {}
        with contextlib.redirect_stdout(io.StringIO()):
            g.process(Path(self.wav), Path(out or self.out), meta or {}, catalog, {}, kw.pop("skip_existing", False), **kw)
        return catalog

    def test_writes_charts_grid_and_labels(self):
        catalog = self.process(labels_dir=self.lab)
        song = os.path.join(self.out, "made")
        self.assertEqual(sorted(os.listdir(song)), ["audio.wav", "beat.json", "beat_hard.json", "grid.json", "musical.json"])
        labels = load(os.path.join(self.lab, "made.json"))
        self.assertEqual(sorted(labels), ["beat", "beat_hard", "musical"])
        for mode in labels:
            chart = load(os.path.join(song, mode + ".json"))
            self.assertEqual(sorted(chart), ["bpm", "mode", "notes", "version"])        # 이름표는 채보 파일에 적지 않는다
            self.assertEqual((chart["version"], chart["mode"]), (1, mode))
            self.assertEqual(len(labels[mode]), len(chart["notes"]))
            self.assertEqual(catalog["made"]["notes"][mode], len(chart["notes"]))
            self.assertTrue(all(len(p) == 2 and p[0] for p in labels[mode]))

    def test_hell_song_writes_beat_hell_jump(self):
        self.process(meta={"made": {"hell": True}})
        self.assertEqual(sorted(os.listdir(os.path.join(self.out, "made"))), ["audio.wav", "beat.json", "grid.json", "hell.json", "jump.json"])
        self.assertFalse(os.path.exists(self.lab))                                       # 이름표 폴더를 주지 않으면 쓰지 않는다

    def test_failed_final_check_leaves_every_file_untouched(self):
        self.process()
        before = snapshot(self.out)
        with mock.patch.object(g, "final_check", side_effect=ValueError("시험")):
            with self.assertRaises(ValueError):
                self.process(labels_dir=self.lab)                                        # 있던 곡: 옛 파일 그대로
            with self.assertRaises(ValueError):
                self.process(out=os.path.join(self.tmp.name, "fresh"))                   # 새 곡: 폴더가 생기지 않는다
        self.assertEqual(snapshot(self.out), before)
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, "fresh", "made")))
        self.assertFalse(os.path.exists(self.lab))

    def test_skip_existing_does_not_analyse_or_write_labels(self):
        self.process()
        with mock.patch.object(g, "analyze", side_effect=AssertionError("분석하면 안 된다")):
            catalog = self.process(skip_existing=True, labels_dir=self.lab)
        self.assertIn("made", catalog)
        self.assertFalse(os.path.exists(self.lab))

    def run_main(self, *files):
        out = io.StringIO()
        code = None
        with mock.patch.object(sys, "argv", ["tango_chart_maker.py", *files, "--out", self.out, "--labels-dir", self.lab]), \
                contextlib.redirect_stdout(out):
            try:
                g.main()
            except SystemExit as e:
                code = e.code
        return code, out.getvalue()

    def test_main_ends_normally_when_every_song_is_made(self):
        code, text = self.run_main(self.wav)
        self.assertIsNone(code)
        self.assertTrue(os.path.exists(os.path.join(self.lab, "made.json")))

    def test_main_fails_after_writing_the_index_when_a_song_failed(self):
        bad = made_wav(self.src, "bad.wav", sec=10)
        real = g.process

        def flaky(path, *args, **kw):
            if path.name == "bad.wav":
                raise ValueError("시험 실패")
            return real(path, *args, **kw)

        with mock.patch.object(g, "process", side_effect=flaky):
            code, text = self.run_main(bad, self.wav)
        self.assertEqual(code, 1)
        self.assertIn("! 실패: 시험 실패", text)
        index = load(os.path.join(self.out, "index.json"))
        self.assertEqual([s["id"] for s in index["songs"]], ["made"])                   # 나머지 곡의 목록은 다 쓴다
        self.assertTrue(os.path.exists(os.path.join(self.out, "made", "beat.json")))


if __name__ == "__main__":
    unittest.main()
