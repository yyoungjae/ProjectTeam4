"""테스트 공통 설정. 테스트는 진짜 app.db 가 아니라 test.db 를 쓴다."""

import os
import shutil

# app 을 import 하기 전에 DB·업로드 폴더를 테스트용으로 바꿔야 한다 (순서 중요!)
os.environ["DATABASE_URL"] = "sqlite:///./test.db"
os.environ["UPLOAD_DIR"] = "./test_uploads"

import pytest
from fastapi.testclient import TestClient

from app.core.database import Base, engine
from app.main import app
from app.workouts import service as workout_service

# 진짜 분석기(ml/ 영상 분석 코드)는 영상과 MediaPipe 모델 파일이 있어야 돌아간다.
# 테스트에서는 영상 분석 결과와 같은 모양의 가짜 결과로 바꿔 끼운다.
FAKE_REPS = [
    {
        "rep_id": i,
        "rep_no": i,
        "min_knee_angle": 40.0,
        "max_torso_angle": 40.0,
        "range_of_motion": 110.0,
        "duration_sec": 2.2,
        "descent_duration_sec": 1.0,
        "ascent_duration_sec": 1.2,
        "mean_torso_angle": 25.0,
        "bottom_torso_angle": 31.0,
        "analyzed_frames": 60,
    }
    for i in range(1, 11)
]


def fake_analyze(video_path: str) -> dict:
    return {"rep_count": len(FAKE_REPS), "reps": [dict(r) for r in FAKE_REPS]}


@pytest.fixture(autouse=True)
def use_fake_analyzer(monkeypatch):
    monkeypatch.setattr(workout_service, "analyze", fake_analyze)


@pytest.fixture
def client():
    Base.metadata.drop_all(bind=engine)  # 테스트마다 DB 를 깨끗하게 비우고 시작
    shutil.rmtree("./test_uploads", ignore_errors=True)  # 업로드된 영상도 비움
    with TestClient(app) as c:           # 서버 시작 시 create_all 이 테이블을 다시 만듦
        yield c
