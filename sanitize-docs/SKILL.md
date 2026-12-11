---
name: sanitize-docs
description: Sanitize code comments, docstrings, README, NOTICE, and test docs to remove port, extraction, or reconstruction history and leave minimalist, source-native documentation. Use when cleaning up ported or extracted repos, or stripping upstream and reference-script framing.
---

Sanitize a repository's comments, docstrings, and documentation so every file reads as standalone, source-native software rather than a port or extraction.

## Steps

1. **Audit the repo**
   Search source files, test files, `README*`, and `NOTICE*` for provenance framing (`port`, `upstream`, `reference`, `extracted`, `vendored`, `transcri*`, `mirror`, `reconstruct`, `parity`, `exact`). List every file with matches before editing.

2. **Sanitize source and test comments**
   - Replace port/reference/extraction prose with minimalist, source-native docstrings and comments.
   - Describe what each module, function, or test does and keep only non-obvious invariants (e.g., required sample rate, lazy imports, normalization edge cases).
   - Keep runtime logic, constants, public APIs, and test assertions unchanged.

3. **Sanitize `README` and `NOTICE`**
   - **`README`**: Keep practical sections (brief intro with credit, install, quickstart, CLI, concise behavior/notes). Remove upstream comparison tables, porting rationale, and internal oracle/testing history.
   - **`NOTICE`**: Preserve required legal attribution (license, copyright, authors, paper/model/dataset links). Remove extraction, vendoring, or retrieval history.

4. **Verify**
   Run the repository's linter, formatter check (including Markdown/code blocks if configured), and test suite. All checks must pass with zero formatting or test regressions.
