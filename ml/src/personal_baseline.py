import json
import tempfile
from argparse import ArgumentParser
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

try:
    from .threshold_manager import PROFILE_VERSION
except ImportError:
    from threshold_manager import PROFILE_VERSION


BASE_DIR = Path(__file__).resolve().parent.parent.parent
RESULTS_DIR = BASE_DIR / "results"

MIN_VALID_REPS = 5
MAX_SELECTED_REPS = 8
VISIBILITY_THRESHOLD = 0.5
MIN_KNEE_VALID_RATIO = 0.7
MIN_TORSO_VALID_RATIO = 0.7


KNEE_METRICS = ("min_knee_angle", "range_of_motion")
TORSO_METRICS = ("mean_torso_angle", "max_torso_angle")
STABLE_DURATION_MS = 160
STABLE_SPREAD_DEG = 4


def _validate_user_id(user_id):
    if not isinstance(user_id, str) or not user_id or not user_id.replace("_", "").replace("-", "").isalnum():
        raise ValueError("사용자 ID는 영문자, 숫자, 밑줄, 하이픈만 사용할 수 있습니다.")


def _round(value, digits=2):
    return round(float(value), digits) if pd.notna(value) else None


def load_calibration_data(video_name, results_dir=RESULTS_DIR):
    """Read the local CLI's calibration artifacts."""
    results_dir = Path(results_dir)
    if not isinstance(video_name, str) or not video_name or video_name in {".", ".."} or any(
        char in video_name for char in ("/", "\\", ":")
    ):
        raise ValueError("영상 이름에는 경로를 넣을 수 없습니다.")
    knee_csv = results_dir / f"{video_name}_knee_angles.csv"
    torso_csv = results_dir / f"{video_name}_torso_angles.csv"
    prefix = f"{video_name}_calibration"
    detection_csv = results_dir / f"{prefix}_squat_detection.csv"
    summary_csv = results_dir / f"{prefix}_squat_summary.csv"
    knee_features_csv = results_dir / f"{prefix}_rep_features.csv"
    torso_features_csv = results_dir / f"{prefix}_rep_torso_features.csv"
    combined_csv = results_dir / f"{prefix}_combined_features.csv"
    knee_feature_path = knee_features_csv if knee_features_csv.exists() else combined_csv
    for file_path in (knee_csv, detection_csv, knee_feature_path):
        if not file_path.exists():
            raise FileNotFoundError(f"필요한 분석 파일이 없습니다: {file_path}")

    knee_df = pd.read_csv(knee_csv)
    try:
        torso_df = pd.read_csv(torso_csv) if torso_csv.exists() else None
    except pd.errors.EmptyDataError:
        torso_df = None
    if torso_df is not None and not {"frame", "torso_angle", "torso_confidence"}.issubset(torso_df):
        torso_df = None
    detection_df = pd.read_csv(detection_csv)
    features_df = pd.read_csv(knee_feature_path)
    if knee_feature_path == knee_features_csv and torso_features_csv.exists():
        try:
            torso_features = pd.read_csv(torso_features_csv)
        except pd.errors.EmptyDataError:
            torso_features = pd.DataFrame()
        optional = [name for name in (*TORSO_METRICS, "torso_valid_ratio") if name in torso_features]
        if optional and "rep_id" in torso_features and torso_features["rep_id"].is_unique:
            features_df = features_df.merge(
                torso_features[["rep_id", *optional]], on="rep_id", how="left",
                validate="one_to_one",
            )
    return {
        "knee": knee_df, "torso": torso_df, "detection": detection_df,
        "features": features_df,
        "summary": pd.read_csv(summary_csv) if summary_csv.exists() else None,
    }


def calculate_standing_baseline(knee_df, torso_df, detection_df, summary_df=None):
    first_bottom = detection_df.loc[
        (detection_df["phase"] == "BOTTOM")
        & (detection_df["attempt_outcome"] == "CALIBRATION"), "frame"
    ].min()
    calibration = detection_df.loc[detection_df["attempt_outcome"] == "CALIBRATION"]
    first_start = calibration["frame"].min()
    initial = knee_df.loc[knee_df["frame"] < first_bottom].sort_values("frame").copy()
    initial["angle"] = pd.to_numeric(initial["selected_knee_angle"], errors="coerce")
    initial["time"] = pd.to_numeric(initial["timestamp_ms"], errors="coerce")
    confidence = pd.to_numeric(initial["selected_confidence"], errors="coerce")
    initial = initial.loc[initial["angle"].between(0, 180) & confidence.ge(VISIBILITY_THRESHOLD)
                          & np.isfinite(initial["time"])]
    # The detector can place its start at the beginning of a flat standing peak.
    # Accept nearby frames only while their raw angle remains close to that peak.
    start_row = initial.loc[initial["frame"] == first_start]
    eligible = initial["frame"] <= first_start
    if not start_row.empty:
        start = start_row.iloc[0]
        eligible |= (initial["time"] <= start["time"] + 240) & (
            initial["angle"].sub(start["angle"]).abs() <= STABLE_SPREAD_DEG
        )
    pre_movement = initial.loc[eligible]
    stable = None
    times = pre_movement["time"].to_numpy()
    for left in range(len(pre_movement)):
        right = max(left + 4, int(np.searchsorted(times, times[left] + STABLE_DURATION_MS)))
        if right >= len(pre_movement):
            break
        sample = pre_movement.iloc[left:right + 1]
        if (sample["frame"].diff().iloc[1:].eq(1).all()
                and sample["angle"].max() - sample["angle"].min() <= STABLE_SPREAD_DEG):
            stable = sample  # Prefer the window closest to the first attempt.
    warnings = []
    peak_values = pd.Series(dtype=float)
    if summary_df is not None and {"left_peak_angle", "right_peak_angle", "outcome"}.issubset(summary_df):
        peak_table = summary_df.loc[summary_df["outcome"] == "CALIBRATION",
                                    ["left_peak_angle", "right_peak_angle"]]
        peak_values = pd.to_numeric(pd.Series(peak_table.to_numpy().ravel()), errors="coerce")
        peak_values = peak_values[peak_values.gt(0) & peak_values.le(180)]
    peak_median = peak_values.median() if len(peak_values) >= 2 else None
    if stable is not None:
        standing = stable["angle"].median()
        source = "pre_attempt_stable_window"
        knee_count = len(stable)
        torso = torso_df.loc[torso_df["frame"].isin(stable["frame"])].drop_duplicates("frame")
        torso_values = pd.to_numeric(torso["torso_angle"], errors="coerce")
        torso_confidence = pd.to_numeric(torso["torso_confidence"], errors="coerce")
        torso_values = torso_values[torso_confidence.ge(VISIBILITY_THRESHOLD) & torso_values.between(0, 180)]
        if peak_median is not None and abs(standing - peak_median) >= 8:
            warnings.append("standing_peak_disagreement")
    elif peak_median is not None:
        standing, source, knee_count = peak_median, "attempt_peak_median", 0
        torso_values = pd.Series(dtype=float)
        warnings.append("standing_estimated_from_attempt_peaks")
    else:
        raise ValueError("기립 기준을 찾지 못했습니다. 첫 반복 전에 잠시 안정적으로 선 영상을 사용하세요.")

    return {
        "standing_knee_angle": _round(standing),
        "standing_angle_source": source,
        "standing_peak_observations": len(peak_values),
        "standing_warnings": warnings,
        "standing_torso_angle": _round(torso_values.median()) if len(torso_values) >= 3 else None,
        # 기존 필드를 유지하면서 각 데이터의 유효 프레임 수를 명확히 기록한다.
        "standing_valid_frames": int(knee_count),
        "standing_knee_valid_frames": int(knee_count),
        "standing_torso_valid_frames": int(len(torso_values)),
    }


def _add_quality_scores(features_df):
    """Rank by knee measurements alone."""
    scores = pd.Series(0.0, index=features_df.index)
    values = features_df["min_knee_angle"]
    median = values.median()
    mad = (values - median).abs().median()
    if pd.notna(mad) and mad > 1e-9:
        scores = (values - median).abs() / (1.4826 * mad)
    return scores + (1 - features_df["knee_valid_ratio"].fillna(0))


def _remove_outliers(features_df):
    """MAD 기준 3.5를 넘는 반복을 제외해 극단값이 기준을 왜곡하지 않게 한다."""
    if len(features_df) < 4:
        return features_df.copy(), 0

    outlier = pd.Series(False, index=features_df.index)
    values = features_df["min_knee_angle"]
    median = values.median()
    mad = (values - median).abs().median()
    if pd.notna(mad) and mad > 1e-9:
        outlier = (values - median).abs() / (1.4826 * mad) > 3.5
    filtered = features_df.loc[~outlier].copy()
    return filtered, int(outlier.sum())


def _metric_ranges(selected_features, columns):
    ranges = {}
    for column in columns:
        values = selected_features[column].dropna()
        if values.empty:
            continue
        median = values.median()
        std_dev = values.std(ddof=0)
        tolerance = max(2 * std_dev, 1.0)
        ranges[column] = {
            "median": _round(median),
            "std_dev": _round(std_dev),
            "lower": _round(median - tolerance),
            "upper": _round(median + tolerance),
        }
    return ranges


def _confidence(selected_features):
    if selected_features.empty:
        return {"score": 0, "level": "low"}
    count_score = min(len(selected_features) / MAX_SELECTED_REPS, 1.0)
    coverage_score = float(selected_features["knee_valid_ratio"].fillna(0).mean())
    mean_quality = float(selected_features["selection_quality_score"].mean())
    consistency_score = 1 / (1 + max(mean_quality, 0))
    score = round(100 * (0.45 * count_score + 0.35 * coverage_score + 0.20 * consistency_score))
    level = "high" if score >= 80 else "medium" if score >= 60 else "low"
    return {"score": int(score), "level": level}


def calculate_squat_baseline(features_df, standing_angle=None):
    attempted_reps = int(len(features_df))
    data = features_df.copy()
    for column in (*KNEE_METRICS, *TORSO_METRICS, "duration_sec",
                   "knee_valid_ratio", "torso_valid_ratio"):
        data[column] = pd.to_numeric(data.get(column, np.nan), errors="coerce")
        data[column] = data[column].replace([np.inf, -np.inf], np.nan)
    if "knee_valid_ratio" not in features_df:
        data["knee_valid_ratio"] = 1.0  # Legacy inputs lack coverage information.
    if standing_angle is not None:
        data["range_of_motion"] = standing_angle - data["min_knee_angle"]
    depth = data.get("depth_reliable", pd.Series(index=data.index, dtype=object))
    depth = depth.astype("string").str.strip().str.lower()
    unreliable = depth.isin(["false", "0", "0.0"])
    unknown = ~depth.isin(["false", "0", "0.0", "true", "1", "1.0"])
    valid = data[
        data["min_knee_angle"].gt(0) & data["min_knee_angle"].le(180)
        & data["range_of_motion"].gt(0) & data["range_of_motion"].le(180)
        & data["knee_valid_ratio"].between(MIN_KNEE_VALID_RATIO, 1)
        & ~unreliable
    ].copy()
    quality_valid_reps = int(len(valid))
    filtered, outlier_reps = _remove_outliers(valid)
    valid_reps = int(len(filtered))
    filtered["selection_quality_score"] = _add_quality_scores(filtered)
    selected = filtered.sort_values(
        ["selection_quality_score", "rep_id"], kind="stable"
    ).head(MAX_SELECTED_REPS).copy()

    torso = valid.loc[
        valid["torso_valid_ratio"].between(MIN_TORSO_VALID_RATIO, 1)
        & valid["mean_torso_angle"].between(0, 180)
        & valid["max_torso_angle"].between(0, 180)
        & valid["mean_torso_angle"].le(valid["max_torso_angle"])
    ]
    torso_ready = len(torso) >= MIN_VALID_REPS
    durations = selected.loc[selected["duration_sec"] > 0, ["duration_sec"]]
    ranges = _metric_ranges(selected, KNEE_METRICS)
    if torso_ready:
        ranges.update(_metric_ranges(torso, TORSO_METRICS))
    ranges.update(_metric_ranges(durations, ("duration_sec",)))
    confidence = _confidence(selected)
    baseline = {
        "attempted_reps": attempted_reps,
        "depth_unreliable_reps": int(unreliable.sum()),
        "depth_reliability_unknown_reps": int(unknown.sum()),
        "depth_reference": "observed_calibration_depth",
        "quality_valid_reps": quality_valid_reps,
        "valid_reps": valid_reps,
        "outlier_reps": outlier_reps,
        "selected_reps": int(len(selected)),
        "selected_rep_ids": [int(rep_id) for rep_id in selected["rep_id"]],
        "personal_min_knee_angle": _round(selected["min_knee_angle"].median()),
        "personal_rom": _round(selected["range_of_motion"].median()),
        "torso_baseline_status": "completed" if torso_ready else "insufficient_data",
        "torso_valid_reps": int(len(torso)),
        "personal_mean_torso_angle": _round(torso["mean_torso_angle"].median()) if torso_ready else None,
        "personal_max_torso_angle": _round(torso["max_torso_angle"].median()) if torso_ready else None,
        "personal_duration_sec": _round(durations["duration_sec"].median()) if not durations.empty else None,
        "knee_angle_variation": _round(selected["min_knee_angle"].std(ddof=0)),
        "personal_ranges": ranges,
        "baseline_confidence": confidence,
    }
    return baseline


def build_profile(user_id, capture, measurements, *, video_name=None):
    """Build a JSON-ready profile in memory from one calibration session.

    measurements contains knee, detection and features tables, with optional
    torso and summary tables. Tables may be DataFrames or lists of row dicts.
    A completed profile can be persisted by the caller for the authenticated
    user. An insufficient result is returned without writing anything.
    """
    _validate_user_id(user_id)
    if not isinstance(capture, Mapping) or capture.get("camera_view") != "side":
        raise ValueError("개인 무릎 보정은 측면(side) 영상으로 실행하세요.")
    for key in ("width", "height"):
        size = capture.get(key)
        if isinstance(size, bool) or not isinstance(size, (int, np.integer)) or size < 1:
            raise ValueError("영상의 width와 height는 양의 정수여야 합니다.")
    if not isinstance(measurements, Mapping):
        raise ValueError("보정 측정 데이터가 필요합니다.")
    if video_name is not None and not isinstance(video_name, str):
        raise ValueError("영상 이름은 문자열이어야 합니다.")

    def table(name, required=(), optional=False):
        rows = measurements.get(name)
        if rows is None and not optional:
            raise ValueError(f"필수 보정 데이터가 없습니다: {name}")
        frame = pd.DataFrame(rows)
        missing = set(required) - set(frame.columns)
        if frame.empty and (optional or name in {"detection", "features"}):
            return frame.reindex(columns=frame.columns.union(required, sort=False))
        if missing:
            raise ValueError(f"{name} 데이터에 필요한 컬럼이 없습니다: {sorted(missing)}")
        return frame

    knee_df = table("knee", ("frame", "timestamp_ms", "selected_knee_angle", "selected_confidence"))
    torso_df = table("torso", ("frame", "torso_angle", "torso_confidence"), optional=True)
    detection_df = table("detection", ("frame", "phase", "rep_id", "attempt_outcome"))
    features_df = table("features", ("rep_id", "min_knee_angle"))
    summary = table("summary", optional=True)
    if not features_df["rep_id"].is_unique:
        raise ValueError("반복 특징에 중복된 rep_id가 있습니다.")

    calibration_ids = detection_df.loc[detection_df["attempt_outcome"] == "CALIBRATION", "rep_id"]
    if not detection_df.empty and "applied_mode" in detection_df and not detection_df["applied_mode"].eq("calibration").all():
        raise ValueError("보정 전용 반복 분석 결과를 사용하세요.")
    if calibration_ids.empty and detection_df["attempt_outcome"].isin(["COMPLETED", "SHALLOW"]).any():
        raise ValueError("보정 전용 반복 분석 결과를 사용하세요.")
    features_df = features_df.loc[features_df["rep_id"].isin(calibration_ids)].copy()
    if {"rep_id", "depth_reliable"}.issubset(summary):
        features_df = features_df.drop(columns="depth_reliable", errors="ignore").merge(
            summary[["rep_id", "depth_reliable"]], on="rep_id", how="left", validate="one_to_one"
        )
    if calibration_ids.empty:
        standing_baseline = {
            "standing_knee_angle": None, "standing_angle_source": None,
            "standing_peak_observations": 0, "standing_warnings": [],
            "standing_torso_angle": None, "standing_valid_frames": 0,
            "standing_knee_valid_frames": 0, "standing_torso_valid_frames": 0,
        }
    else:
        standing_baseline = calculate_standing_baseline(knee_df, torso_df, detection_df, summary)
    squat_baseline = calculate_squat_baseline(
        features_df, standing_baseline["standing_knee_angle"]
    )
    status = (
        "completed"
        if squat_baseline["valid_reps"] >= MIN_VALID_REPS
        else "insufficient_valid_reps"
    )
    return {
        "profile_version": PROFILE_VERSION,
        "mode": "personalized",
        "user_id": user_id,
        "video_name": video_name,
        "capture": {
            "width": int(capture["width"]),
            "height": int(capture["height"]),
            "camera_view": capture["camera_view"],
        },
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "calibration_min_reps": MIN_VALID_REPS,
        "calibration_max_selected_reps": MAX_SELECTED_REPS,
        "baseline_status": status,
        **standing_baseline,
        **squat_baseline,
    }


def _profile_path(profile_dir, user_id, status):
    suffix = "_baseline.json" if status == "completed" else "_baseline_failed.json"
    return profile_dir / f"{user_id}{suffix}"


def build_personal_baseline(video_name="squat_test", user_id="user_001", camera_view="unknown", *, results_dir=RESULTS_DIR):
    """Local CLI adapter: read CSVs, compute the profile, and save it atomically."""
    _validate_user_id(user_id)
    if camera_view != "side":
        raise ValueError("개인 무릎 보정은 측면(side) 영상으로 실행하세요.")
    results_dir = Path(results_dir)
    measurements = load_calibration_data(video_name, results_dir)
    dimensions = {}
    for key in ("width", "height"):
        sizes = pd.to_numeric(measurements["knee"].get(key, pd.Series(dtype=float)), errors="coerce").dropna()
        if sizes.empty or not np.isfinite(sizes).all() or not sizes.mod(1).eq(0).all() or sizes.nunique() != 1:
            raise ValueError("촬영 해상도 정보가 없거나 일치하지 않습니다. 영상에서 분석 CSV를 다시 생성하세요.")
        dimensions[key] = int(sizes.iloc[0])
    profile = build_profile(
        user_id, {**dimensions, "camera_view": camera_view}, measurements,
        video_name=video_name,
    )
    profile_dir = results_dir / "personal_profiles"
    profile["previous_profile_exists"] = _profile_path(profile_dir, user_id, "completed").is_file()
    profile_dir.mkdir(parents=True, exist_ok=True)
    target_path = _profile_path(profile_dir, user_id, profile["baseline_status"])
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(dir=profile_dir, mode="w", encoding="utf-8", delete=False) as file:
            temporary_path = Path(file.name)
            json.dump(profile, file, ensure_ascii=False, indent=2, allow_nan=False)
        temporary_path.replace(target_path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
    return profile


def main():
    parser = ArgumentParser(description="측면 보정 영상의 개인 기준 생성")
    parser.add_argument("video_name", nargs="?", default="squat_test")
    parser.add_argument("user_id", nargs="?", default="user_001")
    parser.add_argument("camera_view", nargs="?", default="unknown")
    args = parser.parse_args()
    profile = build_personal_baseline(args.video_name, args.user_id, args.camera_view)
    print("개인별 스쿼트 기준 생성 완료")
    print(f"상태: {profile['baseline_status']}")
    print(f"신뢰도: {profile['baseline_confidence']['level']} ({profile['baseline_confidence']['score']}/100)")
    saved_path = _profile_path(RESULTS_DIR / "personal_profiles", args.user_id, profile["baseline_status"])
    print(f"저장 경로: {saved_path}")


if __name__ == "__main__":
    main()
