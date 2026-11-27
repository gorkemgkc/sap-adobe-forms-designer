# SAP S/4HANA Public Cloud (ABAP Cloud & RAP) ADS Integration

All backend code for rendering, testing, or exposing `.xdp` templates MUST comply with **ABAP for Cloud Development** (Tier 1 Clean Core, C1-released APIs only, no Hungarian notation).

---

## 1. Verified C1 Released Classes & Interfaces

| Object | Type | Purpose |
| :--- | :--- | :--- |
| `CL_FP_FDP_SERVICES` | `CLAS` | Instantiates the Form Data Provider helper from a RAP Service Definition (`SRVD`). |
| `IF_FP_FDP_API` | `INTF` | Generates the `.xsd` schema (`get_xsd_v2`) for Adobe LiveCycle Designer *Data View* and serializes entity keys into XML (`read_to_xml_v2`). *(Prefer `*_v2` over deprecated `get_xsd` / `read_to_xml`.)* |
| `CL_FP_ADS_UTIL` | `CLAS` | Renders XML data + `.xdp` template into a PDF binary (`render_pdf`) or Print Queue format (`render_4_pq`). |

---

## 2. Extracting `.xsd` Schema & Sample XML from a RAP Service (`SRVD`)

To bind a form to an existing RAP Service Definition (e.g., `ZUI_DOCUMENT_FDP`), extract its `.xsd` schema and sample XML via an ADT `$TMP` snippet:

```abap
FINAL(fdp_api) = cl_fp_fdp_services=>get_instance(
  iv_service_definition = 'ZUI_DOCUMENT_FDP'
).

FINAL(xsd_binary) = fdp_api->get_xsd_v2( ).

FINAL(xml_binary) = fdp_api->read_to_xml_v2(
  it_select = VALUE #(
    ( name = 'DocumentId' value = '0000000001' )
  )
).

out->write( xco_cp=>xstring( xsd_binary )->as_string( xco_cp_character=>code_page->utf_8 )->value ).
out->write( |---XML---| ).
out->write( xco_cp=>xstring( xml_binary )->as_string( xco_cp_character=>code_page->utf_8 )->value ).
```

---

## 3. Live PDF Render Verification (`CL_FP_ADS_UTIL=>RENDER_PDF`)

```abap
FINAL(xml_data) = xco_cp=>string( sample_xml_text )->as_xstring(
  xco_cp_character=>code_page->utf_8
)->value.

FINAL(xdp_layout) = cl_web_http_utility=>decode_x_base64( base64_xdp_layout ).

TRY.
    cl_fp_ads_util=>render_pdf(
      EXPORTING
        iv_xml_data     = xml_data
        iv_xdp_layout   = xdp_layout
        iv_locale       = 'tr_TR'
        is_options      = VALUE #(
          embed_fonts = abap_true
          trace_level = 4
        )
      IMPORTING
        ev_pdf          = FINAL(pdf_binary)
        ev_pages        = FINAL(page_count)
        ev_trace_string = FINAL(ads_trace)
    ).

    out->write( |PAGES:{ page_count }| ).
    out->write( |TRACE:{ ads_trace }| ).
    out->write( |PDF_B64:{ cl_web_http_utility=>encode_x_base64( pdf_binary ) }| ).
  CATCH cx_fp_ads_util INTO FINAL(ads_error).
    out->write( |ADS_ERROR:{ ads_error->get_text( ) }| ).
ENDTRY.
```

---

## 4. Clean Core RAP Print Action Pattern

1. **Data Model:** Expose root and item CDS View Entities (`I_...` C1 views or custom `ZI_...` entities) in a dedicated form `SRVD`.
2. **Behavior Implementation (`BP_...`):**
   - Read keys via `READ ENTITIES OF ... IN LOCAL MODE`.
   - Call `cl_fp_fdp_services=>get_instance( ... )->read_to_xml_v2( ... )`.
   - Retrieve the `.xdp` template binary and invoke `cl_fp_ads_util=>render_pdf( iv_locale = 'tr_TR' ... )`.
   - Return `pdf_binary` (`application/pdf`) via stream property or print queue (`render_4_pq`).
