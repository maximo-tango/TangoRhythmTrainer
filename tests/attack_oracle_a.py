"""설계 문서(2026-12-25-attack-time-design.md) 부록 가)의 기준 구현을 글자 그대로 옮긴 것. 시험의 대조용이다. 고치지 않는다."""
import numpy as np
import scipy.fft

ATTACK_SR = 22050
ATTACK_PB_HOP = 256            # pb 의 프레임 간격(생성기의 HOP, 11.6ms)
ATTACK_HOP = 32                # 세기 곡선의 간격 1.45ms
ATTACK_N_FFT = 256             # 11.6ms 창
ATTACK_BIN_LO, ATTACK_BIN_HI = 1, 59   # 86Hz ~ 5kHz
ATTACK_EXPO = 0.3
ATTACK_STEP_MS = 20.0
ATTACK_SMOOTH_MS = 6.0         # 세기 곡선 고르기: 앞뒤 2칸씩 5칸(7.3ms) 평균이 된다
ATTACK_LOOK_BACK_MS = 70.0
ATTACK_FRONT_MS = 3.0
ATTACK_TOP_MAX_MS = 80.0
ATTACK_HYST = 0.3
ATTACK_FRACTION = 0.35
ATTACK_MIN_STEP = 0.12
ATTACK_PB_MIN = 0.15           # 노트 자기 프레임을 봉우리로 볼 최소 세기
ATTACK_PB_NEAR = 2             # 자기 프레임이 봉우리가 아닐 때 옆 봉우리를 찾는 범위(프레임)
ATTACK_SNAP_MIN = 0.20         # 옆 프레임은 생성기가 노트를 붙이는 어택 봉우리일 때만 쓴다: 생성기의 SNAP_MIN ...
ATTACK_SNAP_PEAK = 3           # ... 과 SNAP_PEAK 와 같은 값이어야 한다
ATTACK_NO_RISE_MS = 28.0       # 오름을 못 찾은 노트와 격자 노트: 봉우리(자리) 앞 28ms
ATTACK_BAND_FAR_MS = 35.0      # 답의 한도: 봉우리 앞 35ms ...
ATTACK_BAND_NEAR_MS = 20.0     # ... ~ 20ms
ATTACK_SHIFT_MS = 17.0         # 77곡 전체의 가운데 자리를 지금과 같게 두는 상수
ATTACK_FPS = ATTACK_SR / ATTACK_HOP


def _attack_step(x, h):
    cs = np.concatenate([[0.0], np.cumsum(x)])
    k = np.arange(len(x))
    d = np.zeros(len(x))
    ok = (k >= h) & (k + h < len(x))
    d[ok] = (cs[k[ok] + 1 + h] - cs[k[ok] + 1] - cs[k[ok]] + cs[k[ok] - h]) / h
    return d


def attack_prepare(y, pb):
    y = np.asarray(y, dtype=np.float32)
    if len(y) < 4 * ATTACK_N_FFT:
        L = np.zeros(1)
    else:
        yp = np.pad(y, (ATTACK_N_FFT // 2, ATTACK_N_FFT // 2), mode="reflect")
        frames = np.lib.stride_tricks.sliding_window_view(yp, ATTACK_N_FFT)[::ATTACK_HOP]
        win = np.hanning(ATTACK_N_FFT + 1)[:-1].astype(np.float32)
        P = np.empty((len(frames), ATTACK_BIN_HI - ATTACK_BIN_LO), np.float32)
        for i in range(0, len(frames), 8192):
            X = scipy.fft.rfft(frames[i:i + 8192] * win, axis=1)[:, ATTACK_BIN_LO:ATTACK_BIN_HI]
            P[i:i + 8192] = X.real ** 2 + X.imag ** 2
        eps = 1e-4 * np.median(P, axis=0) + 1e-20
        L = ((P + eps) ** ATTACK_EXPO).sum(axis=1, dtype=np.float64)
    h = int(round(ATTACK_STEP_MS / 1000 * ATTACK_FPS))
    D = _attack_step(L, h)
    m = int(round(ATTACK_SMOOTH_MS / 2000 * ATTACK_FPS))
    cs = np.concatenate([[0.0], np.cumsum(L)])
    k = np.arange(len(L))
    lo, hi = np.maximum(k - m, 0), np.minimum(k + m + 1, len(L))
    ref = float(np.percentile(D, 99)) + 1e-12
    if not np.isfinite(ref):
        raise ValueError("attack_prepare: 세기 곡선에 유한하지 않은 값이 있다(음원에 NaN/inf 샘플)")
    return {"L": (cs[hi] - cs[lo]) / (hi - lo), "D": D, "h": h, "n": len(L), "ref": ref, "pb": np.asarray(pb, dtype=np.float64)}


def attack_frame_peak(pb, t):
    """어택 봉우리의 시각(초), 없으면 None.
    노트 자기 프레임에서 pb 가 0.15 이상이고 양옆 프레임보다 작지 않으면 그 프레임.
    아니면 앞뒤 2프레임 안에서, 생성기가 노트를 붙이는 어택 봉우리(pb 가 SNAP_MIN 이상이고 앞뒤 SNAP_PEAK 프레임 안에서 가장 큰 곳) 가운데
    가장 높은 것(높이가 같으면 뒤 프레임)."""
    k = int(round(t * ATTACK_SR / ATTACK_PB_HOP))
    if 1 <= k < len(pb) - 1 and pb[k] >= ATTACK_PB_MIN and pb[k] >= pb[k - 1] and pb[k] >= pb[k + 1]:
        return k * ATTACK_PB_HOP / ATTACK_SR
    best, bk = -1.0, None
    for j in range(max(ATTACK_SNAP_PEAK, k - ATTACK_PB_NEAR), min(len(pb) - ATTACK_SNAP_PEAK, k + ATTACK_PB_NEAR + 1)):
        if pb[j] >= ATTACK_SNAP_MIN and pb[j] >= pb[j - ATTACK_SNAP_PEAK:j + ATTACK_SNAP_PEAK + 1].max() and pb[j] >= best:
            best, bk = pb[j], j
    return None if bk is None else bk * ATTACK_PB_HOP / ATTACK_SR


def attack_locate(ctx, T):
    """봉우리 T(초) 앞에서 오름을 찾는다 -> 어택 시각(초), 못 찾으면 None"""
    L, D, n = ctx["L"], ctx["D"], ctx["n"]
    w0, w1 = T - ATTACK_LOOK_BACK_MS / 1000, T - ATTACK_FRONT_MS / 1000
    lo, hi = max(int(w0 * ATTACK_FPS), 1), min(int(w1 * ATTACK_FPS) + 1, n - 1)
    if hi - lo < 3:
        return None
    k = lo + int(np.argmax(D[lo:hi]))
    step = D[k]
    if step <= 0 or step < ATTACK_MIN_STEP * ctx["ref"]:   # 가장 센 계단이 오름이 아니거나 약하면 오름 없음
        return None
    seg = L[k:min(n, k + int(ATTACK_TOP_MAX_MS / 1000 * ATTACK_FPS) + 1)]
    run = np.maximum.accumulate(seg)
    stop = np.nonzero(seg < run - ATTACK_HYST * np.maximum(step, run - L[max(0, k - ctx["h"])]))[0]
    top = k + int(np.argmax(seg[:stop[0]] if len(stop) else seg))
    seg = L[min(k - 1, max(0, int(round(w0 * ATTACK_FPS)))):k + 1][::-1]
    run = np.minimum.accumulate(seg)
    stop = np.nonzero(seg > run + ATTACK_HYST * np.maximum(step, L[top] - run))[0]
    foot = k - int(np.argmin(seg[:stop[0]] if len(stop) else seg))
    if top - foot < 1 or L[top] <= L[foot]:
        return None
    thr = L[foot] + ATTACK_FRACTION * (L[top] - L[foot])
    seg = L[foot:top + 1]
    below = np.nonzero(seg < thr)[0]
    j = min(int(below[-1]) if len(below) else 0, len(seg) - 2)
    den = seg[j + 1] - seg[j]
    frac = (thr - seg[j]) / den if den > 0 else 0.0
    return (foot + j + min(max(frac, 0.0), 1.0)) / ATTACK_FPS


def attack_time(ctx, t):
    """규칙 1 -> (초, 이름표).  이름표: attack / far(앞 한도에 걸림) / near(뒤 한도에 걸림) / fallback(오름 못 찾음) / grid(쓸 봉우리 없음)"""
    T = attack_frame_peak(ctx["pb"], t)
    if T is None:
        x, lab = t - ATTACK_NO_RISE_MS / 1000, "grid"
    else:
        x = attack_locate(ctx, T)
        lo, hi = T - ATTACK_BAND_FAR_MS / 1000, T - ATTACK_BAND_NEAR_MS / 1000
        if x is None:
            x, lab = T - ATTACK_NO_RISE_MS / 1000, "fallback"
        elif x < lo:
            x, lab = lo, "far"
        elif x > hi:
            x, lab = hi, "near"
        else:
            lab = "attack"
    return max(float(x) + ATTACK_SHIFT_MS / 1000, 0.0), lab
