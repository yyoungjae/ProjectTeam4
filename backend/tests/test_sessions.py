from tests.test_auth import login, signup


def _auth(client):
    signup(client)
    token = login(client).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_start_session(client):
    headers = _auth(client)
    res = client.post("/api/sessions", headers=headers)
    assert res.status_code == 201
    body = res.json()
    assert body["id"]
    assert body["start_time"]
    assert body["end_time"] is None  # 방금 시작했으니 진행 중


def test_start_session_while_active(client):
    headers = _auth(client)
    client.post("/api/sessions", headers=headers)  # 이미 진행 중인 운동이 있는 상태
    res = client.post("/api/sessions", headers=headers)
    assert res.status_code == 409
    assert res.json()["code"] == "SESSION_ALREADY_ACTIVE"


def test_start_session_without_token(client):
    res = client.post("/api/sessions")
    assert res.status_code == 401


def _auth_other(client):
    """다른 사람(b@test.com)으로 가입·로그인."""
    signup(client, email="b@test.com", nickname="남의닉")
    token = login(client, email="b@test.com").json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_current_session_none(client):
    headers = _auth(client)
    res = client.get("/api/sessions/current", headers=headers)
    assert res.status_code == 404
    assert res.json()["code"] == "NOT_FOUND"


def test_current_session_exists(client):
    headers = _auth(client)
    started = client.post("/api/sessions", headers=headers).json()
    res = client.get("/api/sessions/current", headers=headers)
    assert res.status_code == 200
    assert res.json()["id"] == started["id"]


def test_end_session(client):
    headers = _auth(client)
    started = client.post("/api/sessions", headers=headers).json()
    res = client.patch(f"/api/sessions/{started['id']}/end", headers=headers)
    assert res.status_code == 200
    assert res.json()["end_time"] is not None
    # 종료했으니 진행 중인 운동은 없고, 새로 시작할 수 있다
    assert client.get("/api/sessions/current", headers=headers).status_code == 404
    assert client.post("/api/sessions", headers=headers).status_code == 201


def test_end_session_twice(client):
    headers = _auth(client)
    started = client.post("/api/sessions", headers=headers).json()
    client.patch(f"/api/sessions/{started['id']}/end", headers=headers)
    res = client.patch(f"/api/sessions/{started['id']}/end", headers=headers)
    assert res.status_code == 409
    assert res.json()["code"] == "SESSION_ALREADY_ENDED"


def test_end_session_not_found(client):
    headers = _auth(client)
    res = client.patch("/api/sessions/9999/end", headers=headers)
    assert res.status_code == 404


def test_end_other_users_session(client):
    headers = _auth(client)
    started = client.post("/api/sessions", headers=headers).json()
    other = _auth_other(client)
    res = client.patch(f"/api/sessions/{started['id']}/end", headers=other)
    assert res.status_code == 404  # 남의 세션은 건드릴 수 없다
    # 원래 주인의 세션은 그대로 진행 중
    assert client.get("/api/sessions/current", headers=headers).status_code == 200


def test_end_session_without_token(client):
    res = client.patch("/api/sessions/1/end")
    assert res.status_code == 401


def test_list_sessions_empty(client):
    headers = _auth(client)
    res = client.get("/api/sessions", headers=headers)
    assert res.status_code == 200
    assert res.json() == []


def test_list_sessions_latest_first(client):
    headers = _auth(client)
    first = client.post("/api/sessions", headers=headers).json()
    client.patch(f"/api/sessions/{first['id']}/end", headers=headers)
    second = client.post("/api/sessions", headers=headers).json()  # 진행 중
    res = client.get("/api/sessions", headers=headers)
    assert res.status_code == 200
    ids = [s["id"] for s in res.json()]
    assert ids == [second["id"], first["id"]]  # 최신(나중에 시작한 것)이 먼저
    assert res.json()[0]["end_time"] is None     # 진행 중
    assert res.json()[1]["end_time"] is not None  # 종료됨


def test_list_sessions_only_mine(client):
    headers = _auth(client)
    client.post("/api/sessions", headers=headers)
    other = _auth_other(client)
    client.post("/api/sessions", headers=other)
    res = client.get("/api/sessions", headers=headers)
    assert len(res.json()) == 1  # 남의 기록은 안 보인다


def test_list_sessions_without_token(client):
    res = client.get("/api/sessions")
    assert res.status_code == 401


def _add_set(session_id, set_no, **kwargs):
    """세트 업로드 API 가 아직 없으니, 테스트에서는 DB 에 직접 세트를 넣는다."""
    from app.core.database import SessionLocal
    from app.workouts.models import WorkoutSet

    with SessionLocal() as db:
        db.add(WorkoutSet(session_id=session_id, set_no=set_no, target_reps=10, rpe=7, **kwargs))
        db.commit()


def test_get_session_detail_empty_sets(client):
    headers = _auth(client)
    started = client.post("/api/sessions", headers=headers).json()
    res = client.get(f"/api/sessions/{started['id']}", headers=headers)
    assert res.status_code == 200
    assert res.json()["id"] == started["id"]
    assert res.json()["sets"] == []


def test_get_session_detail_with_sets(client):
    headers = _auth(client)
    started = client.post("/api/sessions", headers=headers).json()
    _add_set(started["id"], 2)
    _add_set(started["id"], 1)  # 일부러 순서를 뒤집어서 넣음
    res = client.get(f"/api/sessions/{started['id']}", headers=headers)
    sets = res.json()["sets"]
    assert [s["set_no"] for s in sets] == [1, 2]  # 세트 번호 순으로 나온다
    assert sets[0]["status"] == "PENDING"
    assert sets[0]["target_reps"] == 10


def test_get_session_detail_not_found(client):
    headers = _auth(client)
    res = client.get("/api/sessions/9999", headers=headers)
    assert res.status_code == 404


def test_get_other_users_session_detail(client):
    headers = _auth(client)
    started = client.post("/api/sessions", headers=headers).json()
    other = _auth_other(client)
    res = client.get(f"/api/sessions/{started['id']}", headers=other)
    assert res.status_code == 404


def test_get_session_detail_without_token(client):
    res = client.get("/api/sessions/1")
    assert res.status_code == 401


def test_current_still_works_with_detail_route(client):
    headers = _auth(client)
    client.post("/api/sessions", headers=headers)
    res = client.get("/api/sessions/current", headers=headers)
    assert res.status_code == 200  # "/current" 가 "{session_id}" 로 잘못 해석되지 않는다
