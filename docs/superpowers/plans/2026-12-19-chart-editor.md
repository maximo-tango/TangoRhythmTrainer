# 채보 고치기 화면 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 선생님이 생성 채보의 박을 빼고 넣어 정답 자료를 만드는 `editor.html` 과, 그 자료로 생성기를 재는 도구를 만든다.

**Architecture:** 생성기가 곡마다 `grid.json`(박 격자·칸·어택)을 쓰고, 정적 페이지 `editor.html` 이 `songs/` 의 음원·채보·격자를 읽어 편집하고 `edits.json` 을 내려받게 한다. `tools/edits_compare.py` 가 검토 구간 안에서 채보와 정답을 비교한다.

**Tech Stack:** Python 3.12 + librosa(생성기), 바닐라 HTML/JS(기존 `index.html` 과 같은 방식, 외부 라이브러리 없음), unittest.

**Spec:** `docs/superpowers/specs/2026-12-19-chart-editor-design.md`

## Global Constraints

- 게임 채보(`beat.json` 등)·`index.html`·공홈은 바꾸지 않는다. `grid.json` 은 새 파일이다.
- `editor.html` 은 게임 메뉴·`index.html` 에서 링크하지 않는다. 외부 스크립트·폰트를 새로 들이지 않는다.
- 고친 파일은 내려받기로만 저장한다(서버 저장 없음).
- 넣은 노트 붙이기: 칸 시각 t 에서 `snap.win_ms` 안의 어택 중 `세기 × (1 − near × |거리|/창)` 가 가장 큰 것, 세기 < 0.20(SNAP_MIN)은 제외, 없으면 칸 시각 그대로 — 생성기 `nearest_attack` 과 같은 규칙.
- 비교 짝짓기 창 ±40ms. 검토 구간 밖은 세지 않는다.
- `main` 에 푸시하지 않는다(작업 브랜치 `chart-quality-2`). 파이썬은 `python`(‑I 아님), 테스트는 `python -m unittest discover tests`.

## Review Focus

1. **검토 구간 경계**: 구간 끝에 걸친 노트(±40ms)는 한쪽에만 세지면 안 된다 → Task 3 `test_boundary_note_counted_once`.
2. **빈 칸에 어택이 없을 때**: 넣기가 칸 시각에 그대로 놓여야 한다 → Task 2 확인 단계.
3. **이미 있는 노트를 빼고 같은 칸에 다시 넣기**: 결과는 원래대로(빼기 취소)여야 한다 → Task 2 확인 단계.
4. **곡을 바꾸면 이전 곡 편집이 사라질 때**: 저장하지 않은 편집이 있으면 경고 → Task 2.
5. **다른 채보로 만든 edits 파일**: `chart_notes` 가 지금 채보와 다르면 비교 도구가 경고 → Task 3 `test_chart_mismatch_warns`.

---

### Task 1: 생성기가 grid.json 을 쓴다

**Files:** Modify `tango_chart_maker.py` (출력 블록, `process`) · Test `tests/test_grid.py`

**Interfaces:**
- Produces: `grid_data(a: dict) -> dict` — 위 형식. `slots` 는 `hard_bars` 와 같은 식(걸음 박 j 의 t0·t1 사이 q/4 지점, 마지막 걸음 박은 q=0 만). `attacks` 는 `a["pb"]` 의 봉우리(`pb[k] ≥ SNAP_MIN` 이고 `pb[k] == max(pb[k−SNAP_PEAK:k+SNAP_PEAK+1])`), 세기는 소수 둘째 자리. `snap.win_ms` = `round(min(SNAP_MS, 0.3 × median(diff(pulses))/4 × 1000))`, `snap.near` = `SNAP_NEAR`. 시각은 모두 정수 ms.
- `process` 가 채보와 같은 곡 폴더에 `grid.json` 을 쓴다(Hell 곡도).

- [ ] Step 1: `tests/test_grid.py` — 합성 `a`(fine 0.5초 간격 8개, pulses = fine[0::2], bar_phase 0, pb 에 0.3초·1.2초 봉우리) → `slots` 첫 4개 시각이 0,250,500,750ms 에 q 0,1,2,3, 마지막 걸음 박은 q=0 하나, `attacks` 에 300·1200 근처 봉우리 두 개, `snap.win_ms` 가 60 이하.
- [ ] Step 2: 실패 확인 → Step 3: 구현 → Step 4: 통과, 전체 테스트 통과 → Step 5: 커밋.

### Task 2: editor.html

**Files:** Create `editor.html`

**Interfaces:**
- Consumes: `songs/index.json`(곡 목록: id·title·orchestra·modes), `songs/<id>/<mode>.json`, `songs/<id>/grid.json`, `songs/<id>/audio.*`.
- Produces: 내려받기 파일 `<id>.<mode>.edits.json` (스펙 형식).

- [ ] Step 1: 화면 — 곡 고르기(검색), 모드 고르기(그 곡에 있는 채보만), 재생/멈춤(스페이스), 속도 0.5·0.75·1(`preservesPitch`), 구간 반복(끌어서 고른 구간), 노트 딸깍 켜기·끄기, 확대·스크롤(마우스 휠·끌기), 재생 위치 따라가기.
- [ ] Step 2: 타임라인 그리기(canvas) — 파형(디코딩한 음원의 구간 최대값), 박 격자(마르카토 박 굵게, 16분 칸 옅게, 마디 첫 박 표시), 노트(왼발·오른발 두 줄, 생성 노트 ●, 뺀 노트 ✕, 넣은 노트 ＋), 검토 구간 바탕색.
- [ ] Step 3: 편집 — 칸 가까이 누르면: 생성 노트가 있으면 빼기↔되살리기, 없으면 넣기↔취소(넣는 시각은 Global Constraints 붙이기 규칙). 되돌리기(Ctrl+Z). 고른 구간 "검토함" 표시·해제.
- [ ] Step 4: 저장 — 검토 구간 안의 최종 노트(정렬)와 removed·added 를 스펙 형식으로 내려받기. 저장하지 않은 편집이 있으면 곡·모드를 바꾸거나 페이지를 떠날 때 경고. 편집 중인 내용은 `localStorage` 에 곡·모드별로 임시 보관해 새로고침해도 남게.
- [ ] Step 5: 확인(컨트롤러가 브라우저로) — Review Focus 2·3·4, 저장 파일 형식, 콘솔 오류 없음. 커밋.

### Task 3: edits_compare 도구

**Files:** Create `tools/edits_compare.py` · Test `tests/test_edits_compare.py`

**Interfaces:**
- Produces: `compare_one(edits: dict, chart_notes: list, grid: dict, win_ms=40) -> dict` → `{"hit", "extra", "missing", "precision", "recall", "by_q": {q: {"extra", "missing"}}, "warn": [...]}`; CLI `python tools/edits_compare.py <edits 파일·폴더...> [--songs songs]` 곡·모드별 표와 합계.
- 칸 종류 q 는 그 시각에 가장 가까운 `grid.slots` 의 q.

- [ ] Step 1: 테스트 — `test_counts_inside_reviewed_only`(구간 밖 노트 무시), `test_boundary_note_counted_once`, `test_extra_missing_by_q`, `test_chart_mismatch_warns`(chart_notes 다르면 warn).
- [ ] Step 2~4: 실패 → 구현 → 통과. Step 5: 커밋.

### Task 4: 47곡 grid.json 만들기와 문서

**Files:** `songs/*/grid.json`, `README.md`

- [ ] Step 1: `python tools/regen_listed.py songs` (백그라운드). 47곡 모두 `grid.json` 이 생기고, 채보는 바로 앞 재생성과 같아야 한다(`git diff --stat -- 'songs/*/*.json' ':!songs/*/grid.json' ':!songs/index.json'` 비어 있음, 아니면 원인 보고).
- [ ] Step 2: README 에 "채보 고치기 화면" 절 — 여는 법(`python -m http.server` 후 `/editor.html`, 또는 GitHub Pages 주소), 쓰는 법, 고친 파일을 `edits/` 에 두기, `tools/edits_compare.py` 사용법. 커밋.
