"""어택 시각 계산 시험이 함께 쓰는 만든 입력"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import tango_chart_maker as g

SR = g.SR
PF = g.SR / g.HOP             # pb 프레임/초 (86.13)
AF = g.SR / g.ATTACK_HOP      # 세기 곡선 칸/초 (689.06)


def tones(sec, onsets, amp=0.5, tau=0.25, freq=440.0):
    """onsets(초)마다 freq Hz 음이 amp 로 시작해 tau 초에 1/e 로 줄어드는 소리"""
    t = np.arange(int(sec * SR)) / SR
    y = np.zeros(len(t))
    for o in onsets:
        m = t >= o
        y[m] += amp * np.exp(-(t[m] - o) / tau) * np.sin(2 * np.pi * freq * (t[m] - o))
    return y.astype(np.float32)


def swells(sec, onsets, rise=0.12, amp=0.5, tau=0.25, freq=440.0):
    """tones 와 같되 음마다 rise 초에 걸쳐 천천히 커진 뒤 줄어든다 (느린 어택)"""
    t = np.arange(int(sec * SR)) / SR
    y = np.zeros(len(t))
    for o in onsets:
        m = t >= o
        u = t[m] - o
        y[m] += amp * np.minimum(u / rise, 1.0) * np.exp(-np.maximum(u - rise, 0.0) / tau) * np.sin(2 * np.pi * freq * u)
    return y.astype(np.float32)


def pb_with(n, peaks):
    """peaks = {프레임 번호: 높이}"""
    pb = np.zeros(n)
    for k, v in peaks.items():
        pb[k] = v
    return pb


def curve_ctx(L, pb, ref=None):
    """손으로 만든 세기 곡선 L 로 ctx 를 만든다 (고르게 하기는 하지 않는다)"""
    L = np.asarray(L, dtype=np.float64)
    h = int(round(g.ATTACK_STEP_MS / 1000 * AF))
    D = g._attack_step(L, h)
    r = float(np.percentile(D, 99)) + 1e-12 if ref is None else ref
    return {"L": L, "D": D, "h": h, "n": len(L), "ref": r, "pb": np.asarray(pb, dtype=np.float64)}


def ramp(n=600, start=300, length=10, height=10.0):
    """start 칸부터 length 칸 동안 0 에서 height 로 곧게 오르는 세기 곡선"""
    L = np.zeros(n)
    L[start:start + length] = np.linspace(0, height, length, endpoint=False)
    L[start + length:] = height
    return L


def flat_analysis(n, pb=None, hp=0.5, start=0.0, end=1e9, attack=None):
    """rms_hp 가 고른 분석: 곡 경계 안이면 어디서나 들린다"""
    return {"rms_hp": np.full(n, hp), "pb": np.zeros(n) if pb is None else pb,
            "sound_start": start, "sound_end": end, "attack": attack}


def random_curve(rng, n):
    """세기 곡선 다섯 가지 가운데 하나"""
    kind = int(rng.integers(0, 5))
    i = np.arange(n)
    if kind == 0:
        return np.cumsum(rng.normal(0, 1, n))
    if kind == 1:
        return np.exp(-i / rng.uniform(50, 2000)) * rng.uniform(1, 100) + rng.normal(0, rng.uniform(0, 0.01), n)
    if kind == 2:
        return np.abs(rng.normal(0, 1, n)) * rng.uniform(0, 5)
    if kind == 3:
        return np.repeat(rng.normal(0, 3, n // 20 + 1), 20)[:n]
    return -i * rng.uniform(0, 1) + np.sin(i / rng.uniform(2, 60)) * rng.uniform(0, 3)


def random_pb(rng, n):
    """봉우리가 드문드문 있는 pb. 높이가 같은 이웃 프레임도 섞는다"""
    pb = np.clip(rng.normal(0.05, 0.05, n), 0, None)
    for k in rng.choice(n, size=max(1, n // 6), replace=False):
        pb[k] = rng.uniform(0.1, 1.5)
        if k + 1 < n and rng.random() < 0.1:
            pb[k + 1] = pb[k]
    return pb


def random_analysis(rng, n_pb):
    """들리는 곳·조용한 곳·소리 없는 곳이 섞인 분석에 무작위 어택 곡선을 붙인 것"""
    hp = np.full(n_pb, 0.5)
    for _ in range(int(rng.integers(0, 4))):
        i = int(rng.integers(0, n_pb))
        hp[i:i + int(rng.integers(5, 60))] = rng.choice([0.0, 0.02, 0.05])
    pb = random_pb(rng, n_pb)
    dur = n_pb / PF
    a = {"rms_hp": hp, "pb": pb,
         "sound_start": float(rng.choice([0.0, rng.uniform(0.0, 1.0)])),
         "sound_end": float(rng.choice([1e9, rng.uniform(dur - 1.5, dur)]))}
    a["attack"] = curve_ctx(random_curve(rng, n_pb * 8), pb)
    return a


def random_frame_notes(rng, dur, tight=False):
    """프레임 시각 채보 [시작ms, 발, 끝ms, 종류, 강박]. tight 가 아니면 생성기처럼 150ms 이상 떨어져 있다"""
    notes, t = [], float(rng.uniform(0.0, 0.3))
    while t < dur - 1.0:
        gap = float(rng.uniform(0.03, 0.4) if tight else rng.uniform(0.15, 0.6))
        hold = rng.random() < 0.2
        end = t + gap * float(rng.choice([1.0, rng.uniform(0.05, 1.0)])) if hold else 0
        notes.append([int(round(t * 1000)), len(notes) % 2, int(round(end * 1000)) if hold else 0,
                      "m" if hold else str(rng.choice(["p", "h", "q", "s"])), int(rng.integers(0, 2))])
        t += gap
    return notes


FF = g.SR / g.FINE_HOP        # fine_slope 칸/초 (689.06)


def hell_analysis(peaks, n_pb=400, bump=3.0, back=15, start=0.0, end=1e9, fine=None):
    """Hell 시험용 분석. pb 봉우리마다 그 프레임 시각보다 back 칸(1.45ms) 앞에 fine_slope 봉우리를 둔다.
    그래서 옛 시각은 봉우리 − 21.8ms 이고, 세기 곡선이 평평해서 새 시각은 봉우리 − 11ms(fallback)다."""
    pb = pb_with(n_pb, peaks)
    slope = np.zeros(n_pb * 8)
    for k in peaks:
        c = int(round(k / PF * FF)) - back
        slope[c - 2:c + 3] = [bump * 0.3, bump * 0.7, bump, bump * 0.7, bump * 0.3]
    fine = np.arange(0, n_pb / PF, 0.5) if fine is None else np.asarray(fine, dtype=float)
    return {"pb": pb, "fine_slope": slope, "rms_hp": np.full(n_pb, 0.5), "sound_start": start, "sound_end": end,
            "fine": fine, "pulses": fine[0::2], "bar_phase": 0, "attack": curve_ctx(np.zeros(n_pb * 8), pb)}


def frame_ms(k):
    return int(round(k / PF * 1000))


def random_hell_case(rng, n_pb=1500):
    """(분석, 프레임 시각의 박자 hard 채보): 약한 어택·창 끝의 어택·조용한 구간·곡 끝이 섞여 있다"""
    a = random_analysis(rng, n_pb)
    slope = rng.normal(0, 0.01, n_pb * 8)
    peaks = [k for k in range(3, n_pb - 3) if a["pb"][k] >= 0.15]
    for k in peaks:
        if rng.random() < 0.85:
            c = int(round(k / PF * FF)) - int(rng.integers(-6, 26))
            if 3 <= c < len(slope) - 3:
                slope[c] = rng.choice([0.04, 0.06, 0.1, 0.5, 1.0, 3.0])
    a["fine_slope"] = slope
    fine = np.cumsum(rng.uniform(0.35, 0.55, int(n_pb / PF / 0.35)))
    fine = fine[fine < n_pb / PF - 0.5]
    a["fine"], a["bar_phase"] = fine, int(rng.integers(0, 2))
    a["pulses"] = fine[int(rng.integers(0, 2))::2]
    pre, last = [], -1.0
    for k in peaks:
        if k / PF - last >= 0.15 and rng.random() < 0.5:
            pre.append([frame_ms(k), len(pre) % 2, 0, "p", 0])
            last = k / PF
    return a, pre
