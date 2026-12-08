"""Versioned, task-specific feedback for side-view bodyweight squats."""

import math
from statistics import median


MIN_KNEE_COVERAGE = 0.8


def evaluate_depth(rep):
    knee = float(rep["min_knee_angle"])
    coverage = float(rep["knee_valid_ratio"])
    result = {"rep_id": int(rep["rep_id"]), "knee_flexion_deg": None,
              "status": "unavailable"}
    if not (math.isfinite(knee) and 0 <= knee <= 180 and MIN_KNEE_COVERAGE <= coverage <= 1):
        return result

    flexion = round(180 - knee, 2)
    return {**result, "knee_flexion_deg": flexion, "status": "measured"}


def measure_side_frames(landmarks, side):
    """Use one side throughout, in pixel coordinates with positive y downward."""
    ids = dict(zip(("shoulder", "hip", "knee", "ankle", "toe"),
                   (11, 23, 25, 27, 31) if side == "LEFT" else
                   (12, 24, 26, 28, 32)))
    frames = {}
    for row in landmarks.itertuples(index=False):
        values = [row.x, row.y, row.width, row.height, row.visibility]
        if hasattr(row, "presence"):
            values.append(row.presence)
        if (all(math.isfinite(value) for value in values)
                and row.width > 0 and row.height > 0
                and all(0.5 <= value <= 1 for value in values[4:])):
            frames.setdefault(row.frame, {})[row.landmark_id] = (
                row.x * row.width, row.y * row.height
            )
    ids.update(left_hip=23, right_hip=24, left_shoulder=11, right_shoulder=12)
    return {frame: {name: points.get(index) for name, index in ids.items()}
            for frame, points in frames.items()}


def _lean(top, base, facing):
    if top is None or base is None or top[1] >= base[1]:
        return None
    return math.degrees(math.atan2(facing * (top[0] - base[0]), base[1] - top[1]))


def _matched_lean(descent, ascent):
    def bins(samples):
        groups = {}
        for knee, trunk in samples:
            if math.isfinite(knee) and trunk is not None:
                groups.setdefault(round(knee / 5), []).append(trunk)
        return groups

    down, up = bins(descent), bins(ascent)
    shared = down.keys() & up.keys()
    if len(shared) < 3:
        return None
    return round(median(median(up[key]) - median(down[key]) for key in shared), 2)


def _median_valid(values):
    valid = [value for value in values if value is not None and math.isfinite(value)]
    return median(valid) if len(valid) >= 2 else None


def _hip_angle(points):
    shoulder, hip, knee = (points.get(name) for name in ("shoulder", "hip", "knee"))
    if shoulder is None or hip is None or knee is None:
        return None
    a = (shoulder[0] - hip[0], shoulder[1] - hip[1])
    b = (knee[0] - hip[0], knee[1] - hip[1])
    if math.hypot(*a) == 0 or math.hypot(*b) == 0:
        return None
    return math.degrees(math.atan2(abs(a[0]*b[1] - a[1]*b[0]), a[0]*b[0] + a[1]*b[1]))


def _measure_geometry(start, bottom, end, frames, knees):
    result = {}
    before = range(start, min(start + 2, bottom - 1) + 1)
    after = range(max(bottom + 1, end - 2), end + 1)
    for label, measure in (
        ("knee", lambda frame: knees.get(frame)),
        ("hip", lambda frame: _hip_angle(frames.get(frame, {}))),
    ):
        first = _median_valid(measure(frame) for frame in before)
        last = _median_valid(measure(frame) for frame in after)
        result[f"{label}_return_delta_deg"] = round(last - first, 2) if first is not None and last is not None else None

    thigh = []
    for frame in range(max(start, bottom - 2), min(end, bottom + 2) + 1):
        points = frames.get(frame, {})
        hip, knee = points.get("hip"), points.get("knee")
        if hip is not None and knee is not None and hip != knee:
            thigh.append(math.degrees(math.atan2(hip[1] - knee[1], abs(hip[0] - knee[0]))))
    result["thigh_below_horizontal_deg"] = round(median(thigh), 2) if len(thigh) >= 3 else None
    return result


def measure_side_rep(rep, frames, knees, timestamps=None):
    """Return observations; contact and correction require separate validation."""
    result = {"trunk_lean_deg": None, "shank_lean_deg": None,
              "trunk_shank_deg": None, "strategy": None,
              "matched_trunk_lean_delta_deg": None}
    start, bottom, end = (int(rep[key]) for key in ("start_frame", "bottom_frame", "end_frame"))
    result.update(_measure_geometry(start, bottom, end, frames, knees))
    result.update(ascent_hip_lead_pct=None, ascent_trunk_delta_deg=None)
    result["ascent_control"] = {"status": "unavailable"}
    result["trunk_stability"] = {"status": "unavailable"}
    baseline = []
    for frame in range(max(0, start - 2), min(bottom, start + 2) + 1):
        points = frames.get(frame, {})
        ankle, toe = points.get("ankle"), points.get("toe")
        if ankle is not None and toe is not None:
            baseline.append((ankle, toe))
    if len(baseline) < 3:
        return result
    foot_length = median(math.dist(ankle, toe) for ankle, toe in baseline)
    forward = median(toe[0] - ankle[0] for ankle, toe in baseline)
    if foot_length <= 0 or abs(forward) < 0.5 * foot_length:
        return result
    facing = 1 if forward > 0 else -1

    def angles(frame):
        points = frames.get(frame, {})
        return (_lean(points.get("shoulder"), points.get("hip"), facing),
                _lean(points.get("knee"), points.get("ankle"), facing))

    if timestamps:
        bottom_ms = timestamps.get(bottom, math.nan)
        phases = {
            "bottom": [frame for frame in range(start, end + 1)
                       if abs(timestamps.get(frame, math.nan) - bottom_ms) <= 250],
            "ascent": list(range(bottom, end + 1)),
        }
        checks = {phase: _trunk_wobble(ids, angles, timestamps) for phase, ids in phases.items()}
        flagged = {phase: check for phase, check in checks.items() if check["status"] == "review"}
        status = "review" if flagged else (
            "not_observed" if all(check["status"] == "not_observed" for check in checks.values()) else "unavailable"
        )
        result["trunk_stability"] = {"status": status, "events": flagged}

    bottom_pairs = [angles(frame) for frame in range(max(start, bottom - 2), min(end, bottom + 2) + 1)]
    bottom_pairs = [(trunk, shank) for trunk, shank in bottom_pairs if trunk is not None and shank is not None]
    if len(bottom_pairs) >= 3 and math.isfinite(knees.get(bottom, math.nan)):
        result["trunk_lean_deg"] = round(median(trunk for trunk, _ in bottom_pairs), 2)
        result["shank_lean_deg"] = round(median(shank for _, shank in bottom_pairs), 2)
        difference = round(median(trunk - shank for trunk, shank in bottom_pairs), 2)
        result["trunk_shank_deg"] = difference
        result["strategy"] = "hip_bias" if difference > 10 else "knee_bias" if difference < -10 else "neutral"
    def phase_samples(first, last):
        return ((knees.get(frame, math.nan), angles(frame)[0])
                for frame in range(first, last + 1))

    result["matched_trunk_lean_delta_deg"] = _matched_lean(
        phase_samples(start, bottom - 1), phase_samples(bottom + 1, end)
    )
    # Compare paired shoulder/hip rises over the first 30% of knee extension.
    def torso_sample(frame):
        points = frames.get(frame, {})
        shoulder, hip = points.get("shoulder"), points.get("hip")
        lean = angles(frame)[0]
        return (shoulder, hip, lean) if lean is not None else None

    reference = [sample for frame in range(max(start, bottom - 2), bottom + 1)
                 if (sample := torso_sample(frame)) is not None]
    excursion = rep.get("right_peak_angle", math.nan) - rep["min_knee_angle"]
    early = []
    early_frames = []
    window_size = 0
    if excursion > 0:
        for frame in range(bottom + 1, end + 1):
            extension = knees.get(frame, math.nan) - rep["min_knee_angle"]
            if extension > 0.30 * excursion:
                break
            window_size += 1
            if extension > 0 and (sample := torso_sample(frame)) is not None:
                early.append(sample)
                early_frames.append(frame)
    if len(reference) >= 2 and len(early) >= 3:
        torso_length = median(math.dist(shoulder, hip) for shoulder, hip, _ in reference)
        offset = lambda samples: median(hip[1] - shoulder[1] for shoulder, hip, _ in samples)
        result["ascent_hip_lead_pct"] = round(100 * (offset(reference) - offset(early)) / torso_length, 2)
        result["ascent_trunk_delta_deg"] = round(median(p[2] for p in early) - median(p[2] for p in reference), 2)
        if len(early) / window_size >= 0.7:
            result["ascent_control"] = _classify_ascent(reference, early, early_frames, torso_length, timestamps)

    return result


def _trunk_wobble(frame_ids, angles, timestamps):
    samples = [(timestamps.get(frame, math.nan), angles(frame)[0]) for frame in frame_ids]
    valid = [(ms, lean) for ms, lean in samples if math.isfinite(ms) and lean is not None]
    if (len(valid) < 5 or len(valid) < 0.8 * len(samples)
            or valid[-1][0] - valid[0][0] < 240
            or any(not 0 < b[0] - a[0] <= 100 for a, b in zip(valid, valid[1:]))):
        return {"status": "unavailable"}

    # Trial criteria: smooth isolated pose jitter and require two opposing angular excursions.
    smooth = [(ms, median(lean for _, lean in valid[max(0, i - 1):i + 2]))
              for i, (ms, _) in enumerate(valid)]
    high = low = smooth[0]
    direction = 0
    for current in smooth[1:]:
        ms, lean = current
        if direction >= 0 and lean <= high[1] - 8 and ms - high[0] >= 120:
            if direction == 1:
                return {"status": "review", "start_sec": low[0] / 1000, "end_sec": ms / 1000}
            direction = -1
            low = current
        elif direction <= 0 and lean >= low[1] + 8 and ms - low[0] >= 120:
            if direction == -1:
                return {"status": "review", "start_sec": high[0] / 1000, "end_sec": ms / 1000}
            direction = 1
            high = current
        else:
            if direction >= 0 and lean > high[1]:
                high = current
            if direction <= 0 and lean < low[1]:
                low = current
    return {"status": "not_observed"}


def _classify_ascent(reference, early, frame_ids, torso_length, timestamps):
    reference_hip = median(hip[1] for _, hip, _ in reference)
    reference_gap = median(hip[1] - shoulder[1] for shoulder, hip, _ in reference)
    reference_lean = median(lean for _, _, lean in reference)
    run = []
    # Provisional project thresholds for video review, independent of scoring.
    for frame, (shoulder, hip, lean) in zip(frame_ids, early):
        lead = (reference_gap - (hip[1] - shoulder[1])) / torso_length
        if hip[1] >= reference_hip or lead < 0.05 or lean - reference_lean < 10:
            run.clear()
            continue
        if run and frame != run[-1] + 1:
            run.clear()
        run.append(frame)
    # Preserve the first qualifying interval even if the pattern disappears later.
        if len(run) == 3:
            event = {"status": "review", "start_frame": run[0], "end_frame": run[-1]}
            for label, key in (("start", "start_frame"), ("end", "end_frame")):
                ms = (timestamps or {}).get(event[key], math.nan)
                if math.isfinite(ms):
                    event[f"{label}_sec"] = round(ms / 1000, 3)
            return event
    return {"status": "not_observed"}
