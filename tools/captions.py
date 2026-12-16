#!/usr/bin/env python3
"""Build deterministic, style-agnostic caption data from transcript.json for HyperFrames.

Reads word-level timestamps from transcript.json and outputs:
  - captions_data.json  (array of phrase objects, each with word-level timings)
  - captions_data.js    (sets window.__CAPTIONS__ = [...] so HTML compositions need no fetch())

Usage:
  uv run python tools/captions.py projects/my-demo/media/transcript.json
  uv run python tools/captions.py projects/my-demo/media/transcript_cut.json --max-words 6 --max-chars 38
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def collect_words(transcript: dict) -> list[dict]:
    words: list[dict] = []
    for seg in transcript.get("segments", []):
        for w in seg.get("words", []):
            text = str(w.get("word", "")).strip()
            if not text:
                continue
            words.append(
                {
                    "text": text,
                    "start": round(float(w["start"]), 3),
                    "end": round(float(w["end"]), 3),
                }
            )
    return words


def group_captions(
    words: list[dict],
    max_words: int = 7,
    max_chars: int = 44,
    max_gap: float = 0.55,
    pad_end: float = 0.12,
) -> list[dict]:
    phrases: list[dict] = []
    buf: list[dict] = []

    def buf_chars(items: list[dict]) -> int:
        return sum(len(w["text"]) for w in items) + max(0, len(items) - 1)

    def flush() -> None:
        if not buf:
            return
        phrases.append(
            {
                "id": f"cap-{len(phrases) + 1}",
                "start": buf[0]["start"],
                "end": buf[-1]["end"],
                "text": " ".join(w["text"] for w in buf),
                "words": list(buf),
            }
        )
        buf.clear()

    for w in words:
        if buf:
            gap = w["start"] - buf[-1]["end"]
            prev_text = buf[-1]["text"]
            next_chars = buf_chars(buf) + 1 + len(w["text"])
            if (
                len(buf) >= max_words
                or next_chars > max_chars
                or gap > max_gap
                or prev_text.endswith((".", "!", "?"))
            ):
                flush()
        buf.append(w)
    flush()

    # Add gentle end padding without overlapping the next phrase
    for i, phrase in enumerate(phrases):
        next_start = phrases[i + 1]["start"] if i + 1 < len(phrases) else None
        padded_end = phrase["end"] + pad_end
        if next_start is not None:
            padded_end = min(padded_end, max(phrase["end"], next_start - 0.04))
        phrase["end"] = round(padded_end, 3)
        phrase["duration"] = round(max(0.05, phrase["end"] - phrase["start"]), 3)

    return phrases


def main() -> int:
    parser = argparse.ArgumentParser(description="Convert transcript.json to deterministic HyperFrames caption data.")
    parser.add_argument("transcript", type=Path, help="Path to transcript.json (or transcript_cut.json).")
    parser.add_argument("--out-dir", type=Path, help="Output directory (defaults to transcript's parent dir).")
    parser.add_argument("--prefix", default="captions_data", help="Output filename prefix (default: captions_data).")
    parser.add_argument("--max-words", type=int, default=7, help="Max words per caption phrase (default: 7).")
    parser.add_argument("--max-chars", type=int, default=44, help="Max characters per caption phrase (default: 44).")
    parser.add_argument("--max-gap", type=float, default=0.55, help="Split phrase if pause exceeds seconds (default: 0.55).")
    parser.add_argument("--pad-end", type=float, default=0.12, help="Extra hold time at phrase end in seconds (default: 0.12).")
    parser.add_argument("--var-name", default="__CAPTIONS__", help="Window global variable name in JS output.")
    args = parser.parse_args()

    transcript = json.loads(args.transcript.read_text(encoding="utf-8"))
    words = collect_words(transcript)
    phrases = group_captions(
        words,
        max_words=args.max_words,
        max_chars=args.max_chars,
        max_gap=args.max_gap,
        pad_end=args.pad_end,
    )

    out_dir = args.out_dir or args.transcript.parent
    out_dir.mkdir(parents=True, exist_ok=True)

    json_path = out_dir / f"{args.prefix}.json"
    js_path = out_dir / f"{args.prefix}.js"

    payload = json.dumps(phrases, indent=2)
    json_path.write_text(payload + "\n", encoding="utf-8")
    js_path.write_text(
        f"// Generated from {args.transcript.name}\nwindow.{args.var_name} = {payload};\n",
        encoding="utf-8",
    )

    print(f"Generated {len(phrases)} caption phrase(s):")
    print(f"  JSON: {json_path}")
    print(f"  JS:   {js_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
