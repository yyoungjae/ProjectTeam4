"""Video knee-angle analysis with separate default, calibration and personal modes."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

try:
    from .analysis_config import get_default_config
    from .attempt_detection import detect_attempts
    from .threshold_manager import get_analysis_config
except ImportError:
    from analysis_config import get_default_config
    from attempt_detection import detect_attempts
    from threshold_manager import get_analysis_config


BASE_DIR = Path(__file__).resolve().parent.parent.parent
RESULTS_DIR = BASE_DIR / "results"


def load_data(path):
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"무릎 각도 파일을 찾을 수 없습니다: {path}")
    df = pd.read_csv(path)
    angle_column = "selected_knee_angle" if "selected_knee_angle" in df else "left_knee_angle"
    missing = {"frame", "timestamp_ms", angle_column} - set(df.columns)
    if missing:
        raise ValueError(f"필요한 컬럼이 없습니다: {sorted(missing)}")
    if df.empty:
        raise ValueError("무릎 각도 CSV가 비어 있습니다.")
    frame_ids = pd.to_numeric(df["frame"], errors="coerce")
    if not (np.isfinite(frame_ids).all() and (frame_ids % 1 == 0).all()):
        raise ValueError("프레임 번호는 정수여야 합니다.")
    df["frame"] = frame_ids.astype(int)
    df = df.sort_values("frame").reset_index(drop=True)
    if df["frame"].duplicated().any():
        raise ValueError("중복된 프레임 번호가 있습니다.")
    df = df.set_index("frame").reindex(
        range(int(df["frame"].min()), int(df["frame"].max()) + 1)
    ).rename_axis("frame").reset_index()
    times = pd.to_numeric(df["timestamp_ms"], errors="coerce")
    times = times.where(np.isfinite(times))
    if pd.isna(times.iloc[0]) or pd.isna(times.iloc[-1]):
        raise ValueError("처음과 마지막 프레임의 타임스탬프가 필요합니다.")
    df["timestamp_ms"] = times.interpolate(limit_area="inside")
    if (df["timestamp_ms"].diff().dropna() <= 0).any():
        raise ValueError("타임스탬프가 프레임 순서대로 증가해야 합니다.")
    df[angle_column] = pd.to_numeric(df[angle_column], errors="coerce")
    df.loc[~np.isfinite(df[angle_column]), angle_column] = np.nan
    if angle_column == "selected_knee_angle" and {"primary_side", "selected_side"}.issubset(df):
        switched = df["selected_side"].isin(["LEFT", "RIGHT"]) & df["primary_side"].notna()
        switched &= df["selected_side"] != df["primary_side"]
        df.loc[switched, angle_column] = np.nan
        df.loc[switched, "selected_side"] = "NONE"
        if "selected_confidence" in df:
            df.loc[switched, "selected_confidence"] = np.nan
    return df, angle_column


def smooth_angles(df, config=None, angle_column=None):
    config = config or get_default_config()
    angle_column = angle_column or (
        "selected_knee_angle" if "selected_knee_angle" in df else "left_knee_angle"
    )
    window = int(config["smoothing_window"])
    if window < 1:
        raise ValueError("smoothing_window는 1 이상이어야 합니다.")
    result = df.copy()
    result["smoothed_angle"] = result[angle_column].rolling(
        window=window, center=True, min_periods=1
    ).median()
    result.loc[result[angle_column].isna(), "smoothed_angle"] = np.nan
    return result


def detect_squats(df, config=None, angle_column=None):
    config = config or get_default_config()
    angle_column = angle_column or (
        "selected_knee_angle" if "selected_knee_angle" in df else "left_knee_angle"
    )
    return detect_attempts(df, config, angle_column)


def capture_from_angles(df, camera_view):
    capture = None
    if {"width", "height"}.issubset(df.columns):
        dimensions = df[["width", "height"]].apply(pd.to_numeric, errors="coerce")
        dimensions = dimensions.where(np.isfinite(dimensions)).dropna().drop_duplicates()
        if len(dimensions) > 1:
            raise ValueError("각도 CSV 안에 서로 다른 영상 크기가 기록되어 있습니다.")
        if not dimensions.empty:
            capture = {
                "width": int(dimensions.iloc[0]["width"]),
                "height": int(dimensions.iloc[0]["height"]),
                "camera_view": camera_view,
            }
    return capture


def analyze_file(input_path, mode="default", user_id=None, camera_view="unknown"):
    df, angle_column = load_data(input_path)
    capture = capture_from_angles(df, camera_view)
    if mode == "calibration":
        config = dict(get_default_config(), mode="calibration")
    else:
        try:
            config = get_analysis_config(mode, user_id, capture)
        except (ValueError, FileNotFoundError) as error:
            if mode != "personalized" or getattr(error, "code", None) in {"user_id_required", "invalid_user_id"}:
                raise
            print(f"개인 기준을 적용하지 못했습니다: {error}")
            print("기본 분석 모드로 전환합니다.")
            config = dict(
                get_default_config(), fallback_reason=str(error),
                fallback_code=getattr(error, "code", "profile_missing" if isinstance(error, FileNotFoundError) else "invalid_profile"),
            )
    frames, attempts = detect_squats(
        smooth_angles(df, config, angle_column), config, angle_column
    )
    config["requested_mode"] = mode
    for result in (frames, attempts):
        result["requested_mode"] = mode
        result["applied_mode"] = config["mode"]
        result["fallback_code"] = config.get("fallback_code", "")
        result["fallback_reason"] = config.get("fallback_reason", "")
    return frames, attempts, config


def main():
    video_name = sys.argv[1] if len(sys.argv) > 1 else "squat_test"
    mode = sys.argv[2] if len(sys.argv) > 2 else "default"
    user_id = sys.argv[3] if len(sys.argv) > 3 else None
    camera_view = sys.argv[4] if len(sys.argv) > 4 else "unknown"
    input_path = RESULTS_DIR / f"{video_name}_knee_angles.csv"
    frames, attempts, config = analyze_file(input_path, mode, user_id, camera_view)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    prefix = video_name if mode == "default" else f"{video_name}_{mode}"
    frame_path = RESULTS_DIR / f"{prefix}_squat_detection.csv"
    summary_path = RESULTS_DIR / f"{prefix}_squat_summary.csv"
    frames.to_csv(frame_path, index=False, encoding="utf-8-sig")
    attempts.to_csv(summary_path, index=False, encoding="utf-8-sig")
    print(f"분석 모드: {config['mode']}")
    print(f"완료 반복: {(attempts['outcome'] == 'COMPLETED').sum()}")
    print(f"얕은 시도: {(attempts['outcome'] == 'SHALLOW').sum()}")
    print(f"미완료 시도: {(attempts['outcome'] == 'INCOMPLETE').sum()}")
    print(f"보정 후보: {(attempts['outcome'] == 'CALIBRATION').sum()}")
    print(f"프레임 결과: {frame_path}")
    print(f"반복 결과: {summary_path}")


if __name__ == "__main__":
    main()
