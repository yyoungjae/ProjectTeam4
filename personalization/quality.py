"""Per-repetition data-quality checks with support for Role-1 v2 feature fields."""
from __future__ import annotations

import math
from typing import Any
import pandas as pd

from .config import (
    MIN_ANALYZED_FRAMES,
    MIN_FRAME_COVERAGE_FOR_ABSTENTION,
    MIN_FRAME_COVERAGE_FOR_CAUTION,
    MIN_VALID_SCORING_FEATURES,
    SCORING_FEATURES,
    MIN_VALID_KNEE_FRAMES_FOR_DEPTH,
)


def _finite(value: Any) -> bool:
    try:
        return value is not None and math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def _ratio(row: pd.Series, ratio_key: str, valid_key: str, total_key: str) -> float | None:
    """Read an explicit validity ratio, or derive it from valid/total counts."""
    value = row.get(ratio_key)
    if _finite(value):
        result = float(value)
        return result if 0.0 <= result <= 1.0 else None

    valid = row.get(valid_key)
    total = row.get(total_key)
    if _finite(valid) and _finite(total) and float(total) > 0:
        result = float(valid) / float(total)
        return result if 0.0 <= result <= 1.0 else None
    return None


def assess_repetition_quality(row: pd.Series) -> dict:
    """Assess measurement completeness, not biomechanical correctness.

    New Role-1 fields (knee_valid_ratio, torso_valid_ratio, valid_*_frames,
    total_rep_frames_*) are preferred. Older feature files fall back to the
    historical analyzed_frames / (descent_frames + ascent_frames) proxy.
    """
    valid_features = [feature for feature in SCORING_FEATURES if _finite(row.get(feature))]
    missing_features = [feature for feature in SCORING_FEATURES if feature not in valid_features]

    knee_ratio = _ratio(
        row, "knee_valid_ratio", "valid_knee_frames", "total_rep_frames_x"
    )
    torso_ratio = _ratio(
        row, "torso_valid_ratio", "valid_torso_frames", "total_rep_frames_y"
    )

    explicit_quality_fields = (
        knee_ratio is not None or torso_ratio is not None
        or "torso_data_available" in row.index
    )

    analyzed = row.get("valid_torso_frames")
    if not _finite(analyzed):
        analyzed = row.get("analyzed_frames")
    analyzed_value = float(analyzed) if _finite(analyzed) else None

    phase_total = None
    # Use the total frame count matching the corresponding sensor/feature stream.
    total_torso = row.get("total_rep_frames_y")
    if _finite(total_torso) and float(total_torso) > 0:
        phase_total = float(total_torso)
    else:
        descent_frames = row.get("descent_frames")
        ascent_frames = row.get("ascent_frames")
        if _finite(descent_frames) and _finite(ascent_frames):
            candidate = float(descent_frames) + float(ascent_frames)
            if candidate > 0:
                phase_total = candidate

    reasons: list[str] = []
    hard_failures: list[str] = []

    if len(valid_features) < MIN_VALID_SCORING_FEATURES:
        hard_failures.append(
            f"분석 핵심 지표가 {len(valid_features)}개만 유효합니다(최소 {MIN_VALID_SCORING_FEATURES}개 필요)."
        )

    if analyzed_value is None or analyzed_value < MIN_ANALYZED_FRAMES:
        hard_failures.append(
            f"유효 상체 분석 프레임이 부족합니다(최소 {MIN_ANALYZED_FRAMES}프레임 필요)."
        )

    torso_available = row.get("torso_data_available")
    torso_unavailable = False
    if isinstance(torso_available, str):
        torso_unavailable = torso_available.strip().lower() in {"false", "0", "0.0", "no", "n"}
    elif torso_available is not None:
        try:
            torso_unavailable = not bool(torso_available)
        except Exception:
            torso_unavailable = False
    if torso_unavailable:
        hard_failures.append("상체 기울기 분석 데이터를 사용할 수 없습니다.")

    # Explicit per-body validity ratios are more informative than a combined
    # frame-count proxy. Both are checked when supplied.
    explicit_ratios = [r for r in (knee_ratio, torso_ratio) if r is not None]
    coverage: float | None = min(explicit_ratios) if explicit_ratios else None
    quality_method = "role1_explicit_validity_ratios"

    if explicit_quality_fields and not explicit_ratios:
        reasons.append("새 품질 컬럼은 있으나 유효 비율을 계산할 값이 부족합니다.")
    elif not explicit_quality_fields:
        analyzed_raw = row.get("analyzed_frames")
        descent_frames = row.get("descent_frames")
        ascent_frames = row.get("ascent_frames")
        if (
            _finite(analyzed_raw) and _finite(descent_frames)
            and _finite(ascent_frames)
        ):
            total = float(descent_frames) + float(ascent_frames)
            if total > 0:
                coverage = min(1.0, float(analyzed_raw) / total)
        quality_method = "legacy_frame_coverage_proxy"

    for label, ratio in (("무릎", knee_ratio), ("상체", torso_ratio)):
        if ratio is not None:
            if ratio < MIN_FRAME_COVERAGE_FOR_ABSTENTION:
                hard_failures.append(
                    f"{label} 유효 프레임 비율이 낮습니다({ratio:.2f})."
                )
            elif ratio < MIN_FRAME_COVERAGE_FOR_CAUTION:
                reasons.append(f"{label} 유효 프레임 비율 확인이 필요합니다({ratio:.2f}).")

    if coverage is not None and not explicit_ratios:
        if coverage < MIN_FRAME_COVERAGE_FOR_ABSTENTION:
            hard_failures.append(f"분석 프레임 커버리지 비율이 낮습니다({coverage:.2f}).")
        elif coverage < MIN_FRAME_COVERAGE_FOR_CAUTION:
            reasons.append(f"분석 프레임 커버리지 비율 확인 필요({coverage:.2f}).")

    if missing_features:
        reasons.append("일부 분석 지표 누락: " + ", ".join(missing_features))

    if coverage is None:
        reasons.append("프레임 유효 비율을 확인할 수 있는 정보가 부족합니다.")

    if hard_failures:
        status = "abstain"
        reasons = hard_failures + reasons
    elif reasons:
        status = "caution"
    else:
        status = "evaluated"

    feature_completeness = len(valid_features) / len(SCORING_FEATURES)
    coverage_component = coverage if coverage is not None else 0.5
    quality_indicator = 100.0 * (0.6 * feature_completeness + 0.4 * coverage_component)

    return {
        "quality_status": status,
        "quality_indicator": round(quality_indicator, 1),
        "valid_scoring_features": len(valid_features),
        "missing_scoring_features": missing_features,
        "analyzed_frames": analyzed_value,
        "phase_frames_total": phase_total,
        "frame_coverage_proxy": round(coverage, 3) if coverage is not None else None,
        "knee_valid_ratio": round(knee_ratio, 3) if knee_ratio is not None else None,
        "torso_valid_ratio": round(torso_ratio, 3) if torso_ratio is not None else None,
        "quality_method": quality_method,
        "quality_reasons": reasons,
        "should_abstain": status == "abstain",
    }



def assess_depth_repetition_quality(row: pd.Series) -> dict:
    """Assess whether the knee-depth measurement can be used.

    This path is used only with the literature-based default profile, which
    evaluates min_knee_angle and intentionally does not grade torso lean, tempo,
    or range_of_motion against population-derived values.
    """
    angle = row.get("min_knee_angle")
    reasons: list[str] = []
    hard_failures: list[str] = []

    if not _finite(angle):
        hard_failures.append("최저점 무릎 각도(min_knee_angle)를 계산할 수 없습니다.")
    else:
        angle_value = float(angle)
        if angle_value < 0.0 or angle_value > 180.0:
            hard_failures.append(
                f"최저점 무릎 각도가 유효 범위(0~180도)를 벗어났습니다({angle_value:.1f}도)."
            )

    ratio = _ratio(
        row, "knee_valid_ratio", "valid_knee_frames", "total_rep_frames_x"
    )
    valid_frames = row.get("valid_knee_frames")
    if not _finite(valid_frames):
        valid_frames = None
    else:
        valid_frames = int(float(valid_frames))

    if valid_frames is not None and valid_frames < MIN_VALID_KNEE_FRAMES_FOR_DEPTH:
        hard_failures.append(
            f"유효 무릎 분석 프레임이 부족합니다(최소 {MIN_VALID_KNEE_FRAMES_FOR_DEPTH}프레임 필요)."
        )

    if ratio is not None:
        if ratio < MIN_FRAME_COVERAGE_FOR_ABSTENTION:
            hard_failures.append(f"무릎 유효 프레임 비율이 낮습니다({ratio:.2f}).")
        elif ratio < MIN_FRAME_COVERAGE_FOR_CAUTION:
            reasons.append(f"무릎 유효 프레임 비율 확인이 필요합니다({ratio:.2f}).")
    else:
        # Legacy feature files do not include knee validity coverage. A finite
        # min_knee_angle can still be displayed, but its data quality is unknown.
        reasons.append("무릎 유효 프레임 비율 정보가 없어 깊이 측정 품질을 완전히 확인할 수 없습니다.")

    if hard_failures:
        status = "abstain"
        reasons = hard_failures + reasons
    elif reasons:
        status = "caution"
    else:
        status = "evaluated"

    return {
        "quality_status": status,
        "quality_indicator": round(ratio * 100.0, 1) if ratio is not None else None,
        "valid_scoring_features": 1 if _finite(angle) else 0,
        "missing_scoring_features": [] if _finite(angle) else ["min_knee_angle"],
        "analyzed_frames": valid_frames,
        "frame_coverage_proxy": round(ratio, 3) if ratio is not None else None,
        "knee_valid_ratio": round(ratio, 3) if ratio is not None else None,
        "quality_method": "literature_depth_knee_measurement",
        "quality_reasons": reasons,
        "should_abstain": status == "abstain",
    }
