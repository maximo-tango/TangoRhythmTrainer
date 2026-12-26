import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = os.path.join(HERE, "..", "docs", "superpowers", "specs", "2026-12-25-attack-time-design.md")
B_CHANGES = (("from common import g\n", "import tango_chart_maker as g\n"),
             ("import ref_impl_nc as A\n", "import attack_oracle_a as A\n"),
             ("legacy_refine_time = g.refine_time ", "legacy_refine_time = g.legacy_refine_time "),
             ("legacy_refine_notes = g.refine_notes", "legacy_refine_notes = g.legacy_refine_notes"))


def body(name):
    """대조용 파일에서 첫 줄(설명)을 뺀 나머지"""
    with open(os.path.join(HERE, name), encoding="utf-8") as f:
        text = f.read()
    return text[text.index("\n") + 1:].rstrip("\n")


@unittest.skipUnless(os.path.exists(SPEC), "설계 문서가 이 작업 폴더에 없다")
class OracleEqualsSpecTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(SPEC, encoding="utf-8") as f:
            cls.blocks = re.findall(r"```python\n(.*?)\n```", f.read(), flags=re.S)

    def test_the_spec_has_two_code_blocks(self):
        self.assertEqual(len(self.blocks), 2)

    def test_appendix_a_is_copied_verbatim(self):
        self.assertEqual(body("attack_oracle_a.py"), self.blocks[0])

    def test_appendix_b_differs_in_four_lines_only(self):
        want = self.blocks[1]
        for old, new in B_CHANGES:
            self.assertEqual(want.count(old), 1, old)
            want = want.replace(old, new)
        self.assertEqual(body("attack_oracle_b.py"), want)


if __name__ == "__main__":
    unittest.main()
