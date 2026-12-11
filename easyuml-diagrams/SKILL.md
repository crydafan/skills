---
name: easyuml-diagrams
description: Generate EasyUML-style UML class diagrams as editable .drawio files and transparent .png images (without subtitles) matching CC341A course conventions. Use when asked to create UML class diagrams, EasyUML diagrams, or .drawio/.png diagrams for Java/Spring Boot classes or design patterns.
---

# EasyUML Diagrams

Generates editable `.drawio` files (individual + combined multi-page) and matching transparent `.png` images in the **EasyUML** style used in CC341A.

## Visual Rules (EasyUML Style)

- **Canvas:** Transparent background (`background: transparent` and Chrome `--default-background-color=00000000`).
- **No subtitles:** Omit title banners inside the diagram; titles belong in the surrounding report.
- **Class / Interface boxes:** Solid `#ffffff` fill, `1px` solid `#000000` border, sharp corners (`rounded=0`), zero drop shadow, 3 compartments (`header | attributes | methods`).
- **Stereotypes:** Center `<<interface>>` above the bold interface name.
- **Java notation:** Type before name (`- String numero`, `+ CitaResponseDTO registrarCita(CitaRequestDTO req)`). Underline `static` members.
- **Edges & labels:**
  - `impl`: dashed line + hollow white triangle + `<<implements>>`
  - `inherit`: solid line + hollow white triangle
  - `dep`: dashed line + open arrow + multiplicity (`1..1`, `1..*`, `0..*`)
  - `assoc`: solid line + open arrow + multiplicity

## Workflow

1. **Inspect source code:** Read the target Java classes/interfaces so every class name, field, method signature, and relationship matches the actual code.
2. **Write a JSON spec** (`diagrams.json`) as a list of diagram objects:

   ```json
   [
     {
       "id": "01_ejemplo",
       "name": "01_ejemplo",
       "nodes": [
         {
           "id": "svc",
           "x": 40,
           "y": 100,
           "w": 260,
           "h": 125,
           "stereotype": "",
           "name": "CitaServiceImpl",
           "attrs": ["- CitaRepository citaRepository"],
           "methods": ["+ CitaResponseDTO registrarCita(CitaRequestDTO req)"]
         }
       ],
       "edges": [
         { "src": "svc", "dst": "repo", "kind": "dep", "label": "1..1" }
       ]
     }
   ]
   ```

3. **Render `.drawio` and `.png`:**

   ```bash
   python3 .agents/skills/easyuml-diagrams/scripts/render_easyuml.py diagrams.json --out-dir diagramas
   ```

   - Outputs `<id>.drawio`, `<id>.png`, and `diagramas.drawio` (multi-page) inside `--out-dir`.
   - Pass `--combined-name <file.drawio>`, `--width`, or `--height` if needed.

4. **Verify:** Inspect at least one generated `.png` with `read_file` to confirm crisp borders, transparent background, and zero overlapping boxes or clipped labels.
