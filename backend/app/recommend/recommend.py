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
    elapsed_before_analysis_sec: float = 0.0,
) -> dict:
    """baseline_profile 이 None 이면 개인화 코드가 기본 기준으로 계산한다.

    elapsed_before_analysis_sec: 업로드 시작부터 개인화 함수를 부르기 직전까지 지난 시간(초).
    개인화 함수가 이 시간을 빼서 리포트의 남은 휴식(rest_timing)을 계산한다.
    """
    result = algorithm.analyze_set(
        current["analysis"]["reps"],
        baseline_profile,
        rpe,
        elapsed_before_analysis_sec=elapsed_before_analysis_sec,
    )
    report = to_jsonable(result["report"])
    return {
        "rest_sec": result["rest_sec"],
        "next_target_reps": result["next_target_reps"],
        "change_score": result["change_score"],
        "reason": (report.get("rest_recommendation") or {}).get("explanation"),
        "personalization_report": report,
    }
