"""Fast, token-efficient local transcription for .mp4/.m4a lectures via mlx-whisper."""

from __future__ import annotations

import argparse
from pathlib import Path

import mlx_whisper

DEFAULT_MODEL = "mlx-community/whisper-large-v3-turbo"
FAST_MODEL = "mlx-community/whisper-base-mlx"


def fmt_ts(seconds: float) -> str:
    """Compact timestamp: M:SS under 1h, H:MM:SS at/over 1h."""
    s = max(0, int(seconds))
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"


def format_compact(segments: list[dict], interval_sec: int = 60) -> str:
    """Group segments into paragraphs with periodic [ts] markers to minimize tokens."""
    lines: list[str] = []
    bucket: list[str] = []
    next_marker = 0.0

    for seg in segments:
        text = str(seg.get("text", "")).strip()
        if not text:
            continue
        start = float(seg.get("start", 0.0))
        if start >= next_marker:
            if bucket:
                lines.append(" ".join(bucket))
                bucket.clear()
            lines.append(f"[{fmt_ts(start)}]")
            next_marker = ((int(start) // interval_sec) + 1) * interval_sec
        bucket.append(text)

    if bucket:
        lines.append(" ".join(bucket))
    return "\n".join(lines) + ("\n" if lines else "")


def transcribe_file(
    input_path: Path,
    out_dir: Path,
    model: str,
    language: str | None = None,
    interval_sec: int = 60,
) -> Path:
    if not input_path.is_file():
        raise FileNotFoundError(f"Not found: {input_path}")

    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{input_path.stem}.txt"

    opts: dict[str, object] = {"condition_on_previous_text": False}
    if language:
        opts["language"] = language

    result = mlx_whisper.transcribe(
        str(input_path),
        path_or_hf_repo=model,
        verbose=False,
        **opts,
    )

    segments = result.get("segments") or []
    content = format_compact(segments, interval_sec=interval_sec)
    if not content and result.get("text"):
        content = str(result["text"]).strip() + "\n"

    out_path.write_text(content, encoding="utf-8")
    dur = fmt_ts(float(segments[-1]["end"])) if segments else "0:00"
    n_lines = content.count("\n")
    print(f"OK {out_path} ({dur}, {n_lines} lines, {len(content)} chars)")
    return out_path


def main() -> None:
    p = argparse.ArgumentParser(description="Transcribe .mp4/.m4a to compact timestamped text.")
    p.add_argument("files", nargs="+", type=Path, help="Input media file(s).")
    p.add_argument("--out-dir", type=Path, default=Path("transcripts"))
    p.add_argument("--model", default=DEFAULT_MODEL)
    p.add_argument("--fast", action="store_true", help=f"Use {FAST_MODEL} for maximum speed.")
    p.add_argument("--language", default=None, help="ISO code (e.g. en, es). Auto if omitted.")
    p.add_argument("--interval", type=int, default=60, help="Timestamp marker interval in seconds.")
    args = p.parse_args()

    model = FAST_MODEL if args.fast else args.model
    for f in args.files:
        transcribe_file(f, args.out_dir, model, args.language, args.interval)


if __name__ == "__main__":
    main()
