"""회원 탈퇴 API 테스트 (DELETE /api/users/me).

탈퇴하면 계정, 운동 기록(세션/세트), 업로드한 영상이 모두 사라진다.
"""

import os

from sqlalchemy import func, select

from app.core.config import settings
from app.core.database import SessionLocal
from app.users.models import User
from app.workouts.models import WorkoutSession, WorkoutSet
from tests.test_auth import login, signup
from tests.test_set_upload import upload, video_files
from tests.test_sets import _auth, _auth_other, start


def count(model) -> int:
    with SessionLocal() as db:
        return db.scalar(select(func.count()).select_from(model))


def test_delete_me_returns_204(client):
    headers = _auth(client)
    res = client.delete("/api/users/me", headers=headers)
    assert res.status_code == 204
    assert res.content == b""
    assert count(User) == 0


def test_delete_me_requires_login(client):
    res = client.delete("/api/users/me")
    assert res.status_code == 401
    assert res.json()["code"] == "UNAUTHORIZED"


def test_cannot_login_or_use_token_after_delete(client):
    headers = _auth(client)
    client.delete("/api/users/me", headers=headers)

    assert login(client).status_code == 401  # 같은 이메일/비밀번호로 로그인 불가
    assert client.get("/api/users/me", headers=headers).status_code == 401  # 옛 토큰도 불가


def test_can_sign_up_again_with_same_email_after_delete(client):
    headers = _auth(client)
    client.delete("/api/users/me", headers=headers)
    assert signup(client).status_code == 201  # 이메일/닉네임이 다시 비어 있다


def test_delete_removes_sessions_sets_and_videos(client):
    headers = _auth(client)
    session_id = start(client, headers)
    upload(client, headers, session_id)
    upload(client, headers, session_id)
    assert count(WorkoutSession) == 1 and count(WorkoutSet) == 2
    assert len(video_files()) == 2

    client.delete("/api/users/me", headers=headers)

    assert count(WorkoutSession) == 0
    assert count(WorkoutSet) == 0
    assert video_files() == []
    assert not any(
        os.path.isdir(os.path.join(settings.UPLOAD_DIR, d))
        for d in os.listdir(settings.UPLOAD_DIR)
    )  # 유저 폴더도 남지 않는다


def test_delete_works_with_active_session(client):
    headers = _auth(client)
    start(client, headers)  # 진행 중인 운동이 있어도 탈퇴할 수 있다
    assert client.delete("/api/users/me", headers=headers).status_code == 204
    assert count(WorkoutSession) == 0


def test_delete_does_not_touch_other_users_data(client):
    mine = _auth(client)
    other = _auth_other(client)
    my_session = start(client, mine)
    other_session = start(client, other)
    upload(client, mine, my_session)
    other_set = upload(client, other, other_session).json()["id"]

    client.delete("/api/users/me", headers=mine)

    assert count(User) == 1
    assert count(WorkoutSession) == 1
    assert len(video_files()) == 1  # 남의 영상은 그대로
    res = client.get(f"/api/sets/{other_set}", headers=other)
    assert res.status_code == 200 and res.json()["status"] == "DONE"
