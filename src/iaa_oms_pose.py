"""Inter-Annotator Agreement (IAA) tool for Day 22 OMS + Pose 17 double annotation.

Compares two normalized export directories produced by ``python -m oms_lab normalize``
(for example ``work/before`` vs ``work/r2`` or ``work/after`` vs ``work/r2``) on their
shared images. Reuses ``oms_lab.match.match_boxes``, ``oms_lab.pose_score.score_pose``,
and ``oms_lab.schema.iou_pass_threshold`` so thresholds match the official lab rubric.

Outputs:
- ``iaa_summary.json``: machine-readable OMS and Pose 17 agreement metrics.
- ``iaa_report.md``: Markdown tables ready to include in ``report/team/group_report.md``.
- ``disagreements_review_draft.csv``: draft rows using ``qc/review_log.csv`` headers
  (``image,issue,status,reason,reviewer``) for reviewer adjudication.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import sys
from collections import defaultdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from oms_lab.match import match_boxes
from oms_lab.normalize import read_jsonl
from oms_lab.pose_score import score_pose
from oms_lab.schema import POSE_IDS, iou_pass_threshold

JOINT_NAMES: dict[int, str] = {
    1: "nose",
    2: "right_eye_img",
    3: "left_eye_img",
    4: "right_ear_img",
    5: "left_ear_img",
    6: "right_shoulder_img",
    7: "left_shoulder_img",
    8: "right_elbow_img",
    9: "left_elbow_img",
    10: "right_wrist_img",
    11: "left_wrist_img",
    12: "right_hip_img",
    13: "left_hip_img",
    14: "right_knee_img",
    15: "left_knee_img",
    16: "right_ankle_img",
    17: "left_ankle_img",
}

LR_SWAP_MAP: dict[int, int] = {
    2: 3, 3: 2,
    4: 5, 5: 4,
    6: 7, 7: 6,
    8: 9, 9: 8,
    10: 11, 11: 10,
    12: 13, 13: 12,
    14: 15, 15: 14,
    16: 17, 17: 16,
}


def _load_thresholds(config_path: Path) -> dict:
    cfg = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    lab_root = config_path.resolve().parent.parent if config_path.parent.name == "config" else config_path.resolve().parent
    return yaml.safe_load((lab_root / cfg["thresholds"]).read_text(encoding="utf-8"))


def _load_normalized(work_dir: Path) -> dict:
    for name in ("images.jsonl", "boxes.jsonl", "poses.jsonl"):
        if not (work_dir / name).is_file():
            raise FileNotFoundError(work_dir / name)
    images = read_jsonl(work_dir / "images.jsonl")
    uid_to_name = {row["image_uid"]: row["file_name"] for row in images}
    boxes_by_name: dict[str, list[dict]] = defaultdict(list)
    for box in read_jsonl(work_dir / "boxes.jsonl"):
        fname = uid_to_name.get(box["image_uid"])
        if fname:
            boxes_by_name[fname].append(box)
    poses_by_name: dict[str, list[dict]] = defaultdict(list)
    for pose in read_jsonl(work_dir / "poses.jsonl"):
        fname = uid_to_name.get(pose["image_uid"])
        if fname:
            poses_by_name[fname].append(pose)
    return {
        "images": {row["file_name"]: row for row in images},
        "boxes_by_name": boxes_by_name,
        "poses_by_name": poses_by_name,
    }


def _fmt_ratio(num: int, den: int) -> str:
    if den == 0:
        return "N/A (0/0)"
    return f"{num}/{den} ({100.0 * num / den:.1f}%)"


def _fmt_float(value: float | None, digits: int = 3) -> str:
    return "N/A" if value is None else f"{value:.{digits}f}"


def compute_oms_iaa(
    r1_data: dict,
    r2_data: dict,
    thresholds: dict,
    image_filter: set[str] | None = None,
) -> dict:
    common = sorted(set(r1_data["images"]) & set(r2_data["images"]))
    if image_filter is not None:
        common = [name for name in common if name in image_filter]

    assoc_iou = float(thresholds["association_iou"])
    attr_counts = {key: [0, 0] for key in ("label", "seat", "age", "belt", "can_review", "occluded")}
    all_ious: list[float] = []
    iou_bar_pass = [0, 0]
    total_r1 = total_r2 = total_matched = 0
    per_image = []
    disagreements = []

    for fname in common:
        b1 = r1_data["boxes_by_name"].get(fname, [])
        b2 = r2_data["boxes_by_name"].get(fname, [])
        total_r1 += len(b1)
        total_r2 += len(b2)
        linked = match_boxes(b1, b2, min_iou=assoc_iou)
        matches = linked["matches"]
        only_r1 = linked["unmatched_gold"]
        only_r2 = linked["unmatched_pred"]
        total_matched += len(matches)

        img_ious = []
        img_disagreements = 0
        for pair in matches:
            g, p, score = pair["gold"], pair["pred"], float(pair["iou"])
            all_ious.append(score)
            img_ious.append(score)
            # Symmetric IoU bar: use the stricter (larger) threshold of the two boxes if either is >= 20px
            bars = [b for b in (iou_pass_threshold(g["bbox"], thresholds), iou_pass_threshold(p["bbox"], thresholds)) if b is not None]
            bar = max(bars) if bars else None
            diffs = []
            if bar is not None:
                iou_bar_pass[1] += 1
                if score + 1e-9 >= bar:
                    iou_bar_pass[0] += 1
                else:
                    diffs.append(f"iou={score:.3f}<{bar:.2f}")

            for field in ("label", "seat", "occluded"):
                v1, v2 = g.get(field), p.get(field)
                attr_counts[field][1] += 1
                if v1 == v2:
                    attr_counts[field][0] += 1
                else:
                    diffs.append(f"{field}: R1={v1!r} vs R2={v2!r}")

            if g.get("label") == "person" and p.get("label") == "person":
                for field in ("age", "belt", "can_review"):
                    v1, v2 = g.get(field), p.get(field)
                    attr_counts[field][1] += 1
                    if v1 == v2:
                        attr_counts[field][0] += 1
                    else:
                        diffs.append(f"{field}: R1={v1!r} vs R2={v2!r}")

            if diffs:
                img_disagreements += 1
                disagreements.append({
                    "image": fname,
                    "modality": "oms",
                    "kind": "attribute_or_iou_mismatch",
                    "r1_uid": g["annotation_uid"],
                    "r2_uid": p["annotation_uid"],
                    "iou": round(score, 4),
                    "detail": "; ".join(diffs),
                })

        for g in only_r1:
            img_disagreements += 1
            disagreements.append({
                "image": fname,
                "modality": "oms",
                "kind": "only_in_r1",
                "r1_uid": g["annotation_uid"],
                "r2_uid": "",
                "iou": None,
                "detail": f"Box only in R1: label={g.get('label')}, seat={g.get('seat')}, age={g.get('age')}",
            })

        for p in only_r2:
            img_disagreements += 1
            disagreements.append({
                "image": fname,
                "modality": "oms",
                "kind": "only_in_r2",
                "r1_uid": "",
                "r2_uid": p["annotation_uid"],
                "iou": None,
                "detail": f"Box only in R2: label={p.get('label')}, seat={p.get('seat')}, age={p.get('age')}",
            })

        per_image.append({
            "file_name": fname,
            "n_r1": len(b1),
            "n_r2": len(b2),
            "matched": len(matches),
            "only_r1": len(only_r1),
            "only_r2": len(only_r2),
            "mean_iou": None if not img_ious else round(statistics.fmean(img_ious), 4),
            "min_iou": None if not img_ious else round(min(img_ious), 4),
            "n_disagreements": img_disagreements,
        })

    f1 = None if (total_r1 + total_r2) == 0 else (2.0 * total_matched) / (total_r1 + total_r2)
    return {
        "common_images": common,
        "association_iou": assoc_iou,
        "total_r1_boxes": total_r1,
        "total_r2_boxes": total_r2,
        "matched_pairs": total_matched,
        "only_r1": total_r1 - total_matched,
        "only_r2": total_r2 - total_matched,
        "box_f1": None if f1 is None else round(f1, 4),
        "mean_iou": None if not all_ious else round(statistics.fmean(all_ious), 4),
        "median_iou": None if not all_ious else round(statistics.median(all_ious), 4),
        "min_iou": None if not all_ious else round(min(all_ious), 4),
        "iou_bar_pass": {"hit": iou_bar_pass[0], "support": iou_bar_pass[1]},
        "attribute_agreement": {
            key: {
                "hit": hit,
                "support": den,
                "rate": None if den == 0 else round(hit / den, 4),
            }
            for key, (hit, den) in attr_counts.items()
        },
        "per_image": per_image,
        "disagreements": disagreements,
    }


def _mean_joint_dist(pts1: list[dict], pts2: list[dict], *, swap_r2_lr: bool = False) -> tuple[float | None, int]:
    m1 = {pt["id"]: pt for pt in pts1}
    m2 = {(LR_SWAP_MAP.get(pt["id"], pt["id"]) if swap_r2_lr else pt["id"]): pt for pt in pts2}
    dists = []
    for pid in POSE_IDS:
        a, b = m1.get(pid), m2.get(pid)
        if not a or not b:
            continue
        if a.get("state") == "outside" or b.get("state") == "outside":
            continue
        if a.get("x") is None or b.get("x") is None:
            continue
        dists.append(math.hypot(float(a["x"]) - float(b["x"]), float(a["y"]) - float(b["y"])))
    if not dists:
        return None, 0
    return statistics.fmean(dists), len(dists)


def _pair_seat_poses(p1_list: list[dict], p2_list: list[dict]) -> tuple[list[tuple[dict, dict]], list[dict], list[dict]]:
    if len(p1_list) == 1 and len(p2_list) == 1:
        return [(p1_list[0], p2_list[0])], [], []
    candidates = []
    for i, a in enumerate(p1_list):
        for j, b in enumerate(p2_list):
            dist, shared = _mean_joint_dist(a["points"], b["points"])
            sort_dist = float("inf") if dist is None else dist
            candidates.append((sort_dist, -shared, a["annotation_uid"], b["annotation_uid"], i, j))
    candidates.sort()
    used_i, used_j = set(), set()
    pairs = []
    for _d, _s, _ua, _ub, i, j in candidates:
        if i in used_i or j in used_j:
            continue
        used_i.add(i)
        used_j.add(j)
        pairs.append((p1_list[i], p2_list[j]))
    rem_1 = [p1_list[i] for i in range(len(p1_list)) if i not in used_i]
    rem_2 = [p2_list[j] for j in range(len(p2_list)) if j not in used_j]
    return pairs, rem_1, rem_2


def compute_pose_iaa(
    r1_data: dict,
    r2_data: dict,
    thresholds: dict,
    image_filter: set[str] | None = None,
) -> dict:
    # Include images present in both exports that contain at least one pose in either R1 or R2
    common = sorted(
        fname for fname in (set(r1_data["images"]) & set(r2_data["images"]))
        if r1_data["poses_by_name"].get(fname) or r2_data["poses_by_name"].get(fname)
    )
    if image_filter is not None:
        common = [name for name in common if name in image_filter]

    vis_tol = float(thresholds["pose_visible_tol_px"])
    occ_tol = float(thresholds["pose_occluded_tol_px"])

    state_hit = state_n = 0
    both_vis_hit = both_vis_n = 0
    any_occ_hit = any_occ_n = 0
    per_joint_acc = {
        pid: {"state_hit": 0, "state_n": 0, "dists": [], "vis_hit": 0, "vis_n": 0, "occ_hit": 0, "occ_n": 0}
        for pid in POSE_IDS
    }
    paired_rows = []
    disagreements = []
    total_r1 = total_r2 = 0

    for fname in common:
        p1_all = r1_data["poses_by_name"].get(fname, [])
        p2_all = r2_data["poses_by_name"].get(fname, [])
        total_r1 += len(p1_all)
        total_r2 += len(p2_all)
        by_seat_1: dict[str, list[dict]] = defaultdict(list)
        by_seat_2: dict[str, list[dict]] = defaultdict(list)
        for row in p1_all:
            by_seat_1[str(row.get("seat") or "MISSING")].append(row)
        for row in p2_all:
            by_seat_2[str(row.get("seat") or "MISSING")].append(row)

        for seat in sorted(set(by_seat_1) | set(by_seat_2)):
            pairs, only_1, only_2 = _pair_seat_poses(by_seat_1.get(seat, []), by_seat_2.get(seat, []))
            for a, b in pairs:
                m1 = {pt["id"]: pt for pt in a["points"]}
                m2 = {pt["id"]: pt for pt in b["points"]}
                sk_dists = []
                state_diffs = []
                coord_diffs = []
                for pid in POSE_IDS:
                    pt1, pt2 = m1.get(pid), m2.get(pid)
                    if not pt1 or not pt2:
                        continue
                    s1, s2 = pt1.get("state"), pt2.get("state")
                    state_n += 1
                    per_joint_acc[pid]["state_n"] += 1
                    if s1 == s2:
                        state_hit += 1
                        per_joint_acc[pid]["state_hit"] += 1
                    else:
                        state_diffs.append(f"id{pid}:{s1}/{s2}")

                    if s1 == "outside" or s2 == "outside":
                        continue
                    if pt1.get("x") is None or pt2.get("x") is None:
                        continue
                    dx = abs(float(pt1["x"]) - float(pt2["x"]))
                    dy = abs(float(pt1["y"]) - float(pt2["y"]))
                    euclid = math.hypot(dx, dy)
                    sk_dists.append(euclid)
                    per_joint_acc[pid]["dists"].append(euclid)
                    if s1 == "visible" and s2 == "visible":
                        ok = dx <= vis_tol and dy <= vis_tol
                        both_vis_n += 1
                        both_vis_hit += int(ok)
                        per_joint_acc[pid]["vis_n"] += 1
                        per_joint_acc[pid]["vis_hit"] += int(ok)
                        if not ok:
                            coord_diffs.append(f"id{pid}(vis,d={euclid:.1f}px)")
                    else:
                        ok = dx <= occ_tol and dy <= occ_tol
                        any_occ_n += 1
                        any_occ_hit += int(ok)
                        per_joint_acc[pid]["occ_n"] += 1
                        per_joint_acc[pid]["occ_hit"] += int(ok)
                        if not ok:
                            coord_diffs.append(f"id{pid}(occ,d={euclid:.1f}px)")

                normal_d, shared_n = _mean_joint_dist(a["points"], b["points"], swap_r2_lr=False)
                swapped_d, swapped_n = _mean_joint_dist(a["points"], b["points"], swap_r2_lr=True)
                suspected_lr_swap = (
                    normal_d is not None
                    and swapped_d is not None
                    and shared_n >= 4
                    and swapped_n >= 4
                    and swapped_d + 10.0 < normal_d * 0.7
                )
                r1_as_ref = score_pose(a["points"], b["points"], thresholds)
                paired_rows.append({
                    "file_name": fname,
                    "seat": seat,
                    "r1_uid": a["annotation_uid"],
                    "r2_uid": b["annotation_uid"],
                    "state_accuracy": r1_as_ref["state_accuracy"],
                    "r1_ref_visible_pck": r1_as_ref["visible_pck"],
                    "r1_ref_occluded_pck": r1_as_ref["occluded_pck"],
                    "mean_dist_px": None if not sk_dists else round(statistics.fmean(sk_dists), 2),
                    "max_dist_px": None if not sk_dists else round(max(sk_dists), 2),
                    "suspected_lr_swap": suspected_lr_swap,
                })
                if suspected_lr_swap:
                    disagreements.append({
                        "image": fname,
                        "modality": "pose",
                        "kind": "suspected_lr_swap",
                        "r1_uid": a["annotation_uid"],
                        "r2_uid": b["annotation_uid"],
                        "iou": None,
                        "detail": (
                            f"seat={seat}: swapped L/R mean dist {swapped_d:.1f}px "
                            f"<< normal {normal_d:.1f}px; check image-left(odd)/right(even) IDs"
                        ),
                    })
                if state_diffs or coord_diffs:
                    parts = []
                    if state_diffs:
                        parts.append("state=" + ",".join(state_diffs[:6]) + ("..." if len(state_diffs) > 6 else ""))
                    if coord_diffs:
                        parts.append("coord=" + ",".join(coord_diffs[:6]) + ("..." if len(coord_diffs) > 6 else ""))
                    disagreements.append({
                        "image": fname,
                        "modality": "pose",
                        "kind": "joint_disagreement",
                        "r1_uid": a["annotation_uid"],
                        "r2_uid": b["annotation_uid"],
                        "iou": None,
                        "detail": f"seat={seat}: " + "; ".join(parts),
                    })

            for a in only_1:
                disagreements.append({
                    "image": fname,
                    "modality": "pose",
                    "kind": "pose_only_in_r1",
                    "r1_uid": a["annotation_uid"],
                    "r2_uid": "",
                    "iou": None,
                    "detail": f"Skeleton only in R1 at seat={seat} (check pose scope or seat link)",
                })
            for b in only_2:
                disagreements.append({
                    "image": fname,
                    "modality": "pose",
                    "kind": "pose_only_in_r2",
                    "r1_uid": "",
                    "r2_uid": b["annotation_uid"],
                    "iou": None,
                    "detail": f"Skeleton only in R2 at seat={seat} (check pose scope or seat link)",
                })

    per_joint = []
    for pid in POSE_IDS:
        acc = per_joint_acc[pid]
        dists = acc["dists"]
        per_joint.append({
            "id": pid,
            "name": JOINT_NAMES[pid],
            "state_hit": acc["state_hit"],
            "state_n": acc["state_n"],
            "mean_dist_px": None if not dists else round(statistics.fmean(dists), 2),
            "max_dist_px": None if not dists else round(max(dists), 2),
            "both_vis_hit": acc["vis_hit"],
            "both_vis_n": acc["vis_n"],
            "any_occ_hit": acc["occ_hit"],
            "any_occ_n": acc["occ_n"],
        })

    return {
        "common_pose_images": common,
        "visible_tol_px": vis_tol,
        "occluded_tol_px": occ_tol,
        "total_r1_poses": total_r1,
        "total_r2_poses": total_r2,
        "matched_pose_pairs": len(paired_rows),
        "state_agreement": {"hit": state_hit, "support": state_n, "rate": None if state_n == 0 else round(state_hit / state_n, 4)},
        "both_visible_pck": {"hit": both_vis_hit, "support": both_vis_n, "rate": None if both_vis_n == 0 else round(both_vis_hit / both_vis_n, 4)},
        "any_occluded_pck": {"hit": any_occ_hit, "support": any_occ_n, "rate": None if any_occ_n == 0 else round(any_occ_hit / any_occ_n, 4)},
        "paired_skeletons": paired_rows,
        "per_joint": per_joint,
        "disagreements": disagreements,
    }


def render_markdown(oms: dict, pose: dict, r1_label: str, r2_label: str) -> str:
    lines = [
        f"# Báo cáo đồng thuận gán độc lập (IAA): `{r1_label}` vs `{r2_label}`",
        "",
        "## 1. OMS Box IAA",
        "",
        f"- Số ảnh chung: **{len(oms['common_images'])}** ({', '.join(oms['common_images']) or 'không có'})",
        f"- Tổng box: `{r1_label}` = **{oms['total_r1_boxes']}**, `{r2_label}` = **{oms['total_r2_boxes']}**, ghép cặp (IoU ≥ {oms['association_iou']:.2f}) = **{oms['matched_pairs']}** (chỉ R1: **{oms['only_r1']}**, chỉ R2: **{oms['only_r2']}**)",
        f"- Box overlap F1: **{_fmt_float(oms['box_f1'])}** · Mean IoU: **{_fmt_float(oms['mean_iou'])}** · Median IoU: **{_fmt_float(oms['median_iou'])}** · Min IoU: **{_fmt_float(oms['min_iou'])}**",
        f"- Đạt ngưỡng IoU theo kích thước (`0.70` cho `[20,50)` px, `0.85` cho `≥50` px): **{_fmt_ratio(oms['iou_bar_pass']['hit'], oms['iou_bar_pass']['support'])}**",
        "",
        "| Thuộc tính | Đồng thuận |",
        "|---|---|",
    ]
    for key in ("label", "seat", "age", "belt", "can_review", "occluded"):
        row = oms["attribute_agreement"][key]
        lines.append(f"| `{key}` | {_fmt_ratio(row['hit'], row['support'])} |")

    lines.extend([
        "",
        "### Chi tiết OMS theo ảnh",
        "",
        "| Ảnh | R1 | R2 | Ghép | Chỉ R1 | Chỉ R2 | Mean IoU | Min IoU | Số bất đồng |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for row in oms["per_image"]:
        lines.append(
            f"| `{row['file_name']}` | {row['n_r1']} | {row['n_r2']} | {row['matched']} | "
            f"{row['only_r1']} | {row['only_r2']} | {_fmt_float(row['mean_iou'])} | "
            f"{_fmt_float(row['min_iou'])} | {row['n_disagreements']} |"
        )

    lines.extend([
        "",
        "## 2. Pose 17 IAA",
        "",
        f"- Số ảnh pose chung: **{len(pose['common_pose_images'])}** ({', '.join(pose['common_pose_images']) or 'không có'})",
        f"- Tổng skeleton: `{r1_label}` = **{pose['total_r1_poses']}**, `{r2_label}` = **{pose['total_r2_poses']}**, ghép theo `(image, seat)` = **{pose['matched_pose_pairs']}**",
        f"- Đồng thuận trạng thái (`visible`/`occluded`/`outside`): **{_fmt_ratio(pose['state_agreement']['hit'], pose['state_agreement']['support'])}**",
        f"- PCK đồng thuận `both-visible` (`±{pose['visible_tol_px']:.0f}` px): **{_fmt_ratio(pose['both_visible_pck']['hit'], pose['both_visible_pck']['support'])}**",
        f"- PCK đồng thuận `any-occluded` (`±{pose['occluded_tol_px']:.0f}` px): **{_fmt_ratio(pose['any_occluded_pck']['hit'], pose['any_occluded_pck']['support'])}**",
        "",
    ])
    if pose["paired_skeletons"]:
        lines.extend([
            "### Chi tiết theo skeleton",
            "",
            "| Ảnh | Seat | R1 ID | R2 ID | State acc | Mean dist (px) | Max dist (px) | Nghi đảo L/R? |",
            "|---|---|---|---|---:|---:|---:|---|",
        ])
        for row in pose["paired_skeletons"]:
            flag = "CÓ — kiểm tra ngay!" if row["suspected_lr_swap"] else "Không"
            lines.append(
                f"| `{row['file_name']}` | `{row['seat']}` | `{row['r1_uid']}` | `{row['r2_uid']}` | "
                f"{_fmt_float(row['state_accuracy'])} | {_fmt_float(row['mean_dist_px'], 2)} | "
                f"{_fmt_float(row['max_dist_px'], 2)} | {flag} |"
            )
        lines.extend([
            "",
            "### Chi tiết theo từng khớp (1–17)",
            "",
            "| ID | Tên khớp (theo ảnh) | Đồng thuận state | Mean dist (px) | Max dist (px) | Both-vis PCK | Any-occ PCK |",
            "|---:|---|---|---:|---:|---|---|",
        ])
        for j in pose["per_joint"]:
            lines.append(
                f"| `{j['id']}` | `{j['name']}` | {_fmt_ratio(j['state_hit'], j['state_n'])} | "
                f"{_fmt_float(j['mean_dist_px'], 2)} | {_fmt_float(j['max_dist_px'], 2)} | "
                f"{_fmt_ratio(j['both_vis_hit'], j['both_vis_n'])} | {_fmt_ratio(j['any_occ_hit'], j['any_occ_n'])} |"
            )

    all_dis = oms["disagreements"] + pose["disagreements"]
    lines.extend([
        "",
        f"## 3. Danh sách bất đồng cần Reviewer phân xử ({len(all_dis)} mục)",
        "",
    ])
    if not all_dis:
        lines.append("Không phát hiện bất đồng vượt ngưỡng giữa hai lượt gán.")
    else:
        lines.extend([
            "| Ảnh | Loại | Mã kiểu | R1 ID | R2 ID | Chi tiết |",
            "|---|---|---|---|---|---|",
        ])
        for row in all_dis:
            lines.append(
                f"| `{row['image']}` | `{row['modality']}` | `{row['kind']}` | "
                f"`{row['r1_uid'] or '-'}` | `{row['r2_uid'] or '-'}` | {row['detail']} |"
            )

    lines.extend([
        "",
        "## 4. Giới hạn công cụ",
        "",
        "- IAA chỉ đo **độ đồng thuận giữa 2 lượt gán** (`R1` vs `R2`), không thay thế ground truth (`gold`): nếu cả hai người cùng bỏ sót 1 đối tượng (ví dụ vật tối màu) thì IAA vẫn cao.",
        "- Ngưỡng ghép cặp box dùng greedy IoU ≥ 0.50 (giống `oms_lab.match.match_boxes`).",
        "- Cảnh báo `suspected_lr_swap` chỉ là gợi ý dựa trên khoảng cách khớp trung bình khi hoán đổi ID chẵn/lẻ; Reviewer vẫn phải mở ảnh gốc để phân xử.",
        "",
    ])
    return "\n".join(lines)


def write_review_draft_csv(disagreements: list[dict], out_path: Path, reviewer: str) -> None:
    with out_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("image", "issue", "status", "reason", "reviewer"))
        for row in disagreements:
            uids = "/".join(x for x in (row["r1_uid"], row["r2_uid"]) if x)
            issue = f"IAA_{row['modality'].upper()}_{row['kind']} ({uids}): {row['detail']}"
            writer.writerow((
                row["image"],
                issue,
                "open",
                "Can reviewer mo anh goc doi chieu R1 vs R2 va chot quyet dinh",
                reviewer,
            ))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Compute OMS + Pose 17 IAA between two normalized exports.")
    parser.add_argument("--r1", required=True, help="Normalized directory for Round 1 (e.g. work/before or work/after)")
    parser.add_argument("--r2", required=True, help="Normalized directory for independent Round 2 (e.g. work/r2)")
    parser.add_argument("--out", required=True, help="Output directory for iaa_summary.json, iaa_report.md, and draft CSV")
    parser.add_argument("--config", default=str(ROOT / "config/lab.yaml"), help="Path to lab.yaml")
    parser.add_argument("--r1-label", default="R1", help="Display label for R1 in report")
    parser.add_argument("--r2-label", default="R2", help="Display label for R2 in report")
    parser.add_argument("--images", default="", help="Optional comma-separated list of file_names to evaluate")
    parser.add_argument("--reviewer", default="PENDING_REVIEWER", help="Default reviewer column value in draft CSV")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    thresholds = _load_thresholds(Path(args.config))
    r1_data = _load_normalized(Path(args.r1))
    r2_data = _load_normalized(Path(args.r2))
    image_filter = {item.strip() for item in args.images.split(",") if item.strip()} or None

    oms = compute_oms_iaa(r1_data, r2_data, thresholds, image_filter=image_filter)
    pose = compute_pose_iaa(r1_data, r2_data, thresholds, image_filter=image_filter)

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = {"r1_label": args.r1_label, "r2_label": args.r2_label, "oms": oms, "pose": pose}
    (out_dir / "iaa_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    (out_dir / "iaa_report.md").write_text(render_markdown(oms, pose, args.r1_label, args.r2_label), encoding="utf-8")
    write_review_draft_csv(oms["disagreements"] + pose["disagreements"], out_dir / "disagreements_review_draft.csv", args.reviewer)

    print(json.dumps({
        "oms_images": len(oms["common_images"]),
        "oms_matched": oms["matched_pairs"],
        "oms_mean_iou": oms["mean_iou"],
        "oms_disagreements": len(oms["disagreements"]),
        "pose_images": len(pose["common_pose_images"]),
        "pose_matched": pose["matched_pose_pairs"],
        "pose_state_acc": pose["state_agreement"]["rate"],
        "pose_disagreements": len(pose["disagreements"]),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
