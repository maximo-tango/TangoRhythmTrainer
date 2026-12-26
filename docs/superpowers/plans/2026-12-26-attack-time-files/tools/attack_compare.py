"""새로 만든 채보 폴더를 기준 채보(설계 문서 옆의 json)와 견준다. 어택 시각 계산을 바꾼 생성기를 받아들일 때 쓴다.

  python tools/attack_compare.py <new_songs_dir> [--labels-dir DIR] [--reference JSON] [--songs SONGS_DIR]

보는 것
  1. 노트 수·발·종류·강박·긴 노트 여부가 지금 songs/ 와 같은가
  2. 시작·끝 시각이 기준 채보와 같은가 (파일의 글자가 아니라 읽은 노트로)
  3. 이름표가 기준 채보와 같은가 (--labels-dir 를 줄 때만. 생성기를 --labels-dir 로 돌려 만든 폴더)
  4. 지문이 기준 파일의 fingerprint_new 와 같은가
  5. 지금 songs/ 에서 얼마나 옮겨졌는가(가운데값은 0 이어야 한다)
  6. index.json 이 설계 문서대로만 달라졌는가 (난이도 한 곳. 다른 값은 그대로)
끝나는 값: 0 = 모두 같다 / 1 = 다른 것이 있다 / 2 = 견주지 못했다(mutagen 이나 파일·폴더가 없다) / 3 = 시각은 같지만 이름표를 견주지 않았다(--labels-dir 없음)
"""
import argparse
import importlib.metadata
import json
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chart_fingerprint

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REFERENCE = os.path.join(ROOT, "docs", "superpowers", "specs", "2026-12-25-attack-time-reference.json")
LIBS = ("numpy", "scipy", "librosa", "soundfile", "soxr", "mutagen", "numba")
# 설계 문서: 77곡을 새 채보로 바꾸면 index.json 에서는 이 난이도 하나만 달라진다 (곡 id, 모드, 지금, 새)
EXPECTED_LEVEL_CHANGES = [("osvaldo-pugliese-maleza", "beat", 0.87, 0.88)]


def versions():
    """{라이브러리: 버전 또는 None}"""
    out = {}
    for name in LIBS:
        try:
            out[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            out[name] = None
    return out


def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def read_notes(songs_dir, sid, mode):
    path = os.path.join(songs_dir, sid, mode + ".json")
    return read_json(path)["notes"] if os.path.exists(path) else None


def compare(new_dir, reference, songs_dir, labels_dir=None):
    """기준 채보의 모든 채보를 견준 결과.
    {charts, notes, missing: [키], extra: [기준에 없는 채보의 키], structure, start, end, label(None 이면 안 견줌), max_ms,
     shifts: [새 − 지금], examples: [글]}"""
    res = {"charts": 0, "notes": 0, "missing": [], "structure": 0, "start": 0, "end": 0,
           "label": None if labels_dir is None else 0, "max_ms": 0, "shifts": [], "examples": []}
    res["extra"] = [f"{sid}.{mode}" for sid, mode, _, _ in chart_fingerprint.chart_lines(new_dir) if f"{sid}.{mode}" not in reference["by_chart"]]

    def note(kind, key, i, got, want, versus="기준"):
        res[kind] += 1
        if len(res["examples"]) < 20:
            res["examples"].append(f"{key} 노트 {i}: {kind} {got} ({versus} {want})")

    label_files = {}
    for key in sorted(reference["by_chart"]):
        ref = reference["by_chart"][key]
        sid, mode = key.rsplit(".", 1)
        new, today = read_notes(new_dir, sid, mode), read_notes(songs_dir, sid, mode)
        if new is None or today is None:
            res["missing"].append(key)
            continue
        res["charts"] += 1
        res["notes"] += len(new)
        if len(new) != len(today) or len(new) != len(ref["start"]):
            note("structure", key, -1, len(new), len(ref["start"]))
            continue
        labels = None
        if labels_dir is not None:
            if sid not in label_files:
                path = os.path.join(labels_dir, sid + ".json")
                label_files[sid] = read_json(path) if os.path.exists(path) else {}
            labels = label_files[sid].get(mode)
            if labels is None or len(labels) != len(new):
                note("label", key, -1, "이름표 없음", len(new))
                labels = None
        names = ref["labels"]
        for i, (n, t) in enumerate(zip(new, today)):
            if n[1] != t[1] or n[3:] != t[3:] or bool(n[2]) != bool(t[2]):
                note("structure", key, i, n, t, "지금 채보")
            want_end = ref["end"].get(str(i), 0)
            if n[0] != ref["start"][i]:
                note("start", key, i, n[0], ref["start"][i])
                res["max_ms"] = max(res["max_ms"], abs(n[0] - ref["start"][i]))
            if n[2] != want_end:
                note("end", key, i, n[2], want_end)
                res["max_ms"] = max(res["max_ms"], abs(n[2] - want_end))
            if labels is not None:
                want = [names[ref["start_label"][i]], names[ref["end_label"][str(i)]] if str(i) in ref["end_label"] else ""]
                if list(labels[i]) != want:
                    note("label", key, i, list(labels[i]), want)
            res["shifts"].append(n[0] - t[0])
    return res


def level_changes(new_dir, songs_dir):
    """index.json 의 난이도가 달라진 곳 [(곡 id, 모드, 지금, 새)]"""
    def levels(d):
        return {s["id"]: s.get("level", {}) for s in read_json(os.path.join(d, "index.json"))["songs"]}
    old, new = levels(songs_dir), levels(new_dir)
    return [(sid, m, old[sid].get(m), new.get(sid, {}).get(m)) for sid in sorted(old) for m in sorted(old[sid])
            if old[sid].get(m) != new.get(sid, {}).get(m)]


def other_index_changes(new_dir, songs_dir):
    """index.json 에서 난이도 말고 다른 값이 달라졌거나 없어진 곡 id"""
    def entries(d):
        return {s["id"]: {k: v for k, v in s.items() if k != "level"} for s in read_json(os.path.join(d, "index.json"))["songs"]}
    old, new = entries(songs_dir), entries(new_dir)
    return sorted(sid for sid in set(old) | set(new) if old.get(sid) != new.get(sid))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("new_dir")
    ap.add_argument("--labels-dir")
    ap.add_argument("--reference", default=REFERENCE)
    ap.add_argument("--songs", default=os.path.join(ROOT, "songs"))
    args = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    v = versions()
    print("환경: python " + sys.version.split()[0] + " · " + " · ".join(f"{k} {v[k] or '없음'}" for k in LIBS))
    if v["mutagen"] is None:
        print("mutagen 이 없다. 없으면 생성기가 음원 앞의 지연 표시를 읽지 못해 13곡이 11 ~ 12ms 밀린 채보를 만든다. 설치한 뒤 다시 만든다.")
        return 2
    for path, what in ((args.reference, "기준 채보 파일"), (args.new_dir, "새 채보 폴더"), (args.songs, "지금 채보 폴더")):
        if not os.path.exists(path):
            print(f"{what} 없음: {path}" + (" (다른 곳에 있으면 --reference 로 준다)" if path == args.reference else ""))
            return 2
    reference = read_json(args.reference)
    res = compare(args.new_dir, reference, args.songs, args.labels_dir)
    fp_new, _, _ = chart_fingerprint.fingerprint(args.new_dir)
    fp_today, _, _ = chart_fingerprint.fingerprint(args.songs)
    print(f"채보 {res['charts']}개(기준 {reference['charts']}) · 노트 {res['notes']}개(기준 {reference['notes']}) · 없는 채보 {len(res['missing'])}개"
          + (f" · 기준에 없는 채보 {len(res['extra'])}개: " + ", ".join(res["extra"][:10]) if res["extra"] else ""))
    print(f"발·종류·강박·긴 노트 여부가 지금 채보와 다른 곳 {res['structure']} · 시작이 기준과 다른 노트 {res['start']} · 끝 {res['end']}"
          + (f" · 가장 큰 차이 {res['max_ms']}ms" if res["max_ms"] else "")
          + (" · 이름표는 견주지 않음(--labels-dir 없음)" if res["label"] is None else f" · 이름표 {res['label']}"))
    for line in res["examples"]:
        print("  " + line)
    if res["shifts"]:
        sh = res["shifts"]
        print(f"지금 채보에서 옮겨진 양: 가운데 {statistics.median(sh):g}ms · 평균 {statistics.fmean(sh):+.2f}ms · {min(sh):+d} ~ {max(sh):+d}ms"
              f" · 30ms 넘게 {sum(abs(x) > 30 for x in sh)}개 · 45ms 넘게 {sum(abs(x) > 45 for x in sh)}개")
    print(f"지문(새 채보)  {fp_new}  " + ("기준과 같음" if fp_new == reference["fingerprint_new"] else "기준과 다름: " + reference["fingerprint_new"]))
    print(f"지문(지금 songs) {fp_today}  " + ("기준을 만들 때와 같음" if fp_today == reference["fingerprint_today_songs"] else "기준을 만들 때와 다름: songs/ 가 바뀌었다"))
    index_ok = False
    try:
        changes = level_changes(args.new_dir, args.songs)
        print(f"index.json 난이도가 달라진 곳 {len(changes)}: " + ", ".join(f"{s} {m} {a} → {b}" for s, m, a, b in changes[:10]))
        others = other_index_changes(args.new_dir, args.songs)
        print(f"index.json 에서 난이도 말고 다른 값이 달라진 곡 {len(others)}" + (": " + ", ".join(others[:10]) if others else ""))
        index_ok = all(c in EXPECTED_LEVEL_CHANGES for c in changes) and not others   # 하나도 안 달라진 것은 괜찮다(새 채보가 이미 songs/ 에 들어간 뒤)
    except (OSError, KeyError, ValueError) as e:
        print(f"index.json 을 견주지 못함: {e}")
    charts_ok = (not res["missing"] and not res["extra"] and res["charts"] == reference["charts"] and res["structure"] == 0
                 and res["start"] == 0 and res["end"] == 0 and not res["label"] and fp_new == reference["fingerprint_new"])
    if not charts_ok:
        print("결과: 기준 채보와 다르다")
        return 1
    if not index_ok:
        print("결과: 채보는 기준과 같지만 index.json 이 설계 문서와 다르게 달라졌다(위의 두 줄)")
        return 1
    if res["label"] is None:
        print("결과: 시각은 기준 채보와 같다. 이름표는 견주지 않았다(--labels-dir 를 주고 다시 돌린다)")
        return 3
    print("결과: 기준 채보와 같다")
    return 0


if __name__ == "__main__":
    sys.exit(main())
