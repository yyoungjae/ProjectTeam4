"""운동 세션/세트 조회·저장."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.workouts.models import WorkoutSession, WorkoutSet


def find_active_session(db: Session, user_id: int) -> WorkoutSession | None:
    """진행 중인(end_time 이 비어 있는) 세션."""
    return db.scalar(
        select(WorkoutSession).where(
            WorkoutSession.user_id == user_id,
            WorkoutSession.end_time.is_(None),
        )
    )


def save_session(db: Session, workout_session: WorkoutSession) -> WorkoutSession:
    db.add(workout_session)
    db.commit()
    db.refresh(workout_session)
    return workout_session


def find_session_by_id(db: Session, session_id: int) -> WorkoutSession | None:
    return db.get(WorkoutSession, session_id)


def find_sessions_by_user(db: Session, user_id: int) -> list[WorkoutSession]:
    """내 운동 기록 전체, 최신순."""
    return list(
        db.scalars(
            select(WorkoutSession)
            .where(WorkoutSession.user_id == user_id)
            .order_by(WorkoutSession.start_time.desc(), WorkoutSession.id.desc())
        )
    )


def find_set_by_id(db: Session, set_id: int) -> WorkoutSet | None:
    return db.get(WorkoutSet, set_id)


def next_set_no(db: Session, session_id: int) -> int:
    """이 세션의 다음 세트 번호 (지금까지 가장 큰 번호 + 1)."""
    current_max = db.scalar(
        select(func.max(WorkoutSet.set_no)).where(WorkoutSet.session_id == session_id)
    )
    return (current_max or 0) + 1


def save_set(db: Session, workout_set: WorkoutSet) -> WorkoutSet:
    db.add(workout_set)
    db.commit()
    db.refresh(workout_set)
    return workout_set


def delete_all_by_user(db: Session, user_id: int) -> None:
    """유저의 세션을 전부 지운다. 세트는 relationship 의 cascade 로 같이 지워진다.
    commit 은 하지 않는다 (호출한 쪽에서 한 번에 commit)."""
    for workout_session in find_sessions_by_user(db, user_id):
        db.delete(workout_session)
