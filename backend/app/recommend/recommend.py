"""[2번 담당 자리] 렙 측정값 + 내 기준 + 피로도(RPE) → 휴식 시간, 변화 점수, 피드백.

백엔드는 계산하지 않는다. 개인화 모듈의 analyze_set() 을 부르고 결과를 그대로 돌려준다.
DB 접근 금지.
"""

from app.personalization import algorithm
from app.personalization.bridge import to_jsonable


def recommend(
    current: dict,
    baseline_profile: dict | None,
    previous_sets: list[dict],
    rpe: int | None,
) -> dict:
    """baseline_profile 이 None 이면 개인화 코드가 기본 기준으로 계산한다."""
    result = algorithm.analyze_set(current["analysis"]["reps"], baseline_profile, rpe)
    report = to_jsonable(result["report"])
    return {
        "rest_sec": result["rest_sec"],
        "next_target_reps": result["next_target_reps"],
        "change_score": result["change_score"],
        "reason": (report.get("rest_recommendation") or {}).get("explanation"),
        "personalization_report": report,
    }
