"""Per-repetition data-quality checks and abstention decisions."""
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
)


def _finite(value: Any) -> bool:
    try:
        return value is not None and math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def assess_repetition_quality(row: pd.Series) -> dict:
    """Assess whether the current repetition has enough usable information.

    frame_coverage_proxy = analyzed_frames / (descent_frames + ascent_frames).
    This is only a rough completeness proxy: it is not a calibrated model
    confidence and may be affected by how Role-1 counts phases/frames.
    """
    valid_features = [feature for feature in SCORING_FEATURES if _finite(row.get(feature))]
    missing_features = [feature for feature in SCORING_FEATURES if feature not in valid_features]

    analyzed = row.get("analyzed_frames")
    descent_frames = row.get("descent_frames")
    ascent_frames = row.get("ascent_frames")

    analyzed_value = float(analyzed) if _finite(analyzed) else None
    phase_total = (
        float(descent_frames) + float(ascent_frames)
        if _finite(descent_frames) and _finite(ascent_frames)
        else None
    )

    coverage: float | None = None
    if analyzed_value is not None and phase_total is not None and phase_total > 0:
        coverage = min(1.0, analyzed_value / phase_total)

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
    if coverage is not None and coverage < MIN_FRAME_COVERAGE_FOR_ABSTENTION:
        hard_failures.append(
            f"분석 프레임 커버리지 비율이 낮습니다({coverage:.2f})."
        )

    if missing_features:
        reasons.append("일부 분석 지표 누락: " + ", ".join(missing_features))
    if coverage is None:
        reasons.append("프레임 커버리지 계산에 필요한 프레임 수 정보가 부족합니다.")
    elif coverage < MIN_FRAME_COVERAGE_FOR_CAUTION:
        reasons.append(f"프레임 커버리지 비율 확인 필요({coverage:.2f}).")

    if hard_failures:
        status = "abstain"
        reasons = hard_failures + reasons
    elif reasons:
        status = "caution"
    else:
        status = "evaluated"

    # Simple completeness indicator, deliberately not called confidence.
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
        "quality_reasons": reasons,
        "should_abstain": status == "abstain",
    }
