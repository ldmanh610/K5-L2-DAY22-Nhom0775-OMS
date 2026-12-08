"""Cross-modal geometric and low-light advisory QC checks for Day 22 OMS + Pose 17.

Supplements ``python -m oms_lab check`` (which remains the authoritative schema checker).
Heuristic rules emit ``REVIEW`` or ``INFO`` advisories only — reviewers MUST inspect the
original images before editing any annotation in CVAT, and never assign ``seat`` purely
from horizontal box center.

Rules:
- ``X_POSE_NO_PERSON_BOX`` (ERROR): skeleton seat has no matching ``person`` box in the same image.
- ``X_POSE_OUTSIDE_BOX`` (REVIEW): fraction of skeleton ``visible`` points inside matched person box
  (plus margin) falls below threshold.
- ``X_POSE_LR_SWAP`` (REVIEW): symmetric head/torso pairs violate Day 22's image-side convention
  (even IDs = image right, odd IDs = image left, i.e., ``x_even > x_odd``).
- ``X_SEAT_BAND_CHECK`` (REVIEW): box horizontal center falls outside its declared seat band in
  ``zoe_rear.json`` (beyond ``ambiguous_band_half_width``).
- ``X_CLIPPED_NOT_OCCLUDED`` (REVIEW): box touches image frame edge while ``occluded`` is ``false``.
- ``X_DARK_IMAGE_HINT`` (INFO, when ``--images-dir`` is passed): very dark cabin frame where
  boosting CVAT Brightness/Gamma is recommended to avoid missing dark items or seats.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import yaml
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from oms_lab.normalize import read_jsonl
from oms_lab.schema import finite_box, load_json

# Head/torso symmetric pairs: (image_right_even_id, image_left_odd_id, label)
# Wrists/elbows/knees/ankles are intentionally excluded because limbs can cross naturally.
SYMMETRIC_PAIRS: tuple[tuple[int, int, str], ...] = (
    (2, 3, "eyes"),
    (4, 5, "ears"),
    (6, 7, "shoulders"),
    (12, 13, "hips"),
)


def _load_seat_map(config_path: Path) -> dict:
    cfg = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    lab_root = config_path.resolve().parent.parent if config_path.parent.name == "config" else config_path.resolve().parent
    return load_json(lab_root / cfg["seat_map"])


def _finding(rule_id: str, severity: str, file_name: str, annotation_uids: list[str], seat: str, description: str) -> dict:
    return {
        "rule_id": rule_id,
        "severity": severity,
        "file_name": file_name,
        "annotation_uids": annotation_uids,
        "seat": seat,
        "description": description,
    }


def _point_in_box(x: float, y: float, bbox: list[float], margin: float) -> bool:
    x1, y1, x2, y2 = (float(v) for v in bbox)
    return (x1 - margin) <= x <= (x2 + margin) and (y1 - margin) <= y <= (y2 + margin)


def run_extra_qc(
    images: list[dict],
    boxes: list[dict],
    poses: list[dict],
    seat_map: dict,
    *,
    box_margin_px: float = 8.0,
    min_inside_ratio: float = 0.85,
    lr_swap_tol_px: float = 8.0,
    edge_px: float = 2.0,
    images_dir: Path | None = None,
    dark_median_luma: float = 8.0,
) -> dict:
    findings: list[dict] = []
    img_by_uid = {row["image_uid"]: row for row in images}
    bands = seat_map.get("bands_x_fraction") or {}
    amb_half = float(seat_map.get("ambiguous_band_half_width", 0.04))

    persons_by_key: dict[tuple[str, str], list[dict]] = defaultdict(list)

    for box in boxes:
        img = img_by_uid.get(box["image_uid"])
        if not img or not finite_box(box.get("bbox")):
            continue
        fname = img["file_name"]
        w, h = float(img["width"]), float(img["height"])
        x1, y1, x2, y2 = (float(v) for v in box["bbox"])
        seat = str(box.get("seat") or "")
        uid = box["annotation_uid"]

        if box.get("label") == "person" and seat:
            persons_by_key[(box["image_uid"], seat)].append(box)

        if seat in bands and w > 0:
            cx_frac = ((x1 + x2) * 0.5) / w
            lo, hi = float(bands[seat][0]), float(bands[seat][1])
            if cx_frac < lo - amb_half or cx_frac > hi + amb_half:
                expected = [s for s, (slo, shi) in bands.items() if float(slo) <= cx_frac <= float(shi)]
                hint = f" (nearest band: {expected[0]})" if expected else ""
                findings.append(_finding(
                    "X_SEAT_BAND_CHECK",
                    "REVIEW",
                    fname,
                    [uid],
                    seat,
                    f"box center x={cx_frac:.3f} is outside {seat} band [{lo:.2f}, {hi:.2f}] ± {amb_half:.2f}{hint}; verify hip position on image",
                ))

        touches_edge = x1 <= edge_px or y1 <= edge_px or x2 >= (w - edge_px) or y2 >= (h - edge_px)
        if touches_edge and box.get("occluded") is False:
            edges = []
            if x1 <= edge_px:
                edges.append("left")
            if y1 <= edge_px:
                edges.append("top")
            if x2 >= w - edge_px:
                edges.append("right")
            if y2 >= h - edge_px:
                edges.append("bottom")
            findings.append(_finding(
                "X_CLIPPED_NOT_OCCLUDED",
                "REVIEW",
                fname,
                [uid],
                seat,
                f"box touches frame edge ({','.join(edges)}) with occluded=false; verify clipping convention",
            ))

    for pose in poses:
        img = img_by_uid.get(pose["image_uid"])
        fname = img["file_name"] if img else pose["image_uid"]
        seat = str(pose.get("seat") or "")
        puid = pose["annotation_uid"]

        candidates = persons_by_key.get((pose["image_uid"], seat), [])
        if not candidates:
            findings.append(_finding(
                "X_POSE_NO_PERSON_BOX",
                "ERROR",
                fname,
                [puid],
                seat,
                f"skeleton has seat={seat!r} with no matching person box in oms.xml (verify-submission will reject)",
            ))
        else:
            vis_pts = [
                pt for pt in pose["points"]
                if pt.get("state") == "visible" and pt.get("x") is not None and pt.get("y") is not None
            ]
            if vis_pts:
                best_ratio = -1.0
                best_box = candidates[0]
                best_out: list[int] = []
                for box in candidates:
                    out_ids = [
                        pt["id"] for pt in vis_pts
                        if not _point_in_box(float(pt["x"]), float(pt["y"]), box["bbox"], box_margin_px)
                    ]
                    ratio = (len(vis_pts) - len(out_ids)) / len(vis_pts)
                    if ratio > best_ratio:
                        best_ratio = ratio
                        best_box = box
                        best_out = out_ids
                if best_ratio + 1e-9 < min_inside_ratio:
                    findings.append(_finding(
                        "X_POSE_OUTSIDE_BOX",
                        "REVIEW",
                        fname,
                        [puid, best_box["annotation_uid"]],
                        seat,
                        (
                            f"only {len(vis_pts) - len(best_out)}/{len(vis_pts)} ({100.0 * best_ratio:.0f}%) "
                            f"visible keypoints fall inside person box (margin={box_margin_px:.0f}px); "
                            f"outside IDs={best_out}"
                        ),
                    ))

        by_id = {pt.get("id"): pt for pt in pose["points"]}
        inverted = []
        for right_id, left_id, pair_name in SYMMETRIC_PAIRS:
            pr, pl = by_id.get(right_id), by_id.get(left_id)
            if not pr or not pl:
                continue
            if pr.get("state") == "outside" or pl.get("state") == "outside":
                continue
            if pr.get("x") is None or pl.get("x") is None:
                continue
            xr, xl = float(pr["x"]), float(pl["x"])
            if xr + lr_swap_tol_px < xl:
                inverted.append(f"{pair_name}(id{right_id}.x={xr:.0f}<id{left_id}.x={xl:.0f})")
        if inverted:
            findings.append(_finding(
                "X_POSE_LR_SWAP",
                "REVIEW",
                fname,
                [puid],
                seat,
                "possible image-left/right swap (even IDs must be image-right): " + ", ".join(inverted),
            ))

    luma_stats = []
    if images_dir is not None and images_dir.is_dir():
        for img in sorted(images, key=lambda row: row["file_name"]):
            jpeg = images_dir / img["file_name"]
            if not jpeg.is_file():
                continue
            with Image.open(jpeg) as pil_img:
                gray = np.asarray(pil_img.convert("L"), dtype=np.float32)
            # Focus on lower 70% (cabin bench, excluding bright rear windshield at top)
            cabin = gray[int(gray.shape[0] * 0.30):, :]
            med = float(np.median(cabin))
            mean = float(np.mean(cabin))
            p90 = float(np.percentile(cabin, 90))
            luma_stats.append({
                "file_name": img["file_name"],
                "cabin_median_luma": round(med, 1),
                "cabin_mean_luma": round(mean, 1),
                "cabin_p90_luma": round(p90, 1),
            })
            if med < dark_median_luma:
                findings.append(_finding(
                    "X_DARK_IMAGE_HINT",
                    "INFO",
                    img["file_name"],
                    [],
                    "",
                    (
                        f"dark cabin bench (median luma={med:.1f}/255 < {dark_median_luma:.0f}); "
                        "temporarily boost CVAT Brightness/Gamma during inspection to catch dark items/seats"
                    ),
                ))

    by_rule = Counter(row["rule_id"] for row in findings)
    by_sev = Counter(row["severity"] for row in findings)
    return {
        "summary": {
            "n_images": len(images),
            "n_boxes": len(boxes),
            "n_poses": len(poses),
            "n_error": by_sev.get("ERROR", 0),
            "n_review": by_sev.get("REVIEW", 0),
            "n_info": by_sev.get("INFO", 0),
            "by_rule": dict(sorted(by_rule.items())),
        },
        "findings": findings,
        "luma_stats": luma_stats,
    }


def render_markdown(result: dict) -> str:
    s = result["summary"]
    lines = [
        "# Báo cáo kiểm tra chéo hình học & độ sáng (`src/extra_qc.py`)",
        "",
        f"- Ảnh: **{s['n_images']}** · Box OMS: **{s['n_boxes']}** · Skeleton Pose 17: **{s['n_poses']}**",
        f"- Kết quả: **`ERROR` = {s['n_error']}** · **`REVIEW` = {s['n_review']}** · **`INFO` = {s['n_info']}**",
        "",
    ]
    if s["by_rule"]:
        lines.extend([
            "| Luật | Số lượng |",
            "|---|---:|",
        ])
        for rule, count in s["by_rule"].items():
            lines.append(f"| `{rule}` | {count} |")
        lines.append("")

    if result["findings"]:
        lines.extend([
            "## Chi tiết cảnh báo",
            "",
            "| Mức | Luật | Ảnh | Seat | Annotation IDs | Mô tả |",
            "|---|---|---|---|---|---|",
        ])
        for row in result["findings"]:
            uids = ", ".join(row["annotation_uids"]) or "-"
            lines.append(
                f"| `{row['severity']}` | `{row['rule_id']}` | `{row['file_name']}` | "
                f"`{row['seat'] or '-'}` | `{uids}` | {row['description']} |"
            )
    else:
        lines.append("Không có cảnh báo nào.")

    lines.extend([
        "",
        "## Giới hạn & lưu ý sử dụng",
        "",
        "- `X_SEAT_BAND_CHECK` dùng tâm ngang `bbox` chỉ để gợi ý rà soát; theo `docs/GUIDELINE.md`, `seat` phải xác định theo **vị trí hông** trên ảnh (vd: người ngồi `S3` vươn tay sang giữa có thể kéo tâm box gần ranh `0.35`).",
        "- `X_POSE_LR_SWAP` chỉ kiểm tra các cặp đầu/thân (`2/3`, `4/5`, `6/7`, `12/13`), bỏ qua tay/chân để tránh báo giả khi bắt chéo. Khi người quay nghiêng mạnh, 2 vai hoặc 2 tai có thể gần nhau hoặc chồng lấp.",
        "- `X_CLIPPED_NOT_OCCLUDED` tham chiếu quy ước demo SVIRO (box chạm mép khung ảnh bật `occluded=1`); cần xác nhận lại trên ảnh gốc.",
        "- `X_DARK_IMAGE_HINT` chỉ đọc ảnh gốc (không chỉnh sửa JPEG), cảnh báo ảnh cabin tối để người gán tăng Brightness/Gamma tạm thời ngay trong giao diện CVAT.",
        "",
    ])
    return "\n".join(lines)


def write_outputs(result: dict, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "extra_qc.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    (out_dir / "extra_qc.md").write_text(render_markdown(result), encoding="utf-8")
    with (out_dir / "extra_qc.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("rule_id", "severity", "file_name", "annotation_uids", "seat", "description"))
        for row in result["findings"]:
            writer.writerow((
                row["rule_id"],
                row["severity"],
                row["file_name"],
                "|".join(row["annotation_uids"]),
                row["seat"],
                row["description"],
            ))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Advisory cross-modal geometric & dark-image QC for OMS + Pose 17.")
    parser.add_argument("--input", required=True, help="Normalized directory from oms_lab normalize")
    parser.add_argument("--out", required=True, help="Output directory for extra_qc.{json,csv,md}")
    parser.add_argument("--config", default=str(ROOT / "config/lab.yaml"), help="Path to lab.yaml")
    parser.add_argument("--images-dir", default="", help="Optional JPEG directory for read-only dark-frame check")
    parser.add_argument("--box-margin-px", type=float, default=8.0, help="Margin around person box for X_POSE_OUTSIDE_BOX")
    parser.add_argument("--min-inside-ratio", type=float, default=0.85, help="Minimum fraction of visible joints inside box")
    parser.add_argument("--lr-swap-tol-px", type=float, default=8.0, help="Tolerance (px) before flagging x_even < x_odd")
    parser.add_argument("--edge-px", type=float, default=2.0, help="Edge distance (px) for X_CLIPPED_NOT_OCCLUDED")
    parser.add_argument("--dark-median-luma", type=float, default=8.0, help="Median cabin luma (0-255) threshold (calibrated on SVIRO Zoe)")
    parser.add_argument("--fail-on-error", action="store_true", help="Exit 5 if any ERROR finding exists")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    work = Path(args.input)
    for name in ("images.jsonl", "boxes.jsonl", "poses.jsonl"):
        if not (work / name).is_file():
            raise FileNotFoundError(work / name)
    seat_map = _load_seat_map(Path(args.config))
    images = read_jsonl(work / "images.jsonl")
    boxes = read_jsonl(work / "boxes.jsonl")
    poses = read_jsonl(work / "poses.jsonl")
    images_dir = Path(args.images_dir) if args.images_dir else None

    result = run_extra_qc(
        images,
        boxes,
        poses,
        seat_map,
        box_margin_px=args.box_margin_px,
        min_inside_ratio=args.min_inside_ratio,
        lr_swap_tol_px=args.lr_swap_tol_px,
        edge_px=args.edge_px,
        images_dir=images_dir,
        dark_median_luma=args.dark_median_luma,
    )
    write_outputs(result, Path(args.out))
    print(json.dumps(result["summary"], ensure_ascii=False))
    if args.fail_on_error and result["summary"]["n_error"] > 0:
        return 5
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
