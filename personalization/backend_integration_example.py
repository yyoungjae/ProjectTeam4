"""Minimal backend integration example using the 4-level effort selector.

The frontend sends effort_level=1..4. The Role-2 adapter maps it to the
existing internal RPE value and preserves the previous analysis contract.
"""
from personalization import (
    analyze_set_with_effort_level,
    build_baseline_from_reps,
    finalize_workout,
)

# Role-1 reps payloads: one dictionary per completed squat repetition.
baseline_reps = []  # replace with the user's selected calibration set reps
set_reps_list = []  # reps for each completed set

profile = build_baseline_from_reps(baseline_reps)
set_results = []

for reps, effort_level in set_reps_list:
    # effort_level is one of 1, 2, 3, 4 from the simplified frontend selector.
    result = analyze_set_with_effort_level(
        reps=reps,
        profile=profile,
        effort_level=effort_level,
        pain_reported=False,
        elapsed_before_analysis_sec=0.0,
    )
    print("Selected effort:", result["effort_input"]["label"])
    print("Mapped internal RPE:", result["effort_input"]["mapped_rpe"])
    print("Total recommended rest:", result["rest_sec"])
    print("Remaining rest:", result["remaining_rest_sec"])
    set_results.append(result)

# Query this user's previous workout_record rows from the server DB.
history = []  # list[dict], ordered by session_date when possible
workout_result = finalize_workout(
    set_results=set_results,
    history=history,
    user_id="user_001",
)

# Save workout_result["workout_record"] to the server DB.
# Return workout_result["next_workout_set_recommendation"] to the app.
