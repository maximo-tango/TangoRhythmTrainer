"""손으로 친 박자(taps.json)와 채보를 견준다. 가장 잘 맞는 이동량(0~200ms)을 찾아 뺀 뒤 모드별로 낸다.

  python tools/taps_compare.py <taps.json> <song_dir>

taps.json: {"from_ms","to_ms","taps":[[시각, 발, 끝시각], ...]}. song_dir: songs/<id> (beat.json 등이 있는 곳).
출력: 이동량, 모드별 정밀도·재현율·시각 차이(노트-탭) 중앙값·표준편차.
"""
import json
import os
import sys

import numpy as np

MODES = ("beat", "beat_hard", "musical", "hell", "jump")
WIN = 80  # 짝짓기 허용 차이(ms)


def match(a, b, win=WIN):
    """가까운 순으로 일대일 짝짓기. [(i, j)]"""
    pairs = sorted((abs(x - y), i, j) for i, x in enumerate(a) for j, y in enumerate(b) if abs(x - y) <= win)
    ua, ub, out = set(), set(), []
    for _, i, j in pairs:
        if i in ua or j in ub:
            continue
        ua.add(i)
        ub.add(j)
        out.append((i, j))
    return out


def best_shift(note_ts, taps, lo=0, hi=200, step=5):
    """탭 시각에서 shift 를 뺐을 때 짝이 가장 많은(같으면 차이 절대값 합이 작은) shift."""
    best = None
    for s in range(lo, hi + 1, step):
        m = match(note_ts, taps - s)
        cost = sum(abs(note_ts[i] - (taps[j] - s)) for i, j in m)
        key = (len(m), -cost)
        if best is None or key > best[0]:
            best = (key, s)
    return best[1]


def stats(note_ts, taps, shift):
    t = taps - shift
    m = match(note_ts, t)
    off = np.array([note_ts[i] - t[j] for i, j in m]) if m else np.array([0.0])
    return {
        "notes": len(note_ts), "taps": len(taps), "hits": len(m),
        "precision": len(m) / len(note_ts) if len(note_ts) else 0.0,
        "recall": len(m) / len(taps) if len(taps) else 0.0,
        "offset_median_ms": float(np.median(off)), "offset_sd_ms": float(off.std()),
    }


def main(argv=None):
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print(__doc__)
        sys.exit(2)
    with open(argv[0], encoding="utf-8") as f:
        T = json.load(f)
    lo, hi = T["from_ms"], T["to_ms"]
    taps = np.array([t[0] for t in T["taps"]], float)
    charts = {}
    for m in MODES:
        p = os.path.join(argv[1], m + ".json")
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                charts[m] = np.array([n[0] for n in json.load(f)["notes"] if lo <= n[0] <= hi], float)
    if not charts:
        print("채보 파일이 없습니다:", argv[1])
        sys.exit(1)
    # 이동량은 모드마다 따로 찾지 않고, 모드별 최적 이동량의 중앙값 하나로 모두 견준다
    shifts = {m: best_shift(ts, taps) for m, ts in charts.items() if len(ts)}
    shift = int(np.median(list(shifts.values()))) if shifts else 0
    print(f"taps {len(taps)} ({lo}-{hi}ms)  모드별 최적 이동량 {shifts}  → 사용 {shift}ms")
    for m, ts in charts.items():
        s = stats(ts, taps, shift)
        print(f"{m:10s} 노트 {s['notes']:4d} 탭 {s['taps']:4d} 맞음 {s['hits']:4d}  정밀도 {s['precision']:.2f} 재현율 {s['recall']:.2f}  "
              f"시각차 중앙값 {s['offset_median_ms']:+.1f}ms 표준편차 {s['offset_sd_ms']:.1f}ms")


if __name__ == "__main__":
    main()
