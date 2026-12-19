import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import edits_compare as ec  # noqa: E402

GRID = {"slots": [[0, 0], [250, 1], [500, 2], [750, 3], [1000, 0], [1250, 1], [1500, 2], [1750, 3]]}


def notes(*ts):
    return [[t, 0, t, 0, 0] for t in ts]


def edits(ts, reviewed, n):
    return {"reviewed": reviewed, "notes": list(ts), "chart_notes": n}


class T(unittest.TestCase):
    def test_counts_inside_reviewed_only(self):
        chart = notes(0, 500, 1000, 1500)
        r = ec.compare_one(edits([0, 500], [[0, 600]], 4), chart, GRID)
        self.assertEqual((r["hit"], r["extra"], r["missing"]), (2, 0, 0))
        self.assertEqual(r["warn"], [])

    def test_boundary_note_counted_once(self):
        # 구간 끝 600 바로 밖(620)의 생성 노트와 안(590)의 정답이 짝: 한 번만 맞음.
        r = ec.compare_one(edits([590], [[0, 600]], 1), notes(620), GRID)
        self.assertEqual((r["hit"], r["extra"], r["missing"]), (1, 0, 0))
        # 반대: 생성 노트가 안(590), 정답이 밖(620)에 있어도 한 번만.
        r = ec.compare_one(edits([620], [[0, 600]], 1), notes(590), GRID)
        self.assertEqual((r["hit"], r["extra"], r["missing"]), (1, 0, 0))
        # 구간 밖에서 짝 없는 생성 노트는 세지 않는다.
        r = ec.compare_one(edits([], [[0, 600]], 1), notes(620), GRID)
        self.assertEqual((r["hit"], r["extra"], r["missing"]), (0, 0, 0))

    def test_extra_missing_by_q(self):
        chart = notes(0, 260, 500)  # 260 은 정답 없음(q=1 남음)
        r = ec.compare_one(edits([0, 500, 750], [[0, 1000]], 3), chart, GRID)
        self.assertEqual((r["hit"], r["extra"], r["missing"]), (2, 1, 1))
        self.assertEqual(r["by_q"][1]["extra"], 1)
        self.assertEqual(r["by_q"][3]["missing"], 1)
        self.assertAlmostEqual(r["precision"], 2 / 3)
        self.assertAlmostEqual(r["recall"], 2 / 3)

    def test_half_slot_note_counted_as_h(self):
        # 두 칸(0, 250) 가운데 125 의 정답은 '가는 칸'(h) 빠짐으로 센다
        r = ec.compare_one(edits([125], [[0, 200]], 1), notes(), GRID)
        self.assertEqual(r["missing"], 1)
        self.assertEqual(r["by_q"]["h"]["missing"], 1)

    def test_chart_mismatch_warns(self):
        r = ec.compare_one(edits([0], [[0, 600]], 99), notes(0), GRID)
        self.assertTrue(r["warn"])

    def test_no_grid_unknown_q(self):
        r = ec.compare_one(edits([], [[0, 600]], 1), notes(0), None)
        self.assertEqual(r["extra"], 1)
        self.assertEqual(r["by_q"]["?"]["extra"], 1)


if __name__ == "__main__":
    unittest.main()
