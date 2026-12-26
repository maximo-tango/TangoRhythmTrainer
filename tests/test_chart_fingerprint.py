import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools"))
import chart_fingerprint

SONGS = os.path.join(ROOT, "songs")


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
        for sid in ("a-song", "b-song"):                                         # 채보가 아닌 파일은 보지 않는다
            with open(os.path.join(t, sid, "grid.json"), "w", encoding="utf-8") as f:
                json.dump({"version": 1, "beats": [0.5, 1.0]}, f)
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

    def test_songs_by_id_and_modes_by_name_whatever_order_the_folder_gives(self):
        with tempfile.TemporaryDirectory() as t:
            for mode in ("musical", "jump", "hell", "beat_hard", "beat"):
                write(t, "x", mode, [[1, 0, 0, "p", 0]])
            write(t, "a", "beat", [])
            real = os.listdir
            with mock.patch.object(chart_fingerprint.os, "listdir", side_effect=lambda p: sorted(real(p), reverse=True)):
                rows = chart_fingerprint.chart_lines(t)
            self.assertEqual([r[:2] for r in rows],
                             [("a", "beat"), ("x", "beat"), ("x", "beat_hard"), ("x", "hell"), ("x", "jump"), ("x", "musical")])

    @unittest.skipUnless(os.path.isdir(SONGS), "songs/ 가 없다")
    def test_published_charts_match_their_index(self):
        """공개된 채보 파일과 곡 목록(index.json)이 서로 맞는가: 목록에 적힌 채보가 모두 있고, 노트 수가 같고, 목록에 없는 채보가 없다.
        (지문 값 자체는 여기에 못박지 않는다. 곡을 더하거나 채보를 바꿀 때마다 달라지는 값이다. tools/chart_fingerprint.py 의 설명글에 적어 둔다)"""
        with open(os.path.join(SONGS, "index.json"), encoding="utf-8") as f:
            songs = json.load(f)["songs"]
        listed = {(s["id"], mode): n for s in songs for mode, n in s["notes"].items()}
        self.assertEqual({(s["id"], mode) for s in songs for mode in s["modes"]}, set(listed))
        rows = chart_fingerprint.chart_lines(SONGS)
        self.assertEqual({(sid, mode): n for sid, mode, n, _ in rows}, listed)
        self.assertEqual(chart_fingerprint.fingerprint(SONGS)[1:], (len(listed), sum(listed.values())))

    def run_main(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = chart_fingerprint.main(list(args))
        return code, out.getvalue()

    def test_command(self):
        with tempfile.TemporaryDirectory() as t:
            self.make(t)
            code, text = self.run_main(t)
            self.assertEqual(code, 0)
            self.assertTrue(text.startswith("fa4c32c5347833ccb17652231421456c98bf0742f33920fe332e70f39b3dfa28  채보 5개 · 노트 5개"), text)

    def test_command_says_so_when_there_is_nothing_to_count(self):
        with tempfile.TemporaryDirectory() as t:
            code, text = self.run_main(os.path.join(t, "없는 폴더"))
            self.assertEqual(code, 2)
            self.assertIn("폴더가 없다", text)
            self.make(t)
            code, text = self.run_main(os.path.join(t, "a-song"))                # 곡 하나의 폴더를 잘못 준 경우
            self.assertEqual(code, 2)
            self.assertIn("채보를 찾지 못했다", text)


if __name__ == "__main__":
    unittest.main()
