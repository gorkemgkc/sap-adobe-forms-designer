#!/usr/bin/env python3
"""Render an Adobe LiveCycle Designer (.xdp) file into a 1:1 millimeter-accurate HTML preview."""

from __future__ import annotations

import argparse
import html
import pathlib
import re
import xml.etree.ElementTree as ET

UNIT_TO_MM = {
    "mm": 1.0,
    "cm": 10.0,
    "in": 25.4,
    "pt": 25.4 / 72.0,
    "px": 25.4 / 96.0,
}
DIM_RE = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*(mm|cm|in|pt|px)?\s*$", re.IGNORECASE)


def local_name(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def child_by_name(node: ET.Element, name: str) -> ET.Element | None:
    return next((c for c in node if local_name(c.tag) == name), None)


def parse_mm(val: str | None, default: float = 0.0) -> float:
    if not val:
        return default
    m = DIM_RE.match(val)
    if not m:
        return default
    return float(m.group(1)) * UNIT_TO_MM[(m.group(2) or "pt").lower()]


def parse_rgb(color_elem: ET.Element | None, default: str = "transparent") -> str:
    if color_elem is None:
        return default
    raw = color_elem.attrib.get("value", "").strip()
    if not raw:
        return default
    parts = [p.strip() for p in raw.split(",")]
    if len(parts) == 3:
        return f"rgb({parts[0]}, {parts[1]}, {parts[2]})"
    return default


def extract_border_css(node: ET.Element) -> str:
    border = child_by_name(node, "border")
    if border is None:
        return ""
    css: list[str] = []
    fill = child_by_name(border, "fill")
    if fill is not None:
        bg = parse_rgb(child_by_name(fill, "color"))
        if bg != "transparent":
            css.append(f"background-color: {bg};")
    edges = [c for c in border if local_name(c.tag) == "edge"]
    stroke_map = {"dotted": "dotted", "dashed": "dashed", "dashdot": "dashed"}
    if len(edges) == 1:
        edge = edges[0]
        if edge.attrib.get("presence") != "hidden":
            thick = parse_mm(edge.attrib.get("thickness"), 0.2)
            style = stroke_map.get(edge.attrib.get("stroke", "solid"), "solid")
            col = parse_rgb(child_by_name(edge, "color"), "#000000")
            css.append(f"border: {thick:.2f}mm {style} {col};")
    elif len(edges) == 4:
        sides = ("top", "right", "bottom", "left")
        for side, edge in zip(sides, edges):
            if edge.attrib.get("presence") == "hidden":
                continue
            thick = parse_mm(edge.attrib.get("thickness"), 0.2)
            style = stroke_map.get(edge.attrib.get("stroke", "solid"), "solid")
            col = parse_rgb(child_by_name(edge, "color"), "#000000")
            css.append(f"border-{side}: {thick:.2f}mm {style} {col};")
    return " ".join(css)


def extract_font_para_css(node: ET.Element) -> tuple[str, str]:
    css: list[str] = []
    font = child_by_name(node, "font")
    if font is not None:
        tf = font.attrib.get("typeface", "Arial")
        size = font.attrib.get("size", "9pt")
        weight = font.attrib.get("weight", "normal")
        posture = font.attrib.get("posture", "normal")
        css.append(f"font-family: '{html.escape(tf)}', Arial, sans-serif;")
        css.append(f"font-size: {html.escape(size)};")
        if weight == "bold":
            css.append("font-weight: 700;")
        if posture == "italic":
            css.append("font-style: italic;")
        fill = child_by_name(font, "fill")
        if fill is not None:
            col = parse_rgb(child_by_name(fill, "color"), "#000000")
            css.append(f"color: {col};")
    para = child_by_name(node, "para")
    h_align = "left"
    v_align = "top"
    if para is not None:
        h_align = para.attrib.get("hAlign", "left")
        v_align = para.attrib.get("vAlign", "top")
        css.append(f"text-align: {html.escape(h_align)};")
    return " ".join(css), v_align


def extract_padding_css(node: ET.Element) -> str:
    margin = child_by_name(node, "margin")
    if margin is None:
        return ""
    parts: list[str] = []
    for attr, side in (
        ("topInset", "padding-top"),
        ("rightInset", "padding-right"),
        ("bottomInset", "padding-bottom"),
        ("leftInset", "padding-left"),
    ):
        if attr in margin.attrib:
            parts.append(f"{side}: {parse_mm(margin.attrib[attr]):.2f}mm;")
    return " ".join(parts)


def resolve_ref(data_node: ET.Element | None, ref: str) -> list[ET.Element]:
    if data_node is None or not ref:
        return []
    cleaned = ref.strip()
    if cleaned.startswith("$."):
        cleaned = cleaned[2:]
    elif cleaned == "$":
        return [data_node]
    segments = [s for s in cleaned.split(".") if s]
    current = [data_node]
    for seg in segments:
        is_wildcard = seg.endswith("[*]")
        tag_name = seg[:-3] if is_wildcard else re.sub(r"\[\d+\]$", "", seg)
        next_nodes: list[ET.Element] = []
        for cur in current:
            if local_name(cur.tag) == tag_name:
                next_nodes.append(cur)
                continue
            matches = [c for c in cur if local_name(c.tag) == tag_name]
            if is_wildcard:
                next_nodes.extend(matches)
            elif matches:
                next_nodes.append(matches[0])
        current = next_nodes
        if not current:
            break
    return current


def format_picture_value(raw: str, node: ET.Element, locale: str) -> str:
    fmt = child_by_name(node, "format")
    pic = child_by_name(fmt, "picture") if fmt is not None else None
    pic_txt = (pic.text or "").strip() if pic is not None else ""
    if not raw:
        return ""
    if pic_txt.startswith("date{") and re.match(r"^\d{4}-\d{2}-\d{2}$", raw.strip()):
        y, m, d = raw.strip().split("-")
        if "DD.MM.YYYY" in pic_txt:
            return f"{d}.{m}.{y}"
    if pic_txt.startswith("num{"):
        try:
            val = float(raw.strip())
            decimals = 2 if ".99" in pic_txt else (0 if "." not in pic_txt else 2)
            formatted = f"{val:,.{decimals}f}"
            if locale.startswith("tr"):
                formatted = formatted.replace(",", "_").replace(".", ",").replace("_", ".")
            return formatted
        except ValueError:
            return raw
    return raw


def render_leaf(
    node: ET.Element,
    data_ctx: ET.Element | None,
    locale: str,
    positioned: bool,
    show_field_names: bool,
) -> str:
    tag = local_name(node.tag)
    name = node.attrib.get("name", tag)
    font_css, v_align = extract_font_para_css(node)
    border_css = extract_border_css(node)
    pad_css = extract_padding_css(node)

    pos_css = ""
    if positioned:
        x = parse_mm(node.attrib.get("x"), 0.0)
        y = parse_mm(node.attrib.get("y"), 0.0)
        w = parse_mm(node.attrib.get("w"), 20.0)
        h = parse_mm(node.attrib.get("h"), 6.0)
        pos_css = f"position: absolute; left: {x:.2f}mm; top: {y:.2f}mm; width: {w:.2f}mm; height: {h:.2f}mm;"
    elif "minH" in node.attrib or "h" in node.attrib:
        mh = parse_mm(node.attrib.get("minH") or node.attrib.get("h"), 6.0)
        pos_css = f"min-height: {mh:.2f}mm;"

    align_items = {"middle": "center", "bottom": "flex-end"}.get(v_align, "flex-start")
    val_el = child_by_name(node, "value")

    if val_el is not None:
        line_el = child_by_name(val_el, "line")
        if line_el is not None:
            edge = child_by_name(line_el, "edge")
            thick = parse_mm(edge.attrib.get("thickness") if edge is not None else None, 0.25)
            col = parse_rgb(child_by_name(edge, "color") if edge is not None else None, "#333333")
            return f'<div data-xfa="{html.escape(name)}" style="{pos_css} border-top: {thick:.2f}mm solid {col};"></div>'
        rect_el = child_by_name(val_el, "rectangle")
        if rect_el is not None:
            edge = child_by_name(rect_el, "edge")
            fill = child_by_name(rect_el, "fill")
            thick = parse_mm(edge.attrib.get("thickness") if edge is not None else None, 0.2)
            col = parse_rgb(child_by_name(edge, "color") if edge is not None else None, "#333333")
            bg = parse_rgb(child_by_name(fill, "color") if fill is not None else None, "transparent")
            return f'<div data-xfa="{html.escape(name)}" style="{pos_css} border: {thick:.2f}mm solid {col}; background: {bg};"></div>'
        img_el = child_by_name(val_el, "image")
        if img_el is not None and (img_el.text or "").strip():
            mime = img_el.attrib.get("contentType", "image/png")
            b64 = "".join((img_el.text or "").split())
            return f'<img data-xfa="{html.escape(name)}" src="data:{html.escape(mime)};base64,{b64}" style="{pos_css} object-fit: contain;"/>'

    ui_el = child_by_name(node, "ui")
    barcode_el = child_by_name(ui_el, "barcode") if ui_el is not None else None
    if barcode_el is not None:
        btype = barcode_el.attrib.get("type", "QRCode")
        return (
            f'<div data-xfa="{html.escape(name)}" style="{pos_css} border: 0.25mm dashed #222; '
            f'display: flex; align-items: center; justify-content: center; background: repeating-linear-gradient(90deg,#111 0,#111 1px,#fff 1px,#fff 3px); color:#000;">'
            f'<span style="background:#fff; padding:0.5mm 1.5mm; font: bold 7pt monospace;">[{html.escape(btype)}]</span></div>'
        )

    text_val = ""
    if tag == "draw" and val_el is not None:
        txt_node = child_by_name(val_el, "text")
        ex_node = child_by_name(val_el, "exData")
        if txt_node is not None and txt_node.text:
            text_val = txt_node.text
        elif ex_node is not None:
            text_val = "".join(ex_node.itertext())
    elif tag == "field":
        if show_field_names:
            text_val = f"[{name}]"
        else:
            all_scripts = " ".join(
                (el.text or "") for el in node.iter() if local_name(el.tag) == "script"
            )
            if "xfa.layout.page(" in all_scripts or "xfa.layout.pageCount(" in all_scripts:
                text_val = "1"
            else:
                bind_el = child_by_name(node, "bind")
                if bind_el is not None and bind_el.attrib.get("match") == "dataRef":
                    matched = resolve_ref(data_ctx, bind_el.attrib.get("ref", ""))
                    if matched and matched[0].text:
                        text_val = format_picture_value(matched[0].text, node, locale)
                if not text_val and val_el is not None:
                    for sub in val_el:
                        if sub.text:
                            text_val = format_picture_value(sub.text, node, locale)
                            break
                has_explicit_none = bind_el is not None and bind_el.attrib.get("match") == "none"
                if not text_val and not (has_explicit_none and val_el is not None):
                    text_val = f"[{name}]"

    justify = "flex-start"
    if "text-align: right" in font_css:
        justify = "flex-end"
    elif "text-align: center" in font_css:
        justify = "center"

    safe_html = html.escape(text_val).replace("\n", "<br/>")
    return (
        f'<div data-xfa="{html.escape(name)}" style="{pos_css} {border_css} {pad_css} {font_css} '
        f'display: flex; align-items: {align_items}; justify-content: {justify}; box-sizing: border-box; overflow: hidden;">'
        f'<span style="width: 100%;">{safe_html}</span></div>'
    )


def render_subform(
    node: ET.Element,
    data_ctx: ET.Element | None,
    locale: str,
    parent_positioned: bool,
    show_field_names: bool,
) -> str:
    name = node.attrib.get("name", "subform")
    layout = node.attrib.get("layout", "position")
    is_pos_layout = layout in {"position", "positioned"}
    border_css = extract_border_css(node)

    margin = child_by_name(node, "margin")
    margin_css = ""
    if margin is not None and not parent_positioned:
        for attr, prop in (("topInset", "margin-top"), ("bottomInset", "margin-bottom")):
            if attr in margin.attrib:
                margin_css += f"{prop}: {parse_mm(margin.attrib[attr]):.2f}mm; "

    pos_css = ""
    if parent_positioned:
        x = parse_mm(node.attrib.get("x"), 0.0)
        y = parse_mm(node.attrib.get("y"), 0.0)
        w = parse_mm(node.attrib.get("w"), 100.0)
        h = parse_mm(node.attrib.get("h"), 20.0)
        pos_css = f"position: absolute; left: {x:.2f}mm; top: {y:.2f}mm; width: {w:.2f}mm; height: {h:.2f}mm;"
    else:
        w_attr = node.attrib.get("w")
        h_attr = node.attrib.get("h")
        if w_attr:
            pos_css += f"width: {parse_mm(w_attr):.2f}mm; "
        if h_attr and is_pos_layout:
            pos_css += f"height: {parse_mm(h_attr):.2f}mm; "

    if layout == "table":
        cols = [parse_mm(tok, 20.0) for tok in node.attrib.get("columnWidths", "").split()]
        total_w = sum(cols) if cols else 190.0
        colgroup = "".join(f'<col style="width: {c:.2f}mm;"/>' for c in cols)
        rows_html: list[str] = []
        for row in node:
            if local_name(row.tag) != "subform" or row.attrib.get("layout") != "row":
                continue
            bind_el = child_by_name(row, "bind")
            occur_el = child_by_name(row, "occur")
            is_repeat = occur_el is not None and occur_el.attrib.get("max") == "-1"
            row_contexts: list[ET.Element | None] = [data_ctx]
            if bind_el is not None and bind_el.attrib.get("match") == "dataRef":
                matched = resolve_ref(data_ctx, bind_el.attrib.get("ref", ""))
                if matched:
                    row_contexts = matched if is_repeat else [matched[0]]

            for rctx in row_contexts:
                cells_html: list[str] = []
                for cell in row:
                    ctag = local_name(cell.tag)
                    if ctag not in {"draw", "field", "subform"}:
                        continue
                    span = int(cell.attrib.get("colSpan", "1"))
                    if span == -1 and cols:
                        span = len(cols)
                    span_attr = f' colspan="{span}"' if span > 1 else ""
                    inner = (
                        render_subform(cell, rctx, locale, False, show_field_names)
                        if ctag == "subform"
                        else render_leaf(cell, rctx, locale, False, show_field_names)
                    )
                    cells_html.append(f'<td{span_attr} style="padding:0; vertical-align:middle;">{inner}</td>')
                rows_html.append(f"<tr>{''.join(cells_html)}</tr>")
        return (
            f'<table data-xfa="{html.escape(name)}" style="width: {total_w:.2f}mm; border-collapse: collapse; '
            f'table-layout: fixed; {margin_css}">'
            f"<colgroup>{colgroup}</colgroup><tbody>{''.join(rows_html)}</tbody></table>"
        )

    inner_parts: list[str] = []
    child_positioned = is_pos_layout
    for ch in node:
        ctag = local_name(ch.tag)
        if ctag == "subform":
            inner_parts.append(render_subform(ch, data_ctx, locale, child_positioned, show_field_names))
        elif ctag in {"draw", "field"}:
            inner_parts.append(render_leaf(ch, data_ctx, locale, child_positioned, show_field_names))

    pos_prop = "absolute" if parent_positioned else "relative"
    flow_css = f"position: {pos_prop};"
    if layout == "tb":
        flow_css = f"position: {pos_prop}; display: flex; flex-direction: column;"
    elif layout == "lr-tb":
        flow_css = f"position: {pos_prop}; display: flex; flex-wrap: wrap;"

    return (
        f'<div class="xfa-subform" data-xfa="{html.escape(name)}" '
        f'style="{pos_css} {flow_css} {border_css} {margin_css} box-sizing: border-box;">'
        f"{''.join(inner_parts)}</div>"
    )


def render_xdp_to_html(
    xdp_path: pathlib.Path,
    xml_data_path: pathlib.Path | None,
    show_guides: bool,
    show_field_names: bool,
) -> str:
    root = ET.fromstring(xdp_path.read_text(encoding="utf-8"))
    template = child_by_name(root, "template")
    if template is None:
        raise ValueError("Missing <template> in XDP.")
    root_sf = child_by_name(template, "subform")
    if root_sf is None:
        raise ValueError("Missing root <subform> in <template>.")

    locale = root_sf.attrib.get("locale", "tr_TR")

    data_root: ET.Element | None = None
    if xml_data_path:
        data_root = ET.fromstring(xml_data_path.read_text(encoding="utf-8"))
    else:
        datasets = child_by_name(root, "datasets")
        xfa_data = child_by_name(datasets, "data") if datasets is not None else None
        if xfa_data is not None and len(xfa_data) > 0:
            data_root = xfa_data[0]

    page_set = child_by_name(root_sf, "pageSet")
    pa = child_by_name(page_set, "pageArea") if page_set is not None else None
    page_w, page_h = 210.0, 297.0
    cx, cy, cw, ch = 10.0, 36.0, 190.0, 245.0
    master_html: list[str] = []

    if pa is not None:
        medium = child_by_name(pa, "medium")
        if medium is not None:
            s_mm = parse_mm(medium.attrib.get("short"), 210.0)
            l_mm = parse_mm(medium.attrib.get("long"), 297.0)
            orient = medium.attrib.get("orientation", "portrait").lower()
            page_w, page_h = (l_mm, s_mm) if orient == "landscape" else (s_mm, l_mm)
        ca = child_by_name(pa, "contentArea")
        if ca is not None:
            cx = parse_mm(ca.attrib.get("x"), 10.0)
            cy = parse_mm(ca.attrib.get("y"), 36.0)
            cw = parse_mm(ca.attrib.get("w"), 190.0)
            ch = parse_mm(ca.attrib.get("h"), 245.0)
        for item in pa:
            itag = local_name(item.tag)
            if itag == "subform":
                master_html.append(render_subform(item, data_root, locale, True, show_field_names))
            elif itag in {"draw", "field"}:
                master_html.append(render_leaf(item, data_root, locale, True, show_field_names))

    body_html = "".join(
        render_subform(sf, data_root, locale, False, show_field_names)
        for sf in root_sf
        if local_name(sf.tag) == "subform"
    )

    guide_css = (
        ".content-area { outline: 0.3mm dashed rgba(0,110,255,0.45); } "
        ".xfa-subform { outline: 0.15mm dotted rgba(220,60,0,0.25); }"
        if show_guides
        else ""
    )

    return f"""<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="UTF-8"/>
  <title>XDP Preview - {html.escape(xdp_path.name)}</title>
  <style>
    @page {{ size: {page_w:g}mm {page_h:g}mm; margin: 0; }}
    html, body {{ margin: 0; padding: 8mm; background: #dfe3e8; font-family: Arial, sans-serif; }}
    .xdp-page {{
      position: relative;
      width: {page_w:g}mm;
      min-height: {page_h:g}mm;
      margin: 0 auto;
      background: #ffffff;
      box-shadow: 0 2mm 8mm rgba(0,0,0,0.18);
      box-sizing: border-box;
      overflow: hidden;
    }}
    .content-area {{
      position: absolute;
      left: {cx:.2f}mm;
      top: {cy:.2f}mm;
      width: {cw:.2f}mm;
      min-height: {ch:.2f}mm;
      box-sizing: border-box;
    }}
    {guide_css}
  </style>
</head>
<body>
  <div class="xdp-page" id="xdp-page">
    {''.join(master_html)}
    <div class="content-area">
      {body_html}
    </div>
  </div>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Render an .xdp file into a 1:1 mm HTML preview.")
    parser.add_argument("xdp", help="Input .xdp file path")
    parser.add_argument("--output", required=True, help="Output .html preview path")
    parser.add_argument("--xml-data", help="Optional external XML dataset file")
    parser.add_argument("--show-guides", action="store_true", help="Draw dashed contentArea/subform alignment guides")
    parser.add_argument("--show-field-names", action="store_true", help="Render [FieldName] inside unbound/empty fields")
    args = parser.parse_args()

    xdp_path = pathlib.Path(args.xdp)
    xml_path = pathlib.Path(args.xml_data) if args.xml_data else None
    out_path = pathlib.Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    html_doc = render_xdp_to_html(xdp_path, xml_path, args.show_guides, args.show_field_names)
    out_path.write_text(html_doc, encoding="utf-8")
    print(f"Rendered HTML preview: {out_path}")


if __name__ == "__main__":
    main()
