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
TORSO_PATH = RESULTS_DIR / f"{VIDEO_NAME}_torso_angles.csv"
SUMMARY_PATH = RESULTS_DIR / f"{RESULT_PREFIX}_squat_summary.csv"
OUTPUT_PATH = RESULTS_DIR / f"{RESULT_PREFIX}_rep_torso_features.csv"


OUTPUT_COLUMNS = [
    "rep_id", "mean_torso_angle", "max_torso_angle", "min_torso_angle",
    "bottom_frame", "bottom_torso_angle", "analyzed_frames",
    "torso_tilt_plane", "mean_signed_torso_angle", "mean_forward_torso_angle",
    "total_rep_frames", "valid_torso_frames", "torso_valid_ratio",
]


def _rounded(value, digits=2):
    return round(float(value), digits) if pd.notna(value) else np.nan


def extract_torso_features():
    for path in (DETECTION_PATH, TORSO_PATH, SUMMARY_PATH):
        if not path.exists():
            raise FileNotFoundError(f"필요한 파일을 찾을 수 없습니다: {path}")

    detection_df = pd.read_csv(DETECTION_PATH)
    torso_df = pd.read_csv(TORSO_PATH)
    summary_df = pd.read_csv(SUMMARY_PATH)
    required_detection = {"frame", "rep_id"}
    required_torso = {"frame", "torso_angle"}
    required_summary = {"rep_id", "bottom_frame"}
    missing = required_detection - set(detection_df.columns)
    missing |= required_torso - set(torso_df.columns)
    missing |= required_summary - set(summary_df.columns)
    if missing:
        raise ValueError(f"필요한 컬럼이 없습니다: {sorted(missing)}")

    optional = ["torso_tilt_plane", "signed_torso_angle", "forward_torso_angle"]
    torso_by_frame = torso_df.drop_duplicates("frame", keep="last").reindex(
        columns=["frame", "torso_angle", *optional]
    )
    merged_df = pd.merge(
        detection_df,
        torso_by_frame,
        on="frame",
        how="left",
        validate="many_to_one",
    )
    features = []
    for _, rep in summary_df.sort_values("rep_id").iterrows():
        rep_id = int(rep["rep_id"])
        rep_frames = merged_df[merged_df["rep_id"] == rep_id].copy()
        if "rep_completed" in rep_frames.columns:
            rep_frames = rep_frames[rep_frames["rep_completed"] == True]
        if rep_frames.empty:
            continue

        torso_angles = pd.to_numeric(
            rep_frames["torso_angle"], errors="coerce"
        ).dropna()
        bottom_frame = int(rep["bottom_frame"])
        bottom_values = pd.to_numeric(
            torso_by_frame.loc[
                torso_by_frame["frame"] == bottom_frame, "torso_angle"
            ],
            errors="coerce",
        ).dropna()
        bottom_angle = bottom_values.iloc[-1] if not bottom_values.empty else np.nan
        planes = rep_frames["torso_tilt_plane"].dropna().unique()

        features.append({
            "rep_id": rep_id,
            "mean_torso_angle": _rounded(torso_angles.mean()),
            "max_torso_angle": _rounded(torso_angles.max()),
            "min_torso_angle": _rounded(torso_angles.min()),
            "bottom_frame": bottom_frame,
            "bottom_torso_angle": _rounded(bottom_angle),
            "torso_tilt_plane": planes[0] if len(planes) == 1 else "unknown",
            "mean_signed_torso_angle": _rounded(pd.to_numeric(rep_frames["signed_torso_angle"], errors="coerce").mean()),
            "mean_forward_torso_angle": _rounded(pd.to_numeric(rep_frames["forward_torso_angle"], errors="coerce").mean()),
            "analyzed_frames": len(torso_angles),
            "total_rep_frames": len(rep_frames),
            "valid_torso_frames": len(torso_angles),
            "torso_valid_ratio": _rounded(len(torso_angles) / len(rep_frames)),
        })

    result_df = pd.DataFrame(features, columns=OUTPUT_COLUMNS)
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    result_df.to_csv(OUTPUT_PATH, index=False, encoding="utf-8-sig")

    print("\n반복별 상체 기울기 특징 추출 완료!")
    print(f"분석 영상: {VIDEO_NAME}")
    print(f"추출된 반복 횟수: {len(result_df)}회")
    print(f"결과 파일 위치: {OUTPUT_PATH}")
    return result_df


if __name__ == "__main__":
    extract_torso_features()