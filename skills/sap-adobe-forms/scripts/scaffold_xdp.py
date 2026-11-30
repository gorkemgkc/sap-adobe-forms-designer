#!/usr/bin/env python3
"""Scaffold a clean, Adobe LiveCycle Designer-compatible XFA 3.3 .xdp template (unbound or bound)."""

from __future__ import annotations

import argparse
import datetime as dt
import pathlib
import uuid
import xml.sax.saxutils as saxutils

PRESETS: dict[str, tuple[float, float, str, str]] = {
    "a4-portrait": (210.0, 297.0, "portrait", "a4"),
    "a4-landscape": (297.0, 210.0, "landscape", "a4"),
    "a5-portrait": (148.0, 210.0, "portrait", "a5"),
    "label-100x150": (100.0, 150.0, "portrait", "custom"),
}


def bind_xml(mode: str, ref: str, data_picture: str | None = None) -> str:
    pic = f"<picture>{data_picture}</picture>" if data_picture else ""
    if mode == "bound":
        return f'<bind match="dataRef" ref="{ref}">{pic}</bind>' if pic else f'<bind match="dataRef" ref="{ref}"/>'
    return f'<bind match="none">{pic}</bind>' if pic else '<bind match="none"/>'


def build_xdp(
    form_name: str,
    title: str,
    page_w: float,
    page_h: float,
    orientation: str,
    stock: str,
    margin_mm: float,
    header_mm: float,
    footer_mm: float,
    locale: str,
    mode: str,
) -> str:
    content_x = margin_mm
    content_y = margin_mm + header_mm
    content_w = round(page_w - 2 * margin_mm, 2)
    content_h = round(page_h - 2 * margin_mm - header_mm - footer_mm, 2)
    if content_w <= 20 or content_h <= 20:
        raise ValueError(
            f"Invalid contentArea dimensions ({content_w}mm x {content_h}mm); check margins/header/footer."
        )

    footer_y = round(content_y + content_h + 2.0, 2)
    footer_h = max(round(footer_mm - 2.0, 2), 6.0)
    header_h = max(round(header_mm - 2.0, 2), 10.0)

    left_card_w = round(content_w * 0.54, 2)
    right_card_x = round(left_card_w + 4.0, 2)
    right_card_w = round(content_w - right_card_x, 2)

    ratios = [0.07, 0.16, 0.35, 0.10, 0.15, 0.17]
    cols = [round(content_w * r, 2) for r in ratios[:-1]]
    cols.append(round(content_w - sum(cols), 2))
    col_widths_str = " ".join(f"{c:g}mm" for c in cols)

    totals_w = min(75.0, round(content_w * 0.45, 2))
    totals_x = round(content_w - totals_w, 2)

    esc_title = saxutils.escape(title)
    esc_name = saxutils.escape(form_name)
    now_iso = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    doc_uuid = str(uuid.uuid4())
    row_occur_min = "0" if mode == "bound" else "1"
    row_bind = '<bind match="dataRef" ref="$.Form.Items.Item[*]"/>' if mode == "bound" else '<bind match="none"/>'

    datasets_block = ""
    if mode == "bound":
        datasets_block = """
  <xfa:datasets xmlns:xfa="http://www.xfa.org/schema/xfa-data/1.0/">
    <xfa:data>
      <Form>
        <Header>
          <ReportDate>2026-01-15</ReportDate>
          <ReportTime>14:30:00</ReportTime>
          <CustomerName>SAMPLE INDUSTRIAL CORP.</CustomerName>
          <CustomerAddress>Industrial Zone 1st Ave. No: 10</CustomerAddress>
          <DocumentNumber>DOC-100001</DocumentNumber>
          <DocumentDate>2026-01-15</DocumentDate>
          <Currency>TRY</Currency>
        </Header>
        <Items>
          <Item>
            <ItemNo>10</ItemNo>
            <ProductCode>MAT-1001</ProductCode>
            <Description>Standard Structural Component A</Description>
            <Quantity>10</Quantity>
            <UnitPrice>250.00</UnitPrice>
            <NetAmount>2500.00</NetAmount>
          </Item>
        </Items>
        <Totals>
          <SubtotalAmount>2500.00</SubtotalAmount>
          <TaxAmount>500.00</TaxAmount>
          <GrossAmount>3000.00</GrossAmount>
        </Totals>
      </Form>
    </xfa:data>
  </xfa:datasets>
"""

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<?xfa generator="AdobeLiveCycleDesigner_V11.0" APIVersion="3.6.13295.0"?>
<xdp:xdp xmlns:xdp="http://ns.adobe.com/xdp/" timeStamp="{now_iso}" uuid="{doc_uuid}">
  <config xmlns="http://www.xfa.org/schema/xci/3.0/">
    <agent name="designer">
      <destination>pdf</destination>
      <pdf><fontInfo/></pdf>
    </agent>
    <present>
      <pdf>
        <version>1.7</version>
        <adobeExtensionLevel>8</adobeExtensionLevel>
        <renderPolicy>client</renderPolicy>
        <Creator>SAP Forms Service by Adobe</Creator>
        <fontInfo><embed>1</embed></fontInfo>
        <tagged>1</tagged>
      </pdf>
      <xdp><packets>*</packets></xdp>
      <destination>pdf</destination>
    </present>
  </config>

  <template xmlns="http://www.xfa.org/schema/xfa-template/3.3/">
    <subform name="{esc_name}" layout="tb" locale="{locale}" restoreState="auto">
      <bind match="none"/>
      <pageSet>
        <pageArea name="MasterPage1" id="MasterPage1">
          <medium stock="{stock}" short="{min(page_w, page_h):g}mm" long="{max(page_w, page_h):g}mm" orientation="{orientation}"/>
          <contentArea name="ContentArea1" x="{content_x:g}mm" y="{content_y:g}mm" w="{content_w:g}mm" h="{content_h:g}mm"/>

          <subform name="MasterHeader" layout="position" x="{margin_mm:g}mm" y="{margin_mm:g}mm" w="{content_w:g}mm" h="{header_h:g}mm">
            <bind match="none"/>
            <draw name="CompanyTitle" x="0mm" y="0mm" w="{round(content_w * 0.40, 2):g}mm" h="8mm">
              <ui><textEdit/></ui>
              <value><text>COMPANY NAME / LOGO</text></value>
              <font typeface="Arial" size="11pt" weight="bold"><fill><color value="25,45,85"/></fill></font>
              <para hAlign="left" vAlign="middle"/>
            </draw>
            <draw name="DocumentTitle" x="{round(content_w * 0.41, 2):g}mm" y="0mm" w="{round(content_w * 0.30, 2):g}mm" h="10mm">
              <ui><textEdit/></ui>
              <value><text>{esc_title}</text></value>
              <font typeface="Arial" size="13pt" weight="bold"><fill><color value="20,20,20"/></fill></font>
              <para hAlign="center" vAlign="middle"/>
            </draw>
            <draw name="LblReportDate" x="{round(content_w - 48, 2):g}mm" y="0mm" w="20mm" h="5mm">
              <ui><textEdit/></ui>
              <value><text>Date:</text></value>
              <font typeface="Arial" size="8pt" weight="bold"/>
              <para hAlign="right" vAlign="middle"/>
            </draw>
            <field name="ReportDate" x="{round(content_w - 27, 2):g}mm" y="0mm" w="27mm" h="5mm" access="readOnly">
              <ui><dateTimeEdit/></ui>
              <value><date/></value>
              <format><picture>date{{DD.MM.YYYY}}</picture></format>
              {bind_xml(mode, "$.Form.Header.ReportDate", "date{YYYY-MM-DD}")}
              <font typeface="Arial" size="8pt"/>
              <para hAlign="right" vAlign="middle"/>
            </field>
            <draw name="LblReportTime" x="{round(content_w - 48, 2):g}mm" y="5.5mm" w="20mm" h="5mm">
              <ui><textEdit/></ui>
              <value><text>Time:</text></value>
              <font typeface="Arial" size="8pt" weight="bold"/>
              <para hAlign="right" vAlign="middle"/>
            </draw>
            <field name="ReportTime" x="{round(content_w - 27, 2):g}mm" y="5.5mm" w="27mm" h="5mm" access="readOnly">
              <ui><dateTimeEdit/></ui>
              <value><time/></value>
              <format><picture>time{{HH:MM:SS}}</picture></format>
              {bind_xml(mode, "$.Form.Header.ReportTime", "time{HH:MM:SS}")}
              <font typeface="Arial" size="8pt"/>
              <para hAlign="right" vAlign="middle"/>
            </field>
            <draw name="HeaderDivider" x="0mm" y="{round(header_h - 1.5, 2):g}mm" w="{content_w:g}mm" h="0.5mm">
              <value><line slope="/"><edge thickness="0.4mm"><color value="25,45,85"/></edge></line></value>
            </draw>
          </subform>

          <subform name="MasterFooter" layout="position" x="{margin_mm:g}mm" y="{footer_y:g}mm" w="{content_w:g}mm" h="{footer_h:g}mm">
            <bind match="none"/>
            <draw name="FooterDivider" x="0mm" y="0mm" w="{content_w:g}mm" h="0.5mm">
              <value><line slope="/"><edge thickness="0.2mm"><color value="180,180,180"/></edge></line></value>
            </draw>
            <draw name="FooterNote" x="0mm" y="2mm" w="{round(content_w - 42, 2):g}mm" h="6mm">
              <ui><textEdit/></ui>
              <value><text>Generated via SAP Forms Service by Adobe</text></value>
              <font typeface="Arial" size="7.5pt"><fill><color value="100,100,100"/></fill></font>
              <para hAlign="left" vAlign="middle"/>
            </draw>
            <field name="CurrentPage" x="{round(content_w - 36, 2):g}mm" y="2mm" w="15mm" h="6mm" access="readOnly">
              <ui><numericEdit/></ui>
              <value><integer/></value>
              <format><picture>num{{zzz9}}</picture></format>
              <bind match="none"/>
              <font typeface="Arial" size="8pt"/>
              <para hAlign="right" vAlign="middle"/>
              <event activity="ready" ref="$layout" name="event__layout_ready">
                <script contentType="application/x-javascript" runAt="both">this.rawValue = xfa.layout.page(this);</script>
              </event>
            </field>
            <draw name="PageSlash" x="{round(content_w - 20, 2):g}mm" y="2mm" w="4mm" h="6mm">
              <ui><textEdit/></ui>
              <value><text>/</text></value>
              <font typeface="Arial" size="8pt"/>
              <para hAlign="center" vAlign="middle"/>
            </draw>
            <field name="TotalPages" x="{round(content_w - 15, 2):g}mm" y="2mm" w="15mm" h="6mm" access="readOnly">
              <ui><numericEdit/></ui>
              <value><integer/></value>
              <format><picture>num{{zzz9}}</picture></format>
              <bind match="none"/>
              <font typeface="Arial" size="8pt"/>
              <para hAlign="left" vAlign="middle"/>
              <event activity="ready" ref="$layout" name="event__layout_ready">
                <script contentType="application/x-javascript" runAt="both">this.rawValue = xfa.layout.pageCount();</script>
              </event>
            </field>
          </subform>
        </pageArea>
      </pageSet>

      <subform name="MainPage" layout="tb" w="{content_w:g}mm">
        <bind match="none"/>

        <subform name="DocumentHeader" layout="position" w="{content_w:g}mm" h="30mm">
          <bind match="none"/>
          <margin bottomInset="4mm"/>

          <subform name="CustomerBox" layout="position" x="0mm" y="0mm" w="{left_card_w:g}mm" h="28mm">
            <bind match="none"/>
            <border>
              <edge thickness="0.2mm"><color value="190,195,205"/></edge>
              <fill><color value="250,251,253"/></fill>
            </border>
            <draw name="CustomerBoxLabel" x="3mm" y="2mm" w="{round(left_card_w - 6, 2):g}mm" h="5mm">
              <ui><textEdit/></ui>
              <value><text>RECIPIENT / CUSTOMER</text></value>
              <font typeface="Arial" size="8pt" weight="bold"><fill><color value="25,45,85"/></fill></font>
            </draw>
            <field name="CustomerName" x="3mm" y="8mm" w="{round(left_card_w - 6, 2):g}mm" h="6mm" access="readOnly">
              <ui><textEdit/></ui>
              <value><text/></value>
              {bind_xml(mode, "$.Form.Header.CustomerName")}
              <font typeface="Arial" size="9.5pt" weight="bold"/>
            </field>
            <field name="CustomerAddress" x="3mm" y="14.5mm" w="{round(left_card_w - 6, 2):g}mm" h="11mm" access="readOnly">
              <ui><textEdit multiLine="1"/></ui>
              <value><text/></value>
              {bind_xml(mode, "$.Form.Header.CustomerAddress")}
              <font typeface="Arial" size="8.5pt"/>
            </field>
          </subform>

          <subform name="MetaBox" layout="position" x="{right_card_x:g}mm" y="0mm" w="{right_card_w:g}mm" h="28mm">
            <bind match="none"/>
            <border>
              <edge thickness="0.2mm"><color value="190,195,205"/></edge>
            </border>
            <draw name="LblDocNo" x="3mm" y="3mm" w="28mm" h="6mm">
              <ui><textEdit/></ui>
              <value><text>Document No:</text></value>
              <font typeface="Arial" size="8.5pt" weight="bold"/>
            </draw>
            <field name="DocumentNumber" x="32mm" y="3mm" w="{round(right_card_w - 35, 2):g}mm" h="6mm" access="readOnly">
              <ui><textEdit/></ui>
              <value><text/></value>
              {bind_xml(mode, "$.Form.Header.DocumentNumber")}
              <font typeface="Arial" size="8.5pt"/>
              <para hAlign="right"/>
            </field>
            <draw name="LblDocDate" x="3mm" y="10mm" w="28mm" h="6mm">
              <ui><textEdit/></ui>
              <value><text>Document Date:</text></value>
              <font typeface="Arial" size="8.5pt" weight="bold"/>
            </draw>
            <field name="DocumentDate" x="32mm" y="10mm" w="{round(right_card_w - 35, 2):g}mm" h="6mm" access="readOnly">
              <ui><dateTimeEdit/></ui>
              <value><date/></value>
              <format><picture>date{{DD.MM.YYYY}}</picture></format>
              {bind_xml(mode, "$.Form.Header.DocumentDate", "date{YYYY-MM-DD}")}
              <font typeface="Arial" size="8.5pt"/>
              <para hAlign="right"/>
            </field>
            <draw name="LblCurrency" x="3mm" y="17mm" w="28mm" h="6mm">
              <ui><textEdit/></ui>
              <value><text>Currency:</text></value>
              <font typeface="Arial" size="8.5pt" weight="bold"/>
            </draw>
            <field name="Currency" x="32mm" y="17mm" w="{round(right_card_w - 35, 2):g}mm" h="6mm" access="readOnly">
              <ui><textEdit/></ui>
              <value><text/></value>
              {bind_xml(mode, "$.Form.Header.Currency")}
              <font typeface="Arial" size="8.5pt"/>
              <para hAlign="right"/>
            </field>
          </subform>
        </subform>

        <subform name="ItemsTable" layout="table" columnWidths="{col_widths_str}">
          <bind match="none"/>
          <margin bottomInset="4mm"/>
          <overflow leader="HeaderRow"/>

          <subform name="HeaderRow" layout="row">
            <assist role="TH"/>
            <occur min="1" max="-1"/>
            <bind match="none"/>
            <draw name="ThPos" minH="8mm">
              <ui><textEdit/></ui>
              <value><text>Item</text></value>
              <font typeface="Arial" size="8.5pt" weight="bold"><fill><color value="255,255,255"/></fill></font>
              <para hAlign="center" vAlign="middle"/>
              <border><edge thickness="0.2mm"><color value="25,45,85"/></edge><fill><color value="25,45,85"/></fill></border>
            </draw>
            <draw name="ThMat" minH="8mm">
              <ui><textEdit/></ui>
              <value><text>Material</text></value>
              <font typeface="Arial" size="8.5pt" weight="bold"><fill><color value="255,255,255"/></fill></font>
              <para hAlign="left" vAlign="middle"/>
              <margin leftInset="1.5mm"/>
              <border><edge thickness="0.2mm"><color value="25,45,85"/></edge><fill><color value="25,45,85"/></fill></border>
            </draw>
            <draw name="ThDesc" minH="8mm">
              <ui><textEdit/></ui>
              <value><text>Description</text></value>
              <font typeface="Arial" size="8.5pt" weight="bold"><fill><color value="255,255,255"/></fill></font>
              <para hAlign="left" vAlign="middle"/>
              <margin leftInset="1.5mm"/>
              <border><edge thickness="0.2mm"><color value="25,45,85"/></edge><fill><color value="25,45,85"/></fill></border>
            </draw>
            <draw name="ThQty" minH="8mm">
              <ui><textEdit/></ui>
              <value><text>Quantity</text></value>
              <font typeface="Arial" size="8.5pt" weight="bold"><fill><color value="255,255,255"/></fill></font>
              <para hAlign="right" vAlign="middle"/>
              <margin rightInset="1.5mm"/>
              <border><edge thickness="0.2mm"><color value="25,45,85"/></edge><fill><color value="25,45,85"/></fill></border>
            </draw>
            <draw name="ThPrice" minH="8mm">
              <ui><textEdit/></ui>
              <value><text>Unit Price</text></value>
              <font typeface="Arial" size="8.5pt" weight="bold"><fill><color value="255,255,255"/></fill></font>
              <para hAlign="right" vAlign="middle"/>
              <margin rightInset="1.5mm"/>
              <border><edge thickness="0.2mm"><color value="25,45,85"/></edge><fill><color value="25,45,85"/></fill></border>
            </draw>
            <draw name="ThNet" minH="8mm">
              <ui><textEdit/></ui>
              <value><text>Net Amount</text></value>
              <font typeface="Arial" size="8.5pt" weight="bold"><fill><color value="255,255,255"/></fill></font>
              <para hAlign="right" vAlign="middle"/>
              <margin rightInset="1.5mm"/>
              <border><edge thickness="0.2mm"><color value="25,45,85"/></edge><fill><color value="25,45,85"/></fill></border>
            </draw>
          </subform>

          <subform name="ItemRow" layout="row">
            <occur min="{row_occur_min}" max="-1"/>
            {row_bind}
            <keep intact="contentArea"/>
            <field name="ItemNo" minH="7mm" access="readOnly">
              <ui><textEdit/></ui>
              <value><text/></value>
              {bind_xml(mode, "$.ItemNo")}
              <font typeface="Arial" size="8.5pt"/>
              <para hAlign="center" vAlign="middle"/>
              <border><edge thickness="0.15mm"><color value="210,215,220"/></edge></border>
            </field>
            <field name="ProductCode" minH="7mm" access="readOnly">
              <ui><textEdit/></ui>
              <value><text/></value>
              {bind_xml(mode, "$.ProductCode")}
              <font typeface="Arial" size="8.5pt"/>
              <para hAlign="left" vAlign="middle"/>
              <margin leftInset="1.5mm"/>
              <border><edge thickness="0.15mm"><color value="210,215,220"/></edge></border>
            </field>
            <field name="Description" minH="7mm" access="readOnly">
              <ui><textEdit multiLine="1"/></ui>
              <value><text/></value>
              {bind_xml(mode, "$.Description")}
              <font typeface="Arial" size="8.5pt"/>
              <para hAlign="left" vAlign="middle"/>
              <margin leftInset="1.5mm" rightInset="1.5mm"/>
              <border><edge thickness="0.15mm"><color value="210,215,220"/></edge></border>
            </field>
            <field name="Quantity" minH="7mm" access="readOnly">
              <ui><numericEdit/></ui>
              <value><decimal/></value>
              <format><picture>num{{z,zzz,zz9.###}}</picture></format>
              {bind_xml(mode, "$.Quantity")}
              <font typeface="Arial" size="8.5pt"/>
              <para hAlign="right" vAlign="middle"/>
              <margin rightInset="1.5mm"/>
              <border><edge thickness="0.15mm"><color value="210,215,220"/></edge></border>
            </field>
            <field name="UnitPrice" minH="7mm" access="readOnly">
              <ui><numericEdit/></ui>
              <value><decimal/></value>
              <format><picture>num{{z,zzz,zz9.99}}</picture></format>
              {bind_xml(mode, "$.UnitPrice")}
              <font typeface="Arial" size="8.5pt"/>
              <para hAlign="right" vAlign="middle"/>
              <margin rightInset="1.5mm"/>
              <border><edge thickness="0.15mm"><color value="210,215,220"/></edge></border>
            </field>
            <field name="NetAmount" minH="7mm" access="readOnly">
              <ui><numericEdit/></ui>
              <value><decimal/></value>
              <format><picture>num{{z,zzz,zz9.99}}</picture></format>
              {bind_xml(mode, "$.NetAmount")}
              <font typeface="Arial" size="8.5pt" weight="bold"/>
              <para hAlign="right" vAlign="middle"/>
              <margin rightInset="1.5mm"/>
              <border><edge thickness="0.15mm"><color value="210,215,220"/></edge></border>
            </field>
          </subform>
        </subform>

        <subform name="TotalsContainer" layout="position" w="{content_w:g}mm" h="24mm">
          <bind match="none"/>
          <keep intact="contentArea"/>
          <subform name="TotalsBox" layout="position" x="{totals_x:g}mm" y="0mm" w="{totals_w:g}mm" h="23mm">
            <bind match="none"/>
            <border>
              <edge thickness="0.2mm"><color value="190,195,205"/></edge>
              <fill><color value="246,248,252"/></fill>
            </border>
            <draw name="LblSubtotal" x="3mm" y="2mm" w="34mm" h="6mm">
              <ui><textEdit/></ui>
              <value><text>Subtotal:</text></value>
              <font typeface="Arial" size="8.5pt"/>
            </draw>
            <field name="SubtotalAmount" x="38mm" y="2mm" w="{round(totals_w - 41, 2):g}mm" h="6mm" access="readOnly">
              <ui><numericEdit/></ui>
              <value><decimal/></value>
              <format><picture>num{{z,zzz,zz9.99}}</picture></format>
              {bind_xml(mode, "$.Form.Totals.SubtotalAmount")}
              <font typeface="Arial" size="8.5pt"/>
              <para hAlign="right"/>
            </field>
            <draw name="LblTax" x="3mm" y="8.5mm" w="34mm" h="6mm">
              <ui><textEdit/></ui>
              <value><text>Tax:</text></value>
              <font typeface="Arial" size="8.5pt"/>
            </draw>
            <field name="TaxAmount" x="38mm" y="8.5mm" w="{round(totals_w - 41, 2):g}mm" h="6mm" access="readOnly">
              <ui><numericEdit/></ui>
              <value><decimal/></value>
              <format><picture>num{{z,zzz,zz9.99}}</picture></format>
              {bind_xml(mode, "$.Form.Totals.TaxAmount")}
              <font typeface="Arial" size="8.5pt"/>
              <para hAlign="right"/>
            </field>
            <draw name="LblGrandTotal" x="3mm" y="15.5mm" w="34mm" h="6.5mm">
              <ui><textEdit/></ui>
              <value><text>GRAND TOTAL:</text></value>
              <font typeface="Arial" size="9pt" weight="bold"><fill><color value="25,45,85"/></fill></font>
            </draw>
            <field name="GrossAmount" x="38mm" y="15.5mm" w="{round(totals_w - 41, 2):g}mm" h="6.5mm" access="readOnly">
              <ui><numericEdit/></ui>
              <value><decimal/></value>
              <format><picture>num{{z,zzz,zz9.99}}</picture></format>
              {bind_xml(mode, "$.Form.Totals.GrossAmount")}
              <font typeface="Arial" size="9pt" weight="bold"><fill><color value="25,45,85"/></fill></font>
              <para hAlign="right"/>
            </field>
          </subform>
        </subform>
      </subform>
    </subform>
  </template>
{datasets_block}
  <localeSet xmlns="http://www.xfa.org/schema/xfa-locale-set/2.7/">
    <locale name="tr_TR" desc="Turkish (Turkey)">
      <calendarSymbols name="gregorian">
        <monthNames>
          <month>Ocak</month><month>Şubat</month><month>Mart</month><month>Nisan</month>
          <month>Mayıs</month><month>Haziran</month><month>Temmuz</month><month>Ağustos</month>
          <month>Eylül</month><month>Ekim</month><month>Kasım</month><month>Aralık</month>
        </monthNames>
        <monthNames abbr="1">
          <month>Oca</month><month>Şub</month><month>Mar</month><month>Nis</month>
          <month>May</month><month>Haz</month><month>Tem</month><month>Ağu</month>
          <month>Eyl</month><month>Eki</month><month>Kas</month><month>Ara</month>
        </monthNames>
        <dayNames>
          <day>Pazar</day><day>Pazartesi</day><day>Salı</day><day>Çarşamba</day>
          <day>Perşembe</day><day>Cuma</day><day>Cumartesi</day>
        </dayNames>
        <dayNames abbr="1">
          <day>Paz</day><day>Pzt</day><day>Sal</day><day>Çar</day>
          <day>Per</day><day>Cum</day><day>Cmt</day>
        </dayNames>
        <meridiemNames><meridiem>ÖÖ</meridiem><meridiem>ÖS</meridiem></meridiemNames>
        <eraNames><era>MÖ</era><era>MS</era></eraNames>
      </calendarSymbols>
      <datePatterns>
        <datePattern name="full">DD MMMM YYYY EEEE</datePattern>
        <datePattern name="long">DD MMMM YYYY</datePattern>
        <datePattern name="med">DD.MM.YYYY</datePattern>
        <datePattern name="short">DD.MM.YYYY</datePattern>
      </datePatterns>
      <timePatterns>
        <timePattern name="full">HH:MM:SS Z</timePattern>
        <timePattern name="long">HH:MM:SS Z</timePattern>
        <timePattern name="med">HH:MM:SS</timePattern>
        <timePattern name="short">HH:MM</timePattern>
      </timePatterns>
      <dateTimeSymbols>GyMdkHmsSEDFwWahKzZ</dateTimeSymbols>
      <numberPatterns>
        <numberPattern name="numeric">z,zzz,zz9.###</numberPattern>
        <numberPattern name="currency">$ z,zzz,zz9.99</numberPattern>
        <numberPattern name="percent">z,zzz,zz9%</numberPattern>
      </numberPatterns>
      <numberSymbols>
        <numberSymbol name="decimal">,</numberSymbol>
        <numberSymbol name="grouping">.</numberSymbol>
        <numberSymbol name="percent">%</numberSymbol>
        <numberSymbol name="minus">-</numberSymbol>
        <numberSymbol name="zero">0</numberSymbol>
      </numberSymbols>
      <currencySymbols>
        <currencySymbol name="symbol">₺</currencySymbol>
        <currencySymbol name="isoname">TRY</currencySymbol>
        <currencySymbol name="decimal">,</currencySymbol>
      </currencySymbols>
    </locale>
  </localeSet>
</xdp:xdp>
"""


def build_default_xsd() -> str:
    return """<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">
  <xs:element name="Form">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="Header">
          <xs:complexType>
            <xs:sequence>
              <xs:element name="ReportDate" type="xs:date" minOccurs="0"/>
              <xs:element name="ReportTime" type="xs:time" minOccurs="0"/>
              <xs:element name="CustomerName" type="xs:string" minOccurs="0"/>
              <xs:element name="CustomerAddress" type="xs:string" minOccurs="0"/>
              <xs:element name="DocumentNumber" type="xs:string" minOccurs="0"/>
              <xs:element name="DocumentDate" type="xs:date" minOccurs="0"/>
              <xs:element name="Currency" type="xs:string" minOccurs="0"/>
            </xs:sequence>
          </xs:complexType>
        </xs:element>
        <xs:element name="Items">
          <xs:complexType>
            <xs:sequence>
              <xs:element name="Item" minOccurs="0" maxOccurs="unbounded">
                <xs:complexType>
                  <xs:sequence>
                    <xs:element name="ItemNo" type="xs:string" minOccurs="0"/>
                    <xs:element name="ProductCode" type="xs:string" minOccurs="0"/>
                    <xs:element name="Description" type="xs:string" minOccurs="0"/>
                    <xs:element name="Quantity" type="xs:decimal" minOccurs="0"/>
                    <xs:element name="UnitPrice" type="xs:decimal" minOccurs="0"/>
                    <xs:element name="NetAmount" type="xs:decimal" minOccurs="0"/>
                  </xs:sequence>
                </xs:complexType>
              </xs:element>
            </xs:sequence>
          </xs:complexType>
        </xs:element>
        <xs:element name="Totals">
          <xs:complexType>
            <xs:sequence>
              <xs:element name="SubtotalAmount" type="xs:decimal" minOccurs="0"/>
              <xs:element name="TaxAmount" type="xs:decimal" minOccurs="0"/>
              <xs:element name="GrossAmount" type="xs:decimal" minOccurs="0"/>
            </xs:sequence>
          </xs:complexType>
        </xs:element>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Scaffold an XFA 3.3 .xdp form template.")
    parser.add_argument("--output", required=True, help="Output .xdp file path")
    parser.add_argument("--form-name", default="ZFORM_DOCUMENT", help="Root subform technical name")
    parser.add_argument("--title", default="DOCUMENT TITLE", help="Header document title")
    parser.add_argument("--mode", choices=["unbound", "bound"], default="unbound", help="unbound (default) or bound")
    parser.add_argument("--preset", choices=sorted(PRESETS.keys()), default="a4-portrait", help="Paper size preset")
    parser.add_argument("--width-mm", type=float, help="Custom page width in mm")
    parser.add_argument("--height-mm", type=float, help="Custom page height in mm")
    parser.add_argument("--margin-mm", type=float, default=10.0, help="Outer page margin in mm")
    parser.add_argument("--header-mm", type=float, default=26.0, help="Master page header height in mm")
    parser.add_argument("--footer-mm", type=float, default=16.0, help="Master page footer height in mm")
    parser.add_argument("--locale", default="tr_TR", help="Form locale (default: tr_TR)")
    parser.add_argument("--xsd", help="Optional output path for matching .xsd schema")
    args = parser.parse_args()

    preset_w, preset_h, orientation, stock = PRESETS[args.preset]
    page_w = args.width_mm if args.width_mm else preset_w
    page_h = args.height_mm if args.height_mm else preset_h
    if args.width_mm or args.height_mm:
        orientation = "landscape" if page_w > page_h else "portrait"
        stock = "custom"

    out_path = pathlib.Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    xdp_text = build_xdp(
        form_name=args.form_name,
        title=args.title,
        page_w=page_w,
        page_h=page_h,
        orientation=orientation,
        stock=stock,
        margin_mm=args.margin_mm,
        header_mm=args.header_mm,
        footer_mm=args.footer_mm,
        locale=args.locale,
        mode=args.mode,
    )
    out_path.write_text(xdp_text, encoding="utf-8")
    print(f"Created XDP ({args.mode}): {out_path}")

    if args.xsd:
        xsd_path = pathlib.Path(args.xsd)
        xsd_path.parent.mkdir(parents=True, exist_ok=True)
        xsd_path.write_text(build_default_xsd(), encoding="utf-8")
        print(f"Created XSD: {xsd_path}")


if __name__ == "__main__":
    main()
