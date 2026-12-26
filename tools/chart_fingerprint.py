"""채보 폴더의 지문(확인 번호)을 센다. 올린 채보가 만든 채보와 같은지 맞춰 볼 때 쓴다.

  python tools/chart_fingerprint.py <songs_dir>

지문 = sha256( 곡·모드 순(곡 id 정렬, 모드 이름 정렬)으로
        'id.mode:sha256(json.dumps(notes, separators=(",",":")))' 줄을 '\\n' 으로 잇고 끝에 '\\n' )
노트 목록만 본다. 채보 파일의 version·mode·bpm 과 index.json 은 보지 않는다.
"""
import hashlib
import json
import os
import sys

MODES = ("beat", "beat_hard", "hell", "jump", "musical")  # 이름 순


def chart_lines(songs_dir):
    """[(곡 id, 모드, 노트 수, 'id.mode:sha256')] — 곡 id 순, 그 안에서 모드 이름 순"""
    rows = []
    for sid in sorted(d for d in os.listdir(songs_dir) if os.path.isdir(os.path.join(songs_dir, d))):
        for mode in MODES:
            path = os.path.join(songs_dir, sid, mode + ".json")
            if not os.path.exists(path):
                continue
            with open(path, encoding="utf-8") as f:
                notes = json.load(f)["notes"]
            digest = hashlib.sha256(json.dumps(notes, separators=(",", ":")).encode("utf-8")).hexdigest()
            rows.append((sid, mode, len(notes), f"{sid}.{mode}:{digest}"))
    return rows


def fingerprint(songs_dir):
    """(지문, 채보 수, 노트 수)"""
    rows = chart_lines(songs_dir)
    text = "\n".join(r[3] for r in rows) + "\n"
    return hashlib.sha256(text.encode("utf-8")).hexdigest(), len(rows), sum(r[2] for r in rows)


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print(__doc__)
        return 2
    fp, charts, notes = fingerprint(args[0])
    print(f"{fp}  채보 {charts}개 · 노트 {notes}개  ({args[0]})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
