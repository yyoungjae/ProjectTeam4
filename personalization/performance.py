"""Compare repetitions with robust personal bands and track within-set changes."""
from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd

from .config import (
    BASELINE_DEVIATION_WEIGHT,
    DURATION_INCREASE_FOR_MAX_SCORE_PCT,
    MIN_REPS_FOR_TREND,
    MIN_EVALUATED_REPS_FOR_SESSION_SCORE,
    MIN_BASELINE_REPS,
    PERFORMANCE_WEIGHTS,
    ROM_DROP_FOR_MAX_SCORE_PCT,
    TORSO_DEVIATION_FOR_MAX_SCORE_DEG,
    TREND_WEIGHTS,
    WITHIN_SET_TREND_WEIGHT,
    ASCENT_INCREASE_FOR_MAX_SCORE_PCT,
    ROM_SETUP_DIFFERENCE_WARNING_PCT,
    TORSO_SETUP_DIFFERENCE_WARNING_DEG,
)
from .io_utils import load_feature_csv
from .quality import assess_repetition_quality, assess_depth_repetition_quality


def _finite(value) -> bool:
    try:
        return value is not None and np.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def _clip_score(value: float, scale: float) -> float:
    if not np.isfinite(value) or scale <= 0:
        return 0.0
    return float(np.clip(value / scale * 100.0, 0.0, 100.0))


def _stat(profile: dict, feature: str, key: str) -> float | None:
    value = profile.get("features", {}).get(feature, {}).get(key)
    return float(value) if _finite(value) else None


def _assess_baseline_status(profile: dict) -> dict:
    """Assess baseline sample sufficiency separately from current-row quality.

    A small or default baseline makes the comparison provisional, but it does
    not mean the current repetition's landmarks/features are low quality.
    """
    raw_count = profile.get("baseline_reps")
    baseline_reps = int(float(raw_count)) if _finite(raw_count) else None
    profile_type = str(profile.get("profile_type", "unknown"))

    if profile_type in {"default_seed_reference", "literature_depth_reference"}:
        status = "default_reference"
        if profile_type == "literature_depth_reference":
            warning = (
                "기본 기준은 문헌을 참고한 무릎 깊이 범위만 제공합니다. "
                "개인 기준 대비 수행 변화나 상체 기울기·운동 시간의 보편 기준은 계산하지 않습니다."
            )
        else:
            warning = (
                "기본 기준은 샘플 사용자 데이터에서 만든 임시 기준입니다. "
                "현재 반복의 영상 품질과는 별개이며, 개인별 비교 결과는 참고용으로 해석하세요."
            )
    elif baseline_reps is None:
        status = "unknown"
        warning = "기준 반복 수 정보가 없어 개인 기준의 충분성을 확인할 수 없습니다."
    elif baseline_reps < MIN_BASELINE_REPS:
        status = "provisional"
        warning = (
            f"개인 기준 반복이 {baseline_reps}회로 적습니다(권장 최소 {MIN_BASELINE_REPS}회). "
            "비교 점수는 계산할 수 있지만 개인 기준의 변동 범위는 잠정적입니다."
        )
    else:
        status = "personal_reference"
        warning = None

    return {
        "baseline_status": status,
        "baseline_reps": baseline_reps,
        "baseline_ready_for_personalization": status == "personal_reference",
        "baseline_warnings": [warning] if warning else [],
    }


def _relative_increase(current: float, baseline: float) -> float:
    return max(0.0, (current - baseline) / baseline * 100.0) if baseline > 0 else 0.0


def _relative_drop(current: float, baseline: float) -> float:
    return max(0.0, (baseline - current) / baseline * 100.0) if baseline > 0 else 0.0


def _score_status(score: float | None) -> str:
    if score is None:
        return "평가 보류"
    if score < 20:
        return "기준 범위와 유사"
    if score < 40:
        return "일부 변화 관찰"
    if score < 65:
        return "변화 확인 필요"
    return "큰 변화 관찰"


def _outside_band_drop(current: float, median: float, lower: float) -> tuple[float, float]:
    raw_drop = _relative_drop(current, median)
    tolerated_drop = _relative_drop(lower, median)
    return raw_drop, max(0.0, raw_drop - tolerated_drop)


def _outside_band_increase(current: float, median: float, upper: float) -> tuple[float, float]:
    raw_increase = _relative_increase(current, median)
    tolerated_increase = _relative_increase(upper, median)
    return raw_increase, max(0.0, raw_increase - tolerated_increase)


def _outside_band_deviation(current: float, median: float, spread: float) -> tuple[float, float]:
    raw_deviation = abs(current - median)
    tolerated = max(0.0, 2.0 * spread)
    return raw_deviation, max(0.0, raw_deviation - tolerated)


def _score_available_components(component_scores: dict[str, float | None]) -> float | None:
    available = {
        name: value for name, value in component_scores.items()
        if value is not None and np.isfinite(value)
    }
    if len(available) < 3:
        return None
    weight_map = {
        "rom_drop": PERFORMANCE_WEIGHTS["rom_drop"],
        "duration_increase": PERFORMANCE_WEIGHTS["duration_increase"],
        "ascent_increase": PERFORMANCE_WEIGHTS["ascent_increase"],
        "torso_deviation": PERFORMANCE_WEIGHTS["torso_deviation"],
    }
    total_weight = sum(weight_map[name] for name in available)
    if total_weight <= 0:
        return None
    return sum(available[name] * weight_map[name] for name in available) / total_weight


def _analyze_literature_depth_repetitions(
    df: pd.DataFrame, profile: dict
) -> tuple[pd.DataFrame, dict]:
    """Evaluate squat depth against a literature-informed, non-personal target.

    This mode deliberately does not manufacture a personal change score from
    sample-user timing/torso values. It only classifies min_knee_angle against
    the selected default depth corridor.
    """
    target = profile.get("depth_target") or {}
    lower = target.get("min_internal_angle_deg")
    upper = target.get("max_internal_angle_deg")
    if not (_finite(lower) and _finite(upper)) or float(lower) >= float(upper):
        raise ValueError("Literature depth profile must define a valid internal-angle interval.")
    lower, upper = float(lower), float(upper)

    rows: list[dict] = []
    for _, row in df.iterrows():
        quality = assess_depth_repetition_quality(row)
        angle = float(row["min_knee_angle"]) if _finite(row.get("min_knee_angle")) else np.nan
        result = {
            "rep_id": int(row["rep_id"]),
            "min_knee_angle": angle,
            "knee_angle_convention": "internal_angle_180_full_extension",
            "depth_target_min_internal_angle_deg": lower,
            "depth_target_max_internal_angle_deg": upper,
            **quality,
        }

        if quality["should_abstain"]:
            result.update({
                "depth_target_status": "평가 보류",
                "depth_target_deviation_deg": np.nan,
                "performance_change_score": np.nan,
                "performance_status": "평가 보류",
            })
        elif angle > upper:
            result.update({
                "depth_target_status": "목표 범위보다 얕음",
                "depth_target_deviation_deg": round(angle - upper, 2),
                "performance_change_score": np.nan,
                "performance_status": "목표 범위보다 얕은 깊이로 관찰됨",
            })
        elif angle < lower:
            result.update({
                "depth_target_status": "목표 범위보다 깊음",
                "depth_target_deviation_deg": round(lower - angle, 2),
                "performance_change_score": np.nan,
                "performance_status": "목표 범위보다 깊은 깊이로 관찰됨",
            })
        else:
            result.update({
                "depth_target_status": "목표 범위 내",
                "depth_target_deviation_deg": 0.0,
                "performance_change_score": np.nan,
                "performance_status": "기본 깊이 참고 범위 내",
            })
        rows.append(result)

    per_rep = pd.DataFrame(rows).sort_values("rep_id").reset_index(drop=True)
    evaluated_count = int(per_rep["quality_status"].isin(["evaluated", "caution"]).sum())
    caution_count = int((per_rep["quality_status"] == "caution").sum())
    abstained_count = int((per_rep["quality_status"] == "abstain").sum())
    valid_depth = per_rep[per_rep["min_knee_angle"].notna() & per_rep["quality_status"].isin(["evaluated", "caution"])]
    counts = {
        "within_target": int((valid_depth["depth_target_status"] == "목표 범위 내").sum()),
        "shallower_than_target": int((valid_depth["depth_target_status"] == "목표 범위보다 얕음").sum()),
        "deeper_than_target": int((valid_depth["depth_target_status"] == "목표 범위보다 깊음").sum()),
        "abstained": abstained_count,
    }
    in_range_pct = (counts["within_target"] / len(valid_depth) * 100.0) if len(valid_depth) else None
    trend = {
        "available": False,
        "repetitions": int(len(valid_depth)),
        "score": None,
        "status": "기본 프로필은 개인별 기준 변화가 아니므로 세트 내 개인 변화 점수를 계산하지 않습니다.",
    }
    summary = {
        "repetitions_total": int(len(per_rep)),
        "repetitions_evaluated": evaluated_count,
        "minimum_evaluated_repetitions_for_session_score": MIN_EVALUATED_REPS_FOR_SESSION_SCORE,
        "repetitions_caution": caution_count,
        "repetitions_abstained": abstained_count,
        "baseline_deviation_score": None,
        "within_set_trend": trend,
        "performance_change_score": None,
        "performance_status": "기본 깊이 목표 구간만 분류(개인 수행 변화 점수 없음)",
        "baseline_status": "default_reference",
        "baseline_reps": 0,
        "baseline_ready_for_personalization": False,
        "baseline_warnings": list(profile.get("warnings") or []),
        "depth_target": {
            "name": target.get("name"),
            "min_internal_angle_deg": lower,
            "max_internal_angle_deg": upper,
            "counts": counts,
            "within_target_pct": round(in_range_pct, 1) if in_range_pct is not None else None,
        },
        "interpretation_note": (
            "문헌 기반 기본 프로필은 min_knee_angle의 참고 범위만 분류합니다. "
            "개인 기준 대비 변화 점수, 상체 기울기 정답, 운동 속도 정답을 의미하지 않습니다. "
            "목표 범위보다 깊거나 얕다는 표시도 잘못된 자세 또는 부상 위험 판정이 아닙니다."
        ),
    }
    return per_rep, summary


def analyze_repetitions(csv_path: str | Path, profile: dict) -> tuple[pd.DataFrame, dict]:
    """Return per-rep score, robust-band deviations, quality status and summary."""
    df = load_feature_csv(csv_path)
    if profile.get("profile_type") == "literature_depth_reference":
        return _analyze_literature_depth_repetitions(df, profile)

    baseline_assessment = _assess_baseline_status(profile)
    required_baselines = [
        "range_of_motion", "duration_sec", "ascent_duration_sec", "bottom_torso_angle"
    ]
    missing_baselines = [
        feature for feature in required_baselines
        if _stat(profile, feature, "median") is None
    ]
    if missing_baselines:
        raise ValueError(f"Baseline is missing required medians: {missing_baselines}")

    base = {feature: _stat(profile, feature, "median") for feature in required_baselines}
    lower_rom = _stat(profile, "range_of_motion", "reference_lower")
    upper_duration = _stat(profile, "duration_sec", "reference_upper")
    upper_ascent = _stat(profile, "ascent_duration_sec", "reference_upper")
    torso_spread = _stat(profile, "bottom_torso_angle", "robust_spread")

    if None in (lower_rom, upper_duration, upper_ascent, torso_spread):
        raise ValueError("Baseline profile is missing robust reference interval values. Rebuild the profile.")

    rows: list[dict] = []
    for _, row in df.iterrows():
        quality = assess_repetition_quality(row)
        result = {
            "rep_id": int(row["rep_id"]),
            "range_of_motion": float(row["range_of_motion"]) if _finite(row["range_of_motion"]) else np.nan,
            "duration_sec": float(row["duration_sec"]) if _finite(row["duration_sec"]) else np.nan,
            "ascent_duration_sec": float(row["ascent_duration_sec"]) if _finite(row["ascent_duration_sec"]) else np.nan,
            "bottom_torso_angle": float(row["bottom_torso_angle"]) if _finite(row["bottom_torso_angle"]) else np.nan,
            # Baseline sufficiency is a separate concept from the quality of
            # the current repetition's measurements.
            "baseline_status": baseline_assessment["baseline_status"],
            "baseline_reps": baseline_assessment["baseline_reps"],
            **quality,
        }

        if quality["should_abstain"]:
            result.update({
                "rom_drop_pct_vs_baseline": np.nan,
                "duration_increase_pct_vs_baseline": np.nan,
                "ascent_increase_pct_vs_baseline": np.nan,
                "bottom_torso_deviation_deg": np.nan,
                "rom_drop_score": np.nan,
                "duration_increase_score": np.nan,
                "ascent_increase_score": np.nan,
                "torso_deviation_score": np.nan,
                "performance_change_score": np.nan,
                "performance_status": "평가 보류",
            })
            rows.append(result)
            continue

        components: dict[str, float | None] = {
            "rom_drop": None,
            "duration_increase": None,
            "ascent_increase": None,
            "torso_deviation": None,
        }
        raw_changes: dict[str, float] = {}

        if _finite(row["range_of_motion"]):
            raw, excess = _outside_band_drop(float(row["range_of_motion"]), base["range_of_motion"], float(lower_rom))
            raw_changes["rom_drop_pct_vs_baseline"] = raw
            components["rom_drop"] = _clip_score(excess, ROM_DROP_FOR_MAX_SCORE_PCT)
        else:
            raw_changes["rom_drop_pct_vs_baseline"] = np.nan

        if _finite(row["duration_sec"]):
            raw, excess = _outside_band_increase(float(row["duration_sec"]), base["duration_sec"], float(upper_duration))
            raw_changes["duration_increase_pct_vs_baseline"] = raw
            components["duration_increase"] = _clip_score(excess, DURATION_INCREASE_FOR_MAX_SCORE_PCT)
        else:
            raw_changes["duration_increase_pct_vs_baseline"] = np.nan

        if _finite(row["ascent_duration_sec"]):
            raw, excess = _outside_band_increase(float(row["ascent_duration_sec"]), base["ascent_duration_sec"], float(upper_ascent))
            raw_changes["ascent_increase_pct_vs_baseline"] = raw
            components["ascent_increase"] = _clip_score(excess, ASCENT_INCREASE_FOR_MAX_SCORE_PCT)
        else:
            raw_changes["ascent_increase_pct_vs_baseline"] = np.nan

        if _finite(row["bottom_torso_angle"]):
            raw, excess = _outside_band_deviation(float(row["bottom_torso_angle"]), base["bottom_torso_angle"], float(torso_spread))
            raw_changes["bottom_torso_deviation_deg"] = raw
            components["torso_deviation"] = _clip_score(excess, TORSO_DEVIATION_FOR_MAX_SCORE_DEG)
        else:
            raw_changes["bottom_torso_deviation_deg"] = np.nan

        score = _score_available_components(components)
        # A row with 3 valid features is scored, but quality_status remains caution.
        result.update(raw_changes)
        result.update({
            "rom_drop_score": components["rom_drop"],
            "duration_increase_score": components["duration_increase"],
            "ascent_increase_score": components["ascent_increase"],
            "torso_deviation_score": components["torso_deviation"],
            "performance_change_score": round(score, 2) if score is not None else np.nan,
            "performance_status": _score_status(score),
        })
        # Do not downgrade quality_status because the baseline sample is small.
        # quality_status describes this repetition's input data only;
        # baseline_status describes how provisional the comparison reference is.
        rows.append(result)

    per_rep = pd.DataFrame(rows).sort_values("rep_id").reset_index(drop=True)
    evaluated_scores = per_rep.loc[per_rep["performance_change_score"].notna(), "performance_change_score"]
    evaluated_count = int(evaluated_scores.size)
    abstained_count = int((per_rep["quality_status"] == "abstain").sum())
    caution_count = int((per_rep["quality_status"] == "caution").sum())

    trend = {
        "available": False,
        "repetitions": int(len(per_rep)),
        "score": None,
        "status": "평가 가능한 반복 수가 부족해 세트 내 추세 분석을 보류합니다.",
    }
    usable = per_rep[per_rep["performance_change_score"].notna()].copy()
    # Trend calculation requires all four trend features, even when a row
    # could still receive a caution-level score from three available metrics.
    trend_ready = usable.dropna(subset=[
        "range_of_motion", "duration_sec", "ascent_duration_sec", "bottom_torso_angle"
    ]).copy()
    if len(trend_ready) >= MIN_REPS_FOR_TREND:
        split = len(trend_ready) // 2
        early = trend_ready.iloc[:split]
        late = trend_ready.iloc[split:]

        def med(frame: pd.DataFrame, column: str) -> float:
            return float(frame[column].median())

        early_values = {
            "range_of_motion": med(early, "range_of_motion"),
            "duration_sec": med(early, "duration_sec"),
            "ascent_duration_sec": med(early, "ascent_duration_sec"),
            "bottom_torso_angle": med(early, "bottom_torso_angle"),
        }
        late_values = {
            "range_of_motion": med(late, "range_of_motion"),
            "duration_sec": med(late, "duration_sec"),
            "ascent_duration_sec": med(late, "ascent_duration_sec"),
            "bottom_torso_angle": med(late, "bottom_torso_angle"),
        }

        raw_rom_drop = _relative_drop(late_values["range_of_motion"], early_values["range_of_motion"])
        raw_duration_up = _relative_increase(late_values["duration_sec"], early_values["duration_sec"])
        raw_ascent_up = _relative_increase(late_values["ascent_duration_sec"], early_values["ascent_duration_sec"])
        raw_torso_change = abs(late_values["bottom_torso_angle"] - early_values["bottom_torso_angle"])

        trend_components = {
            "rom_drop_score": _clip_score(raw_rom_drop, ROM_DROP_FOR_MAX_SCORE_PCT),
            "duration_increase_score": _clip_score(raw_duration_up, DURATION_INCREASE_FOR_MAX_SCORE_PCT),
            "ascent_increase_score": _clip_score(raw_ascent_up, ASCENT_INCREASE_FOR_MAX_SCORE_PCT),
            "torso_change_score": _clip_score(raw_torso_change, TORSO_DEVIATION_FOR_MAX_SCORE_DEG),
        }
        trend_score = (
            trend_components["rom_drop_score"] * TREND_WEIGHTS["rom_drop"]
            + trend_components["duration_increase_score"] * TREND_WEIGHTS["duration_increase"]
            + trend_components["ascent_increase_score"] * TREND_WEIGHTS["ascent_increase"]
            + trend_components["torso_change_score"] * TREND_WEIGHTS["torso_change"]
        )
        trend = {
            "available": True,
            "repetitions": int(len(usable)),
            "early_reps": [int(x) for x in early["rep_id"].tolist()],
            "late_reps": [int(x) for x in late["rep_id"].tolist()],
            "early_median": early_values,
            "late_median": late_values,
            "changes": {
                "rom_drop_pct": round(raw_rom_drop, 2),
                "duration_increase_pct": round(raw_duration_up, 2),
                "ascent_increase_pct": round(raw_ascent_up, 2),
                "bottom_torso_change_deg": round(raw_torso_change, 2),
            },
            "components": {key: round(value, 2) for key, value in trend_components.items()},
            "score": round(float(trend_score), 2),
            "status": _score_status(float(trend_score)),
            "note": "초반·후반의 수행 특징 변화이며 생리학적 피로도 측정값은 아닙니다.",
        }

    baseline_score = (
        float(evaluated_scores.median())
        if evaluated_count >= MIN_EVALUATED_REPS_FOR_SESSION_SCORE else None
    )
    if baseline_score is None:
        overall_score = None
    elif trend["available"]:
        overall_score = baseline_score * BASELINE_DEVIATION_WEIGHT + float(trend["score"]) * WITHIN_SET_TREND_WEIGHT
    else:
        overall_score = baseline_score

    summary_status = "평가 보류" if overall_score is None else _score_status(overall_score)
    if abstained_count or caution_count:
        if overall_score is not None:
            summary_status += " (일부 측정 데이터 주의)"

    summary = {
        "repetitions_total": int(len(per_rep)),
        "repetitions_evaluated": evaluated_count,
        "minimum_evaluated_repetitions_for_session_score": MIN_EVALUATED_REPS_FOR_SESSION_SCORE,
        "repetitions_caution": caution_count,
        "repetitions_abstained": abstained_count,
        "baseline_deviation_score": round(baseline_score, 2) if baseline_score is not None else None,
        "within_set_trend": trend,
        "performance_change_score": round(float(overall_score), 2) if overall_score is not None else None,
        "performance_status": summary_status,
        "baseline_status": baseline_assessment["baseline_status"],
        "baseline_reps": baseline_assessment["baseline_reps"],
        "baseline_ready_for_personalization": baseline_assessment["baseline_ready_for_personalization"],
        "baseline_warnings": baseline_assessment["baseline_warnings"],
        "interpretation_note": "quality_status는 현재 반복의 측정 데이터 품질을 나타내며, baseline_status는 기준 표본의 충분성을 나타냅니다. 두 상태는 별도로 해석해야 합니다. 수행 변화 점수는 생리학적 피로도를 직접 측정하거나 진단하는 값이 아닙니다.",
    }
    return per_rep, summary


def compare_capture_conditions(profile: dict, current_csv: str | Path) -> list[str]:
    """Flag large distribution shifts which may be due to recording conditions."""
    if profile.get("profile_type") == "literature_depth_reference":
        # A generic literature depth target is not a captured personal baseline.
        return []
    df = load_feature_csv(current_csv)
    warnings: list[str] = []

    base_rom = _stat(profile, "range_of_motion", "median")
    base_torso = _stat(profile, "bottom_torso_angle", "median")
    current_rom = float(df["range_of_motion"].median())
    current_torso = float(df["bottom_torso_angle"].median())

    if base_rom is not None and base_rom > 0:
        diff = abs(current_rom - base_rom) / base_rom * 100.0
        if diff > ROM_SETUP_DIFFERENCE_WARNING_PCT:
            warnings.append(
                f"현재 영상의 중앙 가동 범위가 개인 기준과 {diff:.1f}% 차이 납니다. 실제 동작 차이일 수도 있지만 촬영 각도·거리·스쿼트 깊이 및 측정 조건을 먼저 확인하세요."
            )
    if base_torso is not None:
        diff = abs(current_torso - base_torso)
        if diff > TORSO_SETUP_DIFFERENCE_WARNING_DEG:
            warnings.append(
                f"현재 영상의 최저점 상체 기울기가 개인 기준과 {diff:.1f}도 차이 납니다. 촬영 위치·방향 차이가 비교에 영향을 주었는지 확인하세요."
            )
    return warnings
