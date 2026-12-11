# RAG-Ready Markdown Formatting Reference

Consult this reference when handling edge cases, designing chunking-friendly
output, or transcribing non-text media.

## Frontmatter Schema

Every converted file starts with minimal, deterministic YAML frontmatter:

```yaml
---
source: relative/or/original/path.pdf
type: pdf
title: Document Title
converted_at: 2026-12-11T09:15:00Z
sha256: <first-12-hex-chars>
chars: 14820
---
```

Keep frontmatter flat and small so metadata filters work in any vector store
without inflating chunk headers.

## Chunking-Friendly Structure

- **ATX headings only**: Use `#`, `##`, `###` (never `===`/`---` setext).
  Markdown-header text splitters rely on `#` prefixes.
- **Self-contained sections**: Ensure each `##` section makes sense when read
  in isolation; include the entity or topic name in headings rather than
  generic labels like `Overview` or `Details`.
- **Page / slide / sheet markers**: For multi-page PDFs, PPTX, or XLSX files,
  insert clear `## Page N`, `## Slide N`, or `## Sheet: <name>` headings so
  retrieved chunks retain exact provenance.
- **Compact whitespace**: Collapse 3+ consecutive blank lines to 2; trim
  trailing spaces.

## Format-Specific Rules

- **Wide CSV / Excel (>8 columns)**: GFM tables with 10+ columns wrap poorly and
  waste tokens. Render each row as a `### Row N` (or keyed by primary column)
  bullet list of `- **column**: value` pairs, omitting empty cells.
- **JSON / JSONL**: Pretty-print small config objects in fenced ```` ```json ````
  blocks. For record arrays or `.jsonl`, convert each record into a titled
  section or bullet list so embeddings match individual records.
- **HTML**: Strip `<script>`, `<style>`, `<nav>`, `<footer>`, `<aside>`, and
  base64 `data:image/...` URIs. Preserve `<title>`, headings, lists, links,
  code blocks, and tables.
- **PDFs with low text density (<100 chars/page)**: Flag as likely scanned.
  Use multimodal `read_file` on the PDF/page images or `tesseract` OCR, and
  note `ocr: true` in frontmatter.
- **Images & Diagrams**: Transcribe visible text verbatim, then add a brief
  `## Visual Summary` describing layout, relationships, or chart values.
- **Audio / Video**: Transcribe speech with timestamps (`[MM:SS]`) and speaker
  labels where distinguishable.
