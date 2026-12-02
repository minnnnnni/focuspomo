# FocusPomo 데이터 스키마 명세 v2

Sep 29, 2026 · @Someone (v1) · Oct 3, 2026 · 김민서 (v2: 일시정지 구간 추가) · Oct 11, 2026 · 김민서 (v2 개정: 졸음·자리 이탈 독립 판정) · Oct 15, 2026 · 신명철 (v3 제안: 창 슬롯에 유튜브 카테고리·백그라운드 재생) · Nov 2, 2026 · 김민서 (세션 종료 뒤 슬롯 제거 규칙 명시, 필드 변경 없음) · Nov 9, 2026 · 김민서 (v4: 집중도 점수 산출 명세 반영 — 점수 결과·LLM 형식 교체, 창 슬롯 `rule_distraction`) · Nov 9, 2026 · 김민서 (유예 보정 폐기: `final_tag = raw_tag`, 필드 변경 없음) · Nov 15, 2026 · 신명철 (LLM 요청·응답에 항목 `id` 추가, 저장 필드 변경 없음) · Nov 25, 2026 · 신명철 (v5 제안: 유튜브 영상 분류표 — 창 슬롯에 영상 묶음 `video_run`·`video_run_sec`, `video_category` 값에 `"Shorts"`·`"BGM"`, 유튜브 영상은 LLM에 보내지 않아 `LlmWindowItem.video_category` 삭제) · Nov 26, 2026 · 신명철 (v6 제안: 고개 숙임 판정 — CvSecond에 고개 각도·얼굴 위치·사람 영역·`posture`, 얼굴을 놓친 구간은 세션 종료 후 소급)

## 개요

모듈 간에 주고받는 데이터의 필드 이름·타입·값을 이 문서 하나로 고정한다. 개발계획서 v5의 2장 스키마를 기준으로 표기가 엇갈리던 부분을 통일했으며, 코드에서는 공용 `schemas.py`의 TypedDict로 정의한다.

데이터 흐름 순서:

1. **Calibration** — 세션 시작 직전, 화면을 응시하는 동안 개인별 눈 크기 기준값(`ear_baseline`)을 잡음 (김시언)
2. **CvSecond** — CV 스레드 내부에서 1초마다 만드는 요약. 스레드 밖으로 바로 내보내지 않음
3. **CvSlot** — CV 스레드가 10초마다 CvSecond 10개를 압축해 GUI 큐로 전송 (김시언)
4. **WindowSlot** — 창 스레드가 1초마다 활성 창·미디어 재생 상태를 확인하고 10초마다 슬롯으로 압축해 GUI 큐로 전송 (신명철)
5. **MergedSlot** — GUI 메인 스레드가 같은 큐에서 두 메시지를 받아 `slot` 기준으로 하나의 슬롯 로그로 관리 (김민서)
6. **LlmWindowItem / LlmResponse** — 세션 종료 시 고유 창 목록만 LLM에 보내 창 라벨을 받음 (신명철)
7. **PauseInterval** — 사용자가 타이머를 일시정지한 구간. GUI가 기록하고, 이 구간과 겹치는 슬롯은 LLM·점수 계산에서 뺀다 (김민서)
8. **SlotScore / SessionResult** — 점수 계산 결과, GUI 렌더링과 `sessions.jsonl` 저장에 그대로 사용. 계산 규칙은 `FocusPomo_집중도_점수_산출_명세.md`
9. **FocusLogFile** — 검증·삭제용 세션별 원본 기록

슬롯 압축은 세션 종료 시 한꺼번에 하지 않고, 세션 중에 10초마다 CV 스레드 안에서 끝낸다. 따라서 세션 종료 시점에는 GUI가 이미 완성된 슬롯 로그를 갖고 있다.

## 공통 표기 규칙

| 항목 | 규칙 | 예시 |
| --- | --- | --- |
| 필드명 | snake\_case, 영어만 사용 | `face_present`, `app_name` |
| 시점 | 모든 시점 값은 `timestamp` (epoch 초, float, `time.time()`) | `1790753400.0` |
| 구간 | 구간이 필요한 곳에만 `start` / `end` (epoch 초) | `SlotScore.start`, `PauseInterval.end` |
| 슬롯 번호 | 슬롯 단위 스키마에는 모두 `slot: int` 포함. 계산식 `int((timestamp - session_start) // 10)` | `slot: 0` \~ `149` |
| 세션 ID | 로컬 시각 기준 `YYYYMMDD-HHMMSS` 문자열. 파일명으로도 쓰므로 콜론 금지 | `"20260923-153000"` |
| 결측값 | 키는 절대 생략하지 않고 값만 `None` (JSON `null`). `None` = 측정 불가 | `face_present: None` |
| enum 값 | 데이터에는 영문 소문자 키, 한글은 GUI 표시용 매핑에서만 사용 | `"distraction"` → "딴짓" |
| 집계 접미사 | `_count` 횟수, `_seconds` 초, `_total` 합계, `_mean` 평균, `_ratio` 0\~1 비율 | `blink_count`, `judged_seconds`, `ear_mean` |
| 타입 표기 | Python 3.10+ 문법 (`float \| None`, `list[...]`) | `domain: str \| None` |
| 스키마 버전 | 파일에 저장되는 최상위 객체에 `schema_version: int` 포함. 필드 변경 시 +1 | `schema_version: 4` |
| 예약 필드 | 미구현 신호도 스키마에 넣고 `None`으로 채움 | `gaze_off_screen: None` |

## enum 값

점수·태그 규칙의 근거와 예시는 `FocusPomo_집중도_점수_산출_명세.md`를 따른다.

**WindowLabel** — 슬롯의 창 분류. 규칙상 딴짓(`rule_distraction`)이면 `distraction`, 아니면 LLM 라벨 (`schemas.window_label_of`)

| 값 | GUI 표시 | 설명 |
| --- | --- | --- |
| `work` | 작업 | 이 창이면 `focus` |
| `distraction` | 딴짓 | 이 창이면 `distraction` |
| `unknown` | 미분류 | 판단 불가. 점수 분모에서 빠짐 |

LLM 응답에 위 세 값 외의 라벨이 오면 `unknown`으로 처리한다 (`schemas.normalize_window_label`).

**FinalTag** — 슬롯 태그. 슬롯마다 하나만 붙고 위에서부터 처음 해당하는 조건이 이긴다 (`schemas.raw_tag`). 점수·리포트는 `final_tag`를 쓴다. 유예 보정은 폐기되어(점수 명세 4장, 2026-11-09) `final_tag`는 항상 `raw_tag`와 같다.

| 우선순위 | 값 | GUI 표시 | 조건 | 점수 |
| --- | --- | --- | --- | --- |
| 1 | `no_cam` | 판정불가 | `face_present is None` | 분모 제외 |
| 2 | `away` | 이탈(자리비움) | `face_present is False` | 이탈 |
| 3 | `drowsy` | 이탈(졸음) | `drowsy is True` | 이탈 |
| 4 | `distraction` | 이탈(딴짓) | `window_label == "distraction"` | 이탈 |
| 5 | `focus` | 집중 | `window_label == "work"` | 집중 |
| 6 | `unknown` | 미분류 | 그 외 | 분모 제외 |

`window_only` 모드는 1\~3순위를 건너뛰고, `cam_only` 모드는 얼굴 있고 졸지 않으면 규칙상 딴짓이 아닌 한 `focus`다. 점수에 들어가는 태그는 `schemas.JUDGED_TAGS`, 이탈 태그는 `schemas.AWAY_TAGS`.

**ScoreMode** — 세션 점수 모드 (점수 명세 7장)

| 값 | 조건 | 설명 |
| --- | --- | --- |
| `full` | 웹캠 사용 가능, LLM 성공 | 태그 규칙 그대로 |
| `cam_only` | 웹캠 사용 가능, LLM 실패 | 규칙상 딴짓만 판정 |
| `window_only` | 웹캠 사용 불가, LLM 성공 | 창 라벨로만 판정 |
| `none` | 둘 다 불가 | 점수 계산 안 함 |

**RuleDistraction** — 창 스레드가 로컬 규칙(`config/window_rules.py`)으로 판정한 명확한 딴짓 (점수 명세 2.1)

| 값 | 설명 |
| --- | --- |
| `foreground` | 앞 화면에서 규칙상 딴짓 창이 `DISTRACTION_MIN_SEC` 이상 |
| `background` | 백그라운드 재생 영상의 카테고리가 딴짓이고 `BG_DISTRACTION_MIN_SEC` 이상 |

## 스키마별 필드

### 0. Calibration — 세션 시작 캘리브레이션 (CV 스레드, 세션마다 1회)

세션 시작 버튼을 누르면 `CALIBRATION_SEC`초 동안 화면을 응시하게 안내하고, 얼굴이 검출된 프레임의 EAR로 개인별 눈 크기 기준값을 잡는다. 25분 타이머와 `session_start`는 캘리브레이션이 끝난 뒤에 시작한다. 일시정지한 뒤 다시 시작해도 `session_start`와 슬롯 번호 계산은 바뀌지 않는다 (7-1).

| 필드 | 타입 | 설명 |
| --- | --- | --- |
| `ear_baseline` | `float` | 응시 구간 EAR의 중앙값. 깜빡임 영향을 줄이려고 평균 대신 중앙값 사용 |
| `valid_frames` | `int` | 얼굴이 검출된 프레임 수 |
| `face_detected_ratio` | `float` | 전체 프레임 중 얼굴 검출 비율 (0\~1) |
| `started_at` | `float` | 캘리브레이션 시작 시각 |
| `ended_at` | `float` | 캘리브레이션 종료 시각 (= `session_start`) |
| `fallback_used` | `bool` | 캘리브레이션 실패로 직전 세션 기준값을 썼는지 |

정면 필터: 위아래 `CALIBRATION_MAX_PITCH_DEG`·좌우 `CALIBRATION_MAX_YAW_DEG` 이내 프레임만 `ear_baseline`과 평소 고개 각도에 쓰고, 정면 비율이 `CALIBRATION_MIN_FRONTAL_RATIO` 미만이면 `ear_baseline=0`(실패)으로 돌려준다.
실패 규칙: `face_detected_ratio` < `CALIBRATION_MIN_FACE_RATIO`이거나 `ear_baseline`이 0이면 응시를 한 번 더 요청한다. 다시 실패하면 직전 세션의 `ear_baseline`을 쓰고 `fallback_used=True`로 둔다. 직전 값도 없으면 세션을 시작하지 않고 캘리브레이션을 다시 요구한다.

### 1. CvSecond — CV 1초 요약 (CV 스레드 내부, 1초마다)

| 필드 | 타입 | 설명 |
| --- | --- | --- |
| `timestamp` | `float` | 해당 1초 구간의 시작 시각 |
| `face_present` | `bool` | 1초 동안 처리한 프레임의 과반에서 얼굴 검출 |
| `eyes_closed` | `bool` | 이 1초 동안 처리한 프레임이 모두 '감김'이었음. 얼굴 없으면 `False`. v6: 평소보다 `BOWED_EYES_PITCH`(10°) 이상 숙인 프레임은 EAR 대신 눈 감김 점수(eyeBlink)가 `BOWED_BLINK_THRESHOLD`(0.5) 이상일 때만 감김 |
| `blink_count` | `int` | 이 1초에 끝난 감김 중 길이가 `BLINK_MAX_SEC` 이하인 것의 수. 얼굴 없으면 0 |
| `ear_mean` | `float \| None` | 1초 평균 EAR (디버깅용). 얼굴 없으면 `None` |
| `gaze_off_screen` | `bool \| None` | 예약 필드. 미구현 동안 항상 `None` |
| `pitch_rel` | `float \| None` | v6. 얼굴 프레임의 고개 각도 중앙값, 캘리브레이션 때보다 몇 도 숙였는지 (+가 숙임). 얼굴이 없거나 각도를 모르면 `None` |
| `face_y` | `float \| None` | v6. 이 1초 마지막 얼굴 프레임의 얼굴 중심 높이 (0 위 ~ 1 아래). 얼굴 프레임이 없으면 `None` |
| `person_ratio` | `float \| None` | v6. 얼굴을 놓친 프레임의 사람 영역 비율 중앙값 (0~1, selfie segmenter). 놓친 프레임이 없거나 모델이 없으면 `None` |
| `person_max` | `float \| None` | v6. 같은 프레임들의 최댓값 (돌아와 앉을 때 몸이 가까이 지나가는 것을 봄) |
| `posture` | `"head_down" \| "nod" \| "left" \| "unseen" \| None` | v6. 얼굴을 놓친 초를 어떻게 놓쳤는지 (`cv_module/head_down.py`, 세션 종료 후 소급). `head_down` 숙였지만 머리·어깨가 보임(필기 등) / `nod` 졸다 고개 떨굼 (떨구기 전 눈 감은 초도) / `left` 일어나 나감 (머리도 안 보이는 채 `UNSEEN_AWAY_SEC`초 이상이어도) / `unseen` 짧게 머리도 안 보여 구별 불가. 그 외·세션 중에는 `None` |

**눈 감김·졸음 판정 (임계값 방식)** — 프레임마다 개인 기준값 대비 감긴 정도를 계산한다.

```latex
\text{closure} = 1 - \frac{\text{EAR}}{\text{ear\_baseline}}
```

1. `closure` > `CLOSURE_THRESHOLD`인 프레임을 '감김'으로 본다.
2. 1초 동안 모든 프레임이 감김이면 그 초는 `eyes_closed=True`다.
3. CV 스레드는 `eyes_closed=True`가 연속된 초 수(`closed_run`)를 센다. 이 카운트는 **슬롯이 바뀌어도 초기화하지 않고** 이어서 센다. `eyes_closed=False`인 초나 얼굴이 없는 초가 오면 0으로 되돌린다.
4. 슬롯 안의 어느 초에서든 `closed_run`이 `DROWSY_MIN_RUN_SEC`(4) 이상이 되면 그 슬롯은 `drowsy=True`다.
5. 감김이 `BLINK_MAX_SEC` 이하로 끝나면 깜빡임 1회로 센다 (프레임 단위).

평균 비율(PERCLOS)은 쓰지 않는다. 경계에 걸친 졸음(예: 앞 슬롯 8\~9초 + 다음 슬롯 0\~1초)도 3번 규칙 덕분에 다음 슬롯에서 잡힌다. 1초 단위로 세므로 실제로는 4\~5초 이어진 감김부터 졸음으로 판정된다. 한 프레임만 튀어도 그 초가 감김에서 빠지므로, 검증에서 졸음을 너무 놓치면 2번을 '프레임의 90% 이상 감김'처럼 완화한다.

**판정 파라미터** (`config/aggregation.py`, 모두 임시값 — 7장 검증 후 튜닝)

| 상수 | 임시값 | 의미 |
| --- | --- | --- |
| `CALIBRATION_SEC` | 5 | 캘리브레이션 응시 시간(초) |
| `CALIBRATION_MIN_FACE_RATIO` | 0.7 | 캘리브레이션 성공 최소 얼굴 검출 비율 |
| `CALIBRATION_MAX_PITCH_DEG` | 15 | 캘리브레이션 중 위아래 고개 각도가 이 이내인 프레임만 정면 |
| `CALIBRATION_MAX_YAW_DEG` | 20 | 캘리브레이션 중 좌우 고개 각도가 이 이내인 프레임만 정면 |
| `CALIBRATION_MIN_FRONTAL_RATIO` | 0.7 | 얼굴 프레임 중 정면 비율이 이 미만이면 측정 실패 (`ear_baseline=0`) |
| `BOWED_EYES_PITCH` | 10 | 평소보다 이 각도 이상 숙이면 EAR 대신 눈 감김 점수로 감김 판정 |
| `BOWED_BLINK_THRESHOLD` | 0.5 | 숙인 프레임에서 눈 감김 점수가 이 이상이면 감김 |
| `CLOSURE_THRESHOLD` | 0.4 | 기준 대비 이만큼 넘게 감기면 '감김' (EAR이 기준의 60% 미만) |
| `BLINK_MAX_SEC` | 0.5 | 이하로 끝난 감김 = 깜빡임 |
| `DROWSY_MIN_RUN_SEC` | 4 | `eyes_closed=True`가 이만큼 연속되면 졸음 (정수, 초) |
| `FACE_PRESENT_MIN_RATIO` | 0.5 | 슬롯에서 얼굴 있음으로 볼 최소 초 비율 |

### 2. WindowSlot — 활성 창 슬롯 (창 스레드 → GUI 큐, 10초마다)

| 필드 | 타입 | 설명 |
| --- | --- | --- |
| `slot` | `int` | 창 스레드가 `slot_index(timestamp, session_start)`로 직접 계산 |
| `timestamp` | `float` | 슬롯의 첫 조회 시각 (`session_start + 10*k`에 맞춰 조회) |
| `app_name` | `str \| None` | 슬롯의 대표 창 (v4: 우선순위 압축, 아래). 예: `"VS Code"`, `"Chrome"`. 조회 실패 시 `None` |
| `domain` | `str \| None` | 브라우저일 때 도메인만 (예: `"youtube.com"`). 그 외·추출 실패 시 `None` |
| `video_category` | `str \| None` | v3. `app_name`/`domain` 창이 유튜브 영상이면 그 영상의 **영상 분류** (11-25): 쇼츠면 `"Shorts"`, 제목이 공부 배경음이면 `"BGM"`, 그 외 YouTube 영문 카테고리명 (예: `"Gaming"`, `"Education"`). 값 목록과 판정은 [유튜브 영상 분류표](유튜브_영상_분류표.md). 영상이 아님·카테고리 조회 실패·기능 꺼짐이면 `None` |
| `background_media_sec` | `int \| None` | v3. 미디어가 재생 중인데 그 화면이 앞에 없던 초 (= 틀어 두고 다른 일). 같은 브라우저라도 다른 탭이면 포함. 미디어 상태를 측정할 수 없으면 `None` |
| `background_category` | `str \| None` | v3. 백그라운드로 가장 오래 재생된 영상의 영상 분류 (`video_category`와 같은 값). 카테고리는 앞 화면에서 조회한 적 있는 영상만 알고, 제목이 공부 배경음이면 조회 없이도 `"BGM"`. 모르면 `None`. 백그라운드 딴짓 슬롯이면 딴짓인 영상의 분류 |
| `rule_distraction` | `RuleDistraction \| None` | v4. 로컬 규칙상 명확한 딴짓이면 `"foreground"`/`"background"`, 아니면 `None` |
| `video_run` | `int \| None` | v5. 이 슬롯에서 앞 화면에 띄운 유튜브 영상 **묶음**의 번호 (세션 안에서 0부터). 묶음 = 같은 영상 분류를 앞 화면에서 이어서 본 것 (다른 창에 10초보다 오래 있거나 분류가 바뀌면 새 묶음). 대표 창이 영상이면 그 영상의 묶음, 아니면 슬롯 안에서 마지막으로 띄운 영상의 묶음. 영상이 없으면 `None` |
| `video_run_sec` | `int \| None` | v5. 그 묶음을 이 슬롯 끝까지 이어서 본 시간 (초, 앞 슬롯부터 누적). 묶음의 전체 길이 = 같은 `video_run` 슬롯들의 최댓값. `video_run`이 `None`이면 `None` |

**대표 창 우선순위 (v4, 점수 명세 2.1)**: 앞 화면에서 규칙상 딴짓인 초가 `DISTRACTION_MIN_SEC` 이상이면 그 창이 대표이고 `rule_distraction="foreground"`. 아니면 조회에 성공한 창 중 가장 오래 앞에 있던 창이 대표이고, 틀어 두기도 딴짓인 영상의 백그라운드 재생이 `BG_DISTRACTION_MIN_SEC` 이상이면 `"background"`, 그 외 `None`. 유튜브 영상이 앞 화면에서 딴짓인지는 영상 분류와 그 분류를 앞 화면에서 이어서 본 시간으로 정한다 (분류표의 유예, 11-25). 유예가 있는 분류(Music 등)의 최종 라벨은 점수 모듈이 세션 종료 후 묶음 전체 길이(`video_run`·`video_run_sec`)로 정한다 (소급, 점수 명세 3장). v4 필드를 보내지 않는 이전 형식 메시지는 GUI가 `None`으로 채운다.

활성 창은 1초마다 확인하고 10초 슬롯마다 압축한다. 창 핸들·제목이 바뀔 때만 주소창·유튜브 API 같은 무거운 조회를 한다. 창 제목·영상 제목·영상 ID는 판정에만 쓰고 저장하거나 내보내지 않는다. 창 메시지는 슬롯이 끝난 뒤 도착하고(CV와 같은 시점), 세션이 끝나면 창 스레드는 마지막 슬롯을 남은 초만으로 바로 보낸다. 같은 슬롯이 두 번 오면 GUI는 `timestamp`가 더 늦은 메시지(= 나중 조회)를 남긴다. `timestamp`가 같으면 나중에 도착한 것을 남긴다.

### 3. CvSlot — 10초 압축 결과 (CV 스레드 → GUI 큐, 10초마다)

| 필드 | 타입 | 설명 |
| --- | --- | --- |
| `slot` | `int` | 슬롯 번호 |
| `timestamp` | `float` | 슬롯 시작 시각 (`session_start + 10*slot`) |
| `face_present` | `bool \| None` | 얼굴 있는 초 비율 ≥ `FACE_PRESENT_MIN_RATIO`. 1초 요약이 0개면 `None`. v6: `posture`가 `head_down`·`nod`인 초는 얼굴 있음으로 세고 `unseen`인 초는 비율에서 뺀다. `unseen`이 절반을 넘으면 `None` (판정불가) |
| `drowsy` | `bool` | 슬롯 안에서 `closed_run`이 `DROWSY_MIN_RUN_SEC` 이상이 된 초가 있으면 `True` (앞 슬롯에서 이어진 연속 포함). v6: `posture`가 `nod`인 초가 있어도 `True`. `face_present`와 독립 — `face_present`가 `False`·`None`인 슬롯에서도 `True`일 수 있다 |
| `closed_run_max` | `int` | 이 슬롯 안에서 `closed_run`의 최댓값 (앞 슬롯에서 이어진 값 포함, 튜닝·리포트용) |
| `blink_count` | `int` | 1초 요약 `blink_count`의 합 (캡은 점수 단계에서 적용) |
| `ear_mean` | `float \| None` | 1초 `ear_mean`들의 평균 |
| `gaze_off_screen` | `bool \| None` | 예약 필드 |

### 3-1. SlotMessage — GUI 큐 메시지 (CV·창 공통)

CV 스레드와 창 스레드는 같은 `queue.Queue` 하나(`slot_queue`)에 메시지를 넣고, GUI 메인 스레드가 QTimer로 큐를 비우며 `source`로 구분한다.

| 메시지 | `source` | `slot` | 추가 필드 |
| --- | --- | --- | --- |
| `CvSlotMessage` | `"cv"` | `CvSlot` | `seconds: list[CvSecond]` — focus\_log 저장용 1초 원본 |
| `WindowSlotMessage` | `"window"` | `WindowSlot` | 없음 |

- 두 메시지는 도착 순서가 보장되지 않는다. GUI는 먼저 온 쪽으로 MergedSlot을 만들고 나중 것을 채운다.
- 세션이 끝나면 CV 스레드는 마지막 슬롯을 남은 초만으로 압축해 바로 보낸다.

### 4. MergedSlot — CvSlot + 창 정보 (병합 슬롯 로그)

GUI가 관리하는 세션 슬롯 로그의 한 줄이다. CvSlot의 모든 필드에 WindowSlot의 `slot`·`timestamp`를 뺀 필드를 더한다. 세션 종료 시 한쪽 메시지가 끝내 오지 않은 슬롯은 기본값으로 채운다 — CV 쪽: `face_present=None`, `drowsy=False`, `closed_run_max=0`, `blink_count=0`, `ear_mean=None` / 창 쪽: `app_name=None`, `domain=None`, `video_category=None`, `background_media_sec=None`, `background_category=None`, `rule_distraction=None`, `video_run=None`, `video_run_sec=None` (`schemas.empty_window_part()`). 양쪽 메시지가 모두 오지 않은 슬롯도 같은 기본값으로 채워 슬롯 로그가 0번부터 마지막 슬롯까지 빈칸 없이 이어지게 한다 ("판단할 근거 없음" → CV 쪽이 없으면 `no_cam`, 창 쪽만 없으면 `unknown`. 둘 다 점수 분모에서 빠진다). 마지막 슬롯은 `session_end`가 속한 슬롯이다. 그 뒤 슬롯의 메시지와 `session_end` 이후의 1초 원본은 버린다.

일시정지 중에도 CV·창 스레드는 멈추지 않으므로 정지 구간의 슬롯도 슬롯 로그에 그대로 들어온다. 슬롯 로그 자체는 정지와 상관없이 빈칸 없이 유지하고(FocusLogFile 원본), LLM·점수 모듈에 넘기기 직전에 GUI가 정지 구간과 겹치는 슬롯을 뺀다 (7-1).

| 필드 | 타입 | 설명 |
| --- | --- | --- |
| `app_name` | `str \| None` | WindowSlot에서 복사 |
| `domain` | `str \| None` | WindowSlot에서 복사 |
| `video_category` | `str \| None` | WindowSlot에서 복사 (v3) |
| `background_media_sec` | `int \| None` | WindowSlot에서 복사 (v3) |
| `background_category` | `str \| None` | WindowSlot에서 복사 (v3) |
| `rule_distraction` | `RuleDistraction \| None` | WindowSlot에서 복사 (v4) |
| `video_run` | `int \| None` | WindowSlot에서 복사 (v5) |
| `video_run_sec` | `int \| None` | WindowSlot에서 복사 (v5) |

### 5. LlmWindowItem — LLM 요청의 창 항목 하나 (v4)

세션 종료 시 정지 구간을 뺀 슬롯 중 `app_name`이 있고 `rule_distraction`이 `None`이며 로컬 라벨이 없는 슬롯을 `(app_name, domain)`으로 중복 제거해 보낸다. 슬롯별 웹캠 신호(`face_present`, `drowsy` 등)는 보내지 않는다.

| 필드 | 타입 | 설명 |
| --- | --- | --- |
| `id` | `int` | 요청 안에서의 항목 번호 (0부터). 응답을 이 번호로 맞춘다 (11-15) |
| `app_name` | `str` | |
| `domain` | `str \| None` | |
| `slots` | `int` | 이 창이 대표인 슬롯 수 |

코드에서 정해 보내지 않는 창: FocusPomo 창 자체 → `work` (분류가 성공하면 로컬에서, `scoring.llm_classify.local_labels`, 11-15), 유튜브 영상(`video_category`가 있음) → 점수 모듈이 [유튜브 영상 분류표](유튜브_영상_분류표.md)와 묶음 길이로 정함 (`scoring.focus_score.window_label`, 11-25). 그래서 `video_category`는 v4 초안과 달리 보내지 않는다. 영상 분류가 없는 youtube.com(홈·검색 화면, 카테고리 조회 실패)은 지금처럼 보낸다. 등장 슬롯이 많은 순으로 최대 60개 (`config/llm.py` `MAX_ITEMS`).

### 6. LlmResponse — LLM 창 분류 응답 (JSON 모드, v4)

| 필드 | 타입 | 설명 |
| --- | --- | --- |
| `item_labels` | `list[ItemLabel]` | `ItemLabel = {id, window_label}` (11-15: 이름 대신 `id`로 맞춤). `id`가 없으면 `app_name`·`domain`으로 맞춘다 |

응답에서 빠진 항목은 `unknown`으로 채운다. 리포트 문구(`report_text`)는 점수 계산 뒤 집계값으로 별도 호출해 만든다 (분류와 나눔, 점수 명세 5장). LLM 메시지는 파일에 저장하지 않으므로 `SCHEMA_VERSION`은 바꾸지 않는다.

### 7. SlotScore — 슬롯별 결과 (점수 모듈 → GUI, v4)

| 필드 | 타입 | 설명 |
| --- | --- | --- |
| `slot` | `int` | 슬롯 번호 |
| `start` | `float` | 슬롯 시작 시각 |
| `end` | `float` | 슬롯 끝 시각 (마지막 슬롯은 세션 종료 시각) |
| `app_name` | `str \| None` | MergedSlot에서 복사 (리포트 타임라인·딴짓 집계용) |
| `domain` | `str \| None` | MergedSlot에서 복사 |
| `video_category` | `str \| None` | MergedSlot에서 복사 |
| `rule_distraction` | `RuleDistraction \| None` | MergedSlot에서 복사 (검증·리포트용) |
| `window_label` | `WindowLabel` | 규칙상 딴짓이면 `distraction`, 아니면 LLM 분류. LLM 실패 시 `unknown` |
| `raw_tag` | `FinalTag` | 우선순위 규칙으로 정한 태그 (`schemas.raw_tag`) |
| `final_tag` | `FinalTag` | 점수·리포트 기준 태그. 유예 보정 폐기로 지금은 `raw_tag`와 같음 (재도입 대비 필드 유지) |
| `blink_count` | `int` | 표시용 |

정지 구간과 겹친 슬롯은 SlotScore를 만들지 않는다. `slot` 번호는 다시 매기지 않으므로 `slot_scores`의 번호는 중간이 빌 수 있다 (예: 0, 1, 5, 6 …). 최장 연속 집중(`longest_focus_seconds`)은 slot 번호가 이어지는 슬롯만 연속으로 본다.

### 7-1. PauseInterval — 일시정지 구간 (GUI)

타이머 화면에서 "일시 정지"를 누른 시각부터 "다시 시작"을 누른 시각까지. 정지 중에 세션을 끝내면 종료 시각이 `end`다. 횟수·길이 제한은 없고, 멈춘 만큼 세션 종료가 늦어진다.

| 필드 | 타입 | 설명 |
| --- | --- | --- |
| `start` | `float` | 일시정지를 누른 시각 |
| `end` | `float` | 다시 시작한 시각 (정지 중 종료면 세션 종료 시각) |

**정지 구간 슬롯 제외 규칙**

- 슬롯 `k`의 구간 `[session_start + 10k, session_start + 10k + 10)`이 어느 정지 구간과 **조금이라도 겹치면** 그 슬롯은 LLM 입력·점수 계산·`slot_scores`·`tag_seconds` 등 집계에서 모두 뺀다 (`schemas.slot_overlaps_pause`).
- 경계가 맞닿기만 하면(정지 `end`가 슬롯 시작과 같거나, 정지 `start`가 슬롯 끝과 같으면) 겹치지 않는 것으로 본다.
- 빼는 일은 GUI가 점수 모듈을 호출하기 직전에 한다. CV·창 스레드와 슬롯 번호 계산(`slot_index`)은 정지와 무관하게 그대로다.
- 모든 슬롯이 빠지면 `slot_scores=[]`, `focus_score=None`(판정 데이터 부족)이다.
- 정지한 총 시간은 `schemas.pause_total(pause_intervals)`로 계산한다. 실제 집중 시간 = `session_end - session_start - pause_total`.

### 8. SessionResult — 세션 결과 (점수 모듈 → GUI, `data/sessions.jsonl` 한 줄)

| 필드 | 타입 | 설명 |
| --- | --- | --- |
| `schema_version` | `int` | 현재 `6` |
| `session_id` | `str` | `YYYYMMDD-HHMMSS` |
| `session_start` | `float` | 세션 시작 시각 (= 캘리브레이션 종료 시각) |
| `session_end` | `float` | 세션 종료 시각 (중간 종료 포함). 정지한 시간도 포함한 실제 시각 |
| `ear_baseline` | `float` | 이 세션에 쓴 눈 크기 기준값 |
| `pause_intervals` | `list[PauseInterval]` | 일시정지 구간, 시간순. 정지하지 않았으면 `[]` (7-1) |
| `slot_scores` | `list[SlotScore]` | 슬롯 순서대로. 정지 구간과 겹친 슬롯은 빠짐 |
| `score_mode` | `ScoreMode` | v4. 점수 모드 |
| `focus_score` | `int \| None` | v4. 판정 시간 중 집중 시간 비율 (0\~100, 사사오입). `none` 모드·판정 데이터 부족이면 `None` |
| `score_note` | `str \| None` | v4. 폴백·데이터 부족 안내 문구. 없으면 `None` |
| `tag_seconds` | `dict[str, int]` | v4. `final_tag`별 누적 초. `FINAL_TAGS` 6개 키가 모두 있고 없으면 `0` |
| `judged_seconds` | `int` | v4. 점수 분모에 들어간 시간 (`focus`+`away`+`drowsy`+`distraction`) |
| `top_distractions` | `list[Distraction]` | v4. 딴짓 시간 상위 `TOP_DISTRACTIONS_N`개. `Distraction = {app_name, domain, video_category, background, seconds}`, 백그라운드 항목은 `app_name`·`domain`이 `None`이고 `video_category`가 `background_category` |
| `longest_focus_seconds` | `int` | v4. slot 번호가 이어지는 `focus` 구간의 최장 시간 |
| `blinks_per_minute` | `float \| None` | v4. 얼굴이 있던 시간 기준 분당 깜빡임 (참고, 점수 미반영). 그 시간이 `BLINK_RATE_MIN_SEC` 미만이면 `None` |
| `report_text` | `str` | LLM 문구 또는 폴백 문구 |
| `llm_call_failed` | `bool` | `True`면 LLM 창 분류 없이 계산됨 (`cam_only` 또는 `none`) |

시간 값(`tag_seconds` 등)은 초 합을 사사오입한 정수이고, `focus_score`는 반올림 전 실수 합으로 계산한다. 계산 방법은 `FocusPomo_집중도_점수_산출_명세.md` 6\~8장.

### 9. FocusLogFile — 세션별 원본 기록 (`data/focus_log/{session_id}.json`)

| 필드 | 타입 | 설명 |
| --- | --- | --- |
| `schema_version` | `int` | 현재 `6` |
| `session_id` | `str` | SessionResult와 동일 |
| `session_start` | `float` | 세션 시작 시각 |
| `calibration` | `Calibration` | 이 세션의 캘리브레이션 결과 전체 |
| `pause_intervals` | `list[PauseInterval]` | SessionResult와 동일. 원본에서 정지 구간을 가려낼 때 사용 |
| `cv_seconds` | `list[CvSecond]` | CvSlotMessage의 `seconds`를 이어 붙인 1초 원본 (정지 없는 25분 기준 약 1,500개) |
| `merged_slots` | `list[MergedSlot]` | 병합 슬롯 로그 전체. 정지 구간 슬롯도 빼지 않음 (정지 없는 25분 기준 150개) |

## v6 변경점 (schema_version 5 → 6) — 고개 숙임 판정 (신명철 제안, CV-06)

필기하려고 숙이면 평소보다 23~29°에서 얼굴 인식이 끊겨 자리비움으로 감점됐다 (`docs/필기_자세_측정.md`, 2026-11-26 측정).

| 위치 | v5 | v6 | 이유 |
| --- | --- | --- | --- |
| CvSecond | (없음) | `pitch_rel`, `face_y`, `person_ratio`, `person_max`, `posture` | 얼굴을 놓친 구간을 숙임·졸다 떨굼·자리 뜸으로 나누려고 |
| CvSlot `face_present`·`drowsy` | 얼굴 있는 초만 셈 | `posture`도 셈 (위 3절) | 필기는 자리에 있음, 졸다 떨굼은 졸음, 구별 불가는 판정불가 |
| CvSlotMessage | 슬롯마다 한 번 | 세션 종료 때 `posture`가 붙은 슬롯을 한 번 더 보냄 | 구간이 끝나야 정할 수 있어 소급. 같은 슬롯은 나중 메시지가 남는 기존 병합 규칙(2.6) 그대로 |

- `schema_version` 5 이하 `cv_seconds`에는 새 필드가 없다. 읽을 때는 `None`으로 본다 (예전 판정 그대로).
- CvSlot·MergedSlot·SessionResult 필드는 그대로다. 통계 화면은 고칠 것이 없다.
- 평소 고개 각도는 Calibration에 넣지 않고 CV 스레드가 다음 세션까지 들고 있는다 (저장 형식 변경 최소화).

## v5 변경점 (schema_version 4 → 5) — 유튜브 영상 분류표 (신명철 제안, 팀 확인 필요)

| 위치 | v4 | v5 | 이유 |
| --- | --- | --- | --- |
| WindowSlot, MergedSlot | (없음) | `video_run`, `video_run_sec` | 음악 영상처럼 고르는 시간을 봐주는 분류를, 묶음이 끝난 뒤 전체 길이로 소급해 정하려고 (유예를 넘긴 묶음은 전체 딴짓, 30초 이하는 집중) |
| `video_category`, `background_category` 값 | YouTube 카테고리 | 영상 분류: 카테고리, 또는 `"Shorts"`(쇼츠)·`"BGM"`(제목이 공부 배경음) | 쇼츠·플리를 카테고리와 따로 판정 |
| LlmWindowItem | `video_category` 있음 | 삭제 | 유튜브 영상은 LLM에 보내지 않고 분류표로 정함 (저장하지 않는 메시지) |

- `schema_version` 4 이하 `merged_slots`에는 `video_run`·`video_run_sec`이 없다. 읽을 때는 `None`으로 본다 (Music 등 유예가 있는 분류는 묶음 길이를 몰라 미분류).
- `SessionResult`·`SlotScore`의 필드는 그대로다. 통계 화면(`core/history.py`)은 `schema_version >= 4`를 점수가 있는 기록으로 읽으므로 고칠 것이 없다.

## v4 변경점 (schema_version 3 → 4) — 집중도 점수 산출 명세 반영 (PR #36 합의)

| 위치 | v3 | v4 | 이유 |
| --- | --- | --- | --- |
| 점수 | 슬롯별 가감점 합 (`score_total`) | 판정 시간 중 집중 비율 `focus_score` (0\~100) | 한 문장으로 설명되고 근거 없는 가중치가 필요 없음 |
| 깜빡임 | 슬롯당 가점 (캡 3) | 점수 미반영, `blinks_per_minute` 참고 지표 | 정상 깜빡임만으로 캡에 도달해 감점을 묻음 |
| `FinalTag` | 5개 | `no_cam` 추가 (`face_present is None`) | 카메라 측정 불가를 미분류와 구분 |
| 한 슬롯 감점 | 졸음·자리 이탈·딴짓 동시 감점 (v2 개정) | 태그 하나만 (우선순위) | 이중 감점 제거 |
| SlotScore | `score` | `raw_tag`, `app_name`, `domain`, `video_category`, `rule_distraction` 추가, `score` 삭제 | 태그 검증, 리포트 딴짓 집계 (유예 보정은 이후 폐기, `raw_tag == final_tag`) |
| SessionResult | `score_total`, `blink_bonus_total`, `drowsy_count`, `away_count`, `distraction_count` | `score_mode`, `focus_score`, `score_note`, `tag_seconds`, `judged_seconds`, `top_distractions`, `longest_focus_seconds`, `blinks_per_minute` | 새 점수 방식 |
| LLM | 슬롯마다 (`LlmSlotInput`, `slot_labels`) | 고유 창 목록 (`LlmWindowItem`, `item_labels`) | 같은 앱 일관 분류, 전송량이 슬롯 수와 무관, 웹캠 신호를 보내지 않음 |
| WindowSlot, MergedSlot | 가장 오래 앞에 있던 창 | 우선순위 압축 + `rule_distraction` | 명확한 딴짓은 몇 초만 봐도 반영, 백그라운드 재생 딴짓 |
| 헬퍼 | `final_tag()` | `raw_tag()`, `window_label_of()`, `JUDGED_TAGS`, `AWAY_TAGS` | 모드별 태그 규칙 |
| config | `scoring_weights.py` | `scoring.py`, `window_rules.py`, `aggregation.py`에 창 압축 값 | 가중치 폐기 |

- `schema_version` 3 이하 기록(`sessions.jsonl`)에는 v4 점수 필드가 없다. 읽는 쪽(리포트·통계)은 `schema_version`으로 구분한다.
- `schema_version` 3 이하 `merged_slots`에는 `rule_distraction`이 없다. 읽을 때는 `None`으로 본다.

## v3 변경점 (schema_version 2 → 3) — 제안 (신명철, 팀 합의 대기)

| 위치 | v2 | v3 | 이유 |
| --- | --- | --- | --- |
| 창 조회 주기 | 10초에 1번 | 1초마다 확인, 10초 슬롯으로 압축 | 10초 사이 잠깐 다른 창에 다녀온 것을 놓치지 않기 위해 (개발계획서 2.2 '여러 번 조회 후 최빈값') |
| `WindowSlot.app_name`·`domain` | 조회 시점의 창 | 슬롯에서 가장 오래 앞에 있던 창 | 같은 이유. 이름·타입은 그대로 |
| WindowSlot, MergedSlot | (없음) | `video_category`, `background_media_sec`, `background_category` | 유튜브는 게임·음악·교육 등 내용에 따라 딴짓 여부가 달라서, 영상을 틀어 두고 공부하는 경우를 따로 보기 위해 |
| 창 메시지 도착 시점 | 슬롯 시작 | 슬롯 끝 (CV와 같은 시점) | 슬롯 10초를 다 본 뒤 압축하므로. 병합은 도착 순서와 무관 |
| `empty_window_part()` | 2개 키 | 5개 키 | 새 필드 기본값 `None` |

- 점수 공식(개발계획서 2.5)과 LLM 입력(LlmSlotInput)은 이번 변경에서 바꾸지 않는다. 새 필드를 점수·LLM에 어떻게 쓸지(백그라운드 시청 약한 감점, 강의·음악 예외 등)는 SCORE-01·02에서 따로 정한다.
- 유튜브 카테고리는 주소창의 영상 ID로 YouTube Data API를 호출해 얻는다 (키는 `.env`의 `YOUTUBE_API_KEY`). 영상 ID가 Google로 전송되므로 제안서 5장 프라이버시 문구에 반영이 필요하다 (FIN-03).
- 백그라운드 재생은 Windows 미디어 세션 API(볼륨 키를 누르면 뜨는 '지금 재생 중' 정보)로 읽는다.
- `schema_version` 2인 기록의 `merged_slots`에는 새 필드가 없다. 읽을 때는 `None`으로 본다.

## v2 변경점 (schema_version 1 → 2)

| 위치 | v1 | v2 | 이유 |
| --- | --- | --- | --- |
| 새 스키마 | (없음) | `PauseInterval {start, end}` (7-1) | 타이머 일시정지 추가. 리포트·통계에서 정지 구간을 쓰기 위해 저장 |
| SessionResult | (없음) | `pause_intervals: list[PauseInterval]` | 같은 이유 |
| FocusLogFile | (없음) | `pause_intervals: list[PauseInterval]` | 원본 `merged_slots`에서 정지 구간을 가려내기 위해 |
| `slot_scores`, `*_count`, LLM 입력 | 모든 슬롯 | 정지 구간과 조금이라도 겹친 슬롯 제외 | 정지 중 자리 비움을 이탈로 감점하지 않기 위해 |
| `session_end` | 세션 종료 시각 | 같음 (정지 시간 포함임을 명시) | 실제 집중 시간 = `session_end - session_start - pause_total` |
| 헬퍼 | (없음) | `slot_overlaps_pause()`, `pause_total()` | 제외 규칙과 정지 시간 계산을 모든 모듈이 같은 함수로 |

`schema_version` 1인 기록에는 `pause_intervals`가 없다. 읽을 때는 `[]`로 본다 (v1에는 일시정지 기능이 없었음).

## v2 개정 (Oct 11, 2026) — 졸음·자리 이탈 독립 판정

필드 이름·타입은 바뀌지 않으므로 `schema_version`은 2를 유지한다. 바뀌는 것은 값의 의미뿐이다.

| 위치 | 이전 | 개정 후 | 이유 |
| --- | --- | --- | --- |
| `CvSlot.drowsy` | `face_present`가 True가 아니면 False (개발계획서 2.6) | `face_present`와 독립 판정 | 한 슬롯에서 실제 졸음과 자리 비움이 함께 일어나면 둘 다 반영하기로 결정 (개발계획서 v8) |
| 점수 | 졸음·자리 이탈 감점이 한 슬롯에서 겹치지 않음 | 둘 다 적용 (-2 -2 = -4) | 같은 이유 |
| `drowsy_count`, `away_count` | 한 슬롯은 둘 중 하나에만 셈 | 한 슬롯이 둘 다에 셀 수 있음 | 같은 이유 |

1초 단위 규칙(얼굴 없는 초는 `eyes_closed=False`, `closed_run`을 0으로 되돌림)은 그대로다. 개정 전에 저장된 v2 기록은 `face_present=False`인 슬롯에서 `drowsy`가 항상 `False`일 수 있다.

## 개발계획서 v5 대비 변경점 (v1)

개발계획서 2장과 이 문서가 다르면 이 문서를 따른다. 합의 후 개발계획서도 같은 이름으로 고친다.

| 위치 | v5 표기 | 변경 후 | 이유 |
| --- | --- | --- | --- |
| 슬롯 압축 시점 (2.6) | 세션 종료 후 slot\_aggregator가 한꺼번에 압축 | CV 스레드가 세션 중 10초마다 압축해 GUI 큐로 전송 | 세션 종료 시 GUI가 이미 완성된 슬롯 로그를 가짐 |
| 스레드 → GUI 전달 | CV 1초, 창 10초 단위로 각자 push | 두 스레드 모두 10초 슬롯 단위로 같은 `slot_queue`에 push | GUI 한 곳에서 하나의 슬롯 로그로 관리 |
| 창 스레드 출력 | WindowSample (`slot` 없음) | WindowSlot (`slot` 직접 계산) | 슬롯 단위 메시지로 통일 |
| 졸음 판정 (2.1, 2.6) | `eyes_closed_ratio` 평균(PERCLOS) ≥ `DROWSY_PERCLOS_THRESHOLD` | 1초 전체 감김(`eyes_closed`)이 슬롯 경계를 넘어 4초 이상 연속되면 졸음 | 평균이 아닌 임계값 초과 + 지속 시간 방식 |
| CV 1초 요약 | `eyes_closed_ratio` | `eyes_closed: bool` | 같은 이유 |
| CV 슬롯 | `drowsy` 하나 | `drowsy`, `closed_run_max` | 연속 감김 길이를 튜닝·리포트 근거로 남김 |
| 캘리브레이션 | 프로그램 시작 시 1회 (선택) | 세션 시작마다 화면 응시로 `ear_baseline` 측정 | 조명·자세 변화에 맞춰 개인별 기준 갱신 |
| 세션 결과, focus\_log | (없음) | `ear_baseline`, `calibration` 추가 | 세션마다 기준값이 달라지므로 기록 |
| CV 1초 요약, 창 샘플 | `t` | `timestamp` | 시점 필드 이름 통일 |
| CV 슬롯 | `ear_value` | `ear_mean` | 1초 요약과 같은 값인데 이름이 달랐음 |
| CV·창 슬롯, slot\_scores | (없음) | `slot` 추가 | 병합·매칭 키를 하나로 고정 |
| CV 1초 요약, CV 슬롯 | 본문에만 언급 | `gaze_off_screen` 필드 명시 | 나중에 붙여도 인터페이스 유지 |
| `window_label` | `"작업"/"딴짓"/"미분류"` | `work`/`distraction`/`unknown` | 문자열 비교 오류 방지, GUI에서 한글 매핑 |
| `final_tag` | `"이탈(자리비움)"` 등 한글 | `away`/`drowsy`/`distraction`/`focus`/`unknown` | 같은 이유 |
| slot\_scores | `slot_score` | `score` | 이미 slot 객체 안에 있음 |
| slot\_scores | (없음) | `blink_count` 추가 | 리포트 표에서 점수 근거 표시 |
| 세션 결과 | `total_score` | `score_total` | 집계 접미사 규칙 |
| 세션 결과 | `face_away_count` | `away_count` | `final_tag` 값과 이름 맞춤 |
| 세션 결과 | (없음) | `schema_version`, `session_start`, `session_end` 추가 | 파일 호환성, 중간 종료 세션 구분 |
| `sessions.jsonl` 예시 | `llm_call_failed` 누락 | 포함 | 통계에서 폴백 세션 구분 |
| `session_id` | `"2026-09-23T15:30:00"` | `"20260923-153000"` | Windows 파일명에 콜론(`:`) 사용 불가 |

## schemas.py 초안

레포 루트에 `schemas.py`로 두고 모든 모듈과 mocks가 여기서 import한다. 필드를 바꿀 때는 이 파일과 이 문서를 같은 PR에서 함께 고친다. 아래는 요약이며, 주석·기본값 함수 등 세부는 실제 `schemas.py`가 기준이다.

```python
"""FocusPomo 공용 데이터 스키마 (schema_version 6)."""
from typing import Literal, TypedDict

SCHEMA_VERSION = 6
SLOT_SECONDS = 10

# ── enum ─────────────────────────────────────────────
WindowLabel = Literal["work", "distraction", "unknown"]
FinalTag = Literal["away", "drowsy", "distraction", "focus", "unknown", "no_cam"]
ScoreMode = Literal["full", "cam_only", "window_only", "none"]
RuleDistraction = Literal["foreground", "background"]

JUDGED_TAGS = ("focus", "away", "drowsy", "distraction")  # 점수 분모
AWAY_TAGS = ("away", "drowsy", "distraction")             # 이탈

WINDOW_LABEL_KO: dict[str, str] = {
    "work": "작업",
    "distraction": "딴짓",
    "unknown": "미분류",
}
FINAL_TAG_KO: dict[str, str] = {
    "away": "이탈(자리비움)",
    "drowsy": "이탈(졸음)",
    "distraction": "이탈(딴짓)",
    "focus": "집중",
    "unknown": "미분류",
    "no_cam": "판정불가",
}

# ── 캘리브레이션 ─────────────────────────────────────
class Calibration(TypedDict):
    ear_baseline: float
    valid_frames: int
    face_detected_ratio: float
    started_at: float
    ended_at: float  # = session_start
    fallback_used: bool

# ── CV 스레드 내부 ───────────────────────────────────
class CvSecond(TypedDict):
    timestamp: float
    face_present: bool
    eyes_closed: bool  # 1초 전체가 감김
    blink_count: int
    ear_mean: float | None
    gaze_off_screen: bool | None  # 예약
    pitch_rel: float | None       # v6
    face_y: float | None          # v6
    person_ratio: float | None    # v6
    person_max: float | None      # v6
    posture: Literal["head_down", "nod", "left", "unseen"] | None  # v6, 세션 종료 후 소급

# ── 스레드 → GUI 큐 (10초마다) ───────────────────────
class CvSlot(TypedDict):
    slot: int
    timestamp: float
    face_present: bool | None
    drowsy: bool
    closed_run_max: int  # 앞 슬롯에서 이어진 연속 포함
    blink_count: int
    ear_mean: float | None
    gaze_off_screen: bool | None  # 예약

class WindowSlot(TypedDict):
    slot: int
    timestamp: float
    app_name: str | None
    domain: str | None
    video_category: str | None        # v3
    background_media_sec: int | None  # v3
    background_category: str | None   # v3
    rule_distraction: RuleDistraction | None  # v4
    video_run: int | None             # v5
    video_run_sec: int | None         # v5

class CvSlotMessage(TypedDict):
    source: Literal["cv"]
    slot: CvSlot
    seconds: list[CvSecond]

class WindowSlotMessage(TypedDict):
    source: Literal["window"]
    slot: WindowSlot

SlotMessage = CvSlotMessage | WindowSlotMessage

# ── GUI 슬롯 로그 ────────────────────────────────────
class MergedSlot(CvSlot):
    app_name: str | None
    domain: str | None
    video_category: str | None
    background_media_sec: int | None
    background_category: str | None
    rule_distraction: RuleDistraction | None
    video_run: int | None
    video_run_sec: int | None

# ── LLM (고유 창 목록) ───────────────────────────────
class LlmWindowItem(TypedDict):
    id: int
    app_name: str
    domain: str | None               # 유튜브 영상은 보내지 않으므로 video_category 없음 (11-25)
    slots: int

class ItemLabel(TypedDict):
    id: int
    window_label: WindowLabel

class LlmResponse(TypedDict):
    item_labels: list[ItemLabel]

# ── 점수 결과 ─────────────────────────────────────────
class SlotScore(TypedDict):
    slot: int
    start: float
    end: float
    app_name: str | None
    domain: str | None
    video_category: str | None
    rule_distraction: RuleDistraction | None
    window_label: WindowLabel
    raw_tag: FinalTag    # 우선순위 태그
    final_tag: FinalTag  # 점수·리포트 기준 (유예 보정 폐기로 raw_tag와 같음)
    blink_count: int

class Distraction(TypedDict):
    app_name: str | None
    domain: str | None
    video_category: str | None
    background: bool
    seconds: int

class PauseInterval(TypedDict):
    start: float
    end: float

class SessionResult(TypedDict):
    schema_version: int
    session_id: str  # "YYYYMMDD-HHMMSS"
    session_start: float
    session_end: float  # 정지 시간 포함
    ear_baseline: float
    pause_intervals: list[PauseInterval]
    slot_scores: list[SlotScore]  # 정지 구간 슬롯 제외
    score_mode: ScoreMode
    focus_score: int | None
    score_note: str | None
    tag_seconds: dict[str, int]
    judged_seconds: int
    top_distractions: list[Distraction]
    longest_focus_seconds: int
    blinks_per_minute: float | None
    report_text: str
    llm_call_failed: bool

class FocusLogFile(TypedDict):
    schema_version: int
    session_id: str
    session_start: float
    calibration: Calibration
    pause_intervals: list[PauseInterval]
    cv_seconds: list[CvSecond]
    merged_slots: list[MergedSlot]  # 정지 구간 슬롯 포함

# ── 헬퍼 ─────────────────────────────────────────────
EMPTY_CV_PART = {
    "face_present": None, "drowsy": False, "closed_run_max": 0,
    "blink_count": 0, "ear_mean": None,
    "gaze_off_screen": None,
}
EMPTY_WINDOW_PART = {"app_name": None, "domain": None, "video_category": None,
                     "background_media_sec": None, "background_category": None,
                     "rule_distraction": None, "video_run": None, "video_run_sec": None}

def slot_index(timestamp: float, session_start: float) -> int:
    return int((timestamp - session_start) // SLOT_SECONDS)

def slot_overlaps_pause(slot: int, session_start: float, pause_intervals: list[PauseInterval]) -> bool:
    begin = session_start + slot * SLOT_SECONDS
    end = begin + SLOT_SECONDS
    return any(p["start"] < end and p["end"] > begin for p in pause_intervals)

def pause_total(pause_intervals: list[PauseInterval]) -> float:
    return sum(p["end"] - p["start"] for p in pause_intervals)

def closure(ear: float, ear_baseline: float) -> float:
    """개인 기준 대비 눈이 감긴 정도. 0 = 기준만큼 뜸, 1 = 완전히 감음."""
    return 1.0 - ear / ear_baseline

def window_label_of(slot: MergedSlot, llm_labels: dict) -> WindowLabel:
    if slot["rule_distraction"] is not None:
        return "distraction"
    if slot["app_name"] is None:
        return "unknown"
    return llm_labels.get((slot["app_name"], slot["domain"], slot["video_category"]), "unknown")

def raw_tag(slot: MergedSlot, window_label: WindowLabel, mode: ScoreMode) -> FinalTag:
    if mode != "window_only":
        if slot["face_present"] is None:
            return "no_cam"
        if slot["face_present"] is False:
            return "away"
        if slot["drowsy"]:
            return "drowsy"
        if mode == "cam_only":
            return "distraction" if window_label == "distraction" else "focus"
    if window_label == "distraction":
        return "distraction"
    if window_label == "work":
        return "focus"
    return "unknown"
```
