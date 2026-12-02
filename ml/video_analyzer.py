# 백엔드 호출

"""Analyze a single uploaded squat video for the backend."""

import math
import tempfile
from numbers import Integral
from pathlib import Path

from .src.angle_analysis import calculate_knee_angles
from .src.combined_features import merge_rep_features
from .src.pose_test import extract_landmarks
from .src.rep_features import calculate_rep_features
from .src.rep_torso_features import calculate_rep_torso_features
from .src.squat_detection import analyze_file
from .src.torso_analysis import calculate_torso_frames


_VIDEO_EXTENSIONS = {".mp4", ".mov", ".webm", ".mkv"}
_REP_FIELDS = (
    "rep_id",
    "min_knee_angle",
    "max_torso_angle",
    "range_of_motion",
    "duration_sec",
    "descent_duration_sec",
    "ascent_duration_sec",
    "mean_torso_angle",
    "bottom_torso_angle",
    "analyzed_frames",
)


class VideoAnalysisError(RuntimeError):
    def __init__(self, error_code: str, message: str):
        super().__init__(message)
        self.error_code = error_code


def _json_number(value):
    if value is None:
        return None
    if isinstance(value, Integral):
        return int(value)
    number = float(value)
    return number if math.isfinite(number) else None


def analyze(video_path: str) -> dict:
    """Return completed reps from one video using the default detection mode."""
    source = Path(video_path).resolve(strict=True)
    if not source.is_file() or source.suffix.lower() not in _VIDEO_EXTENSIONS:
        raise ValueError("입력은 mp4, mov, webm, mkv 영상 파일이어야 합니다.")

    with tempfile.TemporaryDirectory(prefix="squat-analysis-") as temp_dir:
        workspace = Path(temp_dir)
        landmarks_path = workspace / "landmarks.csv"
        knees_path = workspace / "knee_angles.csv"

        _, detected_frames = extract_landmarks(source, landmarks_path)
        if detected_frames == 0:
            raise VideoAnalysisError("PERSON_NOT_DETECTED", "영상에서 사람을 감지하지 못했습니다.")

        knee_frames, _, _ = calculate_knee_angles(landmarks_path)
        knee_frames.to_csv(knees_path, index=False)
        detection, attempts, _ = analyze_file(knees_path)
        knee_reps = calculate_rep_features(detection, attempts)
        if knee_reps.empty:
            raise VideoAnalysisError("NO_REPS_DETECTED", "완료된 스쿼트 반복이 없습니다.")

        torso_frames, _ = calculate_torso_frames(landmarks_path)
        torso_reps = calculate_rep_torso_features(detection, torso_frames, attempts)
        combined = merge_rep_features(knee_reps, torso_reps)

        reps = []
        for row in combined.loc[:, list(_REP_FIELDS)].to_dict(orient="records"):
            rep = {key: _json_number(value) for key, value in row.items()}
            # The backend's existing judge reads rep_no.
            rep["rep_no"] = rep["rep_id"]
            reps.append(rep)

        return {"rep_count": len(reps), "reps": reps}
