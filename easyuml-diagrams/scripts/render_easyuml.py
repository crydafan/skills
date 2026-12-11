#!/usr/bin/env python3
"""Render EasyUML-style class diagrams to .drawio (single + multi-page) and transparent .png."""

import argparse
import html
import json
import os
import subprocess
import tempfile
import xml.etree.ElementTree as ET

DEFAULT_CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def node_html(stereo: str, name: str, attrs: list[str], methods: list[str]) -> str:
    parts = []
    if stereo:
        parts.append(f'<div style="font-size:10px;color:#000;">{html.escape(stereo)}</div>')
    parts.append(f'<div style="font-weight:bold;font-size:12px;color:#000;">{html.escape(name)}</div>')
    header = "".join(parts)
    attrs_html = "<br/>".join(html.escape(a) for a in attrs) if attrs else "&nbsp;"
    methods_html = "<br/>".join(html.escape(m) for m in methods) if methods else "&nbsp;"
    return (
        f'<div style="text-align:center;padding:4px 6px;border-bottom:1px solid #000;">{header}</div>'
        f'<div style="text-align:left;padding:4px 6px;font-size:10px;border-bottom:1px solid #000;">{attrs_html}</div>'
        f'<div style="text-align:left;padding:4px 6px;font-size:10px;">{methods_html}</div>'
    )


def build_diagram_xml(diag: dict, width: int, height: int) -> ET.Element:
    diag_el = ET.Element("diagram", {"id": diag["id"], "name": diag.get("name", diag["id"])})
    model = ET.SubElement(diag_el, "mxGraphModel", {
        "dx": "1000", "dy": "600", "grid": "1", "gridSize": "10",
        "guides": "1", "tooltips": "1", "connect": "1", "arrows": "1",
        "fold": "1", "page": "1", "pageScale": "1",
        "pageWidth": str(width), "pageHeight": str(height),
    })
    root = ET.SubElement(model, "root")
    ET.SubElement(root, "mxCell", {"id": "0"})
    ET.SubElement(root, "mxCell", {"id": "1", "parent": "0"})

    for n in diag["nodes"]:
        val = node_html(n.get("stereotype", ""), n["name"], n.get("attrs", []), n.get("methods", []))
        style = (
            "rounded=0;whiteSpace=wrap;html=1;verticalAlign=top;"
            "fillColor=#ffffff;strokeColor=#000000;fontFamily=Arial;overflow=fill;"
        )
        cell = ET.SubElement(root, "mxCell", {
            "id": n["id"], "value": val, "style": style, "vertex": "1", "parent": "1"
        })
        ET.SubElement(cell, "mxGeometry", {
            "x": str(n["x"]), "y": str(n["y"]),
            "width": str(n["w"]), "height": str(n["h"]),
            "as": "geometry",
        })

    edge_styles = {
        "inherit": "endArrow=block;endFill=0;html=1;rounded=0;strokeColor=#000000;strokeWidth=1.2;",
        "impl": "dashed=1;endArrow=block;endFill=0;html=1;rounded=0;strokeColor=#000000;strokeWidth=1.2;",
        "assoc": "endArrow=open;endFill=0;html=1;rounded=0;strokeColor=#000000;strokeWidth=1.2;",
        "dep": "dashed=1;endArrow=open;endFill=0;html=1;rounded=0;strokeColor=#000000;strokeWidth=1.2;",
    }
    for idx, e in enumerate(diag.get("edges", []), 1):
        cell = ET.SubElement(root, "mxCell", {
            "id": f"e{idx}",
            "value": e.get("label", ""),
            "style": edge_styles[e["kind"]],
            "edge": "1",
            "parent": "1",
            "source": e["src"],
            "target": e["dst"],
        })
        ET.SubElement(cell, "mxGeometry", {"relative": "1", "as": "geometry"})
    return diag_el


def render_png_via_chrome(diag: dict, png_path: str, width: int, height: int, chrome_bin: str) -> None:
    node_map = {n["id"]: n for n in diag["nodes"]}
    svg_lines = []
    for e in diag.get("edges", []):
        s, d = node_map[e["src"]], node_map[e["dst"]]
        sx, sy, sw, sh = s["x"], s["y"], s["w"], s["h"]
        dx, dy, dw, dh = d["x"], d["y"], d["w"], d["h"]
        x1, y1 = sx + sw / 2, sy + sh / 2
        x2, y2 = dx + dw / 2, dy + dh / 2
        vx, vy = x2 - x1, y2 - y1
        length = (vx * vx + vy * vy) ** 0.5 or 1
        ux, uy = vx / length, vy / length

        tx = (dw / 2) / abs(ux) if abs(ux) > 1e-6 else 1e9
        ty = (dh / 2) / abs(uy) if abs(uy) > 1e-6 else 1e9
        t = min(tx, ty)
        ex, ey = x2 - ux * (t + 4), y2 - uy * (t + 4)

        sx_t = (sw / 2) / abs(ux) if abs(ux) > 1e-6 else 1e9
        sy_t = (sh / 2) / abs(uy) if abs(uy) > 1e-6 else 1e9
        st = min(sx_t, sy_t)
        bx, by = x1 + ux * st, y1 + uy * st

        kind = e["kind"]
        dash = 'stroke-dasharray="6,4"' if kind in ("impl", "dep") else ""
        marker = "url(#tri)" if kind in ("inherit", "impl") else "url(#arrow)"
        svg_lines.append(
            f'<line x1="{bx:.1f}" y1="{by:.1f}" x2="{ex:.1f}" y2="{ey:.1f}" '
            f'stroke="#000" stroke-width="1.2" {dash} marker-end="{marker}"/>'
        )
        label = e.get("label", "")
        if label:
            mx, my = (bx + ex) / 2, (by + ey) / 2
            bw = max(len(label) * 6.5 + 8, 30)
            svg_lines.append(
                f'<rect x="{mx - bw/2:.1f}" y="{my - 9:.1f}" width="{bw:.1f}" height="15" '
                f'fill="rgba(255,255,255,0.85)"/>'
            )
            svg_lines.append(
                f'<text x="{mx:.1f}" y="{my + 2:.1f}" text-anchor="middle" font-size="10.5" '
                f'fill="#000" font-family="Arial,Helvetica,sans-serif">{html.escape(label)}</text>'
            )

    boxes_html = []
    for n in diag["nodes"]:
        stereo = n.get("stereotype", "")
        stereo_div = f'<div class="stereo">{html.escape(stereo)}</div>' if stereo else ""
        attrs = n.get("attrs", [])
        methods = n.get("methods", [])
        attrs_div = "<br>".join(
            f'<span style="text-decoration:underline;">{html.escape(a)}</span>' if " static " in a else html.escape(a)
            for a in attrs
        ) if attrs else "&nbsp;"
        meth_div = "<br>".join(
            f'<span style="text-decoration:underline;">{html.escape(m)}</span>' if " static " in m else html.escape(m)
            for m in methods
        ) if methods else "&nbsp;"
        boxes_html.append(
            f'<div class="uml-box" style="left:{n["x"]}px;top:{n["y"]}px;width:{n["w"]}px;min-height:{n["h"]}px;">'
            f'<div class="uml-head">{stereo_div}<div class="uml-name">{html.escape(n["name"])}</div></div>'
            f'<div class="uml-sec">{attrs_div}</div>'
            f'<div class="uml-sec">{meth_div}</div>'
            f'</div>'
        )

    page_html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8"/>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{ width: {width}px; height: {height}px; background: transparent; font-family: Arial, Helvetica, sans-serif; position: relative; overflow: hidden; }}
  svg.edges {{ position: absolute; left: 0; top: 0; width: {width}px; height: {height}px; pointer-events: none; }}
  .uml-box {{ position: absolute; background: #ffffff; border: 1.2px solid #000000; }}
  .uml-head {{ text-align: center; padding: 5px 6px; border-bottom: 1px solid #000000; }}
  .stereo {{ font-size: 10.5px; color: #000000; }}
  .uml-name {{ font-size: 12px; font-weight: 700; color: #000000; }}
  .uml-sec {{ padding: 4px 6px; font-size: 10px; line-height: 1.35; color: #000000; border-bottom: 1px solid #000000; word-break: break-word; }}
  .uml-sec:last-child {{ border-bottom: none; }}
</style>
</head>
<body>
  <svg class="edges" viewBox="0 0 {width} {height}">
    <defs>
      <marker id="tri" viewBox="0 0 12 12" refX="10" refY="6" markerWidth="10" markerHeight="10" orient="auto-start-reverse">
        <path d="M 1 1 L 11 6 L 1 11 z" fill="#ffffff" stroke="#000000" stroke-width="1.2"/>
      </marker>
      <marker id="arrow" viewBox="0 0 12 12" refX="10" refY="6" markerWidth="9" markerHeight="9" orient="auto-start-reverse">
        <path d="M 2 2 L 10 6 L 2 10" fill="none" stroke="#000000" stroke-width="1.2"/>
      </marker>
    </defs>
    {"".join(svg_lines)}
  </svg>
  {"".join(boxes_html)}
</body>
</html>"""

    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tf:
        tf.write(page_html)
        html_path = tf.name
    try:
        subprocess.run([
            chrome_bin,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--default-background-color=00000000",
            f"--window-size={width},{height}",
            f"--screenshot={png_path}",
            f"file://{html_path}",
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    finally:
        os.unlink(html_path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Render EasyUML .drawio and transparent .png diagrams")
    parser.add_argument("spec", help="Path to JSON file with diagram definitions")
    parser.add_argument("--out-dir", required=True, help="Output directory")
    parser.add_argument("--combined-name", default="diagramas.drawio", help="Combined multi-page .drawio filename")
    parser.add_argument("--width", type=int, default=940, help="Canvas width in px")
    parser.add_argument("--height", type=int, default=540, help="Canvas height in px")
    parser.add_argument("--chrome", default=DEFAULT_CHROME, help="Path to Chrome executable")
    args = parser.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    with open(args.spec, "r", encoding="utf-8") as f:
        diagrams = json.load(f)

    combined_root = ET.Element("mxfile", {"host": "app.diagrams.net", "type": "device"})
    for diag in diagrams:
        diag_id = diag["id"]
        single_root = ET.Element("mxfile", {"host": "app.diagrams.net", "type": "device"})
        single_root.append(build_diagram_xml(diag, args.width, args.height))
        ET.ElementTree(single_root).write(
            os.path.join(args.out_dir, f"{diag_id}.drawio"),
            encoding="utf-8",
            xml_declaration=True,
        )
        combined_root.append(build_diagram_xml(diag, args.width, args.height))
        render_png_via_chrome(diag, os.path.join(args.out_dir, f"{diag_id}.png"), args.width, args.height, args.chrome)
        print(f"Rendered {diag_id}.drawio and {diag_id}.png")

    ET.ElementTree(combined_root).write(
        os.path.join(args.out_dir, args.combined_name),
        encoding="utf-8",
        xml_declaration=True,
    )
    print(f"Rendered {args.combined_name}")


if __name__ == "__main__":
    main()
