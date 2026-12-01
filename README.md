# ML , 스쿼트 분석과 개인 기준 프로필

### 개인 기준 생성 흐름

아래는 서비스 연동 시의 호출 순서입니다. 위의 PowerShell 절차는 현재 로컬에서 실행할 수 있습니다.

```text
로그인 사용자가 측면 보정 영상 업로드
  → workouts 서비스가 사용자 ID와 보정 요청 관리
  → ML 분석이 랜드마크와 무릎 각도 추출
  → calibration 모드가 반복 후보와 반복별 측정값 생성
  → build_profile()이 유효 반복을 골라 개인 기준 반환
  → workouts 서비스가 completed 프로필을 사용자 계정에 저장
```

## 폴더와 파일 역할

```text
ml/
└─ src/              영상 분석, 보정 기준 생성, 비교 도구
models/              로컬 분석용 MediaPipe 모델
videos/input/        원본 영상
results/             중간 CSV, 분석 결과, 로컬 개인 기준 JSON
```

| 파일 | 역할 |
| --- | --- |
| `pose_test.py` | 영상에서 MediaPipe 관절 좌표 추출 |
| `angle_analysis.py` | 영상 크기를 반영한 픽셀 좌표로 2D 무릎 각도 계산 |
| `torso_analysis.py` | 촬영 방향에 따라 화면상 몸통 기울기를 기록 |
| `attempt_detection.py`, `squat_detection.py` | 반복 후보 탐지와 보정·기본·개인화 모드 실행 |
| `analysis_config.py`, `threshold_manager.py` | 기본 설정 관리, 프로필 검증, 개인 깊이 기준 계산 |
| `rep_features.py`, `rep_torso_features.py` | 반복별 무릎·몸통 특징 생성 |
| `personal_baseline.py` | 보정 데이터에서 개인 기준 프로필 생성 |
| `combined_features.py` | 무릎·몸통 결과를 합치는 로컬 CSV 도구 |
| `compare_analysis_modes.py` | 별도 영상에서 기본·개인화 분석 결과를 비교하는 검증 도구 |

## 백엔드 연결
백엔드 서비스는 로그인한 사용자 ID와 같은 보정 영상에서 얻은 측정값을 `build_profile()`에 넘깁니다. 아래 예시는 저장소 루트에서 `ml`을 import할 수 있는 환경을 기준으로 합니다. `decoded_width`와 `decoded_height`에는 실제로 디코딩한 영상 프레임의 크기를 사용합니다.

```python
from ml.src.personal_baseline import build_profile

profile = build_profile(
    user_id=str(authenticated_user_id),
    capture={"width": decoded_width, "height": decoded_height, "camera_view": "side"},
    measurements={
        "knee": knee_frames,
        "detection": calibration_frames,
        "features": rep_features,
    },
    video_name=calibration_video_id,
)
```

각 측정값은 pandas DataFrame 또는 행 단위 딕셔너리 목록으로 전달합니다.

| 입력 | 필요한 필드 |
| --- | --- |
| `knee` | `frame`, `timestamp_ms`, `selected_knee_angle`, `selected_confidence` |
| `detection` | `frame`, `phase`, `rep_id`, `attempt_outcome`. 보정 후보의 결과는 `CALIBRATION` |
| `features` | `rep_id`, `min_knee_angle`. 실제 관측값으로 계산한 `knee_valid_ratio`도 전달 권장 |
| `torso` | `frame`, `torso_angle`, `torso_confidence`. 반복별 몸통 통계는 `features`의 `mean_torso_angle`, `max_torso_angle`, `torso_valid_ratio` 사용 |
| `summary` | `outcome`, `left_peak_angle`, `right_peak_angle`은 기립 각도의 대체 계산에 사용. `rep_id`와 `depth_reliable`을 전달하면 깊이 검증에 사용 |

### 역할 2 자세 판정과 추천(이 부분은 깃허브에 올라온 파일을 참고해서 작성한 파트인데 구체적인것은 건우님이 편하신대로 결정하면 됩니다)

일반 운동 분석에서 백엔드 서비스는 반복별 측정값과 사용 가능한 프로필을 역할 2에 넘깁니다. 현재 백엔드의 함수 이름과 인자는 다음과 같습니다. 판정·추천 구현과 입력 필드 매핑은 팀에서 연결할 부분입니다.

| 함수 | 전달할 값 |
| --- | --- |
| `judge(analysis, baseline)` | 반복별 측정값, 검증된 개인 프로필 또는 `None` |
| `recommend(current, baseline, previous_sets, rpe)` | 현재 세트 데이터, 개인 프로필 또는 `None`, 이전 세트, 사용자 체감 강도 |

- ML의 `COMPLETED`는 반복 분류 결과입니다. 자세 품질의 목표 깊이와 `depth_ok` 판정 기준은 역할 2가 별도로 정합니다.
- `baseline_confidence.level`은 프로필 신뢰도입니다. 개별 반복의 깊이 관측 신뢰도와 구분합니다. `depth_reliable`을 전달받는 경우, `False`인 반복에는 단정적인 깊이 피드백을 피합니다. 필드가 없을 때의 응답 방식은 데이터 규격에서 정합니다.

## 실행 (Windows PowerShell)

저장소 루트에서 실행합니다. 이미 프로젝트의 `.venv`가 준비돼 있다면 환경 생성과 설치를 건너뜁니다.

```powershell
python -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements.txt
```
- MediaPipe 모델 파일을 `models/pose_landmarker_lite.task`에 둡니다.

### 개인 기준 생성

다음 명령을 위에서부터 한 줄씩 실행합니다. 한 단계가 실패하면 해당 단계의 오류를 먼저 확인합니다.

```powershell
$py = ".\.venv\Scripts\python.exe"
$video = "squat_test_02"

& $py .\ml\src\pose_test.py $video
& $py .\ml\src\angle_analysis.py $video
& $py .\ml\src\squat_detection.py $video calibration
& $py .\ml\src\rep_features.py $video --calibration
```

몸통 기준도 저장하려면 프로필 생성 전에 다음 두 줄을 실행합니다.

```powershell
& $py .\ml\src\torso_analysis.py $video side
& $py .\ml\src\rep_torso_features.py $video --calibration
```

```powershell
& $py .\ml\src\personal_baseline.py $video user_001 side
```
