import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools"))
import chart_fingerprint

SONGS = os.path.join(ROOT, "songs")
TODAY = "c271c679a1b686dcc9e831a3e54c992e13be7a18a740ff9c4439f3b0e53f4b95"   # 2026-12-21 에 공개된 77곡


def write(folder, sid, mode, notes, **extra):
    os.makedirs(os.path.join(folder, sid), exist_ok=True)
    with open(os.path.join(folder, sid, mode + ".json"), "w", encoding="utf-8") as f:
        json.dump({"version": 1, "mode": mode, "bpm": 60.0, "notes": notes, **extra}, f)


class FingerprintTest(unittest.TestCase):
    def make(self, t):
        write(t, "b-song", "beat", [[1000, 0, 0, "p", 1], [1500, 1, 1900, "m", 0]])
        write(t, "b-song", "hell", [[990, 0, 0, "q", 0]])
        write(t, "a-song", "musical", [[5, 0, 400, "m", 1]])
        write(t, "a-song", "beat", [[5, 0, 0, "p", 0]])
        write(t, "a-song", "beat_hard", [])
        with open(os.path.join(t, "index.json"), "w", encoding="utf-8") as f:
            f.write("{}")

    def test_small_folder(self):
        with tempfile.TemporaryDirectory() as t:
            self.make(t)
            self.assertEqual([r[:3] for r in chart_fingerprint.chart_lines(t)],
                             [("a-song", "beat", 1), ("a-song", "beat_hard", 0), ("a-song", "musical", 1), ("b-song", "beat", 2), ("b-song", "hell", 1)])
            self.assertEqual(chart_fingerprint.fingerprint(t), ("fa4c32c5347833ccb17652231421456c98bf0742f33920fe332e70f39b3dfa28", 5, 5))

    def test_only_the_note_lists_count(self):
        with tempfile.TemporaryDirectory() as t:
            self.make(t)
            before = chart_fingerprint.fingerprint(t)
            write(t, "b-song", "hell", [[990, 0, 0, "q", 0]], bpm=99.9)          # bpm 만 다름
            self.assertEqual(chart_fingerprint.fingerprint(t), before)
            write(t, "b-song", "hell", [[991, 0, 0, "q", 0]])                    # 노트 1ms
            self.assertNotEqual(chart_fingerprint.fingerprint(t)[0], before[0])

    @unittest.skipUnless(os.path.isdir(SONGS), "songs/ 가 없다")
    def test_published_songs(self):
        fp, charts, notes = chart_fingerprint.fingerprint(SONGS)
        self.assertEqual((charts, notes), (231, 69643))
        self.assertEqual(fp, TODAY)


if __name__ == "__main__":
    unittest.main()
