"""Backend-callable API for Formfit Role-2.

Public functions:
    analyze_set(reps, profile, rpe, pain_reported=False)
    build_baseline_from_reps(reps)
    default_profile()
    finalize_workout(set_results, history, ...)

The scoring and progression rules are project heuristics, not validated exercise
prescriptions or physiological fatigue measurements.
"""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import tempfile
import uuid
from typing import Any

import numpy as np
import pandas as pd

from .baseline import _feature_statistics
from .config import (
    BASELINE_FEATURES,
    MIN_BASELINE_REPS,
    REQUIRED_COLUMNS,
    REFERENCE_BAND_SIGMAS,
    ROBUST_SPREAD_FLOORS,
)
from .performance import analyze_repetitions, compare_capture_conditions
from .fatigue import estimate_fatigue
from .rest_recommender import recommend_rest
from .feedback import generate_feedback
from .session_history import (
    HISTORY_COLUMNS,
    build_session_record,
    recommend_sets_from_history,
)


# Temporary fallback profile built from the 19 repetitions in Role-1's
# squat_test_06 and squat_test_07 sample files. This is NOT a universal
# biomechanics standard and is not a substitute for a user's own calibration.
_DEFAULT_FEATURE_STATS = {
    "range_of_motion": {
        "count": 19, "median": 120.31, "mean": 120.8174, "std": 3.5398,
        "mad": 2.07, "iqr": 4.435, "mad_scaled": 3.069,
        "iqr_scaled": 3.2876, "robust_spread": 3.2876,
        "reference_lower": 113.7348, "reference_upper": 126.8852,
        "spread_floor": ROBUST_SPREAD_FLOORS["range_of_motion"],
    },
    "duration_sec": {
        "count": 19, "median": 2.47, "mean": 2.5816, "std": 0.5809,
        "mad": 0.17, "iqr": 0.32, "mad_scaled": 0.252,
        "iqr_scaled": 0.2372, "robust_spread": 0.252,
        "reference_lower": 1.9659, "reference_upper": 2.9741,
        "spread_floor": ROBUST_SPREAD_FLOORS["duration_sec"],
    },
    "descent_duration_sec": {
        "count": 19, "median": 1.17, "mean": 1.2016, "std": 0.1293,
        "mad": 0.06, "iqr": 0.12, "mad_scaled": 0.089,
        "iqr_scaled": 0.089, "robust_spread": 0.089,
        "reference_lower": 0.9921, "reference_upper": 1.3479,
        "spread_floor": ROBUST_SPREAD_FLOORS["descent_duration_sec"],
    },
    "ascent_duration_sec": {
        "count": 19, "median": 1.2, "mean": 1.3147, "std": 0.563,
        "mad": 0.07, "iqr": 0.185, "mad_scaled": 0.1038,
        "iqr_scaled": 0.1371, "robust_spread": 0.1371,
        "reference_lower": 0.9257, "reference_upper": 1.4743,
        "spread_floor": ROBUST_SPREAD_FLOORS["ascent_duration_sec"],
    },
    "mean_torso_angle": {
        "count": 19, "median": 22.28, "mean": 21.6153, "std": 2.8377,
        "mad": 0.61, "iqr": 1.265, "mad_scaled": 0.9044,
        "iqr_scaled": 0.9377, "robust_spread": 2.0,
        "reference_lower": 18.28, "reference_upper": 26.28,
        "spread_floor": ROBUST_SPREAD_FLOORS["mean_torso_angle"],
    },
    "bottom_torso_angle": {
        "count": 19, "median": 38.34, "mean": 37.7884, "std": 2.2891,
        "mad": 1.35, "iqr": 2.965, "mad_scaled": 2.0015,
        "iqr_scaled": 2.1979, "robust_spread": 2.1979,
        "reference_lower": 33.9442, "reference_upper": 42.7358,
        "spread_floor": ROBUST_SPREAD_FLOORS["bottom_torso_angle"],
    },
}


def _finite(value: Any) -> bool:
    try:
        return value is not None and math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def _json_safe(value: Any) -> Any:
    """Convert numpy/pandas values and NaN to standard JSON-safe values."""
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        return float(value) if math.isfinite(float(value)) else None
    if isinstance(value, (np.bool_, bool)):
        return bool(value)
    if value is pd.NA or value is pd.NaT:
        return None
    if isinstance(value, Path):
        return str(value)
    return value


def _reps_to_dataframe(reps: list[dict]) -> pd.DataFrame:
    if not isinstance(reps, list) or not reps:
        raise ValueError("reps must be a non-empty list of dictionaries.")
    if any(not isinstance(item, dict) for item in reps):
        raise TypeError("Every item in reps must be a dictionary.")

    df = pd.DataFrame(reps)
    # New Role-1 output includes valid_torso_frames; preserve compatibility
    # with older combined_features files that use analyzed_frames.
    if "analyzed_frames" not in df.columns and "valid_torso_frames" in df.columns:
        df["analyzed_frames"] = df["valid_torso_frames"]

    required = [column for column in REQUIRED_COLUMNS if column not in df.columns]
    if required:
        raise ValueError(
            "reps is missing required Role-1 fields: " + ", ".join(required)
        )

    if df["rep_id"].duplicated().any():
        raise ValueError("rep_id values must be unique within one set.")

    numeric_candidates = set(REQUIRED_COLUMNS) | {
        "start_angle", "min_knee_angle", "descent_frames", "ascent_frames",
        "total_rep_frames_x", "total_rep_frames_y", "valid_knee_frames",
        "valid_torso_frames", "knee_valid_ratio", "torso_valid_ratio",
        "max_torso_angle", "min_torso_angle", "bottom_frame",
        "mean_signed_torso_angle", "mean_forward_torso_angle",
    }
    for column in numeric_candidates.intersection(df.columns):
        df[column] = pd.to_numeric(df[column], errors="coerce")

    df = df.dropna(subset=["rep_id"]).copy()
    df["rep_id"] = df["rep_id"].astype(int)
    df = df.sort_values("rep_id").reset_index(drop=True)
    if df.empty:
        raise ValueError("No valid repetitions remain after validating rep_id.")
    return df


def build_baseline_from_reps(reps: list[dict]) -> dict:
    """Build a personal baseline from a selected calibration set's reps.

    The returned structure matches the existing build_baseline() profile shape.
    """
    df = _reps_to_dataframe(reps)
    metrics: dict[str, dict] = {}
    warnings: list[str] = []

    for feature in BASELINE_FEATURES:
        if feature not in df.columns:
            values = np.array([], dtype=float)
        else:
            values = pd.to_numeric(df[feature], errors="coerce").to_numpy(dtype=float)
            values = values[np.isfinite(values)]
        metrics[feature] = _feature_statistics(values, feature)
        if len(values) < MIN_BASELINE_REPS:
            warnings.append(
                f"{feature} 유효 기준값이 {len(values)}개뿐입니다. 해당 기준 범위는 임시적으로 해석하세요."
            )

    if len(df) < MIN_BASELINE_REPS:
        warnings.append(
            f"기준 반복이 {len(df)}회로 적습니다. 최소 {MIN_BASELINE_REPS}회 이상을 권장합니다."
        )

    ratio_cols = [c for c in ("knee_valid_ratio", "torso_valid_ratio") if c in df.columns]
    if ratio_cols:
        low_ratio_cols = []
        for col in ratio_cols:
            vals = pd.to_numeric(df[col], errors="coerce").dropna()
            if not vals.empty and float(vals.median()) < 0.8:
                low_ratio_cols.append(col)
        if low_ratio_cols:
            warnings.append(
                "기준 데이터의 관절 유효 비율이 낮습니다: " + ", ".join(low_ratio_cols)
            )

    return {
        "profile_version": 2,
        "profile_type": "provisional_personal_reference",
        "baseline_reps": int(len(df)),
        "source_files": ["backend_reps_payload"],
        "statistics_method": "median + MAD/IQR robust spread",
        "reference_band": (
            f"median ± {REFERENCE_BAND_SIGMAS} × max(1.4826×MAD, IQR/1.349, feature floor)"
        ),
        "features": metrics,
        "warnings": warnings,
        "notes": [
            "이 프로필은 선택한 기준 세트에서 관찰된 개인의 초기 수행 특성이며 이상적인 자세 기준이 아닙니다.",
            "기준 영상과 현재 영상의 촬영 위치·거리·각도 및 운동 조건을 가능한 한 동일하게 유지해야 합니다.",
            "Role-1의 range_of_motion은 start_angle - min_knee_angle 정의를 그대로 사용합니다.",
            "기준 반복 수가 적으면 MAD/IQR 기반 변동 범위가 불안정할 수 있습니다.",
        ],
    }


def default_profile() -> dict:
    """Return the same profile schema using a temporary project seed reference."""
    return {
        "profile_version": 2,
        "profile_type": "default_seed_reference",
        "baseline_reps": 19,
        "source_files": [
            "squat_test_06_personalized_combined_features.csv",
            "squat_test_07_personalized_combined_features.csv",
        ],
        "statistics_method": "median + MAD/IQR robust spread",
        "reference_band": (
            f"median ± {REFERENCE_BAND_SIGMAS} × max(1.4826×MAD, IQR/1.349, feature floor)"
        ),
        "features": deepcopy(_DEFAULT_FEATURE_STATS),
        "warnings": [
            "기본 기준은 Role-1이 제공한 2개 샘플 영상의 총 19회 반복에서 산출한 임시 시드입니다.",
            "기본 기준은 보편적인 운동 표준이나 사용자 개인 기준이 아닙니다. 개인 프로필이 없을 때만 시연·초기 계산용으로 사용하세요.",
        ],
        "notes": [
            "profile=None일 때 사용하는 임시 기본 기준입니다.",
            "개인화 분석을 위해서는 사용자가 기준으로 선택한 세트의 reps로 build_baseline_from_reps()를 호출하는 것이 권장됩니다.",
            "이 기준은 한 명의 샘플 사용자 자료에서 산출되었으므로 다른 사용자에게 일반화할 수 없습니다.",
        ],
    }


def _make_report(
    *,
    per_rep: pd.DataFrame,
    performance_summary: dict,
    profile: dict,
    fatigue_result: dict,
    rest_result: dict,
    capture_warnings: list[str],
    rpe: int,
    pain_reported: bool,
    profile_source: str,
    reps_input: pd.DataFrame,
) -> dict:
    feedback = generate_feedback(
        per_rep=per_rep,
        performance_summary=performance_summary,
        baseline_profile=profile,
        fatigue_result=fatigue_result,
        rest_result=rest_result,
        capture_warnings=capture_warnings,
        planned_sets=2,  # compatibility placeholder; set count is decided at workout end
        stable_sessions_count=0,
        pain_reported=pain_reported,
    )
    feedback["next_session"]["sets"] = {
        "recommended_sets": None,
        "current_planned_sets": None,
        "adjustment": None,
        "status": "운동 종료 시 결정",
        "reason": "세트 단위 분석에서는 다음 운동의 세트 수를 결정하지 않습니다. finalize_workout()에서 전체 세트와 누적 기록을 함께 분석합니다.",
        "message": "다음 운동의 목표 세트 수는 운동 종료 후 누적 기록을 이용해 계산합니다.",
    }

    rep_scores: list[dict] = []
    raw_by_id = {
        int(row["rep_id"]): row
        for row in reps_input.to_dict(orient="records")
        if _finite(row.get("rep_id"))
    }
    for score_row in per_rep.to_dict(orient="records"):
        rep_id = int(score_row["rep_id"])
        merged = dict(raw_by_id.get(rep_id, {}))
        merged.update(score_row)
        rep_scores.append(_json_safe(merged))

    total = int(performance_summary.get("repetitions_total", 0) or 0)
    evaluated = int(performance_summary.get("repetitions_evaluated", 0) or 0)
    caution = int(performance_summary.get("repetitions_caution", 0) or 0)
    abstained = int(performance_summary.get("repetitions_abstained", 0) or 0)

    report = {
        "recommendation_status": (
            "통증 또는 비정상적인 불편감 보고로 휴식 추천 보류" if pain_reported
            else "분석 품질 부족 또는 촬영 조건 경고로 휴식 추천 보류"
            if rest_result.get("recommended_rest_sec") is None
            else "초기 프로토타입 규칙에 따른 임시 휴식 추천"
        ),
        "feedback": feedback,
        "session": {
            "analysis_unit": "one_set",
            "rpe": int(rpe),
            "pain_reported": bool(pain_reported),
            "repetitions_in_set": int(len(reps_input)),
        },
        "session_history": {
            "status": "운동 종료 시 finalize_workout()에서 처리",
            "note": "세트별 분석 함수는 DB 기록을 읽거나 저장하지 않습니다.",
        },
        "input_csv": None,
        "baseline_profile": profile_source,
        "baseline": profile,
        "performance": performance_summary,
        "quality_summary": {
            "total": total,
            "evaluated": evaluated,
            "caution": caution,
            "abstained": abstained,
        },
        "fatigue": fatigue_result,
        "rest_recommendation": rest_result,
        "set_recommendation": None,
        "capture_warnings": capture_warnings,
        "artifacts": {},
        "rep_scores": rep_scores,
        "global_note": (
            "세트별 분석 점수와 휴식 추천은 초기 프로젝트 휴리스틱입니다. "
            "생리학적 피로도, 부상 위험, 이상적인 자세를 진단하지 않습니다."
        ),
    }
    return _json_safe(report)


def analyze_set(
    reps: list[dict],
    profile: dict | None,
    rpe: int,
    *,
    pain_reported: bool = False,
) -> dict:
    """Analyze one completed set in the exact data shape expected by backend.

    `reps` is the list of Role-1 repetition dictionaries (e.g. CSV rows).
    `profile=None` selects default_profile(). next_target_reps is reserved and
    always None in this version.
    """
    if isinstance(rpe, bool) or not _finite(rpe) or not 1 <= float(rpe) <= 10:
        raise ValueError("rpe must be a number between 1 and 10.")
    if not isinstance(pain_reported, bool):
        raise TypeError("pain_reported must be bool.")

    df = _reps_to_dataframe(reps)
    used_profile = default_profile() if profile is None else deepcopy(profile)
    profile_source = "default_profile" if profile is None else "user_profile"

    if not isinstance(used_profile, dict) or "features" not in used_profile:
        raise ValueError("profile must have the same structure as build_baseline_from_reps().")

    with tempfile.TemporaryDirectory(prefix="formfit_set_") as temp_dir:
        input_path = Path(temp_dir) / "set_reps.csv"
        df.to_csv(input_path, index=False, encoding="utf-8-sig")
        per_rep, performance_summary = analyze_repetitions(input_path, used_profile)
        capture_warnings = compare_capture_conditions(used_profile, input_path)

    change_score = performance_summary.get("performance_change_score")
    fatigue_result = estimate_fatigue(change_score, int(rpe))

    insufficient_personal_baseline = (
        profile_source == "user_profile"
        and int(used_profile.get("baseline_reps", 0) or 0) < MIN_BASELINE_REPS
    )
    all_reps_abstained = int(performance_summary.get("repetitions_evaluated", 0) or 0) == 0
    allow_rest = (
        not pain_reported
        and not all_reps_abstained
        and not insufficient_personal_baseline
        and not capture_warnings
        and fatigue_result.get("score") is not None
    )
    rest_result = recommend_rest(
        fatigue_result.get("score"),
        allow_recommendation=allow_rest,
    )

    report = _make_report(
        per_rep=per_rep,
        performance_summary=performance_summary,
        profile=used_profile,
        fatigue_result=fatigue_result,
        rest_result=rest_result,
        capture_warnings=capture_warnings,
        rpe=int(rpe),
        pain_reported=pain_reported,
        profile_source=profile_source,
        reps_input=df,
    )
    return {
        "rest_sec": rest_result.get("recommended_rest_sec"),
        "change_score": change_score,
        "next_target_reps": None,
        "report": report,
    }


def _extract_set_metrics(set_result: dict) -> dict:
    report = set_result.get("report") or {}
    performance = report.get("performance") or {}
    fatigue = report.get("fatigue") or {}
    quality = report.get("quality_summary") or {}

    change = set_result.get("change_score")
    if not _finite(change):
        change = performance.get("performance_change_score")

    trend_data = performance.get("within_set_trend") or {}
    trend_score = trend_data.get("score") if trend_data.get("available") else None

    total = quality.get("total", performance.get("repetitions_total", len(report.get("rep_scores") or [])))
    evaluated = quality.get("evaluated", performance.get("repetitions_evaluated", 0))
    caution = quality.get("caution", performance.get("repetitions_caution", 0))
    abstained = quality.get("abstained", performance.get("repetitions_abstained", 0))

    return {
        "change_score": float(change) if _finite(change) else None,
        "fatigue_score": float(fatigue["score"]) if _finite(fatigue.get("score")) else None,
        "rpe": float(fatigue["subjective_input"]) if _finite(fatigue.get("subjective_input")) else (
            float((report.get("session") or {}).get("rpe"))
            if _finite((report.get("session") or {}).get("rpe")) else None
        ),
        "within_set_trend_score": float(trend_score) if _finite(trend_score) else None,
        "trend_available": bool(trend_data.get("available")) and _finite(trend_score),
        "repetitions_total": int(total or 0),
        "repetitions_evaluated": int(evaluated or 0),
        "repetitions_caution": int(caution or 0),
        "repetitions_abstained": int(abstained or 0),
        "capture_warnings": list(report.get("capture_warnings") or []),
        "pain_reported": bool((report.get("session") or {}).get("pain_reported", False)),
        "quality_ok": (
            _finite(change)
            and int(caution or 0) == 0
            and int(abstained or 0) == 0
            and int(evaluated or 0) > 0
        ),
        "rest_sec": set_result.get("rest_sec"),
    }


def _history_to_frame(history: list[dict], user_id: str) -> pd.DataFrame:
    if not isinstance(history, list):
        raise TypeError("history must be a list of session dictionaries.")
    rows: list[dict] = []
    for item in history:
        if not isinstance(item, dict):
            continue
        # Also accept a wrapper object if the backend stores the returned
        # workout_record under a named key.
        candidate = item.get("workout_record") if isinstance(item.get("workout_record"), dict) else item
        item_user = candidate.get("user_id")
        if item_user is not None and str(item_user) != str(user_id):
            continue
        row = {column: candidate.get(column) for column in HISTORY_COLUMNS}
        rows.append(row)

    frame = pd.DataFrame(rows, columns=HISTORY_COLUMNS)
    if not frame.empty:
        frame["_input_order"] = range(len(frame))
        if "session_date" in frame.columns:
            parsed = pd.to_datetime(frame["session_date"], errors="coerce", utc=True)
            frame["_sort_date"] = parsed
            # When every record has a parseable date, sort chronologically.
            if parsed.notna().all():
                frame = frame.sort_values(["_sort_date", "_input_order"])
        frame = frame.drop(columns=[c for c in ("_input_order", "_sort_date") if c in frame.columns])
        frame = frame.reset_index(drop=True)
    return frame


def finalize_workout(
    set_results: list[dict],
    history: list[dict],
    *,
    user_id: str = "default",
    completed_sets: int | None = None,
    planned_sets: int | None = None,
    max_sets: int = 3,
    pain_reported: bool = False,
    session_id: str | None = None,
    session_date: str | None = None,
) -> dict:
    """Aggregate this workout's set analyses and suggest the next workout sets.

    Aggregation policy (conservative):
    - performance change score: maximum among sets (worst set is not hidden)
    - fatigue score / RPE: maximum among sets (peak effort)
    - within-set trend: maximum among available set scores; stable progression
      requires a trend score for every analyzed set
    - repetition quality counts: summed over all sets

    `planned_sets` is optional. If omitted, the analyzed completed-set count is
    used as the current set-count reference; this does not reveal whether the
    user stopped before a separately planned target.
    """
    if not isinstance(set_results, list) or not set_results:
        raise ValueError("set_results must contain at least one analyze_set() result.")
    if not isinstance(history, list):
        raise TypeError("history must be a list of session dictionaries.")
    if not user_id or not str(user_id).strip():
        raise ValueError("user_id must not be empty.")
    if isinstance(max_sets, bool) or int(max_sets) < 1:
        raise ValueError("max_sets must be at least 1.")
    if planned_sets is not None and int(planned_sets) < 1:
        raise ValueError("planned_sets must be at least 1 when supplied.")
    if completed_sets is not None and int(completed_sets) < 0:
        raise ValueError("completed_sets cannot be negative.")
    if not isinstance(pain_reported, bool):
        raise TypeError("pain_reported must be bool.")

    set_metrics = [_extract_set_metrics(item) for item in set_results]
    change_values = [m["change_score"] for m in set_metrics if m["change_score"] is not None]
    fatigue_values = [m["fatigue_score"] for m in set_metrics if m["fatigue_score"] is not None]
    rpe_values = [m["rpe"] for m in set_metrics if m["rpe"] is not None]
    trend_values = [m["within_set_trend_score"] for m in set_metrics if m["within_set_trend_score"] is not None]

    # Maximum is intentionally conservative for progression decisions:
    # e.g. 10, 25, 50 -> the session score is 50, not the average 28.
    session_change = max(change_values) if change_values else None
    average_change = float(np.mean(change_values)) if change_values else None
    median_change = float(np.median(change_values)) if change_values else None
    last_change = next(
        (m["change_score"] for m in reversed(set_metrics) if m["change_score"] is not None),
        None,
    )

    session_fatigue = max(fatigue_values) if fatigue_values else None
    peak_rpe = max(rpe_values) if rpe_values else None
    all_trends_available = len(trend_values) == len(set_metrics) and len(set_metrics) > 0
    session_trend = max(trend_values) if all_trends_available else None

    repetitions_total = sum(m["repetitions_total"] for m in set_metrics)
    repetitions_evaluated = sum(m["repetitions_evaluated"] for m in set_metrics)
    repetitions_caution = sum(m["repetitions_caution"] for m in set_metrics)
    repetitions_abstained = sum(m["repetitions_abstained"] for m in set_metrics)

    capture_warnings = sorted({
        warning for metric in set_metrics for warning in metric["capture_warnings"]
    })
    pain_from_sets = any(m["pain_reported"] for m in set_metrics)
    workout_pain = bool(pain_reported or pain_from_sets)

    current_completed_sets = (
        int(completed_sets) if completed_sets is not None else len(set_results)
    )
    if current_completed_sets <= 0:
        raise ValueError("completed_sets must be positive for workout finalization.")
    if current_completed_sets != len(set_results):
        raise ValueError(
            "completed_sets must equal len(set_results): each set result represents one set whose analysis has completed."
        )

    plan_source = "backend_input" if planned_sets is not None else "inferred_from_completed_sets"
    current_plan = int(planned_sets) if planned_sets is not None else current_completed_sets
    current_plan = max(1, min(int(max_sets), current_plan))

    performance_summary = {
        "repetitions_total": repetitions_total,
        "repetitions_evaluated": repetitions_evaluated,
        "repetitions_caution": repetitions_caution,
        "repetitions_abstained": repetitions_abstained,
        "performance_change_score": round(session_change, 2) if session_change is not None else None,
        "set_change_score_aggregation": {
            "method": "maximum",
            "values": [round(v, 2) for v in change_values],
            "mean": round(average_change, 2) if average_change is not None else None,
            "median": round(median_change, 2) if median_change is not None else None,
            "last": round(last_change, 2) if last_change is not None else None,
            "reason": "세트 중 가장 큰 수행 변화가 평균에 가려지지 않도록 최대값을 사용합니다.",
        },
        "within_set_trend": {
            "available": all_trends_available,
            "score": round(session_trend, 2) if session_trend is not None else None,
            "aggregation_method": "maximum",
            "values": [round(v, 2) for v in trend_values],
        },
    }

    fatigue_result = {
        "score": round(session_fatigue, 2) if session_fatigue is not None else None,
        "subjective_input": round(peak_rpe, 2) if peak_rpe is not None else None,
        "aggregation_method": "maximum",
        "per_set_scores": [round(v, 2) for v in fatigue_values],
        "note": "세트별 피로 관련 점수와 RPE 중 최고값을 세션 대표값으로 사용한 임시 집계입니다.",
    }

    all_sets_quality_ok = (
        len(set_metrics) == len(set_results)
        and all(metric["quality_ok"] for metric in set_metrics)
        and len(change_values) == len(set_metrics)
        and repetitions_evaluated >= 3
    )
    if not all_trends_available:
        all_sets_quality_ok = False

    record = build_session_record(
        user_id=str(user_id),
        session_id=session_id or str(uuid.uuid4()),
        session_date=session_date,
        planned_sets=current_plan,
        completed_sets=current_completed_sets,
        performance_summary=performance_summary,
        fatigue_result=fatigue_result,
        capture_warnings=capture_warnings,
        pain_reported=workout_pain,
    )
    record.update({
        "planned_sets_source": plan_source,
        "set_results_count": len(set_results),
        "performance_change_score_mean": round(average_change, 2) if average_change is not None else None,
        "performance_change_score_median": round(median_change, 2) if median_change is not None else None,
        "performance_change_score_last": round(last_change, 2) if last_change is not None else None,
        "within_set_trend_all_sets_available": bool(all_trends_available),
        "quality_ok": bool(all_sets_quality_ok),
        "aggregation_method": {
            "performance_change_score": "max",
            "fatigue_score": "max",
            "rpe": "max",
            "within_set_trend_score": "max (requires all set trends)",
            "repetition_counts": "sum",
        },
        "aggregation_note": (
            "세트별 최대 수행 변화·최대 피로/RPE·최대 세트 내 추세를 세션 대표값으로 사용합니다. "
            "평균·중앙값·마지막 세트 값도 보조 정보로 보존합니다."
        ),
    })

    past_history = _history_to_frame(history, str(user_id))
    # The returned record is designed to be stored by the server and sent back
    # as one element in `history` on the next workout.
    current_row = pd.DataFrame([{c: record.get(c) for c in HISTORY_COLUMNS}])
    if past_history.empty:
        combined_history = current_row
    else:
        combined_history = pd.concat(
            [past_history, current_row],
            ignore_index=True,
        )
    if not combined_history.empty and "session_date" in combined_history.columns:
        parsed = pd.to_datetime(combined_history["session_date"], errors="coerce", utc=True)
        if parsed.notna().all():
            combined_history = combined_history.assign(_date_sort=parsed).sort_values("_date_sort").drop(columns="_date_sort").reset_index(drop=True)

    set_recommendation = recommend_sets_from_history(
        combined_history,
        current_planned_sets=current_plan,
        current_subjective_fatigue=peak_rpe,
        current_performance_score=session_change,
        current_quality_ok=all_sets_quality_ok,
        current_capture_warning=bool(capture_warnings),
        current_pain_reported=workout_pain,
        max_sets=int(max_sets),
    )
    record["next_workout_recommended_sets"] = set_recommendation.get("recommended_sets")
    record["next_workout_set_status"] = set_recommendation.get("status")

    return _json_safe({
        "workout_record": record,
        "next_workout_set_recommendation": set_recommendation,
        "aggregation": {
            "set_count_analyzed": len(set_results),
            "completed_sets_used": current_completed_sets,
            "planned_sets_used": current_plan,
            "planned_sets_source": plan_source,
            "performance_change_score": performance_summary["performance_change_score"],
            "performance_change_score_mean": performance_summary["set_change_score_aggregation"]["mean"],
            "performance_change_score_median": performance_summary["set_change_score_aggregation"]["median"],
            "performance_change_score_last": performance_summary["set_change_score_aggregation"]["last"],
            "fatigue_score": fatigue_result["score"],
            "rpe": fatigue_result["subjective_input"],
            "within_set_trend_score": performance_summary["within_set_trend"]["score"],
            "within_set_trend_available_for_all_sets": all_trends_available,
            "repetitions_total": repetitions_total,
            "repetitions_evaluated": repetitions_evaluated,
            "repetitions_caution": repetitions_caution,
            "repetitions_abstained": repetitions_abstained,
            "quality_ok": all_sets_quality_ok,
            "capture_warnings": capture_warnings,
            "pain_reported": workout_pain,
        },
        "note": (
            "운동 기록을 서버 DB에 저장한 뒤, 다음 운동 호출 시 workout_record를 history에 포함하세요. "
            "planned_sets를 전달하지 않으면 이번 운동에서 분석이 끝난 세트 수를 현재 세트 기준으로 사용합니다."
        ),
    })
