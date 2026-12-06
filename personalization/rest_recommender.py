"""Initial rule-based rest-time recommendation; not a validated prescription."""
from __future__ import annotations
from .config import MIN_REST_SEC, MAX_REST_SEC


def recommend_rest(fatigue_score: float | None, allow_recommendation: bool = True, input_method: str | None = None) -> dict:
    if fatigue_score is None or not allow_recommendation:
        return {
            "recommended_rest_sec": None,
            "configured_min_rest_sec": MIN_REST_SEC,
            "configured_max_rest_sec": MAX_REST_SEC,
            "fatigue_score": None if fatigue_score is None else round(float(fatigue_score), 2),
            "status": "보류",
            "explanation": "분석 품질이 충분하지 않거나 세션 비교에 주의가 필요하여 자동 휴식 시간 추천을 보류했습니다.",
            "note": "휴식 시간 범위와 계산식은 초기 프로토타입용 임시 규칙입니다.",
        }

    score = max(0.0, min(100.0, float(fatigue_score)))
    rest = MIN_REST_SEC + (MAX_REST_SEC - MIN_REST_SEC) * (score / 100.0)
    rest_rounded = int(round(rest / 5.0) * 5)
    rest_rounded = max(MIN_REST_SEC, min(MAX_REST_SEC, rest_rounded))

    if input_method == "subjective_only_literature_default":
        if score < 25:
            explanation = "개인 기준이 없어 영상 기반 수행 변화는 반영하지 않았습니다. 사용자가 입력한 주관적 운동 강도만으로 기본 휴식 범위에 가깝게 계산했습니다."
        elif score < 60:
            explanation = "개인 기준이 없어 영상 기반 수행 변화는 반영하지 않았습니다. 사용자가 입력한 주관적 운동 강도를 바탕으로 임시 휴식 시간을 계산했습니다."
        else:
            explanation = "개인 기준이 없어 영상 기반 수행 변화는 반영하지 않았습니다. 사용자가 입력한 주관적 운동 강도가 높은 편이어서 설정 범위 내 긴 휴식 시간을 계산했습니다."
    elif score < 25:
        explanation = "입력 피로도와 영상상 수행 변화 점수가 낮아 설정된 기본 휴식 범위에 가깝게 계산했습니다."
    elif score < 60:
        explanation = "입력 피로도 또는 영상상 수행 변화가 중간 수준이어서 휴식 시간을 늘려 계산했습니다."
    else:
        explanation = "입력 피로도 또는 영상상 수행 변화가 높은 편이어서 설정된 범위 내 긴 휴식 시간을 계산했습니다."

    return {
        "recommended_rest_sec": rest_rounded,
        "configured_min_rest_sec": MIN_REST_SEC,
        "configured_max_rest_sec": MAX_REST_SEC,
        "fatigue_score": round(score, 2),
        "status": "임시 추천",
        "explanation": explanation,
        "note": "휴식 시간 범위와 계산식은 초기 프로토타입용 임시 규칙이며, 실험 데이터로 검증해야 합니다.",
    }
