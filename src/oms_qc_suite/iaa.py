"""Inter-Annotator Agreement (R1 vs R2) engine for Day 22 OMS boxes and Pose 17.

Features:
- Optimal one-to-one bipartite box assignment (exact Hungarian / Kuhn-Munkres in pure NumPy)
  alongside greedy matching telemetry.
- Cohen's Kappa and Krippendorff's Alpha (nominal) for OMS attributes (label, seat, age, belt,
  can_review, occluded) with confusion matrices.
- Critical Child Disagreement gate (flags any child mismatch/omission that could trigger Rework).
- Pose 17 agreement: joint-state Kappa, PCK@5px (visible), PCK@20px (occluded), COCO-style OKS,
  per-joint error breakdown, and Left/Right parity swap detection via ``oms_lab.pose_score.flip_points``.
- Candidate ``review_log.csv`` row export for human adjudication (read-only).
"""

from __future__ import annotations

import csv
import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import numpy as np

from oms_lab.match import iou, match_boxes
from oms_lab.normalize import read_jsonl
from oms_lab.pose_score import flip_points, score_pose
from oms_lab.schema import POSE_IDS, iou_pass_threshold

# OKS per-keypoint sigmas adapted for 17-joint cabin pose (head tighter, limbs moderate).
OKS_SIGMAS: dict[int, float] = {
    1: 0.026,
    2: 0.025, 3: 0.025,
    4: 0.035, 5: 0.035,
    6: 0.079, 7: 0.079,
    8: 0.072, 9: 0.072,
    10: 0.062, 11: 0.062,
    12: 0.107, 13: 0.107,
    14: 0.087, 15: 0.087,
    16: 0.089, 17: 0.089,
}

JOINT_NAMES: dict[int, str] = {
    1: "nose",
    2: "eye_right_img", 3: "eye_left_img",
    4: "ear_right_img", 5: "ear_left_img",
    6: "shoulder_right_img", 7: "shoulder_left_img",
    8: "elbow_right_img", 9: "elbow_left_img",
    10: "wrist_right_img", 11: "wrist_left_img",
    12: "hip_right_img", 13: "hip_left_img",
    14: "knee_right_img", 15: "knee_left_img",
    16: "ankle_right_img", 17: "ankle_left_img",
}


def hungarian_max_weight(weights: np.ndarray) -> list[tuple[int, int]]:
    """Solve rectangular maximum-weight bipartite assignment via Kuhn-Munkres (O(N^3)).

    Pure-NumPy implementation so no SciPy dependency is needed.
    """
    n_rows, n_cols = weights.shape
    if n_rows == 0 or n_cols == 0:
        return []
    transposed = False
    mat = np.asarray(weights, dtype=np.float64)
    if n_rows > n_cols:
        mat = mat.T
        n_rows, n_cols = mat.shape
        transposed = True

    max_val = float(np.max(mat))
    cost = max_val - mat
    # Standard 1-indexed Jonker-Volgenant / Kuhn-Munkres shortest-augmenting-path solver
    u = np.zeros(n_rows + 1, dtype=np.float64)
    v = np.zeros(n_cols + 1, dtype=np.float64)
    p = np.zeros(n_cols + 1, dtype=np.int64)
    way = np.zeros(n_cols + 1, dtype=np.int64)

    for i in range(1, n_rows + 1):
        p[0] = i
        j0 = 0
        minv = np.full(n_cols + 1, np.inf, dtype=np.float64)
        used = np.zeros(n_cols + 1, dtype=bool)
        while True:
            used[j0] = True
            i0 = int(p[j0])
            delta = np.inf
            j1 = 0
            for j in range(1, n_cols + 1):
                if not used[j]:
                    cur = cost[i0 - 1, j - 1] - u[i0] - v[j]
                    if cur < minv[j]:
                        minv[j] = cur
                        way[j] = j0
                    if minv[j] < delta:
                        delta = minv[j]
                        j1 = j
            for j in range(n_cols + 1):
                if used[j]:
                    u[int(p[j])] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while True:
            j1 = int(way[j0])
            p[j0] = p[j1]
            j0 = j1
            if j0 == 0:
                break

    pairs: list[tuple[int, int]] = []
    for j in range(1, n_cols + 1):
        if p[j] != 0:
            r_idx, c_idx = int(p[j]) - 1, j - 1
            pairs.append((c_idx, r_idx) if transposed else (r_idx, c_idx))
    pairs.sort()
    return pairs


def match_boxes_optimal(
    r1_boxes: list[dict[str, Any]],
    r2_boxes: list[dict[str, Any]],
    min_iou: float = 0.5,
) -> dict[str, Any]:
    """Match R1 and R2 boxes optimally maximizing total IoU subject to IoU >= min_iou."""
    if not r1_boxes or not r2_boxes:
        return {
            "matches": [],
            "unmatched_r1": list(r1_boxes),
            "unmatched_r2": list(r2_boxes),
        }
    mat = np.zeros((len(r1_boxes), len(r2_boxes)), dtype=np.float64)
    for i, b1 in enumerate(r1_boxes):
        for j, b2 in enumerate(r2_boxes):
            s = iou(b1["bbox"], b2["bbox"])
            mat[i, j] = s if s >= min_iou else 0.0

    raw_pairs = hungarian_max_weight(mat)
    used_1: set[int] = set()
    used_2: set[int] = set()
    matches: list[dict[str, Any]] = []
    for i, j in raw_pairs:
        s = float(mat[i, j])
        if s >= min_iou:
            used_1.add(i)
            used_2.add(j)
            matches.append({"r1": r1_boxes[i], "r2": r2_boxes[j], "iou": s})

    matches.sort(key=lambda m: (-m["iou"], m["r1"]["annotation_uid"], m["r2"]["annotation_uid"]))
    return {
        "matches": matches,
        "unmatched_r1": [r1_boxes[i] for i in range(len(r1_boxes)) if i not in used_1],
        "unmatched_r2": [r2_boxes[j] for j in range(len(r2_boxes)) if j not in used_2],
    }


def cohen_kappa(pairs: list[tuple[Any, Any]]) -> dict[str, Any]:
    """Compute exact agreement, Cohen's Kappa, Krippendorff's nominal Alpha, and confusion counts."""
    n = len(pairs)
    if n == 0:
        return {
            "n": 0,
            "agreement": None,
            "cohen_kappa": None,
            "krippendorff_alpha": None,
            "confusion": {},
        }
    norm_pairs = [(str(a), str(b)) for a, b in pairs]
    agree = sum(1 for a, b in norm_pairs if a == b)
    p_o = agree / n

    c1 = Counter(a for a, _ in norm_pairs)
    c2 = Counter(b for _, b in norm_pairs)
    cats = sorted(set(c1) | set(c2))
    p_e = sum((c1[k] / n) * (c2[k] / n) for k in cats)

    if abs(1.0 - p_e) < 1e-12:
        kappa = 1.0 if abs(1.0 - p_o) < 1e-12 else 0.0
    else:
        kappa = (p_o - p_e) / (1.0 - p_e)

    # Nominal Krippendorff's Alpha for 2 raters with complete paired units:
    # D_o = (n - agree) / n; D_e = 1 - sum_c n_c(n_c - 1) / (2n(2n - 1))
    total_vals = 2 * n
    n_c = Counter()
    for a, b in norm_pairs:
        n_c[a] += 1
        n_c[b] += 1
    d_o = (n - agree) / n
    d_e = 1.0 - sum(cnt * (cnt - 1) for cnt in n_c.values()) / (total_vals * (total_vals - 1))
    if abs(d_e) < 1e-12:
        alpha = 1.0 if abs(d_o) < 1e-12 else 0.0
    else:
        alpha = 1.0 - (d_o / d_e)

    confusion: dict[str, int] = {}
    for a, b in norm_pairs:
        key = f"{a} -> {b}"
        confusion[key] = confusion.get(key, 0) + 1

    return {
        "n": n,
        "agreement": round(p_o, 4),
        "cohen_kappa": round(kappa, 4),
        "krippendorff_alpha": round(alpha, 4),
        "confusion": dict(sorted(confusion.items())),
    }


def _box_area(bbox: list[float] | None) -> float:
    if not bbox or len(bbox) != 4:
        return 0.0
    return max(0.0, float(bbox[2]) - float(bbox[0])) * max(0.0, float(bbox[3]) - float(bbox[1]))


def compute_oks(
    pts_a: list[dict[str, Any]],
    pts_b: list[dict[str, Any]],
    scale_area: float,
) -> float | None:
    """Compute COCO-style Object Keypoint Similarity over mutually visible/occluded joints."""
    if scale_area <= 1.0:
        return None
    by_a = {int(p["id"]): p for p in pts_a}
    by_b = {int(p["id"]): p for p in pts_b}
    vals: list[float] = []
    for pid in POSE_IDS:
        pa, pb = by_a.get(pid), by_b.get(pid)
        if not pa or not pb:
            continue
        if pa.get("state") == "outside" or pb.get("state") == "outside":
            continue
        if pa.get("x") is None or pb.get("x") is None:
            continue
        dx = float(pa["x"]) - float(pb["x"])
        dy = float(pa["y"]) - float(pb["y"])
        d2 = dx * dx + dy * dy
        sigma = OKS_SIGMAS.get(pid, 0.07)
        denom = 2.0 * scale_area * ((2.0 * sigma) ** 2)
        vals.append(math.exp(-d2 / denom))
    if not vals:
        return None
    return float(sum(vals) / len(vals))


def _pose_mean_dist(pts_a: list[dict[str, Any]], pts_b: list[dict[str, Any]]) -> float | None:
    by_a = {int(p["id"]): p for p in pts_a}
    by_b = {int(p["id"]): p for p in pts_b}
    dists: list[float] = []
    for pid in POSE_IDS:
        pa, pb = by_a.get(pid), by_b.get(pid)
        if not pa or not pb:
            continue
        if pa.get("state") == "outside" or pb.get("state") == "outside":
            continue
        if pa.get("x") is None or pb.get("x") is None:
            continue
        dists.append(math.hypot(float(pa["x"]) - float(pb["x"]), float(pa["y"]) - float(pb["y"])))
    return None if not dists else float(sum(dists) / len(dists))


def _load_norm_dir(norm_dir: Path) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    for req in ("images.jsonl", "boxes.jsonl", "poses.jsonl"):
        if not (norm_dir / req).is_file():
            raise FileNotFoundError(norm_dir / req)
    images = {row["image_uid"]: row for row in read_jsonl(norm_dir / "images.jsonl")}
    boxes = read_jsonl(norm_dir / "boxes.jsonl")
    poses = read_jsonl(norm_dir / "poses.jsonl")
    return images, boxes, poses


def compare_r1_r2(
    r1_dir: Path,
    r2_dir: Path,
    thresholds: dict[str, Any],
    *,
    intersect_only: bool = True,
) -> dict[str, Any]:
    """Compare normalized R1 (primary) and R2 (independent double annotation) directories.

    Returns structured agreement metrics, per-image diffs, critical child alerts,
    and candidate rows for ``qc/review_log.csv``.
    """
    r1_imgs, r1_boxes, r1_poses = _load_norm_dir(r1_dir)
    r2_imgs, r2_boxes, r2_poses = _load_norm_dir(r2_dir)

    # Intersect separately for OMS images (those present in R2 images or boxes) and Pose images
    r1_by_uid_boxes: dict[str, list[dict[str, Any]]] = defaultdict(list)
    r2_by_uid_boxes: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for b in r1_boxes:
        r1_by_uid_boxes[b["image_uid"]].append(b)
    for b in r2_boxes:
        r2_by_uid_boxes[b["image_uid"]].append(b)

    r1_by_uid_poses: dict[str, list[dict[str, Any]]] = defaultdict(list)
    r2_by_uid_poses: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for p in r1_poses:
        r1_by_uid_poses[p["image_uid"]].append(p)
    for p in r2_poses:
        r2_by_uid_poses[p["image_uid"]].append(p)

    if intersect_only:
        shared_uids = sorted(set(r1_imgs) & set(r2_imgs))
    else:
        shared_uids = sorted(set(r1_imgs) | set(r2_imgs))

    # OMS shared images: images present in R2 that have R2 boxes OR are not pose-only
    oms_uids = [
        uid for uid in shared_uids
        if uid in r2_by_uid_boxes or (uid not in r2_by_uid_poses and uid in r1_by_uid_boxes)
    ]
    pose_uids = [
        uid for uid in shared_uids
        if uid in r2_by_uid_poses or (r2_imgs.get(uid, {}).get("pose_required") is True and uid in r1_by_uid_poses)
    ]

    min_iou = float(thresholds.get("association_iou", 0.5))
    attr_pairs: dict[str, list[tuple[Any, Any]]] = {
        "label": [],
        "seat": [],
        "age": [],
        "belt": [],
        "can_review": [],
        "occluded": [],
    }
    ious: list[float] = []
    iou_pass_hits = 0
    iou_pass_total = 0
    greedy_diff_count = 0

    total_matched = 0
    total_r1_only = 0
    total_r2_only = 0
    disagreements: list[dict[str, Any]] = []
    critical_child_alerts: list[dict[str, Any]] = []
    review_candidates: list[dict[str, str]] = []
    per_image_visual: dict[str, dict[str, Any]] = {}

    for uid in oms_uids:
        img_meta = r1_imgs.get(uid) or r2_imgs.get(uid) or {"image_uid": uid, "file_name": uid, "width": 960, "height": 640}
        fname = img_meta["file_name"]
        b1_list = r1_by_uid_boxes.get(uid, [])
        b2_list = r2_by_uid_boxes.get(uid, [])

        opt = match_boxes_optimal(b1_list, b2_list, min_iou=min_iou)
        greedy = match_boxes(b1_list, b2_list, min_iou=min_iou)
        if len(opt["matches"]) != len(greedy["matches"]):
            greedy_diff_count += 1

        total_matched += len(opt["matches"])
        total_r1_only += len(opt["unmatched_r1"])
        total_r2_only += len(opt["unmatched_r2"])

        img_diffs: list[dict[str, Any]] = []
        for pair in opt["matches"]:
            b1, b2, s = pair["r1"], pair["r2"], float(pair["iou"])
            ious.append(s)
            bar = iou_pass_threshold(b1["bbox"], thresholds)
            iou_ok = True
            if bar is not None:
                iou_pass_total += 1
                if s + 1e-9 >= bar:
                    iou_pass_hits += 1
                else:
                    iou_ok = False

            attr_pairs["label"].append((b1.get("label"), b2.get("label")))
            attr_pairs["seat"].append((b1.get("seat"), b2.get("seat")))
            attr_pairs["occluded"].append((bool(b1.get("occluded", False)), bool(b2.get("occluded", False))))

            diffs_here: list[str] = []
            if b1.get("label") != b2.get("label"):
                diffs_here.append(f"label: R1={b1.get('label')} vs R2={b2.get('label')}")
            if b1.get("seat") != b2.get("seat"):
                diffs_here.append(f"seat: R1={b1.get('seat')} vs R2={b2.get('seat')}")
            if bool(b1.get("occluded", False)) != bool(b2.get("occluded", False)):
                diffs_here.append(f"occluded: R1={b1.get('occluded')} vs R2={b2.get('occluded')}")

            if b1.get("label") == "person" and b2.get("label") == "person":
                attr_pairs["age"].append((b1.get("age"), b2.get("age")))
                attr_pairs["belt"].append((b1.get("belt"), b2.get("belt")))
                attr_pairs["can_review"].append((bool(b1.get("can_review", False)), bool(b2.get("can_review", False))))
                if b1.get("age") != b2.get("age"):
                    diffs_here.append(f"age: R1={b1.get('age')} vs R2={b2.get('age')}")
                if b1.get("belt") != b2.get("belt"):
                    diffs_here.append(f"belt: R1={b1.get('belt')} vs R2={b2.get('belt')}")
                if bool(b1.get("can_review", False)) != bool(b2.get("can_review", False)):
                    diffs_here.append(f"can_review: R1={b1.get('can_review')} vs R2={b2.get('can_review')}")

            if not iou_ok and bar is not None:
                diffs_here.append(f"iou={s:.3f} < {bar:.2f}")

            r1_is_child = b1.get("label") == "person" and b1.get("age") == "child"
            r2_is_child = b2.get("label") == "person" and b2.get("age") == "child"
            is_child_crit = r1_is_child != r2_is_child

            if diffs_here:
                entry = {
                    "kind": "box_mismatch",
                    "severity": "CRITICAL" if is_child_crit else "REVIEW",
                    "image": fname,
                    "image_uid": uid,
                    "r1_uid": b1["annotation_uid"],
                    "r2_uid": b2["annotation_uid"],
                    "iou": round(s, 4),
                    "details": "; ".join(diffs_here),
                }
                disagreements.append(entry)
                img_diffs.append(entry)
                if is_child_crit:
                    critical_child_alerts.append(entry)
                review_candidates.append({
                    "image": fname,
                    "issue": f"R2_OMS_DIFF ({b1['annotation_uid']} vs {b2['annotation_uid']}): {'; '.join(diffs_here)}",
                    "status": "open",
                    "reason": "TODO: Reviewer mo anh doi chieu guideline va chot R1/R2",
                    "reviewer": "E - Luong Duc Manh",
                })

        for b1 in opt["unmatched_r1"]:
            is_child = b1.get("label") == "person" and b1.get("age") == "child"
            entry = {
                "kind": "r1_only_box",
                "severity": "CRITICAL" if is_child else "REVIEW",
                "image": fname,
                "image_uid": uid,
                "r1_uid": b1["annotation_uid"],
                "r2_uid": None,
                "iou": 0.0,
                "details": f"Box chi co o R1: {b1.get('label')} seat={b1.get('seat')} age={b1.get('age')}",
            }
            disagreements.append(entry)
            img_diffs.append(entry)
            if is_child:
                critical_child_alerts.append(entry)
            review_candidates.append({
                "image": fname,
                "issue": f"R2_OMS_MISSING_IN_R2 ({b1['annotation_uid']}): {entry['details']}",
                "status": "open",
                "reason": "TODO: Reviewer kiem tra anh xac nhan box R1 la dung hay thua",
                "reviewer": "E - Luong Duc Manh",
            })

        for b2 in opt["unmatched_r2"]:
            is_child = b2.get("label") == "person" and b2.get("age") == "child"
            entry = {
                "kind": "r2_only_box",
                "severity": "CRITICAL" if is_child else "REVIEW",
                "image": fname,
                "image_uid": uid,
                "r1_uid": None,
                "r2_uid": b2["annotation_uid"],
                "iou": 0.0,
                "details": f"Box chi co o R2 (co nguy co bo sot o R1): {b2.get('label')} seat={b2.get('seat')} age={b2.get('age')}",
            }
            disagreements.append(entry)
            img_diffs.append(entry)
            if is_child:
                critical_child_alerts.append(entry)
            review_candidates.append({
                "image": fname,
                "issue": f"R2_OMS_MISSING_IN_R1 ({b2['annotation_uid']}): {entry['details']}",
                "status": "open",
                "reason": "TODO: Reviewer kiem tra anh xac nhan R1 co bo sot doi tuong khong",
                "reviewer": "E - Luong Duc Manh",
            })

        per_image_visual[fname] = {
            "image_uid": uid,
            "width": int(img_meta.get("width", 960)),
            "height": int(img_meta.get("height", 640)),
            "r1_boxes": b1_list,
            "r2_boxes": b2_list,
            "r1_poses": r1_by_uid_poses.get(uid, []),
            "r2_poses": r2_by_uid_poses.get(uid, []),
            "diffs": img_diffs,
        }

    # Pose 17 agreement on pose_uids
    joint_state_pairs: list[tuple[str, str]] = []
    per_joint_errors: dict[int, list[float]] = defaultdict(list)
    pose_pairs_summary: list[dict[str, Any]] = []
    oks_scores: list[float] = []
    vis_hits = vis_tot = occ_hits = occ_tot = 0
    pose_matched = pose_r1_only = pose_r2_only = 0

    for uid in pose_uids:
        img_meta = r1_imgs.get(uid) or r2_imgs.get(uid) or {"image_uid": uid, "file_name": uid, "width": 960, "height": 640}
        fname = img_meta["file_name"]
        width = int(img_meta.get("width", 960))
        p1_list = r1_by_uid_poses.get(uid, [])
        p2_list = r2_by_uid_poses.get(uid, [])

        if fname not in per_image_visual:
            per_image_visual[fname] = {
                "image_uid": uid,
                "width": width,
                "height": int(img_meta.get("height", 640)),
                "r1_boxes": r1_by_uid_boxes.get(uid, []),
                "r2_boxes": r2_by_uid_boxes.get(uid, []),
                "r1_poses": p1_list,
                "r2_poses": p2_list,
                "diffs": [],
            }

        # Group by seat first, then optimal pair by mean joint distance
        seats = sorted({p.get("seat") for p in p1_list} | {p.get("seat") for p in p2_list})
        box_area_by_seat: dict[str, float] = {}
        for b in r1_by_uid_boxes.get(uid, []):
            if b.get("label") == "person":
                seat = b.get("seat")
                box_area_by_seat[seat] = max(box_area_by_seat.get(seat, 0.0), _box_area(b.get("bbox")))

        for seat in seats:
            s1 = [p for p in p1_list if p.get("seat") == seat]
            s2 = [p for p in p2_list if p.get("seat") == seat]
            if not s1:
                for p2 in s2:
                    pose_r2_only += 1
                    entry = {
                        "kind": "pose_r2_only",
                        "severity": "REVIEW",
                        "image": fname,
                        "image_uid": uid,
                        "r1_uid": None,
                        "r2_uid": p2["annotation_uid"],
                        "details": f"Skeleton chi co o R2 tai ghe {seat}",
                    }
                    disagreements.append(entry)
                    per_image_visual[fname]["diffs"].append(entry)
                    review_candidates.append({
                        "image": fname,
                        "issue": f"R2_POSE_MISSING_IN_R1 ({p2['annotation_uid']}): skeleton ghe {seat} chi co o R2",
                        "status": "open",
                        "reason": "TODO: Kiem tra dieu kien scope >=6 visible & >=1 diem dau (1..5)",
                        "reviewer": "E - Luong Duc Manh",
                    })
                continue
            if not s2:
                for p1 in s1:
                    pose_r1_only += 1
                    entry = {
                        "kind": "pose_r1_only",
                        "severity": "REVIEW",
                        "image": fname,
                        "image_uid": uid,
                        "r1_uid": p1["annotation_uid"],
                        "r2_uid": None,
                        "details": f"Skeleton chi co o R1 tai ghe {seat}",
                    }
                    disagreements.append(entry)
                    per_image_visual[fname]["diffs"].append(entry)
                    review_candidates.append({
                        "image": fname,
                        "issue": f"R2_POSE_MISSING_IN_R2 ({p1['annotation_uid']}): skeleton ghe {seat} chi co o R1",
                        "status": "open",
                        "reason": "TODO: Kiem tra dieu kien scope >=6 visible & >=1 diem dau (1..5)",
                        "reviewer": "E - Luong Duc Manh",
                    })
                continue

            # Pair skeletons in this seat by negative mean distance
            sim = np.zeros((len(s1), len(s2)), dtype=np.float64)
            for i, pa in enumerate(s1):
                for j, pb in enumerate(s2):
                    d = _pose_mean_dist(pa["points"], pb["points"])
                    sim[i, j] = 10000.0 - (d if d is not None else 5000.0)
            matched_idx = hungarian_max_weight(sim)
            u1, u2 = set(), set()
            for i, j in matched_idx:
                u1.add(i)
                u2.add(j)
                pose_matched += 1
                pa, pb = s1[i], s2[j]
                sc = score_pose(pa["points"], pb["points"], thresholds)
                vis_tot += sc["visible_support"]
                vis_hits += int(round((sc["visible_pck"] or 0.0) * sc["visible_support"]))
                occ_tot += sc["occluded_support"]
                occ_hits += int(round((sc["occluded_pck"] or 0.0) * sc["occluded_support"]))

                # Check if L/R swap explains disagreement
                raw_d = _pose_mean_dist(pa["points"], pb["points"])
                swapped_b = []
                swap_map = {2: 3, 3: 2, 4: 5, 5: 4, 6: 7, 7: 6, 8: 9, 9: 8, 10: 11, 11: 10, 12: 13, 13: 12, 14: 15, 15: 14, 16: 17, 17: 16}
                for pt in pb["points"]:
                    q = dict(pt)
                    q["id"] = swap_map.get(int(pt["id"]), int(pt["id"]))
                    swapped_b.append(q)
                swap_d = _pose_mean_dist(pa["points"], swapped_b)
                lr_swap_suspected = (
                    raw_d is not None
                    and swap_d is not None
                    and raw_d > 20.0
                    and swap_d < raw_d * 0.55
                )

                # Scale area from matched person box or fallback to skeleton bbox area
                scale_area = box_area_by_seat.get(seat, 0.0)
                if scale_area <= 1.0:
                    xs = [float(p["x"]) for p in pa["points"] if p.get("state") != "outside" and p.get("x") is not None]
                    ys = [float(p["y"]) for p in pa["points"] if p.get("state") != "outside" and p.get("y") is not None]
                    if len(xs) >= 2:
                        scale_area = max(100.0, (max(xs) - min(xs)) * (max(ys) - min(ys)))
                oks = compute_oks(pa["points"], pb["points"], scale_area)
                if oks is not None:
                    oks_scores.append(oks)

                by_a = {int(p["id"]): p for p in pa["points"]}
                by_b = {int(p["id"]): p for p in pb["points"]}
                bad_joints: list[str] = []
                vis_tol = float(thresholds["pose_visible_tol_px"])
                occ_tol = float(thresholds["pose_occluded_tol_px"])
                for pid in POSE_IDS:
                    ja, jb = by_a.get(pid), by_b.get(pid)
                    if not ja or not jb:
                        continue
                    joint_state_pairs.append((str(ja.get("state")), str(jb.get("state"))))
                    if ja.get("state") != "outside" and jb.get("state") != "outside" and ja.get("x") is not None and jb.get("x") is not None:
                        dist = math.hypot(float(ja["x"]) - float(jb["x"]), float(ja["y"]) - float(jb["y"]))
                        per_joint_errors[pid].append(dist)
                        tol = vis_tol if ja.get("state") == "visible" else occ_tol
                        if abs(float(ja["x"]) - float(jb["x"])) > tol or abs(float(ja["y"]) - float(jb["y"])) > tol:
                            bad_joints.append(f"J{pid}({JOINT_NAMES[pid]}:{dist:.1f}px)")
                    elif ja.get("state") != jb.get("state"):
                        bad_joints.append(f"J{pid}(state:{ja.get('state')} vs {jb.get('state')})")

                pose_pairs_summary.append({
                    "image": fname,
                    "seat": seat,
                    "r1_uid": pa["annotation_uid"],
                    "r2_uid": pb["annotation_uid"],
                    "state_accuracy": round(sc["state_accuracy"], 4) if sc["state_accuracy"] is not None else None,
                    "visible_pck": round(sc["visible_pck"], 4) if sc["visible_pck"] is not None else None,
                    "occluded_pck": round(sc["occluded_pck"], 4) if sc["occluded_pck"] is not None else None,
                    "mean_dist_px": round(raw_d, 2) if raw_d is not None else None,
                    "oks": round(oks, 4) if oks is not None else None,
                    "lr_swap_suspected": lr_swap_suspected,
                    "bad_joints": bad_joints,
                })
                if lr_swap_suspected or len(bad_joints) >= 3:
                    detail = (
                        f"NGHI DAO TRAI/PHAI (raw={raw_d:.1f}px vs swapped={swap_d:.1f}px); "
                        if lr_swap_suspected else ""
                    ) + f"{len(bad_joints)} khop lech: {', '.join(bad_joints[:6])}"
                    entry = {
                        "kind": "pose_mismatch",
                        "severity": "CRITICAL" if lr_swap_suspected else "REVIEW",
                        "image": fname,
                        "image_uid": uid,
                        "r1_uid": pa["annotation_uid"],
                        "r2_uid": pb["annotation_uid"],
                        "details": detail,
                    }
                    disagreements.append(entry)
                    per_image_visual[fname]["diffs"].append(entry)
                    review_candidates.append({
                        "image": fname,
                        "issue": f"R2_POSE_DIFF ({pa['annotation_uid']} vs {pb['annotation_uid']} seat={seat}): {detail}",
                        "status": "open",
                        "reason": "TODO: Reviewer mo CVAT kiem tra quy uoc ID chan=phai anh, ID le=trai anh",
                        "reviewer": "E - Luong Duc Manh",
                    })

            for i in range(len(s1)):
                if i not in u1:
                    pose_r1_only += 1
            for j in range(len(s2)):
                if j not in u2:
                    pose_r2_only += 1

    precision = total_matched / (total_matched + total_r2_only) if (total_matched + total_r2_only) else None
    recall = total_matched / (total_matched + total_r1_only) if (total_matched + total_r1_only) else None
    f1 = (
        (2 * precision * recall / (precision + recall))
        if (precision is not None and recall is not None and (precision + recall) > 0)
        else None
    )

    per_joint_table = {
        str(pid): {
            "name": JOINT_NAMES[pid],
            "support": len(per_joint_errors[pid]),
            "mean_px": round(float(np.mean(per_joint_errors[pid])), 2) if per_joint_errors[pid] else None,
            "p90_px": round(float(np.percentile(per_joint_errors[pid], 90)), 2) if per_joint_errors[pid] else None,
        }
        for pid in POSE_IDS
    }

    return {
        "scope": {
            "oms_images_compared": len(oms_uids),
            "oms_files": [r1_imgs.get(u, r2_imgs.get(u, {})).get("file_name", u) for u in oms_uids],
            "pose_images_compared": len(pose_uids),
            "pose_files": [r1_imgs.get(u, r2_imgs.get(u, {})).get("file_name", u) for u in pose_uids],
            "matching_algorithm": "hungarian_max_weight_iou",
            "greedy_vs_hungarian_diff_images": greedy_diff_count,
        },
        "oms": {
            "matched_pairs": total_matched,
            "r1_only": total_r1_only,
            "r2_only": total_r2_only,
            "box_f1": round(f1, 4) if f1 is not None else None,
            "mean_iou": round(float(np.mean(ious)), 4) if ious else None,
            "median_iou": round(float(np.median(ious)), 4) if ious else None,
            "min_iou": round(float(np.min(ious)), 4) if ious else None,
            "iou_threshold_pass_rate": round(iou_pass_hits / iou_pass_total, 4) if iou_pass_total else None,
            "iou_threshold_support": iou_pass_total,
            "attributes": {k: cohen_kappa(v) for k, v in attr_pairs.items()},
        },
        "pose": {
            "matched_skeletons": pose_matched,
            "r1_only": pose_r1_only,
            "r2_only": pose_r2_only,
            "joint_state_agreement": cohen_kappa(joint_state_pairs),
            "visible_pck_5px": round(vis_hits / vis_tot, 4) if vis_tot else None,
            "visible_support": vis_tot,
            "occluded_pck_20px": round(occ_hits / occ_tot, 4) if occ_tot else None,
            "occluded_support": occ_tot,
            "mean_oks": round(float(np.mean(oks_scores)), 4) if oks_scores else None,
            "pairs": pose_pairs_summary,
            "per_joint": per_joint_table,
        },
        "critical_child_alerts": critical_child_alerts,
        "disagreements": disagreements,
        "review_candidates": review_candidates,
        "visual_data": per_image_visual,
    }


def write_review_candidates_csv(rows: list[dict[str, str]], out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["image", "issue", "status", "reason", "reviewer"])
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
