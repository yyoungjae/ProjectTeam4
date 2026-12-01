import json
import math
from pathlib import Path

try:
    from .analysis_config import get_default_config
except ImportError:
    from analysis_config import get_default_config


BASE_DIR = Path(__file__).resolve().parent.parent.parent
RESULTS_DIR = BASE_DIR / "results"
PROFILE_DIR = RESULTS_DIR / "personal_profiles"
PROFILE_VERSION = 4


class PersonalizationError(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def _validate_user_id(user_id):
    if not user_id:
        raise PersonalizationError("user_id_required", "개인화 분석에는 사용자 ID가 필요합니다.")
    if not isinstance(user_id, str) or not user_id.replace("_", "").replace("-", "").isalnum():
        raise PersonalizationError("invalid_user_id", "사용자 ID는 영문자, 숫자, 밑줄, 하이픈만 사용할 수 있습니다.")


def _finite_profile_value(profile, key, minimum, maximum):
    try:
        value = float(profile.get(key))
    except (TypeError, ValueError):
        raise ValueError(f"개인별 기준의 {key} 값이 올바르지 않습니다.")
    if not math.isfinite(value) or not minimum < value <= maximum:
        raise ValueError(f"개인별 기준의 {key} 값이 유효한 범위를 벗어났습니다.")
    return value


def _range_std(profile, metric):
    ranges = profile.get("personal_ranges", {})
    try:
        value = float(ranges.get(metric, {}).get("std_dev", 0))
    except (TypeError, ValueError):
        return 0.0
    return value if math.isfinite(value) and value >= 0 else 0.0


def load_personal_baseline(user_id):
    _validate_user_id(user_id)
    baseline_path = PROFILE_DIR / f"{user_id}_baseline.json"
    if not baseline_path.exists():
        raise PersonalizationError("profile_missing", f"개인별 기준 파일을 찾을 수 없습니다: {baseline_path}")
    try:
        with open(baseline_path, "r", encoding="utf-8") as file:
            profile = json.load(file)
    except json.JSONDecodeError as error:
        raise ValueError("개인별 기준 파일이 올바른 JSON 형식이 아닙니다.") from error
    if not isinstance(profile, dict) or profile.get("user_id") != user_id:
        raise ValueError("기준 파일의 사용자 ID가 요청한 사용자 ID와 일치하지 않습니다.")
    return profile


def get_analysis_config(mode="default", user_id=None, capture=None):
    """기본 또는 개인화 분석에 사용할 검증된 임계값을 반환한다."""
    if mode == "default":
        config = get_default_config()
        config["mode"] = "default"
        return config
    if mode != "personalized":
        raise ValueError("지원하지 않는 분석 모드입니다. 'default' 또는 'personalized'를 사용하세요.")

    profile = load_personal_baseline(user_id)
    if profile.get("profile_version") != PROFILE_VERSION or not isinstance(profile.get("capture"), dict):
        raise PersonalizationError("profile_version_unsupported", "버전 4의 개인 기준이 필요합니다. 보정 영상으로 프로필을 다시 생성하세요.")
    if profile.get("baseline_status") != "completed":
        raise PersonalizationError("profile_incomplete", "개인별 기준 생성이 완료되지 않았습니다.")
    if profile.get("baseline_confidence", {}).get("level") == "low":
        raise PersonalizationError("low_confidence", "개인 기준의 신뢰도가 낮습니다. 다시 보정하세요.")
    saved_capture = profile.get("capture")
    if saved_capture.get("camera_view") != "side":
        raise PersonalizationError("profile_camera_view_unsupported", "측면 촬영으로 다시 보정하세요.")
    if capture is None:
        raise PersonalizationError("capture_missing", "분석 영상의 촬영 크기를 확인할 수 없습니다. 각도 CSV를 다시 생성하세요.")
    for dimensions in (capture, saved_capture):
        if not all(isinstance(dimensions.get(key), (float, int))
                   and math.isfinite(dimensions[key]) and dimensions[key] > 0
                   for key in ("width", "height")):
            raise PersonalizationError("capture_invalid", "영상 크기가 올바르지 않습니다.")
    old_ratio = saved_capture["width"] / saved_capture["height"]
    new_ratio = capture["width"] / capture["height"]
    if abs(old_ratio - new_ratio) / old_ratio > 0.03:
        raise PersonalizationError("aspect_ratio_mismatch", "보정 영상과 분석 영상의 종횡비가 다릅니다.")
    if capture.get("camera_view") not in {"side", "front"}:
        raise PersonalizationError("camera_view_required", "개인화 분석에는 측면 촬영 방향(side)을 지정하세요.")
    if capture["camera_view"] != saved_capture["camera_view"]:
        raise PersonalizationError("camera_view_mismatch", "보정 영상과 카메라 방향이 다릅니다.")

    standing_angle = _finite_profile_value(profile, "standing_knee_angle", 0, 180)
    min_knee_angle = _finite_profile_value(profile, "personal_min_knee_angle", 0, 180)
    knee_variation = _range_std(profile, "min_knee_angle")
    if min_knee_angle >= standing_angle:
        raise ValueError("개인별 최저 무릎 각도는 서 있는 무릎 각도보다 작아야 합니다.")

    config = get_default_config()
    bottom_tolerance = max(5.0, min(15.0, knee_variation * 2))

    config.update({
        "mode": "personalized",
        "bottom_angle": round(min(min_knee_angle + bottom_tolerance, (standing_angle + min_knee_angle) / 2), 2),
        "personalization_source": "baseline_profile",
        "profile_version": profile.get("profile_version", 1),
    })
    return config
