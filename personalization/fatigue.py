"""Combine subjective input and movement-change score, when available."""
from __future__ import annotations
import math
from .config import SUBJECTIVE_FATIGUE_WEIGHT, VIDEO_PERFORMANCE_WEIGHT


def estimate_fatigue(
    performance_change_score: float | None,
    subjective_fatigue: int | float | None,
) -> dict:
    """Return a provisional decision score, not a physiological measurement."""
    if subjective_fatigue is not None:
        rating = float(subjective_fatigue)
        if not math.isfinite(rating) or not 1 <= rating <= 10:
            raise ValueError("subjective_fatigue must be between 1 and 10.")
        subjective_score = (rating - 1.0) / 9.0 * 100.0
    else:
        rating = None
        subjective_score = None

    if performance_change_score is None:
        return {
            "score": None,
            "subjective_input": rating,
            "subjective_score": round(subjective_score, 2) if subjective_score is not None else None,
            "performance_change_score": None,
            "method": "abstained_due_to_insufficient_video_quality",
            "note": "영상 분석 품질이 기준에 미달하여 결합 점수 계산을 보류했습니다. 주관적 입력만으로 휴식 시간을 자동 추천하지 않습니다.",
        }

    performance = max(0.0, min(100.0, float(performance_change_score)))
    if subjective_score is None:
        score = performance
        method = "video_only_provisional"
    else:
        score = subjective_score * SUBJECTIVE_FATIGUE_WEIGHT + performance * VIDEO_PERFORMANCE_WEIGHT
        method = "subjective_plus_video_provisional"

    return {
        "score": round(score, 2),
        "subjective_input": rating,
        "subjective_score": round(subjective_score, 2) if subjective_score is not None else None,
        "performance_change_score": round(performance, 2),
        "method": method,
        "note": "영상 기반 움직임 변화와 주관적 입력을 결합한 초기 프로토타입 점수이며, 생리학적 피로도 측정값은 아닙니다.",
    }
