"""세트 영상 업로드 API 테스트 (POST /api/sessions/{id}/sets).

TestClient 는 응답을 돌려주기 전에 백그라운드 작업(분석)까지 끝내 준다.
그래서 업로드 직후에 GET 으로 조회하면 이미 DONE(또는 FAILED) 상태다.
"""

import os
import time
from datetime import datetime, timedelta, timezone

import pytest

from app.core.config import settings
from app.core.database import SessionLocal
from app.workouts import service, storage
from app.workouts.models import WorkoutSet
from tests.test_sets import _auth, _auth_other, start


def upload(client, headers, session_id, filename="squat.mp4", content=b"fake-video", **data):
    data = {"target_reps": 10, "rpe": 7, **data}
    return client.post(
        f"/api/sessions/{session_id}/sets",
        headers=headers,
        data=data,
        files={"video": (filename, content, "video/mp4")},
    )


def video_files() -> list[str]:
    """test_uploads 아래에 남아 있는 영상 파일 목록."""
    found = []
    for root, _, files in os.walk(settings.UPLOAD_DIR):
        found += [os.path.join(root, f) for f in files]
    return found


def db_set(set_id: int) -> WorkoutSet:
    with SessionLocal() as db:
        return db.get(WorkoutSet, set_id)


# ---------- 성공 ----------


def test_upload_returns_202_and_analysis_finishes(client):
    headers = _auth(client)
    session_id = start(client, headers)

    res = upload(client, headers, session_id)
    assert res.status_code == 202
    body = res.json()
    assert body["set_no"] == 1
    assert body["status"] == "PENDING"  # 응답 시점에는 아직 분석 전

    detail = client.get(f"/api/sets/{body['id']}", headers=headers).json()
    assert detail["status"] == "DONE"  # 백그라운드 분석이 끝난 뒤
    assert detail["target_reps"] == 10 and detail["rpe"] == 7
    assert detail["rep_count"] == 10
    assert detail["analysis"]["rep_count"] == 10  # 분석기(ml/ 영상 분석) 결과가 그대로 저장된다
    assert "verdict" in detail["result"] and "recommendation" in detail["result"]
    # analyze_set() 결과가 그대로 저장된다 (기준이 없으면 기본 기준)
    report = detail["result"]["personalization_report"]
    assert report["baseline_profile"] == "default_profile"
    assert report["rest_recommendation"]["recommended_rest_sec"] == detail["rest_sec"]
    assert report["performance"]["performance_change_score"] == detail["change_score"]
    assert detail["next_target_reps"] is None  # 개인화 v5 는 다음 세트 목표 횟수를 주지 않는다
    assert detail["analyzed_at"] is not None


def test_upload_saves_video_under_user_and_session_folder(client):
    headers = _auth(client)
    session_id = start(client, headers)
    upload(client, headers, session_id)

    files = video_files()
    assert len(files) == 1
    assert files[0].endswith(".mp4")
    assert "squat" not in os.path.basename(files[0])  # 원본 파일명은 쓰지 않는다


def test_set_no_increases_per_session(client):
    headers = _auth(client)
    session_id = start(client, headers)
    first = upload(client, headers, session_id).json()
    second = upload(client, headers, session_id).json()
    assert (first["set_no"], second["set_no"]) == (1, 2)


def test_upload_appears_in_session_detail(client):
    headers = _auth(client)
    session_id = start(client, headers)
    upload(client, headers, session_id)
    detail = client.get(f"/api/sessions/{session_id}", headers=headers).json()
    assert len(detail["sets"]) == 1
    assert detail["sets"][0]["status"] == "DONE"


# ---------- 영상 삭제 옵션 ----------


def test_keeps_video_when_delete_option_off(client):
    headers = _auth(client)
    session_id = start(client, headers)
    set_id = upload(client, headers, session_id).json()["id"]
    assert len(video_files()) == 1
    assert db_set(set_id).video_path is not None


def test_deletes_video_after_analysis_when_option_on(client):
    headers = _auth(client)
    client.patch("/api/users/me", headers=headers, json={"delete_video_after_analysis": True})
    session_id = start(client, headers)
    set_id = upload(client, headers, session_id).json()["id"]

    assert video_files() == []  # 파일이 지워졌고
    saved = db_set(set_id)
    assert saved.video_path is None  # 경로도 비웠고
    assert saved.status == "DONE" and saved.rep_count == 10  # 수치는 남아 있다


# ---------- 분석 실패 ----------


def test_analysis_failure_marks_failed(client, monkeypatch):
    def boom(video_path):
        raise RuntimeError("분석 터짐")

    monkeypatch.setattr(service, "analyze", boom)
    headers = _auth(client)
    session_id = start(client, headers)

    res = upload(client, headers, session_id)
    assert res.status_code == 202  # 업로드 자체는 성공

    status = client.get(f"/api/sets/{res.json()['id']}/status", headers=headers).json()
    assert status["status"] == "FAILED"
    assert status["error_code"] == "ANALYSIS_FAILED"
    detail = client.get(f"/api/sets/{res.json()['id']}", headers=headers).json()
    assert detail["analysis"] is None and detail["result"] is None


def test_analysis_failure_can_carry_own_error_code(client, monkeypatch):
    class PoseNotVisible(Exception):
        error_code = "POSE_NOT_VISIBLE"

    def boom(video_path):
        raise PoseNotVisible()

    monkeypatch.setattr(service, "analyze", boom)
    headers = _auth(client)
    set_id = upload(client, headers, start(client, headers)).json()["id"]
    assert db_set(set_id).error_code == "POSE_NOT_VISIBLE"


def test_failed_analysis_also_deletes_video_when_option_on(client, monkeypatch):
    def boom(video_path):
        raise RuntimeError("분석 터짐")

    monkeypatch.setattr(service, "analyze", boom)
    headers = _auth(client)
    client.patch("/api/users/me", headers=headers, json={"delete_video_after_analysis": True})
    set_id = upload(client, headers, start(client, headers)).json()["id"]

    assert db_set(set_id).status == "FAILED"
    assert video_files() == []


# ---------- 실패: 영상/입력값 ----------


@pytest.mark.parametrize("filename", ["squat.txt", "squat.exe", "squat", "squat.mp4.png"])
def test_rejects_unsupported_extension(client, filename):
    headers = _auth(client)
    session_id = start(client, headers)
    res = upload(client, headers, session_id, filename=filename)
    assert res.status_code == 400
    assert res.json()["code"] == "INVALID_VIDEO"
    assert video_files() == []
    # 세트도 만들어지지 않았다
    assert client.get(f"/api/sessions/{session_id}", headers=headers).json()["sets"] == []


def test_accepts_uppercase_extension(client):
    headers = _auth(client)
    res = upload(client, headers, start(client, headers), filename="SQUAT.MOV")
    assert res.status_code == 202


def test_rejects_too_large_video_and_cleans_up(client, monkeypatch):
    monkeypatch.setattr(settings, "MAX_UPLOAD_MB", 0)  # 상한을 0 으로 → 아무 영상이나 초과
    headers = _auth(client)
    session_id = start(client, headers)
    res = upload(client, headers, session_id)
    assert res.status_code == 413
    assert res.json()["code"] == "VIDEO_TOO_LARGE"
    assert video_files() == []  # 쓰다 만 파일이 남지 않는다
    assert client.get(f"/api/sessions/{session_id}", headers=headers).json()["sets"] == []


@pytest.mark.parametrize(
    "data",
    [
        {"target_reps": 0},
        {"target_reps": 101},
        {"rpe": 0},
        {"rpe": 11},
        {"target_reps": "abc"},
    ],
)
def test_rejects_invalid_numbers(client, data):
    headers = _auth(client)
    res = upload(client, headers, start(client, headers), **data)
    assert res.status_code == 400
    assert res.json()["code"] == "VALIDATION_ERROR"


def test_rejects_missing_video(client):
    headers = _auth(client)
    session_id = start(client, headers)
    res = client.post(
        f"/api/sessions/{session_id}/sets", headers=headers, data={"target_reps": 10, "rpe": 7}
    )
    assert res.status_code == 400
    assert res.json()["code"] == "VALIDATION_ERROR"


# ---------- 실패: 세션/권한 ----------


def test_upload_requires_login(client):
    headers = _auth(client)
    session_id = start(client, headers)
    res = upload(client, {}, session_id)
    assert res.status_code == 401
    assert res.json()["code"] == "UNAUTHORIZED"


def test_upload_to_nonexistent_session_is_404(client):
    headers = _auth(client)
    res = upload(client, headers, 9999)
    assert res.status_code == 404
    assert res.json()["code"] == "NOT_FOUND"


def test_upload_to_other_users_session_is_404(client):
    mine = _auth(client)
    session_id = start(client, mine)
    other = _auth_other(client)
    res = upload(client, other, session_id)
    assert res.status_code == 404  # 남의 세션도 "없음"과 똑같이
    assert video_files() == []


def test_upload_to_ended_session_is_409(client):
    headers = _auth(client)
    session_id = start(client, headers)
    client.patch(f"/api/sessions/{session_id}/end", headers=headers)
    res = upload(client, headers, session_id)
    assert res.status_code == 409
    assert res.json()["code"] == "SESSION_ALREADY_ENDED"
    assert video_files() == []



def test_분석기는_영상_분석_함수를_그대로_부른다(monkeypatch):
    import sys
    import types

    from app.analysis import analyzer

    calls = []
    fake_module = types.ModuleType("ml.video_analyzer")
    fake_module.analyze = lambda path: calls.append(path) or {"rep_count": 0, "reps": []}
    monkeypatch.setitem(sys.modules, "ml.video_analyzer", fake_module)

    assert analyzer.analyze("/data/a.mp4") == {"rep_count": 0, "reps": []}
    assert calls == ["/data/a.mp4"]


def test_내_기준이_있으면_그_기준을_개인화_함수에_넘긴다(client):
    headers = _auth(client)
    session_id = start(client, headers)
    first = upload(client, headers, session_id).json()["id"]  # 이 세트를 기준으로 삼는다
    assert client.post("/api/baseline", json={"set_id": first}, headers=headers).status_code == 200

    second = upload(client, headers, session_id).json()["id"]
    report = client.get(f"/api/sets/{second}", headers=headers).json()["result"][
        "personalization_report"
    ]
    assert report["baseline_profile"] == "user_profile"
    assert report["baseline"]["baseline_reps"] == 10  # 첫 세트 10렙으로 만든 기준


# ---------- 남은 휴식 시간 ----------


def uploaded_seconds_ago(set_id: int, seconds: int) -> int:
    """업로드 시각을 seconds 초 전으로 옮기고, 그 세트의 추천 휴식(초)을 돌려준다."""
    with SessionLocal() as db:
        workout_set = db.get(WorkoutSet, set_id)
        workout_set.created_at = datetime.now(timezone.utc) - timedelta(seconds=seconds)
        db.commit()
        return workout_set.rest_sec


def test_남은_휴식은_추천_휴식에서_업로드_후_지난_시간을_뺀다(client):
    headers = _auth(client)
    set_id = upload(client, headers, start(client, headers)).json()["id"]

    rest_sec = uploaded_seconds_ago(set_id, 30)  # 분석 등으로 30초가 지났다고 치면
    detail = client.get(f"/api/sets/{set_id}", headers=headers).json()

    assert abs(detail["rest_remaining_sec"] - (rest_sec - 30)) <= 1


def test_휴식_시간이_이미_지났으면_남은_휴식은_0(client):
    headers = _auth(client)
    set_id = upload(client, headers, start(client, headers)).json()["id"]

    uploaded_seconds_ago(set_id, db_set(set_id).rest_sec + 30)  # 추천 휴식보다 30초 더 지났다
    detail = client.get(f"/api/sets/{set_id}", headers=headers).json()

    assert detail["rest_remaining_sec"] == 0


def test_휴식은_업로드가_끝난_때가_아니라_요청이_들어온_때부터_센다(client, monkeypatch):
    headers = _auth(client)
    session_id = start(client, headers)

    real_save = storage.save_video

    def slow_save(*args, **kwargs):  # 요청이 들어온 뒤 영상 저장까지 1초 걸린다고 치면
        time.sleep(1)
        return real_save(*args, **kwargs)

    monkeypatch.setattr(storage, "save_video", slow_save)

    before = datetime.now(timezone.utc)
    set_id = upload(client, headers, session_id).json()["id"]

    created_at = db_set(set_id).created_at.replace(tzinfo=timezone.utc)
    assert (created_at - before).total_seconds() < 0.5  # 저장이 끝난 시각(1초 뒤)이 아니다


def test_업로드부터_지난_시간을_개인화_함수에_넘긴다(client, monkeypatch):
    headers = _auth(client)
    session_id = start(client, headers)

    real_save = storage.save_video

    def slow_save(*args, **kwargs):  # 업로드·저장에 1초 걸렸다고 치면
        time.sleep(1)
        return real_save(*args, **kwargs)

    monkeypatch.setattr(storage, "save_video", slow_save)
    set_id = upload(client, headers, session_id).json()["id"]

    timing = db_set(set_id).result["personalization_report"]["rest_timing"]
    assert timing["elapsed_before_analysis_sec"] >= 1  # 업로드 시작부터 센 시간
    assert timing["elapsed_basis"] == "caller_elapsed_plus_analyze_set_runtime"


# ---------- 깊이 목표 / 깊이 보정 예시 ----------


def record_depth_goal(monkeypatch) -> dict:
    """깊이 보정 함수(분석 쪽)를 가짜로 바꾸고, 넘겨받은 목표를 기록한다."""
    received = {}

    def fake_depth_comparison(analysis):
        received["parallel_goal"] = analysis.get("parallel_goal")
        received["depth_goal_deg"] = analysis.get("depth_goal_deg")
        return {"status": "unavailable", "reason": "no_feasible_correction"}

    monkeypatch.setattr(service, "depth_comparison", fake_depth_comparison)
    return received


def test_깊이_목표를_안_보내면_허벅지_수평을_목표로_넘긴다(client, monkeypatch):
    received = record_depth_goal(monkeypatch)
    headers = _auth(client)
    session_id = start(client, headers)
    set_id = upload(client, headers, session_id).json()["id"]

    detail = client.get(f"/api/sets/{set_id}", headers=headers).json()
    assert received == {"parallel_goal": True, "depth_goal_deg": None}
    assert detail["analysis"]["parallel_goal"] is True
    # 깊이 보정 함수가 돌려준 값을 그대로 저장한다
    assert detail["analysis"]["depth_correction"]["status"] == "unavailable"


def test_무릎_각도_목표를_보내면_그_값을_넘긴다(client, monkeypatch):
    received = record_depth_goal(monkeypatch)
    headers = _auth(client)
    session_id = start(client, headers)
    set_id = upload(client, headers, session_id, depth_goal_deg=100).json()["id"]

    detail = client.get(f"/api/sets/{set_id}", headers=headers).json()
    assert received == {"parallel_goal": None, "depth_goal_deg": 100}
    assert detail["analysis"]["depth_goal_deg"] == 100


def test_깊이_보정_예시만_실패하면_세트_결과는_남는다(client, monkeypatch):
    def boom(analysis):
        raise RuntimeError("예시 만들기 실패")

    monkeypatch.setattr(service, "depth_comparison", boom)
    headers = _auth(client)
    session_id = start(client, headers)
    set_id = upload(client, headers, session_id).json()["id"]

    detail = client.get(f"/api/sets/{set_id}", headers=headers).json()
    assert detail["status"] == "DONE"
    assert detail["rep_count"] == 10 and detail["rest_sec"] is not None
    assert detail["analysis"]["depth_correction"] == {"status": "unavailable", "reason": "failed"}
