import sys
from pathlib import Path

import pandas as pd


BASE_DIR = Path(__file__).resolve().parent.parent.parent
RESULTS_DIR = BASE_DIR / "results"
VIDEO_NAME = sys.argv[1] if len(sys.argv) > 1 else "squat_test"
RESULT_PREFIX = VIDEO_NAME
if "--calibration" in sys.argv[2:]:
    RESULT_PREFIX += "_calibration"
elif "--personalized" in sys.argv[2:]:
    RESULT_PREFIX += "_personalized"

KNEE_PATH = RESULTS_DIR / f"{RESULT_PREFIX}_rep_features.csv"
TORSO_PATH = RESULTS_DIR / f"{RESULT_PREFIX}_rep_torso_features.csv"
OUTPUT_PATH = RESULTS_DIR / f"{RESULT_PREFIX}_combined_features.csv"


def combine_features():
    for path in (KNEE_PATH, TORSO_PATH):
        if not path.exists():
            raise FileNotFoundError(f"필요한 파일을 찾을 수 없습니다: {path}")

    knee_df = pd.read_csv(KNEE_PATH)
    torso_df = pd.read_csv(TORSO_PATH)
    if "rep_id" not in knee_df.columns or "rep_id" not in torso_df.columns:
        raise ValueError("두 입력 CSV 모두 rep_id 컬럼이 필요합니다.")
    if knee_df["rep_id"].duplicated().any():
        raise ValueError("무릎 특징 CSV에 중복된 rep_id가 있습니다.")
    if torso_df["rep_id"].duplicated().any():
        raise ValueError("상체 특징 CSV에 중복된 rep_id가 있습니다.")

    # 무릎 특징을 기준으로 결합해, 상체 데이터가 빠진 반복도 보존한다.
    combined_df = pd.merge(
        knee_df,
        torso_df,
        on="rep_id",
        how="left",
        validate="one_to_one",
        indicator="_torso_merge",
    )
    combined_df["torso_data_available"] = (
        combined_df.pop("_torso_merge") == "both"
    )
    combined_df = combined_df.sort_values("rep_id").reset_index(drop=True)

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    combined_df.to_csv(OUTPUT_PATH, index=False, encoding="utf-8-sig")

    print("\n무릎 + 상체 분석 데이터 통합 완료!")
    print(f"분석 영상: {VIDEO_NAME}")
    print(f"통합된 반복 횟수: {len(combined_df)}회")
    print(f"상체 데이터 누락 반복: {(~combined_df['torso_data_available']).sum()}회")
    print(f"저장 위치: {OUTPUT_PATH}")
    return combined_df


if __name__ == "__main__":
    combine_features()
