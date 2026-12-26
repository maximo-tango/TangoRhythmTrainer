"""songs/index.json 에 있는 곡만 다시 만든다 (음원 폴더 71개를 통째로 돌리지 않는다).

  python tools/regen_listed.py <out_dir> [--only id1,id2] [--generator path/to/tango_chart_maker.py] [--labels-dir 폴더]

index.json 의 md5 와 같은 음원/ 파일만 골라 생성기로 <out_dir> 에 만든다.
음원/ 에 없는 곡(Hell 곡 등)은 songs/<id>/audio.* 가 같은 md5 이면 그 파일을 임시 폴더에 복사해 쓴다.
<out_dir> 이 songs 가 아니면 먼저 songs/meta.json·index.json 을 <out_dir> 로 복사한다 (이미 있으면 덮어쓰지 않음).
끝나면 기대한 곡이 새로 만들어졌는지 세어, 빠진 곡이 있으면 목록을 찍고 0 이 아닌 값으로 끝낸다.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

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


def pick_sources(songs, src_dir=SRC, songs_dir=SONGS):
    """곡 목록 → [(id, 음원 경로, 대체 여부)] 와 못 찾은 id 목록.
    음원/ 에서 md5 가 같은 파일을 먼저 찾고, 없으면 songs/<id>/audio.* 가 같은 md5 일 때 그 파일(대체).
    같은 md5 파일이 여럿이면 index.json 의 source 와 이름이 같은 것을 고른다 (생성기가 source 를 파일 이름으로 다시 적으므로)."""
    by_md5 = {}
    for dp, _, fs in os.walk(src_dir):
        for name in sorted(fs):
            if os.path.splitext(name)[1].lower() in AUDIO_EXT:
                p = os.path.join(dp, name)
                by_md5.setdefault(file_md5(p), []).append(p)
    picked, missing = [], []
    for s in songs:
        md5 = s.get("md5")
        if md5 and md5 in by_md5:
            cands = by_md5[md5]
            same = [c for c in cands if os.path.basename(c) == s.get("source")]
            picked.append((s["id"], (same or cands)[0], False))
            continue
        d = os.path.join(songs_dir, s["id"])
        fb = None
        if md5 and os.path.isdir(d):
            for name in sorted(os.listdir(d)):
                p = os.path.join(d, name)
                if name.startswith("audio") and os.path.splitext(name)[1].lower() in AUDIO_EXT and file_md5(p) == md5:
                    fb = p
                    break
        if fb:
            picked.append((s["id"], fb, True))
        else:
            missing.append(s["id"])
    return picked, missing


def expected_files(sid, meta):
    hell = (meta.get(sid) or {}).get("hell")
    return ("beat", "hell", "jump") if hell else ("beat", "beat_hard", "musical")


def missing_outputs(ids, out_dir, meta, since):
    """기대한 채보 파일이 since(시각) 이후에 새로 쓰이지 않은 곡 id"""
    bad = []
    for sid in ids:
        for m in expected_files(sid, meta):
            p = os.path.join(out_dir, sid, m + ".json")
            if not os.path.exists(p) or os.path.getmtime(p) < since:
                bad.append(sid)
                break
    return bad


def generator_command(generator, files, out, labels_dir=None):
    """생성기를 부르는 명령줄"""
    cmd = [sys.executable, generator, *files, "--out", out]
    if labels_dir:
        cmd += ["--labels-dir", os.path.abspath(labels_dir)]
    return cmd


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out_dir")
    ap.add_argument("--only", help="곡 id 쉼표 목록")
    ap.add_argument("--generator", default=os.path.join(ROOT, "tango_chart_maker.py"), help="생성기 경로 (기본: 저장소의 tango_chart_maker.py)")
    ap.add_argument("--labels-dir", help="생성기에 그대로 넘긴다: 노트마다의 이름표를 이 폴더에 쓴다 (tools/attack_compare.py 용)")
    args = ap.parse_args(argv)
    only = set(args.only.split(",")) if args.only else None
    out = os.path.abspath(args.out_dir)
    os.makedirs(out, exist_ok=True)
    if os.path.normcase(out) != os.path.normcase(os.path.abspath(SONGS)):
        for name in ("meta.json", "index.json"):
            dst = os.path.join(out, name)
            if not os.path.exists(dst) and os.path.exists(os.path.join(SONGS, name)):
                shutil.copy2(os.path.join(SONGS, name), dst)
    with open(os.path.join(SONGS, "index.json"), encoding="utf-8") as f:
        songs = json.load(f)["songs"]
    if only:
        songs = [s for s in songs if s["id"] in only]
    picked, missing = pick_sources(songs)
    fallback = [sid for sid, _, fb in picked if fb]
    print(f"대상 {len(songs)}곡: 음원/ {len(picked) - len(fallback)}곡 + songs/ 의 오디오로 대체 {len(fallback)}곡 {fallback}, 원본 없음 {len(missing)}곡 {missing}", flush=True)
    if not picked:
        sys.exit(1)

    meta_path = os.path.join(out, "meta.json")
    meta = {}
    if os.path.exists(meta_path):
        with open(meta_path, encoding="utf-8") as f:
            meta = json.load(f)

    tmp = tempfile.mkdtemp(prefix="regen_")
    try:
        files = []
        source = {s["id"]: s.get("source") for s in songs}
        for sid, p, fb in picked:
            if fb:  # 생성기가 곡 폴더의 audio 를 자기 자신에게 복사하지 않도록 임시 폴더로 복사.
                # 이름은 원래 source 로 (생성기가 index.json 의 source 를 이 파일 이름으로 다시 적는다)
                os.makedirs(os.path.join(tmp, sid), exist_ok=True)
                q = os.path.join(tmp, sid, os.path.basename(source.get(sid) or "") or sid + os.path.splitext(p)[1])
                shutil.copy2(p, q)
                p = q
            files.append(p)
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
        start = time.time() - 1
        proc = subprocess.Popen(generator_command(args.generator, files, out, args.labels_dir), cwd=ROOT, env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        failed_lines = []
        for raw in proc.stdout:
            line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
            if "! 실패" in line:
                failed_lines.append(line.strip())
            print(line, flush=True)
        code = proc.wait()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    bad = missing_outputs([sid for sid, _, _ in picked], out, meta, start)
    print(f"\n요약: 기대 {len(songs)}곡 중 새로 만들어진 곡 {len(picked) - len(bad)}곡 (생성기 종료 코드 {code})")
    if missing:
        print(f"  원본 없음: {missing}")
    if bad:
        print(f"  만들어지지 않은 곡: {bad}")
    for l in failed_lines:
        print("  " + l)
    sys.exit(0 if (not bad and not missing and not failed_lines and code == 0) else 1)


if __name__ == "__main__":
    main()
