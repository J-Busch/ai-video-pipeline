#!/usr/bin/env python3
"""Transcribe audio/video locally on CPU using faster-whisper with word-level timestamps.

Outputs:
  - transcript.json  (segments + exact word timestamps for AI editing)
  - captions.srt     (clean short-line subtitles)
  - transcript.txt   (timestamped plain-text script for easy review)
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel


def load_audio_16k(path: Path) -> np.ndarray:
    """Decode any audio/video file to 16 kHz mono float32 via FFmpeg (avoids PyAV version issues)."""
    res = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(path),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-f",
            "s16le",
            "-",
        ],
        check=True,
        capture_output=True,
    )
    return np.frombuffer(res.stdout, dtype=np.int16).astype(np.float32) / 32768.0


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
    """Group word timestamps into punchy subtitle chunks suitable for screen demos."""
    chunks: list[dict] = []
    buf: list[dict] = []

    def flush() -> None:
        if not buf:
            return
        text = "".join(w["word"] for w in buf).strip()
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
            sentence_end = prev_text.endswith((".", "!", "?"))
            if len(buf) >= max_words or gap > max_gap or sentence_end:
                flush()
        buf.append(w)
    flush()
    return chunks


def main() -> int:
    parser = argparse.ArgumentParser(description="CPU-friendly word-level transcription via faster-whisper.")
    parser.add_argument("input", type=Path, help="Input audio or video file.")
    parser.add_argument("--out-dir", type=Path, help="Output directory (defaults to input's parent directory).")
    parser.add_argument(
        "--model",
        default="small.en",
        help="Whisper model size: tiny.en, base.en, small.en (default), medium.en, large-v3-turbo.",
    )
    parser.add_argument("--language", default=None, help="Optional language code (e.g. 'en').")
    parser.add_argument("--threads", type=int, default=min(8, os.cpu_count() or 4), help="CPU threads to use.")
    parser.add_argument("--max-caption-words", type=int, default=7, help="Max words per SRT caption chunk.")
    args = parser.parse_args()

    out_dir = args.out_dir or args.input.parent
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"Loading faster-whisper model '{args.model}' on CPU (int8, threads={args.threads})...")
    model = WhisperModel(args.model, device="cpu", compute_type="int8", cpu_threads=args.threads)

    print(f"Transcribing {args.input}...")
    audio = load_audio_16k(args.input)
    segments_iter, info = model.transcribe(
        audio,
        language=args.language,
        word_timestamps=True,
        vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 400},
    )

    segments_data = []
    all_words = []
    txt_lines = []

    for idx, seg in enumerate(segments_iter, start=1):
        seg_words = []
        for w in seg.words or []:
            w_obj = {
                "word": w.word,
                "start": round(float(w.start), 3),
                "end": round(float(w.end), 3),
                "probability": round(float(w.probability), 3),
            }
            seg_words.append(w_obj)
            all_words.append(w_obj)

        segments_data.append(
            {
                "id": idx,
                "start": round(float(seg.start), 3),
                "end": round(float(seg.end), 3),
                "text": seg.text.strip(),
                "words": seg_words,
            }
        )
        txt_lines.append(f"[{fmt_short_time(seg.start)} - {fmt_short_time(seg.end)}] {seg.text.strip()}")

    captions = build_short_captions(all_words, max_words=args.max_caption_words)

    json_out = out_dir / "transcript.json"
    json_out.write_text(
        json.dumps(
            {
                "source": str(args.input),
                "model": args.model,
                "language": info.language,
                "duration": round(float(info.duration), 3),
                "segments": segments_data,
                "captions": captions,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    srt_lines = []
    for i, c in enumerate(captions, start=1):
        srt_lines.append(f"{i}\n{fmt_srt_time(c['start'])} --> {fmt_srt_time(c['end'])}\n{c['text']}\n")
    srt_out = out_dir / "captions.srt"
    srt_out.write_text("\n".join(srt_lines), encoding="utf-8")

    txt_out = out_dir / "transcript.txt"
    txt_out.write_text("\n".join(txt_lines) + "\n", encoding="utf-8")

    print(f"Done ({info.duration:.1f}s audio):")
    print(f"  JSON: {json_out}")
    print(f"  SRT:  {srt_out}")
    print(f"  TXT:  {txt_out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
