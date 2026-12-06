# Formfit Role-2 개인화 알고리즘 v5.4 — 문헌 기반 기본 깊이 프로필

v5.4는 v5.3의 백엔드 함수, 4단계 힘듦 정도 입력, 휴식 타이밍, 누적 세션 기록 기능을 유지하면서 `default_profile()`을 팀원 테스트 CSV 기반 기준에서 문헌을 참고한 무릎 깊이 참고 프로필로 변경합니다.

## 1. 이번 기준 변경의 핵심

### 기존 기본 프로필의 문제

이전 `default_profile()`은 Role-1이 제공한 한 명의 샘플 사용자의 `squat_test_06`과 `squat_test_07` 총 19회 반복에서 계산한 무릎 가동 범위, 상체 기울기, 운동 시간 등의 중앙값을 기본 기준으로 사용했습니다. 이 값은 특정 테스트 사용자의 동작 특성이므로 일반 사용자에게 적용할 기본 기준으로는 적절하지 않습니다.

### v5.4 기본 프로필

새 `default_profile()`은 샘플 CSV에서 계산한 개인별 중앙값을 더 이상 사용하지 않습니다. 대신 `min_knee_angle`만 문헌을 참고한 넓은 무릎 깊이 참고 구간과 비교합니다.

| 항목 | 기본 프로필의 처리 | 이유 |
|---|---|---|
| `min_knee_angle` | 내각 60~90° 참고 구간으로 분류 | 스쿼트 깊이를 나타내는 무릎각 정의를 문헌에서 참고 |
| `range_of_motion` | 기본 기준값 없음 | Role-1 정의는 `start_angle - min_knee_angle`이며, 보편적 수행 기준으로 보지 않음 |
| `mean_torso_angle`, `bottom_torso_angle` | 기본 기준값 없음 | 상체 기울기는 정강이 기울기, 스탠스, 발 위치, 운동 방식과 함께 해석해야 함 |
| 운동 시간 및 상승·하강 시간 | 기본 기준값 없음 | 보편적인 단일 템포 기준을 설정하지 않고 사용자별 기준으로 관리 |

### 각도 정의 확인

Role-1의 `min_knee_angle`은 엉덩이-무릎-발목 세 점으로 계산한 관절 내각입니다. 완전 신전 상태에서 약 180°이고, 스쿼트 하강이 깊어질수록 각도가 작아집니다.

일부 문헌은 무릎 굴곡각(완전 신전 0°)을 사용하고, Role-1 데이터는 관절 내각(완전 신전 약 180°)을 사용하므로 직접 비교하지 말고 변환해야 합니다.

기본 참고 구간 60~90°는 2024년 논문들의 평행/중간 깊이 정의가 완전히 같지 않다는 점을 고려해 넓게 설정한 **프로토타입용 범위**입니다. 이는 모든 사용자에게 적용되는 이상적인 스쿼트 각도, 합격/불합격 기준 또는 부상 위험 임계값이 아닙니다.

## 2. 문헌 검토 및 프로젝트 반영

### 논문 1 — 스쿼트 생체역학 리뷰

Straub RK, Powers CM. (2024). *A Biomechanical Review of the Squat Exercise: Implications for Clinical Practice.* International Journal of Sports Physical Therapy, 19(4), 490–501.
DOI: https://doi.org/10.26603/001c.94600

- 스쿼트 깊이를 무릎 굴곡각 기준으로 얕은 깊이(0~90°), 중간 깊이(90~110° 또는 허벅지가 바닥과 평행한 정도), 깊은 스쿼트(110~135°)로 운영 정의합니다.
- 몸통과 정강이의 방향은 엉덩이·무릎에 걸리는 역학적 요구를 바꿉니다. 몸통을 더 앞으로 기울이면 엉덩이 굴곡 모멘트가 증가하고 무릎 굴곡 모멘트가 감소할 수 있습니다.
- 스탠스, 발 방향, 몸통·정강이 기울기, 깊이 등이 함께 작용하므로 단일 상체 기울기 각도를 모든 사용자에게 이상적인 기준으로 적용하기 어렵습니다.
- 해당 논문은 임상적 관점의 commentary이며 근거 수준은 Level 5입니다.

**Formfit 반영:** 무릎 굴곡각 90~110°는 프로젝트 관절 내각 기준으로 약 70~90°에 해당합니다(180° - 굴곡각). 상체 각도는 기본 프로필에 단일 정답으로 넣지 않고, 정강이 각도 정보가 추가되기 전까지 개인 기준 비교에만 사용합니다.

### 논문 2 — 깊은 스쿼트와 무릎 관절 구조 스코핑 리뷰

Rojas-Jaramillo A, et al. (2024). *Impact of the deep squat on articular knee joint structures, friend or enemy? A scoping review.* Frontiers in Sports and Active Living, 6, 1477796.
DOI: https://doi.org/10.3389/fspor.2024.1477796

- 문헌에서 무릎 완전 신전을 180°로 놓고, quarter squat 110~140°, half squat 80~100°, parallel squat 약 60~70°, deep/full squat 약 40~45°로 분류한 정의를 정리합니다.
- 리뷰에 포함된 15개 연구를 종합했으며, 저자들은 적절한 기술과 상대적 부하·운동량 조건을 전제로 건강한 저항운동 참여자의 깊은 스쿼트가 무릎 관절 건강에 반드시 부정적이라고 볼 근거는 제한적이라고 결론냅니다.
- 이는 모든 사람의 통증·질환·가동성 제한을 무시하고 깊은 스쿼트를 권장한다는 뜻은 아닙니다.

**Formfit 반영:** 평행 스쿼트 약 60~70° 정의를 기본 참고 구간의 하한 쪽 근거로 사용합니다. 범위보다 깊게 측정되어도 자동으로 오류나 위험으로 판정하지 않습니다.

### 논문 3 — AI 포즈 추정 기반 2D 스쿼트 운동학 타당도

Haberkamp LD, Garcia MC, Bazett-Jones DM. (2022). *Validity of an artificial intelligence, human pose estimation model for measuring single-leg squat kinematics.* Journal of Biomechanics, 144, 111333.
DOI: https://doi.org/10.1016/j.jbiomech.2022.111333

- 청소년 운동선수의 single-leg squat에서 2D 포즈 추정값과 3D 모션 분석을 비교했습니다.
- 시상면 관절각에서는 2D 포즈 추정과 3D 방식 사이에 중간~강한 상관관계(r=0.68~0.94)가 보고됐지만, 동작 파형의 일부 구간에는 차이가 있었습니다.
- 단일 다리 스쿼트·청소년 대상 연구이므로 Formfit의 양발 스쿼트·일반 사용자에 그대로 일반화할 수 없습니다.

**Formfit 반영:** 2D 관절각은 운동 깊이의 참고 지표로 사용할 수 있지만, 정밀한 임상 측정과 동일하다고 주장하지 않습니다. 같은 카메라 방향·거리·높이를 유지하고 자체 반복 측정으로 일관성을 확인합니다.

### 논문 4 — 몸통·정강이 기울기와 무릎 굴곡의 관계

Straub RK, Barrack AJ, Cannon J, Powers CM. (2025). *Targeting the hip and/or knee extensors during the back squat in males and females: A repeated measures decision tree analysis using the relative difference in trunk and tibia inclination and knee flexion angle.* Physical Therapy in Sport, 73, 94–99.
DOI: https://doi.org/10.1016/j.ptsp.2025.03.008

- 건강한 성인 16명을 대상으로 한 반복측정 연구입니다.
- 엉덩이/무릎 신전근 모멘트 비율은 몸통과 정강이 기울기의 상대 차이에 가장 큰 영향을 받았고, 무릎 굴곡각이 추가 예측 변수로 나타났습니다.
- 따라서 상체 기울기만 따로 떼어 모든 사람에게 동일한 수치 기준을 적용하는 것은 적절하지 않습니다.

**Formfit 반영:** 현재 Role-1 데이터는 상체 기울기는 제공하지만 정강이 기울기는 제공하지 않습니다. 정강이 각도 데이터가 추가되기 전까지 기본 프로필에서 상체 기울기 정답값을 설정하지 않습니다.

## 3. 기본 프로필의 분석 동작

`profile=None` 또는 `default_profile()`을 전달하면 다음과 같이 동작합니다.

1. 각 반복의 `min_knee_angle`을 확인합니다.
2. 무릎 유효 프레임 비율이 있으면 함께 확인합니다.
3. 기본 참고 구간(내각 60~90°) 안/보다 얕음/보다 깊음으로 분류합니다.
4. 개인 기준이 없으므로 `change_score`는 `None`으로 반환합니다.
5. 휴식 시간은 주관적 RPE 입력만 사용한 임시 계산 결과로 반환합니다. 영상 기반 개인 수행 변화 점수는 휴식 계산에 사용하지 않습니다.
6. 상체 기울기·템포·가동 범위의 보편적 정답 여부는 평가하지 않습니다.

| 반환 항목 | 기본 프로필 사용 시 |
|---|---|
| `quality_status` | 무릎 깊이 측정 데이터 품질에 따라 evaluated/caution/abstain |
| `baseline_status` | `default_reference` |
| `depth_target_status` | 목표 범위 내 / 목표보다 얕음 / 목표보다 깊음 / 평가 보류 |
| `change_score` | `None` (개인 수행 변화 계산 불가) |
| `fatigue.method` | `subjective_only_literature_default` |
| `rest_sec` | RPE만 사용하는 임시 휴식 추천; 품질·통증 조건에 따라 보류 가능 |

## 4. 개인 기준 프로필은 계속 사용 가능

`build_baseline_from_reps(reps)`는 사용자가 선택한 기준 세트로 개인의 초기 수행 특성을 계산합니다. 이 방식은 샘플 사용자 테스트 CSV를 전역 기본값으로 쓰는 것과 다릅니다. 각 사용자의 실제 기준 반복을 입력하여 개인별 중앙값·MAD/IQR 범위를 만들며, 그 기준은 이상적인 자세가 아니라 해당 사용자에게서 관찰된 초기 수행 특성입니다.

```python
from personalization import default_profile, build_baseline_from_reps

# 개인 기준이 없는 경우: 문헌 참고 깊이 프로필
profile = default_profile()

# 개인 기준을 사용자가 별도로 선택한 경우: 사용자 reps 기반 프로필
personal_profile = build_baseline_from_reps(calibration_reps)
```

## 5. API 사용 방법

기존 백엔드 함수 호출 방식은 유지됩니다.

```python
from personalization import (
    analyze_set,
    build_baseline_from_reps,
    default_profile,
    finalize_workout,
)

# 기본 기준 사용
result = analyze_set(reps=reps, profile=None, rpe=8)

# 개인 기준 사용
profile = build_baseline_from_reps(calibration_reps)
result = analyze_set(reps=reps, profile=profile, rpe=8)
```

`default_profile()`은 이제 sample-user CSV 수치를 포함하지 않습니다. 개인 기준이 없는 경우 무릎 깊이 참고 범위만 분류하고, `change_score`는 계산할 수 없으므로 `None`을 반환합니다.

## 6. 설치 및 테스트

```bash
pip install -r personalization/requirements.txt
python -m unittest discover -s personalization/tests -v
```

## 주의 및 한계

- 60~90°는 문헌 정의를 종합해 만든 Formfit의 넓은 초기 참고 구간이며, 모든 사용자에게 적용되는 이상적인 자세나 부상 위험 임계값이 아닙니다.
- 2D 영상 각도는 카메라 방향·거리·높이, 가림, MediaPipe 관절 추정 오차에 영향을 받습니다.
- 몸통 기울기는 정강이 기울기, 스탠스, 발 방향, 부하 등과 함께 해석해야 합니다. 현재 기본 프로필에서는 절대 상체 각도를 채점하지 않습니다.
- 깊이 범위를 벗어났다는 표시만으로 잘못된 자세 또는 위험을 의미하지 않습니다.
- RPE 기반 휴식 시간과 모든 점수·임계값은 프로젝트 초기 휴리스틱이며, 실제 사용자 데이터와 멘토 검토를 통해 추가 검증해야 합니다.
