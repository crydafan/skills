#!/usr/bin/env python3
"""
Renders a .drawio XML file to a crisp 2x PNG using the EXACT draw.io engine:
1. draw.io Desktop CLI if installed locally.
2. Otherwise, draw.io's official viewer-static.min.js (mxGraph) in headless Chrome,
   producing a pixel-identical render to draw.io / app.diagrams.net.

Usage: python3 render_drawio_png.py <input.drawio> [output.png]
"""

import html
import json
import os
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET


def try_drawio_cli(inp: str, outp: str) -> bool:
    candidates = [
        shutil.which("drawio"),
        "/Applications/draw.io.app/Contents/MacOS/draw.io",
    ]
    for c in candidates:
        if c and os.path.exists(c):
            res = subprocess.run(
                [c, "-x", "-f", "png", "-s", "2", "--border", "16", "-o", outp, inp],
                capture_output=True,
            )
            if res.returncode == 0 and os.path.exists(outp):
                return True
    return False


def get_canvas_size(inp: str):
    tree = ET.parse(inp)
    root = tree.getroot()
    mgm = root.find(".//mxGraphModel")
    w = int(float(mgm.attrib.get("pageWidth", 1600))) if mgm is not None else 1600
    h = int(float(mgm.attrib.get("pageHeight", 700))) if mgm is not None else 700
    return w, h


def render_with_drawio_viewer(inp: str, outp: str):
    import http.server
    import socketserver
    import threading

    chrome = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    if not os.path.exists(chrome):
        raise RuntimeError("Neither draw.io CLI nor Google Chrome found.")

    with open(inp, "r", encoding="utf-8") as f:
        xml_str = f.read()

    w, h = get_canvas_size(inp)
    config = {
        "highlight": "#0000ff",
        "nav": False,
        "resize": True,
        "xml": xml_str,
    }
    data_attr = html.escape(json.dumps(config), quote=True)

    page_html = f"""<!doctype html>
<html>
<head>
<meta charset="utf-8" />
<style>
  html, body {{
    margin: 0;
    padding: 16px;
    background: #ffffff;
  }}
</style>
</head>
<body>
  <div class="mxgraph" style="max-width:none;border:none;" data-mxgraph="{data_attr}"></div>
  <script src="/viewer-static.min.js"></script>
</body>
</html>"""

    script_dir = os.path.dirname(os.path.abspath(__file__))

    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=script_dir, **kwargs)
        def do_GET(self):
            if self.path == "/" or self.path == "/index.html":
                data = page_html.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            else:
                super().do_GET()
        def log_message(self, *args):
            pass

    httpd = socketserver.TCPServer(("127.0.0.1", 0), Handler)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()

    try:
        subprocess.run(
            [
                chrome,
                "--headless=new",
                "--disable-gpu",
                "--hide-scrollbars",
                "--force-device-scale-factor=2",
                "--virtual-time-budget=6000",
                f"--window-size={w + 40},{h + 40}",
                f"--screenshot={outp}",
                f"http://127.0.0.1:{port}/index.html",
            ],
            check=True,
            capture_output=True,
        )
    finally:
        httpd.shutdown()
        httpd.server_close()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 render_drawio_png.py <input.drawio> [output.png]")
        sys.exit(2)
    inp = os.path.abspath(sys.argv[1])
    outp = os.path.abspath(sys.argv[2]) if len(sys.argv) >= 3 else os.path.splitext(inp)[0] + ".png"
    if try_drawio_cli(inp, outp):
        print(f"PNG exported via draw.io CLI: {outp}")
    else:
        render_with_drawio_viewer(inp, outp)
        print(f"PNG rendered via draw.io official engine (2x): {outp}")
