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
    """Use personal comparisons only when a personal profile is available."""
    if not baseline_profile or baseline_profile.get("profile_type") == "default_seed_reference":
        return {
            "rest_sec": None,
            "next_target_reps": None,
            "change_score": None,
            "reason": None,
            "personalization_report": {"baseline_profile": "default_profile"},
        }
    if not current["analysis"]["reps"]:
        return {
            "rest_sec": None,
            "next_target_reps": None,
            "change_score": None,
            "reason": None,
            "personalization_report": {},
        }
    result = algorithm.analyze_set(current["analysis"]["reps"], baseline_profile, rpe)
    report = to_jsonable(result["report"])
    return {
        "rest_sec": result["rest_sec"],
        "next_target_reps": result["next_target_reps"],
        "change_score": result["change_score"],
        "reason": (report.get("rest_recommendation") or {}).get("explanation"),
        "personalization_report": report,
    }
