---
name: bizagi-drawio
description: >-
  Creates BPMN 2.0 process diagrams in draw.io (.drawio XML) replicating the exact
  visual style of Bizagi Modeler (Pools, Lanes, green Start events, red End events,
  light-blue rounded Tasks, yellow XOR/AND/OR Gateways, sequence/message flows, and
  artifacts). Use whenever the user asks to create, convert, or edit a Bizagi-style
  BPMN diagram in draw.io.
---

# Bizagi-Style BPMN 2.0 Diagrams in draw.io

Generate valid `.drawio` XML files that visually match **Bizagi Modeler** (as taught in BPMN 2.0 / Gestión de Procesos) and open cleanly in draw.io Desktop or `app.diagrams.net` with zero overlapping elements.

---

## 1. Visual Style Reference (Bizagi Modeler Palette)

Use these exact `style` strings on `<mxCell>` elements:

| BPMN Element | Size (W × H) | draw.io `style` |
| :--- | :--- | :--- |
| **Pool** (Process container) | Auto W × Sum(Lanes) | `swimlane;horizontal=0;startSize=32;fillColor=#EBF1F6;strokeColor=#4A6FA5;strokeWidth=1.5;fontStyle=1;fontSize=12;fontColor=#1B365D;collapsible=0;` |
| **Lane** (Role / Area) | `PoolW - 32` × `150` | `swimlane;horizontal=0;startSize=28;fillColor=#FFFFFF;strokeColor=#7B96B8;strokeWidth=1;fontStyle=1;fontSize=11;fontColor=#1B365D;collapsible=0;` |
| **Start Event** (Inicio) | `36 × 36` | `ellipse;whiteSpace=wrap;html=1;aspect=fixed;fillColor=#D5E8D4;strokeColor=#4D9900;strokeWidth=2;fontSize=9;fontColor=#1B365D;verticalLabelPosition=bottom;verticalAlign=top;` |
| **Intermediate Event** (Timer / Msg) | `36 × 36` | `ellipse;shape=doubleEllipse;whiteSpace=wrap;html=1;aspect=fixed;fillColor=#FFF2CC;strokeColor=#D6B656;strokeWidth=1.5;fontSize=9;fontColor=#1B365D;verticalLabelPosition=bottom;verticalAlign=top;` |
| **End Event** (Fin) | `36 × 36` | `ellipse;whiteSpace=wrap;html=1;aspect=fixed;fillColor=#F8CECC;strokeColor=#B85450;strokeWidth=3.5;fontSize=9;fontColor=#1B365D;verticalLabelPosition=bottom;verticalAlign=top;` |
| **Task** (Actividad) | `130 × 56` | `rounded=1;whiteSpace=wrap;html=1;arcSize=16;fillColor=#EBF3FC;strokeColor=#4A7EBB;strokeWidth=1.5;fontSize=10;fontColor=#1B365D;` |
| **Gateway XOR** (`X`) | `44 × 44` | `rhombus;whiteSpace=wrap;html=1;fillColor=#FFF2CC;strokeColor=#D6B656;strokeWidth=1.5;fontSize=14;fontStyle=1;fontColor=#8A6D00;` |
| **Gateway AND** (`+`) | `44 × 44` | Same as XOR, set `value="+"` |
| **Gateway OR** (`O`) | `44 × 44` | Same as XOR, set `value="O"` |
| **Gateway Label** (Question) | `110 × 28` | `text;html=1;align=center;verticalAlign=middle;whiteSpace=wrap;fontSize=9;fontStyle=2;fontColor=#333333;strokeColor=none;fillColor=none;` |
| **Data Object** (Documento) | `36 × 46` | `shape=note;whiteSpace=wrap;html=1;size=12;fillColor=#FFFFFF;strokeColor=#666666;fontSize=9;fontColor=#333333;verticalLabelPosition=bottom;verticalAlign=top;` |
| **Annotation** (Nota) | `130 × 44` | `shape=partialRectangle;top=0;right=0;bottom=0;left=1;whiteSpace=wrap;html=1;fillColor=none;strokeColor=#666666;align=left;spacingLeft=6;fontSize=9;fontColor=#444444;` |
| **Sequence Flow** (Arrow) | Edge | `edgeStyle=orthogonalEdgeStyle;rounded=1;orthogonalLoop=1;jettySize=auto;html=1;strokeColor=#333333;strokeWidth=1.3;endArrow=block;endFill=1;fontSize=9;fontColor=#1B365D;` |
| **Message Flow** (Between Pools) | Edge | `edgeStyle=orthogonalEdgeStyle;rounded=1;dashed=1;dashPattern=6 4;html=1;strokeColor=#4A7EBB;strokeWidth=1.2;startArrow=oval;startFill=0;endArrow=open;endFill=0;fontSize=9;` |

---

## 2. Layout & Coordinate Rules (Zero Overlap)

1. **Parent-child coordinates:**
   - The **Pool** has `parent="1"`, positioned at `x="40" y="40"`.
   - Each **Lane** has `parent="pool_1"`, positioned at `x="32"` (after the Pool's 32 px title bar) and `y="0"`, `y="150"`, `y="300"`, etc.
   - Every **Event, Task, Gateway, and Label** inside a role has `parent="lane_X"`, with `x` and `y` **relative to that Lane's top-left corner**.
   - All **Sequence Flow edges** have `parent="1"` (or `parent="pool_1"`) so cross-lane arrows route cleanly.
2. **Column grid (left-to-right):**
   - Start at `x = 60` inside the lane (leaves margin after the 28 px lane header).
   - Advance each logical step by **180–200 px** (`x = 60, 240, 430, 620, 810, ...`).
   - Center tasks vertically in a `150 px` lane: `y = 47` for Tasks (`56 px` tall), `y = 57` for Events (`36 px`), `y = 53` for Gateways (`44 px`).
   - Place **Gateway question labels** directly above (`y = 20`) or below (`y = 102`) the diamond so arrows never cross the text.
3. **Loops / Reprocesses:**
   - For backward arrows (e.g., `"No"` returning to an earlier task), add explicit `<Array as="points">` waypoints routed at `y = 15` (top of lane) or `y = 135` (bottom of lane) to avoid crossing task boxes.
4. **Canvas sizing:**
   - Set `PoolW = last_x + 220` and `PoolH = num_lanes * 150`.
   - Set `pageWidth` and `pageHeight` on `<mxGraphModel>` slightly larger than the Pool (e.g., `PoolW + 100` × `PoolH + 100`).

---

## 3. BPMN 2.0 Modeling Rules

- **Naming:** Every Task MUST use **Infinitive Verb + Object** (e.g., *Recibir solicitud*, *Validar titularidad*, *Emitir resolución*).
- **Start & End:** Every process MUST have at least one **Start Event** (green) and at least one **End Event** (red).
- **Gateways:** Every diverging XOR gateway MUST have a clear question label and labeled outgoing edges (`Sí` / `No`, or explicit conditions).
- **Connectivity:** No orphan elements. Every node except Start has ≥ 1 incoming flow; every node except End has ≥ 1 outgoing flow.
- **AS-IS vs. TO-BE:** When creating both, keep the same Pool/Lane order and highlight new/improved tasks in the TO-BE diagram with a subtle green tint (`fillColor=#E8F5E9;strokeColor=#2E7D32;`) if requested.

---

## 4. Minimal `.drawio` XML Template

Always output valid XML wrapped in `<mxfile>`:

```xml
<mxfile host="app.diagrams.net" modified="2026-01-01T00:00:00.000Z" agent="Antigravity" version="24.0.0">
  <diagram id="bpmn-1" name="Proceso AS-IS">
    <mxGraphModel dx="1200" dy="700" grid="1" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="1400" pageHeight="600" math="0" shadow="0">
      <root>
        <mxCell id="0" />
        <mxCell id="1" parent="0" />

        <!-- POOL -->
        <mxCell id="pool_1" value="Nombre del Proceso (AS-IS)" style="swimlane;horizontal=0;startSize=32;fillColor=#EBF1F6;strokeColor=#4A6FA5;strokeWidth=1.5;fontStyle=1;fontSize=12;fontColor=#1B365D;collapsible=0;" vertex="1" parent="1">
          <mxGeometry x="40" y="40" width="1200" height="300" as="geometry" />
        </mxCell>

        <!-- LANE 1 -->
        <mxCell id="lane_1" value="Rol 1" style="swimlane;horizontal=0;startSize=28;fillColor=#FFFFFF;strokeColor=#7B96B8;strokeWidth=1;fontStyle=1;fontSize=11;fontColor=#1B365D;collapsible=0;" vertex="1" parent="pool_1">
          <mxGeometry x="32" y="0" width="1168" height="150" as="geometry" />
        </mxCell>

        <!-- LANE 2 -->
        <mxCell id="lane_2" value="Rol 2" style="swimlane;horizontal=0;startSize=28;fillColor=#F8FAFC;strokeColor=#7B96B8;strokeWidth=1;fontStyle=1;fontSize=11;fontColor=#1B365D;collapsible=0;" vertex="1" parent="pool_1">
          <mxGeometry x="32" y="150" width="1168" height="150" as="geometry" />
        </mxCell>

        <!-- START EVENT -->
        <mxCell id="ev_start" value="Inicio" style="ellipse;whiteSpace=wrap;html=1;aspect=fixed;fillColor=#D5E8D4;strokeColor=#4D9900;strokeWidth=2;fontSize=9;fontColor=#1B365D;verticalLabelPosition=bottom;verticalAlign=top;" vertex="1" parent="lane_1">
          <mxGeometry x="60" y="57" width="36" height="36" as="geometry" />
        </mxCell>

        <!-- TASK -->
        <mxCell id="t_1" value="Registrar solicitud" style="rounded=1;whiteSpace=wrap;html=1;arcSize=16;fillColor=#EBF3FC;strokeColor=#4A7EBB;strokeWidth=1.5;fontSize=10;fontColor=#1B365D;" vertex="1" parent="lane_2">
          <mxGeometry x="170" y="47" width="130" height="56" as="geometry" />
        </mxCell>

        <!-- XOR GATEWAY + LABEL -->
        <mxCell id="gw_1" value="X" style="rhombus;whiteSpace=wrap;html=1;fillColor=#FFF2CC;strokeColor=#D6B656;strokeWidth=1.5;fontSize=14;fontStyle=1;fontColor=#8A6D00;" vertex="1" parent="lane_2">
          <mxGeometry x="370" y="53" width="44" height="44" as="geometry" />
        </mxCell>
        <mxCell id="gw_1_lbl" value="¿Datos válidos?" style="text;html=1;align=center;verticalAlign=middle;whiteSpace=wrap;fontSize=9;fontStyle=2;fontColor=#333333;strokeColor=none;fillColor=none;" vertex="1" parent="lane_2">
          <mxGeometry x="337" y="20" width="110" height="26" as="geometry" />
        </mxCell>

        <!-- END EVENT -->
        <mxCell id="ev_end" value="Fin" style="ellipse;whiteSpace=wrap;html=1;aspect=fixed;fillColor=#F8CECC;strokeColor=#B85450;strokeWidth=3.5;fontSize=9;fontColor=#1B365D;verticalLabelPosition=bottom;verticalAlign=top;" vertex="1" parent="lane_2">
          <mxGeometry x="520" y="57" width="36" height="36" as="geometry" />
        </mxCell>

        <!-- SEQUENCE FLOWS -->
        <mxCell id="f_1" style="edgeStyle=orthogonalEdgeStyle;rounded=1;orthogonalLoop=1;jettySize=auto;html=1;strokeColor=#333333;strokeWidth=1.3;endArrow=block;endFill=1;fontSize=9;fontColor=#1B365D;" edge="1" parent="1" source="ev_start" target="t_1">
          <mxGeometry relative="1" as="geometry" />
        </mxCell>
        <mxCell id="f_2" style="edgeStyle=orthogonalEdgeStyle;rounded=1;orthogonalLoop=1;jettySize=auto;html=1;strokeColor=#333333;strokeWidth=1.3;endArrow=block;endFill=1;fontSize=9;fontColor=#1B365D;" edge="1" parent="1" source="t_1" target="gw_1">
          <mxGeometry relative="1" as="geometry" />
        </mxCell>
        <mxCell id="f_3" value="Sí" style="edgeStyle=orthogonalEdgeStyle;rounded=1;orthogonalLoop=1;jettySize=auto;html=1;strokeColor=#333333;strokeWidth=1.3;endArrow=block;endFill=1;fontSize=9;fontColor=#1B365D;" edge="1" parent="1" source="gw_1" target="ev_end">
          <mxGeometry relative="1" as="geometry" />
        </mxCell>
      </root>
    </mxGraphModel>
  </diagram>
</mxfile>
```

---

## 5. Workflow When Invoked

1. **Extract process elements:** Identify Pool name, Lanes (roles), Start/End events, Tasks (infinitive verbs), Gateways (conditions + branches), and optional Data Objects/Annotations.
2. **Plan grid coordinates:** Assign each step a column `x` (left-to-right, +180–200 px) and its role's `lane_id`. Verify no two elements share the same `(lane, x)`.
3. **Write `.drawio` file:** Escape XML entities (`&amp;`, `&lt;`, `&gt;`, `&quot;`) in all `value` attributes.
4. **Run the automated layout eval (MANDATORY):**
   ```bash
   python3 ~/.agents/skills/bizagi-drawio/scripts/eval_drawio.py <file.drawio>
   ```
   Fix every reported issue (`NODE_OVERLAP`, `LABEL_BOTTOM_OVERFLOW`, `EDGE_CROSSES_EVENT_LABEL`, `CROOKED_HORIZONTAL_EDGE`, `GATEWAY_EXIT_COLLIDES_INCOMING`, `GATEWAY_MISSING_EXIT_PORT`) until the script exits `0` (`PASS`).
   - **Straight horizontal arrows:** When two nodes in the same lane connect left-to-right, align their vertical centers (`y1 + h1/2 == y2 + h2/2`) so the arrow is 100% straight.
   - **Gateway branches:** Never exit a gateway from the same vertex where an incoming arrow enters. When space is narrow or an incoming arrow enters from below, exit both upper (`Sí`) and lower (`No`) branches cleanly from the single right vertex (`exitX=1;exitY=0.5;exitDx=0;exitDy=0;`).
   - **Event entry ports:** Always specify `entryX=0;entryY=0.5;entryDx=0;entryDy=0;` on edges entering an Event that has `verticalLabelPosition=bottom` so the arrow never crosses its label.
   - **Lane height:** Use `lane height = 180` when a lane has stacked branches or multi-line Event labels.
5. **Render PNG alongside `.drawio` (MANDATORY):**
   Always produce both `<name>.drawio` and `<name>.png` using:
   ```bash
   python3 ~/.agents/skills/bizagi-drawio/scripts/render_drawio_png.py <file.drawio>
   ```
   This exports a crisp 2x PNG ready to insert directly into Word/PDF reports (and the `.drawio` file remains editable in draw.io Desktop or `app.diagrams.net`).
