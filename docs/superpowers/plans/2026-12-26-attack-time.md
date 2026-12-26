# 어택 시각 계산 교체 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

> **실행 기록 (2026-12-26): 이 계획은 이미 실행되었다. 다시 실행하지 않는다.** 가지 `attack-time`(`main` 40aa1cd 에서 만듦. 이 컴퓨터에만 있고 push 하지 않았다)에서 Task 1 ~ 8 을 했고 Expected 가 모두 나왔다: 고치기 전 생성기로 음원에서 만든 77곡 = 공개된 `songs/`(파일의 바이트까지), 고친 생성기로 음원에서 만든 77곡 = 기준 채보(시작·끝·이름표·지문 `e0cf3348…43e4`), 안 들리는 노트 0, `--strict` 13 → 0. 그 뒤 계획 점검(검증자 셋, 지적 51건)과 독립 검토(검토자 셋 가운데 둘은 끝까지, 하나는 3분의 2. 컴퓨터의 디스크가 가득 차 멈췄다)의 지적을 한 번에 고쳤다: 시험 111 → 153개, 대조 도구의 끝나는 값(0 같다 / 1 다르다 / 2 견주지 못함 / 3 이름표를 안 견줌)과 index.json 판정, 이름표를 곡 파일보다 먼저 쓰기, `--labels-dir` 확인, 겹침 검사에 걸린 채보 이름, README 문장. 프로그램의 계산과 77곡의 결과는 그대로다. **`FILES/` 는 그 뒤의 마지막 파일로 맞춰 두었다.** 그래서 아래 Task 의 `Ran N tests` 수(25 · 36 · 59 · 81 · 92 · 104 · 111)와 시험 목록은 처음 실행할 때의 것이고, 지금 `FILES/` 를 그대로 가져오면 시험이 더 많다(전체 153). 아래 글 가운데 점검에서 틀렸다고 나온 곳은 고쳐 두었다. `tests/test_regen_listed.py`(있던 파일을 고친 것이라 `FILES/` 에 없다)에는 Task 7 의 시험 하나에 더해 둘이 더 들어갔다: 가지의 파일을 본다. 실행하면서 내린 결정(Ruling)과 미뤄 둔 작은 지적은 운영자에게 보낸 마지막 보고에 있다.

> **2026-12-26 저녁에 덧붙임:** 운영자가 가지를 GitHub 에 올리라고 했고(검토 요청 5번), 이어서 설계 문서·기준 채보 파일·이 계획과 `FILES/`·탭 기록 19개·새 채보도 올리라고 했다("다올려", "새 채보도 올려서 반영되도돼"). 그래서 아래 Global Constraints 의 "올리지 않는 것"과 "`songs/` 는 바꾸지 않는다"는 그 전의 규칙이다. 새 채보는 이 가지의 `songs/` 에 넣었다(지문 `e0cf3348…43e4`). `main` 에 합쳐지면 게임에 반영된다. `.claude/` 는 올리지 않았다. 언제 반영할지는 운영자가 "지금 바로"로 정했고, 그날(2026-12-26 밤) `main` 에 합쳤다.

> **파일 정리 (2026-12-26 밤, 운영자 결정):** 이 계획에 딸려 있던 폴더 `FILES/`(`docs/superpowers/plans/2026-12-26-attack-time-files/`, 13개)는 지웠다. 그 안의 파일은 `tests/` 와 `tools/` 에 있는 같은 이름의 파일과 내용이 똑같았다. 그러니 아래에서 `FILES/tests/…`·`FILES/tools/…` 라고 적힌 것은 `tests/…`·`tools/…` 의 같은 이름 파일을 뜻한다(지운 폴더는 커밋 099aa43 에 남아 있다). 운영자의 탭 기록 19개는 저장소 맨 위에서 `taps/` 폴더로 옮겼다(이름과 내용은 그대로).

**Goal:** 채보 생성기가 노트 시각을 다듬는 "정밀 보정"을 설계 문서의 새 계산법(규칙 0 ~ 7)으로 바꾸고, 77곡을 저장소 밖의 임시 폴더에 다시 만들어 기준 채보와 똑같은지 확인한다. `songs/` 는 바꾸지 않는다.

**Architecture:** 설계 문서 부록의 기준 구현을 `tango_chart_maker.py` 한 파일 안으로 옮긴다(생성기는 지금도 한 파일이고, `tools/regen_listed.py` 가 그 파일 하나를 경로로 부른다). 옛 계산은 이름을 `legacy_…` 로 바꿔 Hell 의 노트 고르기에만 쓴다. 채보 만들기를 파일 쓰기에서 떼어 `build_charts` 로 두고, 이름표는 채보 파일이 아니라 `--labels-dir` 폴더로만 내보낸다. 시험은 부록의 코드를 `tests/` 에 대조용으로 두고(고치지 않는다) 옮긴 코드와 무작위 입력에서 견주는 시험과, 갈래마다 값을 적어 둔 시험으로 한다. 77곡 전체는 도구(`tools/attack_compare.py`)로 따로 대조한다.

**Tech Stack:** Python 3.12.10 · numpy 2.5.4 · scipy 1.18.1(`scipy.fft`, `scipy.signal`) · librosa 1.0.0 · soundfile 0.14.0(libsndfile 1.2.2) · soxr 1.1.0 · mutagen 1.48.1 · numba 0.68.1 · unittest. 새 의존성 없음.

**Spec:** `docs/superpowers/specs/2026-12-25-attack-time-design.md` (운영자 승인 2026-12-26). 기준 채보는 `docs/superpowers/specs/2026-12-25-attack-time-reference.json`.

**미리 돌려 본 것:** 이 계획의 시험과 도구는 계획을 쓰면서 임시 폴더에 만들어 돌려 보았다. 생성기 사본에 아래 Task 2 ~ 7 을 그대로 적용한 것으로 시험 111개가 통과했고, 저장해 둔 분석으로 만든 77곡이 기준 채보와 시작·끝·이름표·지문까지 같았다. 부록의 코드를 일부러 스물아홉 가지로 틀리게 바꿔(프레임 번호를 버림으로, 한도·상수 값, 0초 바닥, 간격 단계, 85ms 를 초로, Hell 고르기에 새 시각 따위) 시험이 스물아홉 가지를 모두 잡는 것도 확인했다. 시험과 도구의 전체 글은 `docs/superpowers/plans/2026-12-26-attack-time-files/` 에 있다(아래에서 `FILES/`). 각 Task 는 거기서 파일을 그대로 가져온다. 시험이 요구하는 이름과 값이 곧 이 계획의 결정이다.

## Global Constraints

- 값은 설계 문서 그대로다. 바꾸지 않는다: 한도 35 / 20ms, 못 찾은 노트 28ms, 평균 자리 17ms, 찾는 범위 70ms, 봉우리 고르기(0.15 / 2프레임, 생성기의 `SNAP_MIN` 0.20 / `SNAP_PEAK` 3), 간격 120ms, Hell 85ms, Hell 의 노트 고르기, 어떤 노트가 있는지.
- 계산은 설계 문서 부록의 코드를 그대로 옮긴다. 한국어 규칙 글과 부록의 코드가 다르면 코드가 기준이다. ms 로 적을 때는 `int(round(초 * 1000))`(파이썬 `round`), 프레임 번호는 `int(round(t * SR / HOP))`.
- 새 시각은 프레임 시각(`to_notes` 가 쓴 정수 ms ÷ 1000. Hell 의 어택 봉우리 노트만 반올림하지 않은 `프레임 번호 ÷ fps`)에서 한 번만 계산한다. 새 시각을 새 계산, 옛 `legacy_refine_time`, `attack_rise`, Hell 고르기에 다시 넣지 않는다.
- `ATTACK_PB_MIN`·`ATTACK_PB_NEAR` 는 `HELL_MIN`·`HELL_PEAK` 와 값이 같아도 따로 둔다. 옆 봉우리를 찾을 때는 생성기의 `SNAP_MIN`·`SNAP_PEAK` 를 그대로 쓴다(`ATTACK_SNAP_*` 를 만들지 않는다).
- 그대로 두는 함수(동작. `fine_attack_slope` 는 Task 6 Step 7 에서 설명글만 고친다): `beat_steps`, `beat_steps_hard`, `musical_steps`, `keep_audible`, `snap_steps`, `nearest_attack`, `cut_tail`, `to_notes`, `check_no_overlap`, `chart_level`, `grid_data`, `audible`, `attack_rise`, `fine_attack_slope`. 채보 파일 형식과 `VERSION`(1)도 그대로다. 이름표는 채보 파일에 적지 않는다.
- 건드리지 않는 것: `index.html`, `editor.html`, `tools/edits_compare.py`, `tools/taps_compare.py`, `songs/` 아래 전부, `edits/`, `음원/`(git 이 보지 않는 폴더라 바뀌어도 `git status` 에 보이지 않는다), 맨 위의 `*.taps.*.json`.
- 77곡을 다시 만든 결과는 저장소 밖의 작업 폴더(아래 `WORK`)에만 쓴다. 생성기(`tango_chart_maker.py`)를 직접 돌리지 않는다: `--out` 을 주지 않으면 결과 폴더가 `songs/` 이고, 음원도 주지 않으면 `음원/` 의 곡을 모두 다시 만든다. 77곡은 `tools/regen_listed.py "$WORK/…"` 로만 만들고, `tools/regen_listed.py songs` 도 돌리지 않는다(`songs/` 의 채보를 그 자리에서 바꾼다).
- git: 작업 가지 `attack-time`(`main` 에서 만든다). `main` 에 넣지 않고 push 하지 않는다. `git add` 는 파일 이름을 하나씩 적어서만 한다. `git add -A`, `git add .`, `git commit -a`, `git clean`, `git stash -u`, `git reset --hard`, `git restore .`, `git checkout .`, `git switch -f`, `git switch -C` 는 쓰지 않는다(추적되지 않는 운영자의 탭 기록이 올라가거나 사라진다). 올리지 않는 것(운영자가 아직 정하지 않았다): `docs/superpowers/specs/2026-12-25-attack-time-*`, `docs/superpowers/plans/2026-12-26-attack-time*`, `*.taps.*.json`, `.claude/`. **커밋은 운영자가 허락했을 때만 한다. 허락이 없으면 각 Task 의 커밋 단계를 건너뛰고 작업 폴더에 둔 채로 다음 Task 로 간다.** 허락을 받으면 운영자의 말 그대로와 날짜를 여기에 적는다(적혀 있지 않으면 허락이 없는 것이다): **커밋 허락 "그렇게 해", 2026-12-26** — 이 컴퓨터의 작업 가지에 커밋하는 것까지이고 push 와 `main` 은 들어 있지 않다. 커밋하기 전에 `git diff --cached --name-only` 로 방금 적은 파일만 올라가 있는지 본다.
- 주석과 설명글은 지금 코드처럼 한국어로 쓴다. 저장소의 파일은 줄 끝이 CRLF 로 풀려 있다(git 이 맞춰 준다). 고칠 때 줄 끝을 바꾸지 않는다. `FILES/` 의 파일은 줄 끝이 LF 다. 그대로 복사한다. `git add` 가 "LF will be replaced by CRLF the next time Git touches it" 라고 알려도 그대로 둔다(파이썬과 시험에는 차이가 없다).
- 명령은 저장소 맨 위에서, `PYTHONUTF8=1 PYTHONIOENCODING=utf-8` 를 붙여 돌린다. 시험은 `python -m unittest discover tests`.
- `WORK` = 저장소 밖의 임시 폴더. 예: `WORK="$LOCALAPPDATA/Temp/trt-attack-time"` (Git Bash). 없으면 만든다. 셸을 새로 열면 `WORK` 가 비어 있으니(`"$WORK/songs_new"` 가 `/songs_new` 가 된다) `$WORK` 를 쓰는 코드 블록은 모두 첫 줄에서 다시 정한다. `WORK` 아래의 `songs_today`·`songs_new`·`labels_new` 는 없는 폴더여야 한다(`regen_listed.py` 는 결과 폴더에 `meta.json`·`index.json` 이 이미 있으면 다시 복사하지 않는다). 폴더 하나에 음원 사본까지 350MB 쯤 든다. 임시 폴더라 컴퓨터 정리로 지워질 수 있다. **디스크의 빈 공간을 먼저 본다**(2026-12-26 에는 C 드라이브가 가득 차서 작업이 멈췄다).
- 이 계획은 기준 채보를 만든 이 컴퓨터에서만 실행한다. 다른 컴퓨터에서의 대조(설계 문서의 다른 기계 절차)는 이 계획에 없다.
- 고친 뒤에 옛 계산으로 오늘 채보를 다시 만드는 길: `git show main:tango_chart_maker.py > "$WORK/tango_chart_maker_main.py"` 로 고치기 전 생성기를 꺼내 `python tools/regen_listed.py "$WORK/songs_today2" --generator "$WORK/tango_chart_maker_main.py"` 로 돌린다(새 생성기가 `main` 에 들어간 뒤에는 `main` 대신 그 앞 커밋). 생성기에 옛 시각으로 내는 옵션은 두지 않는다.
- 끝낼 때의 폴더 상태: 이 계획을 마치면 가지 `attack-time` 의 생성기는 새 계산이다. 그 가지에 머문 채 README '채보 만들기' 3번(`python tango_chart_maker.py`)을 돌리면 `음원/` 의 곡이 모두 새 시각으로 `songs/` 에 다시 만들어져 옛 채보와 섞인다. 그래서 Task 8 을 마치면 `git status --short` 에 ` M` 줄이 없는 것을 보고 `git switch main` 으로 돌아가 둔다(생성기가 옛 계산으로 돌아오고, 추적되지 않는 파일과 `WORK` 는 그대로 남는다). 커밋을 하지 않았으면 고친 파일이 폴더에 남으므로(`git switch main` 을 해도 따라온다) 가지를 바꾸지 않고 그 사실을 운영자에게 알린다.

## Review Focus

설계 문서가 뜻하지만 Task 의 기본 시험만으로는 닿지 않을 수 있는 다섯 가지. 각 줄의 시험은 적힌 Task 에 들어 있다.

1. **음원에 NaN·무한대 샘플이 있는 곡**: 그 곡만 실패하고, 나머지 곡은 계속 만들어지고, 실행은 실패 코드로 끝나야 한다(실제로는 음원을 읽는 librosa 가 먼저 `Audio buffer is not finite everywhere` 로 막는다. `attack_prepare` 의 한국어 `ValueError` 는 그 뒤를 받치는 것이라 이런 음원에서는 찍히지 않는다) → Task 2 `test_nonfinite_fails_clearly`, Task 6 `test_main_fails_after_writing_the_index_when_a_song_failed`, `test_song_with_a_nan_sample_fails_and_the_others_are_made`.
2. **마지막 검사에 걸린 곡**: 파일이 하나도 바뀌지 않아야 한다(있던 곡은 옛 파일 그대로, 새 곡은 폴더가 생기지 않음) → Task 6 `test_failed_final_check_leaves_every_file_untouched`.
3. **mutagen 이 없는 컴퓨터**: 생성기가 말없이 13곡을 11 ~ 12ms 밀어서 만든다. 대조 도구가 라이브러리 버전을 찍고 mutagen 이 없으면 견주지 않고 멈춰야 한다 → Task 7 `test_refuses_without_mutagen`.
4. **`--skip-existing` 으로 건너뛴 곡과 `--labels-dir`**: 건너뛴 곡은 분석도 이름표 쓰기도 하지 않고 오류도 없어야 한다 → Task 6 `test_skip_existing_does_not_analyse_or_write_labels`.
5. **노트가 없거나 하나뿐인 채보, 무음, 아주 짧은 음원**: 오류 없이 빈 채보나 한 노트가 나와야 한다 → Task 4 `test_empty_chart_and_single_note`, Task 2 `test_silence_short_and_empty_pass`, Task 3 `test_silence_and_short_input_give_grid`.

## 파일

| 파일 | 하는 일 | Task |
|---|---|---|
| `tango_chart_maker.py` (고침) | 상수 `ATTACK_*`·`KEEP_GAP_MS`, `attack_prepare`·`attack_frame_peak`·`attack_locate`·`attack_time`(규칙 0·1), `attack_plain`·`attack_checked`·`refine_notes_attack`·`final_check`(규칙 2·3·4·7), `hell_notes_attack`(규칙 5), `build_charts`(규칙 6), 옛 계산은 `legacy_refine_time`·`legacy_refine_notes`·`legacy_hell_steps`, `analyze`·`process`·`main` 잇기 | 2 ~ 6 |
| `tools/chart_fingerprint.py` (새로) | 채보 폴더의 지문 | 1 |
| `tools/attack_compare.py` (새로) | 새 채보 폴더를 기준 채보와 견줌 | 7 |
| `tools/regen_listed.py` (고침) | `--labels-dir` 를 생성기에 넘김 | 7 |
| `tools/chart_audit.py` (고침) | `--strict` 도움말 한 문장 | 8 |
| `tests/attack_helpers.py` (새로) | 시험이 함께 쓰는 만든 입력 | 2 |
| `tests/attack_oracle_a.py`, `tests/attack_oracle_b.py` (새로) | 설계 문서 부록의 코드(대조용. 고치지 않는다) | 2 |
| `tests/test_attack_oracle.py`, `test_attack_prepare.py`, `test_attack_time.py`, `test_attack_rules.py`, `test_attack_hell.py`, `test_attack_wiring.py`, `test_chart_fingerprint.py`, `test_attack_compare.py` (새로), `tests/test_regen_listed.py` (시험 하나 더함) | 시험 | 1 ~ 7 |
| `README.md` (고침) | 정밀 보정 설명 문단, 도구 목록 | 8 |

---

### Task 1: 지문 도구와 출발점 확인

**Files:**
- Create: `tools/chart_fingerprint.py` (← `FILES/tools/chart_fingerprint.py`)
- Test: `tests/test_chart_fingerprint.py` (← `FILES/tests/test_chart_fingerprint.py`)

**Interfaces:**
- Produces: `chart_fingerprint.chart_lines(songs_dir: str) -> list[tuple[str, str, int, str]]` (곡 id, 모드, 노트 수, `'id.mode:sha256'` 줄. 곡 id 순, 그 안에서 모드 이름 순), `chart_fingerprint.fingerprint(songs_dir: str) -> tuple[str, int, int]` (지문, 채보 수, 노트 수), 명령 `python tools/chart_fingerprint.py <songs_dir>`.
- 지문 = `sha256( 'id.mode:sha256(json.dumps(notes, separators=(",", ":")))' 줄들을 "\n" 으로 잇고 끝에 "\n" )`. 곡 = `songs_dir` 바로 아래의 폴더(이름 순), 모드 = 그 폴더에 있는 `beat`·`beat_hard`·`hell`·`jump`·`musical` `.json`(이름 순). 노트 목록만 본다.

- [ ] **Step 1: 가지를 만들고 지금 시험이 통과하는지 본다**

```bash
git status --short --branch     # 첫 줄이 ## main...origin/main 이고 그 아래는 ?? 줄뿐이어야 한다. 아니면 멈추고 알린다
git switch -c attack-time main  # "a branch named 'attack-time' already exists" 가 나오면 이미 실행된 것이다: 멈춘다. -C 는 쓰지 않는다
PYTHONUTF8=1 PYTHONIOENCODING=utf-8 python -m unittest discover tests
```
Expected: `Ran 22 tests` … `OK`

- [ ] **Step 2: 시험을 가져온다**

`FILES/tests/test_chart_fingerprint.py` 를 `tests/` 에 그대로 복사한다. 시험 셋:

```python
def test_small_folder(self):          # 곡 둘, 채보 다섯
    self.assertEqual([r[:3] for r in chart_fingerprint.chart_lines(t)],
                     [("a-song", "beat", 1), ("a-song", "beat_hard", 0), ("a-song", "musical", 1), ("b-song", "beat", 2), ("b-song", "hell", 1)])
    self.assertEqual(chart_fingerprint.fingerprint(t), ("fa4c32c5347833ccb17652231421456c98bf0742f33920fe332e70f39b3dfa28", 5, 5))
def test_only_the_note_lists_count(self):   # bpm 만 바꾸면 같고, 노트를 1ms 바꾸면 다르다
def test_published_songs(self):       # 저장소의 songs/
    self.assertEqual((charts, notes), (231, 69643))
    self.assertEqual(fp, "c271c679a1b686dcc9e831a3e54c992e13be7a18a740ff9c4439f3b0e53f4b95")
```

- [ ] **Step 3: 실패하는 것을 본다**

Run: `PYTHONUTF8=1 PYTHONIOENCODING=utf-8 python -m unittest tests/test_chart_fingerprint.py`
Expected: `ModuleNotFoundError: No module named 'chart_fingerprint'`

- [ ] **Step 4: `FILES/tools/chart_fingerprint.py` 를 `tools/` 에 그대로 복사한다**

- [ ] **Step 5: 통과하는 것을 본다**

Run: `PYTHONUTF8=1 PYTHONIOENCODING=utf-8 python -m unittest discover tests`
Expected: `Ran 25 tests` … `OK`

- [ ] **Step 6: 라이브러리를 확인한다**

```bash
python -c "import importlib.metadata as m; print({k: m.version(k) for k in ('numpy','scipy','librosa','soundfile','soxr','mutagen','numba')})"
```
Expected: `{'numpy': '2.5.4', 'scipy': '1.18.1', 'librosa': '1.0.0', 'soundfile': '0.14.0', 'soxr': '1.1.0', 'mutagen': '1.48.1', 'numba': '0.68.1'}`. 다르면 멈추고 알린다(기준 채보는 이 버전에서 만들었다).

- [ ] **Step 7: 고치기 전의 생성기로 77곡을 음원에서 다시 만들어 지금 `songs/` 와 같은지 본다 (20 ~ 65분. 뒤에서 돌려 두고 Task 2 로 간다)**

뒤에서 돌리는 블록(고치기 전 생성기의 사본으로 돌린다. Task 2 에서 생성기 파일을 고쳐도 이 일은 영향을 받지 않는다):

```bash
WORK="$LOCALAPPDATA/Temp/trt-attack-time"; mkdir -p "$WORK"
git show main:tango_chart_maker.py > "$WORK/tango_chart_maker_main.py"   # 고치기 전 생성기의 사본(읽기만 하는 git 명령). 지우지 않는다: 고친 뒤에도 오늘 채보를 다시 만드는 길이다
PYTHONUTF8=1 PYTHONIOENCODING=utf-8 python tools/regen_listed.py "$WORK/songs_today" --generator "$WORK/tango_chart_maker_main.py" > "$WORK/regen_today.log" 2>&1
```

끝난 뒤에 보는 블록(Task 8 Step 1 에서 이 블록으로 확인한다):

```bash
WORK="$LOCALAPPDATA/Temp/trt-attack-time"
tail -3 "$WORK/regen_today.log"
PYTHONUTF8=1 PYTHONIOENCODING=utf-8 python tools/chart_fingerprint.py "$WORK/songs_today"
```
Expected: 기록의 끝에 `요약: 기대 77곡 중 새로 만들어진 곡 77곡 (생성기 종료 코드 0)`, 지문 줄은 `c271c679a1b686dcc9e831a3e54c992e13be7a18a740ff9c4439f3b0e53f4b95  채보 231개 · 노트 69643개  (폴더 이름)`. 이 일이 뒤에서 도는 동안에는 전체 시험이 26초쯤에서 80초 넘게 느려진다. 시험이 실패한 것이 아니다.
지문이 다르면 **멈추고 알린다**: 이 컴퓨터가 음원을 다르게 풀고 있다는 뜻이라, 뒤의 대조가 옮긴 코드의 잘못과 구분되지 않는다(`regen_listed.py` 는 `meta.json`·`index.json` 을 결과 폴더에 먼저 복사한다. 생성기는 그 두 파일을 결과 폴더에서 읽는다).

- [ ] **Step 8: Commit** (허락이 있을 때)

```bash
git add tools/chart_fingerprint.py tests/test_chart_fingerprint.py
git commit -m "지문 도구: 채보 폴더의 확인 번호를 센다(올린 채보가 만든 채보와 같은지 맞춰 보는 데 쓴다)"
```

---

### Task 2: 상수와 준비 계산 (규칙 0)

**Files:**
- Modify: `tango_chart_maker.py` — `import scipy.signal as sps` 줄(84행), 상수 블록의 `HELL_PEAK` 다음(136행 뒤), `fine_attack_slope` 다음(333행 뒤)
- Create: `tests/attack_helpers.py`, `tests/attack_oracle_a.py`, `tests/attack_oracle_b.py` (← `FILES/tests/`)
- Test: `tests/test_attack_oracle.py`, `tests/test_attack_prepare.py` (← `FILES/tests/`)

**Interfaces:**
- Produces: 아래 상수, `_attack_step(x: np.ndarray, h: int) -> np.ndarray`, `attack_prepare(y, pb) -> dict` (키 `L`, `D`, `h`, `n`, `ref`, `pb`. `L`·`D` 는 길이 `n` 의 float64, `pb` 는 float64 사본, `ref` 는 `D` 의 99백분위 + 1e-12).
- `tests/attack_oracle_a.py` 는 부록 가) 그대로(첫 줄에 설명 한 줄만 더함), `attack_oracle_b.py` 는 부록 나)에서 네 줄만 바꾼 것(`import tango_chart_maker as g`, `import attack_oracle_a as A`, `legacy_refine_time = g.legacy_refine_time`, `legacy_refine_notes = g.legacy_refine_notes`). `attack_oracle_b` 는 Task 4 부터 불러올 수 있다(그 전에는 글자로만 견준다).

- [ ] **Step 1: 시험과 대조용 파일을 가져온다**

`FILES/tests/` 의 `attack_helpers.py`, `attack_oracle_a.py`, `attack_oracle_b.py`, `test_attack_oracle.py`, `test_attack_prepare.py` 를 `tests/` 에 그대로 복사한다. 시험이 요구하는 것:

```python
# test_attack_oracle.py — 대조용 파일이 설계 문서의 부록과 글자까지 같은가 (설계 문서가 없으면 건너뛴다)
test_the_spec_has_two_code_blocks / test_appendix_a_is_copied_verbatim / test_appendix_b_differs_in_four_lines_only

# test_attack_prepare.py
def test_values_are_the_specified_ones(self):
    want = {"ATTACK_HOP": 32, "ATTACK_N_FFT": 256, "ATTACK_BIN_LO": 1, "ATTACK_BIN_HI": 59, "ATTACK_EXPO": 0.3,
            "ATTACK_STEP_MS": 20.0, "ATTACK_SMOOTH_MS": 6.0, "ATTACK_LOOK_BACK_MS": 70.0, "ATTACK_FRONT_MS": 3.0,
            "ATTACK_TOP_MAX_MS": 80.0, "ATTACK_HYST": 0.3, "ATTACK_FRACTION": 0.35, "ATTACK_MIN_STEP": 0.12,
            "ATTACK_PB_MIN": 0.15, "ATTACK_PB_NEAR": 2, "ATTACK_NO_RISE_MS": 28.0, "ATTACK_BAND_FAR_MS": 35.0,
            "ATTACK_BAND_NEAR_MS": 20.0, "ATTACK_SHIFT_MS": 17.0, "ATTACK_PLAIN_MS": 11.0, "KEEP_GAP_MS": 120,
            "ATTACK_FPS": 22050 / 32}
    self.assertEqual({k: getattr(g, k) for k in want}, want)
def test_coupled_constants(self):
    self.assertEqual((g.SNAP_MIN, g.SNAP_PEAK), (A.ATTACK_SNAP_MIN, A.ATTACK_SNAP_PEAK))   # 0.20, 3
    self.assertFalse(hasattr(g, "ATTACK_SNAP_MIN") or hasattr(g, "ATTACK_SNAP_PEAK"))
    self.assertLessEqual(g.ATTACK_PB_MIN, g.HELL_MIN)
    margin = g.MIN_GAP_MS - ((g.ATTACK_PB_NEAR + 0.5) * 1000 * g.HOP / g.SR - g.ATTACK_BAND_NEAR_MS + g.ATTACK_SHIFT_MS)
    self.assertAlmostEqual(margin, 123.98, places=2)
    self.assertGreaterEqual(margin, g.KEEP_GAP_MS)
def test_shape(self):                       # 10초, 1초마다 음 하나
    self.assertEqual(sorted(ctx), ["D", "L", "h", "n", "pb", "ref"])
    self.assertEqual((ctx["n"], ctx["h"]), (len(y) // 32 + 1, 14))
    self.assertEqual(ctx["pb"].dtype, np.float64)
    self.assertAlmostEqual(ctx["ref"], 20.8606, places=3)
def test_equals_oracle(self):               # 소리 넷에서 L·D·pb·h·n·ref 가 부록과 비트까지 같다
def test_nonfinite_fails_clearly(self):     # NaN, inf, 진폭 1e18 → ValueError, 글에 "유한"
def test_three_minutes_under_three_seconds(self)
def test_silence_short_and_empty_pass(self):   # 무음 3초 n 2068 · 1,000샘플 n 1 · 빈 음원 n 1, 모두 ref == 1e-12
def test_decaying_sound_passes_with_negative_reference(self):   # 12초 동안 줄어들기만 하는 소리: 실패하지 않고 ref < 0
```

- [ ] **Step 2: 실패하는 것을 본다**

Run: `PYTHONUTF8=1 PYTHONIOENCODING=utf-8 python -m unittest tests/test_attack_prepare.py`
Expected: `AttributeError: module 'tango_chart_maker' has no attribute 'ATTACK_HOP'` (`attack_helpers.py` 를 불러오다가)

- [ ] **Step 3: `scipy.fft` 를 불러온다**

`    import scipy.signal as sps  # librosa 와 함께 설치된다` 바로 위에(같은 `try:` 안에) 한 줄:

```python
    import scipy.fft  # 어택 시각 계산의 스펙트럼
```

- [ ] **Step 4: 상수를 넣는다** (`HELL_PEAK = 2 …` 줄 다음, `MUSICAL_BASE` 줄 앞)

```python
# ── 어택 시각 (새 계산법. 설계: docs/superpowers/specs/2026-12-25-attack-time-design.md) ──
# 이 값들은 77곡의 기준 채보와 묶여 있다. 하나라도 바꾸면 모든 채보의 시각이 달라진다.
ATTACK_HOP = 32                 # 세기 곡선의 간격 1.45ms
ATTACK_N_FFT = 256              # 세기 곡선의 창 11.6ms
ATTACK_BIN_LO, ATTACK_BIN_HI = 1, 59   # 86Hz ~ 5kHz
ATTACK_EXPO = 0.3
ATTACK_STEP_MS = 20.0
ATTACK_SMOOTH_MS = 6.0          # 세기 곡선 고르기: 앞뒤 2칸씩 5칸(7.3ms) 평균이 된다
ATTACK_LOOK_BACK_MS = 70.0
ATTACK_FRONT_MS = 3.0
ATTACK_TOP_MAX_MS = 80.0
ATTACK_HYST = 0.3
ATTACK_FRACTION = 0.35
ATTACK_MIN_STEP = 0.12
ATTACK_PB_MIN = 0.15            # 노트 자기 프레임을 봉우리로 볼 최소 세기. HELL_MIN 보다 크면 안 된다 (값은 따로 둔다)
ATTACK_PB_NEAR = 2              # 자기 프레임이 봉우리가 아닐 때 옆 봉우리를 찾는 범위(프레임). HELL_PEAK 와 무관하고 아래 간격 계산과 묶여 있다
ATTACK_NO_RISE_MS = 28.0        # 오름을 못 찾은 노트와 격자 노트: 봉우리(자리) 앞 28ms
ATTACK_BAND_FAR_MS = 35.0       # 답의 한도: 봉우리 앞 35ms ...
ATTACK_BAND_NEAR_MS = 20.0      # ... ~ 20ms
ATTACK_SHIFT_MS = 17.0          # 77곡 전체의 가운데 자리를 지금과 같게 두는 상수
ATTACK_FPS = SR / ATTACK_HOP
ATTACK_PLAIN_MS = ATTACK_NO_RISE_MS - ATTACK_SHIFT_MS   # 덜 옮긴 자리 = 격자 노트 자리: 프레임 시각 − 11ms
KEEP_GAP_MS = 120               # Hell 밖: 이웃한 두 노트 시작 사이 최소 간격 (새 시각으로)
assert ATTACK_PB_MIN <= HELL_MIN, "ATTACK_PB_MIN 이 HELL_MIN 보다 크면 Hell 의 봉우리 노트가 격자 노트 취급이 된다"
assert MIN_GAP_MS - ((ATTACK_PB_NEAR + 0.5) * 1000 * HOP / SR - ATTACK_BAND_NEAR_MS + ATTACK_SHIFT_MS) >= KEEP_GAP_MS, \
    "프레임 시각으로 되돌려도 간격이 KEEP_GAP_MS 에 못 미칠 수 있다 (MIN_GAP_MS·ATTACK_PB_NEAR·한도·평균 자리 상수가 묶여 있다)"
```

- [ ] **Step 5: `_attack_step(x, h)` 와 `attack_prepare(y, pb)` 를 `fine_attack_slope` 다음에 넣는다**

설계 문서 부록 가)의 `def _attack_step` 부터 `attack_prepare` 의 `return {…}` 까지를 글자 그대로 옮긴다(이 두 함수에는 바꿀 이름이 없다).

- [ ] **Step 6: 통과하는 것을 본다**

Run: `PYTHONUTF8=1 PYTHONIOENCODING=utf-8 python -m unittest discover tests`
Expected: `Ran 36 tests` … `OK`

- [ ] **Step 7: Commit** (허락이 있을 때)

```bash
git add tango_chart_maker.py tests/attack_helpers.py tests/attack_oracle_a.py tests/attack_oracle_b.py tests/test_attack_oracle.py tests/test_attack_prepare.py
git commit -m "어택 시각: 상수와 세기 곡선 준비(attack_prepare). 설계 문서 부록의 코드를 tests/ 에 대조용으로 둠"
```

---

### Task 3: 봉우리 고르기와 새 시각 (규칙 1)

**Files:**
- Modify: `tango_chart_maker.py` — `attack_prepare` 다음
- Test: `tests/test_attack_time.py` (← `FILES/tests/`)

**Interfaces:**
- Consumes: Task 2 의 상수와 `attack_prepare`.
- Produces: `attack_frame_peak(pb, t) -> float | None` (봉우리의 시각(초)), `attack_locate(ctx, T) -> float | None` (오름을 찾은 자리(초)), `attack_time(ctx, t) -> tuple[float, str]` (새 시각(초), 이름표 `attack`·`far`·`near`·`fallback`·`grid`).

- [ ] **Step 1: `FILES/tests/test_attack_time.py` 를 `tests/` 에 그대로 복사한다**

시험이 적어 둔 값(만든 입력은 `tests/attack_helpers.py`):

```python
# 봉우리 고르기: pb 60프레임, 노트는 20번 프레임. peak({프레임: 높이}) → 고른 프레임
self.assertEqual(self.peak({20: 0.15}), 20);  self.assertEqual(self.peak({20: 0.149}), None)
self.assertEqual(self.peak({20: 0.16, 22: 0.9}), 20)          # 자기 프레임이 약한 혹이면 두 프레임 옆의 센 봉우리보다 먼저
self.assertEqual(self.peak({20: 0.5, 21: 0.5}), 20)           # 높이가 같은 이웃이 있어도 자기 프레임
self.assertEqual(self.peak({19: 0.25}), 19);  self.assertEqual(self.peak({22: 0.20}), 22);  self.assertEqual(self.peak({23: 0.9}), None)
self.assertEqual(self.peak({19: 0.19}), None);  self.assertEqual(self.peak({21: 0.25, 24: 0.3}), None)
self.assertEqual(self.peak({18: 0.3, 22: 0.5}), 22);  self.assertEqual(self.peak({18: 0.5, 22: 0.3}), 18)
self.assertEqual(self.peak({18: 0.4, 22: 0.4}), 22);  self.assertEqual(self.peak({19: 0.4, 21: 0.4}), 21)   # 높이가 같으면 뒤 프레임
self.assertEqual(self.peak({21: 0.5}, t=20.6 / PF), 21)       # 프레임 번호는 반올림
# pb 의 양 끝: 0번·59번은 자기 봉우리가 아니고, 옆 봉우리는 3 ~ 56번에서만 찾는다

# 오름 찾기: 세기 곡선이 300칸부터 10칸 동안 0 → 10 으로 곧게 오른다 (ramp()). 35% 높이는 303.5칸
self.assertAlmostEqual(g.attack_locate(self.ctx(40), 40 / PF), 303.5 / AF, places=9)
# 봉우리 40번 → (457ms, "attack"), 41번 → (458, "far"), 39번 → (450, "near")
# ref 를 50 으로 주면 "attack", 80 으로 주면 (453, "fallback")   — 가장 센 계단 8.57 과 0.12 × ref
# 평평한 곡선 → (453, "fallback").  봉우리 없음 → attack_time(ctx, 0.5) == (0.489, "grid"), attack_time(ctx, 0.005) == (0.0, "grid")
self.assertIsNone(g.attack_locate(self.ctx(40), 0.004))       # 찾는 범위가 3칸보다 좁다
ctx = curve_ctx(10 - 0.001 * np.arange(600), np.zeros(3), ref=-1.0)
self.assertEqual([g.attack_locate(ctx, k / PF) for k in range(80)], [None] * 80)   # 가장 센 계단이 0 이하

# 만든 소리: 10초, 1초마다 음 하나(tones(10, np.arange(0.5, 10, 1.0))), 봉우리는 round((시작 + 0.03) × PF)
[516, 1515, 2513, 3512, 4512, 5512, 6512, 7517, 8515, 9514]   # ms. 소리를 0.01배·10배·float64 로 바꿔도 같다
["far", "far", "far", "attack", "attack", "attack", "attack", "far", "far", "far"]
# 0.02초에 시작해 10초 동안 사그라지는 음 하나(기준값이 음수): attack_time(ctx, 4 / PF) → (32ms, "attack")
# 느린 어택(swells: 음마다 0.12초에 걸쳐 커진다), 봉우리는 round((시작 + 0.12) × PF): 모두 "far",
#   [597, 1607, 2606, 3604, 4603, 5601, 6600, 7598, 8597, 9607] ms
# 무음 3초·1,000샘플·빈 음원 → attack_time(ctx, 0.5) == (0.489, "grid")
# 12초 동안 줄어들기만 하는 소리에서 모든 프레임을 봉우리로: 오류 없이 유한한 0 이상의 답
# 무작위 곡선 5,760번: attack_time 과 attack_frame_peak 가 부록과 똑같다
```

- [ ] **Step 2: 실패하는 것을 본다**

Run: `PYTHONUTF8=1 PYTHONIOENCODING=utf-8 python -m unittest tests/test_attack_time.py`
Expected: 시험 23개가 모두 `AttributeError` (`attack_frame_peak`·`attack_locate`·`attack_time` 이 없다)

- [ ] **Step 3: `attack_frame_peak(pb, t)`, `attack_locate(ctx, T)`, `attack_time(ctx, t)` 를 `attack_prepare` 다음에 넣는다**

설계 문서 부록 가)의 세 함수를 옮기되 이름 넷만 바꾼다. 다른 것은 글자 그대로다.

| 부록 | 생성기 |
|---|---|
| `ATTACK_SR / ATTACK_PB_HOP` | `SR / HOP` |
| `ATTACK_PB_HOP / ATTACK_SR` | `HOP / SR` |
| `ATTACK_SNAP_MIN` | `SNAP_MIN` |
| `ATTACK_SNAP_PEAK` | `SNAP_PEAK` |

- [ ] **Step 4: 통과하는 것을 본다**

Run: `PYTHONUTF8=1 PYTHONIOENCODING=utf-8 python -m unittest discover tests`
Expected: `Ran 59 tests` … `OK`

- [ ] **Step 5: Commit** (허락이 있을 때)

```bash
git add tango_chart_maker.py tests/test_attack_time.py
git commit -m "어택 시각: 봉우리 고르기와 새 시각(attack_frame_peak, attack_locate, attack_time)"
```

---

### Task 4: 옛 계산의 이름 바꾸기, 규칙 2·3·4·7

**Files:**
- Modify: `tango_chart_maker.py` — `refine_time`(336행)·`refine_notes`(351행)·`hell_steps`(675행)의 이름과 그것을 부르는 곳, `refine_notes` 다음, `check_no_overlap` 다음
- Test: `tests/test_attack_rules.py` (← `FILES/tests/`)

**Interfaces:**
- Consumes: `attack_time(ctx, t)`, `audible(a, t, melody=False)`, `REFINE_MIN_GAP_MS`, `HELL_GAP_MS`, `check_no_overlap(notes)`.
- Produces:
  - `legacy_refine_time(a, t) -> float`, `legacy_refine_notes(notes, a) -> list`, `legacy_hell_steps(a, base) -> list[tuple]` — 옛 `refine_time`·`refine_notes`·`hell_steps` 그대로이고 이름만 다르다.
  - `attack_plain(t: float) -> float` — `max(t - ATTACK_PLAIN_MS / 1000, 0.0)`.
  - `attack_checked(a, t, melody, level=0) -> tuple[float, str]` — 규칙 2. 세기 곡선은 `a["attack"]` 에서 꺼낸다.
  - `refine_notes_attack(notes, a) -> tuple[list, list[tuple[str, str]]]` — 규칙 3·4. `notes` 는 프레임 시각 채보, 돌려주는 것은 (새 채보, 노트마다 (시작 이름표, 끝 이름표). 짧은 노트의 끝 이름표는 `""`).
  - `final_check(notes, hell: bool, frame_notes=None, where="") -> None` — 규칙 7. 어긋나면 `ValueError`, 겹치거나 같은 발이 이어지면 `check_no_overlap` 의 `RuntimeError`.

- [ ] **Step 1: `FILES/tests/test_attack_rules.py` 를 `tests/` 에 그대로 복사한다**

시험이 적어 둔 값(`fake_times({프레임 시각 ms: (옮기는 양 초, 이름표)})` 로 `g.attack_time` 을 바꿔 끼운다. `flat_analysis` 는 곡 경계 안이면 어디서나 들리는 분석):

```python
# 규칙 2 (attack_checked). 새 시각이 프레임 시각 − 40ms 일 때
self.assertEqual(g.attack_checked(flat_analysis(300, start=1.0), 1.2, False), (1.16, "far"))
# 곡 시작 1.0초, 프레임 시각 1.0초: 새 시각 0.960 은 안 들림 → (0.989, "far>plain").  곡 시작 1.025초면 → (1.0, "far>frame")
# level=1 → (1.189, "gap>plain"),  level=2 → (1.2, "gap>frame"),  level=1 인데 덜 옮긴 자리가 곡 끝 뒤면 → (1.2, "gap>frame")
# 조용하고 어택 없는 분석(hp=0.05): melody=True → (1.16, "far"), melody=False → (1.2, "far>frame")

# 규칙 3·4 (refine_notes_attack)
[[1000,0,0,"p",0],[1150,1,0,"p",0]] + {1000:(+0.015,"near"), 1150:(-0.030,"far")} → 시작 [1015, 1139], 이름표 [("near",""),("gap>plain","")]
[[1000,0,0,"p",0],[1150,1,0,"p",0]] + {1000:(+0.020,"near"), 1150:(-0.020,"far")} → 시작 [1020, 1150], 이름표 [("near",""),("gap>frame","")]
같은 입력(첫 줄) + 곡 끝 1.135초 → 시작 [1015, 1150], 둘째 이름표 ("gap>frame","")        # 단계 1 에서 덜 옮긴 자리가 안 들림
[[50,0,0,"p",0],[400,1,0,"p",0]] + {50:(-0.040,"far"), 400:(0,"attack")} → 첫 노트 10ms, ("far","")   # 첫 노트는 간격을 보지 않는다
[[1000,0,1100,"m",0],[1400,1,0,"p",0]] + {1000:(+0.020,"near"), 1100:(-0.045,"far"), 1400:(0,"attack")}
    → 첫 노트 [989,0,1089,"m",0], ("gap>plain","gap>plain")                              # 35ms 가 되므로 시작과 끝이 함께 한 단계
[[1000,0,1400,"m",0],[1380,1,0,"p",0]] 모두 −10ms → [[990,0,1370,"m",0],[1370,1,0,"p",0]]      # 규칙 4
[[5,0,11,"m",0],[400,1,0,"p",1]] (봉우리 없음) → [[5,0,11,"m",0],[389,1,0,"p",1]], [("gap>frame","gap>frame"),("grid","")]
[[1000,0,1030,"m",0],[1400,1,0,"p",0]] (프레임 시각에서 이미 30ms) → 첫 노트 그대로, ("gap>frame","gap>frame"), final_check 통과
[] → ([], []);  [[1000,0,0,"p",1]] (봉우리 없음) → ([[989,0,0,"p",1]], [("grid","")])
# 무작위 채보 240개: 부록과 똑같고, 이름표 attack·far·near·fallback·grid·gap>plain·gap>frame·grid>frame·far>plain 이 모두 나온다

# 규칙 7 (final_check)
통과: 간격 120ms, Hell 85ms, 빈 채보
ValueError: 간격 119ms(글에 where), Hell 84ms, 시각 −1, 긴 노트 39ms(프레임 시각에서 이미 30ms 였으면 통과),
            긴 노트가 짧은 노트로 / 짧은 노트가 긴 노트로 바뀜
RuntimeError: 같은 발이 이어짐, 긴 노트가 끝나기 전에 다음 노트
```

- [ ] **Step 2: 실패하는 것을 본다**

Run: `PYTHONUTF8=1 PYTHONIOENCODING=utf-8 python -m unittest tests/test_attack_rules.py`
Expected: `AttributeError: module 'tango_chart_maker' has no attribute 'legacy_refine_time'` (`attack_oracle_b.py` 를 불러오다가)

- [ ] **Step 3: 옛 계산의 이름을 바꾼다** (동작은 그대로)

- `def refine_time(a, t)` → `def legacy_refine_time(a, t)`
- `def refine_notes(notes, a)` → `def legacy_refine_notes(notes, a)`, 그 안의 `refine_time(` 두 곳 → `legacy_refine_time(`
- `def hell_steps(a, base)` → `def legacy_hell_steps(a, base)`, 그 안의 `refine_time(` 두 곳 → `legacy_refine_time(`
- `process` 안의 `refine_notes(` 세 곳 → `legacy_refine_notes(`, `hell_steps(` 한 곳 → `legacy_hell_steps(` (이 Task 에서는 `process` 가 아직 옛 계산으로 채보를 만든다)
- 세 함수의 설명글 첫 줄로 넣고(있던 첫 줄은 둘째 줄로 내린다): `옛 계산: Hell 의 노트 고르기(hell_notes_attack)와 대조에만 쓴다.` `legacy_hell_steps` 의 설명글 안 `refine_time` 은 `legacy_refine_time` 으로. `process` 의 줄 끝 주석 `# hell_steps 가 이미 …` 도 `legacy_hell_steps` 로.

확인(Step 4 를 하기 전에): `grep -nE "(^|[^_a-z])(refine_time|refine_notes|hell_steps)\(" tango_chart_maker.py` 가 아무것도 찍지 않는다. (줄 번호는 모두 고치기 전, Task 2 를 하기 전 파일의 것이다. Task 2 부터는 이름으로 찾는다.)

- [ ] **Step 4: `attack_plain`, `attack_checked`, `refine_notes_attack` 를 `legacy_refine_notes` 다음에, `final_check` 를 `check_no_overlap` 다음에 넣는다**

설계 문서 부록 나)의 `plain`, `checked`, `refine_notes_attack`, `final_check` 를 옮기되 아래만 바꾼다.

| 부록 | 생성기 |
|---|---|
| `g.` 과 `A.` | 뗀다 (`g.audible` → `audible`, `A.attack_time` → `attack_time`, `g.REFINE_MIN_GAP_MS` → `REFINE_MIN_GAP_MS` …) |
| `def plain(t)` / `PLAIN_MS` | `def attack_plain(t)` / `ATTACK_PLAIN_MS` |
| `def checked(a, ctx, t, melody, level=0)` | `def attack_checked(a, t, melody, level=0)`. 안에서 `attack_time(a["attack"], t)`, `attack_plain(t)` |
| `def refine_notes_attack(notes, a, ctx)` | `def refine_notes_attack(notes, a)`. 안에서 `attack_checked(a, …, level)` (`ctx` 를 넘기지 않는다) |
| `final_check` | 그대로 (`g.` 만 뗀다) |

부록의 `KEEP_GAP_MS`, `PLAIN_MS`, `legacy_refine_time = …`, `legacy_refine_notes = …` 네 줄은 옮기지 않는다(Task 2 의 상수와 Step 3 의 이름이 그것이다).

- [ ] **Step 5: 통과하는 것을 본다**

Run: `PYTHONUTF8=1 PYTHONIOENCODING=utf-8 python -m unittest discover tests`
Expected: `Ran 81 tests` … `OK`

- [ ] **Step 6: Commit** (허락이 있을 때)

```bash
git add tango_chart_maker.py tests/test_attack_rules.py
git commit -m "어택 시각: 들림 안전장치·간격·긴 노트 끝·마지막 검사(규칙 2·3·4·7). 옛 계산은 legacy_ 이름으로"
```

---

### Task 5: Hell (규칙 5)

**Files:**
- Modify: `tango_chart_maker.py` — `legacy_hell_steps` 다음
- Test: `tests/test_attack_hell.py` (← `FILES/tests/`)

**Interfaces:**
- Consumes: `attack_checked(a, t, melody, level=0)`, `attack_rise(a, t)`, `legacy_refine_time(a, t)`, `audible`, `HELL_*` 상수, `legacy_hell_steps`(시험이 대조에 쓴다).
- Produces: `hell_notes_attack(a, hard_legacy, jump_new, end) -> tuple[list, list[tuple[str, str]], list]` — (새 Hell 채보, 이름표 `[(시작, "")]`, 오늘의 Hell 채보). `hard_legacy` = `legacy_refine_notes(프레임 시각의 박자 hard, a)`, `jump_new` = 새 박자 hard(= 리듬 점프) 채보, `end` = `a["sound_end"]`. 이름표는 `base`(리듬 점프의 새 시각을 그대로), `old(gap85)`(옛 시각으로 되돌림), 그 밖은 규칙 1·2 의 이름표.

- [ ] **Step 1: `FILES/tests/test_attack_hell.py` 를 `tests/` 에 그대로 복사한다**

시험이 적어 둔 값(`hell_analysis({프레임: 높이})`: 봉우리마다 옛 시각은 봉우리 − 21.8ms, 새 시각은 봉우리 − 11ms. 프레임 50·110 은 박자 hard 노트, 80·140 은 Hell 에만 있는 봉우리):

```python
새 Hell   [[569,0,0,"p",0],[918,1,0,"q",0],[1266,0,0,"h",0],[1614,1,0,"q",0]], 이름표 base / fallback / base / fallback
오늘 Hell [[559,0,0,"p",0],[907,1,0,"q",0],[1255,0,0,"h",0],[1604,1,0,"q",0]] == to_notes(cut_tail(legacy_hell_steps(a, 옛 박자 hard), end))
attack_time 을 엉터리(t + 0.3초)로 바꾸고 리듬 점프 시각도 바꿔도: 발·종류·강박과 오늘 Hell 은 그대로
attack_checked 는 Hell 에만 있는 봉우리마다 한 번, (80 / PF, False)·(140 / PF, False) 로 불린다   # 반올림하지 않은 프레임 시각, 멜로디 아님
리듬 점프의 시각을 600·1300 으로 주면 Hell 의 base 노트가 600·1300
85ms 정리 (리듬 점프 첫 노트, 둘째 노트의 새 시각):
  (833, 1266) → [833, 918, 1266, 1614] base/fallback/base/fallback          # 정확히 85ms 는 둔다
  (834, 1266) → [559, 907, 1266, 1614] old(gap85)/old(gap85)/base/fallback  # 84ms: 둘 다 옛 시각
  (950, 1266) → [559, 907, 1266, 1614] 같은 이름표                           # 순서가 뒤바뀐 쌍
  (830, 990)  → [559, 907, 1255, 1614] old/old/old/fallback                 # 되돌린 뒤 새로 가까워진 쌍은 다음 바퀴에서
정수 ms: 옛 시각 71983·72088 인 두 base 노트에 새 시각 72010·72095 → 그대로 [72010, 72095] (초로 빼면 0.0849999… 라 틀린다)
곡 끝 1.61초: 마지막 봉우리 노트는 (1625, "fallback>frame"), 오늘 시각 1604
end 를 1.255 로 주면: 새 [569, 918], 오늘 [559, 907]                        # 자르기는 옛 시각으로
fine=[1.0, 1.5] (첫 박보다 앞의 노트 둘, 마지막 박보다 뒤의 노트 하나) → 종류·강박 [["q",0],["q",0],["h",0],["p",0]]
봉우리 {80: 0.9, 81: 0.9} (점수와 옛 시각이 같다) → 새 [929], 오늘 [907]       # 뒤 프레임(81번) − 11ms
무작위 120번(노트 3,000개 넘게): 부록과 똑같고, 오늘 Hell 이 legacy_hell_steps 와 같고, final_check(…, True) 통과,
  이름표 base·old(gap85)·attack·far·near·fallback 이 모두 나온다
```

- [ ] **Step 2: 실패하는 것을 본다**

Run: `PYTHONUTF8=1 PYTHONIOENCODING=utf-8 python -m unittest tests/test_attack_hell.py`
Expected: `AttributeError: module 'tango_chart_maker' has no attribute 'hell_notes_attack'` (시험 11개가 모두 오류)

- [ ] **Step 3: `hell_notes_attack(a, hard_legacy, jump_new, end)` 를 `legacy_hell_steps` 다음에 넣는다**

설계 문서 부록 나)의 `hell_notes_attack` 을 옮기되 아래만 바꾼다. 후보 고르기(점수, 옛 시각, 출처, 번호의 네 값을 모두 내림차순으로 정렬), 옛 시각으로 자르기, 종류·강박, 정수 ms 의 85ms 정리는 글자 그대로다.

| 부록 | 생성기 |
|---|---|
| `def hell_notes_attack(a, ctx, hard_legacy, jump_new, end)` | `def hell_notes_attack(a, hard_legacy, jump_new, end)` |
| `g.` | 뗀다 |
| `checked(a, ctx, ident / fps, False)` | `attack_checked(a, ident / fps, False)` |

- [ ] **Step 4: 통과하는 것을 본다**

Run: `PYTHONUTF8=1 PYTHONIOENCODING=utf-8 python -m unittest discover tests`
Expected: `Ran 92 tests` … `OK`

- [ ] **Step 5: Commit** (허락이 있을 때)

```bash
git add tango_chart_maker.py tests/test_attack_hell.py
git commit -m "어택 시각: Hell 은 노트 고르기를 옛 계산 그대로 두고 시각만 새로(hell_notes_attack)"
```

---

### Task 6: 생성기에 잇기 (`analyze`, `build_charts`, `process`, `main`)

**Files:**
- Modify: `tango_chart_maker.py` — `analyze` 의 `return`, `process` 앞(새 함수), `process`, `main`, 옛 계산의 주석
- Test: `tests/test_attack_wiring.py` (← `FILES/tests/`)

**Interfaces:**
- Consumes: Task 2 ~ 5 의 함수.
- Produces:
  - `analyze(path)` 가 돌려주는 사전에 `"attack": attack_prepare(y, pb)` (파형 전체 `y` 로. `y_p` 가 아니다). `"fine_slope"` 는 그대로 둔다.
  - `build_charts(a, is_hell) -> tuple[dict, dict, dict]` — (채보 `{모드: 노트}`, 이름표 `{모드: [(시작, 끝)]}`, 찍을 정보 `{"hard_bias", "mus_bias", "melody_s", "holds"}`). 보통 곡의 모드는 `beat`·`beat_hard`·`musical`, Hell 곡은 `beat`·`hell`·`jump`. 파일을 쓰지 않는다. 마지막 검사까지 한다.
  - `process(path, out_dir, meta, catalog, seen, skip_existing, labels_dir=None)` — `labels_dir` 를 주면 `labels_dir/<곡id>.json` 에 `{모드: [[시작 이름표, 끝 이름표], …]}` 를 쓴다.
  - `main()` — `--labels-dir DIR`. 실패한 곡이 있으면 `index.json` 을 쓴 뒤 `sys.exit(1)`.

- [ ] **Step 1: `FILES/tests/test_attack_wiring.py` 를 `tests/` 에 그대로 복사한다**

시험은 만든 소리(12초, 0.5초마다 음 하나)를 임시 폴더에 wav 로 써서 실제로 분석한다(파일 하나에 1 ~ 5초).

```python
test_attack_curves_come_from_the_whole_waveform   # a["attack"] == attack_prepare(librosa.load(…), a["pb"]) (L·D·pb·h·n·ref), "fine_slope" 도 있다
test_ordinary_song            # 모드 beat·beat_hard·musical, 모드마다 (채보, 이름표) == refine_notes_attack(프레임 시각 채보, a), 긴 노트가 있다
test_hell_song                # 모드 beat·hell·jump, jump == refine_notes_attack(프레임 시각 박자 hard, a)[0],
                              # hell == hell_notes_attack(a, legacy_refine_notes(프레임 시각 박자 hard, a), jump, a["sound_end"])
test_new_times_are_computed_once_from_the_frame_charts   # refine_notes_attack 이 프레임 시각 채보로 모드마다 한 번만 불린다
test_every_chart_goes_through_the_final_check            # (False, 프레임 채보) ×2, Hell 은 (True, None)
test_empty_hell_chart_is_refused                          # RuntimeError
test_writes_charts_grid_and_labels    # 폴더에 audio.wav·beat.json·beat_hard.json·grid.json·musical.json, 채보 파일의 키는 bpm·mode·notes·version 뿐,
                                      # 이름표 파일은 모드마다 노트 수만큼의 [시작, 끝]
test_hell_song_writes_beat_hell_jump  # audio.wav·beat.json·grid.json·hell.json·jump.json, 이름표 폴더를 안 주면 만들지 않는다
test_failed_final_check_leaves_every_file_untouched   # final_check 가 ValueError 면: 있던 곡은 파일이 바이트까지 그대로, 새 곡은 폴더가 없고, 이름표도 안 쓴다
test_skip_existing_does_not_analyse_or_write_labels
test_main_ends_normally_when_every_song_is_made       # SystemExit 없음, 이름표 파일이 생긴다
test_main_fails_after_writing_the_index_when_a_song_failed   # 종료 코드 1, 출력에 "! 실패: 시험 실패", index.json 에는 성공한 곡이 있다
```

- [ ] **Step 2: 실패하는 것을 본다**

Run: `PYTHONUTF8=1 PYTHONIOENCODING=utf-8 python -m unittest tests/test_attack_wiring.py`
Expected: 실패와 오류가 난다. 예: `KeyError: 'attack'`, `AttributeError: module 'tango_chart_maker' has no attribute 'build_charts'`, `TypeError: process() got an unexpected keyword argument 'labels_dir'`

- [ ] **Step 3: `analyze` 가 세기 곡선을 함께 돌려주게 한다**

`return {…}` 의 `"fine_slope": fine_attack_slope(y_p),` 줄을 다음 두 줄로:

```python
        "fine_slope": fine_attack_slope(y_p),  # 옛 계산용: Hell 노트 고르기에만 쓴다
        "attack": attack_prepare(y, pb),         # 새 계산용 세기 곡선 (파형 전체로 만든다)
```

- [ ] **Step 4: `build_charts(a, is_hell)` 를 `process` 앞에 넣는다**

```python
def build_charts(a, is_hell):
    """분석 결과 → (채보 {모드: 노트}, 이름표 {모드: [(시작, 끝)]}, 찍을 정보). 파일은 쓰지 않는다.
    프레임 시각 채보를 모드마다 한 번 만들고 새 시각은 거기서 한 번만 계산한다(새 시각을 다시 넣지 않는다).
    Hell 은 옛 계산으로 노트를 고르고 시각만 새로 쓴다. 마지막 검사에 걸리면 ValueError·RuntimeError."""
    end = a["sound_end"]
    made = {"hard_bias": DENSITY_BIAS["beat_hard"], "mus_bias": 0.0, "melody_s": 0.0, "holds": {2: 0, 4: 0}}
    pre = {"beat": to_notes(cut_tail(beat_steps(a), end)),
           "beat_hard": to_notes(cut_tail(beat_steps_hard(a, made["hard_bias"]), end))}
    if not is_hell:  # Hell 곡은 종합 채보를 내놓지 않으니 만들지 않는다
        made["mus_bias"] = DENSITY_BIAS["musical"]
        steps, made["melody_s"], made["holds"] = musical_steps(a, made["mus_bias"])
        pre["musical"] = to_notes(cut_tail(steps, end))
    charts, labels = {}, {}
    for mode, frame_notes in pre.items():
        charts[mode], labels[mode] = refine_notes_attack(frame_notes, a)
        final_check(charts[mode], False, frame_notes, mode)
    if is_hell:
        hell, hell_labels, _ = hell_notes_attack(a, legacy_refine_notes(pre["beat_hard"], a), charts["beat_hard"], end)
        if not hell:  # 폴더를 만들기 전에 거절: 실패한 새 곡이 빈 폴더를 남기지 않게
            raise RuntimeError("Hell 채보가 비었음 (들리는 어택이 없음)")
        final_check(hell, True, None, "hell")
        # Hell 곡은 박자 easy·Hell 만 (박자 hard·종합 순위에는 나오지 않게).
        # 리듬 점프는 박자 hard 채보로 만드는데, 리듬 매니아 박자 hard 목록에 안 나오게 같은 채보를 jump 이름으로 둔다
        charts = {"beat": charts["beat"], "hell": hell, "jump": charts["beat_hard"]}
        labels = {"beat": labels["beat"], "hell": hell_labels, "jump": labels["beat_hard"]}
    return charts, labels, made
```

- [ ] **Step 5: `process` 가 `build_charts` 를 쓰게 한다**

1. 머리: `def process(path, out_dir, meta, catalog, seen, skip_existing, labels_dir=None):`
2. `a["variacion"] = …` 줄 다음부터 `song_dir.mkdir(…)` 줄 앞까지(옛 `end = a["sound_end"]` ~ `raise RuntimeError("Hell 채보가 비었음 …")`)를 모두 지우고 다음으로 바꾼다:

```python
    is_hell = bool((meta.get(sid) or {}).get("hell"))
    charts, labels, made = build_charts(a, is_hell)  # 마지막 검사까지 한다. 걸리면 여기서 멈춰 파일을 하나도 쓰지 않는다
    beat, beat_hard = charts["beat"], charts["jump" if is_hell else "beat_hard"]
    musical, hell = charts.get("musical", []), charts.get("hell")
    hard_bias, mus_bias, melody_s, holds = made["hard_bias"], made["mus_bias"], made["melody_s"], made["holds"]
```

3. `shutil.copyfile(…)` 다음의 주석 두 줄(`# Hell 곡은 박자 easy·Hell 만 …`, `# 리듬 점프는 …`)과 `charts = {…} if is_hell else {…}` 줄을 지운다(`build_charts` 가 돌려준 `charts` 를 그대로 쓴다).
4. `song_dir.mkdir(…)` 줄 **앞**에(2 에서 넣은 다섯 줄 바로 다음에) 넣는다. 이름표를 쓰다 실패해도 그 곡의 파일은 하나도 바뀌지 않는다:

```python
    if labels_dir:  # 대조용 이름표: 채보 파일에는 적지 않는다. 곡 파일보다 먼저 쓴다(이름표를 못 쓰면 그 곡의 파일은 하나도 바뀌지 않는다)
        Path(labels_dir).mkdir(parents=True, exist_ok=True)
        write_json(Path(labels_dir) / f"{sid}.json", {m: [list(p) for p in labs] for m, labs in labels.items()})
```

나머지(곡 정보, `catalog[sid]`, 찍는 줄)는 그대로다. `beat`·`beat_hard`·`musical`·`hell`·`hard_bias`·`mus_bias`·`melody_s`·`holds` 라는 이름을 그대로 쓰기 때문이다.

- [ ] **Step 6: `main` 에 `--labels-dir` 와 실패 코드를 넣는다**

1. `--skip-existing` 줄 다음에: `ap.add_argument("--labels-dir", help="(대조용) 노트마다 새 시각이 어떻게 정해졌는지의 이름표를 이 폴더에 <곡id>.json 으로 쓴다")`
2. `seen_this_run = {}` 다음에 `failed = []`
3. `out_dir.mkdir(…)` 다음에 `--labels-dir` 를 곡을 분석하기 전에 확인한다: `labels_dir = args.labels_dir or None`(빈 값은 주지 않은 것으로 본다), 결과 폴더와 같은 폴더면 한 줄로 알리고 `sys.exit(1)`(이름표 파일 `<곡id>.json` 이 `meta.json`·`index.json` 과 섞인다), 폴더를 만들 수 없으면 한 줄로 알리고 `sys.exit(1)`. 그리고 `process(f, out_dir, meta, catalog, seen_this_run, args.skip_existing)` → `process(f, out_dir, meta, catalog, seen_this_run, args.skip_existing, labels_dir=labels_dir)`, 그 `except` 의 `print(f"  ! 실패: {e}")` 다음에 `failed.append(f.name)`
4. 맨 끝의 `print("songs 폴더를 GitHub 저장소에 올리면 게임에 나옵니다.")` 앞에:

```python
    if failed:  # 목록은 다 쓴 다음에 실패로 끝낸다 (분석·마지막 검사·이름표 쓰기에서 걸린 곡은 파일이 하나도 바뀌지 않는다)
        print(f"실패한 곡 {len(failed)}개: {failed}")
        sys.exit(1)
```

- [ ] **Step 7: 옛 계산의 주석을 고친다** (동작은 바꾸지 않는다)

- 상수 `FINE_HOP`·`FINE_WIN`·`REFINE_BACK_MS`·`REFINE_MIN_RISE` 의 주석 첫머리 "어택 정밀 보정:" 을 "옛 어택 정밀 보정(Hell 노트 고르기에만 쓴다):" 로(`REFINE_FWD_MS` 의 주석에는 그 첫머리가 없으니 그대로 둔다). `REFINE_MIN_GAP_MS` 는 새 계산도 쓰므로 주석을 `# 옛 어택 정밀 보정: 옮긴 뒤 앞 노트와 이보다 가까워지면 옮기지 않는다. 새 계산에서는 길게 누르는 노트의 최소 길이로 쓴다` 로 한다.
- `fine_attack_slope` 의 설명글 첫 줄을 `"""옛 어택 정밀 보정용(지금은 Hell 의 노트 고르기에만 쓴다): …` 로 시작하게 하고, 끝에 한 줄: `노트의 시각은 attack_prepare·attack_time 이 정한다.`
- 맨 위 모듈 설명글의 "모든 모드:" 문단 끝에 한 줄: `마지막으로 노트마다 소리가 커지기 시작하는 자리를 재서 시각을 다듬는다 (어택 시각. attack_time)`

- [ ] **Step 8: 통과하는 것을 본다**

Run: `PYTHONUTF8=1 PYTHONIOENCODING=utf-8 python -m unittest discover tests`
Expected: `Ran 104 tests` … `OK`

- [ ] **Step 9: Commit** (허락이 있을 때)

```bash
git add tango_chart_maker.py tests/test_attack_wiring.py
git commit -m "어택 시각 계산 교체: 모든 채보의 노트 시각을 새 계산으로(Hell 은 노트 고르기 그대로). 마지막 검사에 걸리면 그 곡은 쓰지 않고 실행은 실패로 끝난다"
```

---

### Task 7: 대조 도구

**Files:**
- Create: `tools/attack_compare.py` (← `FILES/tools/attack_compare.py`)
- Modify: `tools/regen_listed.py` — `main` 앞(새 함수), `main` 의 인자와 `subprocess.Popen` 줄
- Test: `tests/test_attack_compare.py` (← `FILES/tests/`), `tests/test_regen_listed.py` (시험 하나 더함)

**Interfaces:**
- Consumes: `chart_fingerprint.fingerprint`, 생성기의 `--labels-dir`, 기준 파일의 짜임(`by_chart["<곡id>.<모드>"]` = `start` 목록, `end` `{노트 번호: ms}`, `labels` 이름 목록, `start_label` 번호 목록, `end_label` `{노트 번호: 번호}`. `fingerprint_new`, `fingerprint_today_songs`, `charts`, `notes`).
- Produces:
  - `attack_compare.versions() -> dict[str, str | None]`, `compare(new_dir, reference, songs_dir, labels_dir=None) -> dict` (키 `charts`, `notes`, `missing`, `structure`, `start`, `end`, `label`(이름표를 안 견주면 `None`), `max_ms`, `shifts`, `examples`), `level_changes(new_dir, songs_dir) -> list[tuple]`, `other_index_changes(new_dir, songs_dir) -> list[str]`, `main(argv=None) -> int` (같으면 0, 다르면 1, mutagen 이 없으면 2).
  - `regen_listed.generator_command(generator, files, out, labels_dir=None) -> list[str]`, `regen_listed.py --labels-dir DIR`.

- [ ] **Step 1: 시험을 가져오고 더한다**

`FILES/tests/test_attack_compare.py` 를 `tests/` 에 그대로 복사한다(시험 여섯: 같을 때 0 으로 끝나고 "기준 채보와 같다"·"s beat 1.0 → 1.01" 을 찍는다 / 이름표 폴더가 없으면 이름표를 건너뛴다 / 시작·끝·이름표·발이 하나씩 다르면 `(1, 1, 1, 1)`, 가장 큰 차이 4ms, 1 로 끝난다 / 없는 채보와 없는 이름표 / mutagen 이 없으면 2 로 끝난다 / index.json 의 달라진 값).

`tests/test_regen_listed.py` 의 `if __name__ == "__main__":` 앞에:

```python
class GeneratorCommandTest(unittest.TestCase):
    def test_labels_dir_is_passed_on(self):
        import regen_listed
        self.assertEqual(regen_listed.generator_command("gen.py", ["a.mp3", "b.mp3"], "out"),
                         [sys.executable, "gen.py", "a.mp3", "b.mp3", "--out", "out"])
        self.assertEqual(regen_listed.generator_command("gen.py", ["a.mp3"], "out", "lab")[-2:], ["--labels-dir", os.path.abspath("lab")])
```

- [ ] **Step 2: 실패하는 것을 본다**

Run: `PYTHONUTF8=1 PYTHONIOENCODING=utf-8 python -m unittest tests/test_attack_compare.py tests/test_regen_listed.py`
Expected: `ModuleNotFoundError: No module named 'attack_compare'`, `AttributeError: module 'regen_listed' has no attribute 'generator_command'`

- [ ] **Step 3: `FILES/tools/attack_compare.py` 를 `tools/` 에 그대로 복사한다**

- [ ] **Step 4: `tools/regen_listed.py` 가 `--labels-dir` 를 생성기에 넘기게 한다**

`def main(argv=None):` 앞에:

```python
def generator_command(generator, files, out, labels_dir=None):
    """생성기를 부르는 명령줄"""
    cmd = [sys.executable, generator, *files, "--out", out]
    if labels_dir:
        cmd += ["--labels-dir", os.path.abspath(labels_dir)]
    return cmd
```

`--generator` 인자 다음에 `ap.add_argument("--labels-dir", help="생성기에 그대로 넘긴다: 노트마다의 이름표를 이 폴더에 쓴다 (tools/attack_compare.py 용)")`, 그리고 `subprocess.Popen([sys.executable, args.generator, *files, "--out", out], cwd=ROOT, env=env,` 의 목록을 `generator_command(args.generator, files, out, args.labels_dir)` 로. 파일 맨 위 설명글의 사용법 줄에 `[--labels-dir 폴더]` 를 더한다.

- [ ] **Step 5: 통과하는 것을 본다**

Run: `PYTHONUTF8=1 PYTHONIOENCODING=utf-8 python -m unittest discover tests`
Expected: `Ran 111 tests` … `OK`

- [ ] **Step 6: Commit** (허락이 있을 때)

```bash
git add tools/attack_compare.py tools/regen_listed.py tests/test_attack_compare.py tests/test_regen_listed.py
git commit -m "대조 도구: 새 채보 폴더를 기준 채보와 견준다(시각·이름표·지문·옮겨진 양). regen_listed 에 --labels-dir"
```

---

### Task 8: 77곡 다시 만들기와 받아들이는 기준

**Files:**
- Modify: `README.md` — 20행의 문단, "채보 확인 도구" 목록(62 ~ 64행), `tools/chart_audit.py` — `--strict` 도움말(201 ~ 203행)
- 만들어지는 것(저장소 밖): `WORK/songs_new/`, `WORK/labels_new/`, 기록 파일

**Interfaces:**
- Consumes: Task 1 의 `WORK/songs_today`(지문 확인을 마친 것), Task 6 의 생성기, Task 7 의 도구, 기준 파일.

- [ ] **Step 1: Task 1 Step 7 이 끝났고 지문이 `c271c679…4b95` 였는지 확인한다.** 아니면 여기서 멈춘다.

- [ ] **Step 2: 고친 생성기로 77곡을 `WORK` 에 다시 만든다 (20 ~ 65분. 뒤에서 돌린다)**

```bash
WORK="$LOCALAPPDATA/Temp/trt-attack-time"
PYTHONUTF8=1 PYTHONIOENCODING=utf-8 python tools/regen_listed.py "$WORK/songs_new" --labels-dir "$WORK/labels_new" > "$WORK/regen_new.log" 2>&1; echo "종료 코드 $?"
tail -3 "$WORK/regen_new.log"; grep -c "! 실패" "$WORK/regen_new.log" || true   # 0 이 찍힌다(grep 은 0개일 때 종료 코드 1 로 끝난다)
```
Expected: `종료 코드 0`, `요약: 기대 77곡 중 새로 만들어진 곡 77곡 (생성기 종료 코드 0)`, 실패 줄 `0`.

- [ ] **Step 3: 기준 채보와 견준다**

```bash
WORK="$LOCALAPPDATA/Temp/trt-attack-time"
PYTHONUTF8=1 PYTHONIOENCODING=utf-8 python tools/attack_compare.py "$WORK/songs_new" --labels-dir "$WORK/labels_new"; echo "종료 코드 $?"
```
Expected (계획을 쓸 때 저장해 둔 분석으로 만든 채보에서 나온 줄 그대로):

```
환경: python 3.12.10 · numpy 2.5.4 · scipy 1.18.1 · librosa 1.0.0 · soundfile 0.14.0 · soxr 1.1.0 · mutagen 1.48.1 · numba 0.68.1
채보 231개(기준 231) · 노트 69643개(기준 69643) · 없는 채보 0개
발·종류·강박·긴 노트 여부가 지금 채보와 다른 곳 0 · 시작이 기준과 다른 노트 0 · 끝 0 · 이름표 0
지금 채보에서 옮겨진 양: 가운데 0ms · 평균 -0.02ms · -39 ~ +48ms · 30ms 넘게 120개 · 45ms 넘게 3개
지문(새 채보)  e0cf3348b2a95a605ff825183e31f2f6a123130409d5c9c7d09ae6a668f943e4  기준과 같음
지문(지금 songs) c271c679a1b686dcc9e831a3e54c992e13be7a18a740ff9c4439f3b0e53f4b95  기준을 만들 때와 같음
index.json 난이도가 달라진 곳 1: osvaldo-pugliese-maleza beat 0.87 → 0.88
index.json 에서 난이도 말고 다른 값이 달라진 곡 0
결과: 기준 채보와 같다
종료 코드 0
```
한 줄이라도 다르면 멈추고, 다른 노트의 수와 크기(도구가 찍는 보기 20개)를 적어 알린다. 값을 맞추려고 상수나 규칙을 바꾸지 않는다.

- [ ] **Step 4: 안 들리는 노트를 센다**

```bash
WORK="$LOCALAPPDATA/Temp/trt-attack-time"
# 77곡의 음원을 다시 풀어서 몇 분 걸린다(뒤에서 돌린다)
PYTHONUTF8=1 PYTHONIOENCODING=utf-8 python tools/chart_audit.py "$WORK/songs_new" --compare songs > "$WORK/audit.log" 2>&1; grep -A 6 "== mode totals ==" "$WORK/audit.log"; tail -6 "$WORK/audit.log"
# 곡마다 분석을 다시 해서 20 ~ 65분 걸린다(뒤에서 돌린다)
PYTHONUTF8=1 PYTHONIOENCODING=utf-8 python tools/chart_audit.py "$WORK/songs_new" --strict > "$WORK/audit_strict.log" 2>&1; tail -8 "$WORK/audit_strict.log"
```
Expected: `== mode totals ==` 아래 다섯 줄(beat·beat_hard·musical·hell·jump)의 `inaudible` 이 모두 0(지금도 0)이고, 끝에 `노트 수가 5% 넘게 바뀐 곡 (0)`, `난이도 목표 위로 벗어난 곡 (없어야 함) (0)`. `--strict` 기록의 끝 다섯 줄은 `strict` 가 모두 0(지금 합계 13). 그리고 `grid.json` 은 달라지지 않는다: `for d in "$WORK"/songs_new/*/; do cmp -s "$d/grid.json" "songs/$(basename "$d")/grid.json" || echo "grid 다름: $d"; done` 이 아무것도 찍지 않는다.

- [ ] **Step 5: 글을 고친다**

`README.md` 20행의 "마지막으로 노트마다 소리를 1.45ms 간격으로 다시 재서, 소리가 가장 가파르게 커지는 순간(어택)으로 옮깁니다. 분석 간격(11.6ms)으로만 맞추면 노트가 어택을 다 지나 소리가 꼭대기일 때(평균 17~20ms 늦게) 찍히기 때문입니다." 두 문장을 다음으로 바꾼다(문단의 앞뒤 문장은 그대로):

```
마지막으로 노트마다 소리 세기를 1.45ms 간격으로 다시 재서, 소리가 커지기 시작하는 자리를 찾아 노트를 그보다 17ms 뒤에 둡니다(17ms 는 2026년 12월의 77곡을 모두 합쳐 보았을 때 노트 자리의 가운데가 예전과 같아지도록 정한 값입니다. 곡 하나만 보면 6ms 앞 ~ 11ms 뒤로 옮겨질 수 있습니다). 잰 자리는 분석에서 소리가 가장 세게 잡힌 순간보다 20 ~ 35ms 앞일 때만 그대로 쓰고, 벗어나면 그 범위의 끝으로, 찾지 못하면 28ms 앞으로 칩니다. 그래서 노트는 가장 세게 잡힌 순간보다 3 ~ 18ms 앞(찾지 못하면 11ms 앞)에 놓입니다. 들리지 않는 자리로는 옮기지 않고, 앞 노트와 120ms(Hell 은 85ms)보다 가까워지지 않게 합니다. Hell 은 어느 소리를 딛을지는 예전 계산으로 고르고 시각만 새로 잽니다.
```

"채보 확인 도구" 목록의 끝(taps_compare 줄 다음)에 두 줄을 더하고, regen_listed 줄의 `[--only 곡id,곡id]` 뒤에 ` [--labels-dir 이름표폴더]` 를 더한다:

```
python tools/chart_fingerprint.py 곡폴더                        # 채보 폴더의 지문(확인 번호). 올린 채보가 만든 채보와 같은지 맞춰 본다
python tools/attack_compare.py 새곡폴더 --labels-dir 이름표폴더 [--reference 기준파일]   # 새로 만든 채보를 기준 채보와 견준다 (regen_listed.py 를 --labels-dir 로 돌려 만든 폴더. 기준 채보 파일이 있어야 돈다)
```

`tools/chart_audit.py` 의 `--strict` 도움말 둘째 문장 `"생성기는 어택 정밀 보정(-35~+10ms) 전에 판정하므로 몇 개는 여기서만 걸릴 수 있다"` 를 `"생성기가 새 시각에서도 들림 판정을 하므로(어택 시각 계산 교체) 걸리는 노트가 없어야 한다"` 로.

- [ ] **Step 6: 전체 시험과 저장소 상태를 본다**

```bash
PYTHONUTF8=1 PYTHONIOENCODING=utf-8 python -m unittest discover tests
git status --short
git diff --stat main -- songs index.html editor.html edits tools/edits_compare.py tools/taps_compare.py
```
Expected: `Ran 111 tests` … `OK`(처음 실행할 때의 수. 지금 `FILES/` 로는 153). `git status --short` 에 `songs/` 로 시작하는 줄이 하나도 없다(` M songs/…` 도 `?? songs/…` 도). 커밋을 해 왔으면 바뀐 줄은 ` M README.md`, ` M tools/chart_audit.py` 둘뿐이고(Step 7 에서 커밋한다) 추적되지 않는 것은 시작할 때와 같다(`.claude/`, 탭 기록, 설계 문서·기준 파일·이 계획과 그 폴더. 운영자가 그사이 새로 친 탭 기록이 더 있을 수 있다. 그것도 건드리지 않는다). 커밋을 하지 않았으면 거기에 ` M tango_chart_maker.py`, ` M tools/regen_listed.py`, ` M tests/test_regen_listed.py` 와 새 파일 13개(`tools/attack_compare.py`, `tools/chart_fingerprint.py`, `tests/` 의 새 파일 11개)가 `??` 로 더 보인다. 마지막 명령은 아무것도 찍지 않는다.

- [ ] **Step 7: Commit** (허락이 있을 때)

```bash
git add README.md tools/chart_audit.py
git commit -m "README·감사 도구 도움말: 노트 시각을 다듬는 방법이 바뀐 것을 적음"
```

- [ ] **Step 8: 결과를 운영자에게 쉬운 말로 알린다.** ① Step 2 ~ 4 의 결과(같았는지, 다르면 무엇이 얼마나), 시험 수, 바뀐 파일. ② 커밋을 했는지: 했으면 "이 컴퓨터의 작업 가지 `attack-time` 에만 있고 GitHub 에는 올리지 않았다. 게임과 공개된 채보는 그대로다", 안 했으면 "고친 파일이 커밋되지 않은 채 이 폴더에 있다". ③ 지금 이 폴더가 어느 가지에 있고 생성기가 옛 계산인지 새 계산인지. 새 계산이면 "공개를 정하기 전에는 이 폴더에서 `python tango_chart_maker.py` 로 곡을 넣거나 다시 만들지 말 것. 새 곡이 필요하면 먼저 말해 달라"고 알린다. ④ 다시 만든 77곡은 `WORK/songs_new` 에 있다(임시 폴더라 컴퓨터 정리로 지워질 수 있다. 지워지면 같은 명령으로 다시 만들어 지문으로 확인한다). ⑤ `songs/` 를 바꾸고 `main` 에 넣어 공개하는 것은 이 계획에 없다. 운영자가 따로 정한다.

---

## 이 계획에 없는 것 (공개할 때 운영자가 정한다)

- `songs/` 를 새 채보로 바꾸기, `main` 에 넣기, push. 순위 주가 바뀌는 월요일(빨라야 2027-01-04)에, 프로그램과 채보를 같은 공개에 함께. 공개한 뒤의 지문(77곡 그대로면 `e0cf3348b2a95a605ff825183e31f2f6a123130409d5c9c7d09ae6a668f943e4`, 채보 231개 · 노트 69643개)을 `tools/chart_fingerprint.py` 의 설명글에 적어 둔다.
- 공개 때까지 새 곡을 넣지 않을지(설계 문서 "공개 전에 정하실 것" 6번). 넣으면 기준 채보와 두 지문을 다시 만들어야 한다.
- Hell 채보를 함께 바꿀지 미룰지. 미루면 생성기에 Hell 만 옛 시각으로 내는 길이 더 필요하다(설계 문서 "공개와 되돌리기"). 미루면 README 의 Hell 문장도 고친다.
- 공홈 KB 한 줄, 공홈 쪽 확인(곡 길이, 리듬 점프를 쓰는 다른 게임), 플레이어에게 알리기.
- 설계 문서·기준 채보 파일·이 계획·탭 기록을 저장소에 올릴지, `.gitignore`, 로컬 서버의 `--bind 127.0.0.1`.
- 2026-12-18 설계 문서 23행("어택 타이밍은 이미 정확하다")에 이 변경을 가리키는 한 줄.
- 원래 있던 문제(이 변경과 무관. `main` 에도 있다): 곡 폴더와 채보 파일은 있는데 `index.json` 에 그 곡이 없을 때 `--skip-existing` 으로 돌리면 `KeyError: 'id'` 로 끝난다. 디스크가 가득 찬 채로 생성기를 `songs/` 에 돌리면 쓰던 파일이 빈 채로 남을 수 있다(`write_json` 이 먼저 비우고 쓴다).

## 그만둘 때

커밋을 했으면 `git switch main` 뒤, 운영자가 말할 때만 `git branch -D attack-time`. 커밋을 하지 않았으면 고친 파일은 이름을 적어 `git restore`, 새 파일은 이름을 하나씩 적어 지운다. `git clean` 은 쓰지 않는다(추적되지 않는 운영자의 탭 기록이 사라진다). `WORK` 는 통째로 지워도 된다(저장소 밖).
