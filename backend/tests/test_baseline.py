"""개인 기준 동작 API 테스트 (GET/POST /api/baseline)."""

from app.baseline.models import Baseline
from app.core.database import SessionLocal
from tests.test_sets import _auth, _auth_other, make_set, start


def test_기준이_없으면_200_null(client):
    headers = _auth(client)
    res = client.get("/api/baseline", headers=headers)
    assert res.status_code == 200
    assert res.json() is None


def test_로그인_없이_접근하면_401(client):
    assert client.get("/api/baseline").status_code == 401
    assert client.post("/api/baseline", json={"source": "preset"}).status_code == 401


def test_기본_기준_저장(client):
    headers = _auth(client)
    res = client.post("/api/baseline", json={"source": "preset"}, headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert body["source"] == "preset"
    assert body["set_id"] is None
    # 기본 기준은 논문 기반 깊이 범위만 있고 개인 중앙값이 없어서 표시용 값이 비어 있다
    assert body["values"] == {}
    assert client.get("/api/baseline", headers=headers).json()["source"] == "preset"


def test_내_세트로_기준_만들기(client):
    headers = _auth(client)
    session_id = start(client, headers)
    set_id = make_set(session_id)
    res = client.post("/api/baseline", json={"set_id": set_id}, headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert body["source"] == "video"
    assert body["set_id"] == set_id
    # 임시 분석기 값: 올라오는 시간 1.2초, 한 렙 2.2초, 바닥 상체 31도 (build_baseline 중앙값)
    assert body["values"]["ascent_duration_sec"] == 1.2
    assert body["values"]["duration_sec"] == 2.2
    assert body["values"]["bottom_torso_angle"] == 31.0


def test_분석이_안_끝난_세트는_기준으로_못_쓴다(client):
    headers = _auth(client)
    session_id = start(client, headers)
    set_id = make_set(session_id, status="PROCESSING")
    res = client.post("/api/baseline", json={"set_id": set_id}, headers=headers)
    assert res.status_code == 400
    assert res.json()["code"] == "BASELINE_SET_REQUIRED"


def test_남의_세트나_없는_세트는_404(client):
    other = _auth_other(client)
    other_set = make_set(start(client, other))
    headers = _auth(client)
    for set_id in (other_set, 9999):
        res = client.post("/api/baseline", json={"set_id": set_id}, headers=headers)
        assert res.status_code == 404


def test_source_와_set_id_는_하나만(client):
    headers = _auth(client)
    for body in ({}, {"source": "preset", "set_id": 1}, {"source": "other"}):
        res = client.post("/api/baseline", json=body, headers=headers)
        assert res.status_code == 400
        assert res.json()["code"] == "VALIDATION_ERROR"


def test_다시_만들면_덮어쓴다(client):
    headers = _auth(client)
    client.post("/api/baseline", json={"source": "preset"}, headers=headers)
    set_id = make_set(start(client, headers))
    client.post("/api/baseline", json={"set_id": set_id}, headers=headers)
    assert client.get("/api/baseline", headers=headers).json()["source"] == "video"
    with SessionLocal() as db:
        assert db.query(Baseline).count() == 1


def test_다른_사람의_기준은_안_보인다(client):
    other = _auth_other(client)
    client.post("/api/baseline", json={"source": "preset"}, headers=other)
    headers = _auth(client)
    assert client.get("/api/baseline", headers=headers).json() is None


def test_회원_탈퇴하면_기준도_지워진다(client):
    headers = _auth(client)
    client.post("/api/baseline", json={"source": "preset"}, headers=headers)
    assert client.delete("/api/users/me", headers=headers).status_code == 204
    with SessionLocal() as db:
        assert db.query(Baseline).count() == 0
