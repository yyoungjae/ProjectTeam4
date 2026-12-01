import pandas as pd
import numpy as np
import sys
from pathlib import Path

# 프로젝트 경로
BASE_DIR = Path(__file__).resolve().parent.parent.parent
RESULTS_DIR = BASE_DIR / "results"

VIDEO_NAME = sys.argv[1] if len(sys.argv) > 1 else "squat_test"
INPUT_CSV = RESULTS_DIR / f"{VIDEO_NAME}_landmarks.csv"
OUTPUT_CSV = RESULTS_DIR / f"{VIDEO_NAME}_knee_angles.csv"

# MediaPipe Pose landmark IDs
LEFT_HIP, LEFT_KNEE, LEFT_ANKLE = 23, 25, 27
RIGHT_HIP, RIGHT_KNEE, RIGHT_ANKLE = 24, 26, 28

VISIBILITY_THRESHOLD = 0.5
MIN_VECTOR_LENGTH = 1e-6


def _finite_number(value):
    """숫자이며 NaN/inf가 아닌지 확인한다."""
    try:
        return np.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def _landmark_confidence(row,require_presence=False):
    """수정 내용 : presence 컬럼이 있으면 반드시 유효한 값을 요구
    presence값이 NAN이면 해당 다리의 각도 계산을 제외
    presence컬러밍 아예 없으면 기존 방식으로 작동, 우선 기존 visibility값은 유지
    """

    """
    visibility를 기본 신뢰도로 사용한다.
    presence 컬럼이 존재하고 유효한 값이면 visibility와 presence 중
    낮은 값을 사용한다. 이전 CSV처럼 presence가 없으면 visibility만 사용한다.
    """
    visibility = getattr(row, "visibility", np.nan)
    if not _finite_number(visibility):
        return np.nan

    visibility = float(visibility)
    if not 0.0 <= visibility <= 1.0:
        return np.nan

    presence = getattr(row, "presence", np.nan)
    #presence 컬럼이 존제하면 누락값도 무효 처리
    if require_presence:
        if not _finite_number(presence):
            return np.nan
        presence =float(presence)

        if not 0.0<=presence<=1.0:
            return np.nan

        return min(visibility,presence)
    #presence 컬럼 자체가 없는 기존 csv
    return visibility


def calculate_angle(a, b, c):
    """2D 좌표 세 점(hip, knee, ankle)으로 무릎 각도를 계산한다."""
    if not (np.isfinite(a).all() and np.isfinite(b).all()
            and np.isfinite(c).all()):
        return np.nan

    vector_1 = a - b
    vector_2 = c - b
    norm_1 = np.linalg.norm(vector_1)
    norm_2 = np.linalg.norm(vector_2)

    if norm_1 < MIN_VECTOR_LENGTH or norm_2 < MIN_VECTOR_LENGTH:
        return np.nan

    cosine = np.dot(vector_1, vector_2) / (norm_1 * norm_2)
    cosine = np.clip(cosine, -1.0, 1.0)
    return float(np.degrees(np.arccos(cosine)))


def calculate_knee_angle(frame_data, hip_id, knee_id, ankle_id,require_presence=False):
    """한쪽 다리의 무릎 각도와 최소 관절 신뢰도를 반환한다."""
    points = {
        int(row.landmark_id): row
        for row in frame_data.itertuples(index=False)
    }
    required_ids = [hip_id, knee_id, ankle_id]

    if not all(lm_id in points for lm_id in required_ids):
        return np.nan, np.nan

    hip, knee, ankle = (points[lm_id] for lm_id in required_ids)
    confidences = [_landmark_confidence(point,require_presence)
                   for point in (hip, knee, ankle)]

    if not all(_finite_number(value) for value in confidences):
        return np.nan, np.nan

    min_confidence = float(min(confidences))
    if min_confidence < VISIBILITY_THRESHOLD:
        return np.nan, min_confidence

    coordinates = []
    for point in (hip, knee, ankle):
        if not (_finite_number(point.x) and _finite_number(point.y)):
            return np.nan, min_confidence
        width = float(point.width) if _finite_number(getattr(point, "width", np.nan)) else 1.0
        height = float(point.height) if _finite_number(getattr(point, "height", np.nan)) else 1.0
        if width <= 0 or height <= 0:
            return np.nan, min_confidence
        coordinates.append(np.array([float(point.x) * width, float(point.y) * height]))

    angle = calculate_angle(*coordinates)
    return angle, min_confidence


def choose_primary_side(result_df):
    """
    영상 전체에서 유효 프레임 비율이 높은 쪽을 주 분석 다리로 선택한다.
    비율이 같으면 유효 프레임의 평균 신뢰도가 높은 쪽을 선택한다.
    (이부분은 이래도 될지 좀 더 검증을 할 필요가 있다)완전히 동률이면 LEFT를 선택해 결과를 결정적으로 유지한다.
    """
    scores = {}
    for side in ("left", "right"):
        valid = result_df[f"{side}_knee_angle"].notna()
        scores[side] = (
            float(valid.mean()) if len(valid) else 0.0,
            float(result_df.loc[valid, f"{side}_visibility"].mean())
            if valid.any() else 0.0
        )

    if scores["right"] > scores["left"]:
        return "RIGHT", scores
    return "LEFT", scores


def select_analysis_angle(result_df):
    """한 영상에서 같은 다리의 각도만 반복 판정에 사용한다."""
    primary_side, scores = choose_primary_side(result_df)
    primary = primary_side.lower()
    primary_valid = result_df[f"{primary}_knee_angle"].notna()

    result_df["primary_side"] = primary_side
    result_df["selected_side"] = "NONE"
    result_df["selected_knee_angle"] = np.nan
    result_df["selected_confidence"] = np.nan

    # 우선 영상 전체에서 선택된 주 분석 다리의 데이터를 사용
    result_df.loc[primary_valid, "selected_side"] = primary_side
    result_df.loc[primary_valid, "selected_knee_angle"] = (
        result_df.loc[primary_valid, f"{primary}_knee_angle"]
    )
    result_df.loc[primary_valid, "selected_confidence"] = (
        result_df.loc[primary_valid, f"{primary}_visibility"]
    )

    return result_df, primary_side, scores


def main():
    print("=" * 50)
    print("무릎 관절 각도 분석 시작")
    print("=" * 50)

    if not INPUT_CSV.exists():
        raise FileNotFoundError(f"랜드마크 CSV가 없습니다: {INPUT_CSV}")

    df = pd.read_csv(INPUT_CSV)
    if not {"width", "height"}.issubset(df.columns):
        raise ValueError("영상 크기 정보가 없습니다. pose_test.py로 랜드마크 CSV를 다시 생성하세요.")
    has_presence_column = "presence" in df.columns
    required_columns = {
        "frame", "timestamp_ms", "landmark_id", "x", "y", "visibility"
    }
    missing = required_columns - set(df.columns)
    if missing:
        raise ValueError(f"CSV에 필요한 컬럼이 없습니다: {sorted(missing)}")

    # 잘못된 숫자 문자열은 NaN으로 바꿔 각도 계산 단계에서 제외
    for column in ("x", "y", "visibility", "width", "height"):
        df[column] = pd.to_numeric(df[column], errors="coerce")
    if "presence" in df.columns:
        df["presence"] = pd.to_numeric(df["presence"], errors="coerce")

    results = []
    for frame_number, frame_data in df.groupby("frame", sort=True):
        timestamp_ms = frame_data["timestamp_ms"].iloc[0]

        left_angle, left_confidence = calculate_knee_angle(
            frame_data, LEFT_HIP, LEFT_KNEE, LEFT_ANKLE,has_presence_column
        )
        right_angle, right_confidence = calculate_knee_angle(
            frame_data, RIGHT_HIP, RIGHT_KNEE, RIGHT_ANKLE,has_presence_column
        )

        results.append({
            "frame": frame_number,
            "timestamp_ms": timestamp_ms,
            "width": frame_data["width"].iloc[0],
            "height": frame_data["height"].iloc[0],
            "left_knee_angle": left_angle,
            "right_knee_angle": right_angle,
            "left_visibility": left_confidence,
            "right_visibility": right_confidence
        })

    result_df = pd.DataFrame(results, columns=[
        "frame", "timestamp_ms", "width", "height", "left_knee_angle", "right_knee_angle",
        "left_visibility", "right_visibility"
    ])
    # 검출 자체가 없었던 프레임도 시간축에 남긴다.
    if not result_df.empty:
        first, last = int(result_df["frame"].min()), int(result_df["frame"].max())
        result_df = result_df.set_index("frame").reindex(range(first, last + 1)).rename_axis("frame").reset_index()
        result_df["timestamp_ms"] = result_df["timestamp_ms"].interpolate()
    result_df, primary_side, scores = select_analysis_angle(result_df)

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    result_df.to_csv(OUTPUT_CSV, index=False, encoding="utf-8-sig")

    print(f"\n분석 영상: {VIDEO_NAME}")
    print(f"전체 프레임: {len(result_df)}")
    print(f"선택된 주 분석 다리: {primary_side}")
    print(f"왼쪽 유효 프레임 비율/평균 신뢰도: {scores['left']}")
    print(f"오른쪽 유효 프레임 비율/평균 신뢰도: {scores['right']}")
    print("최종 선택 각도 계산 성공:",
          result_df["selected_knee_angle"].notna().sum())
    print("주 분석 다리 누락 프레임:", (result_df["selected_side"] == "NONE").sum())
    print(f"결과 저장 위치: {OUTPUT_CSV}")
    print("\n분석 결과 앞부분:")
    print(result_df.head(10).to_string(index=False))


if __name__ == "__main__":
    main()
