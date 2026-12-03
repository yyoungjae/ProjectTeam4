"""2번(개인화) 알고리즘을 저장소의 'personalization/' 폴더에서 그대로 불러온다.

백엔드는 분석·판정을 하지 않는다. 개인화 코드는 복사하지 않고 import 만 한다.
(이 패키지 이름도 personalization 이라 헷갈리지 않게 algorithm 으로 꺼내 쓴다)

개인화 함수 (personalization/backend_api.py):
- analyze_set(reps, profile, rpe, pain_reported=False): 세트 하나 분석
- build_baseline_from_reps(reps): 내 세트로 기준 만들기
- default_profile(): 기본 기준
- finalize_workout(set_results, history, ...): 운동 종료 시 다음 운동 세트 수 (배포 후 연결)
"""

import importlib

from app.core.team_code import use_repo_root

use_repo_root()
algorithm = importlib.import_module("personalization")  # 저장소 루트의 개인화 폴더
