#!/usr/bin/env python3
"""Apply synced jump-cuts and optional speed-ramps across screen, webcam, voice, and transcript.

Example cuts.json:
[
  {"start": 0.4, "end": 11.8, "label": "intro"},
  {"start": 13.2, "end": 27.5, "label": "live-demo"},
  {"start": 27.5, "end": 39.5, "speed": 3.0, "mute_voice": true, "label": "fast-forward-run"},
  {"start": 40.0, "end": 58.0, "dir": "../media_take2", "label": "how-it-works"}
]
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path


def run(cmd: list[str]) -> None:
    print("+", " ".join(cmd))
    subprocess.run(cmd, check=True)


def probe_video(path: Path) -> tuple[int, int, float]:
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
    info = json.loads(res.stdout)
    dur = float(info.get("format", {}).get("duration", 0.0))
    for s in info.get("streams", []):
        if s.get("codec_type") == "video":
            return int(s["width"]), int(s["height"]), dur
    raise RuntimeError(f"No video stream found in {path}")


def snap_frame(sec: float, fps: int) -> float:
    """Snap a timestamp to the nearest exact frame boundary to prevent A/V drift across cuts."""
    return round(max(0.0, sec) * fps) / fps


def atempo_chain(speed: float) -> str:
    """Build valid FFmpeg atempo filter chain (each stage within [0.5, 2.0])."""
    if speed <= 0:
        raise ValueError(f"speed must be > 0, got {speed}")
    stages: list[str] = []
    remaining = float(speed)
    while remaining > 2.0:
        stages.append("atempo=2.0")
        remaining /= 2.0
    while remaining < 0.5:
        stages.append("atempo=0.5")
        remaining /= 0.5
    if abs(remaining - 1.0) > 1e-4 or not stages:
        stages.append(f"atempo={remaining:.6f}")
    return ",".join(stages)


def fmt_srt_time(sec: float) -> str:
    ms = int(round(max(0.0, sec) * 1000))
    hours, rem = divmod(ms, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    seconds, millis = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{millis:03d}"


def fmt_short_time(sec: float) -> str:
    minutes, seconds = divmod(max(0.0, sec), 60.0)
    return f"{int(minutes):02d}:{seconds:05.2f}"


def build_short_captions(words: list[dict], max_words: int = 7, max_gap: float = 0.6) -> list[dict]:
    chunks: list[dict] = []
    buf: list[dict] = []

    def flush() -> None:
        if not buf:
            return
        text = " ".join(w["word"].strip() for w in buf if w["word"].strip()).strip()
        if text:
            chunks.append(
                {
                    "start": round(buf[0]["start"], 3),
                    "end": round(buf[-1]["end"], 3),
                    "text": text,
                }
            )
        buf.clear()

    for w in words:
        if buf:
            gap = w["start"] - buf[-1]["end"]
            prev_text = buf[-1]["word"].strip()
            if len(buf) >= max_words or gap > max_gap or prev_text.endswith((".", "!", "?")):
                flush()
        buf.append(w)
    flush()
    return chunks


def resolve_seg_dir(seg: dict, default_media_dir: Path, cuts_path: Path) -> Path:
    if "dir" not in seg or not seg["dir"]:
        return default_media_dir
    raw = Path(seg["dir"])
    if raw.is_absolute():
        return raw
    rel_to_cuts = (cuts_path.parent / raw).resolve()
    if rel_to_cuts.exists():
        return rel_to_cuts
    return (default_media_dir / raw).resolve()


def cut_video_stream(
    segments: list[dict],
    filename: str,
    out_path: Path,
    fps: int,
    crf: int,
    vf: str | None = None,
) -> None:
    """Cut and concatenate a video stream (screen.mp4 or webcam.mp4) across all segments."""
    unique_files: list[Path] = []
    file_to_idx: dict[Path, int] = {}
    file_dims: dict[Path, tuple[int, int]] = {}
    for seg in segments:
        p = seg["_dir"] / filename
        if not p.exists():
            raise FileNotFoundError(f"Expected video file not found for segment: {p}")
        if p not in file_to_idx:
            file_to_idx[p] = len(unique_files)
            unique_files.append(p)
            w, h, _ = probe_video(p)
            file_dims[p] = (w, h)

    target_w, target_h = file_dims[unique_files[0]]

    cmd: list[str] = ["ffmpeg", "-y"]
    for p in unique_files:
        cmd += ["-i", str(p)]

    filters: list[str] = []
    concat_inputs: list[str] = []
    for i, seg in enumerate(segments):
        p = seg["_dir"] / filename
        idx = file_to_idx[p]
        start = float(seg["_start"])
        end = float(seg["_end"])
        speed = float(seg.get("speed", 1.0))
        pts_expr = f"(PTS-STARTPTS)/{speed:.6f}" if abs(speed - 1.0) > 1e-4 else "PTS-STARTPTS"
        chain = [f"[{idx}:v]trim=start={start:.6f}:end={end:.6f}", f"setpts={pts_expr}", f"fps={fps}"]
        if file_dims[p] != (target_w, target_h):
            chain.append(
                f"scale={target_w}:{target_h}:force_original_aspect_ratio=decrease,"
                f"pad={target_w}:{target_h}:(ow-iw)/2:(oh-ih)/2,setsar=1"
            )
        else:
            chain.append("setsar=1")
        filters.append(",".join(chain) + f"[v{i}]")
        concat_inputs.append(f"[v{i}]")

    concat_label = "[vcat]" if vf else "[vout]"
    if len(concat_inputs) == 1:
        filters.append(f"{concat_inputs[0]}copy{concat_label}")
    else:
        filters.append(f"{''.join(concat_inputs)}concat=n={len(concat_inputs)}:v=1:a=0{concat_label}")
    if vf:
        filters.append(f"[vcat]{vf}[vout]")

    cmd += [
        "-filter_complex",
        ";".join(filters),
        "-map",
        "[vout]",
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
        str(fps),
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        "-an",
        str(out_path),
    ]
    run(cmd)


def cut_audio_stream(
    segments: list[dict],
    filename: str,
    out_path: Path,
    fade_ms: float = 8.0,
) -> None:
    """Cut and concatenate voice audio in exact lockstep with frame-snapped video segments."""
    unique_files: list[Path] = []
    file_to_idx: dict[Path, int] = {}
    for seg in segments:
        if seg.get("mute_voice", False):
            continue
        p = seg["_dir"] / filename
        if not p.exists():
            raise FileNotFoundError(f"Expected audio file not found for segment: {p}")
        if p not in file_to_idx:
            file_to_idx[p] = len(unique_files)
            unique_files.append(p)

    cmd: list[str] = ["ffmpeg", "-y"]
    for p in unique_files:
        cmd += ["-i", str(p)]

    filters: list[str] = []
    concat_inputs: list[str] = []
    fade_sec = max(0.0, fade_ms / 1000.0)

    for i, seg in enumerate(segments):
        start = float(seg["_start"])
        end = float(seg["_end"])
        speed = float(seg.get("speed", 1.0))
        out_dur = (end - start) / speed

        if seg.get("mute_voice", False):
            filters.append(
                f"anullsrc=r=48000:cl=stereo,atrim=0:{out_dur:.6f},asetpts=PTS-STARTPTS[a{i}]"
            )
        else:
            idx = file_to_idx[seg["_dir"] / filename]
            chain = [
                f"[{idx}:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo",
                f"atrim=start={start:.6f}:end={end:.6f}",
                "asetpts=PTS-STARTPTS",
            ]
            if abs(speed - 1.0) > 1e-4:
                chain.append(atempo_chain(speed))
            chain.append(f"apad=whole_dur={out_dur:.6f}")
            chain.append(f"atrim=0:{out_dur:.6f}")
            chain.append("asetpts=PTS-STARTPTS")
            if fade_sec > 0 and out_dur > fade_sec * 2.5:
                fade_out_start = max(0.0, out_dur - fade_sec)
                chain.append(f"afade=t=in:st=0:d={fade_sec:.4f}")
                chain.append(f"afade=t=out:st={fade_out_start:.4f}:d={fade_sec:.4f}")
            filters.append(",".join(chain) + f"[a{i}]")
        concat_inputs.append(f"[a{i}]")

    if len(concat_inputs) == 1:
        filters.append(f"{concat_inputs[0]}anull[aout]")
    else:
        filters.append(f"{''.join(concat_inputs)}concat=n={len(concat_inputs)}:v=0:a=1[aout]")

    cmd += [
        "-filter_complex",
        ";".join(filters),
        "-map",
        "[aout]",
        "-ar",
        "48000",
        "-ac",
        "2",
        str(out_path),
    ]
    run(cmd)


def remap_transcript(
    segments: list[dict],
    out_dir: Path,
    suffix: str,
    max_caption_words: int = 7,
) -> list[dict]:
    """Remap word-level transcript timestamps across kept/speed-ramped segments."""
    cache: dict[Path, dict | None] = {}
    all_words: list[dict] = []
    cut_map: list[dict] = []
    out_cursor = 0.0
    language = "en"
    model = "remapped"

    for idx, seg in enumerate(segments, start=1):
        start = float(seg["_start"])
        end = float(seg["_end"])
        speed = float(seg.get("speed", 1.0))
        mute = bool(seg.get("mute_voice", False))
        out_dur = (end - start) / speed

        cut_map.append(
            {
                "index": idx,
                "label": seg.get("label", f"seg-{idx}"),
                "source_dir": str(seg["_dir"]),
                "source_start": round(start, 3),
                "source_end": round(end, 3),
                "speed": speed,
                "mute_voice": mute,
                "out_start": round(out_cursor, 3),
                "out_end": round(out_cursor + out_dur, 3),
                "out_duration": round(out_dur, 3),
            }
        )

        t_path = seg["_dir"] / "transcript.json"
        if t_path not in cache:
            cache[t_path] = json.loads(t_path.read_text(encoding="utf-8")) if t_path.exists() else None
        t_data = cache[t_path]

        if t_data and not mute:
            language = t_data.get("language", language)
            model = t_data.get("model", model)
            for t_seg in t_data.get("segments", []):
                for w in t_seg.get("words", []):
                    w_start = float(w["start"])
                    w_end = float(w["end"])
                    mid = 0.5 * (w_start + w_end)
                    if start <= mid <= end:
                        new_start = out_cursor + (max(start, w_start) - start) / speed
                        new_end = out_cursor + (min(end, w_end) - start) / speed
                        if new_end < new_start:
                            new_end = new_start
                        all_words.append(
                            {
                                "word": w["word"],
                                "start": round(new_start, 3),
                                "end": round(new_end, 3),
                                "probability": w.get("probability", 1.0),
                            }
                        )

        out_cursor += out_dur

    map_path = out_dir / f"cut_map{suffix}.json"
    map_path.write_text(
        json.dumps({"total_duration": round(out_cursor, 3), "segments": cut_map}, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Wrote cut map: {map_path}")

    if all_words:
        captions = build_short_captions(all_words, max_words=max_caption_words)
        remapped_segments = []
        word_i = 0
        for seg_id, cap in enumerate(captions, start=1):
            seg_words = []
            while word_i < len(all_words) and all_words[word_i]["start"] <= cap["end"] + 0.002:
                seg_words.append(all_words[word_i])
                word_i += 1
            remapped_segments.append(
                {
                    "id": seg_id,
                    "start": cap["start"],
                    "end": cap["end"],
                    "text": cap["text"],
                    "words": seg_words,
                }
            )

        json_out = out_dir / f"transcript{suffix}.json"
        json_out.write_text(
            json.dumps(
                {
                    "source": f"cut{suffix}",
                    "model": model,
                    "language": language,
                    "duration": round(out_cursor, 3),
                    "segments": remapped_segments,
                    "captions": captions,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

        srt_lines = [
            f"{i}\n{fmt_srt_time(c['start'])} --> {fmt_srt_time(c['end'])}\n{c['text']}\n"
            for i, c in enumerate(captions, start=1)
        ]
        srt_out = out_dir / f"captions{suffix}.srt"
        srt_out.write_text("\n".join(srt_lines), encoding="utf-8")

        txt_lines = [
            f"[{fmt_short_time(c['start'])} - {fmt_short_time(c['end'])}] {c['text']}"
            for c in captions
        ]
        txt_out = out_dir / f"transcript{suffix}.txt"
        txt_out.write_text("\n".join(txt_lines) + "\n", encoding="utf-8")

        print(f"Wrote remapped transcript: {json_out}, {srt_out}, {txt_out}")

        captions_script = Path(__file__).resolve().parent / "captions.py"
        if captions_script.exists():
            subprocess.run(
                [
                    sys.executable,
                    str(captions_script),
                    str(json_out),
                    "--out-dir",
                    str(out_dir),
                    "--prefix",
                    f"captions_data{suffix}",
                ],
                check=True,
            )

    return cut_map


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Apply synced jump-cuts & speed-ramps to screen, webcam, voice, and transcript."
    )
    parser.add_argument("--media-dir", type=Path, required=True, help="Directory with ingested screen/webcam/voice.")
    parser.add_argument("--cuts", type=Path, required=True, help="JSON file listing keep segments.")
    parser.add_argument("--out-dir", type=Path, help="Output directory (defaults to --media-dir).")
    parser.add_argument("--suffix", default="_cut", help="Suffix for output files (default: _cut).")
    parser.add_argument("--fps", type=int, default=30, help="Target constant frame rate (default: 30).")
    parser.add_argument("--crf", type=int, default=20, help="x264 quality factor (default: 20).")
    parser.add_argument("--fade-ms", type=float, default=8.0, help="Audio edge micro-fade in ms (default: 8).")
    parser.add_argument("--skip-webcam", action="store_true", help="Do not cut webcam.mp4 even if present.")
    parser.add_argument("--webcam-vf", default=None, help="Optional FFmpeg video filter chain for webcam output (e.g. crop/scale).")
    parser.add_argument("--skip-voice", action="store_true", help="Do not cut voice_clean.wav even if present.")
    parser.add_argument("--dry-run", action="store_true", help="Only validate cuts & write cut_map/remapped transcript.")
    args = parser.parse_args()

    out_dir = args.out_dir or args.media_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    raw = json.loads(args.cuts.read_text(encoding="utf-8"))
    segments = raw["segments"] if isinstance(raw, dict) else raw
    if not isinstance(segments, list) or not segments:
        raise SystemExit("cuts JSON must be a non-empty list of segments (or {'segments': [...]})")

    dur_cache: dict[Path, float] = {}
    for i, seg in enumerate(segments, start=1):
        seg_dir = resolve_seg_dir(seg, args.media_dir.resolve(), args.cuts.resolve())
        seg["_dir"] = seg_dir
        start = snap_frame(float(seg["start"]), args.fps)
        end = snap_frame(float(seg["end"]), args.fps)
        speed = float(seg.get("speed", 1.0))

        # Clamp end to actual media duration if source video exists so audio never outruns video
        ref_video = seg_dir / "screen.mp4" if (seg_dir / "screen.mp4").exists() else seg_dir / "webcam.mp4"
        if ref_video.exists():
            if ref_video not in dur_cache:
                _, _, dur_cache[ref_video] = probe_video(ref_video)
            max_end = snap_frame(dur_cache[ref_video], args.fps)
            if end > max_end:
                print(
                    f"Warning: Segment #{i} end ({end:.3f}s) exceeds {ref_video.name} duration "
                    f"({max_end:.3f}s); clamping.",
                    file=sys.stderr,
                )
                end = max_end

        if end <= start:
            raise SystemExit(f"Segment #{i} has end ({end}) <= start ({start})")
        if speed <= 0:
            raise SystemExit(f"Segment #{i} has invalid speed ({speed})")
        seg["_start"] = start
        seg["_end"] = end

    if not args.dry_run:
        has_all_screen = all((s["_dir"] / "screen.mp4").exists() for s in segments)
        has_any_screen = any((s["_dir"] / "screen.mp4").exists() for s in segments)
        if has_all_screen:
            cut_video_stream(
                segments,
                "screen.mp4",
                out_dir / f"screen{args.suffix}.mp4",
                fps=args.fps,
                crf=args.crf,
            )
        elif has_any_screen:
            print("Warning: Not all segments have screen.mp4; skipping screen cut.", file=sys.stderr)

        has_all_webcam = all((s["_dir"] / "webcam.mp4").exists() for s in segments)
        has_any_webcam = any((s["_dir"] / "webcam.mp4").exists() for s in segments)
        if not args.skip_webcam and has_all_webcam:
            cut_video_stream(
                segments,
                "webcam.mp4",
                out_dir / f"webcam{args.suffix}.mp4",
                fps=args.fps,
                crf=args.crf,
                vf=args.webcam_vf,
            )
        elif not args.skip_webcam and has_any_webcam:
            print(
                "Warning: Not all segments have webcam.mp4 (e.g., screen-only B-roll take); "
                "skipping webcam cut. Re-run with --skip-webcam or cut takes separately.",
                file=sys.stderr,
            )

        if not args.skip_voice and any(
            not s.get("mute_voice", False) and (s["_dir"] / "voice_clean.wav").exists()
            for s in segments
        ):
            cut_audio_stream(
                segments,
                "voice_clean.wav",
                out_dir / f"voice{args.suffix}.wav",
                fade_ms=args.fade_ms,
            )

    remap_transcript(segments, out_dir, args.suffix)
    return 0


if __name__ == "__main__":
    sys.exit(main())
