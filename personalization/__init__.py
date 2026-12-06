"""Formfit Role-2 personalization package with backend-callable API adapters.

The backend API functions are:
- analyze_set(reps, profile, rpe, pain_reported=False)
- build_baseline_from_reps(reps)
- default_profile()
- finalize_workout(set_results, history, ...)
"""
__version__ = "5.4.0-literature-depth-default"

from .effort_scale import (
    analyze_set_with_effort_level,
    describe_effort_level,
    effort_level_to_rpe,
    get_effort_options,
)

from .backend_api import (
    analyze_set,
    build_baseline_from_reps,
    default_profile,
    finalize_workout,
)

__all__ = [
    "analyze_set",
    "build_baseline_from_reps",
    "default_profile",
    "finalize_workout",
    "get_effort_options",
    "effort_level_to_rpe",
    "describe_effort_level",
    "analyze_set_with_effort_level",
]
