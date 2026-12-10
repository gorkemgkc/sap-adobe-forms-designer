# Reusable XFA Scripts & Enterprise Form Blocks

Tested JavaScript / FormCalc scripts and XML snippets for SAP Adobe Forms (`.xdp` / XFA 3.3).

---

## 1. SAP Data Type to XFA Pattern Quick Matrix

| SAP / CDS Type | LiveCycle Object Type | `<ui>` & `<value>` | Display `<format><picture>` | Data `<bind><picture>` |
| :--- | :--- | :--- | :--- | :--- |
| `DATS` / `Edm.Date` | Date/Time Field (Date) | `<ui><dateTimeEdit/></ui>` `<value><date/></value>` | `date{DD.MM.YYYY}` | `date{YYYY-MM-DD}` |
| `TIMS` / `Edm.Time` | Date/Time Field (Time) | `<ui><dateTimeEdit/></ui>` `<value><time/></value>` | `time{HH:MM:SS}` | `time{HH:MM:SS}` |
| `CURR` / `DEC(15,2)` | Decimal / Numeric Field | `<ui><numericEdit/></ui>` `<value><decimal/></value>` | `num{z,zzz,zz9.99}` | *(omit — raw ISO decimal)* |
| `QUAN` (variable dec) | Decimal / Numeric Field | `<ui><numericEdit/></ui>` `<value><decimal fracDigits="-1"/></value>` | *(omit — NEVER use `#` such as `num{z,zzz,zz9.###}`, which causes `"Invalid pattern"` in LiveCycle Designer)* | *(omit — raw ISO decimal)* |
| `INT4` / Page No | Numeric Field (Integer) | `<ui><numericEdit/></ui>` `<value><integer/></value>` | `num{zzz9}` | *(omit)* |
| Leading-Zero Code (`CHAR10` / `KUNNR` / `MATNR`) | Text Field | `<ui><textEdit/></ui>` `<value><text/></value>` | *(optional JS strip)* | *(omit)* |

---

## 2. Dynamic Page `X` and `X / Y` Scripts (`MasterPage`)

Place inside `<pageArea>`:

```xml
<field name="CurrentPage" x="235mm" y="10mm" w="12mm" h="5mm" access="readOnly">
  <ui><numericEdit/></ui>
  <value><integer/></value>
  <format><picture>num{zzz9}</picture></format>
  <bind match="none"/>
  <font typeface="Arial" size="8.5pt"/>
  <para hAlign="right" vAlign="middle"/>
  <event activity="ready" ref="$layout" name="event__layout_ready">
    <script contentType="application/x-javascript" runAt="both">this.rawValue = xfa.layout.page(this);</script>
  </event>
</field>

<field name="TotalPages" x="252mm" y="10mm" w="12mm" h="5mm" access="readOnly">
  <ui><numericEdit/></ui>
  <value><integer/></value>
  <format><picture>num{zzz9}</picture></format>
  <bind match="none"/>
  <font typeface="Arial" size="8.5pt"/>
  <para hAlign="left" vAlign="middle"/>
  <event activity="ready" ref="$layout" name="event__layout_ready">
    <script contentType="application/x-javascript" runAt="both">this.rawValue = xfa.layout.pageCount();</script>
  </event>
</field>
```

---

## 3. Conditional Row / Subform Hiding (e.g., Hide Zero Discount or Withholding Tax)

Hide an entire summary `layout="row"` subform when its numeric value is `0` or empty:

```xml
<event activity="initialize" name="event__initialize">
  <script contentType="application/x-javascript">
    if (this.rawValue === null || this.rawValue === "" || Number(this.rawValue) === 0) {
      this.parent.presence = "hidden";
    }
  </script>
</event>
```

> Use `"hidden"` (removes space and collapses upward in `tb` / `table` layouts), or `"invisible"` (keeps white space reserved in `positioned` layouts).

---

## 4. Strip Leading Zeros in Material / Document Numbers (JavaScript)

Attach to a `Text Field` `initialize` event when SAP sends `0000001003`:

```xml
<event activity="initialize" name="event__initialize">
  <script contentType="application/x-javascript">
    if (this.rawValue !== null &amp;&amp; this.rawValue !== "") {
      this.rawValue = String(this.rawValue).replace(/^0+(?!$)/, "");
    }
  </script>
</event>
```

---

## 5. Page Subtotal / Carry-Over (`Nakli Yekün`) on Multi-Page Tables

Calculate the sum of a repeating field named `LineAmount` on the current page (`layout:ready` FormCalc):

```xml
<field name="PageSubtotal" minH="6mm" access="readOnly">
  <ui><numericEdit/></ui>
  <value><decimal/></value>
  <format><picture>num{z,zzz,zz9.99}</picture></format>
  <bind match="none"/>
  <event activity="ready" ref="$layout" name="event__layout_ready">
    <script contentType="application/x-formcalc" runAt="client">
      var fields = $layout.pageContent($layout.page($) - 1, "field", 0)
      var total = 0
      for i = 0 upto fields.length - 1 step 1 do
        if (fields.item(i).name == "LineAmount") then
          total = total + fields.item(i).rawValue
        endif
      endfor
      $.rawValue = total
    </script>
  </event>
</field>
```

---

## 6. e-Document (`e-Fatura` / `e-İrsaliye`) QR Code & ETTN Header Block

```xml
<subform name="EDocumentBadge" layout="position" x="150mm" y="0mm" w="40mm" h="28mm">
  <bind match="none"/>
  <field name="QrCode" x="14mm" y="0mm" w="24mm" h="22mm" access="readOnly">
    <ui><barcode type="QRCode" dataLength="600" errorCorrectionLevel="M"/></ui>
    <bind match="none"/>
    <value><text/></value>
  </field>
  <field name="EttnUuid" x="0mm" y="23mm" w="40mm" h="4.5mm" access="readOnly">
    <ui><textEdit/></ui>
    <bind match="none"/>
    <value><text/></value>
    <font typeface="Courier New" size="6pt"/>
    <para hAlign="right" vAlign="middle"/>
  </field>
</subform>
```

---

## 7. Last-Page-Only Master Footer Block (e.g., Bank Details + Signature Space)

When a block (such as bank account details and a signature area) must sit pinned at the bottom of the page like a footer **only on the last page** (Page 1 on a 1-page document, Page N on an N-page document):

1. Place the `<subform>` inside `<pageArea>` below `<contentArea>` (adjust `<contentArea h="..."/>` so dynamic body rows never overlap it).
2. Attach a `layout:ready` (`activity="ready" ref="$layout"`, `runAt="both"`) script — **NEVER** use `ref="$form"` (`form:ready` runs before pagination exists, so `xfa.layout.page()` fails on SAP ADS):

```xml
<subform name="FooterBankSignSubform" layout="position" x="6.35mm" y="236mm" w="196.85mm" h="57mm">
  <bind match="none"/>
  <event activity="ready" ref="$layout" name="event__layout_ready">
    <script contentType="application/x-javascript" runAt="both">
      if (xfa.layout.page(this) === xfa.layout.pageCount()) {
        this.presence = "visible";
      } else {
        this.presence = "hidden";
      }
    </script>
  </event>
  <!-- Bank columns at y="0mm..28mm", company title at y="30mm", blank signature space y="37mm..55mm", signature <line> at y="55mm" -->
</subform>
```

---

## 8. Optional Recipe: Top-Rounded Arch Headers & Rounded Individual Column Bottoms (`4-<corner>` + `<arc>`)

> **Optional (Use Only When Explicitly Requested):** Standard tables should use normal straight `<border>` edges. Use this capsule-column technique **only** when a target visual design specifically requires individual table columns to have rounded top headers (`╭────╮╭────╮`), descend with straight vertical lines, and curve separately at the bottom (`╰────╯╰────╯`).

1. **Seamless Top-Rounded, Flat-Bottomed `HeaderRow` Cells (`4-<corner>` Clockwise Pattern):**
   - A single `<corner join="round" radius="2.5mm"/>` on a filled header cell rounds **all four** corners (including bottom-left and bottom-right), leaving a `2.5mm` triangular gap where straight vertical column borders meet the header bottom.
   - Instead, specify **4 clockwise `<corner>` elements** (`top-left`, `top-right`, `bottom-right`, `bottom-left`) with explicit matching `<edge thickness="0.175mm"/>` so only the top corners curve while bottom corners meet the column borders below at `90°` with `0.00mm` gap on SAP ADS:
     ```xml
     <border>
       <edge thickness="0.175mm"/>
       <corner thickness="0.175mm" join="round" radius="2.5mm"/>
       <corner thickness="0.175mm" join="round" radius="2.5mm"/>
       <corner thickness="0.175mm" join="square" radius="0mm"/>
       <corner thickness="0.175mm" join="square" radius="0mm"/>
       <fill><color value="0,0,0"/></fill>
     </border>
     ```

2. **Rounded Individual Column Bottoms (`<arc>` + `<line>`):**
   - **Why standard `<border>` cannot round open-top bottoms:** In XFA / LiveCycle Designer, hiding the top `<edge>` (`presence="hidden"` / *Edit Individually*) disables `<corner join="round"/>` and forces `90°` square corners.
   - Hide the outer `<border>` on both the table wrapper and `<subform layout="table">`, and keep only left & right vertical `<edge/>`s visible on body/footer cells.
   - Immediately below `<subform layout="table">` (with `<keep next="contentArea"/>` on the last table row so the cap never detaches across pages), add a `layout="position"` cap subform of height `2*r` (`5mm` for `r = 2.5mm`). For each column `[x_left, x_right]` of width `cw`:
     - `r`-tall vertical `<line>` stubs at `x_left` and `x_right` (`y="0mm"`, `h="2.5mm"`),
     - Bottom-left quarter circle (`x=x_left`, `y="0mm"`, `w="5mm"`, `h="5mm"`): `<arc circular="1" startAngle="180" sweepAngle="90"><edge thickness="0.175mm"/></arc>`,
     - Bottom horizontal `<line>` (`x=x_left + 2.5mm`, `y="5mm"`, `w=cw - 5mm`, `h="0mm"`),
     - Bottom-right quarter circle (`x=x_right - 5mm`, `y="0mm"`, `w="5mm"`, `h="5mm"`): `<arc circular="1" startAngle="270" sweepAngle="90"><edge thickness="0.175mm"/></arc>`.

---

## 9. Optional Recipe: Server-Side SAP ADS Single- & Multi-Page Dynamic Table Stretching (`RowPad`, Replacing `FillerRow`)

When a document has few items on a single page — or when a tall item / footer terms block gets pushed to the next page on a multi-page document — and the design requires the item table's vertical column borders to stretch cleanly down to the bottom boundary without any gap:

### Why `<subform layout="row" name="FillerRow">` Is an Anti-Pattern on SAP ADS
1. **`~1 mm` Double Horizontal Line Bug:** Even when `FillerRow` cells are `0.5mm` tall or conditionally hidden, any visible `FillerRow` border or residual row height draws a second bottom line `~1 mm` below the last `ItemRow`'s bottom border across the entire table.
2. **Broken on Multi-Page Tables:** A single `FillerRow` at the end of `Table1` only exists after the very last item; when Item 30 (or a `keep intact="contentArea"` Terms/Totals block) overflows from Page 1 to Page 2, Page 1 is left with a large empty gap below Item 20.

### Battle-Tested Solution: Unbordered `<field name="RowPad">` Inside `ItemRow`'s `DescColSubform`
Place `<field name="RowPad" minH="0.1mm" access="readOnly">` as the last child inside the repeating `ItemRow`'s `DescColSubform` (`layout="tb"`), with `3pt` white font (`<color value="255,255,255"/>`, luminance `1.0` = `0%` toner even on monochrome/B&W laser printers) and `<para lineHeight="2mm"/>`:

- **CRITICAL SAP ADS EVENT RULE (`form:ready` on `RowPad`, NEVER `layout:ready`):** SAP ADS renders in a single non-interactive layout pass; mutating field heights or values inside `layout:ready` (`ref="$layout"`) does not re-paginate. Attach `<event activity="ready" ref="$form" name="event__form_ready">` (`runAt="both"`) directly on `<field name="RowPad">`.
- **CRITICAL XFA `with (this)` VARIABLE SCOPE RULE (`_rp_` Prefix Mandatory!):** Adobe XFA executes `<script>` inside an implicit `with (this)` block. Declaring `var h = ...`, `var w = ...`, `var x = ...`, `var y = ...`, `var minH = ...`, `var name = ...`, `var index = ...`, or `var page = ...` **mutates `this.h` on the XFA `<field>`** with a unitless float and throws a runtime exception that silently aborts the script! Prefix **every** local variable with `_rp_` (e.g., `_rp_rowH`, `_rp_pageNo`, `_rp_idx`), use flat top-level ES3 statements (no nested `function` declarations under `strictScoping`, no `.push()`), and read header values via `xfa.resolveNode("$record.HeaderType.Field").value` (never hardcode `Form..Field`).
- **Non-Whitespace Dot Padding (`".\n."`):** SAP ADS strips trailing whitespace-only lines (`" \n "`). Populate `RowPad.rawValue` with `".\n.\n..."` (`3pt` white `255,255,255` at `lineHeight="2mm"`), which forces exact `2mm * nLines` cell expansion while remaining 100% invisible on screen and print.

```xml
<!-- Place as the last child inside ItemRow -> DescColSubform (layout="tb") -->
<field name="RowPad" w="82.867mm" minH="0.1mm" access="readOnly">
  <ui>
    <textEdit multiLine="1">
      <border presence="hidden"/>
      <margin/>
    </textEdit>
  </ui>
  <bind match="none"/>
  <font typeface="Arial" size="3pt">
    <fill><color value="255,255,255"/></fill>
  </font>
  <margin topInset="0mm" bottomInset="0mm" leftInset="1.5mm" rightInset="1mm"/>
  <para lineHeight="2mm" spaceAbove="0pt" spaceBelow="0pt"/>
  <border presence="hidden"/>
  <event activity="ready" ref="$form" name="event__form_ready">
    <script contentType="application/x-javascript" runAt="both">
      var _rp_narrow = "il1.,;:-!|()[]/' ";
      var _rp_wide = "MWQ@%";
      var _rp_myRow = (this.parent !== null) ? this.parent.parent : null;
      var _rp_table = (_rp_myRow !== null) ? _rp_myRow.parent : null;
      if (_rp_myRow !== null &amp;&amp; _rp_table !== null) {
        var _rp_myItemIdx = -1;
        var _rp_poNd = xfa.resolveNode("$record.HeaderType.CustomerReference");
        var _rp_poTxt = (_rp_poNd !== null &amp;&amp; _rp_poNd.value !== null) ? String(_rp_poNd.value) : "";
        var _rp_headerMetaH = (_rp_poTxt.length &gt; 32) ? 52.3 : 48.5;
        var _rp_realContentH = 198.0; // contentArea.h in mm
        var _rp_safetyMargin = 7.5;   // 5..8mm cushion prevents accidental extra blank page
        var _rp_p1TableHdrH = 10.0;
        var _rp_nextTableHdrH = 10.0;
        var _rp_footerBlockH = 24.5;  // Totals / Terms height following items in body flow
        var _rp_realP1Cap = _rp_realContentH - _rp_headerMetaH - _rp_p1TableHdrH;
        var _rp_realMidCap = _rp_realContentH - _rp_nextTableHdrH;

        var _rp_itemHeights = [];
        var _rp_rowPads = [];
        var _rp_padNodes = [];
        var _rp_itemCnt = 0;

        for (var _rp_k = 0; _rp_k &lt; _rp_table.nodes.length; _rp_k++) {
          var _rp_r = _rp_table.nodes.item(_rp_k);
          if (_rp_r.className === "subform" &amp;&amp; _rp_r.name === "Row1" &amp;&amp; _rp_r.resolveNode("DescColSubform") !== null) {
            var _rp_dNode = _rp_r.resolveNode("DescColSubform.DescriptionField");
            var _rp_dTxt = (_rp_dNode !== null &amp;&amp; _rp_dNode.rawValue !== null) ? String(_rp_dNode.rawValue) : "";
            var _rp_dLines = 1;
            if (_rp_dTxt !== "") {
              var _rp_parts = _rp_dTxt.split(/\r?\n/);
              var _rp_tot = 0;
              for (var _rp_p = 0; _rp_p &lt; _rp_parts.length; _rp_p++) {
                var _rp_ln = _rp_parts[_rp_p];
                if (_rp_ln.length === 0) {
                  _rp_tot += 1;
                } else {
                  var _rp_u = 0;
                  for (var _rp_c = 0; _rp_c &lt; _rp_ln.length; _rp_c++) {
                    var _rp_ch = _rp_ln.charAt(_rp_c);
                    if (_rp_narrow.indexOf(_rp_ch) &gt;= 0) { _rp_u += 0.58; }
                    else if (_rp_wide.indexOf(_rp_ch) &gt;= 0) { _rp_u += 1.35; }
                    else if (_rp_ch &gt;= "A" &amp;&amp; _rp_ch &lt;= "Z") { _rp_u += 1.08; }
                    else { _rp_u += 0.96; }
                  }
                  _rp_tot += (_rp_u &lt;= 44.5 ? 1 : Math.ceil(_rp_u / 44.5));
                }
              }
              if (_rp_tot &gt; 1) { _rp_dLines = _rp_tot; }
            }
            if (_rp_r === _rp_myRow) { _rp_myItemIdx = _rp_itemCnt; }
            _rp_itemHeights[_rp_itemCnt] = Math.max(10.0, _rp_dLines * 4.015 + 2.0);
            _rp_rowPads[_rp_itemCnt] = 0;
            _rp_padNodes[_rp_itemCnt] = _rp_r.resolveNode("DescColSubform.RowPad");
            _rp_itemCnt += 1;
          }
        }

        var _rp_pageNo = 1;
        var _rp_curUsed = 0;
        var _rp_curRealCap = _rp_realP1Cap;
        var _rp_lastRowIdx = -1;
        for (var _rp_idx = 0; _rp_idx &lt; _rp_itemCnt; _rp_idx++) {
          var _rp_rowH = _rp_itemHeights[_rp_idx]; // NEVER name this 'var h'!
          if (_rp_curUsed &gt; 0 &amp;&amp; _rp_curUsed + _rp_rowH &gt; _rp_curRealCap) {
            var _rp_gapMm = (_rp_curRealCap - _rp_safetyMargin) - _rp_curUsed;
            if (_rp_lastRowIdx &gt;= 0 &amp;&amp; _rp_gapMm &gt;= 3.0) {
              _rp_rowPads[_rp_lastRowIdx] = _rp_gapMm;
            }
            _rp_pageNo += 1;
            _rp_curRealCap = _rp_realMidCap;
            _rp_curUsed = _rp_rowH;
            _rp_lastRowIdx = _rp_idx;
          } else {
            _rp_curUsed += _rp_rowH;
            _rp_lastRowIdx = _rp_idx;
          }
          if (_rp_curUsed &gt; _rp_curRealCap) {
            var _rp_over = _rp_curUsed - _rp_curRealCap;
            _rp_pageNo += Math.ceil(_rp_over / _rp_realMidCap);
            _rp_curRealCap = _rp_realMidCap;
            _rp_curUsed = _rp_over % _rp_realMidCap;
            if (_rp_curUsed === 0) { _rp_curUsed = _rp_realMidCap; }
          }
        }

        var _rp_lastRealCap = (_rp_pageNo === 1 ? _rp_realP1Cap : _rp_realMidCap);
        var _rp_lastSafeCap = _rp_lastRealCap - _rp_safetyMargin;
        var _rp_finalPadMm = 0;
        if (_rp_curUsed + _rp_footerBlockH &lt;= _rp_lastSafeCap) {
          _rp_finalPadMm = _rp_lastSafeCap - (_rp_curUsed + _rp_footerBlockH);
        } else if (_rp_curUsed + _rp_footerBlockH &gt; _rp_lastRealCap - 1.5 &amp;&amp; _rp_curUsed &lt;= _rp_lastSafeCap) {
          _rp_finalPadMm = _rp_lastSafeCap - _rp_curUsed;
        }
        if (_rp_lastRowIdx &gt;= 0 &amp;&amp; _rp_finalPadMm &gt;= 3.0) {
          _rp_rowPads[_rp_lastRowIdx] = _rp_finalPadMm;
        }

        // Dual applicator: Row1[0] populates/hides all rows, AND each row sets itself
        if (_rp_myItemIdx === 0) {
          for (var _rp_m = 0; _rp_m &lt; _rp_itemCnt; _rp_m++) {
            var _rp_pf = _rp_padNodes[_rp_m];
            var _rp_pm = _rp_rowPads[_rp_m];
            if (_rp_pf !== null) {
              if (_rp_pm &gt;= 3.0) {
                _rp_pf.presence = "visible";
                var _rp_nl = Math.max(1, Math.floor(_rp_pm / 2.0));
                var _rp_sp = ".";
                for (var _rp_z = 1; _rp_z &lt; _rp_nl; _rp_z++) { _rp_sp += "\n."; }
                _rp_pf.rawValue = _rp_sp;
              } else {
                _rp_pf.presence = "hidden";
              }
            }
          }
        }
        var _rp_selfMm = (_rp_myItemIdx &gt;= 0 &amp;&amp; _rp_myItemIdx &lt; _rp_itemCnt) ? _rp_rowPads[_rp_myItemIdx] : 0;
        if (_rp_selfMm &gt;= 3.0) {
          this.presence = "visible";
          var _rp_snl = Math.max(1, Math.floor(_rp_selfMm / 2.0));
          var _rp_ssp = ".";
          for (var _rp_sz = 1; _rp_sz &lt; _rp_snl; _rp_sz++) { _rp_ssp += "\n."; }
          this.rawValue = _rp_ssp;
        } else {
          this.presence = "hidden";
        }
      } else {
        this.presence = "hidden";
      }
    </script>
  </event>
</field>
```
