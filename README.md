# Agent Skills

A collection of custom [Agent Skills](https://agentskills.io) for coding agents.

## Skills

| Skill | Description |
| :--- | :--- |
| [`bizagi-drawio`](./bizagi-drawio) | Create BPMN 2.0 process diagrams in `.drawio` XML matching Bizagi Modeler's visual style, with layout evaluation and PNG rendering scripts. |
| [`easyuml-diagrams`](./easyuml-diagrams) | Generate EasyUML-style UML class diagrams as editable `.drawio` files (individual and multi-page) and transparent `.png` images for Java/Spring Boot projects. |
| [`lecture-summarizer`](./lecture-summarizer) | Transcribe and summarize `.mp4` and `.m4a` lecture recordings locally on Apple Silicon using MLX Whisper, with optional key-frame extraction. |
| [`sanitize-docs`](./sanitize-docs) | Clean up comments, docstrings, `README`, `NOTICE`, and test docs in ported or extracted repositories to leave minimalist, source-native documentation. |
| [`to-markdown`](./to-markdown) | Convert PDF, DOCX, PPTX, XLSX, HTML, CSV, JSON, EML, notebooks, images, and audio into normalized, RAG-ready Markdown with YAML frontmatter. |

## Installation

Install all skills or individual skills using the `skills` CLI:

```bash
npx skills add /Users/leonardo/Documents/Code/skills
```

Or copy any skill directory directly into your project's `.agents/skills/` or global `~/.agents/skills/` folder.

## Skill Structure

Each skill follows the Agent Skills specification:

```text
<skill-name>/
├── SKILL.md        # Skill metadata (YAML frontmatter) and instructions
├── scripts/        # Optional helper scripts
└── references/     # Optional reference docs
```
