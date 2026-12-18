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

    def test_window_reaches_120ms_ahead_and_only_30ms_back(self):
        import chart_audit
        # 조용 -> 큰 소리 (2.0초부터): 1950ms 노트는 뒤 120ms 안에 큰 소리가 있어 audible
        quiet_loud = np.concatenate([np.full(FPS * 2, 0.01), np.full(FPS * 2, 0.2)])
        self.assertFalse(chart_audit.note_flags(quiet_loud, quiet_loud, 1950)[0])
        # 2000ms 보다 120ms 넘게 앞(1850ms): 창이 [1820,1970] 이라 큰 소리가 안 닿음 -> inaudible
        self.assertTrue(chart_audit.note_flags(quiet_loud, quiet_loud, 1850)[0])
        # 큰 소리 -> 조용 (2.0초에 끝남): 노트가 끝난 지 100ms 뒤(2100ms)면 창 [2070,2220] 에 큰 소리 없음 -> inaudible
        hp, rms = synth()
        self.assertTrue(chart_audit.note_flags(hp, rms, 2100)[0])
        # 끝난 지 20ms 뒤(2020ms)는 앞 30ms 안이라 audible
        self.assertFalse(chart_audit.note_flags(hp, rms, 2020)[0])


if __name__ == "__main__":
    unittest.main()
