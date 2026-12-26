"""한 키 탭 기록(짧게 = 점, 길게 = 선)에서 선 구간을 뽑아 meta.json 의 "lines" 모양으로 찍는다.

  python tools/taps_lines.py taps/녹음파일.json 곡폴더

기록마다의 늦음(가까운 어택과의 차이의 가운데값)을 빼고, 이어진 선을 한 구간으로 묶는다. meta.json 은 고치지 않는다: 보고 붙인다.
선의 시작이 걸음에서 많이 벗어나 있으면(곡의 걸음이 어긋났을 수 있다) 알려 준다."""
import json
import os
import sys

import numpy as np

HOLD_MS = 450       # 이 이상 누른 것이 선
EARLY_S = 0.2       # 걸음보다 이만큼까지 일찍 누른 것도 그 걸음의 선
LATE_S = 0.35       # 손을 조금 늦게 떼어 다음 걸음에 걸친 것은 그 걸음의 선으로 보지 않는다
LIFT_S = 0.6        # 손가락은 소리보다 일찍 뗀다: 뗀 뒤 이 안에 다음 누름이 있으면 거기까지 이어진 것으로 본다


def delay(taps, attacks):
    d = [t[0] / 1000 - attacks[int(np.argmin(np.abs(attacks - t[0] / 1000)))] for t in taps]
    d = [x for x in d if abs(x) < 0.15]
    return float(np.median(d)) if d else 0.0


def ranges(taps, late):
    """[[누름ms, 발, 뗌ms], ...] → [(시작초, 끝초)]"""
    taps = sorted(taps)
    out = []
    for i, (t0, _, t1) in enumerate(taps):
        if t1 - t0 < HOLD_MS:
            continue
        end = max(t0 / 1000 + 2 * EARLY_S, t1 / 1000 - LATE_S + EARLY_S)  # 뒤에 이어진 누름이 없으면 뗀 때까지
        if i + 1 < len(taps) and taps[i + 1][0] - t1 < LIFT_S * 1000:
            end = taps[i + 1][0] / 1000
        a, b = t0 / 1000 - late - EARLY_S, end - late - EARLY_S
        if out and a - out[-1][1] < 0.05:
            out[-1] = (out[-1][0], b)
        else:
            out.append((a, b))
    return [(max(0.0, a), b) for a, b in out]


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print(__doc__)
        return 2
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    with open(argv[0], encoding="utf-8") as f:
        taps = json.load(f)["taps"]
    with open(os.path.join(argv[1], "grid.json"), encoding="utf-8") as f:
        g = json.load(f)
    late = delay(taps, np.array([a[0] for a in g["attacks"]]) / 1000)
    r = ranges(taps, late)
    pulses = np.array(g["pulses"]) / 1000
    step = float(np.median(np.diff(pulses)))
    starts = np.array([t[0] / 1000 - late for t in taps if t[2] - t[0] >= HOLD_MS])
    off = float(np.mean([np.min(np.abs(pulses - s)) > step / 4 for s in starts])) if len(starts) else 0.0
    fmt = lambda s: f"{int(s // 60)}:{s % 60:05.2f}"  # noqa: E731
    print(f"늦음 {late * 1000:.0f}ms · 선 {len(starts)}개 → 구간 {len(r)}개")
    if off > 0.2:
        print(f"! 선 시작의 {off * 100:.0f}%가 걸음과 걸음 사이에 있다. 곡의 걸음 자리가 어긋났을 수 있으니 옮기기 전에 확인한다")
    print('"lines_only": true, "lines": ' + json.dumps([[fmt(a), fmt(b)] for a, b in r]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
