"""운동/세트 로직.

세트 분석 흐름 (백그라운드에서 실행):
    status = PROCESSING
    analysis = analyze(video_path)                       # 1번
    verdict  = judge(analysis, baseline)                 # 2번
    rec      = recommend(verdict, baseline, prev_sets, rpe)  # 2번
    결과 저장, status = DONE   (예외 나면 FAILED)
"""

import logging
from datetime import datetime, timezone

from fastapi import UploadFile
from sqlalchemy.orm import Session

from app.analysis.analyzer import analyze, depth_comparison
from app.baseline import repository as baseline_repository
from app.core.database import SessionLocal
from app.core.errors import AppError, ErrorCode
from app.recommend.judge import judge
from app.recommend.recommend import recommend
from app.users import repository as user_repository
from app.users.models import User
from app.workouts import repository as workout_repository
from app.workouts import storage
from app.workouts.models import WorkoutSession, WorkoutSet

logger = logging.getLogger(__name__)


def start_session(db: Session, user: User) -> WorkoutSession:
    # 진행 중인 운동이 이미 있으면 새로 시작할 수 없다
    if workout_repository.find_active_session(db, user.id):
        raise AppError(ErrorCode.SESSION_ALREADY_ACTIVE)
    return workout_repository.save_session(db, WorkoutSession(user_id=user.id))


def get_current_session(db: Session, user: User) -> WorkoutSession:
    session = workout_repository.find_active_session(db, user.id)
    if session is None:
        raise AppError(ErrorCode.NOT_FOUND, "진행 중인 운동이 없습니다.")
    return session


def _get_my_session(db: Session, user: User, session_id: int) -> WorkoutSession:
    """내 세션만 돌려준다. 없는 세션이든 남의 세션이든 똑같이 404 (존재 여부를 알려주지 않음)."""
    session = workout_repository.find_session_by_id(db, session_id)
    if session is None or session.user_id != user.id:
        raise AppError(ErrorCode.NOT_FOUND, "운동을 찾을 수 없습니다.")
    return session


def get_session(db: Session, user: User, session_id: int) -> WorkoutSession:
    return _get_my_session(db, user, session_id)


def end_session(db: Session, user: User, session_id: int) -> WorkoutSession:
    session = _get_my_session(db, user, session_id)
    if session.end_time is not None:
        raise AppError(ErrorCode.SESSION_ALREADY_ENDED)
    session.end_time = datetime.now(timezone.utc)
    return workout_repository.save_session(db, session)


def list_sessions(db: Session, user: User) -> list[WorkoutSession]:
    return workout_repository.find_sessions_by_user(db, user.id)


def _get_my_set(db: Session, user: User, set_id: int) -> WorkoutSet:
    """내 세트만 돌려준다 (세트 → 세션 → 주인 확인). 없는 세트든 남의 세트든 똑같이 404."""
    workout_set = workout_repository.find_set_by_id(db, set_id)
    if workout_set is None or workout_set.session.user_id != user.id:
        raise AppError(ErrorCode.NOT_FOUND, "세트를 찾을 수 없습니다.")
    return workout_set


def get_set(db: Session, user: User, set_id: int) -> WorkoutSet:
    return _get_my_set(db, user, set_id)


def get_set_status(db: Session, user: User, set_id: int) -> WorkoutSet:
    return _get_my_set(db, user, set_id)


def create_set(
    db: Session,
    user: User,
    session_id: int,
    video: UploadFile,
    target_reps: int,
    rpe: int,
    started_at: datetime | None = None,
    *,
    depth_goal_deg: int | None = None,
    parallel_goal: bool = False,
    practice_focus: str = "depth",
) -> WorkoutSet:
    """영상을 저장하고 세트를 PENDING 으로 만든다. 분석은 router 가 백그라운드로 따로 돌린다.

    started_at: 업로드가 시작된 시각. 있으면 세트의 created_at 으로 쓴다 (휴식은 이때부터 센다).
    """
    session = _get_my_session(db, user, session_id)
    if session.end_time is not None:
        raise AppError(ErrorCode.SESSION_ALREADY_ENDED)

    video_path = storage.save_video(video, user.id, session.id)
    try:
        workout_set = WorkoutSet(
            session_id=session.id,
            set_no=workout_repository.next_set_no(db, session.id),
            video_path=video_path,
            target_reps=target_reps,
            rpe=rpe,
        )
        if started_at is not None:
            workout_set.created_at = started_at
        if parallel_goal or depth_goal_deg is None:
            workout_set.analysis = {"parallel_goal": True}
        else:
            workout_set.analysis = {"depth_goal_deg": depth_goal_deg}
        workout_set.analysis = {**workout_set.analysis, "practice_focus": practice_focus}
        return workout_repository.save_set(db, workout_set)
    except Exception:
        storage.delete_video(video_path)  # DB 저장이 실패하면 영상도 지운다
        raise


def _seconds_since(started_at: datetime) -> float:
    """업로드 시작 시각부터 지금까지 지난 초. SQLite 는 시간대를 버리므로 UTC 로 본다."""
    if started_at.tzinfo is None:
        started_at = started_at.replace(tzinfo=timezone.utc)
    return max(0.0, (datetime.now(timezone.utc) - started_at).total_seconds())


def _depth_correction_or_unavailable(set_id: int, analysis: dict) -> dict:
    """깊이 보정 예시(분석 쪽 함수)를 붙인다. 이것만 실패하면 세트 결과는 살리고 '없음'으로 둔다."""
    try:
        return depth_comparison(analysis)
    except Exception:
        logger.exception("세트 %s 깊이 보정 예시 만들기 실패", set_id)
        return {"status": "unavailable", "reason": "failed"}


def process_set(set_id: int) -> None:
    """[백그라운드] 세트 하나를 분석한다.

    요청이 끝나면 요청용 DB 세션은 닫히므로, 여기서는 자기 세션(SessionLocal)을 새로 연다.
    """
    db = SessionLocal()
    try:
        workout_set = workout_repository.find_set_by_id(db, set_id)
        if workout_set is None:
            return
        user = user_repository.find_by_id(db, workout_set.session.user_id)

        workout_set.status = "PROCESSING"
        db.commit()

        try:
            my_baseline = baseline_repository.find_by_user(db, user.id)
            baseline = my_baseline.values if my_baseline else None
            profile = my_baseline.profile if my_baseline else None  # 없으면 기본 기준으로 계산
            analysis = analyze(workout_set.video_path)  # 1번
            verdict = judge(analysis, baseline)  # 2번
            previous_sets = [
                {
                    "set_no": s.set_no,
                    "rep_count": s.rep_count,
                    "change_score": s.change_score,
                    "analysis": s.analysis,
                    "result": s.result,
                }
                for s in workout_set.session.sets
                if s.status == "DONE" and s.id != workout_set.id
            ]
            rec = recommend(
                {"analysis": analysis, "verdict": verdict},
                profile,
                previous_sets,
                workout_set.rpe,
                elapsed_before_analysis_sec=_seconds_since(workout_set.created_at),
            )
            report = rec.pop("personalization_report")

            analysis["practice_focus"] = (workout_set.analysis or {}).get("practice_focus", "depth")
            goal = (workout_set.analysis or {}).get("depth_goal_deg")
            if goal is None or (workout_set.analysis or {}).get("parallel_goal") is True:
                analysis["parallel_goal"] = True
            else:
                analysis["depth_goal_deg"] = goal
            previous = max(
                (item for item in workout_set.session.sets
                 if item.status == "DONE" and item.set_no < workout_set.set_no),
                key=lambda item: item.set_no,
                default=None,
            )
            if previous is not None:
                previous_analysis = previous.analysis or {}
                analysis["previous_depth"] = {
                    "set_id": previous.id,
                    "set_no": previous.set_no,
                    "depth_goal_deg": previous_analysis.get("depth_goal_deg"),
                    "parallel_goal": previous_analysis.get("parallel_goal") is True,
                    "reps": [
                        {
                            "knee_flexion_deg": rep.get("knee_flexion_deg"),
                            "side_view": {
                                "thigh_below_horizontal_deg": (rep.get("side_view") or {}).get("thigh_below_horizontal_deg"),
                                "trunk_stability": {"status": ((rep.get("side_view") or {}).get("trunk_stability") or {}).get("status")},
                            },
                        }
                        for rep in previous_analysis.get("basic_posture", [])
                    ],
                }
            analysis["depth_correction"] = _depth_correction_or_unavailable(set_id, analysis)
            workout_set.analysis = analysis
            workout_set.result = {
                "verdict": verdict,
                "recommendation": rec,
                "personalization_report": report,
            }
            workout_set.rep_count = analysis["rep_count"]
            workout_set.change_score = rec["change_score"]
            workout_set.rest_sec = rec["rest_sec"]
            workout_set.next_target_reps = rec["next_target_reps"]
            workout_set.analyzed_at = datetime.now(timezone.utc)
            workout_set.status = "DONE"
            db.commit()
        except Exception as exc:
            logger.exception("세트 %s 분석 실패", set_id)
            db.rollback()
            workout_set.status = "FAILED"
            workout_set.analysis = None  # 업로드 때 넣어 둔 깊이 목표가 결과처럼 남지 않게 비운다
            # 분석 쪽에서 error_code 를 단 예외를 던지면 그 코드를 쓴다 (예: 사람이 안 보임)
            workout_set.error_code = getattr(exc, "error_code", "ANALYSIS_FAILED")
            db.commit()

        # 성공이든 실패든, 설정이 켜져 있으면 영상은 지운다 (수치만 남김)
        if user is not None and user.delete_video_after_analysis:
            storage.delete_video(workout_set.video_path)
            workout_set.video_path = None
            db.commit()
    finally:
        db.close()
