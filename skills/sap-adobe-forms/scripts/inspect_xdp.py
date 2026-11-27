#!/usr/bin/env python3
"""Inspect an existing SAP .xdp template (and optional .xsd) into a compact JSON/tree summary."""

from __future__ import annotations

import argparse
import json
import pathlib
import xml.etree.ElementTree as ET


def local_name(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def child_by_name(node: ET.Element, name: str) -> ET.Element | None:
    return next((c for c in node if local_name(c.tag) == name), None)


def summarize_node(node: ET.Element, path_prefix: str = "") -> dict | None:
    tag = local_name(node.tag)
    if tag not in {"subform", "field", "pageArea"}:
        return None
    name = node.attrib.get("name", f"<{tag}>")
    cur_path = f"{path_prefix}.{name}" if path_prefix else name

    if tag == "field":
        ui = child_by_name(node, "ui")
        ui_type = local_name(next(iter(ui)).tag) if ui is not None and len(ui) else "unknown"
        bind = child_by_name(node, "bind")
        bind_match = bind.attrib.get("match", "implicit") if bind is not None else "implicit"
        bind_ref = bind.attrib.get("ref", "") if bind is not None else ""
        fmt = child_by_name(node, "format")
        pic = child_by_name(fmt, "picture") if fmt is not None else None
        info: dict = {
            "kind": "field",
            "name": name,
            "ui": ui_type,
            "bind": bind_ref if bind_match == "dataRef" else bind_match,
        }
        if pic is not None and (pic.text or "").strip():
            info["picture"] = (pic.text or "").strip()
        for dim in ("x", "y", "w", "h", "minH"):
            if dim in node.attrib:
                info[dim] = node.attrib[dim]
        return info

    if tag == "pageArea":
        medium = child_by_name(node, "medium")
        ca = child_by_name(node, "contentArea")
        children = [
            s for c in node if (s := summarize_node(c, cur_path)) is not None
        ]
        return {
            "kind": "pageArea",
            "name": name,
            "medium": dict(medium.attrib) if medium is not None else {},
            "contentArea": dict(ca.attrib) if ca is not None else {},
            "children": children,
        }

    # subform
    occur = child_by_name(node, "occur")
    bind = child_by_name(node, "bind")
    sf_info: dict = {
        "kind": "subform",
        "name": name,
        "layout": node.attrib.get("layout", "positioned"),
    }
    if "columnWidths" in node.attrib:
        sf_info["columnWidths"] = node.attrib["columnWidths"]
    for dim in ("x", "y", "w", "h"):
        if dim in node.attrib:
            sf_info[dim] = node.attrib[dim]
    if occur is not None:
        sf_info["occur"] = dict(occur.attrib)
    if bind is not None and bind.attrib.get("match") == "dataRef":
        sf_info["bind"] = bind.attrib.get("ref", "")
    sf_info["children"] = [
        s for c in node if (s := summarize_node(c, cur_path)) is not None
    ]
    return sf_info


def extract_xsd_paths(xsd_path: pathlib.Path) -> list[dict[str, str]]:
    root = ET.fromstring(xsd_path.read_text(encoding="utf-8"))
    results: list[dict[str, str]] = []

    def walk_xsd(elem: ET.Element, prefix: str) -> None:
        if local_name(elem.tag) == "element":
            ename = elem.attrib.get("name", "")
            etype = elem.attrib.get("type", "complex")
            max_occ = elem.attrib.get("maxOccurs", "1")
            suffix = "[*]" if max_occ == "unbounded" else ""
            next_prefix = f"{prefix}.{ename}{suffix}" if prefix else f"$.{ename}{suffix}"
            results.append({"path": next_prefix, "type": etype})
            for ch in elem:
                walk_xsd(ch, next_prefix)
        else:
            for ch in elem:
                walk_xsd(ch, prefix)

    walk_xsd(root, "")
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspect an existing .xdp file and optional .xsd schema.")
    parser.add_argument("xdp", help="Path to .xdp file")
    parser.add_argument("--xsd", help="Optional path to .xsd schema file")
    parser.add_argument("--output", help="Optional path to save JSON summary")
    args = parser.parse_args()

    xdp_path = pathlib.Path(args.xdp)
    root = ET.fromstring(xdp_path.read_text(encoding="utf-8"))
    template = child_by_name(root, "template")
    if template is None:
        raise SystemExit("No <template> element found in XDP.")
    root_sf = child_by_name(template, "subform")
    if root_sf is None:
        raise SystemExit("No root <subform> found in <template>.")

    page_set = child_by_name(root_sf, "pageSet")
    master_pages = (
        [s for c in page_set if (s := summarize_node(c)) is not None]
        if page_set is not None
        else []
    )
    body_tree = summarize_node(root_sf)

    summary: dict = {
        "file": xdp_path.name,
        "locale": root_sf.attrib.get("locale", ""),
        "masterPages": master_pages,
        "templateTree": body_tree,
    }
    if args.xsd:
        summary["xsdPaths"] = extract_xsd_paths(pathlib.Path(args.xsd))

    out_json = json.dumps(summary, ensure_ascii=False, indent=2)
    if args.output:
        out_file = pathlib.Path(args.output)
        out_file.parent.mkdir(parents=True, exist_ok=True)
        out_file.write_text(out_json, encoding="utf-8")
        print(f"Saved inspection JSON: {out_file}")
    else:
        print(out_json)


if __name__ == "__main__":
    main()
