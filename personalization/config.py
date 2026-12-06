"""Configurable parameters for the Formfit personalization prototype.

All values in this file are initial engineering heuristics. They are not
validated exercise prescriptions or physiological fatigue thresholds.
"""

REQUIRED_COLUMNS = [
    "rep_id",
    "range_of_motion",
    "duration_sec",
    "descent_duration_sec",
    "ascent_duration_sec",
    "mean_torso_angle",
    "bottom_torso_angle",
    "analyzed_frames",
]

# Features used to form an individual's observed reference profile.
BASELINE_FEATURES = [
    "range_of_motion",
    "duration_sec",
    "descent_duration_sec",
    "ascent_duration_sec",
    "mean_torso_angle",
    "bottom_torso_angle",
]

# Core metrics used by the current performance-change score.
SCORING_FEATURES = [
    "range_of_motion",
    "duration_sec",
    "ascent_duration_sec",
    "bottom_torso_angle",
]

# Minimum sample guidance. A smaller sample still produces a provisional
# profile, but downstream results are marked as provisional/caution.
MIN_BASELINE_REPS = 5
MIN_REPS_FOR_TREND = 4
MIN_EVALUATED_REPS_FOR_SESSION_SCORE = 2

# Robust spread floors avoid zero-width intervals when a small calibration
# sample happens to have identical rounded values. Units follow each feature.
ROBUST_SPREAD_FLOORS = {
    "range_of_motion": 3.0,       # degrees
    "duration_sec": 0.08,         # seconds
    "descent_duration_sec": 0.06, # seconds
    "ascent_duration_sec": 0.06,  # seconds
    "mean_torso_angle": 2.0,      # degrees
    "bottom_torso_angle": 2.0,    # degrees
}

# Reference interval = median +/- REFERENCE_BAND_SIGMAS * robust spread.
# robust spread = max(1.4826 * MAD, IQR / 1.349, feature-specific floor).
REFERENCE_BAND_SIGMAS = 2.0

# Scores are capped at 100 after exceeding these *additional* changes beyond
# the personal reference interval. These are temporary tuning constants.
ROM_DROP_FOR_MAX_SCORE_PCT = 30.0
DURATION_INCREASE_FOR_MAX_SCORE_PCT = 50.0
ASCENT_INCREASE_FOR_MAX_SCORE_PCT = 50.0
TORSO_DEVIATION_FOR_MAX_SCORE_DEG = 15.0

PERFORMANCE_WEIGHTS = {
    "rom_drop": 0.35,
    "duration_increase": 0.25,
    "ascent_increase": 0.25,
    "torso_deviation": 0.15,
}

TREND_WEIGHTS = {
    "rom_drop": 0.40,
    "duration_increase": 0.30,
    "ascent_increase": 0.20,
    "torso_change": 0.10,
}

BASELINE_DEVIATION_WEIGHT = 0.60
WITHIN_SET_TREND_WEIGHT = 0.40

SUBJECTIVE_FATIGUE_WEIGHT = 0.60
VIDEO_PERFORMANCE_WEIGHT = 0.40

MIN_REST_SEC = 60
MAX_REST_SEC = 180

# Data-quality rules. The coverage ratio is a proxy because Role-1 currently
# provides analyzed_frames and phase-frame counts, not a calibrated confidence.
MIN_VALID_SCORING_FEATURES = 3
MIN_ANALYZED_FRAMES = 10
MIN_FRAME_COVERAGE_FOR_ABSTENTION = 0.50
MIN_FRAME_COVERAGE_FOR_CAUTION = 0.80

# Session-level comparison flags; these do not prove a camera change.
ROM_SETUP_DIFFERENCE_WARNING_PCT = 30.0
TORSO_SETUP_DIFFERENCE_WARNING_DEG = 12.0

# Literature-informed default depth target for users without a personal profile.
# Team-1 min_knee_angle is the internal hip-knee-ankle angle (about 180 deg at
# full extension), not the knee-flexion angle convention used in some papers.
# The 60-90 deg interval is a broad prototype reference corridor around
# parallel/moderate depth, not a universal ideal or a safety threshold.
LITERATURE_DEFAULT_DEPTH_MIN_INTERNAL_DEG = 60.0
LITERATURE_DEFAULT_DEPTH_MAX_INTERNAL_DEG = 90.0

# Software-only quality gate for literature-depth mode; not a literature norm.
MIN_VALID_KNEE_FRAMES_FOR_DEPTH = 10
