import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))

FPS = 86  # 1초 86프레임 (SR 22050 / HOP 256)


def synth():
    """0~2초 rms_hp 0.2, 2~4초 0.01 (rms 도 같은 모양)"""
    hp = np.concatenate([np.full(FPS * 2, 0.2), np.full(FPS * 2, 0.01)])
    return hp, hp.copy()


class NoteFlagsTest(unittest.TestCase):
    def test_note_flags(self):
        import chart_audit
        hp, rms = synth()
        self.assertEqual(chart_audit.note_flags(hp, rms, 1000), (False, False))
        self.assertEqual(chart_audit.note_flags(hp, rms, 3000), (True, True))

    def test_loud_just_after_note_counts_as_audible(self):
        import chart_audit
        hp, rms = synth()
        # 2.0초 경계 바로 앞 노트: 뒤 120ms 안에 조용한 구간만 있으면 inaudible, 앞 30ms 안에 큰 소리가 있으면 audible
        self.assertFalse(chart_audit.note_flags(hp, rms, 2020)[0])
        self.assertTrue(chart_audit.note_flags(hp, rms, 2300)[0])


if __name__ == "__main__":
    unittest.main()
