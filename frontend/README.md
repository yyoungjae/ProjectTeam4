# frontend (React + Vite)

## 실행 (Windows)

프로젝트 루트에서 터미널을 실행한다.

```powershell
cd frontend
npm.cmd install
npm.cmd run dev -- --open
```

## 폴더 구조


| 위치 | 역할 |
| --- | --- |
| `src/App.jsx` | 현재 화면, 로그인 상태, 운동 진행 흐름 |
| `src/core/` | HTTP 요청, Bearer 토큰, 에러 처리와 값 표시 |
| `src/auth/` | 로그인·회원가입 화면과 API |
| `src/users/` | 내 정보 화면과 조회·수정 API |
| `src/workouts/` | 세트 입력·분석·결과·기록 화면, 운동 API와 결과 변환 |
| `src/api.js` | 기능별 요청을 하나의 클라이언트로 묶는 진입점 |
| `src/demoApi.js` | 서버 없이 시연할 때 사용하는 예시 데이터 |

## 팀 분석 결과 시연

**로그인 없이 시연 보기 → 운동 시작 → 영상 없이 시연**을 누르면 팀 분석 예시를 표시한다. `src/fixtures/personalizationSample.json`은 개인화 폴더의 결과 JSON과 반복별 CSV, 분석 폴더의 `squat_test_03_combined_features.csv`에서 화면에 필요한 값만 가져왔다. 팀 예시의 피로도는 6/10이다. 이 시연 버튼은 선택한 영상을 분석하지 않는다.

## 백엔드 연동

개발 서버는 `/api` 요청을 `http://127.0.0.1:8000`으로 넘긴다. 백엔드를 실행한 뒤 `http://localhost:8000/docs`에서 실제 경로와 필드를 확인한다. 배포 시 같은 출처의 `/api`를 쓰거나 Vite 환경 변수 `VITE_API_BASE_URL`에 백엔드 주소를 지정할 수 있다.

회원가입 후 로그인으로 토큰을 발급받는다. 영상 업로드는 `video`, `rpe`(1~10), `target_reps`(1~100)를 보낸다. 지원 형식은 MP4·MOV·WEBM·MKV이며 서버 기본 용량 제한은 300MB다.

서버의 세트 상태를 조회한 뒤 분석 결과와 추천 휴식을 표시한다. 기록 그래프는 운동 목록의 `avg_change_score`를 사용한다. 내 정보에서 닉네임과 분석 후 영상 삭제 설정을 수정할 수 있다.

실제 영상 분석에는 백엔드의 MediaPipe 모델 파일이 필요하다. 회원가입 직후 팀 예시 기준을 선택하거나 측면 영상을 올려 개인 기준을 만들 수 있다. 개인 기준은 검출 품질이 충분하고 스쿼트가 5회 이상 검출된 세트에서 저장한다.
