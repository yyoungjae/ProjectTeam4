"""세션 목록/상세의 집계값 테스트 (세트 수, 총 횟수, 평균 변화 점수, 운동 시간).

집계는 분석이 끝난(DONE) 세트만 센다.
"""

from tests.test_sets import _auth, make_set, start


def test_summary_counts_only_done_sets(client):
    headers = _auth(client)
    session_id = start(client, headers)
    make_set(session_id, set_no=1, rep_count=15, change_score=10.0)
    make_set(session_id, set_no=2, rep_count=12, change_score=30.0)
    make_set(session_id, set_no=3, status="FAILED")
    make_set(session_id, set_no=4, status="PROCESSING")

    body = client.get(f"/api/sessions/{session_id}", headers=headers).json()
    assert body["set_count"] == 2  # 실패/분석 중 세트는 제외
    assert body["total_reps"] == 27
    assert body["avg_change_score"] == 20.0
    assert len(body["sets"]) == 4  # 세트 목록 자체에는 다 나온다


def test_summary_is_empty_without_done_sets(client):
    headers = _auth(client)
    session_id = start(client, headers)
    body = client.get(f"/api/sessions/{session_id}", headers=headers).json()
    assert body["set_count"] == 0
    assert body["total_reps"] == 0
    assert body["avg_change_score"] is None


def test_duration_is_null_while_in_progress_and_set_after_end(client):
    headers = _auth(client)
    session_id = start(client, headers)
    assert client.get(f"/api/sessions/{session_id}", headers=headers).json()["duration_sec"] is None

    client.patch(f"/api/sessions/{session_id}/end", headers=headers)
    duration = client.get(f"/api/sessions/{session_id}", headers=headers).json()["duration_sec"]
    assert isinstance(duration, int) and duration >= 0


def test_list_includes_summary_per_session(client):
    headers = _auth(client)
    first = start(client, headers)
    make_set(first, set_no=1, rep_count=10, change_score=5.0)
    client.patch(f"/api/sessions/{first}/end", headers=headers)
    second = start(client, headers)

    items = client.get("/api/sessions", headers=headers).json()
    by_id = {item["id"]: item for item in items}
    assert by_id[first]["set_count"] == 1
    assert by_id[first]["total_reps"] == 10
    assert by_id[first]["avg_change_score"] == 5.0
    assert by_id[first]["duration_sec"] is not None
    assert by_id[second]["set_count"] == 0
    assert by_id[second]["duration_sec"] is None


def test_start_and_end_responses_stay_simple(client):
    headers = _auth(client)
    body = client.post("/api/sessions", headers=headers).json()
    assert set(body) == {"id", "start_time", "end_time"}  # 집계는 목록/상세에만
