"""영상 파일 저장/삭제. 저장 위치를 바꾸고 싶으면(예: S3) 이 파일만 고치면 된다.

저장 경로: UPLOAD_DIR/{user_id}/{session_id}/{랜덤}.{확장자}
원본 파일명은 쓰지 않는다 (경로 조작·중복 방지).
"""

import os
import shutil
import uuid

from fastapi import UploadFile

from app.core.config import settings
from app.core.errors import AppError, ErrorCode

ALLOWED_EXTENSIONS = {".mp4", ".mov", ".webm", ".mkv"}
CHUNK_SIZE = 1024 * 1024  # 1MB 씩 나눠서 쓴다 (큰 영상을 통째로 메모리에 올리지 않기 위해)


def save_video(video: UploadFile, user_id: int, session_id: int) -> str:
    """영상을 디스크에 저장하고 저장 경로를 돌려준다."""
    ext = os.path.splitext(video.filename or "")[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise AppError(ErrorCode.INVALID_VIDEO)

    folder = os.path.join(settings.UPLOAD_DIR, str(user_id), str(session_id))
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"{uuid.uuid4().hex}{ext}")

    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    written = 0
    try:
        with open(path, "wb") as f:
            while chunk := video.file.read(CHUNK_SIZE):
                written += len(chunk)
                if written > max_bytes:
                    raise AppError(ErrorCode.VIDEO_TOO_LARGE)
                f.write(chunk)
    except Exception:
        delete_video(path)  # 쓰다 만 파일이 남지 않게 정리
        raise
    return path


def delete_video(path: str | None) -> None:
    if path and os.path.exists(path):
        os.remove(path)


def delete_user_videos(user_id: int) -> None:
    """한 유저의 영상 폴더를 통째로 지운다 (회원 탈퇴용)."""
    folder = os.path.join(settings.UPLOAD_DIR, str(user_id))
    shutil.rmtree(folder, ignore_errors=True)
