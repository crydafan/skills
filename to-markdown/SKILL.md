---
name: to-markdown
description: >-
  Convert input files or directories (PDF, DOCX, PPTX, XLSX, HTML, CSV, JSON,
  EML, Jupyter notebooks, images, or audio) into clean, RAG-ready Markdown for
  agent ingestion. Use when preparing documents, knowledge bases, or mixed-format
  folders for retrieval, chunking, or LLM context.
---

# To-Markdown (RAG Ingestion)

Convert heterogeneous input files into normalized, self-contained Markdown files
with provenance frontmatter and clean heading boundaries so agents and RAG
pipelines can chunk, embed, and cite them reliably.

## Workflow

1. **Inventory inputs**: List target files, sizes, and extensions. Separate
   text-extractable files from scanned PDFs, images, or audio.
2. **Choose conversion path**:
   - **Standard documents, Office, HTML, CSV, JSON, notebooks, email**: Run
     [convert_to_md.py](./scripts/convert_to_md.py).
   - **Scanned PDFs or images without embedded text**: Inspect visually with
     multimodal `read_file` or run OCR (`tesseract` / `uvx markitdown`),
     transcribing text, tables, and diagram meaning into Markdown.
   - **Edge cases** (wide tables, custom chunking, audio transcripts): Consult
     [rag-formatting.md](./references/rag-formatting.md).
3. **Convert and normalize**:
   - Emit one `.md` per source file (mirroring directory structure when
     converting a folder) with YAML frontmatter (`source`, `type`, `title`,
     `converted_at`, `sha256`, `chars`).
   - Preserve semantic structure: ATX headings (`#`, `##`, `###`), fenced code
     blocks with language tags, GFM tables, and explicit section breaks.
   - Strip navigation chrome, tracking pixels, base64 data URIs, and repeated
     page headers/footers.
4. **Verify output**: Confirm every expected `.md` exists, is valid UTF-8,
   contains non-empty body content after frontmatter, and has no unflagged
   zero-text extractions. Report any skipped or OCR-needed files.

## Running the Converter

Single file:

```bash
python3 ~/.agents/skills/to-markdown/scripts/convert_to_md.py input.pdf -o out/
```

Directory (recursive, mirrors tree):

```bash
python3 ~/.agents/skills/to-markdown/scripts/convert_to_md.py ./docs -o ./rag_md/
```

Use `--engine auto` (default: tries `markitdown` via `uvx` if available or
built-in/system extractors like `pdftotext`, `textutil`, and Python stdlib),
`--engine builtin` (zero external downloads, offline-safe), or `--overwrite` to
replace existing `.md` files.

## Completion Criteria

- All target files are converted to `.md` in the output location (or explicitly
  listed as needing OCR/manual transcription).
- Every output `.md` has valid YAML frontmatter and clean, chunk-friendly
  Markdown structure.
- Verification summary confirms file counts, byte/char totals, and any warnings.
