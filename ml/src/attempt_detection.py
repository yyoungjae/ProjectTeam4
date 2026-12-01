"""Offline squat attempts from knee-angle valleys, including shallow attempts."""

import numpy as np
import pandas as pd

FRAME_COLUMNS = [
    "frame", "timestamp_ms", "left_knee_angle", "selected_knee_angle",
    "selected_side", "selected_confidence", "smoothed_angle",
    "phase", "rep_id", "rep_completed", "attempt_outcome",
]
SUMMARY_COLUMNS = [
    "rep_id", "start_frame", "bottom_frame", "end_frame", "min_knee_angle",
    "start_time_ms", "bottom_time_ms", "end_time_ms", "duration_ms", "outcome",
    "left_peak_angle", "right_peak_angle",
]


def _valleys(values, first, last):
    """Find local minima, using the middle of a flat bottom."""
    index = first + 1
    while index < last:
        end = index
        while end < last and values[end + 1] == values[index]:
            end += 1
        if end < last and values[index - 1] > values[index] < values[end + 1]:
            yield (index + end) // 2
        index = end + 1


def _prominence(values, center, first, last):
    bottom = values[center]
    left = right = bottom
    for i in range(center - 1, first - 1, -1):
        if values[i] < bottom:
            break
        left = max(left, values[i])
    for i in range(center + 1, last + 1):
        if values[i] < bottom:
            break
        right = max(right, values[i])
    return min(left, right) - bottom


def _peak(values, first, last, nearest_right=False):
    part = values[first:last + 1]
    if nearest_right:
        return last - int(np.argmax(part[::-1]))
    return first + int(np.argmax(part))


def detect_attempts(df, config, angle_column):
    frames = pd.DataFrame({
        "frame": df["frame"],
        "timestamp_ms": df["timestamp_ms"],
        "left_knee_angle": df.get("left_knee_angle", np.nan),
        "selected_knee_angle": df[angle_column],
        "selected_side": df.get("selected_side", "NONE"),
        "selected_confidence": df.get("selected_confidence", np.nan),
        "smoothed_angle": df["smoothed_angle"],
    }).reset_index(drop=True)
    frames["phase"] = np.where(frames["smoothed_angle"].isna(), "UNKNOWN", "STANDING")
    frames["rep_id"] = 0
    frames["rep_completed"] = False
    frames["attempt_outcome"] = ""
    if frames.empty:
        return frames[FRAME_COLUMNS], pd.DataFrame(columns=SUMMARY_COLUMNS)

    timestamps = pd.to_numeric(frames["timestamp_ms"], errors="coerce")
    period = timestamps.diff().dropna().median()
    fps = 1000 / period if pd.notna(period) and period > 0 else 30
    min_distance = max(2, int(round(0.35 * fps)))
    min_excursion = float(config.get("min_attempt_excursion", 20))
    max_missing = int(config.get("max_missing_frames", 15))
    original = frames["smoothed_angle"].to_numpy(dtype=float)
    values = original.copy()
    summaries = []
    rep_id = 0

    # A long missing stretch splits the time series; candidates cannot bridge it.
    observed = np.flatnonzero(np.isfinite(original))
    splits = np.flatnonzero(np.diff(observed) > max_missing + 1) + 1
    runs = []
    for group in np.split(observed, splits):
        if len(group) < 2:
            continue
        left, right = int(group[0]), int(group[-1])
        values[left:right + 1] = np.interp(
            np.arange(left, right + 1), group, original[group]
        )
        runs.append((left, right))
    for run_start, run_end in runs:
        candidates = []
        for center in _valleys(values, run_start, run_end):
            prominence = _prominence(values, center, run_start, run_end)
            if prominence >= min_excursion:
                candidates.append((center, prominence))
        # Keep the stronger valley when noisy samples create nearby candidates.
        chosen = []
        for candidate in sorted(candidates, key=lambda item: -item[1]):
            if all(abs(candidate[0] - other[0]) >= min_distance for other in chosen):
                chosen.append(candidate)
        centers = sorted(center for center, _ in chosen)
        intervals = []
        if centers:
            peaks = [_peak(values, run_start, centers[0] - 1, nearest_right=True)]
            peaks.extend(_peak(values, a + 1, b - 1) for a, b in zip(centers, centers[1:]))
            peaks.append(_peak(values, centers[-1] + 1, run_end))
            intervals = [(left, center, right, False)
                         for left, center, right in zip(peaks, centers, peaks[1:])]
        tail_start = intervals[-1][2] if intervals else run_start
        peak = _peak(values, tail_start, run_end, nearest_right=True)
        tail_bottom = peak + int(np.argmin(values[peak:run_end + 1]))
        if (values[peak] - values[tail_bottom] >= min_excursion
                and values[run_end] - values[tail_bottom] < min_excursion):
            intervals.append((peak, tail_bottom, run_end, True))
        for left_peak, center, last, incomplete in intervals:
            first = max(left_peak, summaries[-1]["_last_index"] + 1) if summaries else left_peak
            rep_id += 1
            outcome = ("INCOMPLETE" if incomplete
                       else "CALIBRATION" if config.get("mode") == "calibration"
                       else "COMPLETED" if values[center] <= config["bottom_angle"]
                       else "SHALLOW")
            frames.loc[first:last, "rep_id"] = rep_id
            if first < center:
                frames.loc[first:center - 1, "phase"] = "DESCENT"
            frames.loc[center, "phase"] = "BOTTOM"
            frames.loc[center + 1:last, "phase"] = "ASCENT"
            frames.loc[first:last, "attempt_outcome"] = outcome
            frames.loc[first:last, "rep_completed"] = outcome in ("COMPLETED", "CALIBRATION")
            summaries.append({
                "rep_id": rep_id,
                "start_frame": frames.at[first, "frame"],
                "bottom_frame": frames.at[center, "frame"],
                "end_frame": frames.at[last, "frame"],
                "min_knee_angle": float(values[center]),
                "start_time_ms": frames.at[first, "timestamp_ms"],
                "bottom_time_ms": frames.at[center, "timestamp_ms"],
                "end_time_ms": frames.at[last, "timestamp_ms"],
                "duration_ms": frames.at[last, "timestamp_ms"] - frames.at[first, "timestamp_ms"],
                "outcome": outcome,
                "left_peak_angle": float(values[left_peak]),
                "right_peak_angle": float(values[last]) if not incomplete else np.nan,
                "_last_index": last,
            })
    for summary in summaries:
        summary.pop("_last_index")
    frames.loc[~np.isfinite(original), "phase"] = "UNKNOWN"
    return frames[FRAME_COLUMNS], pd.DataFrame(summaries, columns=SUMMARY_COLUMNS)
