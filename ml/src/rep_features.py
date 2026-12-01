import sys
from pathlib import Path

import numpy as np
import pandas as pd


BASE_DIR = Path(__file__).resolve().parent.parent.parent
RESULTS_DIR = BASE_DIR / "results"
VIDEO_NAME = sys.argv[1] if len(sys.argv) > 1 else "squat_test"
RESULT_PREFIX = VIDEO_NAME
if "--calibration" in sys.argv[2:]:
    RESULT_PREFIX += "_calibration"
elif "--personalized" in sys.argv[2:]:
    RESULT_PREFIX += "_personalized"

DETECTION_PATH = RESULTS_DIR / f"{RESULT_PREFIX}_squat_detection.csv"
SUMMARY_PATH = RESULTS_DIR / f"{RESULT_PREFIX}_squat_summary.csv"
OUTPUT_PATH = RESULTS_DIR / f"{RESULT_PREFIX}_rep_features.csv"


OUTPUT_COLUMNS = [
    "rep_id", "start_angle", "start_angle_source", "min_knee_angle", "range_of_motion",
    "duration_sec", "descent_duration_sec", "ascent_duration_sec",
    "descent_frames", "ascent_frames", "total_rep_frames",
    "valid_knee_frames", "knee_valid_ratio",
]


def _rounded(value, digits=2):
    return round(float(value), digits) if pd.notna(value) else np.nan


def extract_rep_features():
    for path in (DETECTION_PATH, SUMMARY_PATH):
        if not path.exists():
            raise FileNotFoundError(f"필요한 파일을 찾을 수 없습니다: {path}")

    detection_df = pd.read_csv(DETECTION_PATH)
    summary_df = pd.read_csv(SUMMARY_PATH)
    required_detection = {"rep_id", "timestamp_ms", "smoothed_angle", "phase"}
    required_summary = {"rep_id", "min_knee_angle", "duration_ms"}
    missing = required_detection - set(detection_df.columns)
    missing |= required_summary - set(summary_df.columns)
    if missing:
        raise ValueError(f"필요한 컬럼이 없습니다: {sorted(missing)}")

    features = []
    for _, rep in summary_df.sort_values("rep_id").iterrows():
        rep_id = int(rep["rep_id"])
        rep_frames = detection_df[detection_df["rep_id"] == rep_id].copy()
        if "rep_completed" in rep_frames.columns:
            rep_frames = rep_frames[rep_frames["rep_completed"] == True]
        if rep_frames.empty:
            continue

        raw_column = "selected_knee_angle" if "selected_knee_angle" in rep_frames else "smoothed_angle"
        angles = pd.to_numeric(rep_frames[raw_column], errors="coerce")
        valid_angles = angles.replace([np.inf, -np.inf], np.nan).dropna()
        # 동작 진입 직전의 하강 프레임을 피하고, 더 앞쪽 안정 구간을 사용한다.
        start_time = rep.get("start_time_ms")
        preceding = detection_df.loc[
            (detection_df["frame"] < rep["start_frame"])
            & (detection_df["timestamp_ms"] <= start_time - 100)
            & (detection_df["timestamp_ms"] >= start_time - 1200)
            & (detection_df["phase"] == "STANDING"), raw_column
        ] if "frame" in detection_df and "start_frame" in rep and pd.notna(start_time) else pd.Series(dtype=float)
        preceding = pd.to_numeric(preceding, errors="coerce").replace([np.inf, -np.inf], np.nan).dropna()
        peak_angle = rep.get("left_peak_angle")
        if pd.notna(peak_angle):
            start_angle = peak_angle
            start_angle_source = "attempt_peak"
        elif len(preceding) >= 3:
            start_angle = preceding.median()
            start_angle_source = "pre_standing"
        else:
            # 짧은 선행 구간은 영상의 상위 각도 안정값으로 대체한다.
            all_angles = pd.to_numeric(detection_df[raw_column], errors="coerce")
            start_angle = all_angles.quantile(0.8)
            start_angle_source = "video_quantile"
        min_angle = pd.to_numeric(
            pd.Series([rep["min_knee_angle"]]), errors="coerce"
        ).iloc[0]
        duration_ms = pd.to_numeric(
            pd.Series([rep["duration_ms"]]), errors="coerce"
        ).iloc[0]
        descent = rep_frames[rep_frames["phase"] == "DESCENT"]
        ascent = rep_frames[rep_frames["phase"] == "ASCENT"]

        def phase_duration(phase_frames):
            if len(phase_frames) < 2:
                return 0.0
            timestamps = pd.to_numeric(
                phase_frames["timestamp_ms"], errors="coerce"
            ).dropna()
            return (timestamps.max() - timestamps.min()) / 1000 if len(timestamps) else 0.0

        features.append({
            "rep_id": rep_id,
            "start_angle": _rounded(start_angle),
            "start_angle_source": start_angle_source,
            "min_knee_angle": _rounded(min_angle),
            "range_of_motion": _rounded(start_angle - min_angle),
            "duration_sec": _rounded(duration_ms / 1000),
            "descent_duration_sec": _rounded(phase_duration(descent)),
            "ascent_duration_sec": _rounded(phase_duration(ascent)),
            "descent_frames": len(descent),
            "ascent_frames": len(ascent),
            "total_rep_frames": len(rep_frames),
            "valid_knee_frames": len(valid_angles),
            "knee_valid_ratio": _rounded(len(valid_angles) / len(rep_frames)),
        })

    result_df = pd.DataFrame(features, columns=OUTPUT_COLUMNS)
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    result_df.to_csv(OUTPUT_PATH, index=False, encoding="utf-8-sig")

    print("\n반복별 무릎 특징 추출 완료!")
    print(f"분석 영상: {VIDEO_NAME}")
    print(f"추출된 반복 횟수: {len(result_df)}회")
    print(f"결과 파일 위치: {OUTPUT_PATH}")
    return result_df


if __name__ == "__main__":
    extract_rep_features()
