#!/usr/bin/env python3
"""Ingest raw screen + webcam recordings for deterministic HyperFrames editing.

Handles:
  1. A single dual-width OBS recording (e.g., 3840x1080 side-by-side: screen left, webcam right)
  2. Separate --screen and/or --webcam files
  3. Webcam-only talking-head clips (--webcam cam.mp4) or screen-only clips (--input / --screen)

Outputs CFR (constant frame rate) MP4s with short keyframe intervals for smooth
frame-accurate seeking in HyperFrames, plus cleaned voice audio and media metadata.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


def run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    print("+", " ".join(cmd))
    return subprocess.run(cmd, check=True, text=True)


def probe(path: Path) -> dict:
    res = subprocess.run(
        [
            "ffprobe",
            "-v",
            "quiet",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(res.stdout)


def video_dims(info: dict) -> tuple[int, int]:
    for s in info.get("streams", []):
        if s.get("codec_type") == "video":
            return int(s["width"]), int(s["height"])
    raise RuntimeError("No video stream found")


def has_audio(info: dict) -> bool:
    return any(s.get("codec_type") == "audio" for s in info.get("streams", []))


def find_deep_filter() -> str | None:
    bin_dir = Path(__file__).resolve().parent.parent / "bin"
    for candidate in (bin_dir / "deep-filter", bin_dir / "deep-filter.exe"):
        if candidate.is_file() and (os.name == "nt" or os.access(candidate, os.X_OK)):
            return str(candidate)
    return shutil.which("deep-filter")


def clean_audio_ffmpeg(out_raw: Path, out_wav: Path, denoise_nf: int = -25) -> None:
    audio_filter = (
        f"aformat=sample_fmts=fltp,"
        f"highpass=f=80,"
        f"afftdn=nf={denoise_nf},"
        f"acompressor=threshold=-18dB:ratio=3:attack=5:release=60,"
        f"loudnorm=I=-16:TP=-1.5:LRA=11"
    )
    run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(out_raw),
            "-af",
            audio_filter,
            "-ac",
            "2",
            "-ar",
            "48000",
            str(out_wav),
        ]
    )


def clean_audio(src: Path, out_wav: Path, out_raw: Path, denoise_nf: int = -25) -> None:
    run(["ffmpeg", "-y", "-i", str(src), "-vn", "-ac", "1", "-ar", "48000", str(out_raw)])
    deep_filter = find_deep_filter()
    if deep_filter:
        # Pre-boost quiet mics cleanly before neural denoising so DeepFilterNet3 tracks speech well
        pre_wav = out_wav.with_name("_pre_df.wav")
        df_dir = out_wav.parent / "_df_tmp"
        df_dir.mkdir(parents=True, exist_ok=True)
        df_out = df_dir / pre_wav.name
        try:
            run(
                [
                    "ffmpeg",
                    "-y",
                    "-i",
                    str(out_raw),
                    "-af",
                    "highpass=f=80,loudnorm=I=-20:TP=-2:LRA=11",
                    "-ac",
                    "1",
                    "-ar",
                    "48000",
                    str(pre_wav),
                ]
            )
            run([deep_filter, "--pf", "--pf-beta", "0.012", "--atten-lim-db", "36", "--output-dir", str(df_dir), str(pre_wav)])
            warm_vocal_af = (
                "aformat=sample_fmts=fltp,"
                "highpass=f=75,"
                "equalizer=f=150:t=q:w=1.0:g=4.5,"
                "equalizer=f=360:t=q:w=1.4:g=-2.5,"
                "equalizer=f=2700:t=q:w=1.5:g=-2.5,"
                "equalizer=f=6500:t=q:w=1.2:g=-2.0,"
                "highshelf=f=9500:g=1.2,"
                "acompressor=threshold=-20dB:ratio=2.4:attack=10:release=110:makeup=2,"
                "alimiter=limit=-1.5dB,"
                "loudnorm=I=-16:TP=-1.5:LRA=8"
            )
            run(
                [
                    "ffmpeg",
                    "-y",
                    "-i",
                    str(df_out),
                    "-af",
                    warm_vocal_af,
                    "-ac",
                    "2",
                    "-ar",
                    "48000",
                    str(out_wav),
                ]
            )
            return
        except (OSError, subprocess.CalledProcessError) as exc:
            print(f"Warning: deep-filter failed ({exc}); falling back to FFmpeg denoiser.", file=sys.stderr)
        finally:
            pre_wav.unlink(missing_ok=True)
            df_out.unlink(missing_ok=True)
            try:
                df_dir.rmdir()
            except OSError:
                pass

    clean_audio_ffmpeg(out_raw, out_wav, denoise_nf=denoise_nf)


def encode_cfr_video(
    src: Path,
    dst: Path,
    fps: int,
    crf: int,
    vf: str | None = None,
    keep_audio: bool = False,
) -> None:
    cmd = ["ffmpeg", "-y", "-i", str(src)]
    if vf:
        cmd += ["-vf", vf]
    cmd += [
        "-fps_mode",
        "cfr",
        "-r",
        str(fps),
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        str(crf),
        "-g",
        str(fps),  # 1-second GOP for snappy frame seeking in HyperFrames
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
    ]
    if keep_audio:
        cmd += ["-c:a", "aac", "-b:a", "192k"]
    else:
        cmd += ["-an"]
    cmd.append(str(dst))
    run(cmd)


def main() -> int:
    parser = argparse.ArgumentParser(description="Ingest raw footage for AI video editing.")
    parser.add_argument("--input", type=Path, help="Single input file (screen-only or dual-width side-by-side).")
    parser.add_argument("--screen", type=Path, help="Separate screen recording file.")
    parser.add_argument("--webcam", type=Path, help="Separate webcam/talking-head recording file (can be used alone).")
    parser.add_argument(
        "--split-side-by-side",
        action="store_true",
        help="Force splitting --input horizontally in half (left=screen, right=webcam).",
    )
    parser.add_argument(
        "--no-split",
        action="store_true",
        help="Disable automatic side-by-side split (useful for ultrawide single-monitor captures).",
    )
    parser.add_argument("--out-dir", type=Path, required=True, help="Output directory (e.g., projects/my-demo/media).")
    parser.add_argument("--fps", type=int, default=30, help="Target constant frame rate (default: 30).")
    parser.add_argument("--crf", type=int, default=20, help="x264 quality factor, lower=higher quality (default: 20).")
    parser.add_argument("--no-audio-clean", action="store_true", help="Skip voice cleanup pass.")
    args = parser.parse_args()

    if not args.input and not args.screen and not args.webcam:
        parser.error("Provide --input, --screen, and/or --webcam.")
    if args.split_side_by_side and args.no_split:
        parser.error("Cannot combine --split-side-by-side with --no-split.")

    args.out_dir.mkdir(parents=True, exist_ok=True)
    metadata: dict[str, object] = {"fps": args.fps, "files": {}}
    audio_source: Path | None = None

    if args.input:
        info = probe(args.input)
        w, h = video_dims(info)
        if has_audio(info):
            audio_source = args.input

        split = args.split_side_by_side or (not args.no_split and w >= 3200 and w >= h * 3)
        if split:
            half_w = (w // 2) - ((w // 2) % 2)
            print(f"Detected/requested side-by-side split: {w}x{h} -> two {half_w}x{h} streams")
            screen_out = args.out_dir / "screen.mp4"
            webcam_out = args.out_dir / "webcam.mp4"
            encode_cfr_video(args.input, screen_out, args.fps, args.crf, vf=f"crop={half_w}:{h}:0:0")
            encode_cfr_video(args.input, webcam_out, args.fps, args.crf, vf=f"crop={half_w}:{h}:{half_w}:0")
            metadata["files"]["screen"] = str(screen_out)
            metadata["files"]["webcam"] = str(webcam_out)
        else:
            screen_out = args.out_dir / "screen.mp4"
            encode_cfr_video(args.input, screen_out, args.fps, args.crf)
            metadata["files"]["screen"] = str(screen_out)
    else:
        if args.screen:
            screen_info = probe(args.screen)
            if has_audio(screen_info):
                audio_source = args.screen
            screen_out = args.out_dir / "screen.mp4"
            encode_cfr_video(args.screen, screen_out, args.fps, args.crf)
            metadata["files"]["screen"] = str(screen_out)

        if args.webcam:
            webcam_info = probe(args.webcam)
            if audio_source is None and has_audio(webcam_info):
                audio_source = args.webcam
            webcam_out = args.out_dir / "webcam.mp4"
            encode_cfr_video(args.webcam, webcam_out, args.fps, args.crf)
            metadata["files"]["webcam"] = str(webcam_out)

    if audio_source and not args.no_audio_clean:
        raw_wav = args.out_dir / "voice_raw.wav"
        clean_wav = args.out_dir / "voice_clean.wav"
        clean_audio(audio_source, clean_wav, raw_wav)
        metadata["files"]["voice_raw"] = str(raw_wav)
        metadata["files"]["voice_clean"] = str(clean_wav)

    # Probe primary output video for duration and dimensions
    primary_key = "screen" if "screen" in metadata["files"] else "webcam"
    primary_video = Path(metadata["files"][primary_key])
    final_info = probe(primary_video)
    metadata["duration_sec"] = float(final_info["format"]["duration"])
    if "screen" in metadata["files"]:
        metadata["screen_dimensions"] = list(video_dims(probe(Path(metadata["files"]["screen"]))))
    if "webcam" in metadata["files"]:
        metadata["webcam_dimensions"] = list(video_dims(probe(Path(metadata["files"]["webcam"]))))

    meta_path = args.out_dir / "media_info.json"
    meta_path.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote metadata to {meta_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
