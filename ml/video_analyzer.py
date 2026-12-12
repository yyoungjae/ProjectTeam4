# 백엔드 호출

"""Analyze a single uploaded squat video for the backend."""

import math
import tempfile
from numbers import Integral
from pathlib import Path

import pandas as pd

from .src.angle_analysis import calculate_knee_angles
from .src.combined_features import merge_rep_features
from .src.pose_test import extract_landmarks
from .src.rep_features import calculate_rep_features
from .src.rep_torso_features import calculate_rep_torso_features
from .src.squat_detection import analyze_file
from .src.torso_analysis import calculate_torso_frames
from .src.basic_posture import evaluate_depth, measure_side_frames, measure_side_rep
from .src.squat_candidate import squat_completion_frame
from .src.bottom_skeleton import extract_bottom_skeletons
from .src.capture_guide import extract_capture_guide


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
    "valid_knee_frames",
    "knee_valid_ratio",
    "valid_torso_frames",
    "torso_valid_ratio",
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

        knee_frames, side, _ = calculate_knee_angles(landmarks_path)
        knee_frames.to_csv(knees_path, index=False)
        detection, attempts, _ = analyze_file(knees_path)
        landmarks = pd.read_csv(landmarks_path)
        side_frames = measure_side_frames(landmarks, side)
        knees = detection.set_index("frame")["smoothed_angle"].to_dict()
        timestamps = detection.set_index("frame")["timestamp_ms"].to_dict()
        accepted_ids = []
        assessment_frames = detection.copy()
        for index, row in attempts.iterrows():
            if row["outcome"] not in {"COMPLETED", "SHALLOW"}:
                continue
            completion = squat_completion_frame(row, side_frames, knees)
            if completion is None:
                continue
            rep_id = row["rep_id"]
            accepted_ids.append(rep_id)
            if completion < row["end_frame"]:
                end_ms = timestamps[completion]
                attempts.loc[index, ["end_frame", "end_time_ms", "duration_ms", "right_peak_angle"]] = (
                    completion, end_ms, end_ms - row["start_time_ms"], knees[completion]
                )
                trailing = (assessment_frames["rep_id"] == rep_id) & (assessment_frames["frame"] > completion)
                assessment_frames.loc[trailing, "rep_id"] = float("nan")
        attempts = attempts[attempts["rep_id"].isin(accepted_ids)]
        assessment_frames["rep_completed"] = assessment_frames["attempt_outcome"].isin(
            ["COMPLETED", "SHALLOW"]
        )
        knee_reps = calculate_rep_features(assessment_frames, attempts)
        assessments = [evaluate_depth(row) for row in knee_reps.to_dict("records")]
        if knee_reps.empty:
            raise VideoAnalysisError("NO_REPS_DETECTED", "측면 영상에서 완료된 스쿼트 반복을 확인하지 못했습니다.")

        attempts_by_id = attempts.set_index("rep_id").to_dict("index")
        skeletons = extract_bottom_skeletons(attempts, landmarks, side)
        for assessment in assessments:
            assessment['bottom_skeleton'] = skeletons[assessment['rep_id']]
            assessment["side_view"] = measure_side_rep(
                attempts_by_id[assessment["rep_id"]], side_frames, knees, timestamps
            )

        torso_frames, _ = calculate_torso_frames(landmarks_path)
        torso_reps = calculate_rep_torso_features(assessment_frames, torso_frames, attempts)
        combined = merge_rep_features(knee_reps, torso_reps)

        display_ids = {candidate_id: number for number, candidate_id in enumerate(accepted_ids, 1)}
        for assessment in assessments:
            assessment["rep_id"] = display_ids[assessment["rep_id"]]
            assessment["bottom_skeleton"]["rep_id"] = assessment["rep_id"]

        reps = []
        for row in combined.loc[:, list(_REP_FIELDS)].to_dict(orient="records"):
            rep = {key: _json_number(value) for key, value in row.items()}
            rep["rep_id"] = display_ids[rep["rep_id"]]
            # The backend's existing judge reads rep_no.
            rep["rep_no"] = rep["rep_id"]
            reps.append(rep)

        result = {"rep_count": len(reps), "reps": reps, "basic_posture": assessments}
        guide = extract_capture_guide(attempts, landmarks, side, knees)
        if guide is not None:
            result["capture_guide"] = guide
        return result
