"""Combine subjective input and movement-change score, when available."""
from __future__ import annotations
import math
from .config import SUBJECTIVE_FATIGUE_WEIGHT, VIDEO_PERFORMANCE_WEIGHT


def estimate_fatigue(
    performance_change_score: float | None,
    subjective_fatigue: int | float | None,
    *,
    allow_subjective_only: bool = False,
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
        if allow_subjective_only and subjective_score is not None:
            return {
                "score": round(subjective_score, 2),
                "subjective_input": rating,
                "subjective_score": round(subjective_score, 2),
                "performance_change_score": None,
                "method": "subjective_only_literature_default",
                "note": (
                    "개인 기준이 설정되지 않아 영상 기반 개인 수행 변화 점수는 계산하지 않았습니다. "
                    "휴식 시간 계산에는 사용자가 입력한 주관적 운동 강도만 임시로 사용했습니다."
                ),
            }
        return {
            "score": None,
            "subjective_input": rating,
            "subjective_score": round(subjective_score, 2) if subjective_score is not None else None,
            "performance_change_score": None,
            "method": "abstained_due_to_insufficient_video_quality",
            "note": "영상 분석 품질 또는 개인 기준이 충분하지 않아 결합 점수 계산을 보류했습니다. 주관적 입력만으로 자동 추천하지 않습니다.",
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
