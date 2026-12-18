"""songs/index.json 에 있는 곡만 다시 만든다 (음원 폴더 71개를 통째로 돌리지 않는다).

  python tools/regen_listed.py <out_dir> [--only id1,id2]

index.json 의 md5 와 같은 음원/ 파일만 골라 tango_chart_maker.py 로 <out_dir> 에 만든다.
<out_dir> 이 songs 가 아니면 먼저 songs/meta.json·index.json 을 <out_dir> 로 복사한다 (이미 있으면 덮어쓰지 않음).
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SONGS = os.path.join(ROOT, "songs")
SRC = os.path.join(ROOT, "음원")
AUDIO_EXT = {".mp3", ".m4a", ".ogg", ".wav", ".flac"}


def file_md5(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def pick_files(only=None, songs_dir=SONGS, src_dir=SRC):
    """index.json 의 곡 → 음원 파일 경로 목록. (files, missing_ids)"""
    with open(os.path.join(songs_dir, "index.json"), encoding="utf-8") as f:
        songs = json.load(f)["songs"]
    if only:
        songs = [s for s in songs if s["id"] in only]
    want = {s["md5"]: s["id"] for s in songs if s.get("md5")}
    files, found = [], set()
    for dp, _, fs in os.walk(src_dir):
        for name in sorted(fs):
            if os.path.splitext(name)[1].lower() not in AUDIO_EXT:
                continue
            p = os.path.join(dp, name)
            d = file_md5(p)
            if d in want and d not in found:
                found.add(d)
                files.append(p)
    missing = [i for d, i in want.items() if d not in found]
    return files, missing


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out_dir")
    ap.add_argument("--only", help="곡 id 쉼표 목록")
    args = ap.parse_args(argv)
    only = set(args.only.split(",")) if args.only else None
    out = os.path.abspath(args.out_dir)
    os.makedirs(out, exist_ok=True)
    if os.path.normcase(out) != os.path.normcase(os.path.abspath(SONGS)):
        for name in ("meta.json", "index.json"):
            dst = os.path.join(out, name)
            if not os.path.exists(dst) and os.path.exists(os.path.join(SONGS, name)):
                shutil.copy2(os.path.join(SONGS, name), dst)
    files, missing = pick_files(only)
    print(f"{len(files)}곡 다시 만듦 → {out}" + (f" (음원 못 찾음: {missing})" if missing else ""), flush=True)
    if not files:
        sys.exit(1)
    cmd = [sys.executable, os.path.join(ROOT, "tango_chart_maker.py"), *files, "--out", out]
    sys.exit(subprocess.call(cmd, cwd=ROOT))


if __name__ == "__main__":
    main()
