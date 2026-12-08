"""Confirm side-view squat candidates using fixed-side landmark trajectories."""

from math import dist
from statistics import median


# Initial project settings for detection, pending labeled-video calibration.
MIN_HIP_DROP = 0.05
MIN_RETURN_FRACTION = 0.50
MAX_ANKLE_TRAVEL = 0.15
MAX_SIDE_VIEW_WIDTH = 0.20
MAX_END_SIDE_VIEW_WIDTH = 0.22


def is_squat_candidate(attempt, frames):
    start, bottom, end = (int(attempt[key]) for key in ("start_frame", "bottom_frame", "end_frame"))
    if not start < bottom < end:
        return False

    def samples(first, last):
        return [points for frame in range(first, last + 1)
                if (points := frames.get(frame))
                and all(points[key] is not None for key in ("hip", "knee", "ankle"))]

    before = samples(start, min(start + 2, bottom - 1))
    lowest = samples(max(start + 1, bottom - 2), min(end - 1, bottom + 2))
    after = samples(max(bottom + 1, end - 2), end)
    if not all(len(window) >= 2 for window in (before, lowest, after)):
        return False

    leg = median(dist(p["hip"], p["knee"]) + dist(p["knee"], p["ankle"]) for p in before)
    if leg <= 0:
        return False

    def looks_side_on(window, max_width):
        widths = []
        for points in window:
            pairs = [(points.get(f"left_{joint}"), points.get(f"right_{joint}"))
                     for joint in ("hip", "shoulder")]
            if all(left is not None and right is not None for left, right in pairs):
                widths.append(max(abs(left[0] - right[0]) for left, right in pairs))
        return len(widths) >= 2 and median(widths) <= max_width * leg

    if not (looks_side_on(before, MAX_SIDE_VIEW_WIDTH)
            and looks_side_on(lowest, MAX_SIDE_VIEW_WIDTH)
            and looks_side_on(after, MAX_END_SIDE_VIEW_WIDTH)):
        return False

    def hip_height(window):
        return median(p["ankle"][1] - p["hip"][1] for p in window)

    drop = hip_height(before) - hip_height(lowest)
    recovery = hip_height(after) - hip_height(lowest)
    ankle = tuple(median(p["ankle"][i] for p in before) for i in (0, 1))
    # Temporary ankle motion at depth does not invalidate a completed repetition.
    travel = median(dist(p["ankle"], ankle) for p in after)
    return (drop >= MIN_HIP_DROP * leg
            and recovery >= MIN_RETURN_FRACTION * drop
            and travel <= MAX_ANKLE_TRAVEL * leg)
