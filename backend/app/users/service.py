"""사용자 로직. DB 접근은 users.repository 를 통해서만 한다."""

from sqlalchemy.orm import Session

from app.baseline import repository as baseline_repository
from app.core.errors import AppError, ErrorCode
from app.users import repository as user_repository
from app.users.models import User
from app.users.schemas import UserUpdateRequest
from app.workouts import repository as workout_repository
from app.workouts import storage


def update_me(db: Session, user: User, req: UserUpdateRequest) -> User:
    changes = req.model_dump(exclude_unset=True)  # 요청에 실제로 들어온 필드만

    new_nickname = changes.get("nickname")
    if new_nickname is not None and new_nickname != user.nickname:
        if user_repository.find_by_nickname(db, new_nickname):
            raise AppError(ErrorCode.NICKNAME_TAKEN)
        user.nickname = new_nickname

    if changes.get("delete_video_after_analysis") is not None:
        user.delete_video_after_analysis = changes["delete_video_after_analysis"]

    return user_repository.save(db, user)


def delete_me(db: Session, user: User) -> None:
    """회원 탈퇴. 내 운동 기록(세션, 세트)과 업로드한 영상까지 전부 지운다."""
    user_id = user.id
    workout_repository.delete_all_by_user(db, user_id)  # 세션 + 세트
    baseline_repository.delete_by_user(db, user_id)  # 개인 기준
    user_repository.delete(db, user)  # 여기서 한 번에 commit
    storage.delete_user_videos(user_id)  # DB 삭제가 성공한 뒤에 파일을 지운다
