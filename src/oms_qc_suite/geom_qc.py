"""Advanced read-only cross-task & biomechanical QC rules (prefixed ``X_``).

All rules are strictly advisory (``REVIEW``) and read-only — they never auto-edit labels
and never invent visual ground truth. Built to complement starter ``oms_lab.qc``.
"""

from __future__ import annotations

import math
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from oms_lab.normalize import read_jsonl
from oms_lab.schema import POSE_IDS

# Symmetric image-right (even) vs image-left (odd) joint pairs
LR_PAIRS: tuple[tuple[int, int, str], ...] = (
    (2, 3, "eyes"),
    (4, 5, "ears"),
    (6, 7, "shoulders"),
    (12, 13, "hips"),
)

# Anatomical limb segment pairs for outlier ratio check: (upper_seg, lower_seg, label)
LIMB_CHAINS: tuple[tuple[tuple[int, int], tuple[int, int], str], ...] = (
    ((6, 8), (8, 10), "right_arm"),
    ((7, 9), (9, 11), "left_arm"),
    ((12, 14), (14, 16), "right_leg"),
    ((13, 15), (15, 17), "left_leg"),
)


def _issue(
    rule_id: str,
    severity: str,
    image_uid: str,
    file_name: str,
    annotation_uids: list[str],
    description: str,
    **extra: Any,
) -> dict[str, Any]:
    row: dict[str, Any] = {
        "rule_id": rule_id,
        "severity": severity,
        "image_uid": image_uid,
        "file_name": file_name,
        "annotation_uids": annotation_uids,
        "description": description,
    }
    row.update(extra)
    return row


def _box_diag(bbox: list[float]) -> float:
    return math.hypot(float(bbox[2]) - float(bbox[0]), float(bbox[3]) - float(bbox[1]))


def _ioa(inner: list[float], outer: list[float]) -> float:
    """Intersection over area of ``inner`` box."""
    ix1, iy1 = max(float(inner[0]), float(outer[0])), max(float(inner[1]), float(outer[1]))
    ix2, iy2 = min(float(inner[2]), float(outer[2])), min(float(inner[3]), float(outer[3]))
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    area_in = max(0.0, float(inner[2]) - float(inner[0])) * max(0.0, float(inner[3]) - float(inner[1]))
    return 0.0 if area_in <= 0 else inter / area_in


def check_extra_rules(
    norm_dir: Path,
    seat_map: dict[str, Any],
    *,
    images_dir: Path | None = None,
    dark_luma_threshold: float = 35.0,
) -> dict[str, Any]:
    """Run 6 read-only advanced QC checks (``X_*``) on a normalized directory."""
    images = {row["image_uid"]: row for row in read_jsonl(norm_dir / "images.jsonl")}
    boxes = read_jsonl(norm_dir / "boxes.jsonl")
    poses = read_jsonl(norm_dir / "poses.jsonl")

    boxes_by_img: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for b in boxes:
        boxes_by_img[b["image_uid"]].append(b)

    poses_by_img: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for p in poses:
        poses_by_img[p["image_uid"]].append(p)

    issues: list[dict[str, Any]] = []
    bands = seat_map.get("bands_x_fraction") or {}
    margin = float(seat_map.get("ambiguous_band_half_width", 0.04))

    for uid, img in sorted(images.items(), key=lambda kv: kv[1].get("file_name", kv[0])):
        fname = img.get("file_name", uid)
        w = float(img.get("width", 960))
        img_boxes = boxes_by_img.get(uid, [])
        img_poses = poses_by_img.get(uid, [])

        persons = [b for b in img_boxes if b.get("label") == "person"]
        child_seats = [b for b in img_boxes if b.get("label") == "child_seat"]

        # 1. X_SEAT_BAND_SOFT_CHECK: advisory horizontal band check for person & child_seat
        for b in persons + child_seats:
            seat = b.get("seat")
            if seat not in bands:
                continue
            lo, hi = float(bands[seat][0]), float(bands[seat][1])
            cx_frac = 0.5 * (float(b["bbox"][0]) + float(b["bbox"][2])) / max(1.0, w)
            if cx_frac < lo - margin or cx_frac > hi + margin:
                issues.append(_issue(
                    "X_SEAT_BAND_SOFT_CHECK",
                    "REVIEW",
                    uid,
                    fname,
                    [b["annotation_uid"]],
                    f"{b['label']} seat={seat} co tam x={cx_frac:.2f} nam ngoai dai tham khao [{lo:.2f}, {hi:.2f}]±{margin:.2f} (kiem tra vi tri hong theo anh, khong tu sua theo x)",
                    seat=seat,
                ))

        # 2. X_CHILD_SEAT_CONTAINMENT: adult sitting inside child_seat OR child without child_seat
        for p in persons:
            seat = p.get("seat")
            same_cs = [cs for cs in child_seats if cs.get("seat") == seat]
            if p.get("age") == "adult":
                for cs in same_cs:
                    overlap = _ioa(p["bbox"], cs["bbox"])
                    if overlap >= 0.70:
                        issues.append(_issue(
                            "X_CHILD_SEAT_CONTAINMENT",
                            "REVIEW",
                            uid,
                            fname,
                            [p["annotation_uid"], cs["annotation_uid"]],
                            f"person(age=adult) nam lot {overlap:.0%} ben trong child_seat tai {seat} — kiem tra gap co gan nham tre thanh adult khong!",
                            seat=seat,
                        ))
            elif p.get("age") == "child" and not same_cs:
                other_adults = [a for a in persons if a.get("seat") == seat and a.get("age") == "adult"]
                if not other_adults:
                    issues.append(_issue(
                        "X_CHILD_SEAT_CONTAINMENT",
                        "REVIEW",
                        uid,
                        fname,
                        [p["annotation_uid"]],
                        f"person(age=child) tai {seat} khong co child_seat va khong co adult be cung ghe — kiem tra xem co quen box child_seat khong",
                        seat=seat,
                    ))

        # 3-5. Cross-task Pose checks
        for sk in img_poses:
            seat = sk.get("seat")
            pts = {int(pt["id"]): pt for pt in sk.get("points", [])}
            vis_pts = [pt for pt in sk.get("points", []) if pt.get("state") == "visible" and pt.get("x") is not None]

            # 3. X_POSE_OUTSIDE_BOX: check visible joints against matched person box(es) on same seat
            cand_persons = [p for p in persons if p.get("seat") == seat]
            if cand_persons and vis_pts:
                best_outside_cnt = len(vis_pts) + 1
                best_box = cand_persons[0]
                for p in cand_persons:
                    pad = max(12.0, 0.05 * _box_diag(p["bbox"]))
                    bx1, by1, bx2, by2 = (float(v) for v in p["bbox"])
                    out_cnt = sum(
                        1 for pt in vis_pts
                        if not (bx1 - pad <= float(pt["x"]) <= bx2 + pad and by1 - pad <= float(pt["y"]) <= by2 + pad)
                    )
                    if out_cnt < best_outside_cnt:
                        best_outside_cnt = out_cnt
                        best_box = p
                if best_outside_cnt >= 2 or (len(vis_pts) > 0 and best_outside_cnt / len(vis_pts) >= 0.25):
                    issues.append(_issue(
                        "X_POSE_OUTSIDE_BOX",
                        "REVIEW",
                        uid,
                        fname,
                        [sk["annotation_uid"], best_box["annotation_uid"]],
                        f"{best_outside_cnt}/{len(vis_pts)} diem visible cua skeleton tai {seat} nam ngoai box person (margin 5% duong cheo) — kiem tra nham ghe hoac lech diem",
                        seat=seat,
                    ))

            # 4. X_POSE_LR_SWAP: check image-right (even) vs image-left (odd) horizontal ordering
            evaluated_pairs = 0
            inverted_pairs: list[str] = []
            for even_id, odd_id, pair_name in LR_PAIRS:
                pe, po = pts.get(even_id), pts.get(odd_id)
                if not pe or not po:
                    continue
                if pe.get("state") == "outside" or po.get("state") == "outside":
                    continue
                if pe.get("x") is None or po.get("x") is None:
                    continue
                dx = float(pe["x"]) - float(po["x"])
                if abs(dx) < 6.0:
                    continue  # near profile / overlapping — inconclusive
                evaluated_pairs += 1
                if dx < 0:
                    inverted_pairs.append(f"{pair_name}(J{even_id}<J{odd_id})")
            if evaluated_pairs >= 2 and len(inverted_pairs) == evaluated_pairs:
                issues.append(_issue(
                    "X_POSE_LR_SWAP",
                    "REVIEW",
                    uid,
                    fname,
                    [sk["annotation_uid"]],
                    f"Toan bo {evaluated_pairs} cap ngang ({', '.join(inverted_pairs)}) bi nguoc chieu anh (ID chan < ID le) — kiem tra dao trai/phai (ngoai le neu tre nam nguoc dau)",
                    seat=seat,
                ))

            # 5. X_POSE_BONE_OUTLIER: anthropometric limb-ratio sanity check
            for (u1, u2), (l1, l2), limb_name in LIMB_CHAINS:
                p_u1, p_u2, p_l2 = pts.get(u1), pts.get(u2), pts.get(l2)
                if not (p_u1 and p_u2 and p_l2):
                    continue
                if any(p.get("state") != "visible" or p.get("x") is None for p in (p_u1, p_u2, p_l2)):
                    continue
                len_upper = math.hypot(float(p_u1["x"]) - float(p_u2["x"]), float(p_u1["y"]) - float(p_u2["y"]))
                len_lower = math.hypot(float(p_u2["x"]) - float(p_l2["x"]), float(p_u2["y"]) - float(p_l2["y"]))
                if min(len_upper, len_lower) >= 8.0:
                    ratio = max(len_upper, len_lower) / min(len_upper, len_lower)
                    if ratio > 3.2:
                        issues.append(_issue(
                            "X_POSE_BONE_OUTLIER",
                            "REVIEW",
                            uid,
                            fname,
                            [sk["annotation_uid"]],
                            f"Ty le xuong {limb_name} bat thuong ({len_upper:.1f}px vs {len_lower:.1f}px, ratio={ratio:.2f}x) — kiem tra cham nham khop {u1}-{u2}-{l2}",
                            seat=seat,
                        ))

        # 6. X_DARK_IMAGE_RISK: luminance check when local images_dir is available
        if images_dir is not None:
            img_path = images_dir / fname
            if img_path.is_file():
                with Image.open(img_path) as im:
                    gray = np.asarray(im.convert("L"), dtype=np.float32)
                mean_luma = float(np.mean(gray))
                p90_luma = float(np.percentile(gray, 90))
                if mean_luma < dark_luma_threshold:
                    issues.append(_issue(
                        "X_DARK_IMAGE_RISK",
                        "REVIEW",
                        uid,
                        fname,
                        [],
                        f"Anh cabin toi (mean_luma={mean_luma:.1f}, p90={p90_luma:.1f} < {dark_luma_threshold:.0f}) — Reviewer bat buoc tang Brightness/Contrast tren CVAT de tranh bo sot tre/item",
                        mean_luma=round(mean_luma, 2),
                        p90_luma=round(p90_luma, 2),
                    ))

    by_rule: dict[str, int] = defaultdict(int)
    for row in issues:
        by_rule[row["rule_id"]] += 1

    return {
        "summary": {
            "n_images": len(images),
            "n_boxes": len(boxes),
            "n_poses": len(poses),
            "n_extra_flags": len(issues),
            "by_rule": dict(sorted(by_rule.items())),
        },
        "issues": issues,
    }
