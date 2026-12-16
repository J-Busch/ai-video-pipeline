#!/usr/bin/env python3
"""Mix voice, optional auto-ducked background music, and timed SFX cues via FFmpeg.

Example cues.json:
[
  {"file": "assets/sfx/starter_ui_pop.wav", "at": 1.25, "volume_db": -6},
  {"file": "assets/sfx/starter_soft_whoosh.wav", "at": 4.80, "volume_db": -9}
]
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def probe_duration(path: Path) -> float:
    res = subprocess.run(
        [
            "ffprobe",
            "-v",
            "quiet",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return float(res.stdout.strip())


def resolve_cue_path(raw: str, cues_file: Path) -> Path:
    p = Path(raw)
    if p.is_absolute() or p.exists():
        return p
    for base in (cues_file.parent, ROOT):
        candidate = base / p
        if candidate.exists():
            return candidate
    raise FileNotFoundError(f"SFX cue file not found: {raw}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Mix voice, ducked music, and SFX cues to -14 LUFS.")
    parser.add_argument("--voice", type=Path, help="Primary voiceover / narration track.")
    parser.add_argument("--music", type=Path, help="Optional background music track (looped & trimmed to duration).")
    parser.add_argument("--music-start", type=float, default=0.0, help="Start offset into music track in seconds.")
    parser.add_argument("--music-db", type=float, default=-14.0, help="Base music volume in dB (default: -14).")
    parser.add_argument("--no-duck", action="store_true", help="Disable sidechain ducking of music under voice.")
    parser.add_argument("--cues", type=Path, help="Optional JSON file listing timed SFX cues.")
    parser.add_argument("--duration", type=float, help="Target mix duration in seconds (defaults to voice duration).")
    parser.add_argument("--fade-out", type=float, default=1.5, help="Music fade-out duration in seconds (default: 1.5).")
    parser.add_argument("--output", "-o", type=Path, required=True, help="Output audio file (.wav or .mp3).")
    args = parser.parse_args()

    if not args.voice and not args.music and not args.cues:
        parser.error("Provide at least one of --voice, --music, or --cues.")

    duration = args.duration
    if duration is None:
        if args.voice:
            duration = probe_duration(args.voice)
        elif args.music:
            duration = probe_duration(args.music)
        else:
            parser.error("Provide --duration when mixing SFX cues without --voice or --music.")

    cues: list[dict] = []
    if args.cues:
        cues = json.loads(args.cues.read_text(encoding="utf-8"))

    cmd: list[str] = ["ffmpeg", "-y"]
    filters: list[str] = []
    mix_labels: list[str] = []
    next_idx = 0

    voice_idx: int | None = None
    if args.voice:
        cmd += ["-i", str(args.voice)]
        voice_idx = next_idx
        next_idx += 1
        if args.music and not args.no_duck:
            # Pad voice to full target duration so sidechaincompress never truncates tail music
            filters.append(
                f"[{voice_idx}:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
                f"apad=whole_dur={duration:.3f},atrim=0:{duration:.3f},asetpts=PTS-STARTPTS,"
                f"asplit=2[voice_main][voice_sc]"
            )
            mix_labels.append("[voice_main]")
        else:
            filters.append(
                f"[{voice_idx}:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo[voice_main]"
            )
            mix_labels.append("[voice_main]")

    if args.music:
        if args.music_start > 0:
            cmd += ["-ss", f"{args.music_start:.3f}"]
        cmd += ["-stream_loop", "-1", "-i", str(args.music)]
        music_idx = next_idx
        next_idx += 1
        fade_start = max(0.0, duration - args.fade_out)
        music_chain = (
            f"[{music_idx}:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
            f"atrim=0:{duration:.3f},asetpts=PTS-STARTPTS,"
            f"volume={args.music_db}dB,"
            f"afade=t=in:st=0:d=0.6,"
            f"afade=t=out:st={fade_start:.3f}:d={args.fade_out:.3f}[music_base]"
        )
        filters.append(music_chain)
        if voice_idx is not None and not args.no_duck:
            filters.append(
                "[music_base][voice_sc]sidechaincompress="
                "threshold=0.05:ratio=3.5:attack=30:release=420:makeup=1[music_out]"
            )
            mix_labels.append("[music_out]")
        else:
            mix_labels.append("[music_base]")

    for i, cue in enumerate(cues):
        sfx_path = resolve_cue_path(cue["file"], args.cues)
        cmd += ["-i", str(sfx_path)]
        sfx_idx = next_idx
        next_idx += 1
        delay_ms = max(0, int(round(float(cue.get("at", 0.0)) * 1000)))
        vol_db = float(cue.get("volume_db", -6.0))
        label = f"[sfx_{i}]"
        filters.append(
            f"[{sfx_idx}:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
            f"volume={vol_db}dB,adelay={delay_ms}|{delay_ms}{label}"
        )
        mix_labels.append(label)

    if len(mix_labels) == 1:
        filters.append(f"{mix_labels[0]}loudnorm=I=-14:TP=-1.5:LRA=11[out]")
    else:
        joined = "".join(mix_labels)
        filters.append(
            f"{joined}amix=inputs={len(mix_labels)}:duration=longest:dropout_transition=0:normalize=0,"
            f"atrim=0:{duration:.3f},loudnorm=I=-14:TP=-1.5:LRA=11[out]"
        )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    cmd += ["-filter_complex", ";".join(filters), "-map", "[out]", "-ar", "48000", "-ac", "2"]
    if args.output.suffix.lower() == ".mp3":
        cmd += ["-c:a", "libmp3lame", "-b:a", "192k"]
    cmd.append(str(args.output))

    print("+", " ".join(cmd))
    subprocess.run(cmd, check=True)
    print(f"Wrote mix to {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
