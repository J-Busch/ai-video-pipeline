#!/usr/bin/env python3
"""Search and download stock images and B-roll videos via the Pixabay API.

Requires PIXABAY_API_KEY in .env or environment (https://pixabay.com/api/docs/).
Downloads save into assets/broll/.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BROLL_DIR = ROOT / "assets" / "broll"


def load_dotenv() -> None:
    env_path = ROOT / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", text.lower()).strip("_")
    return slug[:50] or "media"


def pixabay_request(endpoint: str, params: dict[str, str]) -> dict:
    load_dotenv()
    key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not key:
        raise SystemExit(
            "PIXABAY_API_KEY is not set. Get a free key at https://pixabay.com/api/docs/ and add it to .env"
        )
    params["key"] = key
    url = f"https://pixabay.com/api/{endpoint}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": "ai-video-toolkit/0.1"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def cmd_videos(args: argparse.Namespace) -> int:
    data = pixabay_request(
        "videos/",
        {"q": args.query, "per_page": str(args.limit), "safesearch": "true"},
    )
    hits = data.get("hits", [])
    if args.json:
        print(json.dumps(hits, indent=2))
    else:
        for h in hits:
            med = h.get("videos", {}).get("medium", {})
            dims = f"{med.get('width', '?')}x{med.get('height', '?')}"
            print(f"[{h['id']}] {h.get('tags', '')} ({h.get('duration', '?')}s, {dims}) | by {h.get('user', '')}")
    return 0


def cmd_images(args: argparse.Namespace) -> int:
    data = pixabay_request(
        "",
        {
            "q": args.query,
            "per_page": str(args.limit),
            "safesearch": "true",
            "orientation": args.orientation,
        },
    )
    hits = data.get("hits", [])
    if args.json:
        print(json.dumps(hits, indent=2))
    else:
        for h in hits:
            dims = f"{h.get('imageWidth', '?')}x{h.get('imageHeight', '?')}"
            print(f"[{h['id']}] {h.get('tags', '')} ({dims}) | by {h.get('user', '')}")
    return 0


def cmd_download_video(args: argparse.Namespace) -> int:
    data = pixabay_request("videos/", {"id": str(args.video_id)})
    hits = data.get("hits", [])
    if not hits:
        raise SystemExit(f"No Pixabay video found for ID {args.video_id}.")
    hit = hits[0]
    videos = hit.get("videos", {})
    chosen = videos.get(args.size) or videos.get("medium") or videos.get("large") or videos.get("small")
    url = chosen.get("url") if chosen else None
    if not url:
        raise SystemExit("No downloadable video URL found.")

    BROLL_DIR.mkdir(parents=True, exist_ok=True)
    dst = BROLL_DIR / f"pxv_{hit['id']}_{slugify(hit.get('tags', 'video'))}.mp4"
    print(f"Downloading video {hit['id']} -> {dst}")
    req = urllib.request.Request(url, headers={"User-Agent": "ai-video-toolkit/0.1"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        dst.write_bytes(resp.read())
    print(f"Saved {dst}")
    return 0


def cmd_download_image(args: argparse.Namespace) -> int:
    data = pixabay_request("", {"id": str(args.image_id)})
    hits = data.get("hits", [])
    if not hits:
        raise SystemExit(f"No Pixabay image found for ID {args.image_id}.")
    hit = hits[0]
    url = hit.get("largeImageURL") or hit.get("webformatURL")
    if not url:
        raise SystemExit("No downloadable image URL found.")

    ext = Path(urllib.parse.urlparse(url).path).suffix or ".jpg"
    BROLL_DIR.mkdir(parents=True, exist_ok=True)
    dst = BROLL_DIR / f"pxi_{hit['id']}_{slugify(hit.get('tags', 'image'))}{ext}"
    print(f"Downloading image {hit['id']} -> {dst}")
    req = urllib.request.Request(url, headers={"User-Agent": "ai-video-toolkit/0.1"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        dst.write_bytes(resp.read())
    print(f"Saved {dst}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Search and download Pixabay stock images and B-roll videos.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_v = sub.add_parser("videos", help="Search Pixabay stock videos.")
    p_v.add_argument("query", help="Search query.")
    p_v.add_argument("--limit", type=int, default=6, help="Number of results (default: 6).")
    p_v.add_argument("--json", action="store_true", help="Output JSON.")
    p_v.set_defaults(func=cmd_videos)

    p_i = sub.add_parser("images", help="Search Pixabay stock images.")
    p_i.add_argument("query", help="Search query.")
    p_i.add_argument("--orientation", choices=["all", "horizontal", "vertical"], default="horizontal")
    p_i.add_argument("--limit", type=int, default=6, help="Number of results (default: 6).")
    p_i.add_argument("--json", action="store_true", help="Output JSON.")
    p_i.set_defaults(func=cmd_images)

    p_dv = sub.add_parser("download-video", help="Download a Pixabay video by ID into assets/broll/.")
    p_dv.add_argument("video_id", type=int)
    p_dv.add_argument("--size", choices=["tiny", "small", "medium", "large"], default="medium")
    p_dv.set_defaults(func=cmd_download_video)

    p_di = sub.add_parser("download-image", help="Download a Pixabay image by ID into assets/broll/.")
    p_di.add_argument("image_id", type=int)
    p_di.set_defaults(func=cmd_download_image)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
