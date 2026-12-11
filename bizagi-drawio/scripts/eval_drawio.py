#!/usr/bin/env python3
"""
Eval script for Bizagi-style BPMN .drawio diagrams.
Checks XML validity, node & label overlaps, lane containment,
gateway port separation, and edge-to-event-label collisions.
Exit code 0 = PASS, 1 = FAIL.
"""

import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple


@dataclass
class Box:
    cell_id: str
    label: str
    parent: str
    x: float
    y: float
    w: float
    h: float
    style: str
    is_event: bool = False
    is_gateway: bool = False
    is_lane: bool = False
    is_pool: bool = False


def parse_style(style: str) -> Dict[str, str]:
    out = {}
    for part in style.split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            out[k.strip()] = v.strip()
        elif part.strip():
            out[part.strip()] = "1"
    return out


def estimate_bottom_label_box(b: Box) -> Optional[Tuple[float, float, float, float]]:
    st = parse_style(b.style)
    if st.get("verticalLabelPosition") != "bottom" or not b.label.strip():
        return None
    lines = [ln for ln in b.label.replace("&#xa;", "\n").splitlines() if ln.strip()]
    num_lines = max(1, len(lines))
    max_chars = max((len(ln) for ln in lines), default=8)
    lbl_w = max(b.w, min(130.0, max_chars * 5.8 + 10.0))
    lbl_h = num_lines * 13.5 + 6.0
    lx = b.x + (b.w - lbl_w) / 2.0
    ly = b.y + b.h + 2.0
    return (lx, ly, lx + lbl_w, ly + lbl_h)


def rects_overlap(a: Tuple[float, float, float, float], b: Tuple[float, float, float, float], pad: float = 4.0) -> bool:
    return not (a[2] + pad <= b[0] or b[2] + pad <= a[0] or a[3] + pad <= b[1] or b[3] + pad <= a[1])


def eval_drawio(path: str) -> List[str]:
    errors: List[str] = []
    try:
        tree = ET.parse(path)
    except Exception as e:
        return [f"XML_PARSE_ERROR: {e}"]

    root = tree.getroot()
    cells = root.findall(".//mxCell")

    boxes: Dict[str, Box] = {}
    edges: List[ET.Element] = []

    for c in cells:
        cid = c.attrib.get("id", "")
        style = c.attrib.get("style", "")
        parent = c.attrib.get("parent", "")
        val = c.attrib.get("value", "")
        geom = c.find("mxGeometry")

        if c.attrib.get("edge") == "1":
            edges.append(c)
            continue

        if c.attrib.get("vertex") == "1" and geom is not None:
            x = float(geom.attrib.get("x", 0))
            y = float(geom.attrib.get("y", 0))
            w = float(geom.attrib.get("width", 0))
            h = float(geom.attrib.get("height", 0))
            st = parse_style(style)
            is_swimlane = "swimlane" in st
            is_pool = is_swimlane and parent == "1"
            is_lane = is_swimlane and parent != "1"
            is_event = "ellipse" in st
            is_gateway = "rhombus" in st
            boxes[cid] = Box(
                cell_id=cid, label=val, parent=parent,
                x=x, y=y, w=w, h=h, style=style,
                is_event=is_event, is_gateway=is_gateway,
                is_lane=is_lane, is_pool=is_pool,
            )

    # 1. Lane containment (including bottom labels on events)
    for cid, b in boxes.items():
        if b.is_pool or b.is_lane:
            continue
        lane = boxes.get(b.parent)
        if lane and lane.is_lane:
            # Check main shape
            if b.x < 30:
                errors.append(f"LANE_LEFT_OVERFLOW: '{cid}' (x={b.x}) overlaps lane header (startSize=28).")
            if b.x + b.w > lane.w - 6:
                errors.append(f"LANE_RIGHT_OVERFLOW: '{cid}' (x+w={b.x+b.w}) exceeds lane '{lane.cell_id}' width ({lane.w}).")
            if b.y < 6:
                errors.append(f"LANE_TOP_OVERFLOW: '{cid}' (y={b.y}) too close to top of lane '{lane.cell_id}'.")
            if b.y + b.h > lane.h - 6:
                errors.append(f"LANE_BOTTOM_OVERFLOW: '{cid}' (y+h={b.y+b.h}) exceeds lane '{lane.cell_id}' height ({lane.h}).")

            # Check bottom label box
            lbl_box = estimate_bottom_label_box(b)
            if lbl_box:
                lx1, ly1, lx2, ly2 = lbl_box
                if ly2 > lane.h - 4:
                    errors.append(
                        f"LABEL_BOTTOM_OVERFLOW: Event '{cid}' label ('{b.label.splitlines()[0]}...') "
                        f"reaches y={ly2:.1f}, exceeding lane '{lane.cell_id}' height ({lane.h}). "
                        f"Move event higher or increase lane height."
                    )
                if lx2 > lane.w - 4:
                    errors.append(
                        f"LABEL_RIGHT_OVERFLOW: Event '{cid}' label reaches x={lx2:.1f}, exceeding lane '{lane.cell_id}' width ({lane.w})."
                    )

    # 2. Pairwise overlap between sibling nodes (including event bottom labels)
    by_lane: Dict[str, List[Box]] = {}
    for b in boxes.values():
        if not (b.is_pool or b.is_lane):
            by_lane.setdefault(b.parent, []).append(b)

    for lane_id, items in by_lane.items():
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                a, b = items[i], items[j]
                ra = (a.x, a.y, a.x + a.w, a.y + a.h)
                rb = (b.x, b.y, b.x + b.w, b.y + b.h)
                if rects_overlap(ra, rb, pad=6.0):
                    errors.append(f"NODE_OVERLAP: '{a.cell_id}' and '{b.cell_id}' overlap in '{lane_id}'.")
                la = estimate_bottom_label_box(a)
                lb = estimate_bottom_label_box(b)
                if la and rects_overlap(la, rb, pad=4.0):
                    errors.append(f"LABEL_NODE_OVERLAP: Bottom label of '{a.cell_id}' overlaps node '{b.cell_id}' in '{lane_id}'.")
                if lb and rects_overlap(lb, ra, pad=4.0):
                    errors.append(f"LABEL_NODE_OVERLAP: Bottom label of '{b.cell_id}' overlaps node '{a.cell_id}' in '{lane_id}'.")

    # Helper for absolute center coordinates
    def abs_pos(b: Box) -> Tuple[float, float]:
        ax, ay = b.x + b.w / 2.0, b.y + b.h / 2.0
        cur = boxes.get(b.parent)
        while cur:
            ax += cur.x
            ay += cur.y
            cur = boxes.get(cur.parent)
        return (ax, ay)

    # 3. Edge checks: valid refs, crooked horizontal edges, gateway ports, event bottom-label collision
    out_edges_by_source: Dict[str, List[ET.Element]] = {}
    in_edges_by_target: Dict[str, List[ET.Element]] = {}
    in_degree: Dict[str, int] = {}
    out_degree: Dict[str, int] = {}

    for e in edges:
        eid = e.attrib.get("id", "")
        src = e.attrib.get("source", "")
        tgt = e.attrib.get("target", "")
        st = parse_style(e.attrib.get("style", ""))

        if src not in boxes:
            errors.append(f"INVALID_EDGE_SOURCE: Edge '{eid}' source '{src}' not found.")
            continue
        if tgt not in boxes:
            errors.append(f"INVALID_EDGE_TARGET: Edge '{eid}' target '{tgt}' not found.")
            continue

        out_edges_by_source.setdefault(src, []).append(e)
        in_edges_by_target.setdefault(tgt, []).append(e)
        out_degree[src] = out_degree.get(src, 0) + 1
        in_degree[tgt] = in_degree.get(tgt, 0) + 1

        sb, tb = boxes[src], boxes[tgt]
        sx, sy = abs_pos(sb)
        tx, ty = abs_pos(tb)

        # Crooked horizontal edge check (same lane, nearly aligned vertically by 1..12 px)
        if sb.parent == tb.parent and tx > sx and 0.5 <= abs(sy - ty) <= 12.0:
            if st.get("exitY", "0.5") == "0.5" and st.get("entryY", "0.5") == "0.5":
                errors.append(
                    f"CROOKED_HORIZONTAL_EDGE: Edge '{eid}' ({src} -> {tgt}) is almost horizontal "
                    f"but centers differ by {abs(sy - ty):.1f}px (sy={sy:.1f}, ty={ty:.1f}). "
                    f"Align vertical centers so the arrow is perfectly straight."
                )

        # Event bottom-label collision check
        if tb.is_event and parse_style(tb.style).get("verticalLabelPosition") == "bottom":
            entry_y = st.get("entryY")
            if entry_y == "1" or (entry_y is None and sy > ty + 10):
                errors.append(
                    f"EDGE_CROSSES_EVENT_LABEL: Edge '{eid}' ({src} -> {tgt}) enters bottom of event '{tgt}', "
                    f"crossing its bottom label. Add explicit 'entryX=0;entryY=0.5;entryDx=0;entryDy=0;'."
                )

    # Gateway outgoing port checks
    for src, elist in out_edges_by_source.items():
        sb = boxes[src]
        if sb.is_gateway and len(elist) >= 2:
            sx, sy = abs_pos(sb)
            # Detect incoming directions to avoid exiting through the incoming vertex
            incoming_from_bottom = False
            for ie in in_edges_by_target.get(src, []):
                isb = boxes.get(ie.attrib.get("source", ""))
                if isb:
                    _, isy = abs_pos(isb)
                    if isy > sy + 20:
                        incoming_from_bottom = True

            ports = []
            for e in elist:
                eid = e.attrib.get("id", "")
                st = parse_style(e.attrib.get("style", ""))
                port = (st.get("exitX"), st.get("exitY"))
                if port == (None, None):
                    errors.append(
                        f"GATEWAY_MISSING_EXIT_PORT: Outgoing edge '{eid}' from gateway '{src}' "
                        f"has no explicit exitX/exitY."
                    )
                else:
                    if incoming_from_bottom and port == ("0.5", "1"):
                        errors.append(
                            f"GATEWAY_EXIT_COLLIDES_INCOMING: Edge '{eid}' exits bottom of gateway '{src}' "
                            f"where an incoming arrow enters. Use exitX=1;exitY=0.5; instead."
                        )
                    tb = boxes[e.attrib.get("target", "")]
                    _, ty = abs_pos(tb)
                    ports.append((eid, port, ty))

            # Allow sharing right vertex (1, 0.5) if one branch goes up and one goes down
            by_port: Dict[Tuple[Optional[str], Optional[str]], List[Tuple[str, float]]] = {}
            for eid, port, ty in ports:
                by_port.setdefault(port, []).append((eid, ty))
            for port, group in by_port.items():
                if len(group) == 2 and port == ("1", "0.5"):
                    ys = [g[1] for g in group]
                    if (ys[0] < sy and ys[1] > sy) or (ys[1] < sy and ys[0] > sy):
                        continue  # Clean upper/lower split from right vertex
                if len(group) >= 2:
                    eids = ", ".join(g[0] for g in group)
                    errors.append(
                        f"GATEWAY_SHARED_EXIT_PORT: Edges ({eids}) from gateway '{src}' "
                        f"share exit port {port} without an upper/lower split."
                    )

    # 4. Orphan check (skip text labels)
    for cid, b in boxes.items():
        if b.is_pool or b.is_lane:
            continue
        if "text" in parse_style(b.style):
            continue
        if in_degree.get(cid, 0) == 0 and out_degree.get(cid, 0) == 0:
            errors.append(f"ORPHAN_NODE: '{cid}' has no incoming or outgoing flows.")

    return errors


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 eval_drawio.py <diagram.drawio>")
        sys.exit(2)
    errs = eval_drawio(sys.argv[1])
    if errs:
        print(f"FAIL ({len(errs)} issues found in {sys.argv[1]}):")
        for err in errs:
            print(f"  - {err}")
        sys.exit(1)
    else:
        print(f"PASS: {sys.argv[1]} has 0 layout/overlap issues.")
        sys.exit(0)
