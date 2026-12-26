"""설계 문서 부록 나)의 기준 구현. 고친 것은 네 줄뿐이다: 생성기와 부록 가)를 불러오는 두 줄, 옛 계산을 가리키는 두 줄. 시험의 대조용이다."""
import numpy as np
import tango_chart_maker as g
import attack_oracle_a as A

KEEP_GAP_MS = 120                                        # Hell 밖: 이웃한 두 노트 시작 사이 최소 간격
PLAIN_MS = A.ATTACK_NO_RISE_MS - A.ATTACK_SHIFT_MS       # 덜 옮긴 자리 = 격자 노트 자리: 프레임 시각 − 11ms
legacy_refine_time = g.legacy_refine_time                       # 옛 계산법(고르기에만 쓴다)
legacy_refine_notes = g.legacy_refine_notes


def plain(t):
    return max(t - PLAIN_MS / 1000, 0.0)


def checked(a, ctx, t, melody, level=0):
    """규칙 2 -> (초, 이름표).  level 0: 새 시각 → 덜 옮긴 자리 → 프레임 시각 / 1: 덜 옮긴 자리 → 프레임 시각 / 2: 프레임 시각"""
    if level == 0:
        t1, lab = A.attack_time(ctx, t)
        if g.audible(a, t1, melody=melody):
            return t1, lab
    else:
        lab = "gap"
    if level <= 1:
        t2 = plain(t)
        if g.audible(a, t2, melody=melody):
            return t2, lab + ">plain"
    return float(t), lab + ">frame"


def refine_notes_attack(notes, a, ctx):
    """규칙 3·4.  notes = to_notes 가 쓴 프레임 시각 채보 -> (새 채보, 이름표 [(시작, 끝)])"""
    out, labels, prev = [], [], -10 ** 9
    for n in notes:
        for level in (0, 1, 2):
            t, lab = checked(a, ctx, n[0] / 1000, n[3] == "m", level)
            ms = int(round(t * 1000))
            if n[2]:
                te, lab_e = checked(a, ctx, n[2] / 1000, True, level)
                end = int(round(te * 1000))
            else:
                end, lab_e = 0, ""
            if ms - prev >= KEEP_GAP_MS and (not n[2] or end - ms >= g.REFINE_MIN_GAP_MS):
                break
        out.append([ms, n[1], end, *n[3:]])
        labels.append((lab, lab_e))
        prev = ms
    for cur, nxt in zip(out, out[1:]):
        if cur[2] and nxt[0] < cur[2]:
            cur[2] = nxt[0]
    return out, labels


def hell_notes_attack(a, ctx, hard_legacy, jump_new, end):
    """규칙 5.  hard_legacy = 옛 계산법으로 만든 박자 hard 채보(legacy_refine_notes(프레임 시각 채보, a)),
    jump_new = 새 박자 hard(= 리듬 점프) 채보, end = a["sound_end"]
    -> (새 Hell 채보, 이름표 [(시작, "")], 오늘의 Hell 채보(대조용))"""
    pb, fps = a["pb"], g.SR / g.HOP
    cand = []                                            # (점수, 옛 시각(초), 출처 0 = 박자 hard 노트 / 1 = 어택 봉우리, 노트 번호 또는 프레임 번호)
    for i, n in enumerate(hard_legacy):
        t = n[0] / 1000
        r = g.attack_rise(a, t)
        if r >= g.HELL_BASE_RISE:
            cand.append((10 + r, legacy_refine_time(a, t), 0, i))
    for k in range(g.HELL_PEAK, len(pb) - g.HELL_PEAK):
        if pb[k] >= g.HELL_MIN and pb[k] >= pb[k - g.HELL_PEAK:k + g.HELL_PEAK + 1].max():
            t = k / fps
            r = g.attack_rise(a, t)
            if r >= g.HELL_RISE:
                t2 = legacy_refine_time(a, t)
                if t2 != t:
                    cand.append((r, t2, 1, k))
    cand = [c for c in cand if g.audible(a, c[1])]
    cand.sort(reverse=True)                              # 네 값 모두 내림차순: 점수와 옛 시각이 같은 두 봉우리는 뒤 프레임이 먼저
    gap = g.HELL_GAP_MS / 1000
    kept_t, kept_src = [], []
    for _, t, src, ident in cand:
        i = int(np.searchsorted(kept_t, t))
        if (i > 0 and t - kept_t[i - 1] < gap) or (i < len(kept_t) and kept_t[i] - t < gap):
            continue
        kept_t.insert(i, t)
        kept_src.insert(i, (src, ident))
    keep = [j for j, t in enumerate(kept_t) if t < end]  # cut_tail 과 같다(옛 시각으로)
    kept_t, kept_src = [kept_t[j] for j in keep], [kept_src[j] for j in keep]
    fine, bars = a["fine"], a["pulses"][a["bar_phase"]::2]
    tags = []                                            # 종류·강박은 옛 시각으로(오늘과 같게)
    for t in kept_t:
        i = int(np.clip(np.searchsorted(fine, t) - 1, 0, len(fine) - 2))
        r = int(round((t - fine[i]) / (fine[i + 1] - fine[i]) * 4))
        if r >= 4:
            i, r = i + 1, 0
        tags.append(("p" if r == 0 else "h" if r == 2 else "q", r == 0 and float(np.min(np.abs(bars - fine[i]))) < 0.002))
    old_ms = [int(round(t * 1000)) for t in kept_t]
    new_ms, labs = [], []
    for src, ident in kept_src:
        if src == 0:
            new_ms.append(jump_new[ident][0])
            labs.append("base")
        else:
            t, lab = checked(a, ctx, ident / fps, False)
            new_ms.append(int(round(t * 1000)))
            labs.append(lab)
    use_old = [False] * len(old_ms)
    while True:                                          # 85ms 정리: 정수 ms, 한 번 훑어 찾은 쌍을 한꺼번에, 바뀐 노트가 없을 때까지
        cur = [old_ms[i] if use_old[i] else new_ms[i] for i in range(len(old_ms))]
        back = {j for i in range(1, len(cur)) if cur[i] - cur[i - 1] < g.HELL_GAP_MS for j in (i - 1, i) if not use_old[j]}
        if not back:
            break
        for j in back:
            use_old[j] = True
    labels = [("old(gap85)" if use_old[i] else labs[i], "") for i in range(len(labs))]
    mk = lambda times: [[ms, i % 2, 0, k, 1 if acc else 0] for i, (ms, (k, acc)) in enumerate(zip(times, tags))]  # noqa: E731
    return mk(cur), labels, mk(old_ms)


def final_check(notes, hell, frame_notes=None, where=""):
    """규칙 7.  어긋나면 ValueError.  frame_notes = 같은 채보의 프레임 시각 채보(Hell 은 None)"""
    lim = g.HELL_GAP_MS if hell else KEEP_GAP_MS
    for i, n in enumerate(notes):
        if frame_notes and bool(n[2]) != bool(frame_notes[i][2]):
            raise ValueError(f"{where} 노트 {i}: 긴 노트 여부가 프레임 시각 채보와 다르다")
        if n[0] < 0:
            raise ValueError(f"{where} 노트 {i}: 시각이 0 보다 작다 ({n[0]}ms)")
        if i and n[0] - notes[i - 1][0] < lim:
            raise ValueError(f"{where} 노트 {i}: 앞 노트와 {n[0] - notes[i - 1][0]}ms (최소 {lim}ms)")
        if n[2] and n[2] - n[0] < g.REFINE_MIN_GAP_MS:
            f = frame_notes[i] if frame_notes else None
            if not (f and f[2] and f[2] - f[0] < g.REFINE_MIN_GAP_MS):   # 프레임 시각에서 이미 40ms 보다 짧던 긴 노트(끝이 음악 끝에서 잘림)는 지금처럼 둔다
                raise ValueError(f"{where} 노트 {i}: 길게 누르기가 {n[2] - n[0]}ms (최소 {g.REFINE_MIN_GAP_MS}ms)")
    g.check_no_overlap(notes)
