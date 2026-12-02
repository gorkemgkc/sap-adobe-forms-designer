# Reusable XFA Scripts & Enterprise Form Blocks

Tested JavaScript / FormCalc scripts and XML snippets for SAP Adobe Forms (`.xdp` / XFA 3.3).

---

## 1. SAP Data Type to XFA Pattern Quick Matrix

| SAP / CDS Type | LiveCycle Object Type | `<ui>` & `<value>` | Display `<format><picture>` | Data `<bind><picture>` |
| :--- | :--- | :--- | :--- | :--- |
| `DATS` / `Edm.Date` | Date/Time Field (Date) | `<ui><dateTimeEdit/></ui>` `<value><date/></value>` | `date{DD.MM.YYYY}` | `date{YYYY-MM-DD}` |
| `TIMS` / `Edm.Time` | Date/Time Field (Time) | `<ui><dateTimeEdit/></ui>` `<value><time/></value>` | `time{HH:MM:SS}` | `time{HH:MM:SS}` |
| `CURR` / `DEC(15,2)` | Decimal / Numeric Field | `<ui><numericEdit/></ui>` `<value><decimal/></value>` | `num{z,zzz,zz9.99}` | *(omit — raw ISO decimal)* |
| `QUAN` (variable dec) | Decimal / Numeric Field | `<ui><numericEdit/></ui>` `<value><decimal/></value>` | `num{z,zzz,zz9.###}` | *(omit — raw ISO decimal)* |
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

## 8. Optional Recipe: Rounded Individual Column Bottoms (`<arc>` + `<line>`)

> **Optional (Use Only When Explicitly Requested):** Standard tables should use normal straight `<border>` edges. Use this vector cap technique **only** when a target visual design specifically requires individual table columns to descend with straight vertical lines and curve separately at the bottom (`╰────╯╰────╯╰────────╯`).

**Why standard `<border>` cannot do this:** In XFA / LiveCycle Designer, hiding the top `<edge>` (`presence="hidden"` / *Edit Individually*) disables `<corner join="round"/>` and forces `90°` square corners.

**Dynamic Vector Cap Solution:**
1. Hide the outer `<border>` on both the table wrapper and `<subform layout="table">`, and keep only left & right vertical `<edge/>`s visible on body/footer cells.
2. Immediately below `<subform layout="table">` (with `<keep next="contentArea"/>` on the last table row so the cap never detaches across pages), add a `layout="position"` cap subform of height `2*r` (`5mm` for `r = 2.5mm`). For each column `[x_left, x_right]` of width `cw`:
   - `r`-tall vertical `<line>` stubs at `x_left` and `x_right` (`y="0mm"`, `h="2.5mm"`),
   - Bottom-left quarter circle (`x=x_left`, `y="0mm"`, `w="5mm"`, `h="5mm"`): `<arc circular="1" startAngle="180" sweepAngle="90"><edge thickness="0.175mm"/></arc>`,
   - Bottom horizontal `<line>` (`x=x_left + 2.5mm`, `y="5mm"`, `w=cw - 5mm`, `h="0mm"`),
   - Bottom-right quarter circle (`x=x_right - 5mm`, `y="0mm"`, `w="5mm"`, `h="5mm"`): `<arc circular="1" startAngle="270" sweepAngle="90"><edge thickness="0.175mm"/></arc>`.
