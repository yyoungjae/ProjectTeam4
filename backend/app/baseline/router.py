"""개인 기준 동작 API. 프론트(회원가입 직후, 내 정보, 결과 화면)가 쓴다."""

from fastapi import APIRouter

from app.baseline import service
from app.baseline.schemas import BaselineCreateRequest, BaselineResponse
from app.core.deps import CurrentUser, DbSession

router = APIRouter(prefix="/api/baseline", tags=["기준 동작"])


@router.get("", response_model=BaselineResponse | None)
def get_baseline(user: CurrentUser, db: DbSession):
    """아직 기준이 없으면 404 가 아니라 200 + null (프론트가 '기준 없음'으로 처리한다)."""
    return service.get_baseline(db, user)


@router.post("", response_model=BaselineResponse)
def save_baseline(req: BaselineCreateRequest, user: CurrentUser, db: DbSession):
    return service.save_baseline(db, user, req)
