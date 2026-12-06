"""Create a robust, provisional personal reference profile using median/MAD/IQR."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable
import numpy as np
import pandas as pd

from .config import (
    BASELINE_FEATURES,
    MIN_BASELINE_REPS,
    REFERENCE_BAND_SIGMAS,
    ROBUST_SPREAD_FLOORS,
)
from .io_utils import load_many_feature_csv, finite_numeric_values


def _feature_statistics(values: np.ndarray, feature: str) -> dict:
    if values.size == 0:
        return {
            "count": 0, "median": None, "mean": None, "std": None,
            "mad": None, "iqr": None, "robust_spread": None,
            "reference_lower": None, "reference_upper": None,
            "spread_floor": ROBUST_SPREAD_FLOORS.get(feature, 0.0),
        }

    median = float(np.median(values))
    abs_deviations = np.abs(values - median)
    mad = float(np.median(abs_deviations))
    q1, q3 = np.percentile(values, [25, 75])
    iqr = float(q3 - q1)
    mad_sigma = 1.4826 * mad
    iqr_sigma = iqr / 1.349 if iqr > 0 else 0.0
    floor = float(ROBUST_SPREAD_FLOORS.get(feature, 0.0))
    robust_spread = max(mad_sigma, iqr_sigma, floor)
    half_width = REFERENCE_BAND_SIGMAS * robust_spread

    return {
        "count": int(values.size),
        "median": round(median, 4),
        "mean": round(float(np.mean(values)), 4),
        "std": round(float(np.std(values, ddof=1)), 4) if values.size > 1 else 0.0,
        "mad": round(mad, 4),
        "iqr": round(iqr, 4),
        "mad_scaled": round(mad_sigma, 4),
        "iqr_scaled": round(iqr_sigma, 4),
        "robust_spread": round(robust_spread, 4),
        "reference_lower": round(median - half_width, 4),
        "reference_upper": round(median + half_width, 4),
        "spread_floor": floor,
    }


def build_baseline(csv_paths: Iterable[str | Path]) -> dict:
    df = load_many_feature_csv(csv_paths)
    metrics: dict[str, dict] = {}

    warnings: list[str] = []
    for feature in BASELINE_FEATURES:
        values = finite_numeric_values(df[feature])
        metrics[feature] = _feature_statistics(values, feature)
        if values.size < MIN_BASELINE_REPS:
            warnings.append(
                f"{feature} 유효 기준값이 {values.size}개뿐입니다. 이 특징의 개인 기준 변동 범위는 임시적으로 해석하세요."
            )

    if len(df) < MIN_BASELINE_REPS:
        warnings.append(
            f"기준 반복이 {len(df)}회로 적습니다. 최소 {MIN_BASELINE_REPS}회 이상을 권장하며, 현재 프로필은 임시 기준입니다."
        )
    if len(df["source_file"].unique()) > 1:
        warnings.append(
            "여러 영상의 데이터를 기준값에 함께 사용했습니다. 카메라 위치·거리·각도와 운동 조건이 유사한지 확인하세요."
        )

    analyzed = finite_numeric_values(df["analyzed_frames"])
    if analyzed.size and float(np.median(analyzed)) < 10:
        warnings.append(
            "유효 상체 분석 프레임 수가 적습니다. 상체 특징의 기준값 신뢰성을 확인하세요."
        )

    return {
        "profile_version": 3,
        "profile_type": "provisional_personal_reference",
        "baseline_reps": int(len(df)),
        "source_files": sorted(df["source_file"].unique().tolist()),
        "statistics_method": "median + MAD/IQR robust spread",
        "reference_band": (
            f"median ± {REFERENCE_BAND_SIGMAS} × max(1.4826×MAD, IQR/1.349, feature floor)"
        ),
        "features": metrics,
        "warnings": warnings,
        "notes": [
            "이 프로필은 사용자의 관찰된 초기 수행 특성이지, 이상적인 자세나 의료적으로 검증된 기준이 아닙니다.",
            "기준 영상과 현재 영상의 촬영 위치·거리·각도 및 운동 지시를 가능한 한 동일하게 유지해야 합니다.",
            "Role-1의 range_of_motion은 start_angle - min_knee_angle 정의를 그대로 사용합니다.",
            "MAD/IQR 기반 변동 범위는 표본 수가 적을 때 불안정할 수 있으며, 현재 구간과 바닥값은 초기 구현 설정입니다.",
        ],
    }


def save_baseline(profile: dict, output_path: str | Path) -> Path:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(profile, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def load_baseline(path: str | Path) -> dict:
    profile_path = Path(path)
    if not profile_path.exists():
        raise FileNotFoundError(f"Baseline profile not found: {profile_path}")
    return json.loads(profile_path.read_text(encoding="utf-8"))
