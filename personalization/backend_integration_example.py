"""Minimal backend integration example for Formfit Role-2 v5.

The backend owns persistent history storage. This example uses in-memory lists
only to demonstrate the function contracts.
"""
from formfit_personalization_v5 import (
    analyze_set,
    build_baseline_from_reps,
    finalize_workout,
)

# `baseline_reps` and each item in `set_reps_list` are the Role-1 `reps`
# payloads: list[dict], one dictionary per squat repetition.
baseline_reps = []  # replace with the user's selected calibration set reps
set_reps_list = []  # replace with reps for each completed set

profile = build_baseline_from_reps(baseline_reps)

set_results = []
for reps in set_reps_list:
    result = analyze_set(
        reps=reps,
        profile=profile,
        rpe=6,
        pain_reported=False,  # optional; default is False
    )
    set_results.append(result)

# Query this user's previous workout_record rows from the server DB.
history = []  # list[dict], ordered by session_date when possible

final_result = finalize_workout(
    set_results=set_results,
    history=history,
    user_id="user_001",
    # planned_sets is optional. If omitted, analyzed completed set count is used.
)

# Save final_result["workout_record"] to the server DB.
# Return final_result["next_workout_set_recommendation"] to the app.
