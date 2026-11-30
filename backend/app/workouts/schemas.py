"""운동/세트 요청·응답 모양."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class SessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    start_time: datetime
    end_time: datetime | None  # None 이면 진행 중


class SessionListItem(SessionResponse):
    """운동 목록/상세에 쓰는 응답. 시간 정보 + 집계값 (분석이 끝난 세트 기준)."""

    set_count: int
    total_reps: int
    avg_change_score: float | None  # 끝난 세트가 없으면 null
    duration_sec: int | None  # 진행 중이면 null


class SetSummary(BaseModel):
    """세션 상세 안에 들어가는 세트 요약. (분석 JSON 은 세트 상세에서만 내려준다)"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    set_no: int
    target_reps: int
    rpe: int
    status: str
    rep_count: int | None
    change_score: float | None
    rest_sec: int | None
    next_target_reps: int | None
    created_at: datetime


class SessionDetailResponse(SessionListItem):
    sets: list[SetSummary]


class SetStatusResponse(BaseModel):
    """분석 상태 확인용 (프론트가 2~3초마다 호출)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    status: str  # PENDING / PROCESSING / DONE / FAILED
    error_code: str | None


class SetDetailResponse(BaseModel):
    """세트 결과. analysis / result 안쪽 모양은 1번·2번이 정한다. DONE 이 되기 전엔 null."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    session_id: int
    set_no: int
    target_reps: int
    rpe: int
    status: str
    error_code: str | None
    rep_count: int | None
    change_score: float | None
    rest_sec: int | None
    next_target_reps: int | None
    analysis: dict | None
    result: dict | None
    created_at: datetime
    analyzed_at: datetime | None


class SetUploadResponse(BaseModel):
    """영상 업로드 직후 응답. 분석은 이제 막 시작이라 status 는 PENDING."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    set_no: int
    status: str
