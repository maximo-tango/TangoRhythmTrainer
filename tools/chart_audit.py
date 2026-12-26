"""채보 확인 도구: 노트마다 그 자리 소리를 재서 '들리지 않는 곳 노트'를 센다.

사용:
  python tools/chart_audit.py <songs_dir> [--json out.json]
  python tools/chart_audit.py <songs_dir> --compare <other_songs_dir>

- inaudible: 노트 앞 30ms~뒤 120ms 의 rms_hp 최대 < AUDIBLE_RMS (들림 판정 규칙 1)
- quiet: 노트 앞 50ms~뒤 100ms 의 rms 평균 < QUIET_RMS (예전 audit 정의)
rms_hp = 250Hz 고역 통과한 소리의 프레임 RMS ÷ 원래 소리 RMS 의 95백분위 (생성기의 analyze 와 같은 식).
"""
import argparse
import hashlib
import json
import os
import sys

import numpy as np

SR, HOP = 22050, 256
MODES = ("beat", "beat_hard", "musical", "hell", "jump")
AUDIBLE_RMS = 0.0316  # -30dB
QUIET_RMS = 0.10  # -20dB
HP_CUTOFF = 250
COUNT_CHANGE_PCT = 5.0  # 노트 수가 이만큼(%) 넘게 바뀐 곡을 따로 적는다

_here = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_here)


def _gen():
    """생성기(tango_chart_maker)를 늦게 불러온다. chart_level·gapless_skip 의 기준."""
    if _ROOT not in sys.path:
        sys.path.insert(0, _ROOT)
    import tango_chart_maker
    return tango_chart_maker


def _fr(ms):
    return int(ms / 1000 * SR / HOP)


def note_flags(rms_hp, rms, t_ms):
    """(inaudible, quiet). 프레임 배열은 HOP=256, SR=22050 기준."""
    h = rms_hp[max(0, _fr(t_ms - 30)):_fr(t_ms + 120) + 1]
    inaudible = len(h) == 0 or float(h.max()) < AUDIBLE_RMS
    r = rms[max(0, _fr(t_ms - 50)):_fr(t_ms + 100) + 1]
    quiet = len(r) == 0 or float(r.mean()) < QUIET_RMS
    return bool(inaudible), bool(quiet)


def envelopes(audio_path):
    """(rms, rms_hp): rms 는 자기 95백분위로 나눈 값(예전 audit 와 같음), rms_hp 는 원래 소리 RMS 의 95백분위로 나눈 값."""
    import librosa
    import scipy.signal as sps
    try:
        skip = _gen().gapless_skip(audio_path)
    except Exception as e:
        print(f"  ! {audio_path}: 무간격 지연을 읽지 못해 0으로 둠 ({e})", file=sys.stderr)
        skip = 0.0
    y, _ = librosa.load(audio_path, sr=SR, mono=True, offset=skip)
    raw = librosa.feature.rms(y=y, hop_length=HOP)[0]
    ref = np.percentile(raw, 95) + 1e-9
    sos = sps.butter(4, HP_CUTOFF, btype="high", fs=SR, output="sos")
    hp = librosa.feature.rms(y=sps.sosfiltfilt(sos, y), hop_length=HOP)[0]
    return raw / ref, hp / ref


_env_cache = {}


def cached_envelopes(audio_path):
    with open(audio_path, "rb") as f:
        key = hashlib.md5(f.read()).hexdigest()
    if key not in _env_cache:
        _env_cache[key] = envelopes(audio_path)
    return _env_cache[key]


def _audio_of(d):
    return next((os.path.join(d, f) for f in sorted(os.listdir(d)) if f.startswith("audio")), None)


def strict_rejects(a, notes, gen):
    """생성기의 들림 판정(규칙 1·2, 곡 시작·끝)으로 다시 볼 때 걸리는 노트 시각(ms). 멜로디(m)는 규칙 1만."""
    return [n[0] for n in notes if not gen.audible(a, n[0] / 1000, melody=(n[3] == "m"))]


def audit_dir(songs_dir, only=None, log=print, strict=False):
    """{song_id: {mode: {notes, inaudible, quiet, quiet_pct, level, inaudible_ts[, strict, strict_ts]}}}
    inaudible 은 규칙 1만 잰다. strict=True 면 생성기 analyze 로 규칙 2까지 다시 본다 (곡마다 수십 초)."""
    gen = _gen()
    out = {}
    for sid in sorted(os.listdir(songs_dir)):
        d = os.path.join(songs_dir, sid)
        if not os.path.isdir(d) or (only and sid not in only):
            continue
        audio = _audio_of(d)
        if not audio:
            continue
        rms, hp = cached_envelopes(audio)
        ana = gen.analyze(audio) if strict else None
        for m in MODES:
            p = os.path.join(d, m + ".json")
            if not os.path.exists(p):
                continue
            with open(p, encoding="utf-8") as f:
                notes = json.load(f)["notes"]
            ina = qui = 0
            ts = []
            for n in notes:
                a, q = note_flags(hp, rms, n[0])
                ina += a
                qui += q
                if a:
                    ts.append(n[0])
            out.setdefault(sid, {})[m] = {
                "notes": len(notes), "inaudible": ina, "quiet": qui,
                "quiet_pct": round(qui / len(notes) * 100, 2) if notes else 0.0,
                "level": gen.chart_level(notes), "inaudible_ts": ts[:8],
            }
            r = out[sid][m]
            if ana is not None:
                st = strict_rejects(ana, notes, gen)
                r["strict"], r["strict_ts"] = len(st), st[:8]
            log(f"{sid:50s} {m:10s} {r['notes']:4d}  inaudible {ina:3d}  quiet {r['quiet_pct']:5.1f}%  lv {r['level']:.2f}"
                + (f"  strict {r['strict']:3d}" if ana is not None else ""))
    return out


def totals(res, log=print):
    log("\n== mode totals ==")
    for m in MODES:
        rs = [v[m] for v in res.values() if m in v]
        if rs:
            n = sum(r["notes"] for r in rs)
            strict = f" strict {sum(r['strict'] for r in rs):5d}" if all("strict" in r for r in rs) else ""
            log(f"{m:10s} songs {len(rs):3d} notes {n:6d} inaudible {sum(r['inaudible'] for r in rs):5d} "
                f"quiet {sum(r['quiet'] for r in rs) / max(n, 1) * 100:5.1f}%{strict}")


def out_of_target(res, gen=None):
    """난이도 목표 밖 곡: (id, mode, level, 'above'|'below', lo, hi). 생성기에 목표가 없으면(2026-12-20부터) 빈 목록"""
    gen = gen or _gen()
    rows = []
    for sid, modes in res.items():
        for m, (lo, hi) in getattr(gen, "LEVEL_TARGET", {}).items():
            if m not in modes:
                continue
            lv = modes[m]["level"]
            if lv > hi + 0.005:  # tune_level 의 keep() 과 같은 여유 (반올림 경계)
                rows.append((sid, m, lv, "above", lo, hi))
            elif lv < lo:
                rows.append((sid, m, lv, "below", lo, hi))
    return rows


def compare(base, new, log=print):
    """base(예전)와 new(새) 결과를 곡·모드별로 견준다."""
    log("\n== compare (base -> new) ==")
    big = []
    for sid in sorted(set(base) & set(new)):
        for m in MODES:
            if m not in base[sid] or m not in new[sid]:
                continue
            b, n = base[sid][m], new[sid][m]
            pct = (n["notes"] - b["notes"]) / b["notes"] * 100 if b["notes"] else 0.0
            log(f"{sid:50s} {m:10s} notes {b['notes']:4d}->{n['notes']:4d} ({pct:+5.1f}%)  "
                f"lv {b['level']:.2f}->{n['level']:.2f} ({n['level'] - b['level']:+.2f})  "
                f"inaudible {b['inaudible']:3d}->{n['inaudible']:3d}")
            if abs(pct) > COUNT_CHANGE_PCT:
                big.append((sid, m, b["notes"], n["notes"], pct))
    only_base = sorted(set(base) - set(new))
    only_new = sorted(set(new) - set(base))
    if only_base or only_new:
        log(f"(한쪽에만 있는 곡: 예전 폴더만 {len(only_base)}곡, 새 폴더만 {len(only_new)}곡" + (f" {only_new}" if only_new else "") + ")")
    log(f"\n== 노트 수가 {COUNT_CHANGE_PCT:g}% 넘게 바뀐 곡 ({len(big)}) ==")
    for sid, m, bn, nn, pct in big:
        log(f"  {sid} {m}: {bn} -> {nn} ({pct:+.1f}%)")
    oot = out_of_target(new)
    above = [r for r in oot if r[3] == "above"]
    below = [r for r in oot if r[3] == "below"]
    log(f"\n== 난이도 목표 위로 벗어난 곡 (없어야 함) ({len(above)}) ==")
    for sid, m, lv, _, lo, hi in above:
        log(f"  {sid} {m}: {lv:.2f} (목표 {lo}~{hi})")
    log(f"\n== 난이도 목표 아래 곡 (보고만) ({len(below)}) ==")
    for sid, m, lv, _, lo, hi in below:
        log(f"  {sid} {m}: {lv:.2f} (목표 {lo}~{hi})")
    return {"big_change": big, "above": above, "below": below}


def main(argv=None):
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("songs_dir")
    ap.add_argument("--json", help="결과를 JSON 으로 저장")
    ap.add_argument("--compare", metavar="OTHER_SONGS_DIR", help="이 폴더(새)와 견줄 예전 폴더")
    ap.add_argument("--only", help="곡 id 쉼표 목록")
    ap.add_argument("--strict", action="store_true",
                    help="생성기 들림 판정(규칙 1·2)으로도 다시 본다. 곡마다 분석을 다시 해서 느리다 (새 폴더만). "
                         "생성기가 새 시각에서도 들림 판정을 하므로(어택 시각 계산 교체) 걸리는 노트가 없어야 한다")
    args = ap.parse_args(argv)
    only = set(args.only.split(",")) if args.only else None
    res = audit_dir(args.songs_dir, only, strict=args.strict)
    totals(res)
    summary = None
    if args.compare:
        other = audit_dir(args.compare, only, log=lambda *_: None)
        summary = compare(other, res)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump({"songs": res, "compare": summary}, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
