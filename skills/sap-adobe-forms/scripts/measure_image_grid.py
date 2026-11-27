#!/usr/bin/env python3
"""Overlay a calibrated millimeter grid (10mm major, 2mm minor) onto a form image for exact coordinate reading."""

from __future__ import annotations

import argparse
import base64
import html
import mimetypes
import pathlib

PRESETS: dict[str, tuple[float, float]] = {
    "a4-portrait": (210.0, 297.0),
    "a4-landscape": (297.0, 210.0),
    "a5-portrait": (148.0, 210.0),
    "label-100x150": (100.0, 150.0),
}


def build_grid_html(img_path: pathlib.Path, page_w: float, page_h: float) -> str:
    mime = mimetypes.guess_type(img_path.name)[0] or "image/png"
    b64 = base64.b64encode(img_path.read_bytes()).decode("ascii")

    v_lines: list[str] = []
    x = 0.0
    while x <= page_w + 0.01:
        ix = round(x)
        if abs(x - ix) < 0.05 and ix % 10 == 0:
            v_lines.append(
                f'<line x1="{x:g}" y1="0" x2="{x:g}" y2="{page_h:g}" stroke="rgba(220,38,38,0.45)" stroke-width="0.25"/>'
            )
            if ix > 0:
                v_lines.append(
                    f'<text x="{x + 0.5:g}" y="3.2" font-size="2.4" font-family="monospace" fill="#b91c1c">{ix}</text>'
                )
        else:
            v_lines.append(
                f'<line x1="{x:g}" y1="0" x2="{x:g}" y2="{page_h:g}" stroke="rgba(37,99,235,0.18)" stroke-width="0.12"/>'
            )
        x += 2.0

    h_lines: list[str] = []
    y = 0.0
    while y <= page_h + 0.01:
        iy = round(y)
        if abs(y - iy) < 0.05 and iy % 10 == 0:
            h_lines.append(
                f'<line x1="0" y1="{y:g}" x2="{page_w:g}" y2="{y:g}" stroke="rgba(220,38,38,0.45)" stroke-width="0.25"/>'
            )
            if iy > 0:
                h_lines.append(
                    f'<text x="0.8" y="{y - 0.6:g}" font-size="2.4" font-family="monospace" fill="#b91c1c">{iy}</text>'
                )
        else:
            h_lines.append(
                f'<line x1="0" y1="{y:g}" x2="{page_w:g}" y2="{y:g}" stroke="rgba(37,99,235,0.18)" stroke-width="0.12"/>'
            )
        y += 2.0

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"/>
  <title>Millimeter Grid — {html.escape(img_path.name)} ({page_w:g}x{page_h:g}mm)</title>
  <style>
    body {{ margin: 0; padding: 8mm; background: #1e293b; font-family: Arial, sans-serif; }}
    .sheet {{
      position: relative;
      width: {page_w:g}mm;
      height: {page_h:g}mm;
      margin: 0 auto;
      background: #ffffff;
      box-shadow: 0 4px 20px rgba(0,0,0,0.4);
    }}
    .sheet img {{
      width: 100%;
      height: 100%;
      object-fit: fill;
      display: block;
    }}
    .sheet svg {{
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
      pointer-events: none;
    }}
  </style>
</head>
<body>
  <div class="sheet">
    <img src="data:{html.escape(mime)};base64,{b64}" alt="Target Form"/>
    <svg viewBox="0 0 {page_w:g} {page_h:g}" preserveAspectRatio="none">
      {''.join(v_lines)}
      {''.join(h_lines)}
    </svg>
  </div>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a calibrated millimeter grid overlay HTML on an image.")
    parser.add_argument("image", help="Input PNG/JPG/WEBP screenshot path")
    parser.add_argument("--output", required=True, help="Output HTML file path")
    parser.add_argument("--preset", choices=sorted(PRESETS.keys()), default="a4-portrait")
    parser.add_argument("--width-mm", type=float, help="Custom page width in mm")
    parser.add_argument("--height-mm", type=float, help="Custom page height in mm")
    args = parser.parse_args()

    pw, ph = PRESETS[args.preset]
    if args.width_mm:
        pw = args.width_mm
    if args.height_mm:
        ph = args.height_mm

    img_path = pathlib.Path(args.image)
    out_path = pathlib.Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(build_grid_html(img_path, pw, ph), encoding="utf-8")
    print(f"Generated millimeter grid HTML ({pw:g}x{ph:g}mm): {out_path}")


if __name__ == "__main__":
    main()
