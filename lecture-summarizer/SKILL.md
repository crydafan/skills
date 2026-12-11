---
name: lecture-summarizer
description: Transcribe and summarize long .mp4 and .m4a lecture files locally using Apple Silicon MLX Whisper. Use when given a video/audio file (.mp4, .m4a) to transcribe or summarize.
---

# Lecture Summarizer

1. **Reuse existing transcript**: Check if `transcripts/<stem>.txt` already exists before transcribing.
2. **Transcribe**: Run the skill's venv Python directly (no `uv` startup overhead):
   ```sh
   .agents/skills/lecture-summarizer/.venv/bin/python .agents/skills/lecture-summarizer/scripts/transcribe.py "<file>" --out-dir transcripts
   ```

   - Add `--language <code>` (e.g. `en`) if known, or `--fast` for `whisper-base-mlx`.
   - Output uses compact `[M:SS]` / `[H:MM:SS]` markers every 60s to minimize tokens.
3. **Read & summarize**:
   - Read `transcripts/<stem>.txt` with `read_file` (use `StartLine`/`EndLine` chunks if over 800 lines).
4. **Inspect key frames on demand (`.mp4` only, optional)**:
   - Only when the transcript references visual content not clear from speech (slides, diagrams, equations, code), extract frames at those timestamps:
     ```sh
     .agents/skills/lecture-summarizer/.venv/bin/python .agents/skills/lecture-summarizer/scripts/frames.py "<file>" 4:12 18:30 --out-dir frames
     ```
   - Inspect only the extracted `frames/<stem>/<ts>.jpg` files with `read_file`.
5. **Output**: **Overview** (3-5 bullets), **Timestamped Topics** (`[H:MM:SS]` section summaries), and **Key Takeaways / Action Items**.
