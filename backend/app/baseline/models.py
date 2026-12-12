"""개인 기준 동작(baseline) 테이블. 사용자 한 명당 한 줄."""

from datetime import datetime, timezone

from sqlalchemy import JSON, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Baseline(Base):
    __tablename__ = "baselines"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, index=True)
    source: Mapped[str] = mapped_column(String(20))  # "preset"(기본 기준) / "video"(내 영상)
    set_id: Mapped[int | None] = mapped_column(default=None)  # video 일 때 기준으로 쓴 세트
    values: Mapped[dict] = mapped_column(JSON)  # 항목별 중앙값 (화면 표시용 스냅샷)
    profile: Mapped[dict | None] = mapped_column(JSON, default=None)  # 개인화 기준 전체 (std 등)
    created_at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(timezone.utc))

    @property
    def capture_guide(self) -> dict | None:
        return (self.profile or {}).get("capture_guide") if self.source == "video" else None
