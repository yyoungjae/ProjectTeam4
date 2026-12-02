"""baselines 테이블 조회/저장."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.baseline.models import Baseline


def find_by_user(db: Session, user_id: int) -> Baseline | None:
    return db.scalar(select(Baseline).where(Baseline.user_id == user_id))


def save(db: Session, baseline: Baseline) -> Baseline:
    db.add(baseline)
    db.commit()
    db.refresh(baseline)
    return baseline


def delete_by_user(db: Session, user_id: int) -> None:
    """commit 은 하지 않는다 (회원 탈퇴에서 한 번에 commit)."""
    baseline = find_by_user(db, user_id)
    if baseline is not None:
        db.delete(baseline)
