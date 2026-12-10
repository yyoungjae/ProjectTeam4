"""운동 세션 + 세트 API. 경로는 Notion 명세 기준."""

from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response

from app.core.deps import CurrentUser, DbSession
from app.workouts import service
from app.workouts.schemas import (
    SessionDetailResponse,
    SessionListItem,
    SessionResponse,
    SetDetailResponse,
    SetStatusResponse,
    SetUploadResponse,
)

router = APIRouter(tags=["운동"])


@router.post("/api/sessions", response_model=SessionResponse, status_code=201)
def start_session(user: CurrentUser, db: DbSession):
    return service.start_session(db, user)


@router.get("/api/sessions", response_model=list[SessionListItem])
def list_sessions(user: CurrentUser, db: DbSession):
    return service.list_sessions(db, user)


# 주의: "/current" 는 "/{session_id}" 보다 위에 있어야 한다 (나중에 {session_id} 조회를 만들 때)
@router.get("/api/sessions/current", response_model=SessionResponse)
def get_current_session(user: CurrentUser, db: DbSession):
    return service.get_current_session(db, user)


@router.get("/api/sessions/{session_id}", response_model=SessionDetailResponse)
def get_session(session_id: int, user: CurrentUser, db: DbSession):
    return service.get_session(db, user, session_id)


@router.patch("/api/sessions/{session_id}/end", response_model=SessionResponse)
def end_session(session_id: int, user: CurrentUser, db: DbSession):
    return service.end_session(db, user, session_id)


@router.get("/api/sets/{set_id}/status", response_model=SetStatusResponse)
def get_set_status(set_id: int, user: CurrentUser, db: DbSession):
    return service.get_set_status(db, user, set_id)


@router.get("/api/sets/{set_id}", response_model=SetDetailResponse)
def get_set(set_id: int, user: CurrentUser, db: DbSession):
    return service.get_set(db, user, set_id)


@router.get("/api/sets/{set_id}/correction-frame/{rep_id}")
def get_correction_frame(set_id: int, rep_id: int, user: CurrentUser, db: DbSession):
    workout_set = service.get_set(db, user, set_id)
    comparison = (workout_set.analysis or {}).get("depth_correction") or {}
    source = next((example["source"] for key in ("representative", "largest_gap")
                   if (example := comparison.get(key)) and example["rep_id"] == rep_id), None)
    if source is None:
        source = next((rep.get("bottom_skeleton")
                       for rep in (workout_set.analysis or {}).get("basic_posture", [])
                       if rep.get("rep_id") == rep_id), None)
    if not source or source.get("status") != "measured" or not workout_set.video_path:
        raise HTTPException(status_code=404)

    import cv2

    capture = cv2.VideoCapture(workout_set.video_path)
    try:
        positioned = capture.set(cv2.CAP_PROP_POS_FRAMES, source["frame"])
        ok, frame = capture.read() if positioned else (False, None)
    finally:
        capture.release()
    if not ok or frame.shape[:2] != (source["image_height"], source["image_width"]):
        raise HTTPException(status_code=404)
    ok, jpeg = cv2.imencode(".jpg", frame)
    if not ok:
        raise HTTPException(status_code=404)
    return Response(jpeg.tobytes(), media_type="image/jpeg", headers={"Cache-Control": "private, no-store"})


@router.post(
    "/api/sessions/{session_id}/sets",
    response_model=SetUploadResponse,
    status_code=202,
    summary="세트 영상 업로드 (분석은 백그라운드)",
)
def upload_set(
    session_id: int,
    request: Request,
    user: CurrentUser,
    db: DbSession,
    background_tasks: BackgroundTasks,
    video: Annotated[UploadFile, File(description="측면 촬영 영상 (mp4, mov, webm, mkv)")],
    target_reps: Annotated[int, Form(ge=1, le=100)],
    rpe: Annotated[int, Form(ge=1, le=10)],
    depth_goal_deg: Annotated[int | None, Form(ge=1, le=180)] = None,
    parallel_goal: Annotated[bool, Form()] = False,
    practice_focus: Annotated[Literal["depth", "trunk_stability"], Form()] = "depth",
):
    started_at = getattr(request.state, "started_at", None)  # 업로드 시작 시각 (미들웨어)
    workout_set = service.create_set(
        db, user, session_id, video, target_reps, rpe, started_at,
        depth_goal_deg=depth_goal_deg, parallel_goal=parallel_goal, practice_focus=practice_focus,
    )
    background_tasks.add_task(service.process_set, workout_set.id)  # 응답을 보낸 뒤에 실행됨
    return workout_set


# TODO
# GET   /api/baseline                      개인 기준 조회
