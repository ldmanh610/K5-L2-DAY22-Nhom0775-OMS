"""Safe CVAT for images 1.1 XML merger for multi-annotator job slices.

Validates against ``qc/pack_manifest.jsonl`` (or ``work/images.jsonl``), detects duplicate
or unexpected image names, sorts images in exact manifest order, and optionally strips
CVAT ``<meta>`` PII blocks.
"""

from __future__ import annotations

from pathlib import Path
from xml.etree import ElementTree as ET

from defusedxml import ElementTree as SafeET

from oms_lab.normalize import load_manifest_by_name


def merge_cvat_xmls(
    input_xmls: list[Path],
    output_xml: Path,
    *,
    manifest_path: Path | None = None,
    pose_only: bool = False,
    strip_meta: bool = True,
) -> dict[str, int | list[str]]:
    """Merge multiple CVAT 1.1 XML files into a single clean XML ordered by manifest."""
    if not input_xmls:
        raise ValueError("At least one input XML is required")

    manifest = load_manifest_by_name(manifest_path) if manifest_path else {}
    if manifest and pose_only:
        manifest = {k: v for k, v in manifest.items() if v.get("pose_required") is True}

    images_by_name: dict[str, ET.Element] = {}
    meta_node: ET.Element | None = None

    for path in input_xmls:
        root = SafeET.fromstring(path.read_bytes())
        if root.tag != "annotations":
            raise ValueError(f"{path}: expected root <annotations>, got <{root.tag}>")
        if meta_node is None and not strip_meta:
            found_meta = root.find("meta")
            if found_meta is not None:
                meta_node = found_meta
        for img_el in root.findall("image"):
            name = (img_el.attrib.get("name") or "").strip()
            if not name:
                raise ValueError(f"{path}: <image> missing name attribute")
            if manifest and name not in manifest:
                raise ValueError(f"{path}: unexpected image {name!r} not in manifest")
            if name in images_by_name:
                # Allow merging only if one of the two duplicates is completely empty
                existing_children = len(list(images_by_name[name]))
                new_children = len(list(img_el))
                if existing_children == 0 and new_children > 0:
                    images_by_name[name] = img_el
                elif new_children == 0:
                    continue
                else:
                    raise ValueError(f"Duplicate non-empty annotations for image {name!r} in {path}")
            else:
                images_by_name[name] = img_el

    if manifest:
        missing = sorted(set(manifest) - set(images_by_name))
        if missing:
            raise ValueError(f"Missing expected manifest images: {missing}")
        ordered_names = list(manifest.keys())
    else:
        ordered_names = sorted(images_by_name.keys())

    out_root = ET.Element("annotations")
    ver = ET.SubElement(out_root, "version")
    ver.text = "1.1"
    if meta_node is not None and not strip_meta:
        out_root.append(meta_node)

    total_boxes = 0
    total_skeletons = 0
    for idx, name in enumerate(ordered_names):
        el = images_by_name[name]
        el.attrib["id"] = str(idx)
        total_boxes += len(el.findall("box"))
        total_skeletons += len(el.findall("skeleton"))
        out_root.append(el)

    ET.indent(out_root, space="  ")
    output_xml.parent.mkdir(parents=True, exist_ok=True)
    xml_bytes = ET.tostring(out_root, encoding="utf-8", xml_declaration=True)
    output_xml.write_bytes(xml_bytes)

    return {
        "n_inputs": len(input_xmls),
        "n_images": len(ordered_names),
        "n_boxes": total_boxes,
        "n_skeletons": total_skeletons,
        "images": ordered_names,
    }
