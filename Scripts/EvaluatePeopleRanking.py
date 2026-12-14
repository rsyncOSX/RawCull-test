#!/usr/bin/env python3
"""Evaluate primary human face sharpness against labeled keeper choices.

Group mode (--group) takes either association:
- manual: each frame has "face_details", keyed by labeler-assigned track IDs listed in
  "relevant_human_face_ids", and the burst sets "verified_group_human_cohort".
- automatic, as RawCull's PeopleRankingPreview does it: each frame has "faces", a list of
  {"bounds": [x, y, width, height] (normalized, top-left origin), "local_detail": number,
  optional "eye_state": "open" | "closed" | "unknown", optional "track": labeler ID}.
  Faces are matched frame to frame by overlap; when every face has a "track", the burst
  also reports whether that matching agreed with the labels. Frames where any face has
  closed eyes move last, as EyeAwarePeopleRanking does.
"""

import argparse
import json
import math
from pathlib import Path


PRIMARY_POLICY_VERSION = 1
GROUP_POLICY_VERSION = 2  # 2: automatic association and eye state, as in RawCull build 482.
MAX_ADJUSTMENT = 1.5  # In baseline rank positions. Tune on a separate corpus.
# PeopleRankingPreview.minimumFaceOverlap and comparableFaceSizes' maximum ratio.
MINIMUM_FACE_OVERLAP = 0.3
MAXIMUM_FACE_SIZE_RATIO = 1.25


def usable_detail(value):
    return type(value) in (int, float) and math.isfinite(value) and value > 0


def relative_minimum(tracks):
    """Per frame, the least detailed face, each face divided by its own best frame.
    tracks[face][frame]; mirrors PeopleRankingPreview.groupScores."""
    peaks = [max(track) for track in tracks]
    return [min(track[frame] / peak for track, peak in zip(tracks, peaks))
            for frame in range(len(tracks[0]))]


def overlap(first, second):
    """Intersection over union of two [x, y, width, height] boxes."""
    width = min(first[0] + first[2], second[0] + second[2]) - max(first[0], second[0])
    height = min(first[1] + first[3], second[1] + second[3]) - max(first[1], second[1])
    if width <= 0 or height <= 0:
        return 0.0
    shared = width * height
    union = first[2] * first[3] + second[2] * second[3] - shared
    return shared / union if union > 0 else 0.0


def match_faces(frames):
    """Mirrors PeopleRankingPreview.matchedFaces. frames[frame] is a list of boxes.
    Returns (tracks, None) with tracks[face][frame] = index, or (None, failed frame)."""
    count = len(frames[0])
    if count == 0:
        return None, 0
    tracks = [[index] for index in range(count)]
    for frame_index in range(1, len(frames)):
        boxes = frames[frame_index]
        if len(boxes) != count:
            return None, frame_index
        if count == 1:
            tracks[0].append(0)
            continue
        previous = frames[frame_index - 1]
        pairs = []
        for track_index, track in enumerate(tracks):
            for face_index, box in enumerate(boxes):
                value = overlap(previous[track[-1]], box)
                if value >= MINIMUM_FACE_OVERLAP:
                    pairs.append((-value, track_index, face_index))
        pairs.sort()
        assigned, taken = [None] * count, set()
        for _, track_index, face_index in pairs:
            if assigned[track_index] is None and face_index not in taken:
                assigned[track_index] = face_index
                taken.add(face_index)
        if None in assigned:
            return None, frame_index
        for track, face_index in zip(tracks, assigned):
            track.append(face_index)
    return tracks, None


def comparable_sizes(sizes):
    """Mirrors PeopleRankingPreview.comparableFaceSizes over (width, height) pairs."""
    for dimension in zip(*sizes):
        if not all(usable_detail(value) for value in dimension):
            return False
        if max(dimension) > min(dimension) * MAXIMUM_FACE_SIZE_RATIO:
            return False
    return True


def frame_eye_state(faces):
    """Mirrors EyeStatePolicy.frame: closed if any face is, open if all are."""
    states = [face.get("eye_state") for face in faces]
    if any(state is None for state in states):
        return None
    if "closed" in states:
        return "closed"
    return "open" if all(state == "open" for state in states) else "unknown"


def usable_box(value):
    return (isinstance(value, list) and len(value) == 4
            and all(type(part) in (int, float) and math.isfinite(part) for part in value)
            and value[2] > 0 and value[3] > 0)


def automatic_group(frames):
    """Returns (scores, eye states, association agreement, reason)."""
    faces = [frame.get("faces") for frame in frames]
    if not all(isinstance(frame, list) and frame for frame in faces):
        return None, None, None, "no_face"
    if any(len(frame) != len(faces[0]) for frame in faces):
        return None, None, None, "face_count_differs"
    if not all(isinstance(face, dict) and usable_box(face.get("bounds")) for frame in faces for face in frame):
        return None, None, None, "missing_or_invalid_bounds"
    if not all(usable_detail(face.get("local_detail")) for frame in faces for face in frame):
        return None, None, None, "missing_or_invalid_detail"
    tracks, _ = match_faces([[face["bounds"] for face in frame] for frame in faces])
    if tracks is None:
        return None, None, None, "faces_unmatched"
    for track in tracks:
        if not comparable_sizes([tuple(faces[frame][index]["bounds"][2:]) for frame, index in enumerate(track)]):
            return None, None, None, "face_sizes_differ"
    scores = relative_minimum([[faces[frame][index]["local_detail"] for frame, index in enumerate(track)]
                               for track in tracks])
    labels = [[faces[frame][index].get("track") for frame, index in enumerate(track)] for track in tracks]
    agrees = None
    if all(isinstance(label, str) and label for track in labels for label in track):
        agrees = all(len(set(track)) == 1 for track in labels) and len({track[0] for track in labels}) == len(labels)
    return scores, [frame_eye_state(frame) for frame in faces], agrees, "compared"


def closed_last(positions, states):
    """Mirrors EyeAwarePeopleRanking.order: closed-eye frames last, unless all or none are."""
    closed = [index for index in positions if states[index] == "closed"]
    if not closed or len(closed) == len(positions):
        return positions
    return [index for index in positions if states[index] != "closed"] + closed


def group_details(burst, frames):
    # Track IDs are assigned by the labeler. Vision observation IDs are frame-local.
    cohort = burst.get("relevant_human_face_ids", [])
    if (burst.get("verified_group_human_cohort") is not True
            or not isinstance(cohort, list)
            or len(cohort) < 2
            or any(not isinstance(face, str) or not face for face in cohort)
            or len(set(cohort)) != len(cohort)):
        return None
    details = []
    for frame in frames:
        faces = frame.get("face_details")
        if (not isinstance(faces, dict)
                or faces.keys() != set(cohort)
                or not all(usable_detail(value) for value in faces.values())):
            return None
        details.append(faces)

    # Normalize within each person before comparing the least sharp relevant face.
    return relative_minimum([[frame[face] for frame in details] for face in cohort])


def evaluate_burst(burst, *, group=False):
    frames = burst["frames"]
    baseline = [frame["id"] for frame in frames]
    keepers = set(burst["acceptable_keepers"])
    if not baseline or len(set(baseline)) != len(baseline):
        raise ValueError("Each burst needs a nonempty baseline with unique frame IDs")
    if not keepers or not keepers.issubset(baseline):
        raise ValueError("Each burst needs keeper labels drawn from its baseline")

    candidate = baseline
    reason = "unverified_cohort"
    states = None
    extra = {}
    if len(frames) >= 2:
        automatic = group and all("faces" in frame for frame in frames)
        if automatic:
            details, states, agrees, reason = automatic_group(frames)
            extra = {"association": "automatic"}
            if agrees is not None:
                extra["association_matches_labels"] = agrees
        elif group:
            details = group_details(burst, frames)
            extra = {"association": "manual"}
            if details is None:
                reason = "unverified_or_incomplete_group_cohort"
        else:
            details = ([frame.get("local_detail") for frame in frames]
                       if burst.get("verified_primary_human_cohort") is True else None)

        if details is not None:
            descriptors = [frame.get("evidence_descriptor") for frame in frames]
            if not descriptors[0] or any(value != descriptors[0] for value in descriptors):
                reason = "incompatible_evidence"
            elif not all(usable_detail(value) for value in details):
                reason = "missing_or_invalid_detail"
            else:
                peak = max(details)
                positions = sorted(
                    range(len(frames)),
                    key=lambda index: index - MAX_ADJUSTMENT * (details[index] / peak),
                )
                if states is not None:
                    moved = closed_last(positions, states)
                    extra["closed_eye_frames_moved"] = sum(states[index] == "closed" for index in positions) if moved != positions else 0
                    positions = moved
                candidate = [baseline[index] for index in positions]
                reason = "compared"

    return {
        "id": burst["id"],
        "reason": reason,
        "baseline_order": baseline,
        "candidate_order": candidate,
        "winner_changed": baseline[0] != candidate[0],
        "baseline_hit": baseline[0] in keepers,
        "candidate_hit": candidate[0] in keepers,
        **extra,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--group", action="store_true", help="Evaluate groups: manually associated (face_details) or matched automatically like RawCull (faces)")
    args = parser.parse_args()
    try:
        results = [evaluate_burst(burst, group=args.group) for burst in json.loads(args.manifest.read_text())]
        if not results:
            raise ValueError("The manifest needs at least one labeled burst")
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.error(str(error))

    compared = [result for result in results if result["reason"] == "compared"]
    print(json.dumps({
        "policy_version": GROUP_POLICY_VERSION if args.group else PRIMARY_POLICY_VERSION,
        **({"mode": "group"} if args.group else {}),
        "burst_count": len(results),
        "compared_count": len(compared),
        "winner_changes": sum(result["winner_changed"] for result in compared),
        "baseline_hits": sum(result["baseline_hit"] for result in compared),
        "candidate_hits": sum(result["candidate_hit"] for result in compared),
        "improvements": sum(result["candidate_hit"] and not result["baseline_hit"] for result in compared),
        "regressions": sum(result["baseline_hit"] and not result["candidate_hit"] for result in compared),
        **({"association_checked": sum("association_matches_labels" in result for result in results),
            "association_mismatches": sum(result.get("association_matches_labels") is False for result in results)}
           if args.group else {}),
        "bursts": results,
    }, indent=2))


if __name__ == "__main__":
    main()
