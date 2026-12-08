"""Comprehensive unit tests for ``src.oms_qc_suite`` (valid & error/edge cases)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
import yaml
from PIL import Image

from oms_lab.schema import load_json
from src.oms_qc_suite.cli import main as cli_main
from src.oms_qc_suite.geom_qc import check_extra_rules
from src.oms_qc_suite.iaa import cohen_kappa, compare_r1_r2, hungarian_max_weight, match_boxes_optimal
from src.oms_qc_suite.xml_merge import merge_cvat_xmls

ROOT = Path(__file__).resolve().parents[2]
SEAT_MAP = load_json(ROOT / "config/seat_maps/zoe_rear.json")
THRESHOLDS = yaml.safe_load((ROOT / "config/thresholds.yaml").read_text(encoding="utf-8"))


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(r) for r in rows) + ("\n" if rows else ""), encoding="utf-8")


def _make_clean_skeleton(cx: float = 200.0, top_y: float = 120.0, swapped: bool = False) -> list[dict]:
    """Build a anatomically consistent 17-point skeleton (even=image-right, odd=image-left)."""
    sign = -1.0 if swapped else 1.0
    coords = {
        1: (cx, top_y + 20),
        2: (cx + sign * 12, top_y + 12), 3: (cx - sign * 12, top_y + 12),
        4: (cx + sign * 24, top_y + 20), 5: (cx - sign * 24, top_y + 20),
        6: (cx + sign * 45, top_y + 70), 7: (cx - sign * 45, top_y + 70),
        8: (cx + sign * 60, top_y + 140), 9: (cx - sign * 60, top_y + 140),
        10: (cx + sign * 65, top_y + 205), 11: (cx - sign * 65, top_y + 205),
        12: (cx + sign * 35, top_y + 210), 13: (cx - sign * 35, top_y + 210),
        14: (cx + sign * 40, top_y + 300), 15: (cx - sign * 40, top_y + 300),
        16: (cx + sign * 42, top_y + 390), 17: (cx - sign * 42, top_y + 390),
    }
    pts = []
    for pid in range(1, 18):
        x, y = coords[pid]
        state = "outside" if pid in (16, 17) else "visible"
        pts.append({"id": pid, "x": None if state == "outside" else x, "y": None if state == "outside" else y, "state": state})
    return pts


def _make_norm_dir(
    root: Path,
    *,
    images: list[dict],
    boxes: list[dict],
    poses: list[dict],
) -> Path:
    _write_jsonl(root / "images.jsonl", images)
    _write_jsonl(root / "boxes.jsonl", boxes)
    _write_jsonl(root / "poses.jsonl", poses)
    return root


def test_hungarian_beats_greedy_on_overlapping_assignment() -> None:
    # Matrix where greedy picks (0,0)=0.90 leaving (1,1)=0.0 (total 0.90),
    # while Hungarian picks (0,1)=0.80 + (1,0)=0.85 (total 1.65).
    w = np.array([[0.90, 0.80], [0.85, 0.0]], dtype=np.float64)
    pairs = hungarian_max_weight(w)
    assert pairs == [(0, 1), (1, 0)]


def test_cohen_kappa_and_alpha_exact_and_partial() -> None:
    perfect = cohen_kappa([("adult", "adult"), ("child", "child"), ("adult", "adult")])
    assert perfect["agreement"] == 1.0
    assert perfect["cohen_kappa"] == 1.0
    assert perfect["krippendorff_alpha"] == 1.0

    mixed = cohen_kappa([("adult", "adult"), ("adult", "child"), ("child", "child"), ("child", "child")])
    assert mixed["agreement"] == 0.75
    assert 0.0 < mixed["cohen_kappa"] < 1.0
    assert 0.0 < mixed["krippendorff_alpha"] < 1.0


def test_compare_r1_r2_clean_agreement(tmp_path: Path) -> None:
    img = {"image_uid": "u1", "file_name": "d22_wa08.jpg", "width": 960, "height": 640, "pose_required": True}
    box = {
        "image_uid": "u1", "annotation_uid": "b1", "label": "person",
        "bbox": [100, 100, 300, 520], "seat": "S3", "age": "adult", "belt": "not_fastened",
        "can_review": False, "occluded": False,
    }
    pose = {"image_uid": "u1", "annotation_uid": "p1", "label": "person", "seat": "S3", "points": _make_clean_skeleton()}
    d1 = _make_norm_dir(tmp_path / "r1", images=[img], boxes=[box], poses=[pose])
    d2 = _make_norm_dir(tmp_path / "r2", images=[img], boxes=[box], poses=[pose])

    res = compare_r1_r2(d1, d2, THRESHOLDS)
    assert res["oms"]["box_f1"] == 1.0
    assert res["oms"]["mean_iou"] == 1.0
    assert res["oms"]["attributes"]["age"]["cohen_kappa"] == 1.0
    assert res["pose"]["visible_pck_5px"] == 1.0
    assert res["pose"]["mean_oks"] == 1.0
    assert res["critical_child_alerts"] == []
    assert res["disagreements"] == []


def test_compare_r1_r2_detects_critical_child_and_pose_lr_swap(tmp_path: Path) -> None:
    img = {"image_uid": "u1", "file_name": "d22_wa13.jpg", "width": 960, "height": 640, "pose_required": True}
    b_r1 = {
        "image_uid": "u1", "annotation_uid": "b1", "label": "person",
        "bbox": [100, 100, 300, 520], "seat": "S3", "age": "adult", "belt": "unknown",
        "can_review": False, "occluded": False,
    }
    b_r2 = dict(b_r1, annotation_uid="b2", age="child", can_review=True)
    # R2 also found a child box on S5 missed by R1
    b_r2_extra_child = {
        "image_uid": "u1", "annotation_uid": "b3", "label": "person",
        "bbox": [660, 180, 860, 520], "seat": "S5", "age": "child", "belt": "unknown",
        "can_review": True, "occluded": False,
    }
    p_r1 = {"image_uid": "u1", "annotation_uid": "p1", "label": "person", "seat": "S3", "points": _make_clean_skeleton(swapped=False)}
    p_r2 = {"image_uid": "u1", "annotation_uid": "p2", "label": "person", "seat": "S3", "points": _make_clean_skeleton(swapped=True)}

    d1 = _make_norm_dir(tmp_path / "r1", images=[img], boxes=[b_r1], poses=[p_r1])
    d2 = _make_norm_dir(tmp_path / "r2", images=[img], boxes=[b_r2, b_r2_extra_child], poses=[p_r2])

    res = compare_r1_r2(d1, d2, THRESHOLDS)
    assert len(res["critical_child_alerts"]) == 2
    assert any(p["lr_swap_suspected"] for p in res["pose"]["pairs"])
    assert len(res["review_candidates"]) >= 3


def test_extra_qc_rules_clean_vs_violations(tmp_path: Path) -> None:
    # Create one bright image and one dark night-render image
    imgs_dir = tmp_path / "imgs"
    imgs_dir.mkdir()
    Image.fromarray(np.full((640, 960, 3), 120, dtype=np.uint8)).save(imgs_dir / "d22_wa01.jpg")
    Image.fromarray(np.full((640, 960, 3), 12, dtype=np.uint8)).save(imgs_dir / "d22_wa02.jpg")

    # Clean image wa01: S3 child inside child_seat + well-aligned clean skeleton
    img_ok = {"image_uid": "u_ok", "file_name": "d22_wa01.jpg", "width": 960, "height": 640}
    box_cs = {"image_uid": "u_ok", "annotation_uid": "cs1", "label": "child_seat", "bbox": [80, 100, 310, 540], "seat": "S3"}
    box_ch = {
        "image_uid": "u_ok", "annotation_uid": "ch1", "label": "person",
        "bbox": [110, 110, 290, 510], "seat": "S3", "age": "child", "belt": "unknown", "can_review": True, "occluded": False,
    }
    pose_ok = {"image_uid": "u_ok", "annotation_uid": "p_ok", "label": "person", "seat": "S3", "points": _make_clean_skeleton(200, 120, swapped=False)}

    clean_dir = _make_norm_dir(tmp_path / "clean", images=[img_ok], boxes=[box_cs, box_ch], poses=[pose_ok])
    clean_res = check_extra_rules(clean_dir, SEAT_MAP, images_dir=imgs_dir)
    assert clean_res["summary"]["n_extra_flags"] == 0

    # Violation image wa02 (dark):
    # - adult sitting inside child_seat on S3 (X_CHILD_SEAT_CONTAINMENT)
    # - box labeled S3 placed on S5 side (X_SEAT_BAND_SOFT_CHECK)
    # - skeleton swapped L/R + outside box + bone outlier (X_POSE_LR_SWAP, X_POSE_OUTSIDE_BOX, X_POSE_BONE_OUTLIER)
    # - dark image (X_DARK_IMAGE_RISK)
    img_bad = {"image_uid": "u_bad", "file_name": "d22_wa02.jpg", "width": 960, "height": 640}
    box_cs2 = {"image_uid": "u_bad", "annotation_uid": "cs2", "label": "child_seat", "bbox": [680, 100, 900, 540], "seat": "S3"}
    box_ad2 = {
        "image_uid": "u_bad", "annotation_uid": "ad2", "label": "person",
        "bbox": [700, 120, 880, 500], "seat": "S3", "age": "adult", "belt": "unknown", "can_review": False, "occluded": False,
    }
    bad_pts = _make_clean_skeleton(200, 120, swapped=True)
    # Distort right wrist (ID 10) far away to trigger X_POSE_BONE_OUTLIER
    for pt in bad_pts:
        if pt["id"] == 10:
            pt["x"], pt["y"] = 480.0, 580.0
    pose_bad = {"image_uid": "u_bad", "annotation_uid": "p_bad", "label": "person", "seat": "S3", "points": bad_pts}

    bad_dir = _make_norm_dir(tmp_path / "bad", images=[img_bad], boxes=[box_cs2, box_ad2], poses=[pose_bad])
    bad_res = check_extra_rules(bad_dir, SEAT_MAP, images_dir=imgs_dir)
    rules_hit = set(bad_res["summary"]["by_rule"])
    assert {
        "X_SEAT_BAND_SOFT_CHECK",
        "X_CHILD_SEAT_CONTAINMENT",
        "X_POSE_OUTSIDE_BOX",
        "X_POSE_LR_SWAP",
        "X_POSE_BONE_OUTLIER",
        "X_DARK_IMAGE_RISK",
    }.issubset(rules_hit)


def test_merge_cvat_xmls_orders_and_strips_meta(tmp_path: Path) -> None:
    manifest = tmp_path / "pack_manifest.jsonl"
    _write_jsonl(manifest, [
        {"image_uid": "u1", "file_name": "d22_wa01.jpg", "width": 960, "height": 640, "pose_required": True},
        {"image_uid": "u2", "file_name": "d22_wa02.jpg", "width": 960, "height": 640, "pose_required": False},
    ])
    x1 = tmp_path / "part2.xml"
    x2 = tmp_path / "part1.xml"
    x1.write_text(
        '<?xml version="1.0" encoding="utf-8"?><annotations><version>1.1</version>'
        '<meta><task><owner><email>secret@example.com</email></owner></task></meta>'
        '<image id="0" name="d22_wa02.jpg" width="960" height="640">'
        '<box label="item" occluded="0" xtl="10" ytl="10" xbr="80" ybr="80"><attribute name="seat">S5</attribute></box>'
        '</image></annotations>',
        encoding="utf-8",
    )
    x2.write_text(
        '<?xml version="1.0" encoding="utf-8"?><annotations><version>1.1</version>'
        '<image id="0" name="d22_wa01.jpg" width="960" height="640">'
        '<box label="child_seat" occluded="0" xtl="50" ytl="100" xbr="250" ybr="400"><attribute name="seat">S3</attribute></box>'
        '</image></annotations>',
        encoding="utf-8",
    )
    out = tmp_path / "merged.xml"
    stats = merge_cvat_xmls([x1, x2], out, manifest_path=manifest, strip_meta=True)
    assert stats["n_images"] == 2
    assert stats["images"] == ["d22_wa01.jpg", "d22_wa02.jpg"]
    text = out.read_text(encoding="utf-8")
    assert "<meta>" not in text
    assert "secret@example.com" not in text

    # Duplicate non-empty image must raise ValueError
    with pytest.raises(ValueError, match="Duplicate"):
        merge_cvat_xmls([x1, x1], tmp_path / "dup.xml", manifest_path=manifest)


def test_cli_full_audit_end_to_end(tmp_path: Path) -> None:
    img = {"image_uid": "u1", "file_name": "d22_wa08.jpg", "width": 960, "height": 640, "pose_required": True}
    box = {
        "image_uid": "u1", "annotation_uid": "b1", "label": "person",
        "bbox": [100, 100, 300, 520], "seat": "S3", "age": "adult", "belt": "not_fastened",
        "can_review": False, "occluded": False,
    }
    pose = {"image_uid": "u1", "annotation_uid": "p1", "label": "person", "seat": "S3", "points": _make_clean_skeleton()}
    d1 = _make_norm_dir(tmp_path / "r1", images=[img], boxes=[box], poses=[pose])
    d2 = _make_norm_dir(tmp_path / "r2", images=[img], boxes=[box], poses=[pose])
    out = tmp_path / "audit_out"

    rc = cli_main([
        "full-audit",
        "--r1", str(d1),
        "--r2", str(d2),
        "--config", str(ROOT / "config/lab.yaml"),
        "--out", str(out),
    ])
    assert rc == 0
    for artifact in ("iaa_summary.json", "extra_qc.json", "full_audit.md", "review_candidates.csv", "adjudication_dashboard.html"):
        assert (out / artifact).is_file()
    html = (out / "adjudication_dashboard.html").read_text(encoding="utf-8")
    assert "data:image/jpeg" not in html
    assert "d22_wa08.jpg" in html
