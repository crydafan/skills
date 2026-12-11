#!/usr/bin/env python3
"""Convert heterogeneous input files into normalized, RAG-ready Markdown."""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import email
import email.policy
import hashlib
import html.parser
import json
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

CODE_LANG_MAP = {
    ".py": "python",
    ".js": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".ts": "typescript",
    ".tsx": "tsx",
    ".jsx": "jsx",
    ".go": "go",
    ".rs": "rust",
    ".java": "java",
    ".kt": "kotlin",
    ".swift": "swift",
    ".c": "c",
    ".h": "c",
    ".cpp": "cpp",
    ".hpp": "cpp",
    ".cs": "csharp",
    ".rb": "ruby",
    ".php": "php",
    ".sh": "bash",
    ".zsh": "zsh",
    ".bash": "bash",
    ".sql": "sql",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".toml": "toml",
    ".ini": "ini",
    ".xml": "xml",
    ".css": "css",
    ".scss": "scss",
    ".graphql": "graphql",
    ".gql": "graphql",
    ".tf": "hcl",
    ".dockerfile": "dockerfile",
}

PLAIN_TEXT_EXTS = {".md", ".markdown", ".txt", ".rst", ".log", ".org", ".tex"}
MARKITDOWN_EXTS = {".pdf", ".docx", ".pptx", ".xlsx", ".xls", ".epub", ".zip"}
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", ".next", "dist", "build"}
DATA_URI_RE = re.compile(r"data:[a-zA-Z0-9/+.-]+;base64,[A-Za-z0-9+/=\s]+")


@dataclass
class ConversionResult:
    source: Path
    output: Path | None
    status: str  # "converted" | "skipped" | "failed"
    engine: str = ""
    chars: int = 0
    warnings: list[str] = field(default_factory=list)
    error: str = ""


class _HTMLToMarkdownParser(html.parser.HTMLParser):
    """Minimal stdlib HTML-to-Markdown converter that strips boilerplate tags."""

    SKIP_TAGS = {"script", "style", "noscript", "svg", "nav", "footer", "aside"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip_depth = 0
        self.in_pre = False
        self.in_code = False
        self.list_stack: list[tuple[str, int]] = []
        self.link_href: str | None = None
        self.link_text: list[str] = []
        self.in_table = False
        self.table_rows: list[list[str]] = []
        self.current_row: list[str] = []
        self.current_cell: list[str] = []
        self.in_cell = False
        self.title = ""
        self.in_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        attr_map = dict(attrs)
        if tag in self.SKIP_TAGS:
            self.skip_depth += 1
            return
        if self.skip_depth > 0:
            return

        if tag == "title":
            self.in_title = True
        elif tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            level = int(tag[1])
            self.parts.append(f"\n\n{'#' * level} ")
        elif tag == "p":
            self.parts.append("\n\n")
        elif tag == "br":
            self.parts.append("  \n")
        elif tag == "hr":
            self.parts.append("\n\n---\n\n")
        elif tag == "pre":
            self.in_pre = True
            self.parts.append("\n\n```\n")
        elif tag == "code" and not self.in_pre:
            self.in_code = True
            self.parts.append("`")
        elif tag in {"strong", "b"}:
            self.parts.append("**")
        elif tag in {"em", "i"}:
            self.parts.append("*")
        elif tag == "blockquote":
            self.parts.append("\n\n> ")
        elif tag == "ul":
            self.list_stack.append(("ul", 0))
            self.parts.append("\n")
        elif tag == "ol":
            self.list_stack.append(("ol", 0))
            self.parts.append("\n")
        elif tag == "li":
            indent = "  " * max(0, len(self.list_stack) - 1)
            if self.list_stack and self.list_stack[-1][0] == "ol":
                kind, idx = self.list_stack[-1]
                idx += 1
                self.list_stack[-1] = (kind, idx)
                self.parts.append(f"\n{indent}{idx}. ")
            else:
                self.parts.append(f"\n{indent}- ")
        elif tag == "a":
            href = attr_map.get("href") or ""
            if href and not href.startswith(("javascript:", "data:")):
                self.link_href = href
                self.link_text = []
        elif tag == "img":
            alt = (attr_map.get("alt") or "").strip()
            src = (attr_map.get("src") or "").strip()
            if src.startswith("data:"):
                if alt:
                    self.parts.append(f"[Image: {alt}]")
            elif src:
                self.parts.append(f"![{alt}]({src})")
        elif tag == "table":
            self.in_table = True
            self.table_rows = []
        elif tag == "tr" and self.in_table:
            self.current_row = []
        elif tag in {"th", "td"} and self.in_table:
            self.in_cell = True
            self.current_cell = []

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in self.SKIP_TAGS:
            self.skip_depth = max(0, self.skip_depth - 1)
            return
        if self.skip_depth > 0:
            return

        if tag == "title":
            self.in_title = False
        elif tag in {"h1", "h2", "h3", "h4", "h5", "h6", "p"}:
            self.parts.append("\n\n")
        elif tag == "pre":
            self.in_pre = False
            self.parts.append("\n```\n\n")
        elif tag == "code" and not self.in_pre:
            self.in_code = False
            self.parts.append("`")
        elif tag in {"strong", "b"}:
            self.parts.append("**")
        elif tag in {"em", "i"}:
            self.parts.append("*")
        elif tag in {"ul", "ol"} and self.list_stack:
            self.list_stack.pop()
            self.parts.append("\n")
        elif tag == "a" and self.link_href is not None:
            label = "".join(self.link_text).strip() or self.link_href
            self.parts.append(f"[{label}]({self.link_href})")
            self.link_href = None
            self.link_text = []
        elif tag in {"th", "td"} and self.in_table and self.in_cell:
            cell_text = " ".join("".join(self.current_cell).split())
            self.current_row.append(cell_text)
            self.in_cell = False
            self.current_cell = []
        elif tag == "tr" and self.in_table:
            if self.current_row:
                self.table_rows.append(self.current_row)
            self.current_row = []
        elif tag == "table" and self.in_table:
            self.in_table = False
            if self.table_rows:
                self.parts.append("\n\n" + format_gfm_table(self.table_rows[0], self.table_rows[1:]) + "\n\n")
            self.table_rows = []

    def handle_data(self, data: str) -> None:
        if self.skip_depth > 0:
            return
        if self.in_title:
            self.title += data
            return
        if self.in_cell:
            self.current_cell.append(data)
            return
        if self.link_href is not None:
            self.link_text.append(data)
            return
        if self.in_pre:
            self.parts.append(data)
        else:
            collapsed = re.sub(r"[ \t\r\n]+", " ", data)
            if collapsed:
                self.parts.append(collapsed)

    def get_markdown(self) -> tuple[str, str]:
        return self.title.strip(), "".join(self.parts).strip()


def format_gfm_table(headers: list[str], rows: list[list[str]]) -> str:
    """Format headers and rows as a GFM Markdown table."""
    col_count = max([len(headers)] + [len(r) for r in rows]) if (headers or rows) else 0
    if col_count == 0:
        return ""

    def pad_row(row: list[str]) -> list[str]:
        escaped = [str(c).replace("|", "\\|").replace("\n", " ").strip() for c in row]
        return escaped + [""] * (col_count - len(escaped))

    hdr = pad_row(headers) if headers else [f"col_{i + 1}" for i in range(col_count)]
    sep = ["---"] * col_count
    lines = [
        "| " + " | ".join(hdr) + " |",
        "| " + " | ".join(sep) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(pad_row(row)) + " |")
    return "\n".join(lines)


def normalize_markdown(text: str) -> str:
    """Clean whitespace and strip embedded base64 data URIs for RAG ingestion."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = DATA_URI_RE.sub("[embedded-data-removed]", text)
    lines = [line.rstrip() for line in text.split("\n")]
    cleaned = "\n".join(lines)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip() + "\n"


def file_sha256_short(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()[:12]


def build_frontmatter(
    source_label: str,
    file_type: str,
    title: str,
    sha256_short: str,
    chars: int,
    warnings: list[str],
) -> str:
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    safe_title = title.replace('"', '\\"')
    lines = [
        "---",
        f'source: "{source_label}"',
        f"type: {file_type}",
        f'title: "{safe_title}"',
        f"converted_at: {now}",
        f"sha256: {sha256_short}",
        f"chars: {chars}",
    ]
    if warnings:
        lines.append("warnings:")
        for w in warnings:
            lines.append(f'  - "{w.replace(chr(34), chr(39))}"')
    lines.append("---")
    return "\n".join(lines) + "\n\n"


def strip_existing_frontmatter(text: str) -> str:
    if text.startswith("---\n"):
        end = text.find("\n---\n", 4)
        if end != -1:
            return text[end + 5 :].lstrip("\n")
    return text


def run_markitdown(path: Path) -> str | None:
    """Try converting via `markitdown` CLI or `uvx markitdown`."""
    cmd: list[str] | None = None
    if shutil.which("markitdown"):
        cmd = ["markitdown", str(path)]
    elif shutil.which("uvx"):
        cmd = ["uvx", "markitdown", str(path)]
    if not cmd:
        return None
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120, check=False)
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    return None


def extract_pdf_builtin(path: Path) -> tuple[str, list[str]]:
    """Extract PDF text using `pdftotext` and flag likely-scanned documents."""
    warnings: list[str] = []
    if not shutil.which("pdftotext"):
        raise RuntimeError("pdftotext not found; install poppler or use --engine markitdown")
    proc = subprocess.run(
        ["pdftotext", str(path), "-"],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or "pdftotext failed")
    raw = proc.stdout
    pages = raw.split("\x0c")
    non_empty_pages = [p.strip() for p in pages if p.strip()]
    total_chars = sum(len(p) for p in non_empty_pages)
    page_count = max(1, len(pages) - (1 if pages and not pages[-1].strip() else 0))

    if total_chars == 0 or (total_chars / page_count) < 80:
        warnings.append("low_text_density: PDF may be scanned; inspect with OCR or multimodal read_file")

    sections: list[str] = []
    for idx, page_text in enumerate(pages, start=1):
        stripped = page_text.strip()
        if stripped:
            sections.append(f"## Page {idx}\n\n{stripped}")
    return "\n\n".join(sections), warnings


def extract_docx_builtin(path: Path) -> str:
    """Extract DOCX headings, paragraphs, and tables using stdlib zipfile + XML."""
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    with zipfile.ZipFile(path) as zf:
        xml_bytes = zf.read("word/document.xml")
    root = ET.fromstring(xml_bytes)
    body = root.find("w:body", ns)
    if body is None:
        return ""

    blocks: list[str] = []
    for child in body:
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            texts = [t.text for t in child.findall(".//w:t", ns) if t.text]
            para = "".join(texts).strip()
            if not para:
                continue
            style_el = child.find("./w:pPr/w:pStyle", ns)
            style_val = style_el.attrib.get(f"{{{ns['w']}}}val", "") if style_el is not None else ""
            if style_val.lower().startswith("heading"):
                digits = "".join(ch for ch in style_val if ch.isdigit())
                level = min(6, max(1, int(digits))) if digits else 2
                blocks.append(f"{'#' * level} {para}")
            elif style_val.lower() == "title":
                blocks.append(f"# {para}")
            else:
                blocks.append(para)
        elif tag == "tbl":
            rows: list[list[str]] = []
            for tr in child.findall("./w:tr", ns):
                row_cells: list[str] = []
                for tc in tr.findall("./w:tc", ns):
                    cell_text = " ".join(
                        "".join(t.text for t in p.findall(".//w:t", ns) if t.text).strip()
                        for p in tc.findall(".//w:p", ns)
                    ).strip()
                    row_cells.append(cell_text)
                if any(row_cells):
                    rows.append(row_cells)
            if rows:
                blocks.append(format_gfm_table(rows[0], rows[1:]))
    return "\n\n".join(blocks)


def extract_textutil_builtin(path: Path) -> str:
    """Use macOS `textutil` for legacy .doc, .rtf, .odt, or .webarchive files."""
    if not shutil.which("textutil"):
        raise RuntimeError(f"textutil not available to read {path.suffix}")
    proc = subprocess.run(
        ["textutil", "-convert", "txt", "-stdout", str(path)],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or "textutil failed")
    return proc.stdout


def extract_csv_builtin(path: Path, wide_threshold: int) -> str:
    delimiter = "\t" if path.suffix.lower() == ".tsv" else ","
    with path.open("r", encoding="utf-8", errors="replace", newline="") as f:
        rows = list(csv.reader(f, delimiter=delimiter))
    if not rows:
        return "_Empty table._"
    headers = rows[0]
    data_rows = rows[1:]
    if len(headers) <= wide_threshold:
        return format_gfm_table(headers, data_rows)

    sections: list[str] = []
    for idx, row in enumerate(data_rows, start=1):
        lines = [f"### Row {idx}"]
        for col_idx, header in enumerate(headers):
            val = row[col_idx].strip() if col_idx < len(row) else ""
            if val:
                label = header.strip() or f"col_{col_idx + 1}"
                lines.append(f"- **{label}**: {val}")
        sections.append("\n".join(lines))
    return "\n\n".join(sections)


def extract_json_builtin(path: Path) -> str:
    raw = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix.lower() == ".jsonl":
        records = [json.loads(line) for line in raw.splitlines() if line.strip()]
        return format_json_records(records)
    data = json.loads(raw)
    if isinstance(data, list) and data and all(isinstance(item, dict) for item in data):
        return format_json_records(data)
    return "```json\n" + json.dumps(data, indent=2, ensure_ascii=False) + "\n```"


def format_json_records(records: list[dict]) -> str:
    if not records:
        return "_Empty JSON record list._"
    sections: list[str] = []
    for idx, rec in enumerate(records, start=1):
        title = rec.get("title") or rec.get("name") or rec.get("id") or f"Record {idx}"
        lines = [f"### {title}"]
        for k, v in rec.items():
            if v is None or v == "":
                continue
            val_str = json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else str(v)
            lines.append(f"- **{k}**: {val_str}")
        sections.append("\n".join(lines))
    return "\n\n".join(sections)


def extract_html_builtin(path: Path) -> tuple[str, str]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    parser = _HTMLToMarkdownParser()
    parser.feed(raw)
    parser.close()
    return parser.get_markdown()


def extract_ipynb_builtin(path: Path) -> str:
    nb = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    lang = nb.get("metadata", {}).get("kernelspec", {}).get("language", "python")
    parts: list[str] = []
    for idx, cell in enumerate(nb.get("cells", []), start=1):
        src = "".join(cell.get("source", [])).strip()
        if not src:
            continue
        if cell.get("cell_type") == "markdown":
            parts.append(src)
        elif cell.get("cell_type") == "code":
            parts.append(f"## Cell {idx}\n\n```{lang}\n{src}\n```")
    return "\n\n".join(parts)


def extract_eml_builtin(path: Path) -> tuple[str, str]:
    msg = email.message_from_bytes(path.read_bytes(), policy=email.policy.default)
    subject = str(msg.get("Subject") or path.stem)
    header_lines = [
        f"- **From**: {msg.get('From', '')}",
        f"- **To**: {msg.get('To', '')}",
        f"- **Date**: {msg.get('Date', '')}",
        f"- **Subject**: {subject}",
    ]
    body_text = ""
    if msg.is_multipart():
        for part in msg.walk():
            ctype = part.get_content_type()
            if ctype == "text/plain" and "attachment" not in str(part.get("Content-Disposition", "")):
                body_text = part.get_content()
                break
        if not body_text:
            for part in msg.walk():
                if part.get_content_type() == "text/html":
                    parser = _HTMLToMarkdownParser()
                    parser.feed(part.get_content())
                    parser.close()
                    _, body_text = parser.get_markdown()
                    break
    else:
        content = msg.get_content()
        if msg.get_content_type() == "text/html":
            parser = _HTMLToMarkdownParser()
            parser.feed(content)
            parser.close()
            _, body_text = parser.get_markdown()
        else:
            body_text = str(content)
    return subject, "## Metadata\n\n" + "\n".join(header_lines) + "\n\n## Body\n\n" + body_text.strip()


def convert_single_file(
    src: Path,
    dst: Path,
    source_label: str,
    engine: str,
    wide_threshold: int,
    overwrite: bool,
) -> ConversionResult:
    if dst.exists() and not overwrite:
        return ConversionResult(source=src, output=dst, status="skipped", warnings=["exists (use --overwrite)"])

    ext = src.suffix.lower()
    title = src.stem
    warnings: list[str] = []
    used_engine = "builtin"
    body = ""

    try:
        if engine in {"auto", "markitdown"} and ext in MARKITDOWN_EXTS:
            md_out = run_markitdown(src)
            if md_out:
                body = md_out
                used_engine = "markitdown"
            elif engine == "markitdown":
                return ConversionResult(
                    source=src, output=None, status="failed", error="markitdown unavailable or failed"
                )

        if not body:
            if ext in PLAIN_TEXT_EXTS:
                body = strip_existing_frontmatter(src.read_text(encoding="utf-8", errors="replace"))
            elif ext in CODE_LANG_MAP or src.name.lower() == "dockerfile":
                lang = CODE_LANG_MAP.get(ext, "dockerfile")
                code = src.read_text(encoding="utf-8", errors="replace").strip()
                body = f"# {src.name}\n\n```{lang}\n{code}\n```"
            elif ext in {".csv", ".tsv"}:
                body = f"# {src.stem}\n\n" + extract_csv_builtin(src, wide_threshold)
            elif ext in {".json", ".jsonl"}:
                body = f"# {src.stem}\n\n" + extract_json_builtin(src)
            elif ext in {".html", ".htm", ".xhtml"}:
                html_title, html_body = extract_html_builtin(src)
                if html_title:
                    title = html_title
                body = f"# {title}\n\n{html_body}" if not html_body.startswith("# ") else html_body
            elif ext == ".ipynb":
                body = f"# {src.stem}\n\n" + extract_ipynb_builtin(src)
            elif ext == ".eml":
                title, body = extract_eml_builtin(src)
                body = f"# {title}\n\n{body}"
            elif ext == ".pdf":
                body, pdf_warnings = extract_pdf_builtin(src)
                warnings.extend(pdf_warnings)
                body = f"# {src.stem}\n\n{body}" if body else f"# {src.stem}\n\n_No extractable text found._"
            elif ext == ".docx":
                body = f"# {src.stem}\n\n" + extract_docx_builtin(src)
            elif ext in {".doc", ".rtf", ".odt", ".webarchive"}:
                body = f"# {src.stem}\n\n" + extract_textutil_builtin(src)
            else:
                return ConversionResult(
                    source=src,
                    output=None,
                    status="skipped",
                    warnings=[f"unsupported extension '{ext or '<none>'}'; use OCR/vision or markitdown"],
                )

        normalized_body = normalize_markdown(body)
        if not normalized_body.strip():
            warnings.append("empty_output")

        sha = file_sha256_short(src)
        fm = build_frontmatter(source_label, ext.lstrip(".") or "text", title, sha, len(normalized_body), warnings)
        full_output = fm + normalized_body

        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(full_output, encoding="utf-8")

        return ConversionResult(
            source=src,
            output=dst,
            status="converted",
            engine=used_engine,
            chars=len(normalized_body),
            warnings=warnings,
        )
    except Exception as exc:  # noqa: BLE001
        return ConversionResult(source=src, output=None, status="failed", error=str(exc))


def iter_input_files(root: Path, recursive: bool) -> Iterable[Path]:
    if root.is_file():
        yield root
        return
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith("."))
        for fname in sorted(filenames):
            if fname.startswith("."):
                continue
            yield Path(dirpath) / fname
        if not recursive:
            break


def resolve_output_path(src: Path, input_root: Path, out_arg: Path | None) -> Path:
    if input_root.is_file():
        if out_arg is None:
            return src.with_suffix(".md")
        if out_arg.suffix.lower() == ".md":
            return out_arg
        return out_arg / f"{src.stem}.md"
    out_root = out_arg if out_arg is not None else (input_root.parent / f"{input_root.name}_md")
    rel = src.relative_to(input_root)
    return (out_root / rel).with_suffix(".md")


def main() -> int:
    parser = argparse.ArgumentParser(description="Convert files or folders into RAG-ready Markdown.")
    parser.add_argument("input", type=Path, help="Input file or directory")
    parser.add_argument("-o", "--output", type=Path, default=None, help="Output .md file or directory")
    parser.add_argument(
        "--engine",
        choices=["auto", "markitdown", "builtin"],
        default="auto",
        help="Conversion engine (default: auto)",
    )
    parser.add_argument("--overwrite", action="store_true", help="Overwrite existing .md files")
    parser.add_argument("--no-recursive", action="store_true", help="Do not recurse into subdirectories")
    parser.add_argument(
        "--wide-table-threshold",
        type=int,
        default=8,
        help="Column count above which CSV/TSV rows render as bullet records (default: 8)",
    )
    parser.add_argument("--json", action="store_true", help="Print JSON summary")
    args = parser.parse_args()

    input_path = args.input.resolve()
    if not input_path.exists():
        print(f"Error: input path does not exist: {input_path}", file=sys.stderr)
        return 2

    results: list[ConversionResult] = []
    for src in iter_input_files(input_path, recursive=not args.no_recursive):
        dst = resolve_output_path(src, input_path, args.output.resolve() if args.output else None)
        label = src.name if input_path.is_file() else str(src.relative_to(input_path))
        res = convert_single_file(
            src=src,
            dst=dst,
            source_label=label,
            engine=args.engine,
            wide_threshold=args.wide_table_threshold,
            overwrite=args.overwrite,
        )
        results.append(res)

    converted = [r for r in results if r.status == "converted"]
    skipped = [r for r in results if r.status == "skipped"]
    failed = [r for r in results if r.status == "failed"]

    if args.json:
        payload = {
            "converted": len(converted),
            "skipped": len(skipped),
            "failed": len(failed),
            "files": [
                {
                    "source": str(r.source),
                    "output": str(r.output) if r.output else None,
                    "status": r.status,
                    "engine": r.engine,
                    "chars": r.chars,
                    "warnings": r.warnings,
                    "error": r.error,
                }
                for r in results
            ],
        }
        print(json.dumps(payload, indent=2))
    else:
        for r in results:
            warn_str = f" [warnings: {'; '.join(r.warnings)}]" if r.warnings else ""
            err_str = f" [error: {r.error}]" if r.error else ""
            out_str = f" -> {r.output}" if r.output else ""
            print(f"[{r.status.upper()}] {r.source.name}{out_str} ({r.chars} chars, {r.engine or '-'}){warn_str}{err_str}")
        print(f"\nSummary: {len(converted)} converted, {len(skipped)} skipped, {len(failed)} failed.")

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
