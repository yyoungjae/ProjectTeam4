"""Generate cautious, explainable Formfit workout feedback from v2 analysis.

This is a project prototype, not a clinical tool or individualized exercise
prescription. Set-count rules are configurable heuristics and require testing.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


def _finite(value: Any) -> bool:
    try:
        return value is not None and math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def _feature_stat(profile: dict, feature: str, key: str) -> float | None:
    value = profile.get("features", {}).get(feature, {}).get(key)
    return float(value) if _finite(value) else None


def _median_valid(df: pd.DataFrame, column: str) -> float | None:
    if column not in df.columns:
        return None
    values = pd.to_numeric(df[column], errors="coerce").replace([np.inf, -np.inf], np.nan).dropna()
    return float(values.median()) if not values.empty else None


def _posture_feedback(
    per_rep: pd.DataFrame,
    profile: dict,
    capture_warnings: list[str],
    performance_summary: dict | None = None,
) -> list[dict]:
    """Create feedback only for metrics the current Role-1 schema measures."""
    if capture_warnings:
        return [{
            "priority": "high",
            "status": "촬영 조건 확인 필요",
            "metric": "recording_setup",
            "observation": "기준 영상과 현재 영상의 주요 분포 차이가 커서 자세 편차를 확정적으로 해석하지 않습니다.",
            "suggestion": "카메라의 높이·거리·방향, 사용자와 카메라 사이의 위치, 스쿼트 수행 조건을 맞춘 뒤 다시 촬영해 비교하세요.",
            "reasons": capture_warnings,
        }]

    if per_rep.empty:
        return [{
            "priority": "high",
            "status": "분석 보류",
            "metric": "all",
            "observation": "분석 가능한 반복 데이터가 없습니다.",
            "suggestion": "영상과 관절 검출 결과를 확인한 뒤 다시 분석하세요.",
        }]

    if "quality_status" in per_rep.columns:
        usable = per_rep[per_rep["quality_status"].isin(["evaluated", "caution"])].copy()
    else:
        usable = per_rep.copy()
    if usable.empty:
        return [{
            "priority": "high",
            "status": "분석 보류",
            "metric": "all",
            "observation": "유효한 자세 특징값이 부족합니다.",
            "suggestion": "전신과 주요 관절이 화면에 들어오도록 촬영 환경을 조정한 뒤 다시 분석하세요.",
        }]

    # A literature-based default profile has no sample-derived personal values.
    # It may only describe where the measured knee depth sits relative to the
    # selected depth corridor; it must not generate trunk/tempo prescriptions.
    if profile.get("profile_type") == "literature_depth_reference":
        target = profile.get("depth_target") or {}
        lower = target.get("min_internal_angle_deg")
        upper = target.get("max_internal_angle_deg")
        angle = _median_valid(usable, "min_knee_angle")
        if angle is None or not (_finite(lower) and _finite(upper)):
            return [{
                "priority": "high",
                "status": "깊이 분석 보류",
                "metric": "min_knee_angle",
                "observation": "최저점 무릎 각도 또는 기본 깊이 참고 범위를 확인할 수 없습니다.",
                "suggestion": "측면 촬영 상태와 무릎 관절 검출 결과를 확인한 뒤 다시 분석하세요.",
            }]

        counts = (performance_summary or {}).get("depth_target", {}).get("counts", {})
        if angle > float(upper):
            observation = (
                f"최저점 무릎 관절 내각 중앙값은 {angle:.1f}°로, "
                f"선택된 기본 참고 범위({float(lower):.0f}~{float(upper):.0f}°)보다 얕은 구간에 해당합니다."
            )
            suggestion = (
                "이 범위는 일반 참고 구간이며 더 깊게 내려가야 한다는 처방은 아닙니다. "
                "사용자가 의도한 운동 깊이인지, 기준 영상과 카메라 위치가 같은지 확인하세요. "
                "통증이나 불편감이 있으면 깊이를 억지로 늘리지 마세요."
            )
            status = "기본 참고 범위보다 얕게 관찰됨"
        elif angle < float(lower):
            observation = (
                f"최저점 무릎 관절 내각 중앙값은 {angle:.1f}°로, "
                f"선택된 기본 참고 범위({float(lower):.0f}~{float(upper):.0f}°)보다 깊은 구간에 해당합니다."
            )
            suggestion = (
                "참고 범위보다 깊다는 사실만으로 잘못된 자세나 위험을 뜻하지 않습니다. "
                "운동 목표와 본인이 편안하게 통제할 수 있는 가동 범위에 맞는지 확인하세요."
            )
            status = "기본 참고 범위보다 깊게 관찰됨"
        else:
            observation = (
                f"최저점 무릎 관절 내각 중앙값은 {angle:.1f}°로, "
                f"선택된 기본 참고 범위({float(lower):.0f}~{float(upper):.0f}°) 안에 있습니다."
            )
            suggestion = (
                "현재 측정값은 기본 깊이 참고 범위 안에 있습니다. 이 결과가 이상적인 자세, "
                "완벽한 동작 또는 부상 위험이 없음을 의미하지는 않습니다."
            )
            status = "기본 깊이 참고 범위 내"

        advice = [{
            "priority": "info" if lower <= angle <= upper else "low",
            "status": status,
            "metric": "min_knee_angle",
            "current_median_deg": round(angle, 2),
            "reference_min_internal_angle_deg": float(lower),
            "reference_max_internal_angle_deg": float(upper),
            "counts": counts,
            "observation": observation,
            "suggestion": suggestion,
            "note": "기본 프로필은 무릎 깊이만 참고 범위와 비교하며 상체 기울기·템포의 보편적 기준은 판단하지 않습니다.",
        }]
        if "quality_status" in usable.columns and (usable["quality_status"] == "caution").any():
            advice.append({
                "priority": "low",
                "status": "일부 깊이 측정 품질 주의",
                "metric": "data_quality",
                "observation": "일부 반복의 무릎 유효 프레임 비율을 확인할 수 없거나 낮습니다.",
                "suggestion": "해당 반복은 참고용으로 보고, 촬영 환경 및 무릎 관절 검출 상태를 확인하세요.",
            })
        return advice

    advice: list[dict] = []

    # ROM is a range-of-motion proxy defined by Role-1 as start_angle - min_knee_angle.
    rom = _median_valid(usable, "range_of_motion")
    rom_lower = _feature_stat(profile, "range_of_motion", "reference_lower")
    rom_base = _feature_stat(profile, "range_of_motion", "median")
    if rom is not None and rom_lower is not None and rom < rom_lower:
        drop_pct = ((rom_base - rom) / rom_base * 100.0) if rom_base and rom_base > 0 else None
        advice.append({
            "priority": "medium",
            "status": "개인 기준보다 낮음",
            "metric": "range_of_motion",
            "current_median": round(rom, 2),
            "personal_median": round(rom_base, 2) if rom_base is not None else None,
            "reference_lower": round(rom_lower, 2),
            "change_pct": round(drop_pct, 1) if drop_pct is not None else None,
            "observation": "이번 영상의 가동 범위가 초기 개인 기준 구간보다 작게 측정되었습니다.",
            "suggestion": "먼저 촬영 위치와 시작 자세가 기준 영상과 같은지 확인하세요. 조건이 같다면 통증이 없는 편안한 범위에서 반복마다 하강 깊이를 일정하게 유지해 보세요. 기준보다 더 깊게 내려가도록 억지로 움직이지 마세요.",
        })

    torso = _median_valid(usable, "bottom_torso_angle")
    torso_upper = _feature_stat(profile, "bottom_torso_angle", "reference_upper")
    torso_base = _feature_stat(profile, "bottom_torso_angle", "median")
    if torso is not None and torso_upper is not None and torso > torso_upper:
        advice.append({
            "priority": "medium",
            "status": "개인 기준보다 큼",
            "metric": "bottom_torso_angle",
            "current_median": round(torso, 2),
            "personal_median": round(torso_base, 2) if torso_base is not None else None,
            "reference_upper": round(torso_upper, 2),
            "observation": "최저점에서 측정한 상체 기울기가 초기 개인 기준 구간보다 크게 나타났습니다.",
            "suggestion": "측면 카메라 위치가 기준 영상과 같은지 먼저 확인하세요. 조건이 동일하다면 무리하게 상체를 세우기보다, 통증 없는 범위에서 반복마다 상체 기울기가 급격히 달라지지 않는지 확인해 보세요.",
        })

    ascent = _median_valid(usable, "ascent_duration_sec")
    ascent_upper = _feature_stat(profile, "ascent_duration_sec", "reference_upper")
    ascent_base = _feature_stat(profile, "ascent_duration_sec", "median")
    if ascent is not None and ascent_upper is not None and ascent > ascent_upper:
        advice.append({
            "priority": "low",
            "status": "기준보다 길게 측정됨",
            "metric": "ascent_duration_sec",
            "current_median": round(ascent, 2),
            "personal_median": round(ascent_base, 2) if ascent_base is not None else None,
            "reference_upper": round(ascent_upper, 2),
            "observation": "상승 구간에 걸린 시간이 개인 기준 구간보다 길게 측정되었습니다.",
            "suggestion": "급하게 일어나 속도를 보상하기보다, 통제 가능한 범위에서 동작 속도를 일정하게 유지하세요. 피로감이나 불편감이 크다면 추가 세트를 진행하지 말고 회복 상태를 확인하세요.",
        })

    duration = _median_valid(usable, "duration_sec")
    duration_upper = _feature_stat(profile, "duration_sec", "reference_upper")
    duration_base = _feature_stat(profile, "duration_sec", "median")
    if duration is not None and duration_upper is not None and duration > duration_upper:
        advice.append({
            "priority": "low",
            "status": "기준보다 길게 측정됨",
            "metric": "duration_sec",
            "current_median": round(duration, 2),
            "personal_median": round(duration_base, 2) if duration_base is not None else None,
            "reference_upper": round(duration_upper, 2),
            "observation": "스쿼트 1회에 걸린 시간이 개인 기준 구간보다 길게 측정되었습니다.",
            "suggestion": "반복마다 하강과 상승의 속도가 지나치게 달라지는지 확인하고, 편안하고 통제 가능한 속도를 유지하세요.",
        })

    if not advice:
        advice.append({
            "priority": "info",
            "status": "개인 기준 범위와 대체로 유사",
            "metric": "measured_features",
            "observation": "현재 측정 가능한 주요 특징에서 뚜렷한 기준 구간 이탈이 확인되지 않았습니다.",
            "suggestion": "현재의 편안하고 통제 가능한 움직임을 유지하세요. 이 결과가 완벽한 자세나 부상 위험이 없음을 의미하지는 않습니다.",
        })

    if "quality_status" in usable.columns and (usable["quality_status"] == "caution").any():
        advice.append({
            "priority": "low",
            "status": "일부 측정 데이터 품질 주의",
            "metric": "data_quality",
            "observation": "일부 반복에는 측정 지표 누락 또는 프레임 커버리지 주의가 포함되어 있습니다.",
            "suggestion": "해당 반복의 분석 결과는 참고용으로 확인하고, 촬영 환경과 관절 검출 상태를 점검하세요.",
        })

    # Baseline sufficiency is shown as a set-level information message, not as
    # a warning attached to every repetition. It must not change quality_status.
    performance_summary = performance_summary or {}
    baseline_status = performance_summary.get("baseline_status")
    baseline_warnings = performance_summary.get("baseline_warnings") or []
    if baseline_status in {"provisional", "default_reference", "unknown"}:
        advice.append({
            "priority": "info",
            "status": "개인 기준 잠정",
            "metric": "baseline_profile",
            "observation": (
                "현재 비교 기준의 표본 수 또는 개인화 여부가 충분히 확인되지 않았습니다. "
                "반복별 영상 측정 품질과는 별개의 안내입니다."
            ),
            "suggestion": "개인 기준 세트를 추가로 확보하고 촬영 위치·거리·방향을 가능한 한 일정하게 유지한 뒤 기준 프로필을 갱신하세요.",
            "reasons": baseline_warnings,
        })
    return advice


def _set_recommendation(
    performance_summary: dict,
    fatigue_result: dict,
    planned_sets: int,
    capture_warnings: list[str],
    pain_reported: bool,
    stable_sessions_count: int = 0,
    max_sets: int = 3,
) -> dict:
    """Suggest next-session set count using conservative prototype rules.

    The function does not infer total training volume unless the caller supplies
    the current planned set count. Default is a neutral prototype starting point.
    """
    planned_sets = int(max(1, min(max_sets, planned_sets)))
    stable_sessions_count = max(0, int(stable_sessions_count))
    if pain_reported:
        return {
            "recommended_sets": None,
            "current_planned_sets": planned_sets,
            "adjustment": None,
            "status": "운동 진행 권고 보류",
            "reason": "통증 또는 비정상적인 불편감이 보고되어 세트 수를 추천하지 않습니다.",
            "message": "운동을 중단하고 증상이 지속되거나 심하면 적절한 전문가의 평가를 받으세요.",
        }

    score = performance_summary.get("performance_change_score")
    evaluated = int(performance_summary.get("repetitions_evaluated", 0) or 0)
    cautions = int(performance_summary.get("repetitions_caution", 0) or 0)
    abstained = int(performance_summary.get("repetitions_abstained", 0) or 0)
    trend = performance_summary.get("within_set_trend", {}) or {}
    trend_score = trend.get("score") if trend.get("available") else None
    fatigue_score = fatigue_result.get("score")

    hold_reasons: list[str] = []
    if score is None or evaluated < 2:
        hold_reasons.append("수행 변화 점수를 산출할 유효 반복 데이터가 부족합니다.")
    if capture_warnings:
        hold_reasons.append("기준 영상과 현재 영상의 촬영 조건 또는 분포 차이를 먼저 확인해야 합니다.")
    if cautions > 0 or abstained > 0:
        hold_reasons.append("일부 반복에 데이터 품질 주의 또는 평가 보류가 포함되어 있습니다.")
    if fatigue_score is None:
        hold_reasons.append("피로 관련 점수가 산출되지 않았습니다.")

    if hold_reasons:
        return {
            "recommended_sets": planned_sets,
            "current_planned_sets": planned_sets,
            "adjustment": 0,
            "status": "기존 계획 유지(개인화 조정 보류)",
            "reason": " ".join(hold_reasons),
            "message": f"자동으로 세트 수를 늘리거나 줄이지 않고 현재 계획인 {planned_sets}세트를 유지하는 것으로 표시합니다. 실제 진행 여부는 사용자의 회복 상태에 따라 판단하세요.",
        }

    # Conservative prototype rules. Do not automatically progress volume from
    # one apparently stable session; stable results only create a review flag.
    score_value = float(score)
    fatigue_value = float(fatigue_score)
    trend_value = float(trend_score) if _finite(trend_score) else None
    subjective_rating = fatigue_result.get("subjective_input")

    high_subjective_fatigue = (
        _finite(subjective_rating) and float(subjective_rating) >= 8.0
    )
    high_performance_change = (
        score_value >= 60.0 or (trend_value is not None and trend_value >= 60.0)
    )

    progression_review_candidate = (
        score_value <= 15.0
        and fatigue_value <= 35.0
        and _finite(subjective_rating)
        and float(subjective_rating) <= 4.0
        and (trend_value is None or trend_value <= 20.0)
        and cautions == 0 and abstained == 0
    )

    if high_subjective_fatigue:
        recommendation = max(1, planned_sets - 1)
        adjustment = recommendation - planned_sets
        reason = "사용자가 입력한 피로도가 높은 편이어서 다음 운동의 세트 수를 보수적으로 낮추는 임시 규칙을 적용했습니다."
        status = "세트 수 감소 제안" if adjustment < 0 else "세트 증량 보류"
    elif high_performance_change:
        recommendation = planned_sets
        adjustment = 0
        reason = "개인 기준 대비 움직임 변화가 크게 관찰되어 세트 수를 늘리지 않고 현재 계획을 유지하며 자세·촬영 조건을 먼저 확인하도록 했습니다."
        status = "기존 계획 유지(증량 보류)"
    elif progression_review_candidate and stable_sessions_count >= 2:
        recommendation = min(max_sets, planned_sets + 1)
        adjustment = recommendation - planned_sets
        reason = "여러 세션에서 낮은 수행 변화와 낮은 피로 관련 입력이 반복 확인된 것으로 전달되어, 상한 내 1세트 증량 후보를 제시합니다. 주간 총 운동량과 회복 상태를 먼저 확인하세요."
        status = "세트 수 증가 후보" if adjustment > 0 else "최대 세트 유지"
    else:
        recommendation = planned_sets
        adjustment = 0
        if progression_review_candidate:
            reason = "현재 세션에서는 큰 수행 변화가 관찰되지 않았습니다. 다만 안정적인 기록이 여러 세션에서 확인되기 전에는 자동 증량하지 않고 현재 계획을 유지합니다."
            status = "기존 계획 유지(추가 기록 후 증량 검토)"
        else:
            reason = "현재 결과만으로 세트 수를 늘리거나 줄일 근거가 충분하지 않아 기존 계획을 유지합니다."
            status = "기존 계획 유지"

    return {
        "recommended_sets": recommendation,
        "current_planned_sets": planned_sets,
        "adjustment": adjustment,
        "status": status,
        "reason": reason,
        "progression_review_candidate": progression_review_candidate,
        "stable_sessions_count": stable_sessions_count,
        "message": (
            f"다음 운동 세트 수는 {recommendation}세트를 임시 제안합니다. "
            "세트 수 증량은 여러 세션의 안정적인 기록, 주간 운동량 및 회복 상태를 함께 확인한 뒤 검토하세요."
        ),
    }


def generate_feedback(
    per_rep: pd.DataFrame,
    performance_summary: dict,
    baseline_profile: dict,
    fatigue_result: dict,
    rest_result: dict,
    capture_warnings: list[str] | None = None,
    planned_sets: int = 2,
    stable_sessions_count: int = 0,
    pain_reported: bool = False,
) -> dict:
    """Create a structured feedback payload for the frontend/backend."""
    capture_warnings = capture_warnings or []

    if pain_reported:
        posture = [{
            "priority": "high",
            "status": "운동 중단 권고",
            "metric": "user_report",
            "observation": "사용자가 통증 또는 비정상적인 불편감을 보고했습니다.",
            "suggestion": "자세 교정 안내를 이용해 운동을 계속하지 말고 현재 운동을 중단하세요. 증상이 지속되거나 심하면 적절한 전문가의 평가를 받으세요.",
        }]
    else:
        posture = _posture_feedback(
            per_rep, baseline_profile, capture_warnings, performance_summary
        )

    sets = _set_recommendation(
        performance_summary=performance_summary,
        fatigue_result=fatigue_result,
        planned_sets=planned_sets,
        capture_warnings=capture_warnings,
        pain_reported=pain_reported,
        stable_sessions_count=stable_sessions_count,
    )

    if pain_reported:
        rest_feedback = {
            "recommended_rest_sec": None,
            "status": "운동 중단",
            "message": "통증 또는 비정상적인 불편감이 보고되어 다음 세트까지의 휴식 시간 추천을 제공하지 않습니다.",
        }
    elif rest_result.get("recommended_rest_sec") is None:
        rest_feedback = {
            "recommended_rest_sec": None,
            "status": "추천 보류",
            "message": rest_result.get("explanation", "분석 정보가 충분하지 않아 휴식 시간 추천을 보류합니다."),
        }
    else:
        seconds = int(rest_result["recommended_rest_sec"])
        rest_feedback = {
            "recommended_rest_sec": seconds,
            "status": rest_result.get("status", "임시 추천"),
            "message": f"기존 휴식 시간 알고리즘에 따른 임시 권장 휴식 시간은 약 {seconds // 60}분 {seconds % 60}초입니다. 호흡과 불편감이 회복되지 않았다면 시간을 더 두고, 무리해서 다음 세트를 시작하지 마세요.",
            "calculation_note": rest_result.get("note"),
        }

    return {
        "feedback_version": "1.0-prototype",
        "overall_status": "운동 중단" if pain_reported else (
            "촬영 조건 확인 필요" if capture_warnings else "초기 규칙 기반 피드백"
        ),
        "next_session": {
            "sets": sets,
            "basis": "현재 세션의 수행 변화 요약, 데이터 품질, 주관적 피로 관련 입력 및 사용자가 제공한 현재 계획 세트 수",
        },
        "posture_feedback": posture,
        "rest_feedback": rest_feedback,
        "not_assessed": [
            "무릎의 좌우 흔들림 또는 안쪽 붕괴(현재 CSV에 좌우 방향 움직임 지표가 없음)",
            "발바닥 접지, 뒤꿈치 들림, 발 방향(현재 CSV에 해당 특징이 없음)",
            "척추의 해부학적 정렬 또는 부상 위험(2D 상체 기울기만으로 판단할 수 없음)",
        ],
        "limitations": [
            "피드백 규칙과 세트 수 조정 기준은 초기 프로토타입용 임시 휴리스틱이며 검증된 운동 처방이 아닙니다.",
            "개인 기준은 사용자의 초기 관찰 특성이지 이상적인 자세 기준이 아닙니다.",
            "촬영 조건 차이가 감지되면 자세 교정 및 세트 증감 판단을 보수적으로 처리합니다.",
            "현재 영상 데이터만으로 생리학적 피로도나 부상 위험을 진단하지 않습니다.",
        ],
    }


def save_feedback(feedback: dict, output_path: str | Path) -> Path:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(feedback, ensure_ascii=False, indent=2), encoding="utf-8")
    return path
