"""세트 조회 API 테스트.

세트 업로드 API 가 아직 없으므로, 테스트에서는 DB 에 세트를 직접 넣어 둔다.
(업로드 API 를 만들면 make_set 대신 그걸 쓰면 된다.)
"""

from datetime import datetime, timezone

from app.core.database import SessionLocal
from app.workouts.models import WorkoutSet
from tests.conftest import fake_analyze
from tests.test_auth import login, signup


def _auth(client):
    signup(client)
    token = login(client).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _auth_other(client):
    signup(client, email="b@test.com", nickname="남의닉")
    token = login(client, email="b@test.com").json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def start(client, headers):
    return client.post("/api/sessions", headers=headers).json()["id"]


def make_set(session_id, set_no=1, status="DONE", **kwargs) -> int:
    """DB 에 세트를 직접 만든다. status 가 DONE 이면 분석/판정 결과도 채워 둔다."""
    fields = dict(session_id=session_id, set_no=set_no, target_reps=10, rpe=7, status=status)
    if status == "DONE":
        analysis = fake_analyze("fake.mp4")  # 분석기(ml/ 영상 분석) 결과와 같은 모양의 가짜
        fields.update(
            video_path="uploads/1/1/secret.mp4",  # 서버 내부 경로 (응답에 나가면 안 됨)
            analysis=analysis,
            result={
                "verdict": {"feedback": []},
                "recommendation": {"rest_sec": 90, "next_target_reps": 9, "reason": "임시"},
            },
            rep_count=analysis["rep_count"],
            change_score=38.5,
            rest_sec=90,
            next_target_reps=9,
            analyzed_at=datetime.now(timezone.utc),
        )
    fields.update(kwargs)
    with SessionLocal() as db:
        workout_set = WorkoutSet(**fields)
        db.add(workout_set)
        db.commit()
        return workout_set.id


# ---------- GET /api/sets/{id} ----------


def test_set_detail_done(client):
    headers = _auth(client)
    set_id = make_set(start(client, headers))
    res = client.get(f"/api/sets/{set_id}", headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert body["id"] == set_id
    assert body["status"] == "DONE"
    assert body["target_reps"] == 10 and body["rpe"] == 7
    assert body["rep_count"] == 10
    assert body["change_score"] == 38.5
    assert body["rest_sec"] == 90
    assert body["next_target_reps"] == 9
    assert len(body["analysis"]["reps"]) == 10  # 1번 결과가 그대로 담긴다
    assert body["result"]["recommendation"]["rest_sec"] == 90  # 2번 결과가 그대로 담긴다
    assert body["analyzed_at"] is not None
    assert body["error_code"] is None


def test_set_detail_hides_internal_fields(client):
    headers = _auth(client)
    set_id = make_set(start(client, headers))
    body = client.get(f"/api/sets/{set_id}", headers=headers).json()
    assert "video_path" not in body  # 서버 내부 경로는 응답에 나가면 안 됨


def test_set_detail_pending_has_no_result(client):
    headers = _auth(client)
    set_id = make_set(start(client, headers), status="PENDING")
    body = client.get(f"/api/sets/{set_id}", headers=headers).json()
    assert body["status"] == "PENDING"
    assert body["analysis"] is None and body["result"] is None
    assert body["rest_sec"] is None and body["next_target_reps"] is None


def test_set_detail_failed(client):
    headers = _auth(client)
    set_id = make_set(start(client, headers), status="FAILED", error_code="ANALYSIS_FAILED")
    body = client.get(f"/api/sets/{set_id}", headers=headers).json()
    assert body["status"] == "FAILED"
    assert body["error_code"] == "ANALYSIS_FAILED"
    assert body["analysis"] is None


def test_set_detail_not_found(client):
    headers = _auth(client)
    res = client.get("/api/sets/9999", headers=headers)
    assert res.status_code == 404
    assert res.json()["code"] == "NOT_FOUND"


def test_set_detail_other_users_set(client):
    headers = _auth(client)
    set_id = make_set(start(client, headers))
    other = _auth_other(client)
    assert client.get(f"/api/sets/{set_id}", headers=other).status_code == 404  # 남의 세트


def test_set_detail_without_token(client):
    assert client.get("/api/sets/1").status_code == 401


# ---------- GET /api/sets/{id}/status ----------


def test_set_status_done(client):
    headers = _auth(client)
    set_id = make_set(start(client, headers))
    res = client.get(f"/api/sets/{set_id}/status", headers=headers)
    assert res.status_code == 200
    assert res.json() == {"id": set_id, "status": "DONE", "error_code": None}


def test_set_status_each_state(client):
    headers = _auth(client)
    sid = start(client, headers)
    for no, status in enumerate(["PENDING", "PROCESSING", "DONE", "FAILED"], start=1):
        set_id = make_set(sid, set_no=no, status=status)
        res = client.get(f"/api/sets/{set_id}/status", headers=headers)
        assert res.json()["status"] == status


def test_set_status_failed_has_error_code(client):
    headers = _auth(client)
    set_id = make_set(start(client, headers), status="FAILED", error_code="ANALYSIS_FAILED")
    res = client.get(f"/api/sets/{set_id}/status", headers=headers)
    assert res.json()["error_code"] == "ANALYSIS_FAILED"


def test_set_status_other_users_set(client):
    headers = _auth(client)
    set_id = make_set(start(client, headers))
    other = _auth_other(client)
    assert client.get(f"/api/sets/{set_id}/status", headers=other).status_code == 404


def test_set_status_not_found(client):
    headers = _auth(client)
    assert client.get("/api/sets/9999/status", headers=headers).status_code == 404


def test_set_status_without_token(client):
    assert client.get("/api/sets/1/status").status_code == 401


# ---------- 세션 상세 안의 세트 요약 ----------


def test_session_detail_set_summary_has_recommendation_but_no_json(client):
    headers = _auth(client)
    sid = start(client, headers)
    make_set(sid)
    sets = client.get(f"/api/sessions/{sid}", headers=headers).json()["sets"]
    assert sets[0]["rest_sec"] == 90
    assert sets[0]["next_target_reps"] == 9
    assert sets[0]["change_score"] == 38.5
    assert "analysis" not in sets[0] and "result" not in sets[0]  # 무거운 JSON 은 세트 상세에서만
