# ML , 스쿼트 분석과 개인 기준 프로필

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
| `personal_baseline.py` | 보정 데이터에서 개인 기준 프로필 v4 생성 |
| `combined_features.py` | 무릎·몸통 결과를 합치는 로컬 CSV 도구 |
| `compare_analysis_modes.py` | 별도 영상에서 기본·개인화 분석 결과를 비교하는 검증 도구 |



