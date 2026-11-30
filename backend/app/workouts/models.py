"""운동 세션(workout_sessions)과 세트(sets) 테이블.

TODO: ERD 정하고 작성
- WorkoutSession: 운동 한 번 (사용자, 시작/종료 시각)
- Set: 세트 하나 (영상 경로, target_reps, rpe, status, 분석 결과 JSON)
"""

from datetime import datetime, timezone

from sqlalchemy import JSON, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class WorkoutSession(Base):
    __tablename__ = "workout_sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    start_time: Mapped[datetime] = mapped_column(default=lambda: datetime.now(timezone.utc))
    end_time: Mapped[datetime | None] = mapped_column(default=None, nullable=True)
    sets: Mapped[list["WorkoutSet"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="WorkoutSet.set_no",
    )

    # ---- 화면에 보여줄 집계값 (DB 칸이 아니라 sets 로 계산한다) ----
    # 분석이 끝난(DONE) 세트만 센다. 실패했거나 분석 중인 세트는 제외.

    @property
    def done_sets(self) -> list["WorkoutSet"]:
        return [s for s in self.sets if s.status == "DONE"]

    @property
    def set_count(self) -> int:
        return len(self.done_sets)

    @property
    def total_reps(self) -> int:
        return sum(s.rep_count or 0 for s in self.done_sets)

    @property
    def avg_change_score(self) -> float | None:
        scores = [s.change_score for s in self.done_sets if s.change_score is not None]
        return round(sum(scores) / len(scores), 2) if scores else None

    @property
    def duration_sec(self) -> int | None:
        if self.end_time is None:  # 진행 중이면 아직 모름
            return None
        return int((self.end_time - self.start_time).total_seconds())

class WorkoutSet(Base):
    __tablename__ = "sets"
    __table_args__ = (UniqueConstraint("session_id", "set_no"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("workout_sessions.id"), index=True
    )
    set_no: Mapped[int]
    video_path: Mapped[str | None] = mapped_column(String(255))
    target_reps: Mapped[int]
    rpe: Mapped[int]
    status: Mapped[str] = mapped_column(String(20), default="PENDING")
    error_code: Mapped[str | None] = mapped_column(String(50))
    rep_count: Mapped[int | None]
    change_score: Mapped[float | None]
    rest_sec: Mapped[int | None]
    next_target_reps: Mapped[int | None]
    analysis: Mapped[dict | None] = mapped_column(JSON)  # 1번 측정값
    result: Mapped[dict | None] = mapped_column(JSON)    # 2번 판정/추천 결과
    created_at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(timezone.utc))
    analyzed_at: Mapped[datetime | None]
    session: Mapped["WorkoutSession"] = relationship(back_populates="sets")