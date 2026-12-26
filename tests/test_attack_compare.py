import contextlib
import importlib.metadata
import io
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import attack_compare
import chart_fingerprint

TODAY = {"s.beat": [[1000, 0, 0, "p", 1], [1500, 1, 0, "h", 0]], "s.musical": [[1000, 0, 1500, "m", 1], [1500, 1, 0, "p", 0]]}
NEW = {"s.beat": [[990, 0, 0, "p", 1], [1503, 1, 0, "h", 0]], "s.musical": [[990, 0, 1503, "m", 1], [1503, 1, 0, "p", 0]]}
LABELS = {"beat": [["attack", ""], ["far", ""]], "musical": [["attack", "far"], ["far", ""]]}


def put(folder, charts, level=1.0, **more):
    for key, notes in charts.items():
        sid, mode = key.split(".")
        os.makedirs(os.path.join(folder, sid), exist_ok=True)
        with open(os.path.join(folder, sid, mode + ".json"), "w", encoding="utf-8") as f:
            json.dump({"version": 1, "mode": mode, "bpm": 60.0, "notes": notes}, f)
    with open(os.path.join(folder, "index.json"), "w", encoding="utf-8") as f:
        json.dump({"version": 1, "songs": [{"id": "s", "level": {"beat": level, "musical": 1.2}, **more}]}, f)


def reference(new_dir):
    return {"charts": 2, "notes": 4, "fingerprint_new": chart_fingerprint.fingerprint(new_dir)[0], "fingerprint_today_songs": "x",
            "by_chart": {"s.beat": {"start": [990, 1503], "end": {}, "labels": ["attack", "far"], "start_label": [0, 1], "end_label": {}},
                         "s.musical": {"start": [990, 1503], "end": {"0": 1503}, "labels": ["attack", "far"], "start_label": [0, 1], "end_label": {"0": 1}}}}


class CompareTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = self.tmp.name
        self.songs, self.new, self.labels = (os.path.join(t, n) for n in ("songs", "new", "labels"))
        put(self.songs, TODAY)
        put(self.new, NEW, level=1.01)
        os.makedirs(self.labels)
        self.write_labels(LABELS)
        self.ref = reference(self.new)
        self.ref_path = os.path.join(t, "ref.json")
        self.write_ref(self.ref)
        expected = mock.patch.object(attack_compare, "EXPECTED_LEVEL_CHANGES", [("s", "beat", 1.0, 1.01)])   # 이 만든 곡에서 달라져도 되는 난이도
        expected.start()
        self.addCleanup(expected.stop)

    def tearDown(self):
        self.tmp.cleanup()

    def write_labels(self, labels):
        with open(os.path.join(self.labels, "s.json"), "w", encoding="utf-8") as f:
            json.dump(labels, f)

    def write_ref(self, ref):
        with open(self.ref_path, "w", encoding="utf-8") as f:
            json.dump(ref, f)

    def run_main(self, *extra, new=None, ref=None, songs=None):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = attack_compare.main([new or self.new, "--reference", ref or self.ref_path, "--songs", songs or self.songs, *extra])
        return code, out.getvalue()

    def counts(self):
        res = attack_compare.compare(self.new, self.ref, self.songs, self.labels)
        return {k: (len(res[k]) if isinstance(res[k], list) else res[k]) for k in ("missing", "extra", "structure", "start", "end", "label")}

    def test_equal(self):
        res = attack_compare.compare(self.new, self.ref, self.songs, self.labels)
        self.assertEqual((res["charts"], res["notes"], res["missing"], res["extra"]), (2, 4, [], []))
        self.assertEqual((res["structure"], res["start"], res["end"], res["label"]), (0, 0, 0, 0))
        self.assertEqual(sorted(res["shifts"]), [-10, -10, 3, 3])
        code, text = self.run_main("--labels-dir", self.labels)
        self.assertEqual(code, 0)
        self.assertIn("결과: 기준 채보와 같다", text)
        self.assertIn("s beat 1.0 → 1.01", text)

    def test_without_labels_the_result_says_so_and_is_not_zero(self):
        self.assertIsNone(attack_compare.compare(self.new, self.ref, self.songs)["label"])
        code, text = self.run_main()
        self.assertEqual(code, 3)
        self.assertIn("이름표는 견주지 않았다", text)
        self.assertNotIn("결과: 기준 채보와 같다", text)

    def test_differences_are_counted(self):
        put(self.new, {"s.beat": [[991, 0, 0, "p", 1], [1503, 1, 0, "h", 0]], "s.musical": [[990, 0, 1499, "m", 1], [1503, 0, 0, "p", 0]]}, level=1.01)
        self.write_labels({"beat": [["attack", ""], ["near", ""]], "musical": LABELS["musical"]})
        res = attack_compare.compare(self.new, self.ref, self.songs, self.labels)
        self.assertEqual((res["start"], res["end"], res["label"], res["structure"], res["max_ms"]), (1, 1, 1, 1, 4))
        code, text = self.run_main("--labels-dir", self.labels)
        self.assertEqual(code, 1)
        self.assertIn("결과: 기준 채보와 다르다", text)
        self.assertIn("s.musical 노트 1: structure [1503, 0, 0, 'p', 0] (지금 채보 [1500, 1, 0, 'p', 0])", text)   # 발·종류는 지금 채보와 견준 것이다
        self.assertIn("s.beat 노트 0: start 991 (기준 990)", text)

    def one_difference(self, change, want):
        """다른 것이 하나뿐일 때: 그 칸만 세고, 결과는 '다르다'(1)"""
        self.tearDown()
        self.setUp()
        change()
        zero = {"missing": 0, "extra": 0, "structure": 0, "start": 0, "end": 0, "label": 0}
        self.assertEqual(self.counts(), {**zero, **want})
        self.assertEqual(self.run_main("--labels-dir", self.labels)[0], 1)

    def test_each_kind_of_difference_alone_is_counted_and_fails(self):
        beat, mus = TODAY["s.beat"], TODAY["s.musical"]
        cases = {
            "새 채보의 시작": (lambda: put(self.new, {"s.beat": [[991, 0, 0, "p", 1], [1503, 1, 0, "h", 0]]}, level=1.01), {"start": 1}),
            "새 채보의 끝": (lambda: put(self.new, {"s.musical": [[990, 0, 1499, "m", 1], [1503, 1, 0, "p", 0]]}, level=1.01), {"end": 1}),
            "시작 이름표": (lambda: self.write_labels({**LABELS, "beat": [["attack", ""], ["near", ""]]}), {"label": 1}),
            "끝 이름표": (lambda: self.write_labels({**LABELS, "musical": [["attack", "near"], ["far", ""]]}), {"label": 1}),
            "이름표가 노트보다 많음": (lambda: self.write_labels({**LABELS, "beat": LABELS["beat"] + [["far", ""]]}), {"label": 1}),
            "이름표 파일 없음": (lambda: os.remove(os.path.join(self.labels, "s.json")), {"label": 2}),
            "지금 채보와 발이 다름": (lambda: put(self.songs, {"s.beat": [beat[0], [1500, 0, 0, "h", 0]]}), {"structure": 1}),
            "지금 채보와 종류가 다름": (lambda: put(self.songs, {"s.beat": [beat[0], [1500, 1, 0, "q", 0]]}), {"structure": 1}),
            "지금 채보와 강박이 다름": (lambda: put(self.songs, {"s.beat": [[1000, 0, 0, "p", 0], beat[1]]}), {"structure": 1}),
            "지금 채보에서는 짧은 노트": (lambda: put(self.songs, {"s.musical": [[1000, 0, 0, "m", 1], mus[1]]}), {"structure": 1}),
            "지금 채보와 노트 수가 다름": (lambda: put(self.songs, {"s.beat": beat[:1]}), {"structure": 1}),
            "지금 채보에 없는 채보": (lambda: os.remove(os.path.join(self.songs, "s", "musical.json")), {"missing": 1}),
            "새 폴더에 없는 채보": (lambda: os.remove(os.path.join(self.new, "s", "musical.json")), {"missing": 1}),
        }
        for name, (change, want) in cases.items():
            with self.subTest(name):
                self.one_difference(change, want)

    def test_fingerprint_alone_decides_too(self):
        self.write_ref({**self.ref, "fingerprint_new": "0" * 64})
        code, text = self.run_main("--labels-dir", self.labels)
        self.assertEqual(code, 1)
        self.assertIn("기준과 다름", text)

    def test_missing_chart_and_missing_labels(self):
        os.remove(os.path.join(self.new, "s", "musical.json"))
        os.remove(os.path.join(self.labels, "s.json"))
        res = attack_compare.compare(self.new, self.ref, self.songs, self.labels)
        self.assertEqual((res["missing"], res["label"]), (["s.musical"], 1))
        self.assertEqual(self.run_main()[0], 1)

    def test_extra_chart_is_named(self):
        put(self.new, {"s.hell": [[990, 0, 0, "p", 1]], "t.beat": [[5, 0, 0, "p", 1]]}, level=1.01)   # 기준에 없는 채보 둘(모드 하나, 곡 하나)
        self.assertEqual(attack_compare.compare(self.new, self.ref, self.songs, self.labels)["extra"], ["s.hell", "t.beat"])
        code, text = self.run_main("--labels-dir", self.labels)
        self.assertEqual(code, 1)
        self.assertIn("기준에 없는 채보 2개: s.hell, t.beat", text)

    def test_printed_shift_statistics(self):
        put(self.new, {"s.beat": [[960, 0, 0, "p", 1], [1503, 1, 0, "h", 0]]}, level=1.01)             # 옮겨진 양 −40, +3, −10, +3
        ref = reference(self.new)
        ref["by_chart"]["s.beat"]["start"] = [960, 1503]
        self.write_ref(ref)
        code, text = self.run_main("--labels-dir", self.labels)
        self.assertEqual(code, 0)
        self.assertIn("지금 채보에서 옮겨진 양: 가운데 -3.5ms · 평균 -11.00ms · -40 ~ +3ms · 30ms 넘게 1개 · 45ms 넘게 0개", text)

    def test_message_about_todays_songs(self):
        self.assertIn("기준을 만들 때와 다름", self.run_main("--labels-dir", self.labels)[1])     # 만든 기준의 값은 "x"
        self.write_ref({**self.ref, "fingerprint_today_songs": chart_fingerprint.fingerprint(self.songs)[0]})
        code, text = self.run_main("--labels-dir", self.labels)
        self.assertEqual(code, 0)                                                                 # 이 줄은 알려 주기만 한다
        self.assertIn("기준을 만들 때와 같음", text)

    def test_refuses_without_mutagen(self):
        real = importlib.metadata.version

        def version(name):
            if name == "mutagen":
                raise importlib.metadata.PackageNotFoundError(name)
            return real(name)

        with mock.patch.object(importlib.metadata, "version", side_effect=version):
            self.assertIsNone(attack_compare.versions()["mutagen"])
            code, text = self.run_main("--labels-dir", self.labels)
        self.assertEqual(code, 2)
        self.assertIn("mutagen 없음", text)
        self.assertIn("mutagen 이 없다", text)

    def test_missing_inputs_end_with_a_message(self):
        gone = os.path.join(self.tmp.name, "없는 것")
        for kw, word in (({"ref": gone}, "기준 채보 파일 없음"), ({"new": gone}, "새 채보 폴더 없음"), ({"songs": gone}, "지금 채보 폴더 없음")):
            code, text = self.run_main("--labels-dir", self.labels, **kw)
            self.assertEqual(code, 2, word)
            self.assertIn(word, text)

    def test_index_changes(self):
        self.assertEqual(attack_compare.level_changes(self.new, self.songs), [("s", "beat", 1.0, 1.01)])
        self.assertEqual(attack_compare.other_index_changes(self.new, self.songs), [])
        put(self.new, NEW, level=1.0, bpm=61.0)
        self.assertEqual(attack_compare.other_index_changes(self.new, self.songs), ["s"])
        put(self.songs, TODAY, notes={"beat": 2})
        put(self.new, NEW, level=1.0, notes={"beat": 3})                                 # 노트 수도 '다른 값'이다
        self.assertEqual(attack_compare.other_index_changes(self.new, self.songs), ["s"])

    def test_songs_missing_from_or_added_to_the_index(self):
        def index(folder, ids):
            with open(os.path.join(folder, "index.json"), "w", encoding="utf-8") as f:
                json.dump({"version": 1, "songs": [{"id": i, "level": {"beat": 1.0, "musical": 1.2}} for i in ids]}, f)

        index(self.new, ["s", "t"])
        self.assertEqual(attack_compare.other_index_changes(self.new, self.songs), ["t"])
        index(self.new, [])
        self.assertEqual(attack_compare.other_index_changes(self.new, self.songs), ["s"])
        self.assertEqual(attack_compare.level_changes(self.new, self.songs), [("s", "beat", 1.0, None), ("s", "musical", 1.2, None)])

    def test_index_json_is_part_of_the_result(self):
        with_labels = ("--labels-dir", self.labels)
        put(self.new, NEW, level=1.0)                                   # 난이도가 하나도 안 달라진 것은 괜찮다(새 채보가 이미 songs/ 에 들어간 뒤)
        self.assertEqual(self.run_main(*with_labels)[0], 0)
        put(self.new, NEW, level=1.02)                                  # 설계 문서에 없는 난이도 변화
        code, text = self.run_main(*with_labels)
        self.assertEqual(code, 1)
        self.assertIn("index.json", text.splitlines()[-1])
        put(self.new, NEW, level=1.01, bpm=61.0)                        # 난이도 말고 다른 값
        self.assertEqual(self.run_main(*with_labels)[0], 1)
        os.remove(os.path.join(self.new, "index.json"))                 # 견줄 수 없음
        code, text = self.run_main(*with_labels)
        self.assertEqual(code, 1)
        self.assertIn("index.json 을 견주지 못함", text)


if __name__ == "__main__":
    unittest.main()
