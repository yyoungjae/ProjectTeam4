"""같은 무릎 각도 데이터에 대한 기본·개인화 분석 결과를 비교한다."""

import json
import sys
from pathlib import Path

import pandas as pd

try:
    from . import squat_detection
    from .threshold_manager import get_analysis_config, load_personal_baseline
except ImportError:
    import squat_detection
    from threshold_manager import get_analysis_config, load_personal_baseline


BASE_DIR = Path(__file__).resolve().parent.parent.parent
RESULTS_DIR = BASE_DIR / "results"


def _prepare_knee_data(input_path):
    return squat_detection.load_data(input_path)


def _run_analysis(dataframe, angle_column, config):
    # 기존 탐지 함수의 호환 인터페이스를 사용한다.
    smoothed = squat_detection.smooth_angles(dataframe.copy(), config, angle_column)
    return squat_detection.detect_squats(smoothed, config, angle_column)


def _result_summary(frame_results, rep_results):
    counts = rep_results["outcome"].value_counts()
    return {
        "completed_reps": int(counts.get("COMPLETED", 0)),
        "incomplete_attempts": int(counts.get("INCOMPLETE", 0)),
        "shallow_attempts": int(counts.get("SHALLOW", 0)),
        "unknown_frames": int((frame_results["phase"] == "UNKNOWN").sum()),
        "total_frames": int(len(frame_results)),
    }


def compare_modes(input_path, user_id, output_path=None, ground_truth_reps=None, camera_view="unknown"):
    """입력 CSV를 두 모드로 분석하고 비교 사전을 반환·저장한다."""
    dataframe, angle_column = _prepare_knee_data(Path(input_path))
    profile = load_personal_baseline(user_id)
    if Path(input_path).stem == f"{profile.get('video_name')}_knee_angles":
        raise ValueError("보정에 사용한 영상은 평가에 사용할 수 없습니다. 별도 평가 영상을 지정하세요.")
    default_config = get_analysis_config("default")
    capture = squat_detection.capture_from_angles(dataframe, camera_view)
    personalized_config = get_analysis_config("personalized", user_id, capture=capture)
    default_frames, default_reps = _run_analysis(
        dataframe, angle_column, default_config
    )
    personalized_frames, personalized_reps = _run_analysis(
        dataframe, angle_column, personalized_config
    )
    default_summary = _result_summary(default_frames, default_reps)
    personalized_summary = _result_summary(personalized_frames, personalized_reps)
    if ground_truth_reps is not None:
        if ground_truth_reps < 0:
            raise ValueError("정답 반복 수는 0 이상이어야 합니다.")
        default_summary["count_error"] = abs(default_summary["completed_reps"] - ground_truth_reps)
        personalized_summary["count_error"] = abs(personalized_summary["completed_reps"] - ground_truth_reps)
    comparison = {
        "input_path": str(input_path),
        "user_id": user_id,
        "ground_truth_reps": ground_truth_reps,
        "default": {"thresholds": default_config, "result": default_summary},
        "personalized": {
            "thresholds": personalized_config,
            "result": personalized_summary,
        },
        "difference": {
            key: personalized_summary[key] - default_summary[key]
            for key in ("completed_reps", "incomplete_attempts", "shallow_attempts", "unknown_frames")
        },
        "note": "반복 수 차이는 비교 결과일 뿐, 정답 라벨 없이 정확도 향상을 뜻하지는 않습니다.",
    }
    if output_path is not None:
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as file:
            json.dump(comparison, file, ensure_ascii=False, indent=2)
    return comparison


def main():
    video_name = sys.argv[1] if len(sys.argv) > 1 else "squat_test"
    user_id = sys.argv[2] if len(sys.argv) > 2 else None
    if not user_id:
        raise ValueError("사용법: compare_analysis_modes.py <video_name> <user_id>")
    input_path = RESULTS_DIR / f"{video_name}_knee_angles.csv"
    output_path = RESULTS_DIR / f"{video_name}_analysis_mode_comparison.json"
    ground_truth = int(sys.argv[3]) if len(sys.argv) > 3 else None
    camera_view = sys.argv[4] if len(sys.argv) > 4 else "unknown"
    comparison = compare_modes(input_path, user_id, output_path, ground_truth, camera_view)
    print("기본·개인화 분석 비교 완료")
    print(f"기본 분석 반복: {comparison['default']['result']['completed_reps']}회")
    print(f"개인화 분석 반복: {comparison['personalized']['result']['completed_reps']}회")
    print(f"저장 위치: {output_path}")


if __name__ == "__main__":
    main()
