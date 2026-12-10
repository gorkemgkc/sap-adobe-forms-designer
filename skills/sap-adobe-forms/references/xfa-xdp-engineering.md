# XFA 3.3 & Adobe LiveCycle Designer (`.xdp`) Engineering Guide

This reference defines the structural, coordinate, typography, pattern, and binding rules required so generated `.xdp` files open cleanly in **Adobe LiveCycle Designer** and render identically in **SAP Forms Service by Adobe (ADS)**.

---

## 1. Required `.xdp` Envelope Structure

Every file MUST be UTF-8 encoded XML wrapped in `<xdp:xdp>` with these exact packets:

1. `<config xmlns="http://www.xfa.org/schema/xci/3.0/">` — PDF/ADS present configuration (`<pdf>` with `<tagged>1</tagged>`, `<fontInfo><embed>1</embed></fontInfo>`).
2. `<template xmlns="http://www.xfa.org/schema/xfa-template/3.3/">` — Root form `<subform name="..." layout="tb" locale="tr_TR" restoreState="auto">`.
3. `<xfa:datasets xmlns:xfa="http://www.xfa.org/schema/xfa-data/1.0/">` — Include ONLY in `bound` mode for sample data preview; omit in `unbound` mode.
4. `<localeSet xmlns="http://www.xfa.org/schema/xfa-locale-set/2.7/">` — Explicit `tr_TR` (or target locale) date, time, number, and currency symbols.

---

## 2. Page Geometry & Master Page (`<pageSet>` / `<pageArea>`)

- **Standard Paper Presets (`<medium>`):**
  - A4 Portrait: `short="210mm" long="297mm" orientation="portrait"` (`210 x 297mm`)
  - A4 Landscape: `short="210mm" long="297mm" orientation="landscape"` (`297 x 210mm`)
  - A5 Portrait: `short="148mm" long="210mm" orientation="portrait"` (`148 x 210mm`)
  - Shipping Label (4x6): `short="100mm" long="150mm" orientation="portrait"` (`100 x 150mm`)
- **Zero-Collision Zone Partitioning:**
  Divide `<pageArea>` vertically into non-overlapping bands:
  - **Master Header Band** (`y = margin_top` to `content_y - 2mm`): Logo, report date/time/page block, document title, and any header metadata that must repeat on Page 2..N.
  - **Content Area** (`<contentArea x="..." y="..." w="..." h="..."/>`): Dynamic Body Page region. No Master Page element may intersect `[content_y, content_y + content_h]` except watermarks.
  - **Master Footer Band** (`y = content_y + content_h + 2mm` to `page_h - margin_bottom`): Repeating footer notes, legal text, or page counters.

---

## 3. Body Page Hierarchy (`tb` Flowed vs `position`)

1. **Body Page Root Subform (`layout="tb"`):**
   - MUST use `layout="tb"` (Top-to-Bottom Flowed) with `w` equal to `contentArea.w`.
   - Never use `layout="position"` on a root body page that contains repeating rows (`max="-1"`).
2. **Side-by-Side Positioned Containers (`layout="position"`):**
   - Wrap side-by-side blocks in `<subform layout="position" w="..." h="...">`.
   - **CRITICAL XFA 3.3 ENUM RULE:** The XML attribute value is strictly `layout="position"` — **NEVER** `layout="positioned"`. Although LiveCycle Designer's Object palette displays `"Positioned"` in the UI, writing `layout="positioned"` in XML causes 200+ *"Invalid enumerated value: positioned"* popup errors in Preview PDF and severely lags LiveCycle Designer's UI when editing bindings.
   - Direct children inside `layout="position"` MUST specify explicit `x`, `y`, `w`, `h` in `mm` satisfying `x + w <= parent.w` and `y + h <= parent.h` without unintended sibling bounding-box overlaps.
   - If a side-by-side block wraps an inner `layout="table"`, set the wrapper subform to `layout="tb"` with explicit `x`, `y`, `w`, `h` so the table flows cleanly from `(0, 0)` inside that wrapper.
3. **Keep Together & Single-Page Fit vs. Multi-Page Overflow (`<keep>`):**
   - Add `<keep intact="contentArea"/>` on item rows, totals blocks, and end-of-document terms/approval blocks (`layout="tb"` inside the body flow) so they stay on Page 1 when there are few items (verify total Design View body height `<= contentArea.h` so an empty/1-row form never spills onto Page 2!) and move cleanly as a unit onto Page 2..N when many items overflow the table.
   - Keep repeating page-bottom graphics (lines, certification logos, legal footers) in `<pageArea>` outside `<contentArea>` rather than in the body flow so they always sit pinned at the bottom of the page.
4. **Field Scripts, Embedded Base64 Images & Editing Existing `.xdp` Files:**
   - Never put `<script>` directly under `<field>`; wrap inside `<event activity="ready" ref="$layout" name="event__layout_ready"><script .../></event>` or `<calculate><script .../></calculate>`.
   - Wrap Base64 `<image>` strings at 76 characters per line so LiveCycle Designer's XML Source editor never stalls on multi-kilobyte single lines.
   - When embedding `<localeSet>`, always include `<calendarSymbols name="gregorian">` and all four `<datePattern>` / `<timePattern>` tiers (`full`, `long`, `med`, `short`).
   - **Remove Stale `<?renderCache.subset ...?>` When Editing Existing `.xdp` Files:** LiveCycle Designer caches glyph subsets of static labels inside `<?renderCache.subset ...?>` processing instructions. Always strip `<?renderCache.subset ...?>` lines after modifying static text or fonts in XML so LiveCycle and SAP ADS regenerate fresh font subsets without missing characters.
   - **Re-Import Latest User-Saved `.xdp` Before Iterative Patches:** Whenever the user edits an `.xdp` in LiveCycle Designer between iterations (e.g., unbolding header text, nudging a Master Page logo slightly across the Design View boundary, or adding a field binding), always re-read their latest saved `.xdp` file first and apply surgical edits rather than overwriting from an earlier workspace snapshot.

---

## 4. Tables & Multi-Page Overflow (`layout="table"`)

1. **Table Declaration:**
   ```xml
   <subform name="ItemsTable" layout="table" columnWidths="14mm 20mm 66mm 30mm 30mm 30mm">
     <bind match="none"/>
     <overflow leader="HeaderRow"/>
     ...
   </subform>
   ```
   - `sum(columnWidths)` MUST be `<= contentArea.w`.
2. **Repeating Header Row (`HeaderRow`):**
   - `<subform name="HeaderRow" layout="row">` MUST include `<assist role="TH"/>` and `<occur min="1" max="-1"/>` so `<overflow leader="HeaderRow"/>` repeats it automatically at the top of Page 2..N.
3. **Repeatable Item Row (`ItemRow`):**
   - **Unbound Mode:** Single `<subform name="ItemRow" layout="row">` with `<occur min="1" max="-1"/>`, `<bind match="none"/>`, and `<keep intact="contentArea"/>` (never hardcode 5–10 duplicate static rows; the developer binds `ItemRow` to `[*]` once).
   - **Bound Mode:** `<occur min="0" max="-1"/>` and `<bind match="dataRef" ref="$.Form.Items.Item[*]"/>`.
4. **Cell Rules & Top Alignment on Multi-Line Item Rows:**
   - Direct children of `layout="row"` MUST NOT set `x`, `y`, or `w` attributes (`columnWidths` and optional `colSpan` control horizontal sizing).
   - Use 4-edge `<border>` elements (`top`, `right`, `bottom`, `left` clockwise) when styling specific sides (e.g., solid top/bottom header borders or `stroke="dotted"` bottom item borders with `presence="hidden"` vertical edges).
   - **Uniform Top Alignment (`vAlign="top"`):** In item rows where `Description` (or `Batches` / notes) can expand across multiple lines, set `<para ... vAlign="top"/>` and an identical `topInset` (e.g., `1.5mm`) across **all** sibling columns (`ItemNo`, `Quantity`, `Unit`, `Description`, `UnitPrice`, `Amount`) so values start on the exact same top baseline rather than floating at mid-row.
5. **Bordered Header / Metadata Grids (`Expand to fit Height` + `Allow Multiple Lines` + Inner vs. Outer Spacing):**
   - **Inner vs. Outer Margin on Bordered `<subform>`s:** In XFA, placing `<margin topInset="..." bottomInset="..."/>` directly on a `<subform>` that has a `<border>` adds padding **inside** the border (inflating the box height while leaving `0mm` gap against neighboring boxes or table headers). To create whitespace **outside** a bordered strip, keep inner insets compact (`0mm`–`0.6mm`) and wrap the bordered `<subform>` inside an unbordered `layout="tb"` `<subform>` carrying `<margin topInset="2mm" bottomInset="2mm"/>`.
   - Whenever document header fields (e.g., `COMPANY`, `Attention to`, `Quote Reference`, `Date`, `Currency`) have visible cell borders, wrap the grid in `<subform layout="table" columnWidths="...">` with `<subform layout="row">` rows rather than `layout="position"`. In `layout="row"`, all sibling cells stretch vertically together if any field wraps, keeping borders flush and pushing lower content down cleanly.
   - Set **`minH="9.5mm"`** (omit `h="..."` and never set `minW="..."`) on every cell: in LiveCycle Designer this checks **Layout -> Height -> Expand to fit** while leaving **Width -> Expand to fit** unchecked.
   - Add **`<textEdit multiLine="1"/>`** (*Allow Multiple Lines*) on text fields where runtime data may wrap onto multiple lines (company names, addresses, person names, references, notes). Leave short fixed-format fields (e.g., `<dateTimeEdit/>` dates or 3-char currency codes) single-line as appropriate while still using `minH` so they stretch with their row.
   - Give bordered cells `<margin topInset="1mm" bottomInset="1mm" leftInset="1.5mm" rightInset="1mm"/>` so text never touches vertical borders. When a `<field>` uses an inline `<caption>`, set `<ui><textEdit><margin leftInset="2mm"/></textEdit></ui>` so the value text never touches the caption/value boundary without shifting the caption itself.
   ```xml
   <subform name="HeaderTable" layout="table" columnWidths="38mm 73mm 38mm 48mm">
     <bind match="none"/>
     <subform name="CompanyRow" layout="row">
       <bind match="none"/>
       <draw name="CompanyLabel" minH="9.5mm">
         <ui><textEdit/></ui>
         <value><text>COMPANY</text></value>
         <font typeface="Arial" weight="bold"/>
         <margin topInset="1mm" bottomInset="1mm" leftInset="1.5mm" rightInset="1mm"/>
         <para vAlign="middle"/>
         <border><edge/></border>
       </draw>
       <field name="Company" colSpan="3" minH="9.5mm">
         <ui><textEdit multiLine="1"/></ui>
         <font typeface="Arial"/>
         <margin topInset="1mm" bottomInset="1mm" leftInset="1.5mm" rightInset="1mm"/>
         <para vAlign="middle"/>
         <bind match="dataRef" ref="$.HeaderType.Company"/>
         <border><edge/></border>
       </field>
     </subform>
   </subform>
   ```

---

## 5. Field Defaults, UI Types, Patterns & Fonts

1. **Empty Default Values Invariant:**
   - NEVER leave sample text inside `<field><value><text>...</text></value></field>`! If SAP sends an `INITIAL` / empty field at runtime, hardcoded `<value>` text prints as stale data on production documents.
   - Always use empty value tags: `<value><text/></value>`, `<value><date/></value>`, `<value><time/></value>`, `<value><decimal/></value>`, `<value><integer/></value>`.
   - Captions: When labels are separate `<draw>` objects, omit `<caption>` on `<field>` so LiveCycle Designer sets `Caption: None` cleanly without reserving label space.
2. **SAP Data Types & Picture Clauses:**
   - **Date (`DATS` / ISO `YYYY-MM-DD`):**
     ```xml
     <field name="DocumentDate" ... access="readOnly">
       <ui><dateTimeEdit/></ui>
       <value><date/></value>
       <format><picture>date{DD.MM.YYYY}</picture></format>
       <bind match="none"><picture>date{YYYY-MM-DD}</picture></bind>
     </field>
     ```
   - **Time (`TIMS` / `HH:MM:SS`):**
     ```xml
     <field name="ReportTime" ... access="readOnly">
       <ui><dateTimeEdit/></ui>
       <value><time/></value>
       <format><picture>time{HH:MM:SS}</picture></format>
       <bind match="none"><picture>time{HH:MM:SS}</picture></bind>
     </field>
     ```
   - **Decimal / Amount (`DEC` / `CURR`) vs. Variable-Decimal Quantity (`QUAN`):**
     ```xml
     <!-- Fixed 2-decimal currency amount -->
     <field name="TotalAmount" ... access="readOnly">
       <ui><numericEdit/></ui>
       <value><decimal/></value>
       <format><picture>num{z,zzz,zz9.99}</picture></format>
       <bind match="none"/>
     </field>

     <!-- Variable-decimal quantity (fracDigits="-1"): OMIT <format><picture>! NEVER use '#' in num{...} -->
     <field name="Quantity" ... access="readOnly">
       <ui><numericEdit/></ui>
       <value><decimal fracDigits="-1"/></value>
       <bind match="dataRef" ref="$.Quantity"/>
     </field>
     ```
   - **Integer / Page Counter (`INT4`):**
     ```xml
     <field name="PageNo" ... access="readOnly">
       <ui><numericEdit/></ui>
       <value><integer/></value>
       <format><picture>num{zzz9}</picture></format>
       <bind match="none"/>
     </field>
     ```
3. **ADS-Safe Fonts & Single-Typeface Consistency (Turkish Glyph Safety):**
   - Restrict fonts to **`Arial`**, **`Myriad Pro`**, or **`Courier New`**. Non-standard desktop fonts missing on SAP ADS render `ğ, ü, ş, ı, ö, ç, Ğ, Ü, Ş, İ, Ö, Ç` as `#`.
   - **Never mix different font families in the same output form** (e.g., `Myriad Pro` on header labels and `Arial` on values/tables). Standardize the entire `<template>` (including `<exData contentType="text/html">` rich-text `font-family` styles) on **one** typeface (`Arial` by default). When modifying an existing `.xdp` that has mixed fonts, normalize all elements to a single typeface unless the user explicitly requests a secondary font (such as `Courier New` for fixed-width codes).
