# 채보 품질 1단계 (소리 없는 곳 노트 없애기) 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 채보 생성기가 들리지 않는 자리에 노트를 두지 않게 고치고, 게임 목록의 47곡을 다시 만든다.

**Architecture:** `tango_chart_maker.py` 에 고역 통과 세기(`rms_hp`)·곡 시작/끝(`sound_bounds`)·들림 판정(`audible`)을 더하고, 노트를 만드는 모든 길(박자 easy·hard·종합·Hell)에서 이 판정을 거친다. 확인은 `tools/chart_audit.py` 가 두 채보 폴더를 비교해 숫자로 낸다.

**Tech Stack:** Python 3.12, librosa 1.0, numpy, scipy (설치돼 있음). 테스트는 표준 `unittest` (pytest 는 없고 새로 설치하지 않는다).

**Spec:** `docs/superpowers/specs/2026-12-18-chart-quality-design.md`

## Global Constraints

- 들림 판정 규칙 1: 노트 앞 30ms~뒤 120ms 의 `rms_hp` **최대**가 `AUDIBLE_RMS = 0.0316`(−30dB) 미만이면 뺀다.
- 들림 판정 규칙 2: 앞 50ms~뒤 100ms `rms_hp` **평균**이 `QUIET_RMS = 0.10`(−20dB) 미만이고, `pb`(±25ms 최대) × 규칙 1 의 최대 세기가 `QUIET_ATTACK_LOUD = 0.02` 미만이면 뺀다. 상대값 `pb` 하나만으로 판단하지 않는다.
- 멜로디 긴 노트(m)는 규칙 1만, 노트 시작에만 쓴다. 끝은 보지 않는다.
- `rms_hp` = 250Hz 고역 통과(scipy butter 4차, `sosfiltfilt`)한 소리의 프레임 RMS ÷ **원래 소리 RMS 의 95백분위**. 자기 95백분위로 나누지 않는다(저음만 있는 대목이 낮게 나와야 한다).
- 곡 시작·끝: `rms_hp` 가 아니라 원래 `rms` 의 300ms 평균이 `SOUND_END_RMS = 0.02` 를 넘는 첫·마지막 자리. 시작 30ms 전부터 노트 허용.
- 들림과 난이도 목표가 부딪치면 들림이 이긴다. 목표 아래 곡은 목록으로 보고만 한다. 목표 위로 벗어난 곡은 없어야 한다.
- `LEVEL_TARGET`, 채보 형식, `VERSION = 1` 은 바꾸지 않는다.
- 다시 만드는 곡은 `songs/index.json` 에 있는 47곡뿐이다. `음원` 폴더(71개)를 통째로 돌리지 않는다 — 예전에 뺀 곡이 다시 들어온다.
- `main` 에 푸시하지 않는다(푸시 = GitHub Pages 공개). 작업은 `chart-quality` 브랜치에 커밋만.
- 파이썬은 `python -I` 로 돌리지 않는다(저장소 안 모듈 import 가 필요). 임시 결과는 `C:/Users/Bums/AppData/Local/Temp/claude/s/896245769748/scratchpad/phase1/` 아래.

## Review Focus

1. **곡 첫 노트가 음악 시작과 거의 붙은 곡** (첫 어택이 0.1초 안): `sound_bounds` 의 평균 창 때문에 진짜 첫 박을 지우면 안 된다 → Task 2 테스트 `test_sound_bounds_keeps_early_attack`.
2. **D'Arienzo 식 짧은 멈춤(스톱)** 안의 박: 멈춤 사이 노트가 빠져도 박자 hard 의 다음 마디가 이상한 리듬형으로 바뀌면 안 된다 → Task 4 에서 este-es-el-rey 0:23~0:26, 0:46~0:53 노트를 전후 출력해 눈으로 확인.
3. **여리지만 들리는 대목**(Ensueños 0:29~0:33 피아노): 실제 어택 노트가 남아야 한다 → Task 2 테스트 `test_soft_real_attack_kept`, Task 4 에서 그 구간 노트 수 전후 비교(줄어도 절반 아래로 줄면 안 됨).
4. **Hell 곡**(밀롱가 콤파드레 등 3곡)과 **리듬 점프 채보**(jump = Hell 곡의 박자 hard): 판정이 들어가도 오류 없이 만들어지고 노트 수가 크게(5% 넘게) 줄지 않아야 한다 → Task 4 확인 목록.
5. **같은 발 연속·겹침**: 노트를 빼면 왼발·오른발 번갈아가 깨질 수 있다 → `to_notes` 가 뺀 뒤에 발을 다시 매기는지 확인하고, 47곡 모두 `check_no_overlap` 통과(Task 4).

---

### Task 1: 확인 도구와 기준선

**Files:**
- Create: `tools/chart_audit.py`, `tools/regen_listed.py`, `tools/taps_compare.py`
- Create: `tests/test_chart_audit.py`

**Interfaces:**
- Produces: `tools/chart_audit.py`
  - `note_flags(rms_hp: np.ndarray, rms: np.ndarray, t_ms: int) -> tuple[bool, bool]` → (inaudible, quiet). inaudible = Global Constraints 규칙 1 (peak `rms_hp` in [t−30, t+120ms] < 0.0316), quiet = 지금 audit 정의(평균 `rms` in [t−50, t+100ms] < 0.10).
  - CLI: `python tools/chart_audit.py <songs_dir> [--json out.json]` → 곡·모드별 노트 수, inaudible 수, quiet %, `chart_level`. `--compare <other_songs_dir>` 이면 두 폴더 차이(노트 수 변화 %, 난이도 변화, inaudible 전후)와 "노트 수 5% 넘게 바뀐 곡", "난이도 목표 밖 곡" 목록.
- Produces: `tools/regen_listed.py <out_dir>` → `songs/index.json` 의 곡 md5 와 같은 `음원/` 파일만 골라 `tango_chart_maker.py <files...> --out <out_dir>` 를 돌린다. out_dir 이 `songs` 가 아니면 먼저 `songs/meta.json`·`songs/index.json` 을 out_dir 로 복사한다. `--only id1,id2` 면 그 곡 id 만.
- Produces: `tools/taps_compare.py <taps.json> <song_dir>` → 가장 잘 맞는 이동량(0~200ms)을 찾아 뺀 뒤 모드별 정밀도·재현율·시각 차이 중앙값·표준편차. 출발점은 scratchpad `taps_cmp/cmp2.py`. (2단계에서 쓰고, 지금은 옮겨 두기만.)

- [ ] **Step 1: 실패하는 테스트** `tests/test_chart_audit.py::test_note_flags`: 합성 프레임 배열(1초에 86프레임, `rms_hp` 0.2 구간과 0.01 구간)에서 0.2 구간 가운데 노트 → `(False, False)`, 0.01 구간 가운데 → `(True, True)`.
- [ ] **Step 2:** `python -m unittest tests.test_chart_audit -v` → FAIL (모듈 없음)
- [ ] **Step 3:** 세 도구 작성. `chart_audit.py` 는 scratchpad `chart_audit.py` 에서 출발해 `rms_hp` 계산은 Task 2 의 `analyze` 와 같은 식(Global Constraints)으로 직접 계산한다(생성기 import 없이).
- [ ] **Step 4:** 테스트 PASS
- [ ] **Step 5: 기준선 만들기** (백그라운드, 오래 걸림): `python tools/regen_listed.py <scratch>/phase1/base` — 고치기 전 코드로 47곡. 끝나면 `python tools/chart_audit.py <scratch>/phase1/base --compare songs` 로 "지금 올라간 채보와 지금 코드의 차이"(el-flete 452→448 같은 흔들림)를 기록해 둔다. 이 기준선이 Task 4 의 비교 대상이다.
- [ ] **Step 6: 커밋** `tools/`·`tests/` (기준선 결과는 커밋하지 않음)

### Task 2: 세기·곡 경계·들림 판정

**Files:**
- Modify: `tango_chart_maker.py` (설정 상수 블록 약 :93~131, `analyze` :368~421, 분석 도구 블록 :198 근처)
- Create: `tests/test_audible.py`

**Interfaces:**
- Produces:
  - 상수 `AUDIBLE_RMS = 0.0316`, `QUIET_RMS = 0.10`, `QUIET_ATTACK_LOUD = 0.02`, `SOUND_SMOOTH_S = 0.30`, `HP_HZ = 250`
  - `hp_rms(y: np.ndarray, ref: float) -> np.ndarray` — 고역 통과 프레임 RMS ÷ ref
  - `sound_bounds(rms: np.ndarray) -> tuple[float, float]` — (시작초, 끝초)
  - `audible(a: dict, t: float, melody: bool = False) -> bool` — `a` 에서 `rms_hp`, `pb`, `sound_start`, `sound_end` 를 읽는다. melody=True 면 규칙 1과 곡 경계만.
  - `keep_audible(a: dict, steps: list) -> list` — steps 의 `st[0]` 이 audible 인 것만
  - `analyze()` 결과에 `"rms_hp"`, `"sound_start"` 추가, `"sound_end"` 는 `sound_bounds` 로.

- [ ] **Step 1: 실패하는 테스트** (`tests/test_audible.py`, 합성 `a` dict 로; SR·HOP 은 생성기 상수 사용):
  - `test_silence_dropped`: `rms_hp` 전부 0.005 → `audible(a, 1.0)` False
  - `test_noise_click_in_pause_dropped`: `rms_hp` 0.025(−32dB), `pb` 1.5 → False (상대 어택이 커도 소리가 작으면 뺌)
  - `test_soft_real_attack_kept`: `rms_hp` 0.09(−21dB), `pb` 0.86 → True
  - `test_quiet_weak_attack_dropped`: `rms_hp` 0.05, `pb` 0.2 → False (0.2×0.05=0.01 < 0.02)
  - `test_melody_ignores_attack_rule`: `rms_hp` 0.05, `pb` 0.0 → `audible(a, t, melody=True)` True, `audible(a, t)` False
  - `test_before_sound_start_dropped`: `sound_start=2.0` → `audible(a, 1.9)` False, `audible(a, 1.98)` True
  - `test_sound_bounds_ignores_single_click`: 3초 음악 뒤 무음 속 프레임 하나 0.5 → 끝 ≈ 3.0 (±0.2)
  - `test_sound_bounds_keeps_early_attack`: 0.05초부터 음악 → 시작 ≤ 0.08
  - `test_hp_rms_bass_only_is_low`: 100Hz 사인 + 1000Hz 사인 신호에서 1000Hz 를 뺀 구간의 `hp_rms` 가 있는 구간의 1/5 미만
- [ ] **Step 2:** `python -m unittest tests.test_audible -v` → FAIL
- [ ] **Step 3:** 구현. `rms_hp` 길이는 `analyze` 안 다른 배열과 같은 n 으로 자른다. ref = 원래 `rms` 를 정규화하기 전 95백분위.
- [ ] **Step 4:** PASS, 그리고 `python -m unittest tests.test_chart_audit -v` 도 PASS
- [ ] **Step 5: 커밋**

### Task 3: 모든 노트 길에 들림 판정 적용

**Files:**
- Modify: `tango_chart_maker.py` — `beat_steps`(:424~457), `hard_bars`(:506~550), `beat_steps_hard`(:553~616), `hell_steps`(:628~667), `musical_steps`(:765~822), `tune_level`(:862~890), `process`(:950~)

**Interfaces:**
- Consumes: Task 2 의 `audible`, `keep_audible`, `a["sound_start"]`
- Produces: 동작 변경만 (함수 이름·인자 그대로)

- [ ] **Step 1:** `beat_steps`: `return thin_steps(keep_audible(a, snap_steps(...)))`. 쉼 판정(`sp < PAUSE_STRENGTH and quiet`)은 그대로 둔다(판정이 뒤에서 거른다).
- [ ] **Step 2:** `hard_bars`: 칸마다 `valid` 에 `and audible(a, t)` 를 더한다. 그러면 `beat_steps_hard` 의 −100 벌점(:585)으로 그 마디 리듬형을 다시 고르고, 칸 루프의 `if not b["valid"][k]: continue` 로 바리아시온 칸도 빠진다.
- [ ] **Step 3:** `beat_steps_hard`: 붙이기 뒤 `thin_steps(keep_audible(a, snap_steps(...)))` (붙이며 옮겨진 노트 재확인).
- [ ] **Step 4:** `musical_steps`: 고른 멜로디 노트 `(cs, ce, k)` 를 붙이기(snap) 뒤 `audible(a, cs, melody=True)` 로 거른다. 거를 때 `budget`·`per_phrase` 는 되돌리지 않는다(만드는 사람 판단: 단순하게).
- [ ] **Step 5:** `hell_steps`: `kept` 를 발·종류 매기기 전에 `audible(a, t)` 로 거른다.
- [ ] **Step 6:** `tune_level`: 끝내 목표 범위 밖이면 `print(f"  ! 난이도 목표 밖: {raw_level:.2f} (목표 {lo_t}~{hi_t})")` 한 줄. 반환값은 그대로.
- [ ] **Step 7:** `process`: `cut_tail` 처럼 `sound_start` 앞 노트도 버린다 — `audible` 이 이미 하므로 따로 추가하지 않는다. 대신 `to_notes` 가 거른 뒤 순서대로 발을 매기는지(`i % 2`) 확인만.
- [ ] **Step 8: 나쁜 곡으로 확인**: 7곡(ensuenos, a-las-siete-en-el-cafe, una-fija, este-es-el-rey, paciencia, la-bruja, maleza) + 대조 3곡(viejo-porton, el-flete, la-bordona) + Hell 1곡(valsecito-criollo) 을 `<scratch>/phase1/try` 로 만든다(regen_listed 에 곡 id 거르기 인자 `--only id1,id2` 를 Task 1 에서 같이 만들어 둔다). `python tools/chart_audit.py <scratch>/phase1/try --compare <scratch>/phase1/base` 의 기대값:
  - 모든 모드 inaudible = 0
  - 박자 hard 1.50~1.60, 종합 1.60~1.70 위로 벗어남 0 (아래는 목록)
  - 대조 3곡 노트 수 변화 ±1% 안
  - 오류·`check_no_overlap` 실패 0
- [ ] **Step 9:** `python -m unittest discover tests -v` PASS
- [ ] **Step 10: 커밋** (코드만)

### Task 4: 47곡 다시 만들기와 보고

**Files:**
- Modify: `songs/*/*.json`, `songs/index.json`

- [ ] **Step 1:** `python tools/regen_listed.py songs` (백그라운드, 수십 분). 끝나면 실패 줄(`! 실패`)이 없어야 한다.
- [ ] **Step 2:** `git status` 로 바뀐 파일이 `songs/` 안 기존 47곡의 json 과 `index.json` 뿐인지 확인. 새 곡 폴더가 생겼으면 멈추고 보고.
- [ ] **Step 3:** `python tools/chart_audit.py songs --compare <scratch>/phase1/base --json <scratch>/phase1/report.json`. 기대: 모든 모드 inaudible 0, 목표 위 0, 실패 0.
- [ ] **Step 4:** Review Focus 2·3 확인: este-es-el-rey 0:23~0:26·0:46~0:53, ensuenos 0:29~0:33 의 노트를 전후로 나란히 출력해 보고서에 붙인다.
- [ ] **Step 5:** 운영자에게 줄 목록: 노트 수 5% 넘게 바뀐 곡, 목표 아래 곡, 직접 쳐 볼 5곡(Ensueños, A las siete en el café, Una fija, Este es el rey, Paciencia)과 바뀐 시각.
- [ ] **Step 6: 커밋** `songs/` (푸시하지 않음)

### Task 5: 문서

**Files:**
- Modify: `README.md` (채보 모드 표 아래 박 자리 설명 문단), `tango_chart_maker.py` 맨 위 설명

- [ ] **Step 1:** README 에 한 문단: "들리지 않는 자리(250Hz 위 세기가 −30dB 아래, 또는 조용하고 어택도 약한 곳)와 곡 앞뒤 무음에는 노트를 두지 않는다. 난이도를 맞추려고 들리지 않는 노트를 넣지 않으므로 목표보다 조금 낮은 곡이 있을 수 있다." 그리고 `tools/` 사용법 세 줄.
- [ ] **Step 2: 커밋**
- [ ] **Step 3: 운영자 확인 뒤에만** (이 계획 밖): `main` 병합·푸시, 그리고 공홈(`C:/work/web`) `docs/kb/changelog.md` 에 "채보 다시 만듦: 소리 없는 곳 노트 없앰(47곡, 게임 규칙 그대로)" 한 줄을 공홈 별도 브랜치·커밋으로.
