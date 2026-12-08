"""Export the observed side-view skeleton at a repetition's detected bottom."""

import math


_JOINT_IDS = {
    "LEFT": {"shoulder": 11, "hip": 23, "knee": 25, "ankle": 27, "toe": 31},
    "RIGHT": {"shoulder": 12, "hip": 24, "knee": 26, "ankle": 28, "toe": 32},
}
_REQUIRED = {"shoulder", "hip", "knee", "ankle"}
_MIN_CONFIDENCE = 0.5


def extract_bottom_skeletons(attempts, landmarks, side):
    """Return JSON-safe source poses indexed by repetition ID."""
    bottom_frames = set(attempts["bottom_frame"])
    rows_by_frame = {}
    selected_ids = _JOINT_IDS[side]
    for row in landmarks.loc[landmarks["frame"].isin(bottom_frames)].itertuples(index=False):
        if row.landmark_id in selected_ids.values():
            rows_by_frame.setdefault(row.frame, {})[row.landmark_id] = row

    skeletons = {}
    for attempt in attempts.itertuples(index=False):
        frame = int(attempt.bottom_frame)
        result = {
            "rep_id": int(attempt.rep_id),
            "frame": frame,
            "timestamp_ms": float(attempt.bottom_time_ms),
            "side": side,
            "coordinate_system": "image_pixels_x_right_y_down",
            "status": "unavailable",
        }
        skeletons[result["rep_id"]] = result
        rows = rows_by_frame.get(frame, {})
        if not rows:
            result["reason"] = "bottom_landmarks_missing"
            continue

        joints = {}
        sizes = set()
        for name, index in selected_ids.items():
            row = rows.get(index)
            if row is None:
                continue
            confidence_values = [row.visibility]
            if hasattr(row, "presence"):
                confidence_values.append(row.presence)
            if not all(math.isfinite(value) and _MIN_CONFIDENCE <= value <= 1
                       for value in confidence_values):
                continue
            if not (math.isfinite(row.width) and math.isfinite(row.height)
                    and row.width > 0 and row.height > 0
                    and math.isfinite(row.x) and math.isfinite(row.y)
                    and 0 <= row.x <= 1 and 0 <= row.y <= 1):
                continue
            sizes.add((int(row.width), int(row.height)))
            joints[name] = {
                "x": float(row.x * row.width),
                "y": float(row.y * row.height),
                "confidence": float(min(confidence_values)),
            }

        missing = sorted(_REQUIRED - joints.keys())
        if missing:
            result.update(reason="required_joints_unreliable", missing_joints=missing)
            continue
        if len(sizes) != 1:
            result["reason"] = "inconsistent_image_size"
            continue
        width, height = sizes.pop()
        result.update(status="measured", image_width=width, image_height=height,
                      confidence=min(joints[name]["confidence"] for name in _REQUIRED),
                      joints=joints)
    return skeletons
