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
import time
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
    LITERATURE_DEFAULT_DEPTH_MIN_INTERNAL_DEG,
    LITERATURE_DEFAULT_DEPTH_MAX_INTERNAL_DEG,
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


# Literature-informed default profile. It intentionally contains no sample-user
# medians for timing, torso inclination, or range_of_motion. The only default
# biomechanical reference is a broad, configurable knee-depth corridor.
_EMPTY_DEFAULT_FEATURE_STATS = {
    feature: {
        "count": 0, "median": None, "mean": None, "std": None,
        "mad": None, "iqr": None, "mad_scaled": None, "iqr_scaled": None,
        "robust_spread": None, "reference_lower": None, "reference_upper": None,
        "spread_floor": ROBUST_SPREAD_FLOORS.get(feature, 0.0),
    }
    for feature in BASELINE_FEATURES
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
        "profile_version": 3,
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
    """Return a literature-informed default profile without sample-user medians.

    Team-1 min_knee_angle is an internal hip-knee-ankle angle where full knee
    extension is approximately 180 degrees. Literature reports different
    operational definitions of parallel/moderate squat depth; this profile uses
    a broad 60-90 degree internal-angle corridor for display/classification only.
    It is not a universal ideal, medical threshold, or injury-risk criterion.
    """
    return {
        "profile_version": 3,
        "profile_type": "literature_depth_reference",
        "baseline_reps": 0,
        "source_files": [],
        "statistics_method": "literature-informed knee-depth corridor; no sample-derived default medians",
        "reference_band": (
            f"min_knee_angle internal-angle corridor: "
            f"{LITERATURE_DEFAULT_DEPTH_MIN_INTERNAL_DEG:.0f}-"
            f"{LITERATURE_DEFAULT_DEPTH_MAX_INTERNAL_DEG:.0f} degrees"
        ),
        "features": deepcopy(_EMPTY_DEFAULT_FEATURE_STATS),
        "depth_target": {
            "name": "parallel_moderate_reference",
            "min_internal_angle_deg": LITERATURE_DEFAULT_DEPTH_MIN_INTERNAL_DEG,
            "max_internal_angle_deg": LITERATURE_DEFAULT_DEPTH_MAX_INTERNAL_DEG,
            "angle_convention": "internal_angle_180_full_extension",
            "source_basis": [
                {
                    "citation": "Straub RK, Powers CM. A Biomechanical Review of the Squat Exercise: Implications for Clinical Practice. IJSPT. 2024;19(4):490-501. doi:10.26603/001c.94600.",
                    "use": "medium depth: 90-110 degrees knee flexion; approximately 70-90 degrees when expressed as the project's internal-angle convention (180 - flexion angle)."
                },
                {
                    "citation": "Rojas-Jaramillo A et al. Impact of the deep squat on articular knee joint structures, friend or enemy? A scoping review. Front Sports Act Living. 2024;6:1477796. doi:10.3389/fspor.2024.1477796.",
                    "use": "uses 180 degrees for full extension and describes parallel squat at approximately 60-70 degrees internal knee angle; deep squat at approximately 40-45 degrees."
                },
            ],
            "interpretation": (
                "A broad project reference corridor spanning approximate parallel-to-moderate depth. "
                "The literature uses differing operational definitions; this interval is not a universal ideal or a pass/fail safety threshold."
            ),
        },
        "warnings": [
            "기본 프로필은 특정 팀원의 테스트 CSV에서 추출한 일반화 기준값을 사용하지 않습니다.",
            "기본 프로필은 무릎 깊이 참고 범위만 분류합니다. 상체 기울기, 운동 시간, 가동 범위의 보편적 정답 기준은 제공하지 않습니다.",
            "문헌마다 스쿼트 깊이의 각도 정의와 범위가 다릅니다. 기본 60~90도 범위는 프로젝트 초기 참고 구간이며 사용자 목표에 맞춰 조정해야 합니다.",
            "기본 프로필은 개인 수행 변화 점수를 산출하지 않습니다. 개인화 비교를 원하면 build_baseline_from_reps()로 사용자 기준 세트를 등록하세요.",
        ],
        "notes": [
            "min_knee_angle은 엉덩이-무릎-발목 세 점으로 계산한 관절 내각이며, 완전 신전에서 약 180도입니다.",
            "범위보다 얕거나 깊다는 표시는 선택된 참고 범위와의 차이만 의미하며 잘못된 자세 또는 부상 위험을 뜻하지 않습니다.",
            "상체 기울기는 몸통·정강이 상대 각도, 스탠스, 발 방향 등 여러 요인의 영향을 받으므로 기본 프로필에서 절대 임계값을 두지 않습니다.",
            "RPE 입력만으로 휴식 시간을 계산하는 경우 영상 기반 개인 수행 변화는 반영하지 않습니다.",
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
            else rest_result.get("hold_reason", "휴식 추천 보류")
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
            # Baseline sufficiency is reported separately from per-repetition
            # measurement quality.
            "baseline_status": performance_summary.get("baseline_status"),
            "baseline_reps": performance_summary.get("baseline_reps"),
            "baseline_warnings": performance_summary.get("baseline_warnings", []),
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
    elapsed_before_analysis_sec: float = 0.0,
) -> dict:
    """Analyze one completed set in the exact data shape expected by backend.

    `reps` is the list of Role-1 repetition dictionaries (e.g. CSV rows).
    `profile=None` selects default_profile(). next_target_reps is reserved and
    always None in this version.

    Rest timing:
    - `rest_sec` remains the full recommended rest window measured from set end.
    - `analysis_processing_sec` measures this function's processing time.
    - `elapsed_before_analysis_sec` optionally accounts for time already spent
      after set completion before this function starts (e.g. pre-processing or
      upload time measured by the caller).
    - `remaining_rest_sec` subtracts both elapsed portions from `rest_sec`.

    The frontend should preferably keep its own monotonic timer from the exact
    set-completion moment and recompute the remaining time when this response
    arrives. That also accounts for network transit time, which this function
    cannot observe after returning.
    """
    processing_started_at = time.perf_counter()
    if isinstance(elapsed_before_analysis_sec, bool) or not _finite(elapsed_before_analysis_sec):
        raise ValueError("elapsed_before_analysis_sec must be a finite non-negative number.")
    elapsed_before_analysis_sec = float(elapsed_before_analysis_sec)
    if elapsed_before_analysis_sec < 0:
        raise ValueError("elapsed_before_analysis_sec cannot be negative.")

    if isinstance(rpe, bool) or not _finite(rpe) or not 1 <= float(rpe) <= 10:
        raise ValueError("rpe must be a number between 1 and 10.")
    if not isinstance(pain_reported, bool):
        raise TypeError("pain_reported must be bool.")

    df = _reps_to_dataframe(reps)
    used_profile = default_profile() if profile is None else deepcopy(profile)
    if not isinstance(used_profile, dict) or "features" not in used_profile:
        raise ValueError("profile must have the same structure as build_baseline_from_reps().")
    profile_source = (
        "default_profile"
        if used_profile.get("profile_type") == "literature_depth_reference"
        else "user_profile"
    )

    with tempfile.TemporaryDirectory(prefix="formfit_set_") as temp_dir:
        input_path = Path(temp_dir) / "set_reps.csv"
        df.to_csv(input_path, index=False, encoding="utf-8-sig")
        per_rep, performance_summary = analyze_repetitions(input_path, used_profile)
        capture_warnings = compare_capture_conditions(used_profile, input_path)

    change_score = performance_summary.get("performance_change_score")
    is_literature_default = used_profile.get("profile_type") == "literature_depth_reference"
    fatigue_result = estimate_fatigue(
        change_score, int(rpe), allow_subjective_only=is_literature_default
    )

    baseline_count_value = used_profile.get("baseline_reps")
    insufficient_personal_baseline = (
        profile_source == "user_profile"
        and (
            not _finite(baseline_count_value)
            or int(float(baseline_count_value)) < MIN_BASELINE_REPS
        )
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
        input_method=fatigue_result.get("method"),
    )
    if rest_result.get("recommended_rest_sec") is None:
        if pain_reported:
            rest_result["hold_reason"] = "통증 보고로 휴식 시간 자동 추천 보류"
            rest_result["explanation"] = "통증 또는 비정상적인 불편감이 보고되어 자동 휴식 시간 추천을 보류합니다."
        elif insufficient_personal_baseline:
            rest_result["hold_reason"] = "개인 기준 표본 수 부족으로 휴식 추천 보류"
            rest_result["explanation"] = (
                f"개인 기준 반복 수가 {baseline_count_value if _finite(baseline_count_value) else '확인되지 않음'}회입니다. "
                f"현재 반복의 측정 품질과는 별개로 개인 기준이 충분히 확보되지 않아 휴식 시간 추천을 보류합니다."
            )
        elif capture_warnings:
            rest_result["hold_reason"] = "촬영 조건 확인 필요로 휴식 추천 보류"
            rest_result["explanation"] = "기준 영상과 현재 영상의 촬영 조건 또는 특징 분포 차이를 먼저 확인해야 하므로 휴식 시간 추천을 보류합니다."
        elif all_reps_abstained:
            rest_result["hold_reason"] = "평가 가능한 반복 부족으로 휴식 추천 보류"
            rest_result["explanation"] = "평가 가능한 반복이 없어 휴식 시간 추천을 보류합니다."
        else:
            rest_result["hold_reason"] = "분석 정보 부족으로 휴식 추천 보류"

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

    # Measure the full Role-2 analysis function runtime, including validation,
    # feature processing, scoring, feedback construction, and JSON conversion.
    analysis_processing_sec = max(0.0, time.perf_counter() - processing_started_at)
    analysis_elapsed_sec = elapsed_before_analysis_sec + analysis_processing_sec
    recommended_rest_sec = rest_result.get("recommended_rest_sec")
    remaining_rest_sec = (
        max(0.0, float(recommended_rest_sec) - analysis_elapsed_sec)
        if _finite(recommended_rest_sec)
        else None
    )

    rest_timing = {
        "rest_sec": int(recommended_rest_sec) if _finite(recommended_rest_sec) else None,
        "elapsed_before_analysis_sec": round(elapsed_before_analysis_sec, 3),
        "analysis_processing_sec": round(analysis_processing_sec, 3),
        "analysis_elapsed_sec": round(analysis_elapsed_sec, 3),
        "remaining_rest_sec": round(remaining_rest_sec, 3) if remaining_rest_sec is not None else None,
        "elapsed_basis": (
            "caller_elapsed_plus_analyze_set_runtime"
            if elapsed_before_analysis_sec > 0
            else "analyze_set_runtime_only"
        ),
        "timer_origin": "set_completed_at",
        "note": (
            "rest_sec is the total rest target from set completion. "
            "remaining_rest_sec subtracts the elapsed time known to the backend. "
            "The frontend should recalculate from its own set-completion timer to "
            "also account for network response delay."
        ),
    }

    # Keep legacy rest_recommendation keys intact and add timing fields.
    rest_result.update({
        "total_rest_sec": rest_timing["rest_sec"],
        "elapsed_before_analysis_sec": rest_timing["elapsed_before_analysis_sec"],
        "analysis_processing_sec": rest_timing["analysis_processing_sec"],
        "analysis_elapsed_sec": rest_timing["analysis_elapsed_sec"],
        "remaining_rest_sec": rest_timing["remaining_rest_sec"],
        "elapsed_basis": rest_timing["elapsed_basis"],
        "timer_origin": rest_timing["timer_origin"],
    })
    report["rest_recommendation"] = _json_safe(rest_result)
    report["rest_timing"] = _json_safe(rest_timing)
    report["session"]["elapsed_before_analysis_sec"] = round(elapsed_before_analysis_sec, 3)
    report["session"]["analysis_processing_sec"] = round(analysis_processing_sec, 3)

    return _json_safe({
        "rest_sec": recommended_rest_sec,
        "analysis_processing_sec": analysis_processing_sec,
        "analysis_elapsed_sec": analysis_elapsed_sec,
        "remaining_rest_sec": remaining_rest_sec,
        "change_score": change_score,
        "next_target_reps": None,
        "report": report,
    })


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
    baseline_status = performance.get("baseline_status", quality.get("baseline_status"))
    baseline_reps = performance.get("baseline_reps", quality.get("baseline_reps"))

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
        "baseline_status": baseline_status,
        "baseline_reps": int(baseline_reps) if _finite(baseline_reps) else None,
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

    baseline_statuses = [m.get("baseline_status") for m in set_metrics]
    baseline_reps_values = [m.get("baseline_reps") for m in set_metrics if m.get("baseline_reps") is not None]
    if baseline_statuses and all(status == "personal_reference" for status in baseline_statuses):
        workout_baseline_status = "personal_reference"
    elif "default_reference" in baseline_statuses:
        workout_baseline_status = "default_reference"
    elif "provisional" in baseline_statuses:
        workout_baseline_status = "provisional"
    else:
        workout_baseline_status = "unknown"
    workout_baseline_reps = min(baseline_reps_values) if baseline_reps_values else None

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
        "baseline_status": workout_baseline_status,
        "baseline_reps": workout_baseline_reps,
        "baseline_ready_for_personalization": workout_baseline_status == "personal_reference",
        "baseline_warnings": ([] if workout_baseline_status == "personal_reference" else [
            "이번 운동에 사용된 기준 프로필 중 개인 기준 표본 수 또는 출처가 충분히 확인되지 않은 항목이 있습니다."
        ]),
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
        "baseline_status": workout_baseline_status,
        "baseline_reps": workout_baseline_reps,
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
