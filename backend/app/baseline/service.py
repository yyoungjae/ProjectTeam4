"""개인 기준 동작 로직. 기준 계산은 개인화 함수가 하고, 여기서는 저장만 한다.

- 기본 기준(preset): default_profile() 결과를 그대로 저장한다.
- 내 영상(video): 분석이 끝난 내 세트의 렙 목록으로 build_baseline_from_reps() 를 불러
  결과를 저장한다.
  (세트가 나중에 지워져도 기준은 남도록 결과를 복사해 둔다)
"""

from sqlalchemy.orm import Session

from app.baseline import repository as baseline_repository
from app.baseline.models import Baseline
from app.baseline.schemas import BaselineCreateRequest
from app.core.errors import AppError, ErrorCode
from app.personalization import algorithm
from app.personalization.bridge import medians, to_jsonable
from app.users.models import User
from app.workouts import repository as workout_repository


def get_baseline(db: Session, user: User) -> Baseline | None:
    return baseline_repository.find_by_user(db, user.id)  # 없으면 None (200 + null)


def save_baseline(db: Session, user: User, req: BaselineCreateRequest) -> Baseline:
    if req.source == "preset":
        source, set_id, profile = "preset", None, to_jsonable(algorithm.default_profile())
    else:
        workout_set = workout_repository.find_set_by_id(db, req.set_id)
        workout_session = (
            workout_repository.find_session_by_id(db, workout_set.session_id)
            if workout_set
            else None
        )
        # 남의 세트는 없는 것처럼 404 (세트 조회 API 와 같은 규칙)
        if workout_session is None or workout_session.user_id != user.id:
            raise AppError(ErrorCode.NOT_FOUND)
        analysis = workout_set.analysis or {}
        reps = analysis.get("reps") or []
        if workout_set.status != "DONE" or not reps:
            raise AppError(ErrorCode.BASELINE_SET_REQUIRED)
        try:
            profile = to_jsonable(algorithm.build_baseline_from_reps(reps))
        except ValueError:  # 쓸 수 있는 렙이 하나도 없음
            raise AppError(ErrorCode.BASELINE_SET_REQUIRED)
        if analysis.get("capture_guide"):
            profile["capture_guide"] = analysis["capture_guide"]
        source, set_id = "video", workout_set.id

    baseline = baseline_repository.find_by_user(db, user.id) or Baseline(user_id=user.id)
    baseline.source, baseline.set_id = source, set_id
    baseline.profile, baseline.values = profile, medians(profile)
    return baseline_repository.save(db, baseline)
