"""CLI entrypoint for ``src.oms_qc_suite`` Bonus toolkit."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import yaml

from oms_lab.schema import load_json
from src.oms_qc_suite.geom_qc import check_extra_rules
from src.oms_qc_suite.iaa import compare_r1_r2, write_review_candidates_csv
from src.oms_qc_suite.report_html import render_markdown_summary, write_adjudication_dashboard
from src.oms_qc_suite.xml_merge import merge_cvat_xmls


def _load_cfg(config_path: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    cfg = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    lab_root = config_path.resolve().parent.parent if config_path.parent.name == "config" else config_path.resolve().parent
    thresholds = yaml.safe_load((lab_root / cfg["thresholds"]).read_text(encoding="utf-8"))
    seat_map = load_json(lab_root / cfg["seat_map"])
    return seat_map, thresholds


def cmd_compare_r2(args: argparse.Namespace) -> int:
    seat_map, thresholds = _load_cfg(Path(args.config))
    res = compare_r1_r2(Path(args.r1), Path(args.r2), thresholds, intersect_only=not args.all_images)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    public_json = {k: v for k, v in res.items() if k != "visual_data"}
    (out / "iaa_summary.json").write_text(json.dumps(public_json, indent=2, ensure_ascii=False), encoding="utf-8")
    (out / "iaa_summary.md").write_text(render_markdown_summary(res, None), encoding="utf-8")
    write_review_candidates_csv(res["review_candidates"], out / "review_candidates.csv")
    write_adjudication_dashboard(out / "adjudication_dashboard.html", res, None, seat_map)

    print(json.dumps({
        "oms_box_f1": res["oms"]["box_f1"],
        "oms_mean_iou": res["oms"]["mean_iou"],
        "pose_visible_pck_5px": res["pose"]["visible_pck_5px"],
        "pose_mean_oks": res["pose"]["mean_oks"],
        "critical_child_alerts": len(res["critical_child_alerts"]),
        "disagreements": len(res["disagreements"]),
        "out": str(out),
    }, ensure_ascii=False))
    return 0


def cmd_qc_extra(args: argparse.Namespace) -> int:
    seat_map, _ = _load_cfg(Path(args.config))
    images_dir = Path(args.images_dir) if args.images_dir else None
    res = check_extra_rules(
        Path(args.input),
        seat_map,
        images_dir=images_dir,
        dark_luma_threshold=float(args.dark_luma),
    )
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "extra_qc.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    (out / "extra_qc.md").write_text(render_markdown_summary(None, res), encoding="utf-8")
    write_adjudication_dashboard(out / "extra_qc_dashboard.html", None, res, seat_map)
    print(json.dumps(res["summary"], ensure_ascii=False))
    return 0


def cmd_full_audit(args: argparse.Namespace) -> int:
    seat_map, thresholds = _load_cfg(Path(args.config))
    iaa = compare_r1_r2(Path(args.r1), Path(args.r2), thresholds, intersect_only=not args.all_images)
    images_dir = Path(args.images_dir) if args.images_dir else None
    extra = check_extra_rules(
        Path(args.r1),
        seat_map,
        images_dir=images_dir,
        dark_luma_threshold=float(args.dark_luma),
    )
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "iaa_summary.json").write_text(
        json.dumps({k: v for k, v in iaa.items() if k != "visual_data"}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    (out / "extra_qc.json").write_text(json.dumps(extra, indent=2, ensure_ascii=False), encoding="utf-8")
    (out / "full_audit.md").write_text(render_markdown_summary(iaa, extra), encoding="utf-8")
    write_review_candidates_csv(iaa["review_candidates"], out / "review_candidates.csv")
    write_adjudication_dashboard(out / "adjudication_dashboard.html", iaa, extra, seat_map)
    print(json.dumps({
        "oms_box_f1": iaa["oms"]["box_f1"],
        "pose_mean_oks": iaa["pose"]["mean_oks"],
        "critical_child_alerts": len(iaa["critical_child_alerts"]),
        "disagreements": len(iaa["disagreements"]),
        "extra_flags": extra["summary"]["n_extra_flags"],
        "dashboard": str(out / "adjudication_dashboard.html"),
    }, ensure_ascii=False))
    return 0


def cmd_merge_xml(args: argparse.Namespace) -> int:
    manifest = Path(args.manifest) if args.manifest else None
    stats = merge_cvat_xmls(
        [Path(p) for p in args.inputs],
        Path(args.out),
        manifest_path=manifest,
        pose_only=bool(args.pose_only),
        strip_meta=not args.keep_meta,
    )
    print(json.dumps(stats, ensure_ascii=False))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m src.oms_qc_suite")
    sub = p.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("compare-r2", help="Compute R1 vs R2 OMS & Pose 17 IAA metrics and HTML dashboard")
    c.add_argument("--r1", required=True, help="Normalized R1 directory (e.g. work/before or work/after)")
    c.add_argument("--r2", required=True, help="Normalized R2 directory (e.g. work/r2)")
    c.add_argument("--config", default="config/lab.yaml")
    c.add_argument("--out", required=True)
    c.add_argument("--all-images", action="store_true", help="Compare union instead of intersection of images")
    c.set_defaults(func=cmd_compare_r2)

    q = sub.add_parser("qc-extra", help="Run 6 read-only X_* geometric, biomechanical, and luminance checks")
    q.add_argument("--input", required=True, help="Normalized directory (e.g. work/after)")
    q.add_argument("--config", default="config/lab.yaml")
    q.add_argument("--images-dir", default="", help="Optional local JPEG dir for X_DARK_IMAGE_RISK")
    q.add_argument("--dark-luma", default=35.0, type=float)
    q.add_argument("--out", required=True)
    q.set_defaults(func=cmd_qc_extra)

    f = sub.add_parser("full-audit", help="Run both compare-r2 and qc-extra into one unified adjudication dashboard")
    f.add_argument("--r1", required=True)
    f.add_argument("--r2", required=True)
    f.add_argument("--config", default="config/lab.yaml")
    f.add_argument("--images-dir", default="")
    f.add_argument("--dark-luma", default=35.0, type=float)
    f.add_argument("--out", required=True)
    f.add_argument("--all-images", action="store_true")
    f.set_defaults(func=cmd_full_audit)

    m = sub.add_parser("merge-xml", help="Merge multiple CVAT 1.1 XML slices into one clean manifest-ordered XML")
    m.add_argument("--inputs", nargs="+", required=True)
    m.add_argument("--out", required=True)
    m.add_argument("--manifest", default="")
    m.add_argument("--pose-only", action="store_true")
    m.add_argument("--keep-meta", action="store_true")
    m.set_defaults(func=cmd_merge_xml)
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
