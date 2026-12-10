#!/usr/bin/env python3
"""Validate an Adobe LiveCycle Designer (.xdp) file for XFA 3.3 geometry, table, default-value, pattern, and font rules."""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
import xml.etree.ElementTree as ET

ADS_SAFE_FONTS = {
    "arial",
    "myriad pro",
    "courier new",
    "times new roman",
    "helvetica",
    "courier",
    "times",
    "dejavu sans",
    "liberation sans",
}

UNIT_TO_MM = {
    "mm": 1.0,
    "cm": 10.0,
    "in": 25.4,
    "pt": 25.4 / 72.0,
    "px": 25.4 / 96.0,
}

DIM_RE = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*(mm|cm|in|pt|px)?\s*$", re.IGNORECASE)
DATE_NAME_RE = re.compile(r"(date|tarih|termin|gecerlilik)", re.IGNORECASE)
TIME_NAME_RE = re.compile(r"(time|saat)", re.IGNORECASE)

VALID_SUBFORM_LAYOUTS = {"position", "tb", "lr-tb", "rl-tb", "table", "row", "rl-row"}
VALID_HALIGN = {"left", "center", "right", "justify", "justifyAll", "radix"}
VALID_VALIGN = {"top", "middle", "bottom"}
VALID_PRESENCE = {"visible", "invisible", "hidden", "inactive"}
VALID_ACCESS = {"open", "readOnly", "protected", "nonInteractive"}
VALID_STROKE = {"solid", "dashed", "dotted", "dashDot", "dashDotDot", "lowered", "raised", "etched", "embossed"}
VALID_KEEP_INTACT = {"none", "contentArea", "pageArea"}

# XFA SOM properties exposed on `this` inside Adobe XFA's implicit `with (this)` JavaScript scope.
# Declaring `var h = 41.4` mutates `this.h` with a unitless float and throws a runtime exception on SAP ADS!
XFA_JS_RESERVED_PROPS = {
    "h", "w", "x", "y", "minH", "minW", "maxH", "maxW",
    "name", "index", "presence", "layout", "access", "relevant",
    "rawValue", "formattedValue", "parent", "nodes", "all",
    "className", "oneOfChild", "dataNode", "record", "colSpan",
}
JS_VAR_DECL_RE = re.compile(r"\bvar\s+([A-Za-z_$][A-Za-z0-9_$]*)")


def local_name(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def child_by_name(node: ET.Element, name: str) -> ET.Element | None:
    return next((c for c in node if local_name(c.tag) == name), None)


def parse_mm(val: str | None, default: float | None = None) -> float | None:
    if val is None or val == "":
        return default
    m = DIM_RE.match(val)
    if not m:
        return None
    num = float(m.group(1))
    unit = (m.group(2) or "pt").lower()
    return num * UNIT_TO_MM[unit]


def is_background_shape(elem: ET.Element) -> bool:
    if local_name(elem.tag) != "draw":
        return False
    val = child_by_name(elem, "value")
    if val is None:
        return False
    return any(local_name(c.tag) in {"rectangle", "line", "arc"} for c in val)


def rects_overlap(a: tuple[float, float, float, float], b: tuple[float, float, float, float], tol: float = 0.25) -> bool:
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    if aw <= 0.6 or ah <= 0.6 or bw <= 0.6 or bh <= 0.6:
        return False
    return (
        ax + tol < bx + bw
        and ax + aw - tol > bx
        and ay + tol < by + bh
        and ay + ah - tol > by
    )


def validate_xdp(xdp_path: pathlib.Path, allow_defaults: bool = False) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []

    def add(severity: str, code: str, message: str, element: str = "") -> None:
        findings.append(
            {"severity": severity, "code": code, "element": element, "message": message}
        )

    try:
        text = xdp_path.read_bytes().decode("utf-8")
    except UnicodeDecodeError as exc:
        add("error", "ENCODING_UTF8", f"File is not valid UTF-8: {exc}")
        return findings

    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        add("error", "XML_PARSE", f"Malformed XML: {exc}")
        return findings

    if local_name(root.tag) != "xdp":
        add("error", "ROOT_TAG", f"Root element must be <xdp:xdp>, got <{root.tag}>.")

    template = child_by_name(root, "template")
    if template is None:
        add("error", "MISSING_TEMPLATE", "Missing <template> packet inside <xdp:xdp>.")
        return findings

    if "xfa.org/schema/xfa-template/" not in template.tag:
        add("warning", "TEMPLATE_NS", f"Unexpected <template> namespace: {template.tag}")

    root_subform = child_by_name(template, "subform")
    if root_subform is None:
        add("error", "MISSING_ROOT_SUBFORM", "<template> contains no root <subform>.")
        return findings

    # 1. Master page & contentArea checks
    page_set = child_by_name(root_subform, "pageSet")
    content_w_mm = 190.0
    if page_set is None:
        add("error", "MISSING_PAGESET", "Root subform is missing <pageSet>.")
    else:
        page_areas = [c for c in page_set if local_name(c.tag) == "pageArea"]
        if not page_areas:
            add("error", "MISSING_PAGEAREA", "<pageSet> contains no <pageArea>.")
        for pa in page_areas:
            pa_name = pa.attrib.get("name", "MasterPage")
            medium = child_by_name(pa, "medium")
            page_w, page_h = 210.0, 297.0
            if medium is not None:
                short_mm = parse_mm(medium.attrib.get("short"), 210.0) or 210.0
                long_mm = parse_mm(medium.attrib.get("long"), 297.0) or 297.0
                orient = medium.attrib.get("orientation", "portrait").lower()
                page_w, page_h = (long_mm, short_mm) if orient == "landscape" else (short_mm, long_mm)
            else:
                add("warning", "MISSING_MEDIUM", f"<pageArea name='{pa_name}'> has no <medium>.", pa_name)

            ca = child_by_name(pa, "contentArea")
            if ca is None:
                add("error", "MISSING_CONTENTAREA", f"<pageArea name='{pa_name}'> has no <contentArea>.", pa_name)
                continue

            cx = parse_mm(ca.attrib.get("x"), 0.0) or 0.0
            cy = parse_mm(ca.attrib.get("y"), 0.0) or 0.0
            cw = parse_mm(ca.attrib.get("w"), 0.0) or 0.0
            ch = parse_mm(ca.attrib.get("h"), 0.0) or 0.0
            content_w_mm = cw if cw > 0 else content_w_mm

            if cx + cw > page_w + 0.2 or cy + ch > page_h + 0.2:
                add(
                    "error",
                    "CONTENTAREA_OVERFLOW",
                    f"contentArea ({cx:.1f}+{cw:.1f}mm, {cy:.1f}+{ch:.1f}mm) exceeds page ({page_w:.1f}x{page_h:.1f}mm).",
                    pa_name,
                )

            for child in pa:
                cname = local_name(child.tag)
                if cname not in {"subform", "draw", "field"}:
                    continue
                el_id = child.attrib.get("name", cname)
                if "watermark" in el_id.lower() or is_background_shape(child):
                    continue
                ex = parse_mm(child.attrib.get("x"), 0.0) or 0.0
                ey = parse_mm(child.attrib.get("y"), 0.0) or 0.0
                ew = parse_mm(child.attrib.get("w"), 0.0) or 0.0
                eh = parse_mm(child.attrib.get("h"), 0.0) or 0.0
                if rects_overlap((cx, cy, cw, ch), (ex, ey, ew, eh), tol=0.5):
                    add(
                        "warning",
                        "MASTER_CONTENT_COLLISION",
                        f"Master page element '{el_id}' (y={ey:.1f}..{ey+eh:.1f}mm) overlaps contentArea (y={cy:.1f}..{cy+ch:.1f}mm).",
                        el_id,
                    )

    # 2. Body page root layout check
    body_pages = [c for c in root_subform if local_name(c.tag) == "subform"]
    if not body_pages:
        add("error", "MISSING_BODY_SUBFORM", "Root subform has no body page <subform>.")

    for bp in body_pages:
        bp_name = bp.attrib.get("name", "BodyPage")
        bp_layout = bp.attrib.get("layout", "position")
        has_repeating = any(
            local_name(el.tag) == "occur" and el.attrib.get("max") == "-1"
            for el in bp.iter()
        )
        if has_repeating and bp_layout == "position":
            add(
                "error",
                "POSITION_BODY_WITH_REPEATING_ROWS",
                f"Body subform '{bp_name}' uses layout='position' with repeating items (max='-1'); use layout='tb'.",
                bp_name,
            )

    def has_visible_left_border(elem: ET.Element) -> bool:
        b = child_by_name(elem, "border")
        if b is None or b.attrib.get("presence") in {"hidden", "invisible"}:
            return False
        edges = [c for c in b if local_name(c.tag) == "edge"]
        if not edges:
            return False
        left_edge = edges[3] if len(edges) >= 4 else edges[0]
        return left_edge.attrib.get("presence", "visible") == "visible"

    used_fonts: set[str] = set()
    css_font_re = re.compile(r"font-family\s*:\s*([^;\"']+)", re.IGNORECASE)

    def walk(node: ET.Element, in_page_area: bool = False) -> None:
        tag = local_name(node.tag)
        name = node.attrib.get("name", tag)
        if tag == "pageArea":
            in_page_area = True
        style_attr = node.attrib.get("style", "")
        if style_attr:
            for fm in css_font_re.finditer(style_attr):
                fam = fm.group(1).split(",")[0].strip().strip("'\"")
                if fam:
                    used_fonts.add(fam)

        if "presence" in node.attrib and node.attrib["presence"] not in VALID_PRESENCE:
            add(
                "error",
                "INVALID_ENUM_PRESENCE",
                f"Invalid presence='{node.attrib['presence']}' on '{name}'; allowed: {sorted(VALID_PRESENCE)}.",
                name,
            )

        if tag == "para":
            if "hAlign" in node.attrib and node.attrib["hAlign"] not in VALID_HALIGN:
                add("error", "INVALID_ENUM_HALIGN", f"Invalid hAlign='{node.attrib['hAlign']}'.", name)
            if "vAlign" in node.attrib and node.attrib["vAlign"] not in VALID_VALIGN:
                add("error", "INVALID_ENUM_VALIGN", f"Invalid vAlign='{node.attrib['vAlign']}'.", name)

        if tag == "edge" and "stroke" in node.attrib and node.attrib["stroke"] not in VALID_STROKE:
            add("error", "INVALID_ENUM_STROKE", f"Invalid edge stroke='{node.attrib['stroke']}'.", name)

        if tag == "keep":
            for kattr in ("intact", "next", "previous"):
                if kattr in node.attrib and node.attrib[kattr] not in VALID_KEEP_INTACT:
                    add("error", "INVALID_ENUM_KEEP", f"Invalid keep {kattr}='{node.attrib[kattr]}'.", name)

        if tag == "event" and node.attrib.get("ref") == "$form":
            scr = child_by_name(node, "script")
            scr_txt = (scr.text or "") if scr is not None else ""
            if "layout.page" in scr_txt or "pageCount" in scr_txt:
                add(
                    "warning",
                    "FORM_READY_PAGE_LAYOUT_API",
                    "Event uses ref='$form' (form:ready) with xfa.layout.page/pageCount; use activity='ready' ref='$layout' so pagination is available on SAP ADS.",
                    name,
                )

        if tag == "script":
            scr_body = node.text or ""
            is_js = "javascript" in node.attrib.get("contentType", "").lower()
            if is_js and scr_body:
                collided = sorted({m.group(1) for m in JS_VAR_DECL_RE.finditer(scr_body) if m.group(1) in XFA_JS_RESERVED_PROPS})
                if collided:
                    add(
                        "error",
                        "XFA_JS_SCOPE_COLLISION",
                        f"JavaScript declares variable(s) {collided} colliding with XFA 'with (this)' node properties (e.g., 'var h' mutates 'this.h' and crashes on SAP ADS); prefix local variables (e.g., '_rp_rowH').",
                        name,
                    )
                root_sf_name = root_subform.attrib.get("name", "")
                if root_sf_name and root_sf_name != "Form" and re.search(r"""resolveNode\(\s*["']Form\.\.""", scr_body):
                    add(
                        "warning",
                        "HARDCODED_FORM_SOM_PATH",
                        f"Script resolves 'Form..' but root subform is '{root_sf_name}'; use '$record.HeaderNode.Field' instead.",
                        name,
                    )
            if "strictScoping" in text and scr_body:
                for fn_m in re.finditer(r"\bfunction\s+\w+\s*\([^)]*\)\s*\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}", scr_body):
                    fn_inner = fn_m.group(1)
                    if re.search(r"\b(?:xfa|\$record|\$form|\$layout|this)\b", fn_inner):
                        add(
                            "error",
                            "STRICT_SCOPING_FUNCTION_XFA_REF",
                            "Nested JS 'function' references XFA SOM scope (xfa/$record/$form/$layout/this) under <?acrobat JavaScript strictScoping?>, throwing ReferenceError on SAP ADS; use flat top-level ES3 statements.",
                            name,
                        )
                        break

        if tag == "image":
            img_txt = node.text or ""
            if len(img_txt) > 4096 and "\n" not in img_txt.strip():
                add(
                    "warning",
                    "UNCHUNKED_BASE64_IMAGE",
                    "Embedded <image> Base64 exceeds 4 KB on a single line; wrap at 76 chars/line to prevent LiveCycle XML Source lag.",
                    name,
                )

        if tag == "font":
            tf = node.attrib.get("typeface", "").strip()
            if tf:
                used_fonts.add(tf)
            if tf and tf.lower() not in ADS_SAFE_FONTS:
                add(
                    "warning",
                    "NON_ADS_SAFE_FONT",
                    f"Font '{tf}' may not exist on SAP ADS; prefer Arial, Myriad Pro, or Courier New.",
                    tf,
                )

        if tag == "field":
            if "access" in node.attrib and node.attrib["access"] not in VALID_ACCESS:
                add("error", "INVALID_ENUM_ACCESS", f"Invalid access='{node.attrib['access']}' on field '{name}'.", name)
            if any(local_name(c.tag) == "script" for c in node):
                add(
                    "error",
                    "BARE_FIELD_SCRIPT",
                    f"Field '{name}' has a direct <script> child; wrap it inside <event activity='...' ...> or <calculate>.",
                    name,
                )
            bind_el = child_by_name(node, "bind")
            has_script = any(
                local_name(c.tag) in {"script", "calculate", "event"} for c in node
            )
            if bind_el is None and not has_script:
                add(
                    "warning",
                    "FIELD_IMPLICIT_BIND",
                    f"Field '{name}' has no explicit <bind>; add <bind match='dataRef' ref='...'/> or <bind match='none'/>.",
                    name,
                )

            # Check non-empty default value inside <field><value>
            val_el = child_by_name(node, "value")
            if val_el is not None and not allow_defaults:
                for vchild in val_el:
                    vtxt = (vchild.text or "").strip()
                    if vtxt:
                        add(
                            "error",
                            "NON_EMPTY_DEFAULT_VALUE",
                            f"Field '{name}' has non-empty default value '{vtxt[:30]}'; empty <value> so missing SAP data never prints sample text.",
                            name,
                        )

            # Check UI type & picture patterns for Date, Time, and Numeric fields
            ui_el = child_by_name(node, "ui")
            ui_child = next(iter(ui_el), None) if ui_el is not None else None
            ui_type = local_name(ui_child.tag) if ui_child is not None else ""
            fmt_el = child_by_name(node, "format")
            pic_el = child_by_name(fmt_el, "picture") if fmt_el is not None else None
            pic_txt = (pic_el.text or "").strip() if pic_el is not None else ""
            bind_pic_el = child_by_name(bind_el, "picture") if bind_el is not None else None
            bind_pic_txt = (bind_pic_el.text or "").strip() if bind_pic_el is not None else ""

            if DATE_NAME_RE.search(name) and not TIME_NAME_RE.search(name):
                if ui_type != "dateTimeEdit":
                    add(
                        "warning",
                        "DATE_FIELD_UI_TYPE",
                        f"Date-named field '{name}' uses <{ui_type}/> instead of <dateTimeEdit/>.",
                        name,
                    )
                elif "date{" not in pic_txt:
                    add(
                        "warning",
                        "DATE_FIELD_MISSING_FORMAT_PICTURE",
                        f"Date field '{name}' is missing <format><picture>date{{DD.MM.YYYY}}</picture></format>.",
                        name,
                    )
                elif "date{" not in bind_pic_txt:
                    add(
                        "warning",
                        "DATE_FIELD_MISSING_DATA_PICTURE",
                        f"Date field '{name}' should include <picture>date{{YYYY-MM-DD}}</picture> inside <bind> for SAP DATS compatibility.",
                        name,
                    )

            if TIME_NAME_RE.search(name):
                if ui_type != "dateTimeEdit":
                    add(
                        "warning",
                        "TIME_FIELD_UI_TYPE",
                        f"Time-named field '{name}' uses <{ui_type}/> instead of <dateTimeEdit/>.",
                        name,
                    )
                elif "time{" not in pic_txt:
                    add(
                        "warning",
                        "TIME_FIELD_MISSING_PICTURE",
                        f"Time field '{name}' is missing <format><picture>time{{HH:MM:SS}}</picture></format>.",
                        name,
                    )

            dec_el = child_by_name(val_el, "decimal") if val_el is not None else None
            has_auto_frac = dec_el is not None and dec_el.attrib.get("fracDigits") == "-1"
            if "num{" in pic_txt and "#" in pic_txt:
                add(
                    "error",
                    "INVALID_NUMERIC_PICTURE",
                    f"Numeric field '{name}' uses invalid '#' in XFA picture '{pic_txt}'; omit <format><picture> on fracDigits='-1' quantities or use 'z'/'9' symbols.",
                    name,
                )
            elif ui_type == "numericEdit" and "num{" not in pic_txt and not has_auto_frac:
                add(
                    "warning",
                    "NUMERIC_MISSING_PICTURE",
                    f"Numeric field '{name}' has <numericEdit/> without <format><picture>num{{...}}</picture></format> (or <decimal fracDigits='-1'/>).",
                    name,
                )

            if not in_page_area:
                if "minW" in node.attrib:
                    add(
                        "warning",
                        "BORDERED_FIELD_EXPAND_WIDTH",
                        f"Field '{name}' sets minW (Expand to fit Width); keep fixed w/columnWidths and use minH (Expand to fit Height) instead.",
                        name,
                    )
                if has_visible_left_border(node):
                    if ui_type == "textEdit" and "h" in node.attrib and "minH" not in node.attrib:
                        add(
                            "warning",
                            "BORDERED_FIELD_FIXED_HEIGHT",
                            f"Bordered text field '{name}' uses fixed h='{node.attrib['h']}' instead of minH; use minH (Expand to fit Height, not Width) in a table/flowed row and multiLine='1' where needed.",
                            name,
                        )
                    para_el = child_by_name(node, "para")
                    h_align = para_el.attrib.get("hAlign", "left") if para_el is not None else "left"
                    fld_margin = child_by_name(node, "margin")
                    ui_margin = child_by_name(ui_child, "margin") if ui_child is not None else None
                    left_mm = (parse_mm(fld_margin.attrib.get("leftInset"), 0.0) if fld_margin is not None else 0.0) or 0.0
                    ui_left_mm = (parse_mm(ui_margin.attrib.get("leftInset"), 0.0) if ui_margin is not None else 0.0) or 0.0
                    if h_align == "left" and left_mm + ui_left_mm < 0.8:
                        add(
                            "warning",
                            "BORDERED_FIELD_TIGHT_LEFT_INSET",
                            f"Bordered field '{name}' has <0.8mm leftInset; add leftInset>='1.5mm' so text does not touch the cell border.",
                            name,
                        )

        if tag == "subform":
            raw_layout = node.attrib.get("layout")
            if raw_layout == "row" and name.lower() == "fillerrow":
                add(
                    "warning",
                    "FILLER_ROW_DOUBLE_BORDER_RISK",
                    "Separate <subform layout='row' name='FillerRow'> causes a ~1mm double horizontal line below the last item and cannot stretch Page 1..N-1 before page breaks; prefer an unbordered <field name='RowPad'> inside the item description cell.",
                    name,
                )
            if raw_layout is not None and raw_layout not in VALID_SUBFORM_LAYOUTS:
                hint = " Did you mean layout='position'?" if raw_layout == "positioned" else ""
                add(
                    "error",
                    "INVALID_ENUM_LAYOUT",
                    f"Subform '{name}' has invalid layout='{raw_layout}'. Allowed XFA values: {sorted(VALID_SUBFORM_LAYOUTS)}.{hint}",
                    name,
                )
            layout = raw_layout or "position"

            if layout == "position":
                pw = parse_mm(node.attrib.get("w"))
                ph = parse_mm(node.attrib.get("h"))
                placed: list[tuple[str, tuple[float, float, float, float]]] = []
                for ch in node:
                    ctag = local_name(ch.tag)
                    if ctag not in {"subform", "draw", "field"}:
                        continue
                    cname = ch.attrib.get("name", ctag)
                    cx = parse_mm(ch.attrib.get("x"), 0.0)
                    cy = parse_mm(ch.attrib.get("y"), 0.0)
                    cw = parse_mm(ch.attrib.get("w"))
                    ch_h = parse_mm(ch.attrib.get("h"))
                    if cx is None or cy is None or cw is None or ch_h is None:
                        add(
                            "warning",
                            "MISSING_COORDS_IN_POSITIONED",
                            f"Child '{cname}' inside positioned subform '{name}' should define explicit x, y, w, h in mm.",
                            cname,
                        )
                        continue
                    if pw is not None and cx + cw > pw + 0.3:
                        add(
                            "error",
                            "CHILD_OVERFLOW_X",
                            f"'{cname}' (x+w={cx+cw:.1f}mm) exceeds parent '{name}' width ({pw:.1f}mm).",
                            cname,
                        )
                    if ph is not None and cy + ch_h > ph + 0.3:
                        add(
                            "error",
                            "CHILD_OVERFLOW_Y",
                            f"'{cname}' (y+h={cy+ch_h:.1f}mm) exceeds parent '{name}' height ({ph:.1f}mm).",
                            cname,
                        )
                    if not is_background_shape(ch):
                        rect = (cx, cy, cw, ch_h)
                        for prev_name, prev_rect in placed:
                            if rects_overlap(prev_rect, rect):
                                add(
                                    "warning",
                                    "SIBLING_OVERLAP",
                                    f"Elements '{prev_name}' and '{cname}' overlap inside positioned subform '{name}'.",
                                    f"{prev_name},{cname}",
                                )
                        placed.append((cname, rect))

            elif layout == "table":
                raw_cw = node.attrib.get("columnWidths", "").strip()
                if not raw_cw:
                    add("error", "TABLE_MISSING_COLWIDTHS", f"Table '{name}' is missing columnWidths attribute.", name)
                else:
                    tokens = raw_cw.split()
                    parsed_cols = [parse_mm(tok) for tok in tokens]
                    if any(v is None or v <= 0 for v in parsed_cols):
                        add("error", "TABLE_INVALID_COLWIDTH", f"Table '{name}' has invalid columnWidths: '{raw_cw}'.", name)
                    else:
                        col_vals = [v for v in parsed_cols if v is not None]
                        total_w = sum(col_vals)
                        if total_w > content_w_mm + 0.3:
                            add(
                                "error",
                                "TABLE_WIDTH_OVERFLOW",
                                f"Table '{name}' columnWidths sum ({total_w:.1f}mm) exceeds contentArea width ({content_w_mm:.1f}mm).",
                                name,
                            )
                        col_count = len(col_vals)
                        for row in node:
                            if local_name(row.tag) != "subform" or row.attrib.get("layout") != "row":
                                continue
                            rname = row.attrib.get("name", "row")
                            cells = [c for c in row if local_name(c.tag) in {"draw", "field", "subform"}]
                            span_sum = 0
                            for cell in cells:
                                cell_name = cell.attrib.get("name", local_name(cell.tag))
                                for bad_attr in ("x", "y", "w"):
                                    if bad_attr in cell.attrib:
                                        add(
                                            "error",
                                            "TABLE_CELL_FIXED_GEOMETRY",
                                            f"Cell '{cell_name}' in row '{rname}' must not set '{bad_attr}'; columnWidths controls cell width.",
                                            cell_name,
                                        )
                                span = int(cell.attrib.get("colSpan", "1"))
                                span_sum += col_count if span == -1 else span
                            if span_sum != col_count:
                                add(
                                    "error",
                                    "TABLE_ROW_COLUMN_MISMATCH",
                                    f"Row '{rname}' in table '{name}' spans {span_sum} columns, expected {col_count} from columnWidths.",
                                    rname,
                                )

        for child in node:
            walk(child, in_page_area)

    walk(root_subform)

    non_mono_fonts = {f.lower(): f for f in used_fonts if f.lower() not in {"courier new", "courier"}}
    if len(non_mono_fonts) > 1:
        add(
            "warning",
            "MIXED_DOCUMENT_FONTS",
            f"Template mixes multiple typefaces ({sorted(non_mono_fonts.values())}); standardize the entire form on a single typeface (e.g., Arial).",
            "template",
        )

    locale_set = child_by_name(root, "localeSet")
    if locale_set is not None:
        for loc in locale_set:
            if local_name(loc.tag) != "locale":
                continue
            loc_name = loc.attrib.get("name", "locale")
            if child_by_name(loc, "calendarSymbols") is None:
                add(
                    "warning",
                    "INCOMPLETE_LOCALE_CALENDAR",
                    f"<locale name='{loc_name}'> is missing <calendarSymbols>; include full Gregorian symbols to prevent Acrobat Preview warnings.",
                    loc_name,
                )
            dp = child_by_name(loc, "datePatterns")
            if dp is not None:
                tiers = {c.attrib.get("name", "") for c in dp if local_name(c.tag) == "datePattern"}
                missing_tiers = {"full", "long", "med", "short"} - tiers
                if missing_tiers:
                    add(
                        "warning",
                        "INCOMPLETE_LOCALE_DATE_PATTERNS",
                        f"<locale name='{loc_name}'> is missing datePattern tiers: {sorted(missing_tiers)}.",
                        loc_name,
                    )

    return findings


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate an XFA .xdp file.")
    parser.add_argument("xdp", help="Path to the .xdp file")
    parser.add_argument("--allow-defaults", action="store_true", help="Allow non-empty default <value> inside <field>")
    parser.add_argument("--json", action="store_true", help="Print findings as JSON")
    args = parser.parse_args()

    path = pathlib.Path(args.xdp)
    if not path.is_file():
        print(f"File not found: {path}", file=sys.stderr)
        sys.exit(2)

    findings = validate_xdp(path, allow_defaults=args.allow_defaults)
    errors = [f for f in findings if f["severity"] == "error"]
    warnings = [f for f in findings if f["severity"] == "warning"]

    if args.json:
        print(
            json.dumps(
                {
                    "file": str(path),
                    "valid": len(errors) == 0,
                    "errorCount": len(errors),
                    "warningCount": len(warnings),
                    "findings": findings,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        if not findings:
            print(f"PASS: {path.name} (0 errors, 0 warnings)")
        else:
            for item in findings:
                sev = item["severity"].upper()
                loc = f" [{item['element']}]" if item["element"] else ""
                print(f"{sev} {item['code']}{loc}: {item['message']}")
            print(f"\nSummary: {len(errors)} error(s), {len(warnings)} warning(s)")

    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
