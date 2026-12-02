"""[2번 담당 자리] 렙 측정값 + 내 기준 + 피로도(RPE) → 휴식 시간, 변화 점수, 피드백.

백엔드는 계산하지 않는다. 건우님 analyze_set() 이 오면 그 함수를 부르고 결과를 그대로 돌려준다.
오기 전까지는 비워 둔다 (프론트는 빈 칸을 숨긴다). DB 접근 금지.
"""


def recommend(
    current: dict,
    baseline_profile: dict | None,
    previous_sets: list[dict],
    rpe: int | None,
) -> dict:
    # TODO(건우님 analyze_set 연결): analyze_set(current["analysis"]["reps"], baseline_profile, rpe)
    return {
        "rest_sec": None,
        "next_target_reps": None,
        "change_score": None,
        "reason": None,
        "personalization_report": None,
    }
