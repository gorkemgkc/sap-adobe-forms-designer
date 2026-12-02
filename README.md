# SAP Adobe Forms (`.xdp` / XFA 3.3) Designer Plugin & Skill

An agentic **SAP Adobe LiveCycle Designer (`.xdp` / XFA 3.3)** plugin and universal `SKILL.md` toolkit that converts document screenshots, PDF mockups, or SAP RAP Service Definitions (`SRVD`) into millimeter-accurate, geometry-validated `.xdp` templates for **SAP S/4HANA Cloud (Public & Private Edition)** and **SAP Forms Service by Adobe (ADS)**.

---

## Key Features (Özellikler)

- **Screenshot / PDF to `.xdp` Conversion:** Extracts paper geometry, repeating Master Page headers/footers, flowed (`layout="tb"`) multi-page body sections, and fixed-width XFA tables (`layout="table"` + `columnWidths`).
- **Two Authoring Modes (`unbound` & `bound`):**
  - **`unbound` (Default):** Produces clean `<field>` hierarchies with empty default values (`<bind match="none"/>`) and preconfigured SAP `Date`, `Time`, and `Decimal` patterns — ready for 1-click drag-and-drop binding in Adobe LiveCycle Designer or `SFP`.
  - **`bound`:** Binds fields directly to an `.xsd` schema or a live SAP RAP Form Data Provider (`CL_FP_FDP_SERVICES` -> `get_xsd_v2`).
- **Deterministic XFA Linter (`validate_xdp.py`):** Catches `contentArea` overflows, Master Page collisions, sibling bounding-box overlaps, `columnWidths` / `colSpan` mismatches, invalid XFA 3.3 enums (such as `layout="positioned"` vs `layout="position"`), fixed-height or tight-inset bordered fields (`minH` / `leftInset`), `form:ready` pagination script bugs, unwrapped `<field><script>` tags, non-empty default field values, missing `DATS`/`TIMS` patterns, mixed document typefaces, and non-ADS-safe fonts before opening LiveCycle Designer.
- **Reverse-Engineering Inspector (`inspect_xdp.py`):** Summarizes existing 10,000+ line SAP `.xdp` templates (such as `SOMU_FORM_MASTER_A4`) and `.xsd` schemas into compact JSON blueprints without flooding LLM context.
- **Millimeter Ruler Grid (`measure_image_grid.py`) & 1:1 Offline Preview (`render_xdp_preview.py`):** Overlays a calibrated millimeter grid onto target screenshots for exact coordinate reading and renders `.xdp` files into 1:1 print-accurate HTML previews offline.
- **ABAP Cloud / Clean Core Ready:** Includes verified patterns for C1-released `CL_FP_FDP_SERVICES` (`get_xsd_v2`, `read_to_xml_v2`) and `CL_FP_ADS_UTIL=>RENDER_PDF`.

---

## Installation (Kurulum)

### Option 1: Antigravity Plugin (Global)

Clone directly into your global plugins folder:

```bash
git clone https://github.com/GorkemUS/sap-adobe-forms-designer.git ~/.gemini/config/plugins/sap-adobe-forms-designer
```

### Option 2: Standalone Skill (Workspace / Claude Code / Cursor)

Copy `skills/sap-adobe-forms` into your agent's skill directory:

- **Workspace:** `<project>/.agents/skills/sap-adobe-forms`
- **Global Skill:** `~/.gemini/config/skills/sap-adobe-forms` or `~/.claude/skills/sap-adobe-forms`

> **Requirements:** Python 3.10+ (uses Python standard library only — zero external `pip` packages required).

---

## Included CLI Utilities

| Script | Purpose |
| :--- | :--- |
| `scripts/scaffold_xdp.py` | Generate clean A4 Portrait, A4 Landscape, A5, or Label `.xdp` starter templates (`--mode unbound\|bound`). |
| `scripts/validate_xdp.py` | Validate XML encoding, XFA 3.3 geometry, table column sums, empty defaults, patterns, and ADS-safe fonts. |
| `scripts/inspect_xdp.py` | Extract compact hierarchy, binding, and `.xsd` summaries from existing SAP `.xdp` templates. |
| `scripts/measure_image_grid.py` | Overlay a `10mm` / `2mm` calibrated ruler grid onto a target form image for exact millimeter measurement. |
| `scripts/render_xdp_preview.py` | Render an `.xdp` file into a 1:1 millimeter-accurate HTML sheet for visual side-by-side verification. |

---

## License

MIT
