"""Capture the standing composition from a validated side-view attempt."""

import math


def extract_capture_guide(attempts, landmarks, side, knees):
    offset = 0 if side == "LEFT" else 1
    joints = {name: index + offset for name, index in {
        "head": 7, "shoulder": 11, "hip": 23, "knee": 25, "ankle": 27,
        "heel": 29, "toe": 31,
    }.items()}
    frames = [frame for start in attempts["start_frame"]
              for frame in range(int(start), max(-1, int(start) - 3), -1)
              if knees.get(frame, 0) >= 165]
    if not frames:
        return None

    selected = landmarks.loc[
        landmarks["frame"].isin(frames) & landmarks["landmark_id"].isin(joints.values())
    ]
    rows_by_frame = {frame: {row.landmark_id: row for row in group.itertuples(index=False)}
                     for frame, group in selected.groupby("frame")}
    for frame in frames:
        rows = rows_by_frame.get(frame, {})
        if not all(index in rows for index in joints.values()):
            continue
        if not all(
            math.isfinite(row.width) and math.isfinite(row.height)
            and row.width > 0 and row.height > 0
            and 0 < row.x < 1 and 0 < row.y < 1
            and 0.5 <= row.visibility <= 1 and 0.5 <= getattr(row, "presence", 1) <= 1
            for row in rows.values()
        ):
            continue
        sizes = {(int(row.width), int(row.height)) for row in rows.values()}
        if len(sizes) != 1:
            continue
        width, height = sizes.pop()
        points = {name: {"x": float(rows[index].x) * width, "y": float(rows[index].y) * height}
                  for name, index in joints.items()}
        foot_y = max(points["heel"]["y"], points["toe"]["y"])
        head_radius = math.dist(tuple(points["shoulder"].values()), tuple(points["hip"].values())) * 0.15
        if not 0 < head_radius < points["head"]["y"] < points["hip"]["y"] < foot_y:
            continue
        return {"width": width, "height": height, "joints": points, "head_radius": head_radius}
    return None
