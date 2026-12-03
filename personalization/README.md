# Formfit Role-2 개인화 알고리즘 v5 — Backend API

v5는 v4의 분석·품질·피드백·누적 세트 추천 기능을 유지하면서, 백엔드에서 직접 호출할 수 있는 함수 인터페이스를 추가한 버전입니다.

## 1. 백엔드에서 호출할 함수

```python
from formfit_personalization_v5 import (
    analyze_set,
    build_baseline_from_reps,
    default_profile,
    finalize_workout,
)
```

### 기준 프로필 생성

```python
profile = build_baseline_from_reps(reps)
```

- `reps`: 기준으로 선택한 1개 세트의 Role-1 반복별 결과(`list[dict]`)
- 반환: 기존 `build_baseline()`과 같은 구조의 개인 기준 프로필
- 기준 반복이 5회 미만이면 경고를 포함한 임시 프로필을 반환합니다.

### 기본 기준 사용

```python
profile = default_profile()
```

기본 기준은 Role-1이 제공한 `squat_test_06_personalized_combined_features.csv`와 `squat_test_07_personalized_combined_features.csv`의 총 19회 샘플에서 계산한 임시 시드입니다. 한 명의 샘플 사용자 자료이므로 일반적인 운동 표준이 아니며, 개인 기준이 없을 때 데모·초기 계산용으로만 사용해야 합니다.

### 한 세트 분석

```python
set_result = analyze_set(
    reps=reps,
    profile=profile,       # 또는 None이면 default_profile() 사용
    rpe=6,                 # 1~10
    pain_reported=False,   # 현재 앱에 입력이 없다면 생략 가능
)

print(set_result["rest_sec"])
print(set_result["change_score"])
print(set_result["next_target_reps"])  # 항상 None
print(set_result["report"]["rep_scores"])
```

반환 구조:

```python
{
    "rest_sec": 100,             # 보류하면 None
    "change_score": 2.42,        # 0~100, 계산 불가 시 None
    "next_target_reps": None,    # 현재 미사용
    "report": {
        "feedback": {...},
        "performance": {...},
        "fatigue": {...},
        "rest_recommendation": {...},
        "capture_warnings": [...],
        "baseline": {...},
        "quality_summary": {...},
        "rep_scores": [{...}, {...}],
        ...
    }
}
```

`rep_scores`는 반복마다 하나의 dictionary이며, Role-1 원본 반복 필드와 Role-2의 변화 점수·품질 판정 필드를 병합한 결과입니다. `report`는 기존 `formfit_analysis_report.json`과 같은 주요 top-level 구조를 유지하며, 파일 저장 대신 메모리 안에서 반환합니다.

`analyze_set()`은 세트별 분석만 수행합니다. 다음 운동의 목표 세트 수는 이 함수에서 정하지 않고, 운동 종료 시 `finalize_workout()`에서 계산합니다.

## 2. 운동 종료 시 세션 집계 및 다음 세트 수 추천

```python
workout_result = finalize_workout(
    set_results=set_results,  # analyze_set() 반환값들을 세트 순서대로 전달
    history=history,          # DB에서 조회한 과거 workout_record list[dict]
    user_id="user_001",
)
```

필요한 경우 선택 인자를 전달할 수 있습니다.

```python
workout_result = finalize_workout(
    set_results=set_results,
    history=history,
    user_id="user_001",
    completed_sets=len(set_results),
    planned_sets=3,           # 앱에 계획 세트 입력이 생기면 전달
    max_sets=3,
    pain_reported=False,
    session_id="session-2026-12-03-001",
)
```

반환 구조:

```python
{
    "workout_record": {...},                    # 서버 DB에 저장할 이번 운동 기록
    "next_workout_set_recommendation": {...},   # 다음 운동 세트 수 제안
    "aggregation": {...},                       # 세트 통합 기준과 집계 결과
    "note": "..."
}
```

서버는 `workout_record`를 DB에 저장하고, 다음 운동 때 사용자별 과거 `workout_record` 목록을 `history`로 다시 전달하면 됩니다. 이 모듈은 DB나 CSV에 직접 기록을 저장하지 않습니다.

## 3. 세트별 결과를 운동 기록 하나로 합치는 규칙

현재 버전은 **보수적인 최대값 기준**을 사용합니다.

| 세션 대표값 | 집계 방식 | 이유 |
|---|---|---|
| 수행 변화 점수 | 세트별 `change_score`의 최대값 | 한 세트의 큰 수행 변화가 평균에 묻히지 않도록 함 |
| 피로 관련 점수 | 세트별 `report.fatigue.score`의 최대값 | 세션 중 가장 높았던 피로 관련 점수를 반영 |
| RPE | 세트별 RPE의 최대값 | 세트 중 가장 높은 주관적 운동 강도를 반영 |
| 세트 내 추세 점수 | 모든 세트에서 추세 점수가 있을 때 최대값 | 추세가 없는 세트를 정상으로 가정하지 않음 |
| 반복 수/품질 개수 | 각 세트의 수를 합산 | 세션 전체 반복 수를 계산 |

예를 들어 수행 변화 점수가 `[10, 25, 50]`이면:
- 대표 수행 변화 점수: `50` (최대값)
- 보조 평균: `28.33`
- 보조 중앙값: `25`
- 마지막 세트 점수: `50`

증량 안정성 판단에는 최대값 50을 사용합니다. 평균이나 첫 세트 값으로 불안정한 세트가 가려지는 것을 막기 위한 보수적 선택입니다. 평균·중앙값·마지막 값도 `workout_record`와 `aggregation`에 보존합니다.

## 4. 계획 세트 수가 앱에 없는 경우

`planned_sets`는 선택 인자입니다.

- 앱에서 계획 세트 수를 입력하지 않으면 `completed_sets` 또는 `len(set_results)`를 현재 세트 수 기준으로 사용합니다.
- 이때 `planned_sets_source`는 `inferred_from_completed_sets`로 기록됩니다.
- 이 방식은 실제 계획 세트 수를 알 수 없기 때문에, 사용자가 계획보다 적게 완료했는지 여부는 판별하지 못합니다.
- 향후 계획 세트 입력이 추가되면 `planned_sets`를 전달하는 것을 권장합니다.

`completed_sets`는 세트 분석이 완료된 수와 `len(set_results)`가 일치해야 합니다. 불일치하면 데이터 집계가 잘못되지 않도록 `ValueError`를 발생시킵니다.

## 5. Role-1 최신 CSV 품질 필드 지원

기존 컬럼 외에 다음 필드를 활용합니다.

- `knee_valid_ratio`
- `torso_valid_ratio`
- `valid_knee_frames`
- `valid_torso_frames`
- `total_rep_frames_x`
- `total_rep_frames_y`
- `torso_data_available`

이 값이 있으면 무릎·상체의 유효 비율을 각각 검사합니다. 새 필드가 없는 구버전 데이터는 기존 `analyzed_frames / (descent_frames + ascent_frames)` 커버리지 프록시로 검사합니다. 이 값들은 데이터 완전성 지표이지, 관절각의 정확도나 모델의 확률적 신뢰도가 아닙니다.

## 6. 설치 및 테스트

```bash
pip install -r formfit_personalization_v5/requirements.txt
python -m unittest discover -s formfit_personalization_v5/tests -v
```

## 주의 및 한계

- 기본 프로필은 한 명의 샘플 사용자의 19회 반복에서 산출한 임시 시드이며 보편적인 기준이 아닙니다.
- 개인별 프로필은 선택한 기준 세트의 관찰값이며 이상적인 자세를 뜻하지 않습니다.
- 세션 집계는 현재 프로젝트용 보수적 휴리스틱입니다. 실제 운동 처방으로 검증된 방법이 아닙니다.
- 휴식 시간과 세트 수 추천은 주간 총 운동량, 운동 목표, 건강 상태, 회복 상황을 대체하지 않습니다.
- 통증 보고 시 자동 휴식 및 세트 수 추천은 보류됩니다.
