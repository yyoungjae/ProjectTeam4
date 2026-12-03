"""Formfit Role-2 personalization package with backend-callable API adapters.

The backend API functions are:
- analyze_set(reps, profile, rpe, pain_reported=False)
- build_baseline_from_reps(reps)
- default_profile()
- finalize_workout(set_results, history, ...)
"""
__version__ = "5.0.0-backend-api"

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
]
