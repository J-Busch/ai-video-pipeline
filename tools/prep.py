#!/usr/bin/env python3
"""One-command post-recording prep: ingest -> transcribe -> caption data.

Automatically picks the newest recording in recordings/ if --input, --screen,
and --webcam are omitted.

Usage:
  uv run python tools/prep.py --project my-demo
  uv run python tools/prep.py --project my-demo --input recordings/take1.mkv
  uv run python tools/prep.py --project my-demo --screen recordings/scr.mp4 --webcam recordings/cam.mp4
  uv run python tools/prep.py --project my-short --webcam recordings/talking_head.mov
  uv run python tools/prep.py --project my-demo --input recordings/take2.mkv --take take2
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = Path(__file__).resolve().parent
RECORDINGS_DIR = ROOT / "recordings"
PROJECTS_DIR = ROOT / "projects"
VIDEO_EXTS = {".mkv", ".mp4", ".mov", ".webm"}


def latest_recording() -> Path:
    if not RECORDINGS_DIR.exists():
        raise SystemExit(f"Recordings directory not found: {RECORDINGS_DIR}")
    candidates = [
        p for p in RECORDINGS_DIR.iterdir()
        if p.is_file() and p.suffix.lower() in VIDEO_EXTS
    ]
    if not candidates:
        raise SystemExit(f"No video recordings found in {RECORDINGS_DIR}. Pass --input, --screen, or --webcam explicitly.")
    return max(candidates, key=lambda p: p.stat().st_mtime)


def run(cmd: list[str], dry_run: bool = False) -> None:
    print("+", " ".join(cmd))
    if not dry_run:
        subprocess.run(cmd, check=True)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run ingest -> transcribe -> captions for a project in one command."
    )
    parser.add_argument("--project", "-p", required=True, help="Project slug under projects/ (e.g., my-demo).")
    parser.add_argument("--input", "-i", type=Path, help="Single raw recording file (defaults to newest file in recordings/).")
    parser.add_argument("--screen", type=Path, help="Separate screen recording file.")
    parser.add_argument("--webcam", type=Path, help="Separate webcam/talking-head recording file (can be used alone).")
    parser.add_argument(
        "--take",
        default="",
        help="Optional take name (writes to projects/<slug>/media_<take>/ instead of media/).",
    )
    parser.add_argument(
        "--model",
        default=None,
        help="Whisper model size (defaults to 'small.en' for English, or 'small' when --language is non-English).",
    )
    parser.add_argument("--language", default=None, help="Optional ISO language code (e.g., 'en', 'es', 'fr', 'de').")
    parser.add_argument("--fps", type=int, default=30, help="Target CFR FPS (default: 30).")
    parser.add_argument("--crf", type=int, default=20, help="x264 CRF quality (default: 20).")
    parser.add_argument("--split-side-by-side", action="store_true", help="Force horizontal split in ingest.py.")
    parser.add_argument("--no-split", action="store_true", help="Disable auto-split for ultrawide single-screen recordings.")
    parser.add_argument("--skip-captions", action="store_true", help="Skip generating captions_data.{json,js}.")
    parser.add_argument("--force", action="store_true", help="Overwrite existing ingested media in the target output directory.")
    parser.add_argument("--dry-run", action="store_true", help="Print commands without executing.")
    args = parser.parse_args()

    if args.input and (args.screen or args.webcam):
        parser.error("Use either --input or --screen/--webcam, not both.")
    if args.split_side_by_side and args.no_split:
        parser.error("Cannot combine --split-side-by-side with --no-split.")

    proj_dir = PROJECTS_DIR / args.project
    if not proj_dir.exists():
        raise SystemExit(
            f"Project not found: {proj_dir}\n"
            f"Scaffold it first with: uv run python tools/new_project.py {args.project}"
        )

    media_folder = f"media_{args.take}" if args.take else "media"
    out_dir = proj_dir / media_folder

    existing = [out_dir / name for name in ("screen.mp4", "webcam.mp4") if (out_dir / name).exists()]
    if existing and not args.force and not args.dry_run:
        raise SystemExit(
            f"Target folder already has ingested media: {out_dir}\n"
            f"Use --take <name> to save as a separate take, or pass --force to overwrite."
        )

    py = sys.executable
    ingest_cmd = [
        py,
        str(TOOLS_DIR / "ingest.py"),
        "--out-dir",
        str(out_dir),
        "--fps",
        str(args.fps),
        "--crf",
        str(args.crf),
    ]

    if args.screen or args.webcam:
        if args.screen:
            if not args.screen.exists():
                raise SystemExit(f"Screen recording not found: {args.screen}")
            ingest_cmd += ["--screen", str(args.screen)]
        if args.webcam:
            if not args.webcam.exists():
                raise SystemExit(f"Webcam recording not found: {args.webcam}")
            ingest_cmd += ["--webcam", str(args.webcam)]
        rec_desc = ", ".join(
            part for part in (
                f"screen={args.screen}" if args.screen else "",
                f"webcam={args.webcam}" if args.webcam else "",
            ) if part
        )
    else:
        src = args.input or latest_recording()
        if not src.exists():
            raise SystemExit(f"Input recording not found: {src}")
        ingest_cmd += ["--input", str(src)]
        rec_desc = str(src)

    if args.split_side_by_side:
        ingest_cmd.append("--split-side-by-side")
    if args.no_split:
        ingest_cmd.append("--no-split")

    model = args.model
    if not model:
        model = "small" if (args.language and args.language.lower() != "en") else "small.en"

    print(f"Project:   {proj_dir}")
    print(f"Recording: {rec_desc}")
    print(f"Output:    {out_dir}")
    print()

    # 1. Ingest (split dual-width / separate files + CFR + voice cleanup)
    run(ingest_cmd, dry_run=args.dry_run)

    # 2. Transcribe (local CPU faster-whisper word-level timestamps)
    voice_wav = out_dir / "voice_clean.wav"
    if args.dry_run or voice_wav.exists():
        transcribe_cmd = [
            py,
            str(TOOLS_DIR / "transcribe.py"),
            str(voice_wav),
            "--model",
            model,
        ]
        if args.language:
            transcribe_cmd += ["--language", args.language]
        run(transcribe_cmd, dry_run=args.dry_run)
    else:
        print(f"Skipping transcription (no audio track found at {voice_wav}).")
        return 0

    # 3. Deterministic caption data for HyperFrames
    transcript_json = out_dir / "transcript.json"
    if not args.skip_captions and (args.dry_run or transcript_json.exists()):
        run([py, str(TOOLS_DIR / "captions.py"), str(transcript_json)], dry_run=args.dry_run)

    print()
    print("Prep complete!")
    print(f"  Media info:  {out_dir / 'media_info.json'}")
    print(f"  Transcript:  {out_dir / 'transcript.txt'}")
    if not args.skip_captions:
        print(f"  Captions JS: {out_dir / 'captions_data.js'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
