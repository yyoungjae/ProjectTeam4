"""Persistent per-user session history and conservative set-count progression.

This module stores one row per analyzed workout session and recommends a
possible set-count adjustment from accumulated history. All progression rules
are prototype heuristics, not validated exercise prescriptions.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import math
import uuid

import pandas as pd

HISTORY_COLUMNS = [
    "user_id",
    "session_id",
    "session_date",
    "planned_sets",
    "completed_sets",
    "completed_sets_source",
    "subjective_fatigue",
    "fatigue_score",
    "performance_change_score",
    "within_set_trend_score",
    "repetitions_total",
    "repetitions_evaluated",
    "repetitions_caution",
    "repetitions_abstained",
    "capture_warning",
    "pain_reported",
    "quality_ok",
    "stable_session",
    "stability_reasons",
    "baseline_status",
    "baseline_reps",
]

# Temporary progression rules. Adjust after mentor review and real-session tests.
MIN_HISTORY_SESSIONS_FOR_REVIEW = 3
MIN_CONSECUTIVE_STABLE_SESSIONS_FOR_INCREASE = 3
MAX_SETS_DEFAULT = 3
MIN_SETS_DEFAULT = 1
STABLE_PERFORMANCE_SCORE_MAX = 15.0
STABLE_TREND_SCORE_MAX = 20.0
STABLE_FATIGUE_SCORE_MAX = 35.0
STABLE_SUBJECTIVE_FATIGUE_MAX = 4.0
HIGH_SUBJECTIVE_FATIGUE_MIN = 8.0
HIGH_PERFORMANCE_SCORE_MIN = 60.0


def _finite(value: Any) -> bool:
    try:
        return value is not None and math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def _as_int(value: Any, default: int = 0) -> int:
    return int(float(value)) if _finite(value) else default


def _as_float(value: Any) -> float | None:
    return float(value) if _finite(value) else None


def _bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return False
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def assess_session_stability(
    *,
    performance_summary: dict,
    fatigue_result: dict,
    capture_warnings: list[str] | None,
    pain_reported: bool,
    completed_sets: int | None,
    planned_sets: int,
) -> tuple[bool, list[str]]:
    """Assess whether this session is suitable as a stable progression record."""
    reasons: list[str] = []
    capture_warnings = capture_warnings or []

    score = _as_float(performance_summary.get("performance_change_score"))
    trend_data = performance_summary.get("within_set_trend") or {}
    trend_score = _as_float(trend_data.get("score")) if trend_data.get("available") else None
    fatigue_score = _as_float(fatigue_result.get("score"))
    subjective = _as_float(fatigue_result.get("subjective_input"))
    evaluated = _as_int(performance_summary.get("repetitions_evaluated"))
    cautions = _as_int(performance_summary.get("repetitions_caution"))
    abstained = _as_int(performance_summary.get("repetitions_abstained"))

    if pain_reported:
        reasons.append("통증 또는 비정상적인 불편감이 보고되었습니다.")
    if capture_warnings:
        reasons.append("촬영 조건 비교 경고가 있습니다.")
    if score is None:
        reasons.append("수행 변화 점수를 계산할 수 없습니다.")
    baseline_status = performance_summary.get("baseline_status")
    if baseline_status != "personal_reference":
        reasons.append(
            "개인 기준 표본이 충분히 확인되지 않아 누적 기록 기반 세트 증량의 안정성 판단을 보류합니다."
        )
    if evaluated < 3:
        reasons.append("안정성 판단에 필요한 평가 가능 반복이 부족합니다(최소 3회).")
    if cautions > 0 or abstained > 0:
        reasons.append("데이터 품질 주의 또는 평가 보류 반복이 포함되어 있습니다.")
    if trend_score is None:
        reasons.append("세트 내 반복 추세를 계산할 수 없습니다.")
    if fatigue_score is None:
        reasons.append("피로 관련 점수를 계산할 수 없습니다.")
    if subjective is None:
        reasons.append("주관적 피로도 입력이 없습니다.")
    if completed_sets is None:
        reasons.append("실제 완료 세트 수가 입력되지 않았습니다.")
    elif completed_sets < planned_sets:
        reasons.append("계획한 세트 수를 모두 완료하지 못했습니다.")

    if score is not None and score > STABLE_PERFORMANCE_SCORE_MAX:
        reasons.append(f"수행 변화 점수가 안정 기준({STABLE_PERFORMANCE_SCORE_MAX:.0f})을 초과했습니다.")
    if trend_score is not None and trend_score > STABLE_TREND_SCORE_MAX:
        reasons.append(f"세트 내 변화 점수가 안정 기준({STABLE_TREND_SCORE_MAX:.0f})을 초과했습니다.")
    if fatigue_score is not None and fatigue_score > STABLE_FATIGUE_SCORE_MAX:
        reasons.append(f"피로 관련 점수가 안정 기준({STABLE_FATIGUE_SCORE_MAX:.0f})을 초과했습니다.")
    if subjective is not None and subjective > STABLE_SUBJECTIVE_FATIGUE_MAX:
        reasons.append(f"주관적 피로도가 안정 기준({STABLE_SUBJECTIVE_FATIGUE_MAX:.0f}/10)을 초과했습니다.")

    stable = len(reasons) == 0
    if stable:
        reasons.append("데이터 품질, 수행 변화, 피로 입력 및 완료 세트 수가 임시 안정 조건을 충족했습니다.")
    return stable, reasons


def build_session_record(
    *,
    user_id: str,
    session_id: str | None,
    session_date: str | None,
    planned_sets: int,
    completed_sets: int | None,
    performance_summary: dict,
    fatigue_result: dict,
    capture_warnings: list[str] | None,
    pain_reported: bool,
) -> dict:
    """Build a CSV-friendly record for one analyzed workout session."""
    if not user_id or not str(user_id).strip():
        raise ValueError("user_id must not be empty")
    if planned_sets < 1:
        raise ValueError("planned_sets must be at least 1")
    if completed_sets is not None and completed_sets < 0:
        raise ValueError("completed_sets cannot be negative")

    session_id = session_id or str(uuid.uuid4())
    session_date = session_date or datetime.now(timezone.utc).isoformat(timespec="seconds")
    stable, reasons = assess_session_stability(
        performance_summary=performance_summary,
        fatigue_result=fatigue_result,
        capture_warnings=capture_warnings,
        pain_reported=pain_reported,
        completed_sets=completed_sets,
        planned_sets=planned_sets,
    )
    trend = performance_summary.get("within_set_trend") or {}
    return {
        "user_id": str(user_id),
        "session_id": str(session_id),
        "session_date": str(session_date),
        "planned_sets": int(planned_sets),
        "completed_sets": completed_sets,
        "completed_sets_source": "user_input" if completed_sets is not None else "missing",
        "subjective_fatigue": _as_float(fatigue_result.get("subjective_input")),
        "fatigue_score": _as_float(fatigue_result.get("score")),
        "performance_change_score": _as_float(performance_summary.get("performance_change_score")),
        "within_set_trend_score": _as_float(trend.get("score")) if trend.get("available") else None,
        "repetitions_total": _as_int(performance_summary.get("repetitions_total")),
        "repetitions_evaluated": _as_int(performance_summary.get("repetitions_evaluated")),
        "repetitions_caution": _as_int(performance_summary.get("repetitions_caution")),
        "repetitions_abstained": _as_int(performance_summary.get("repetitions_abstained")),
        "capture_warning": bool(capture_warnings),
        "pain_reported": bool(pain_reported),
        "quality_ok": (
            _as_int(performance_summary.get("repetitions_caution")) == 0
            and _as_int(performance_summary.get("repetitions_abstained")) == 0
            and _as_int(performance_summary.get("repetitions_evaluated")) >= 3
        ),
        "stable_session": bool(stable),
        "stability_reasons": " | ".join(reasons),
        "baseline_status": performance_summary.get("baseline_status"),
        "baseline_reps": _as_int(performance_summary.get("baseline_reps"), default=-1) if performance_summary.get("baseline_reps") is not None else None,
    }


def load_session_history(path: str | Path, user_id: str | None = None) -> pd.DataFrame:
    """Load session history, returning an empty typed frame when not present."""
    history_path = Path(path)
    if not history_path.exists():
        return pd.DataFrame(columns=HISTORY_COLUMNS)
    df = pd.read_csv(history_path, encoding="utf-8-sig")
    for column in HISTORY_COLUMNS:
        if column not in df.columns:
            df[column] = None
    df = df[HISTORY_COLUMNS].copy()
    if user_id is not None:
        df = df[df["user_id"].astype(str) == str(user_id)].copy()
    if not df.empty:
        df["session_date_sort"] = pd.to_datetime(df["session_date"], errors="coerce", utc=True)
        df = df.sort_values(["session_date_sort", "session_id"], na_position="last")
        df = df.drop(columns=["session_date_sort"]).reset_index(drop=True)
    return df


def save_session_record(path: str | Path, record: dict) -> Path:
    """Insert or replace by (user_id, session_id) to prevent accidental duplicates."""
    history_path = Path(path)
    history_path.parent.mkdir(parents=True, exist_ok=True)
    existing = load_session_history(history_path)
    new_row = pd.DataFrame([{key: record.get(key) for key in HISTORY_COLUMNS}])
    if not existing.empty:
        duplicate = (
            existing["user_id"].astype(str).eq(str(record["user_id"]))
            & existing["session_id"].astype(str).eq(str(record["session_id"]))
        )
        existing = existing.loc[~duplicate].copy()
    if existing.empty:
        combined = new_row.copy()
    else:
        combined = pd.concat([existing, new_row], ignore_index=True)
    combined["session_date_sort"] = pd.to_datetime(combined["session_date"], errors="coerce", utc=True)
    combined = combined.sort_values(["session_date_sort", "user_id", "session_id"], na_position="last")
    combined = combined.drop(columns=["session_date_sort"])
    temp_path = history_path.with_suffix(history_path.suffix + ".tmp")
    combined[HISTORY_COLUMNS].to_csv(temp_path, index=False, encoding="utf-8-sig")
    temp_path.replace(history_path)
    return history_path


def _recent_stable_streak(history: pd.DataFrame) -> int:
    streak = 0
    if history.empty:
        return streak
    # Old history rows without baseline_status are not counted as verified
    # stable sessions after this upgrade. This avoids progressing sets based
    # on records whose personal reference sufficiency is unknown.
    rows = history.to_dict(orient="records")
    for row in reversed(rows):
        if (
            _bool(row.get("stable_session"))
            and row.get("baseline_status") == "personal_reference"
        ):
            streak += 1
        else:
            break
    return streak


def recommend_sets_from_history(
    history: pd.DataFrame,
    *,
    current_planned_sets: int,
    current_subjective_fatigue: float | None,
    current_performance_score: float | None,
    current_quality_ok: bool,
    current_capture_warning: bool,
    current_pain_reported: bool,
    max_sets: int = MAX_SETS_DEFAULT,
    min_sets: int = MIN_SETS_DEFAULT,
) -> dict:
    """Recommend a next-session set count from accumulated session history.

    Increase is only suggested after three consecutive stable sessions with
    explicitly reported completed-set counts. The output is a prototype review
    suggestion, not an automatic exercise prescription.
    """
    current_planned_sets = max(min_sets, min(max_sets, int(current_planned_sets)))
    if current_pain_reported:
        return {
            "recommended_sets": None,
            "current_planned_sets": current_planned_sets,
            "adjustment": None,
            "status": "운동 진행 권고 보류",
            "reason": "통증 또는 비정상적인 불편감이 보고되어 다음 세트 수를 추천하지 않습니다.",
            "message": "운동을 중단하고 증상이 지속되거나 심하면 적절한 전문가의 평가를 받으세요.",
            "history_summary": {"sessions": int(len(history)), "stable_streak": _recent_stable_streak(history)},
        }

    streak = _recent_stable_streak(history)
    recent = history.tail(3).copy() if not history.empty else history
    total_sessions = int(len(history))
    stable_sessions_total = (
        int((history["stable_session"].apply(_bool) & history["baseline_status"].eq("personal_reference")).sum())
        if total_sessions and "baseline_status" in history.columns else 0
    )
    completed_history = (
        pd.to_numeric(recent.get("completed_sets", pd.Series(dtype=float)), errors="coerce")
        .dropna()
        .astype(int)
        .tolist()
    )
    last_completed_sets = completed_history[-1] if completed_history else None
    recent_average_completed_sets = (
        round(sum(completed_history) / len(completed_history), 2)
        if completed_history else None
    )

    # Conservative immediate reduction proposal for high current self-reported fatigue.
    if current_subjective_fatigue is not None and float(current_subjective_fatigue) >= HIGH_SUBJECTIVE_FATIGUE_MIN:
        recommendation = max(min_sets, current_planned_sets - 1)
        return {
            "recommended_sets": recommendation,
            "current_planned_sets": current_planned_sets,
            "adjustment": recommendation - current_planned_sets,
            "status": "세트 수 감소 검토",
            "reason": "이번 운동에서 사용자가 입력한 주관적 피로도가 높아 다음 운동의 세트 수를 보수적으로 조정하는 후보를 제시합니다.",
            "message": f"다음 운동은 {recommendation}세트를 검토할 수 있습니다. 실제 운동 여부와 양은 회복 상태 및 필요 시 전문가 조언을 우선하세요.",
            "history_summary": {
                "sessions": total_sessions,
                "stable_sessions_total": stable_sessions_total,
                "stable_streak": streak,
                "recent_sessions_considered": int(len(recent)),
                "last_completed_sets": last_completed_sets,
                "recent_average_completed_sets": recent_average_completed_sets,
            },
        }

    if not current_quality_ok or current_capture_warning or current_performance_score is None:
        return {
            "recommended_sets": current_planned_sets,
            "current_planned_sets": current_planned_sets,
            "adjustment": 0,
            "status": "기존 계획 유지(기록 기반 조정 보류)",
            "reason": "현재 세션의 분석 품질이 충분하지 않거나 촬영 조건 경고가 있어 누적 기록을 이용한 조정을 보류합니다.",
            "message": f"현재 계획인 {current_planned_sets}세트를 그대로 표시합니다. 이는 운동 진행을 보장하는 의미가 아니며, 분석 조건을 확인해야 합니다.",
            "history_summary": {
                "sessions": total_sessions,
                "stable_sessions_total": stable_sessions_total,
                "stable_streak": streak,
                "recent_sessions_considered": int(len(recent)),
                "last_completed_sets": last_completed_sets,
                "recent_average_completed_sets": recent_average_completed_sets,
            },
        }

    # Two or more recent high-change sessions are a reason not to progress.
    recent_scores = pd.to_numeric(recent.get("performance_change_score", pd.Series(dtype=float)), errors="coerce")
    recent_high_change_count = int((recent_scores >= HIGH_PERFORMANCE_SCORE_MIN).sum()) if len(recent_scores) else 0
    if recent_high_change_count >= 2:
        recommendation = current_planned_sets
        status = "기존 계획 유지(최근 수행 변화 확인 필요)"
        reason = "최근 세션 중 수행 변화 점수가 높은 기록이 반복되어 세트 증량을 제안하지 않습니다. 자세·회복 상태를 먼저 확인하세요."
    elif streak >= MIN_CONSECUTIVE_STABLE_SESSIONS_FOR_INCREASE:
        latest_completed = _as_int(history.iloc[-1].get("completed_sets"), default=-1)
        if latest_completed < 0:
            recommendation = current_planned_sets
            status = "기존 계획 유지(완료 세트 기록 부족)"
            reason = "안정적인 분석 기록은 누적되었지만 실제 완료 세트 수가 기록되지 않아 증량을 판단하지 않습니다."
        else:
            recommendation = min(max_sets, current_planned_sets + 1)
            if recommendation > current_planned_sets:
                status = "세트 수 1세트 증가 검토"
                reason = (
                    f"최근 {streak}개 세션이 임시 안정 조건을 연속 충족했습니다. "
                    "다음 운동에서 1세트 증가를 검토할 수 있지만, 주간 총 운동량과 회복 상태를 먼저 확인하세요."
                )
            else:
                status = "최대 세트 수 유지"
                reason = f"현재 설정한 최대 {max_sets}세트에 도달해 추가 증량을 제안하지 않습니다."
    else:
        recommendation = current_planned_sets
        status = "기록 누적 중(현재 계획 유지)"
        remaining = max(0, MIN_CONSECUTIVE_STABLE_SESSIONS_FOR_INCREASE - streak)
        reason = (
            f"현재 연속 안정 세션은 {streak}회입니다. 세트 증가 검토까지 임시 기준상 "
            f"{remaining}회의 안정 세션이 더 필요합니다."
        )

    return {
        "recommended_sets": recommendation,
        "current_planned_sets": current_planned_sets,
        "adjustment": recommendation - current_planned_sets,
        "status": status,
        "reason": reason,
        "message": f"다음 운동 세트 수 제안은 {recommendation}세트입니다. 운동 목표와 회복 상태를 함께 확인하세요.",
        "history_summary": {
            "sessions": total_sessions,
            "stable_sessions_total": stable_sessions_total,
            "stable_streak": streak,
            "recent_sessions_considered": int(len(recent)),
            "recent_high_change_sessions": recent_high_change_count,
            "last_completed_sets": last_completed_sets,
            "recent_average_completed_sets": recent_average_completed_sets,
            "minimum_stable_streak_for_increase": MIN_CONSECUTIVE_STABLE_SESSIONS_FOR_INCREASE,
        },
        "note": "누적 기록 기반 세트 수 조정은 프로젝트 프로토타입 규칙이며 운동 처방이 아닙니다.",
    }
