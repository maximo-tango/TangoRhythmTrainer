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
import attack_oracle_b as B


def made_wav(folder, name="made.wav", sec=14):
    """울림이 긴 음이 0.5초마다 나오되 넷은 빠지고(소리는 이어진다: 봉우리 없는 노트가 생긴다), 엇박 음이 섞이고,
    끝에서 2.5초 앞부터 사그라져 마지막 2초는 무음인 만든 소리"""
    path = os.path.join(folder, name)
    on = [float(t) for t in np.arange(0.5, sec - 3.49, 0.5) if float(t) not in (3.0, 5.5, 8.0, 8.5)]
    y = tones(sec, on, tau=1.2) + tones(sec, [3.75, 6.25, 7.125, 7.25, 7.375, 9.75], amp=0.4, freq=660.0)
    fade = np.clip((sec - 2.0 - np.arange(len(y)) / g.SR) / 0.5, 0.0, 1.0)
    sf.write(path, (y * fade).astype(np.float32), g.SR, subtype="FLOAT")
    return path


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def frame_charts(a):
    end = a["sound_end"]
    return {"beat": g.to_notes(g.cut_tail(g.beat_steps(a), end)),
            "beat_hard": g.to_notes(g.cut_tail(g.thin_in_lines(a, g.beat_steps_hard(a, g.DENSITY_BIAS["beat_hard"])), end)),
            "musical": g.to_notes(g.cut_tail(g.musical_steps(a, g.DENSITY_BIAS["musical"])[0], end))}


def full_hard(a):
    """선 구간에서 솎지 않은 박자 hard: Hell 곡이 쓴다"""
    return g.to_notes(g.cut_tail(g.beat_steps_hard(a, g.DENSITY_BIAS["beat_hard"]), a["sound_end"]))


def snapshot(folder):
    return {str(p.relative_to(folder)): p.read_bytes() for p in sorted(Path(folder).rglob("*")) if p.is_file()}


class AnalysisAndChartsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.wav = made_wav(cls.tmp.name)
        cls.a = g.analyze(cls.wav)
        cls.a["variacion"] = []
        cls.a["lines"] = [tuple(cls.a["pulses"][[3, 6]] - 0.1)]   # 걸음 3·4·5 는 선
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

    def test_the_made_sound_can_tell_the_mistakes_apart(self):
        """설계 문서: 작은 조각으로 볼 때는 두 번 적용하면 달라지는 노트가 그 조각에 있는지 먼저 확인해 둔다"""
        self.assertLess(self.a["sound_end"], self.a["duration"] - 1.0)           # 음악 끝과 파일 끝이 다르다
        self.assertNotEqual(self.pre["beat"], self.pre["beat_hard"])             # 박자 easy 와 hard 가 다르다
        for mode, frame in self.pre.items():
            once = g.refine_notes_attack(frame, self.a)[0]
            self.assertNotEqual(g.refine_notes_attack(once, self.a)[0], once, mode)   # 두 번 적용하면 달라지는 노트가 있다
        new = g.refine_notes_attack(self.pre["beat_hard"], self.a)[0]
        self.assertNotEqual(g.legacy_refine_notes(new, self.a), g.legacy_refine_notes(self.pre["beat_hard"], self.a))
        self.assertIn("grid", {lab for lab, _ in g.refine_notes_attack(self.pre["beat"], self.a)[1]})

    def test_hell_song_every_chart_and_label(self):
        charts, labels, _ = g.build_charts(self.a, True)
        for mode, frame in (("beat", self.pre["beat"]), ("jump", full_hard(self.a))):
            self.assertEqual((charts[mode], labels[mode]), g.refine_notes_attack(frame, self.a), mode)
        self.assertTrue({lab for lab, _ in labels["hell"]} - {"base"})           # Hell 에만 있는 봉우리 노트도 있다

    def test_the_old_calculation_sees_only_the_frame_chart(self):
        with mock.patch.object(g, "legacy_refine_notes", wraps=g.legacy_refine_notes) as lrn:
            g.build_charts(self.a, True)
        self.assertEqual([c.args[0] for c in lrn.call_args_list], [full_hard(self.a)])

    def test_old_slope_curve_is_still_made_from_the_percussive_part(self):
        y, _ = librosa.load(self.wav, sr=g.SR, mono=True, offset=g.gapless_skip(self.wav))
        self.assertTrue(np.array_equal(self.a["fine_slope"], g.fine_attack_slope(librosa.effects.hpss(y)[1])))

    def test_each_chart_uses_its_own_density_bias(self):
        with mock.patch.dict(g.DENSITY_BIAS, {"beat_hard": 0.0, "musical": 0.25}):
            _, _, made = g.build_charts(self.a, False)
        self.assertEqual((made["hard_bias"], made["mus_bias"]), (0.0, 0.25))

    def test_port_equals_the_appendix_on_a_real_analysis(self):
        """설계 문서: 부록의 기준 구현과 옮긴 코드를 같은 파형으로 돌려 둘이 똑같은지 본다"""
        for mode, frame in self.pre.items():
            self.assertEqual(g.refine_notes_attack(frame, self.a), B.refine_notes_attack(frame, self.a, self.a["attack"]), mode)
        legacy, jump = g.legacy_refine_notes(self.pre["beat_hard"], self.a), g.refine_notes_attack(self.pre["beat_hard"], self.a)[0]
        end = self.a["sound_end"]
        self.assertEqual(g.hell_notes_attack(self.a, legacy, jump, end), B.hell_notes_attack(self.a, self.a["attack"], legacy, jump, end))

    def test_ordinary_song(self):
        charts, labels, made = g.build_charts(self.a, False)
        self.assertEqual((sorted(charts), sorted(labels)), (["beat", "beat_hard", "musical"],) * 2)
        self.assertEqual(sorted(made), ["hard_bias", "lines", "melody_s", "mus_bias"])
        self.assertGreater(len(charts["beat"]), 10)
        self.assertTrue(any(n[2] for n in charts["musical"]))  # 긴 노트가 있다
        self.assertLess(len(self.pre["beat_hard"]), len(full_hard(self.a)))   # 선 구간에서 솎였다
        for mode, frame in self.pre.items():
            self.assertEqual((charts[mode], labels[mode]), g.refine_notes_attack(frame, self.a))

    def test_hell_song(self):
        charts, labels, _ = g.build_charts(self.a, True)
        self.assertEqual((sorted(charts), sorted(labels)), (["beat", "hell", "jump"],) * 2)
        jump = g.refine_notes_attack(full_hard(self.a), self.a)[0]
        self.assertEqual(charts["jump"], jump)
        want = g.hell_notes_attack(self.a, g.legacy_refine_notes(full_hard(self.a), self.a), jump, self.a["sound_end"])
        self.assertEqual((charts["hell"], labels["hell"]), (want[0], want[1]))
        self.assertGreater(len(charts["hell"]), 10)

    def test_new_times_are_computed_once_from_the_frame_charts(self):
        with mock.patch.object(g, "refine_notes_attack", wraps=g.refine_notes_attack) as rna, \
                mock.patch.object(g, "hell_notes_attack", wraps=g.hell_notes_attack) as hna:
            charts, _, _ = g.build_charts(self.a, True)
        self.assertEqual([c.args[0] for c in rna.call_args_list], [self.pre["beat"], full_hard(self.a)])
        (a, legacy, jump, end), = [c.args for c in hna.call_args_list]
        self.assertEqual(legacy, g.legacy_refine_notes(full_hard(self.a), self.a))   # 고르기는 옛 시각으로
        self.assertEqual((jump, end), (charts["jump"], self.a["sound_end"]))

    def test_every_chart_goes_through_the_final_check(self):
        with mock.patch.object(g, "final_check", wraps=g.final_check) as fc:
            charts, _, _ = g.build_charts(self.a, True)
        self.assertEqual([(c.args[1], c.args[2]) for c in fc.call_args_list],
                         [(False, self.pre["beat"]), (False, full_hard(self.a)), (True, None)])
        self.assertEqual(fc.call_args_list[-1].args[0], charts["hell"])
        with mock.patch.object(g, "final_check", wraps=g.final_check) as fc:
            charts, _, _ = g.build_charts(self.a, False)                         # 보통 곡: 긴 노트가 있는 종합 채보까지 모두, 제 프레임 시각 채보와 함께
        self.assertEqual([c.args for c in fc.call_args_list],
                         [(charts[m], False, self.pre[m], m) for m in ("beat", "beat_hard", "musical")])

    def test_attack_curves_use_the_same_samples_as_the_rest_of_the_analysis(self):
        """음원 앞의 지연 표시(gapless)를 건너뛴 그 파형으로 세기 곡선을 만든다(13곡이 11 ~ 12ms 어긋나지 않게)"""
        with mock.patch.object(g, "gapless_skip", return_value=0.25):
            a = g.analyze(self.wav)
        y, _ = librosa.load(self.wav, sr=g.SR, mono=True, offset=0.25)
        want = g.attack_prepare(y, a["pb"])
        self.assertEqual(a["attack"]["n"], len(y) // 32 + 1)
        self.assertTrue(np.array_equal(a["attack"]["L"], want["L"]))

    def test_overlap_failure_names_the_chart(self):
        """설계 문서 규칙 7: 어긋나면 곡·채보·노트를 알린다. 겹침 검사(check_no_overlap)의 글에는 채보 이름이 없어서 붙여 준다"""
        with mock.patch.object(g, "check_no_overlap", side_effect=RuntimeError("두 발이 겹침: 시험")):
            with self.assertRaises(RuntimeError) as cm:
                g.build_charts(self.a, False)
        self.assertEqual(str(cm.exception), "beat 두 발이 겹침: 시험")
        same_foot = ([[1000, 0, 0, "p", 0], [1200, 0, 0, "p", 0]], [("base", ""), ("base", "")], [])
        with mock.patch.object(g, "hell_notes_attack", return_value=same_foot):
            with self.assertRaises(RuntimeError) as cm:
                g.build_charts(self.a, True)
        self.assertTrue(str(cm.exception).startswith("hell 같은 발 연속"), str(cm.exception))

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

    def process(self, meta=None, out=None, catalog=None, **kw):
        catalog = {} if catalog is None else catalog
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

    def test_labels_that_cannot_be_written_leave_every_file_untouched(self):
        self.process()
        with open(os.path.join(self.out, "made", "beat.json"), "w", encoding="utf-8") as f:
            f.write('{"표시": 1}')                                                     # 다시 쓰이면 이 표시가 사라진다
        before = snapshot(self.out)
        blocked = os.path.join(self.tmp.name, "이름표 자리에 파일")
        with open(blocked, "w", encoding="utf-8") as f:
            f.write("x")
        with self.assertRaises(OSError):
            self.process(labels_dir=blocked)                                             # 있던 곡: 옛 파일 그대로
        with self.assertRaises(OSError):
            self.process(out=os.path.join(self.tmp.name, "fresh"), labels_dir=blocked)   # 새 곡: 폴더가 생기지 않는다
        self.assertTrue(snapshot(self.out) == before, "있던 곡의 파일이 바뀌었다")
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, "fresh", "made")))

    def test_skip_existing_does_not_analyse_or_write_labels(self):
        catalog = self.process()                                                        # 목록(index.json)에 있는 곡을 건너뛰는 보통의 경우
        with mock.patch.object(g, "analyze", side_effect=AssertionError("분석하면 안 된다")):
            again = self.process(skip_existing=True, labels_dir=self.lab, catalog=catalog)
        self.assertEqual(again["made"]["id"], "made")
        self.assertFalse(os.path.exists(self.lab))

    def test_empty_labels_dir_is_no_labels_dir(self):
        cwd = os.getcwd()
        os.chdir(self.tmp.name)                                                          # 빈 값이 '지금 폴더'로 읽히면 여기에 이름표가 생긴다
        try:
            self.process(labels_dir="")
        finally:
            os.chdir(cwd)
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, "made.json")))
        self.assertTrue(os.path.exists(os.path.join(self.out, "made", "beat.json")))

    def run_main(self, *files, labels=None):
        out = io.StringIO()
        code = None
        with mock.patch.object(sys, "argv", ["tango_chart_maker.py", *files, "--out", self.out, "--labels-dir", self.lab if labels is None else labels]), \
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

    def test_labels_dir_must_not_be_the_output_folder(self):
        """이름표 파일은 <곡id>.json 이라, 결과 폴더에 쓰면 meta.json·index.json 과 이름이 겹칠 수 있다"""
        with mock.patch.object(g, "analyze", side_effect=AssertionError("분석하면 안 된다")):
            code, text = self.run_main(self.wav, labels=os.path.join(self.out, "."))
        self.assertEqual(code, 1)
        self.assertIn("--labels-dir", text)
        self.assertFalse(os.path.exists(os.path.join(self.out, "made")))

    def test_labels_dir_that_cannot_be_made_stops_before_any_analysis(self):
        blocked = os.path.join(self.tmp.name, "이름표 자리에 파일")
        with open(blocked, "w", encoding="utf-8") as f:
            f.write("x")
        with mock.patch.object(g, "analyze", side_effect=AssertionError("분석하면 안 된다")):
            code, text = self.run_main(self.wav, labels=blocked)
        self.assertEqual(code, 1)
        self.assertIn("--labels-dir", text)
        self.assertFalse(os.path.exists(os.path.join(self.out, "made")))

    def test_main_with_an_empty_labels_dir_writes_no_labels(self):
        cwd = os.getcwd()
        os.chdir(self.tmp.name)
        try:
            code, text = self.run_main(self.wav, labels="")
        finally:
            os.chdir(cwd)
        self.assertIsNone(code)
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, "made.json")))
        self.assertTrue(os.path.exists(os.path.join(self.out, "made", "beat.json")))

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

    def test_song_with_a_nan_sample_fails_and_the_others_are_made(self):
        """NaN 샘플이 든 음원: 그 곡만 실패하고(분석의 librosa 가 먼저 막는다) 나머지 곡은 만들어지고 실행은 실패로 끝난다"""
        y = tones(12, np.arange(0.5, 12, 0.5))
        y[5000] = np.nan
        bad = os.path.join(self.src, "nan.wav")
        sf.write(bad, y, g.SR, subtype="FLOAT")
        code, text = self.run_main(bad, self.wav)
        self.assertEqual(code, 1)
        self.assertIn("! 실패: ", text)
        self.assertIn("실패한 곡 1개: ['nan.wav']", text)
        self.assertEqual([s["id"] for s in load(os.path.join(self.out, "index.json"))["songs"]], ["made"])
        self.assertEqual(sorted(os.listdir(self.out)), ["index.json", "made"])


if __name__ == "__main__":
    unittest.main()
