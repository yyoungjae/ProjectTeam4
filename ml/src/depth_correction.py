"""Build a local 2D depth comparison from an observed squat bottom pose."""

import math
from statistics import median


def _depth(rep, parallel):
    if parallel:
        return (rep.get("side_view") or {}).get("thigh_below_horizontal_deg")
    return rep.get("knee_flexion_deg")


def _finite(value):
    return isinstance(value, (float, int)) and math.isfinite(value)


def _pose_sequence(skeleton, parallel, target):
    points = {name: (joint["x"], joint["y"]) for name, joint in skeleton["joints"].items()}
    shoulder, hip, knee, ankle = (points[name] for name in ("shoulder", "hip", "knee", "ankle"))
    thigh = math.dist(hip, knee)
    shank = math.dist(knee, ankle)
    if min(thigh, shank, math.dist(shoulder, hip)) <= 0 or hip[0] == knee[0]:
        return None
    initial = math.atan2(hip[1] - knee[1], abs(hip[0] - knee[0]))
    direction = 1 if hip[0] > knee[0] else -1

    def pose(angle):
        next_hip = (knee[0] + direction * thigh * math.cos(angle), knee[1] + thigh * math.sin(angle))
        next_shoulder = (shoulder[0] + next_hip[0] - hip[0], shoulder[1] + next_hip[1] - hip[1])
        return {**points, "hip": next_hip, "shoulder": next_shoulder}

    def flexion(joints):
        h = joints["hip"]
        dot = (h[0] - knee[0]) * (ankle[0] - knee[0]) + (h[1] - knee[1]) * (ankle[1] - knee[1])
        return 180 - math.degrees(math.acos(max(-1.0, min(1.0, dot / (thigh * shank)))))

    def fits(joints):
        return (joints["hip"][1] < ankle[1]
                and all(0 <= x <= skeleton["image_width"] and 0 <= y <= skeleton["image_height"]
                        for x, y in joints.values()))

    start_flexion = flexion(points)
    if (parallel and initial >= 0) or (not parallel and start_flexion >= target):
        return None
    limit = max(initial, math.radians(35))
    for step in range(1, 181):
        angle = initial + math.radians(step / 2)
        if angle > limit:
            break
        candidate = pose(angle)
        if not fits(candidate):
            return None
        reached = angle >= math.radians(target) if parallel else flexion(candidate) >= target
        if reached and flexion(candidate) > start_flexion:
            samples = [points] + [pose(initial + (angle - initial) * i / 20) for i in range(1, 21)]
            if not all(fits(sample) for sample in samples):
                return None
            return [
                {"progress": i / 20, "joints": {name: {"x": x, "y": y} for name, (x, y) in sample.items()}}
                for i, sample in enumerate(samples)
            ]
    return None


def _upper_sequence(frame, skeleton):
    joints = frame["joints"]
    shoulder, hip = joints["shoulder"], joints["hip"]
    dx, dy = shoulder["x"] - hip["x"], hip["y"] - shoulder["y"]
    length = math.hypot(dx, dy)
    if dy <= 0 or length <= 0:
        return None
    initial = math.atan2(dx, dy)
    limit = math.radians(45)
    if abs(initial) <= limit + 1e-9:
        return None
    target = math.copysign(limit, initial)
    frames = []
    for i in range(21):
        angle = initial + (target - initial) * i / 20
        x, y = hip["x"] + length * math.sin(angle), hip["y"] - length * math.cos(angle)
        if not (0 <= x <= skeleton["image_width"] and 0 <= y <= skeleton["image_height"]):
            return None
        frames.append({"progress": i / 20, "joints": {**joints, "shoulder": {"x": x, "y": y}}})
    frames[0] = frame
    return frames


def _example(rep, skeleton, depth_frames, gap):
    stages = []
    frames = depth_frames or [{"progress": 0, "joints": {
        name: {"x": joint["x"], "y": joint["y"]} for name, joint in skeleton["joints"].items()
    }}]
    if depth_frames:
        stages.append({"type": "depth", "start": 0, "end": len(frames) - 1})
    measured = (rep.get("side_view") or {}).get("trunk_lean_deg")
    upper = _upper_sequence(frames[-1], skeleton) if _finite(measured) and abs(measured) > 45 else None
    if upper:
        start = len(frames) - 1
        frames = frames + upper[1:]
        stages.append({"type": "upper", "start": start, "end": len(frames) - 1})
    if not stages:
        return None
    return {"rep_id": rep["rep_id"], "depth_gap_deg": round(gap, 2) if gap is not None else None,
            "source": skeleton, "stages": stages,
            "keyframes": [{**frame, "progress": i / (len(frames) - 1)} for i, frame in enumerate(frames)]}


def build_depth_correction(analysis, *, parallel_goal=True, depth_goal_deg=None):
    """Return feasible 2D depth and upper-body examples."""
    if not parallel_goal and (not _finite(depth_goal_deg) or not 0 < depth_goal_deg <= 180):
        return {"status": "unavailable", "reason": "invalid_depth_goal"}
    threshold = -3 if parallel_goal else depth_goal_deg
    target = 4 if parallel_goal else depth_goal_deg
    candidates, upper_only = [], []
    segment_samples = {name: [] for name in ("knee", "hip", "shoulder", "toe")}
    for rep in analysis.get("basic_posture", []):
        value = _depth(rep, parallel_goal)
        skeleton = rep.get("bottom_skeleton") or {}
        if skeleton.get("status") != "measured":
            continue
        joints = skeleton["joints"]
        for child, parent in (("knee", "ankle"), ("hip", "knee"), ("shoulder", "hip"), ("toe", "ankle")):
            if child in joints:
                length = math.hypot(joints[child]["x"] - joints[parent]["x"],
                                    joints[child]["y"] - joints[parent]["y"])
                if math.isfinite(length) and length > 0:
                    segment_samples[child].append(length)
        shallow = _finite(value) and value < threshold
        sequence = _pose_sequence(skeleton, parallel_goal, target) if shallow else None
        gap = (-value if parallel_goal else target - value) if sequence else None
        example = _example(rep, skeleton, sequence, gap)
        if example and sequence:
            candidates.append(example)
        elif example:
            upper_only.append((abs(rep["side_view"]["trunk_lean_deg"]) - 45, example))
    if not candidates and not upper_only:
        return {"status": "unavailable", "reason": "no_feasible_correction"}

    largest = None
    if candidates:
        center = median(item["depth_gap_deg"] for item in candidates)
        representative = min(candidates, key=lambda item: (abs(item["depth_gap_deg"] - center),
                                                            -item["source"]["confidence"], item["rep_id"]))
        largest = max(candidates, key=lambda item: (item["depth_gap_deg"], item["source"]["confidence"],
                                                    -item["rep_id"]))
        if largest["rep_id"] == representative["rep_id"]:
            largest = None
    else:
        center = median(gap for gap, _ in upper_only)
        representative = min(upper_only, key=lambda pair: (abs(pair[0] - center),
                                                            -pair[1]["source"]["confidence"], pair[1]["rep_id"]))[1]
    return {"status": "available", "type": "posture_2d_example",
            "segment_lengths": {name: median(values) for name, values in segment_samples.items() if values},
            "goal": "parallel" if parallel_goal else "knee_flexion",
            "target_deg": target, "eligible_rep_count": len(candidates) or len(upper_only),
            "representative": representative,
            "largest_gap": largest}
