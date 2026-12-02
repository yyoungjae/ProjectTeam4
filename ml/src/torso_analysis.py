import pandas as pd
import numpy as np
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
RESULTS_DIR = BASE_DIR / "results"
VIDEO_NAME = sys.argv[1] if len(sys.argv) > 1 else "squat_test"

LANDMARK_PATH = RESULTS_DIR / f"{VIDEO_NAME}_landmarks.csv"
OUTPUT_PATH = RESULTS_DIR / f"{VIDEO_NAME}_torso_angles.csv"

LEFT_SHOULDER, RIGHT_SHOULDER = 11, 12
LEFT_HIP, RIGHT_HIP = 23, 24
VISIBILITY_THRESHOLD = 0.5
MIN_VECTOR_LENGTH = 1e-6


def finite_number(value):
    try:
        return np.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def landmark_confidence(row, require_presence=False):
    visibility = getattr(row, "visibility", np.nan)

    if not finite_number(visibility):
        return np.nan

    visibility = float(visibility)

    if not 0.0 <= visibility <= 1.0:
        return np.nan

    # presence 컬럼이 존재하는 CSV라면 presence도 반드시 검증
    if require_presence:
        presence = getattr(row, "presence", np.nan)

        if not finite_number(presence):
            return np.nan

        presence = float(presence)

        if not 0.0 <= presence <= 1.0:
            return np.nan

        return min(visibility, presence)

    # presence 컬럼이 없는 기존 CSV는 visibility만 사용
    return visibility


def calculate_torso_angles(shoulder, hip):
    """
    어깨 중심에서 골반 중심으로 향하는 몸통 축을 화면의 수직축과 비교한다.
    반환값: 기존 호환용 기울기 크기, 방향이 포함된 signed angle
    signed angle의 부호는 화면 좌표계에서 어깨가 골반보다 어느 쪽에 있는지 나타낸다.
    """
    dx = float(shoulder[0] - hip[0])
    dy = float(hip[1] - shoulder[1])

    if not (np.isfinite(dx) and np.isfinite(dy)):
        return np.nan, np.nan

    vector_length = np.hypot(dx, dy)
    if vector_length < MIN_VECTOR_LENGTH:
        return np.nan, np.nan

    # 어깨 중심이 골반 중심보다 아래에 있는 경우는 비정상적인 상체 축으로 제외
    if dy <= MIN_VECTOR_LENGTH:
        return np.nan, np.nan

    signed_angle = float(np.degrees(np.arctan2(dx, dy)))
    torso_angle = abs(signed_angle)
    return torso_angle, signed_angle


def calculate_torso_frames(landmark_path, camera_view="unknown", facing=None):
    if camera_view not in {"side", "front", "unknown"}:
        raise ValueError("촬영 방향은 side, front, unknown 중 하나여야 합니다.")
    if facing is not None and (camera_view != "side" or facing not in {"left", "right"}):
        raise ValueError("화면을 향하는 방향 left/right은 측면 영상에서만 지정할 수 있습니다.")
    df = pd.read_csv(landmark_path)
    if not {"width", "height"}.issubset(df.columns):
        raise ValueError("영상 크기 정보가 없습니다. pose_test.py로 랜드마크 CSV를 다시 생성하세요.")
    required_columns = {"frame", "landmark_id", "x", "y", "visibility"}
    missing = required_columns - set(df.columns)
    if missing:
        raise ValueError(f"CSV에 필요한 컬럼이 없습니다: {sorted(missing)}")

    for column in ("x", "y", "visibility", "width", "height"):
        df[column] = pd.to_numeric(df[column], errors="coerce")
    if "presence" in df.columns:
        df["presence"] = pd.to_numeric(df["presence"], errors="coerce")
    has_presence_column = "presence" in df.columns

    required_ids = [
        LEFT_SHOULDER, RIGHT_SHOULDER, LEFT_HIP, RIGHT_HIP
    ]
    results = []

    for frame, group in df.groupby("frame", sort=True):
        landmarks = group.drop_duplicates("landmark_id").set_index("landmark_id")

        if not all(lm_id in landmarks.index for lm_id in required_ids):
            continue

        selected = [landmarks.loc[lm_id] for lm_id in required_ids]
        confidences = [
    landmark_confidence(row, require_presence=has_presence_column)
    for row in selected
]

        if (not all(finite_number(value) for value in confidences)
                or min(confidences) < VISIBILITY_THRESHOLD):
            continue

        if not all(finite_number(row.x) and finite_number(row.y)
                   for row in selected):
            continue

        left_shoulder, right_shoulder, left_hip, right_hip = selected

        width, height = float(left_shoulder.width), float(left_shoulder.height)
        if not np.isfinite(width) or not np.isfinite(height) or width <= 0 or height <= 0:
            continue
        shoulder_x = (float(left_shoulder.x) + float(right_shoulder.x)) * width / 2
        shoulder_y = (float(left_shoulder.y) + float(right_shoulder.y)) * height / 2
        hip_x = (float(left_hip.x) + float(right_hip.x)) * width / 2
        hip_y = (float(left_hip.y) + float(right_hip.y)) * height / 2

        torso_angle, signed_torso_angle = calculate_torso_angles(
            (shoulder_x, shoulder_y), (hip_x, hip_y)
        )
        if not finite_number(torso_angle):
            continue

        timestamp_ms = (
            group["timestamp_ms"].iloc[0]
            if "timestamp_ms" in group.columns else np.nan
        )
        results.append({
            "frame": int(frame),
            "timestamp_ms": timestamp_ms,
            "torso_angle": round(torso_angle, 2),
            "signed_torso_angle": round(signed_torso_angle, 2),
            "camera_view": camera_view,
            "torso_tilt_plane": {"side": "side_projection", "front": "front_projection"}.get(camera_view, "unknown"),
            "forward_torso_angle": (
                round(signed_torso_angle * (1 if facing == "right" else -1), 2)
                if facing else np.nan
            ),
            "torso_confidence": round(float(min(confidences)), 4),
            "shoulder_x": round(shoulder_x, 5),
            "shoulder_y": round(shoulder_y, 5),
            "hip_x": round(hip_x, 5),
            "hip_y": round(hip_y, 5)
        })

    result_df = pd.DataFrame(results, columns=[
        "frame", "timestamp_ms", "torso_angle", "signed_torso_angle",
        "camera_view", "torso_tilt_plane", "forward_torso_angle", "torso_confidence",
        "shoulder_x", "shoulder_y", "hip_x", "hip_y",
    ])
    return result_df, df["frame"].nunique()


def analyze_torso(camera_view="unknown", facing=None):
    result_df, frame_count = calculate_torso_frames(LANDMARK_PATH, camera_view, facing)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    result_df.to_csv(OUTPUT_PATH, index=False, encoding="utf-8-sig")

    print("\n상체 기울기 분석 완료!")
    print(f"분석 영상: {VIDEO_NAME}")
    print(f"전체 입력 프레임: {frame_count}")
    print(f"유효 상체 분석 프레임: {len(result_df)}")
    if not result_df.empty:
        print("\n상체 기울기 통계:")
        print(result_df["torso_angle"].describe())
    print(f"\n저장 위치: {OUTPUT_PATH}")


if __name__ == "__main__":
    analyze_torso(
        sys.argv[2] if len(sys.argv) > 2 else "unknown",
        sys.argv[3] if len(sys.argv) > 3 else None,
    )
