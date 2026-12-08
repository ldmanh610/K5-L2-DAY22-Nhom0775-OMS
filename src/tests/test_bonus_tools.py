"""Unit and integration tests for Day 22 bonus tools in ``src/``."""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from oms_lab.__main__ import main as oms_main
from oms_lab.submission import _check_review_log
from src.extra_qc import main as extra_qc_main, run_extra_qc
from src.iaa_oms_pose import compute_oms_iaa, compute_pose_iaa, main as iaa_main

SEAT_MAP = json.loads((ROOT / "config/seat_maps/zoe_rear.json").read_text(encoding="utf-8"))
THRESHOLDS = yaml.safe_load((ROOT / "config/thresholds.yaml").read_text(encoding="utf-8"))


def _make_pose_points(*, cx: float = 200.0, swap_lr: bool = False, outside_ids: set[int] | None = None) -> list[dict]:
    """Build a valid 17-keypoint skeleton following Day 22 image-left(odd)/right(even) IDs."""
    outside_ids = outside_ids or set()
    offsets = {
        1: (0, -80),
        2: (12, -88), 3: (-12, -88),
        4: (24, -80), 5: (-24, -80),
        6: (40, -40), 7: (-40, -40),
        8: (55, 10), 9: (-55, 10),
        10: (60, 55), 11: (-60, 55),
        12: (28, 45), 13: (-28, 45),
        14: (30, 110), 15: (-30, 110),
        16: (32, 175), 17: (-32, 175),
    }
    pts = []
    for pid in range(1, 18):
        dx, dy = offsets[pid]
        if swap_lr and pid != 1:
            dx = -dx
        if pid in outside_ids:
            pts.append({"id": pid, "state": "outside", "x": None, "y": None})
        else:
            pts.append({"id": pid, "state": "visible", "x": cx + dx, "y": 260.0 + dy})
    return pts


def _write_norm_dir(target: Path, images: list[dict], boxes: list[dict], poses: list[dict]) -> None:
    target.mkdir(parents=True, exist_ok=True)
    for name, rows in (("images.jsonl", images), ("boxes.jsonl", boxes), ("poses.jsonl", poses)):
        (target / name).write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def test_extra_qc_clean_s3_person_and_pose():
    images = [{"image_uid": "u1", "file_name": "d22_wa01.jpg", "width": 960, "height": 640}]
    boxes = [{
        "image_uid": "u1", "annotation_uid": "u1-b1", "label": "person",
        "bbox": [120, 150, 280, 460], "seat": "S3", "age": "adult",
        "belt": "not_fastened", "can_review": False, "occluded": False,
    }]
    poses = [{
        "image_uid": "u1", "annotation_uid": "u1-p1", "label": "person",
        "seat": "S3", "points": _make_pose_points(cx=200.0),
    }]
    res = run_extra_qc(images, boxes, poses, SEAT_MAP)
    assert res["summary"]["n_error"] == 0
    assert res["summary"]["n_review"] == 0


def test_extra_qc_detects_missing_box_lr_swap_outside_band_and_edge():
    images = [{"image_uid": "u1", "file_name": "d22_wa01.jpg", "width": 960, "height": 640}]
    boxes = [{
        "image_uid": "u1", "annotation_uid": "u1-b1", "label": "person",
        # Center at x=750/960=0.781 (S5 band), mistakenly tagged S3, touches bottom edge 639 with occluded=False
        "bbox": [650, 150, 850, 639], "seat": "S3", "age": "adult",
        "belt": "unknown", "can_review": False, "occluded": False,
    }]
    poses = [
        # Swapped L/R and visible joints far outside the S3 box
        {
            "image_uid": "u1", "annotation_uid": "u1-p1", "label": "person",
            "seat": "S3", "points": _make_pose_points(cx=200.0, swap_lr=True),
        },
        # No matching person box at S5
        {
            "image_uid": "u1", "annotation_uid": "u1-p2", "label": "person",
            "seat": "S5", "points": _make_pose_points(cx=750.0),
        },
    ]
    res = run_extra_qc(images, boxes, poses, SEAT_MAP)
    rules = {row["rule_id"] for row in res["findings"]}
    assert "X_POSE_NO_PERSON_BOX" in rules
    assert "X_POSE_OUTSIDE_BOX" in rules
    assert "X_POSE_LR_SWAP" in rules
    assert "X_SEAT_BAND_CHECK" in rules
    assert "X_CLIPPED_NOT_OCCLUDED" in rules
    assert res["summary"]["n_error"] == 1


def test_extra_qc_respects_ambiguous_seat_band_and_outside_points():
    images = [{"image_uid": "u1", "file_name": "d22_wa02.jpg", "width": 1000, "height": 640}]
    # Center at x=380/1000=0.38, inside S3 upper margin (0.35 + 0.04 = 0.39) -> no warning
    boxes = [{
        "image_uid": "u1", "annotation_uid": "u1-b1", "label": "person",
        "bbox": [280, 150, 480, 500], "seat": "S3", "age": "adult",
        "belt": "unknown", "can_review": False, "occluded": False,
    }]
    poses = [{
        "image_uid": "u1", "annotation_uid": "u1-p1", "label": "person",
        "seat": "S3", "points": _make_pose_points(cx=380.0, outside_ids={14, 15, 16, 17}),
    }]
    res = run_extra_qc(images, boxes, poses, SEAT_MAP)
    assert res["findings"] == []


def test_extra_qc_dark_image_hint_on_calibration_jpegs():
    images = [
        {"image_uid": "c1", "file_name": "d22_c01.jpg", "width": 960, "height": 640},
        {"image_uid": "c2", "file_name": "d22_c02.jpg", "width": 960, "height": 640},
        {"image_uid": "c4", "file_name": "d22_c04.jpg", "width": 960, "height": 640},
    ]
    res = run_extra_qc(images, [], [], SEAT_MAP, images_dir=ROOT / "data/images")
    dark_files = {row["file_name"] for row in res["findings"] if row["rule_id"] == "X_DARK_IMAGE_HINT"}
    assert "d22_c01.jpg" not in dark_files
    assert "d22_c02.jpg" in dark_files
    assert "d22_c04.jpg" in dark_files


def test_iaa_oms_and_pose_reports_disagreements_and_valid_review_csv(tmp_path):
    img = [{"image_uid": "u8", "file_name": "d22_wa08.jpg", "width": 960, "height": 640}]
    b_r1 = [
        {
            "image_uid": "u8", "annotation_uid": "u8-b1", "label": "person",
            "bbox": [100, 100, 300, 500], "seat": "S3", "age": "adult",
            "belt": "not_fastened", "can_review": False, "occluded": False,
        },
        {
            "image_uid": "u8", "annotation_uid": "u8-b2", "label": "item",
            "bbox": [650, 400, 780, 540], "seat": "S5", "occluded": False,
        },
    ]
    b_r2 = [
        {
            "image_uid": "u8", "annotation_uid": "u8-b1", "label": "person",
            "bbox": [102, 102, 298, 498], "seat": "S3", "age": "adult",
            "belt": "unknown", "can_review": False, "occluded": False,
        },
        {
            "image_uid": "u8", "annotation_uid": "u8-b2", "label": "child_seat",
            "bbox": [400, 300, 520, 480], "seat": "S4", "occluded": False,
        },
    ]
    p_r1 = [{"image_uid": "u8", "annotation_uid": "u8-p1", "label": "person", "seat": "S3", "points": _make_pose_points(cx=200.0)}]
    p_r2_swapped = [{"image_uid": "u8", "annotation_uid": "u8-p1", "label": "person", "seat": "S3", "points": _make_pose_points(cx=200.0, swap_lr=True)}]

    r1_dir = tmp_path / "r1"
    r2_dir = tmp_path / "r2"
    out_dir = tmp_path / "iaa"
    _write_norm_dir(r1_dir, img, b_r1, p_r1)
    _write_norm_dir(r2_dir, img, b_r2, p_r2_swapped)

    assert iaa_main(["--r1", str(r1_dir), "--r2", str(r2_dir), "--out", str(out_dir), "--reviewer", "E - Luong Duc Manh"]) == 0
    summary = json.loads((out_dir / "iaa_summary.json").read_text(encoding="utf-8"))
    assert summary["oms"]["matched_pairs"] == 1
    assert summary["oms"]["only_r1"] == 1
    assert summary["oms"]["only_r2"] == 1
    assert summary["oms"]["attribute_agreement"]["belt"]["hit"] == 0
    assert summary["pose"]["paired_skeletons"][0]["suspected_lr_swap"] is True

    # Ensure generated draft CSV conforms strictly to official qc/review_log.csv validator!
    fake_root = tmp_path / "sub"
    (fake_root / "qc").mkdir(parents=True)
    (fake_root / "qc/review_log.csv").write_text(
        (out_dir / "disagreements_review_draft.csv").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    _check_review_log(fake_root, {"d22_wa08.jpg"})
    with (out_dir / "disagreements_review_draft.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) >= 4


def test_iaa_perfect_agreement_has_zero_disagreements():
    images = {"d22_wa13.jpg": {"image_uid": "u13", "file_name": "d22_wa13.jpg", "width": 960, "height": 640}}
    box = {
        "image_uid": "u13", "annotation_uid": "u13-b1", "label": "person",
        "bbox": [120, 120, 320, 480], "seat": "S3", "age": "child",
        "belt": "unknown", "can_review": True, "occluded": False,
    }
    pose = {"image_uid": "u13", "annotation_uid": "u13-p1", "label": "person", "seat": "S3", "points": _make_pose_points(cx=220.0)}
    data = {"images": images, "boxes_by_name": {"d22_wa13.jpg": [box]}, "poses_by_name": {"d22_wa13.jpg": [pose]}}
    oms = compute_oms_iaa(data, data, THRESHOLDS)
    pose_res = compute_pose_iaa(data, data, THRESHOLDS)
    assert oms["mean_iou"] == 1.0
    assert oms["disagreements"] == []
    assert pose_res["both_visible_pck"]["rate"] == 1.0
    assert pose_res["disagreements"] == []


def test_cli_end_to_end_on_demo_checkpoints(tmp_path):
    d2 = tmp_path / "d2"
    d3 = tmp_path / "d3"
    assert oms_main(["normalize", "--input", str(ROOT / "demo/checkpoints/D2_with_errors.xml"), "--manifest", str(ROOT / "data/manifests/images.jsonl"), "--out", str(d2)]) == 0
    assert oms_main(["normalize", "--input", str(ROOT / "demo/checkpoints/D3_corrected.xml"), "--manifest", str(ROOT / "data/manifests/images.jsonl"), "--out", str(d3)]) == 0

    iaa_out = tmp_path / "iaa_demo"
    assert iaa_main(["--r1", str(d2), "--r2", str(d3), "--out", str(iaa_out), "--r1-label", "D2", "--r2-label", "D3"]) == 0
    assert (iaa_out / "iaa_report.md").is_file()

    qc_out = tmp_path / "qc_demo"
    assert extra_qc_main(["--input", str(d3), "--out", str(qc_out), "--images-dir", str(ROOT / "data/images"), "--fail-on-error"]) == 0
    qc_summary = json.loads((qc_out / "extra_qc.json").read_text(encoding="utf-8"))["summary"]
    assert qc_summary["n_error"] == 0
    assert qc_summary["n_images"] == 6
