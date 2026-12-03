"""Formfit Role-2 prototype v5 with persistent session-history set progression."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import uuid

from .baseline import build_baseline, save_baseline
from .performance import analyze_repetitions, compare_capture_conditions
from .fatigue import estimate_fatigue
from .rest_recommender import recommend_rest
from .visualization import create_performance_chart
from .config import MIN_BASELINE_REPS
from .feedback import generate_feedback, save_feedback
from .session_history import (
    build_session_record,
    load_session_history,
    recommend_sets_from_history,
    save_session_record,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Formfit personalization and cumulative set recommendation prototype v5"
    )
    parser.add_argument("--baseline", nargs="+", required=True,
                        help="Calibration combined_features CSV(s)")
    parser.add_argument("--input", required=True,
                        help="Current workout-session combined_features CSV")
    parser.add_argument("--fatigue", type=float, default=None,
                        help="Subjective fatigue rating (1-10)")
    parser.add_argument("--planned-sets", type=int, default=2,
                        help="Sets planned for the current workout session")
    parser.add_argument("--completed-sets", type=int, default=None,
                        help="Actual number of completed sets. Required for progression eligibility")
    parser.add_argument("--max-sets", type=int, default=3,
                        help="Prototype upper cap for recommended sets (default: 3)")
    parser.add_argument("--user-id", default="default",
                        help="User/profile identifier used to separate session histories")
    parser.add_argument("--session-id", default=None,
                        help="Stable ID for this workout session. Reuse it when rerunning the same session")
    parser.add_argument("--session-date", default=None,
                        help="Optional ISO date/time for the session (default: current UTC time)")
    parser.add_argument("--history", default="formfit_history/session_history.csv",
                        help="Persistent session-history CSV path")
    parser.add_argument("--pain-reported", action="store_true",
                        help="User reports pain or unusual discomfort")
    parser.add_argument("--allow-capture-warning-recommendation", action="store_true",
                        help="Allow provisional rest recommendation despite capture-shift warning")
    parser.add_argument("--out", default="formfit_output", help="Output directory")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.planned_sets < 1:
        raise SystemExit("--planned-sets must be at least 1")
    if args.completed_sets is not None and args.completed_sets < 0:
        raise SystemExit("--completed-sets cannot be negative")
    if args.max_sets < 1:
        raise SystemExit("--max-sets must be at least 1")

    output_dir = Path(args.out)
    output_dir.mkdir(parents=True, exist_ok=True)

    profile = build_baseline(args.baseline)
    profile_path = save_baseline(profile, output_dir / "personal_baseline.json")

    per_rep, performance_summary = analyze_repetitions(args.input, profile)
    capture_warnings = compare_capture_conditions(profile, args.input)

    video_score = performance_summary["performance_change_score"]
    fatigue_result = estimate_fatigue(video_score, args.fatigue)

    all_reps_abstained = performance_summary["repetitions_evaluated"] == 0
    insufficient_baseline = profile.get("baseline_reps", 0) < MIN_BASELINE_REPS
    capture_warning_blocks = bool(capture_warnings) and not args.allow_capture_warning_recommendation
    allow_rest_recommendation = (
        not args.pain_reported
        and not all_reps_abstained
        and not insufficient_baseline
        and not capture_warning_blocks
        and fatigue_result["score"] is not None
    )
    rest_result = recommend_rest(
        fatigue_result["score"], allow_recommendation=allow_rest_recommendation
    )

    # Persist this session before evaluating the cumulative set progression.
    # A caller should pass the same --session-id when rerunning the same workout;
    # this makes the history write idempotent instead of duplicating a session.
    session_id = args.session_id or str(uuid.uuid4())
    record = build_session_record(
        user_id=args.user_id,
        session_id=session_id,
        session_date=args.session_date,
        planned_sets=args.planned_sets,
        completed_sets=args.completed_sets,
        performance_summary=performance_summary,
        fatigue_result=fatigue_result,
        capture_warnings=capture_warnings,
        pain_reported=args.pain_reported,
    )
    history_path = save_session_record(args.history, record)
    user_history = load_session_history(history_path, user_id=args.user_id)

    current_quality_ok = (
        performance_summary.get("performance_change_score") is not None
        and int(performance_summary.get("repetitions_evaluated", 0) or 0) >= 3
        and int(performance_summary.get("repetitions_caution", 0) or 0) == 0
        and int(performance_summary.get("repetitions_abstained", 0) or 0) == 0
        and not insufficient_baseline
    )
    set_recommendation = recommend_sets_from_history(
        user_history,
        current_planned_sets=args.planned_sets,
        current_subjective_fatigue=args.fatigue,
        current_performance_score=performance_summary.get("performance_change_score"),
        current_quality_ok=current_quality_ok,
        current_capture_warning=bool(capture_warnings),
        current_pain_reported=args.pain_reported,
        max_sets=args.max_sets,
    )

    per_rep_path = output_dir / "rep_performance_analysis.csv"
    per_rep.to_csv(per_rep_path, index=False, encoding="utf-8-sig")
    chart_path = create_performance_chart(
        per_rep, profile, output_dir / "rep_performance_chart.png"
    )

    if args.pain_reported:
        recommendation_status = "사용자 통증/불편감 보고로 운동 진행 및 추천 보류"
    elif all_reps_abstained:
        recommendation_status = "분석 품질 부족으로 평가 및 추천 보류"
    elif insufficient_baseline:
        recommendation_status = f"개인 기준 반복 수 부족({profile.get('baseline_reps', 0)}회); 기준을 추가 확보할 때까지 추천 보류"
    elif performance_summary["performance_change_score"] is None:
        recommendation_status = "세션 종합 점수 계산에 필요한 평가 가능 반복 수 부족으로 추천 보류"
    elif capture_warning_blocks:
        recommendation_status = "촬영 조건 비교 경고로 자동 휴식 추천 보류"
    elif capture_warnings:
        recommendation_status = "촬영 조건 경고가 있으나 사용자가 임시 추천 허용"
    elif performance_summary["repetitions_caution"]:
        recommendation_status = "일부 반복의 품질 주의가 포함된 임시 추천"
    else:
        recommendation_status = "초기 프로토타입 규칙에 따른 임시 추천"

    feedback = generate_feedback(
        per_rep=per_rep,
        performance_summary=performance_summary,
        baseline_profile=profile,
        fatigue_result=fatigue_result,
        rest_result=rest_result,
        capture_warnings=capture_warnings,
        planned_sets=args.planned_sets,
        stable_sessions_count=0,  # v4 uses persisted history instead
        pain_reported=args.pain_reported,
    )
    # Replace the prior single-session set-count rule with accumulated history.
    feedback["next_session"]["sets"] = set_recommendation
    feedback["next_session"]["basis"] = (
        "최근 누적 운동 세션의 안정성, 실제 완료 세트 수, 현재 수행 변화, "
        "사용자 주관적 피로도 및 데이터 품질을 함께 고려한 임시 규칙"
    )
    feedback["next_session"]["session_history"] = {
        "user_id": args.user_id,
        "session_id": session_id,
        "history_path": str(history_path),
        "recorded_sessions": int(len(user_history)),
    }

    feedback_path = save_feedback(feedback, output_dir / "formfit_feedback.json")

    report = {
        "recommendation_status": recommendation_status,
        "feedback": feedback,
        "session": record,
        "session_history": {
            "path": str(history_path),
            "user_id": args.user_id,
            "recorded_sessions": int(len(user_history)),
            "stable_streak": set_recommendation.get("history_summary", {}).get("stable_streak", 0),
        },
        "input_csv": str(Path(args.input)),
        "baseline_profile": str(profile_path),
        "baseline": profile,
        "performance": performance_summary,
        "quality_summary": {
            "total": performance_summary["repetitions_total"],
            "evaluated": performance_summary["repetitions_evaluated"],
            "caution": performance_summary["repetitions_caution"],
            "abstained": performance_summary["repetitions_abstained"],
        },
        "fatigue": fatigue_result,
        "rest_recommendation": rest_result,
        "set_recommendation": set_recommendation,
        "capture_warnings": capture_warnings,
        "artifacts": {
            "per_rep_csv": str(per_rep_path),
            "chart_png": str(chart_path),
            "feedback_json": str(feedback_path),
        },
        "global_note": (
            "누적 세션 기반 세트 조정 규칙, 안정성 임계값, 가중치 및 휴식 시간 계산은 "
            "초기 개발용 휴리스틱이며 검증된 운동 처방이 아닙니다."
        ),
    }
    report_path = output_dir / "formfit_analysis_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n========== FORMFIT 분석 결과 (v4) ==========")
    print(f"사용자 ID: {args.user_id}")
    print(f"세션 ID: {session_id}")
    print(f"누적 기록 세션: {len(user_history)}회")
    print(f"전체 반복: {performance_summary['repetitions_total']}회")
    print(f"평가 가능: {performance_summary['repetitions_evaluated']}회")
    print(f"주의 표시: {performance_summary['repetitions_caution']}회")
    print(f"평가 보류: {performance_summary['repetitions_abstained']}회")
    print(f"수행 변화 점수: {performance_summary['performance_change_score']}")
    print(f"피로 관련 점수: {fatigue_result['score']}")
    print(f"권장 휴식 시간: {rest_result['recommended_rest_sec']}")
    print(f"다음 운동 세트 제안: {set_recommendation['recommended_sets']}")
    print(f"세트 추천 상태: {set_recommendation['status']}")

    if record["stable_session"]:
        print("이번 세션: 안정 조건 충족")
    else:
        print("이번 세션: 안정 세션으로 집계하지 않음")
        for reason in record["stability_reasons"].split(" | "):
            print(f"- {reason}")

    if capture_warnings:
        print("\n[촬영 조건 비교 경고]")
        for warning in capture_warnings:
            print(f"- {warning}")

    print("\n[저장 파일]")
    print(f"- 개인 기준값: {profile_path}")
    print(f"- 반복별 분석: {per_rep_path}")
    print(f"- 반복별 그래프: {chart_path}")
    print(f"- 피드백 JSON: {feedback_path}")
    print(f"- 누적 세션 기록: {history_path}")
    print(f"- 전체 리포트: {report_path}")


if __name__ == "__main__":
    main()
