import contextlib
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


def put(folder, charts, level=1.0):
    for key, notes in charts.items():
        sid, mode = key.split(".")
        os.makedirs(os.path.join(folder, sid), exist_ok=True)
        with open(os.path.join(folder, sid, mode + ".json"), "w", encoding="utf-8") as f:
            json.dump({"version": 1, "mode": mode, "bpm": 60.0, "notes": notes}, f)
    with open(os.path.join(folder, "index.json"), "w", encoding="utf-8") as f:
        json.dump({"version": 1, "songs": [{"id": "s", "level": {"beat": level, "musical": 1.2}}]}, f)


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
        with open(os.path.join(self.labels, "s.json"), "w", encoding="utf-8") as f:
            json.dump(LABELS, f)
        self.ref = reference(self.new)
        self.ref_path = os.path.join(t, "ref.json")
        with open(self.ref_path, "w", encoding="utf-8") as f:
            json.dump(self.ref, f)

    def tearDown(self):
        self.tmp.cleanup()

    def run_main(self, *extra):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = attack_compare.main([self.new, "--reference", self.ref_path, "--songs", self.songs, *extra])
        return code, out.getvalue()

    def test_equal(self):
        res = attack_compare.compare(self.new, self.ref, self.songs, self.labels)
        self.assertEqual((res["charts"], res["notes"], res["missing"]), (2, 4, []))
        self.assertEqual((res["structure"], res["start"], res["end"], res["label"]), (0, 0, 0, 0))
        self.assertEqual(sorted(res["shifts"]), [-10, -10, 3, 3])
        code, text = self.run_main("--labels-dir", self.labels)
        self.assertEqual(code, 0)
        self.assertIn("기준 채보와 같다", text)
        self.assertIn("s beat 1.0 → 1.01", text)

    def test_labels_are_skipped_without_a_folder(self):
        self.assertIsNone(attack_compare.compare(self.new, self.ref, self.songs)["label"])
        self.assertEqual(self.run_main()[0], 0)

    def test_differences_are_counted(self):
        put(self.new, {"s.beat": [[991, 0, 0, "p", 1], [1503, 1, 0, "h", 0]], "s.musical": [[990, 0, 1499, "m", 1], [1503, 0, 0, "p", 0]]})
        with open(os.path.join(self.labels, "s.json"), "w", encoding="utf-8") as f:
            json.dump({"beat": [["attack", ""], ["near", ""]], "musical": LABELS["musical"]}, f)
        res = attack_compare.compare(self.new, self.ref, self.songs, self.labels)
        self.assertEqual((res["start"], res["end"], res["label"], res["structure"], res["max_ms"]), (1, 1, 1, 1, 4))
        self.assertEqual(self.run_main("--labels-dir", self.labels)[0], 1)

    def test_missing_chart_and_missing_labels(self):
        os.remove(os.path.join(self.new, "s", "musical.json"))
        os.remove(os.path.join(self.labels, "s.json"))
        res = attack_compare.compare(self.new, self.ref, self.songs, self.labels)
        self.assertEqual((res["missing"], res["label"]), (["s.musical"], 1))
        self.assertEqual(self.run_main()[0], 1)

    def test_refuses_without_mutagen(self):
        with mock.patch.object(attack_compare, "versions", return_value={k: None if k == "mutagen" else "1" for k in attack_compare.LIBS}):
            code, text = self.run_main()
        self.assertEqual(code, 2)
        self.assertIn("mutagen", text)

    def test_index_changes(self):
        self.assertEqual(attack_compare.level_changes(self.new, self.songs), [("s", "beat", 1.0, 1.01)])
        self.assertEqual(attack_compare.other_index_changes(self.new, self.songs), [])
        with open(os.path.join(self.new, "index.json"), "w", encoding="utf-8") as f:
            json.dump({"version": 1, "songs": [{"id": "s", "level": {"beat": 1.0, "musical": 1.2}, "bpm": 61.0}]}, f)
        self.assertEqual(attack_compare.other_index_changes(self.new, self.songs), ["s"])


if __name__ == "__main__":
    unittest.main()
