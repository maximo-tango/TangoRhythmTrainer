import hashlib
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))


def md5(b):
    return hashlib.md5(b).hexdigest()


class PickSourcesTest(unittest.TestCase):
    def test_source_then_fallback_then_missing(self):
        import regen_listed
        with tempfile.TemporaryDirectory() as t:
            src, songs = os.path.join(t, "src"), os.path.join(t, "songs")
            os.makedirs(os.path.join(src, "sub"))
            for sid in ("a", "b", "c"):
                os.makedirs(os.path.join(songs, sid))
            open(os.path.join(src, "sub", "A.mp3"), "wb").write(b"AAA")
            open(os.path.join(songs, "b", "audio.mp3"), "wb").write(b"BBB")
            open(os.path.join(songs, "c", "audio.mp3"), "wb").write(b"other")  # md5 다름
            lst = [{"id": i, "md5": md5(x)} for i, x in (("a", b"AAA"), ("b", b"BBB"), ("c", b"CCC"))]
            picked, missing = regen_listed.pick_sources(lst, src, songs)
            self.assertEqual([(s, fb) for s, _, fb in picked], [("a", False), ("b", True)])
            self.assertTrue(picked[0][1].endswith("A.mp3"))
            self.assertTrue(picked[1][1].endswith(os.path.join("b", "audio.mp3")))
            self.assertEqual(missing, ["c"])

    def test_same_md5_prefers_recorded_source_name(self):
        import regen_listed
        with tempfile.TemporaryDirectory() as t:
            src, songs = os.path.join(t, "src"), os.path.join(t, "songs")
            os.makedirs(src)
            os.makedirs(songs)
            for name in ("01 copy.mp3", "Real Name.mp3"):  # 같은 음원이 이름만 달리 두 개
                open(os.path.join(src, name), "wb").write(b"SAME")
            lst = [{"id": "x", "md5": md5(b"SAME"), "source": "Real Name.mp3"}]
            picked, _ = regen_listed.pick_sources(lst, src, songs)
            self.assertEqual(os.path.basename(picked[0][1]), "Real Name.mp3")


class GeneratorCommandTest(unittest.TestCase):
    def test_labels_dir_is_passed_on(self):
        import regen_listed
        self.assertEqual(regen_listed.generator_command("gen.py", ["a.mp3", "b.mp3"], "out"),
                         [sys.executable, "gen.py", "a.mp3", "b.mp3", "--out", "out"])
        self.assertEqual(regen_listed.generator_command("gen.py", ["a.mp3"], "out", "lab")[-2:], ["--labels-dir", os.path.abspath("lab")])


if __name__ == "__main__":
    unittest.main()
