"""Four-level user-facing effort selector mapped to the existing 1-10 RPE API.

The simplified options are UX buckets, not a validated replacement for a full
RPE/RIR assessment. The representative RPE values are provisional project
mappings and can be adjusted after usability testing.
"""
from __future__ import annotations

from copy import deepcopy
from typing import Any


_EFFORT_OPTIONS: tuple[dict[str, Any], ...] = (
    {
        "level": 1,
        "key": "easy",
        "label": "여유 있음",
        "description": "4회 이상 더 반복할 여유가 있었음",
        "rir_hint": "약 4회 이상",
        "rpe": 6,
    },
    {
        "level": 2,
        "key": "moderate",
        "label": "보통",
        "description": "약 3회 정도 더 반복할 수 있었음",
        "rir_hint": "약 3회",
        "rpe": 7,
    },
    {
        "level": 3,
        "key": "hard",
        "label": "힘듦",
        "description": "약 2회 정도 더 반복할 수 있었음",
        "rir_hint": "약 2회",
        "rpe": 8,
    },
    {
        "level": 4,
        "key": "very_hard",
        "label": "매우 힘듦",
        "description": "1회 이하만 더 가능하거나 추가 반복이 어려웠음",
        "rir_hint": "약 0~1회",
        "rpe": 10,
    },
)

_BY_LEVEL = {item["level"]: item for item in _EFFORT_OPTIONS}
_BY_KEY = {item["key"]: item for item in _EFFORT_OPTIONS}
_BY_LABEL = {item["label"]: item for item in _EFFORT_OPTIONS}

# Accept a few common frontend enum spellings without changing the canonical
# values returned by get_effort_options().
_ALIASES = {
    "easy": "easy",
    "low": "easy",
    "light": "easy",
    "여유": "easy",
    "여유있음": "easy",
    "편안함": "easy",
    "moderate": "moderate",
    "normal": "moderate",
    "medium": "moderate",
    "보통": "moderate",
    "적당함": "moderate",
    "hard": "hard",
    "difficult": "hard",
    "힘듦": "hard",
    "힘듬": "hard",
    "very_hard": "very_hard",
    "very-hard": "very_hard",
    "max": "very_hard",
    "maximum": "very_hard",
    "매우힘듦": "very_hard",
    "한계": "very_hard",
    "한계에가까움": "very_hard",
}


def get_effort_options() -> list[dict[str, Any]]:
    """Return four UI options as JSON-serializable dictionaries."""
    return deepcopy(list(_EFFORT_OPTIONS))


def _resolve_effort_option(effort_level: int | str) -> dict[str, Any]:
    if isinstance(effort_level, bool):
        raise ValueError("effort_level must be one of 1, 2, 3, 4 or a supported label/key.")

    if isinstance(effort_level, int):
        option = _BY_LEVEL.get(effort_level)
        if option is None:
            raise ValueError("effort_level must be between 1 and 4.")
        return option

    if not isinstance(effort_level, str):
        raise TypeError("effort_level must be an integer or string.")

    value = effort_level.strip()
    if not value:
        raise ValueError("effort_level cannot be empty.")

    if value.isdigit():
        numeric = int(value)
        option = _BY_LEVEL.get(numeric)
        if option is None:
            raise ValueError("effort_level must be between 1 and 4.")
        return option

    if value in _BY_LABEL:
        return _BY_LABEL[value]

    normalized = value.lower().replace(" ", "")
    canonical_key = _ALIASES.get(normalized)
    if canonical_key:
        return _BY_KEY[canonical_key]

    raise ValueError(
        "Unsupported effort_level. Use 1~4, easy/moderate/hard/very_hard, "
        "or 여유 있음/보통/힘듦/매우 힘듦."
    )


def effort_level_to_rpe(effort_level: int | str) -> int:
    """Map the simplified four-level input to the existing 1-10 RPE value.

    Mapping (provisional representative values):
        1 / 여유 있음 -> RPE 6
        2 / 보통      -> RPE 7
        3 / 힘듦      -> RPE 8
        4 / 매우 힘듦 -> RPE 10

    RPE 9 is intentionally folded into the highest UI bucket along with RPE 10;
    the mapping is a coarse UX simplification, not an exact physiological scale.
    """
    return int(_resolve_effort_option(effort_level)["rpe"])


def describe_effort_level(effort_level: int | str) -> dict[str, Any]:
    """Return the selected UI level and mapped RPE for reporting/debugging."""
    option = _resolve_effort_option(effort_level)
    return deepcopy(option)


def analyze_set_with_effort_level(
    reps: list[dict],
    profile: dict | None,
    effort_level: int | str,
    *,
    pain_reported: bool = False,
    elapsed_before_analysis_sec: float = 0.0,
) -> dict:
    """Convenience adapter for backends receiving the four-level UI value.

    The original analyze_set(reps, profile, rpe, ...) API remains unchanged.
    This adapter translates the four-level input to RPE and delegates to it.
    """
    from .backend_api import analyze_set

    option = describe_effort_level(effort_level)
    result = analyze_set(
        reps=reps,
        profile=profile,
        rpe=option["rpe"],
        pain_reported=pain_reported,
        elapsed_before_analysis_sec=elapsed_before_analysis_sec,
    )
    effort_metadata = {
        "level": option["level"],
        "key": option["key"],
        "label": option["label"],
        "description": option["description"],
        "rir_hint": option["rir_hint"],
        "mapped_rpe": option["rpe"],
        "scale": "four_level_provisional",
    }
    result["effort_input"] = deepcopy(effort_metadata)
    result.setdefault("report", {}).setdefault("fatigue", {})["effort_input"] = deepcopy(
        effort_metadata
    )
    return result
