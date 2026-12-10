---
name: sap-adobe-forms
description: >-
  Design, inspect, convert, edit, and validate SAP Adobe LiveCycle Designer
  (.xdp / XFA 3.3) print forms from screenshots, PDFs, mockups, existing .xdp
  templates, or RAP Service Definitions (SRVD) for SAP S/4HANA Public Cloud and
  Forms Service by Adobe (ADS). Use this skill whenever the user provides a form
  output screenshot/PDF (invoice, dispatch order, delivery note, quotation, label)
  or asks to create, modify, preview, or bind an Adobe Forms (.xdp / .xsd) layout.
---

# SAP Adobe Forms & LiveCycle Designer (`.xdp`) Skill (v2)

Convert target document designs (screenshots, PDFs, sketches, or existing `.xdp` templates) into geometry-validated **Adobe LiveCycle Designer (`.xdp` / XFA 3.3)** templates, optional **`.xsd` Data View schemas**, and **SAP S/4HANA Public Cloud (Clean Core)** rendering code.

Answer in the user's language.

---

## Core Invariants

1. **Zero Linter Errors**: Every delivered `.xdp` MUST pass [validate_xdp.py](./scripts/validate_xdp.py) with `0` errors and `0` unintended warnings.
2. **Empty Field Defaults**: NEVER leave sample text inside `<field><value><text>...</text></value></field>` (`NON_EMPTY_DEFAULT_VALUE`). Missing or `INITIAL` SAP runtime fields would otherwise print stale sample values. Keep `<value>` empty (`<value><text/></value>`, `<value><date/></value>`, `<value><time/></value>`, `<value><decimal/></value>`).
3. **Proper XFA UI Types & Patterns**:
   - Date fields (`DATS` / ISO XML): `<ui><dateTimeEdit/></ui>`, `<value><date/></value>`, `<format><picture>date{DD.MM.YYYY}</picture></format>`, and `<bind ...><picture>date{YYYY-MM-DD}</picture></bind>`.
   - Time fields (`TIMS`): `<ui><dateTimeEdit/></ui>`, `<value><time/></value>`, `<format><picture>time{HH:MM:SS}</picture></format>`, and `<bind ...><picture>time{HH:MM:SS}</picture></bind>`.
   - Amounts (`CURR` / fixed 2-dec): `<ui><numericEdit/></ui>`, `<value><decimal/></value>`, `<format><picture>num{z,zzz,zz9.99}</picture></format>`.
   - Quantities (`QUAN` / variable decimals): `<ui><numericEdit/></ui>`, `<value><decimal fracDigits="-1"/></value>`, and **omit `<format><picture>`** (NEVER write `num{z,zzz,zz9.###}` — `#` is invalid in XFA numeric pictures and triggers `"Invalid pattern"` in LiveCycle Designer).
   - Page Numbers / Integers: `<ui><numericEdit/></ui>`, `<value><integer/></value>`, `<format><picture>num{zzz9}</picture></format>`.
4. **Master vs. Multi-Page Body Separation**:
   - Repeating page headers (logo, report date/time/page counter, title, repeating document metadata) and footers belong in `<pageArea>` outside `<contentArea>`.
   - Multi-page dynamic content belongs in `<subform layout="tb">` inside `<contentArea>`, with `<overflow leader="HeaderRow"/>` on tables and `<keep intact="contentArea"/>` on item rows and summary blocks.
5. **Single Repeatable `ItemRow`**: Never hardcode multiple static duplicate rows in `layout="table"`; define one repeatable `<subform name="ItemRow" layout="row">` (`max="-1"`) so developers bind `[*]` once in LiveCycle Designer.
6. **ADS-Safe & Single-Typeface Consistency**: Restrict fonts to `Arial`, `Myriad Pro`, or `Courier New` so Turkish glyphs (`ğüşıöçĞÜŞİÖÇ`) never render as `#` on SAP ADS, and **use ONE consistent typeface across the entire form** (e.g., `Arial` everywhere — never mix `Myriad Pro` on some labels and `Arial` on others; when editing legacy forms with mixed fonts, unify them to one typeface).
7. **Strict XFA 3.3 Schema & LiveCycle Performance**:
   - Use `layout="position"` on positioned `<subform>` containers — **NEVER** `layout="positioned"` (`Positioned` is the LiveCycle UI label; `positioned` in XML triggers hundreds of Acrobat Preview errors and freezes LiveCycle Designer's live DOM validator during binding).
   - Never place `<script>` as a direct child of `<field>`; wrap runtime scripts inside `<event activity="ready" ref="$layout" name="event__layout_ready">` or `<calculate>`.
   - Always include a complete `<localeSet>` (`<calendarSymbols>` + `full`/`long`/`med`/`short` date & time patterns) and wrap embedded Base64 `<image>` payloads at 76 characters per line.
8. **ABAP Cloud Clean Core**: Backend code MUST target **ABAP for Cloud Development** using C1-released `cl_fp_fdp_services` (`get_xsd_v2`, `read_to_xml_v2`) and `cl_fp_ads_util=>render_pdf` without Hungarian notation.
9. **Bordered Header Grids (`Expand to fit Height` + `Allow Multiple Lines` + Inner Padding)**:
   - Model bordered header/metadata boxes as `layout="table"` + `layout="row"` (never fixed-`y` `layout="position"` rows, which overlap vertically when text wraps).
   - Use **`minH="..."`** (omit fixed `h="..."` and never set `minW="..."`) on bordered cells so LiveCycle Designer enables **Expand to fit (Height)** while keeping **Expand to fit (Width)** off (`columnWidths` / fixed `w` controls width).
   - Set **`<textEdit multiLine="1"/>`** (*Allow Multiple Lines*) on text fields whose runtime values can exceed one line (company names, addresses, contact names, references, notes, descriptions).
   - Always include horizontal inner padding (`leftInset >= 1.5mm` on bordered cells, and `<textEdit><margin leftInset="2mm"/></textEdit>` when `<caption>` is used) so values never touch cell borders or caption dividers. Remember `<margin>` on a `<subform>` with `<border>` adds padding *inside* the border; wrap bordered strips in an unbordered `layout="tb"` `<subform>` when outer vertical spacing is needed.
   - On item rows with multi-line descriptions, set `vAlign="top"` and a uniform `topInset` (e.g., `1.5mm`) across all columns so single-line item numbers, quantities, and prices align with the first line of the description.
10. **SAP ADS XFA JavaScript Scope (`with (this)`), `$record` Lookups & `RowPad` Table Stretching**:
    - **Collision-Proof Variable Names:** Adobe XFA executes `<script contentType="application/x-javascript">` inside an implicit `with (this)` scope. NEVER declare bare variables matching XFA node properties (`var h`, `var w`, `var x`, `var y`, `var minH`, `var minW`, `var maxH`, `var maxW`, `var name`, `var index`, `var presence`, `var layout`, `var access`, `var rawValue`, `var page`) — `var h = 41.4` mutates `this.h` with a unitless float and throws a silent runtime exception on SAP ADS! Always prefix local JS variables (e.g., `_rp_rowH`, `_rp_pageNo`, `_rp_idx`).
    - **Flat Top-Level ES3 & `$record` Data Access:** Under `<?acrobat JavaScript strictScoping?>`, never access `xfa`, `$record`, `$form`, `$layout`, or `this` inside nested `function foo() {}` declarations, and never hardcode root form names like `xfa.resolveNode("Form..Field")`. Always read bound header/document fields via `xfa.resolveNode("$record.HeaderNode.Field").value`.
    - **In-Cell `RowPad` Instead of `FillerRow`:** Never use a separate `<subform layout="row" name="FillerRow">` to stretch short tables (it draws a `~1mm` double horizontal line below the last item and cannot stretch Page 1..N-1 before page breaks). Instead, append an unbordered `<field name="RowPad">` (`3pt` white `255,255,255` font, `lineHeight="2mm"`, `".\n."` lines) inside the item row's `DescColSubform` (`layout="tb"`).
    - **Preserve User LiveCycle Edits:** When iterating on an `.xdp` that the user has opened or tweaked in LiveCycle Designer, always re-read their latest saved `.xdp` as the baseline before patching so manual font weights, Master Page overhanging logos, and bindings are never overwritten.

---

## Reference Manuals (Load on Demand)

- **XFA 3.3 envelope, Master Page math, tables, borders, and patterns**: [xfa-xdp-engineering.md](./references/xfa-xdp-engineering.md)
- **FormCalc / JavaScript scripts & optional visual blocks (Page X/Y, last-page-only Master footer, ADS `form:ready` single- & multi-page `RowPad` table stretching, XFA `with (this)` scope rules, conditional row hiding, Nakli Yekün, QR/ETTN, 4-corner arch headers & `<arc>` rounded column caps)**: [xfa-scripts-and-blocks.md](./references/xfa-scripts-and-blocks.md)
- **SAP S/4HANA Public Cloud RAP FDP (`.xsd`) & `CL_FP_ADS_UTIL` rendering**: [sap-cloud-ads-rap.md](./references/sap-cloud-ads-rap.md)

---

## Workflow

### Step 1: Intake & Coordinate Measurement

- **Modifying an existing `.xdp` / `.xsd`?** Run [inspect_xdp.py](./scripts/inspect_xdp.py) first instead of reading thousands of raw XML lines:
  ```powershell
  python "<skill_dir>/scripts/inspect_xdp.py" "<input.xdp>" [--xsd "<schema.xsd>"] --output "<scratch>/xdp_summary.json"
  ```
- **Designing from a PNG/JPG screenshot?** Generate a calibrated `10mm` / `2mm` millimeter ruler overlay with [measure_image_grid.py](./scripts/measure_image_grid.py) (or extract vector coordinates if given a vector PDF):
  ```powershell
  python "<skill_dir>/scripts/measure_image_grid.py" "<screenshot.jpg>" --preset a4-portrait --output "<scratch>/grid.html"
  ```
- **Choose Binding Mode**:
  - **`unbound` (Default unless `.xsd` / `SRVD` binding is requested):** `<bind match="none"/>` on all subforms and fields, descriptive `<field name="..."/>` identifiers, single `ItemRow` (`min="1" max="-1"`), ready for manual binding in LiveCycle Designer.
  - **`bound`:** `<bind match="dataRef" ref="..."/>` matched against an `.xsd` schema or RAP `SRVD` (`cl_fp_fdp_services=>get_instance( ... )->get_xsd_v2( )`), with sample rows placed strictly inside `<xfa:datasets>`.

### Step 2: Scaffold & Author the `.xdp`

1. Generate the starter `.xdp` via [scaffold_xdp.py](./scripts/scaffold_xdp.py):
   ```powershell
   python "<skill_dir>/scripts/scaffold_xdp.py" `
     --output "<target_dir>/<form_name>.xdp" `
     --form-name "<FORM_NAME>" `
     --title "<DOCUMENT_TITLE>" `
     --mode unbound `
     --preset a4-portrait `
     --margin-mm 12 --header-mm 30 --footer-mm 14 --locale tr_TR
   ```
2. Edit `<template>` following [xfa-xdp-engineering.md](./references/xfa-xdp-engineering.md) and [xfa-scripts-and-blocks.md](./references/xfa-scripts-and-blocks.md) to match every box, column width (`sum(columnWidths) == contentArea.w`), border style (`solid` / `dotted`), font size, and alignment.

### Step 3: Validate Geometry, Defaults & Patterns

Run [validate_xdp.py](./scripts/validate_xdp.py) after every edit:

```powershell
python "<skill_dir>/scripts/validate_xdp.py" "<target_dir>/<form_name>.xdp"
```

Resolve all `ERROR` and `WARNING` findings before proceeding.

### Step 4: Visual Preview & Side-by-Side Check

1. Render a 1:1 millimeter HTML preview via [render_xdp_preview.py](./scripts/render_xdp_preview.py) (pass `--show-field-names` in `unbound` mode to visualize field placement):
   ```powershell
   python "<skill_dir>/scripts/render_xdp_preview.py" "<target_dir>/<form_name>.xdp" `
     --output "<scratch>/<form_name>_preview.html" --show-guides --show-field-names
   ```
2. When connected to SAP S/4HANA Cloud with ADS, optionally run the `$TMP` `cl_fp_ads_util=>render_pdf` verification in [sap-cloud-ads-rap.md](./references/sap-cloud-ads-rap.md).

### Step 5: Delivery

Deliver the validated `<form_name>.xdp` (and `.xsd` if `bound` mode was requested) along with a brief summary of the Master Page / Table structure and key `<field>` names for LiveCycle Designer binding.
