"""고친 파일(edits.json)과 생성기 채보를 검토 구간 안에서 견줘 맞음·남음·빠짐을 칸 종류(q)별로 센다.

  python tools/edits_compare.py <edits 파일·폴더...> [--songs songs]

edits 파일: edits/<id>.<mode>.edits.json. 채보는 <songs>/<id>/<mode>.json, 칸 종류는 <songs>/<id>/grid.json
(없으면 안내 후 q 를 '?' 로 센다).

규칙
- 생성 노트와 정답 노트를 ±40ms 안에서 가까운 순으로 일대일 짝짓는다.
  짝짓기는 검토 구간을 양쪽 40ms 넓힌 범위의 생성 노트로 하므로 구간 끝에 걸친 노트도 짝을 찾는다.
- 경계: 짝이 있으면 둘 중 하나라도 구간 안이면 '맞음' 한 번으로 센다(한쪽만 밖이어도 남음+빠짐 두 번이 되지 않는다).
  짝이 없는 생성 노트는 구간 안일 때만 '남음', 짝이 없는 정답 노트는 구간 안일 때만 '빠짐'. 구간 밖의 짝 없는 노트는 세지 않는다.
- 칸 종류 q: 그 노트 시각에 가장 가까운 grid.slots 의 q. 정밀도 = 맞음/(맞음+남음), 재현율 = 맞음/(맞음+빠짐).
"""
import argparse
import glob
import json
import os
import sys

WIN = 40  # 짝짓기 허용 차이(ms)


def _inside(t, reviewed):
    return any(a <= t <= b for a, b in reviewed)


def _q_of(t, grid):
    slots = (grid or {}).get("slots")
    if not slots:
        return "?"
    best = min(slots, key=lambda s: abs(s[0] - t))
    gaps = sorted(b[0] - a[0] for a, b in zip(slots, slots[1:]))
    med = gaps[len(gaps) // 2] if gaps else 0
    # 두 칸 사이 가운데쯤(가장 가까운 칸에서 칸 간격의 1/4 넘게 떨어짐)이면 편집 화면의 '가는 칸'
    if med and abs(best[0] - t) > med / 4:
        return "h"
    return best[1]


def _ratio(a, b):
    return a / b if b else None


def compare_one(edits, chart_notes, grid, win_ms=WIN):
    reviewed = [tuple(r) for r in edits.get("reviewed", [])]
    truth = sorted(edits.get("notes", []))
    gen = sorted(n[0] for n in chart_notes if any(a - win_ms <= n[0] <= b + win_ms for a, b in reviewed))
    pairs = sorted((abs(g - t), i, j) for i, g in enumerate(gen) for j, t in enumerate(truth) if abs(g - t) <= win_ms)
    ug, ut, matched = set(), set(), []
    for _, i, j in pairs:
        if i in ug or j in ut:
            continue
        ug.add(i)
        ut.add(j)
        matched.append((i, j))
    hit = sum(1 for i, j in matched if _inside(gen[i], reviewed) or _inside(truth[j], reviewed))
    by_q = {}

    def bump(q, key):
        by_q.setdefault(q, {"extra": 0, "missing": 0})[key] += 1

    extra = missing = 0
    for i, g in enumerate(gen):
        if i not in ug and _inside(g, reviewed):
            extra += 1
            bump(_q_of(g, grid), "extra")
    for j, t in enumerate(truth):
        if j not in ut and _inside(t, reviewed):
            missing += 1
            bump(_q_of(t, grid), "missing")
    warn = []
    want = edits.get("chart_notes")
    if want is not None and want != len(chart_notes):
        warn.append(f"채보 노트 수가 달라요(고칠 때 {want}개, 지금 {len(chart_notes)}개) - 다른 채보로 만든 파일일 수 있어요")
    return {"hit": hit, "extra": extra, "missing": missing,
            "precision": _ratio(hit, hit + extra), "recall": _ratio(hit, hit + missing),
            "by_q": by_q, "warn": warn}


def _collect(paths):
    out = []
    for p in paths:
        if os.path.isdir(p):
            out += sorted(glob.glob(os.path.join(p, "*.edits.json")))
        else:
            out.append(p)
    return out


def _pct(x):
    return "  -  " if x is None else f"{x * 100:5.1f}%"


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="edits.json 과 생성 채보 비교")
    ap.add_argument("paths", nargs="+", help="edits 파일 또는 폴더")
    ap.add_argument("--songs", default="songs")
    a = ap.parse_args(argv)
    tot = {"hit": 0, "extra": 0, "missing": 0}
    tot_q = {}
    print(f"{'곡.모드':36} {'맞음':>5} {'남음':>5} {'빠짐':>5} {'정밀도':>7} {'재현율':>7}")
    for f in _collect(a.paths):
        with open(f, encoding="utf-8") as fh:
            e = json.load(fh)
        sid, mode = e.get("song"), e.get("mode")
        name = f"{sid}.{mode}"
        cp = os.path.join(a.songs, str(sid), f"{mode}.json")
        if not os.path.exists(cp):
            print(f"{name:36} 채보 없음: {cp}")
            continue
        with open(cp, encoding="utf-8") as fh:
            chart = json.load(fh)["notes"]
        gp = os.path.join(a.songs, str(sid), "grid.json")
        grid = None
        if os.path.exists(gp):
            with open(gp, encoding="utf-8") as fh:
                grid = json.load(fh)
        else:
            print(f"  ({sid}: grid.json 이 없어 칸 종류 q 를 알 수 없어요 - '?' 로 셉니다)")
        r = compare_one(e, chart, grid)
        print(f"{name:36} {r['hit']:5d} {r['extra']:5d} {r['missing']:5d} {_pct(r['precision']):>7} {_pct(r['recall']):>7}")
        for w in r["warn"]:
            print(f"  경고: {w}")
        for k in tot:
            tot[k] += r[k]
        for q, d in r["by_q"].items():
            t = tot_q.setdefault(q, {"extra": 0, "missing": 0})
            t["extra"] += d["extra"]
            t["missing"] += d["missing"]
    h, x, m = tot["hit"], tot["extra"], tot["missing"]
    print(f"{'합계':36} {h:5d} {x:5d} {m:5d} {_pct(_ratio(h, h + x)):>7} {_pct(_ratio(h, h + m)):>7}")
    for q in sorted(tot_q, key=str):
        print(f"  q={q}: 남음 {tot_q[q]['extra']}, 빠짐 {tot_q[q]['missing']}")


if __name__ == "__main__":
    main()
