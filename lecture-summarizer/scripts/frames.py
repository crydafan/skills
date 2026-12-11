"""On-demand video frame extraction at specific timestamps via ffmpeg."""

from __future__ import annotations

import argparse
import shutil
import subprocess
from pathlib import Path


def parse_timestamp(raw: str) -> tuple[float, str]:
    """Parse SS, M:SS, or H:MM:SS (with optional [brackets]) into (seconds, safe_label)."""
    cleaned = raw.strip().strip("[]")
    if not cleaned:
        raise ValueError(f"Empty timestamp: {raw!r}")

    parts = cleaned.split(":")
    if len(parts) > 3:
        raise ValueError(f"Invalid timestamp: {raw!r}")

    try:
        nums = [float(p) for p in parts]
    except ValueError as exc:
        raise ValueError(f"Invalid timestamp: {raw!r}") from exc

    if any(n < 0 for n in nums):
        raise ValueError(f"Negative timestamp: {raw!r}")

    if len(nums) == 1:
        seconds = nums[0]
    elif len(nums) == 2:
        seconds = nums[0] * 60 + nums[1]
    else:
        seconds = nums[0] * 3600 + nums[1] * 60 + nums[2]

    total = int(seconds)
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    label = f"{h}-{m:02d}-{s:02d}" if h else f"{m:02d}-{s:02d}"
    return seconds, label


def extract_frame(
    input_path: Path,
    timestamp: str,
    out_dir: Path,
    width: int = 1280,
    quality: int = 4,
    force: bool = False,
) -> Path:
    """Extract a single resized JPEG frame at the given timestamp."""
    if not input_path.is_file():
        raise FileNotFoundError(f"Not found: {input_path}")
    if shutil.which("ffmpeg") is None:
        raise RuntimeError("ffmpeg is required but was not found on PATH.")

    seconds, label = parse_timestamp(timestamp)
    target_dir = out_dir / input_path.stem
    target_dir.mkdir(parents=True, exist_ok=True)
    out_path = target_dir / f"{label}.jpg"

    if out_path.exists() and not force:
        print(f"EXISTS {out_path}")
        return out_path

    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        f"{seconds:.3f}",
        "-i",
        str(input_path),
        "-frames:v",
        "1",
    ]
    if width > 0:
        cmd.extend(["-vf", f"scale='min({width},iw)':-2"])
    cmd.extend(["-q:v", str(quality), "-y", str(out_path)])

    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0 or not out_path.is_file() or out_path.stat().st_size == 0:
        err = proc.stderr.strip() or "no video stream or timestamp past end of file"
        raise RuntimeError(f"Failed to extract frame at {timestamp}: {err}")

    print(f"OK {out_path}")
    return out_path


def main() -> None:
    p = argparse.ArgumentParser(description="Extract JPEG frames from a video at specific timestamps.")
    p.add_argument("file", type=Path, help="Input video file (.mp4, etc.).")
    p.add_argument("timestamps", nargs="+", help="Timestamps (e.g. 4:12, 1:05:30, [12:00], or 90).")
    p.add_argument("--out-dir", type=Path, default=Path("frames"))
    p.add_argument("--width", type=int, default=1280, help="Max frame width in px (0 keeps original).")
    p.add_argument("--quality", type=int, default=4, help="JPEG quality 2-31 (lower is better).")
    p.add_argument("--force", action="store_true", help="Overwrite existing frames.")
    args = p.parse_args()

    for ts in args.timestamps:
        extract_frame(args.file, ts, args.out_dir, args.width, args.quality, args.force)


if __name__ == "__main__":
    main()
