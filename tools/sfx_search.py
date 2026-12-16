#!/usr/bin/env python3
"""Search local curated audio assets (assets/catalog.json) and/or Freesound API.

Subcommands:
  local <query>           Search local assets/catalog.json by name, category, or tag.
  scan                    Scan assets/sfx and assets/music and sync assets/catalog.json.
  freesound <query>       Search Freesound.org API (requires FREESOUND_API_KEY in .env or env).
  download <id>           Download a Freesound preview MP3 into assets/sfx/ and catalog it.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"
CATALOG_PATH = ASSETS_DIR / "catalog.json"
AUDIO_EXTS = {".wav", ".mp3", ".ogg", ".flac", ".m4a"}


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


def load_catalog() -> dict:
    if CATALOG_PATH.exists():
        return json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    return {"version": 1, "items": []}


def save_catalog(data: dict) -> None:
    CATALOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CATALOG_PATH.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def probe_duration(path: Path) -> float:
    try:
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
        return round(float(res.stdout.strip()), 3)
    except Exception:
        return 0.0


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", text.lower()).strip("_")
    return slug[:60] or "sound"


def cmd_scan(_args: argparse.Namespace) -> int:
    catalog = load_catalog()
    existing_by_path = {item["path"]: item for item in catalog.get("items", [])}
    items = []

    for category in ("sfx", "music"):
        folder = ASSETS_DIR / category
        folder.mkdir(parents=True, exist_ok=True)
        for p in sorted(folder.rglob("*")):
            if not p.is_file() or p.suffix.lower() not in AUDIO_EXTS:
                continue
            rel = p.relative_to(ROOT).as_posix()
            if rel in existing_by_path:
                entry = existing_by_path[rel]
                if not entry.get("duration_sec"):
                    entry["duration_sec"] = probe_duration(p)
                items.append(entry)
            else:
                tokens = [t for t in re.split(r"[^a-zA-Z0-9]+", p.stem.lower()) if t]
                items.append(
                    {
                        "id": p.stem,
                        "path": rel,
                        "category": category,
                        "duration_sec": probe_duration(p),
                        "tags": sorted(set(tokens)),
                        "license": "unknown",
                        "source": "local",
                        "notes": "",
                    }
                )

    catalog["items"] = items
    save_catalog(catalog)
    print(f"Indexed {len(items)} audio asset(s) into {CATALOG_PATH}")
    return 0


def cmd_local(args: argparse.Namespace) -> int:
    catalog = load_catalog()
    terms = [t.lower() for t in args.query.split() if t]
    matches = []
    for item in catalog.get("items", []):
        if args.category and item.get("category") != args.category:
            continue
        haystack = " ".join(
            [
                item.get("id", ""),
                item.get("path", ""),
                item.get("notes", ""),
                " ".join(item.get("tags", [])),
            ]
        ).lower()
        if all(t in haystack for t in terms):
            matches.append(item)

    if args.json:
        print(json.dumps(matches, indent=2))
    else:
        if not matches:
            print("No local matches found.")
            return 0
        for m in matches:
            tags = ", ".join(m.get("tags", []))
            print(f"- [{m['category']}] {m['path']} ({m.get('duration_sec', 0)}s) | tags: {tags}")
    return 0


def freesound_request(endpoint: str, params: dict[str, str]) -> dict:
    load_dotenv()
    token = os.environ.get("FREESOUND_API_KEY", "").strip()
    if not token:
        raise SystemExit(
            "FREESOUND_API_KEY is not set. Get a free key at https://freesound.org/apiv2/apply/ "
            "and add it to .env"
        )
    params["token"] = token
    url = f"https://freesound.org/apiv2/{endpoint}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": "ai-video-toolkit/0.1"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def cmd_freesound(args: argparse.Namespace) -> int:
    filters = []
    if args.cc0:
        filters.append('license:"Creative Commons 0"')
    if args.max_duration:
        filters.append(f"duration:[0 TO {args.max_duration}]")

    params = {
        "query": args.query,
        "fields": "id,name,duration,license,tags,username,previews",
        "page_size": str(args.limit),
    }
    if filters:
        params["filter"] = " ".join(filters)

    data = freesound_request("search/text/", params)
    results = data.get("results", [])
    if args.json:
        print(json.dumps(results, indent=2))
    else:
        for r in results:
            lic = "CC0" if "zero" in r.get("license", "").lower() else r.get("license", "")
            print(f"[{r['id']}] {r['name']} ({r['duration']:.2f}s) | {lic} | by {r['username']}")
    return 0


def cmd_download(args: argparse.Namespace) -> int:
    data = freesound_request(
        f"sounds/{args.sound_id}/",
        {"fields": "id,name,duration,license,tags,username,url,previews"},
    )
    previews = data.get("previews", {})
    audio_url = previews.get("preview-hq-mp3") or previews.get("preview-lq-mp3")
    if not audio_url:
        raise SystemExit("No downloadable preview URL found for this Freesound item.")

    folder = ASSETS_DIR / args.category
    folder.mkdir(parents=True, exist_ok=True)
    fname = f"fs_{data['id']}_{slugify(data['name'])}.mp3"
    dst = folder / fname

    print(f"Downloading {data['name']} -> {dst}")
    req = urllib.request.Request(audio_url, headers={"User-Agent": "ai-video-toolkit/0.1"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        dst.write_bytes(resp.read())

    catalog = load_catalog()
    rel = dst.relative_to(ROOT).as_posix()
    entry = {
        "id": dst.stem,
        "path": rel,
        "category": args.category,
        "duration_sec": round(float(data.get("duration", 0.0)), 3),
        "tags": data.get("tags", [])[:12],
        "license": data.get("license", ""),
        "source": f"freesound:{data['id']} ({data.get('username', '')}) {data.get('url', '')}".strip(),
        "notes": data.get("name", ""),
    }
    catalog["items"] = [i for i in catalog.get("items", []) if i.get("path") != rel] + [entry]
    save_catalog(catalog)
    print(f"Cataloged {rel} in {CATALOG_PATH}")
    return 0


def jamendo_request(endpoint: str, params: dict[str, str]) -> dict:
    load_dotenv()
    client_id = os.environ.get("JAMENDO_CLIENT_ID", "").strip()
    if not client_id:
        raise SystemExit(
            "JAMENDO_CLIENT_ID is not set. Get a free Client ID at https://devportal.jamendo.com "
            "and add it to .env"
        )
    params["client_id"] = client_id
    params["format"] = "json"
    url = f"https://api.jamendo.com/v3.0/{endpoint}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": "ai-video-toolkit/0.1"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def cmd_jamendo(args: argparse.Namespace) -> int:
    params = {
        "search": args.query,
        "limit": str(args.limit),
        "audioformat": "mp32",
        "include": "licenses+musicinfo",
    }
    if args.instrumental:
        params["vocalinstrumental"] = "instrumental"
    if args.tags:
        params["fuzzytags"] = args.tags

    data = jamendo_request("tracks/", params)
    headers = data.get("headers", {})
    if headers.get("status") != "success":
        raise SystemExit(f"Jamendo API error: {headers.get('error_message', 'unknown error')}")

    results = data.get("results", [])
    if args.json:
        print(json.dumps(results, indent=2))
    else:
        for r in results:
            dur = int(r.get("duration", 0))
            lic = r.get("license_ccurl", "").rstrip("/").split("/")[-2:]
            lic_str = "/".join(lic) if lic else "CC"
            print(f"[{r['id']}] {r['name']} — {r['artist_name']} ({dur}s) | {lic_str}")
    return 0


def cmd_jamendo_download(args: argparse.Namespace) -> int:
    data = jamendo_request(
        "tracks/",
        {"id": str(args.track_id), "audioformat": "mp32", "include": "licenses+musicinfo"},
    )
    results = data.get("results", [])
    if not results:
        raise SystemExit(f"No Jamendo track found for ID {args.track_id}.")
    track = results[0]
    audio_url = track.get("audiodownload") or track.get("audio")
    if not audio_url:
        raise SystemExit("No downloadable audio URL found for this Jamendo track.")

    folder = ASSETS_DIR / "music"
    folder.mkdir(parents=True, exist_ok=True)
    fname = f"jm_{track['id']}_{slugify(track['name'])}.mp3"
    dst = folder / fname

    print(f"Downloading {track['name']} by {track['artist_name']} -> {dst}")
    req = urllib.request.Request(audio_url, headers={"User-Agent": "ai-video-toolkit/0.1"})
    with urllib.request.urlopen(req, timeout=45) as resp:
        dst.write_bytes(resp.read())

    musicinfo = track.get("musicinfo") or {}
    tags_obj = musicinfo.get("tags") or {}
    tags = sorted(
        set(
            (tags_obj.get("genres") or [])
            + (tags_obj.get("instruments") or [])
            + (tags_obj.get("vartags") or [])
        )
    )[:12]

    catalog = load_catalog()
    rel = dst.relative_to(ROOT).as_posix()
    entry = {
        "id": dst.stem,
        "path": rel,
        "category": "music",
        "duration_sec": round(float(track.get("duration", 0.0)), 3),
        "tags": tags,
        "license": track.get("license_ccurl", "CC"),
        "source": f"jamendo:{track['id']} ({track.get('artist_name', '')}) {track.get('shareurl', '')}".strip(),
        "notes": track.get("name", ""),
    }
    catalog["items"] = [i for i in catalog.get("items", []) if i.get("path") != rel] + [entry]
    save_catalog(catalog)
    print(f"Cataloged {rel} in {CATALOG_PATH}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Search local audio vault, Freesound SFX, or Jamendo music.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_scan = sub.add_parser("scan", help="Scan assets/sfx and assets/music into assets/catalog.json.")
    p_scan.set_defaults(func=cmd_scan)

    p_local = sub.add_parser("local", help="Search local assets/catalog.json.")
    p_local.add_argument("query", nargs="?", default="", help="Keywords to match.")
    p_local.add_argument("--category", choices=["sfx", "music"], help="Filter by category.")
    p_local.add_argument("--json", action="store_true", help="Output JSON.")
    p_local.set_defaults(func=cmd_local)

    p_fs = sub.add_parser("freesound", help="Search Freesound.org API (SFX).")
    p_fs.add_argument("query", help="Search query (e.g., 'ui pop', 'soft whoosh').")
    p_fs.add_argument("--cc0", action="store_true", help="Filter to CC0 (public domain) sounds only.")
    p_fs.add_argument("--max-duration", type=float, default=10.0, help="Max duration in seconds (default: 10).")
    p_fs.add_argument("--limit", type=int, default=8, help="Number of results (default: 8).")
    p_fs.add_argument("--json", action="store_true", help="Output JSON.")
    p_fs.set_defaults(func=cmd_freesound)

    p_dl = sub.add_parser("download", help="Download a Freesound item by ID into assets/ and catalog it.")
    p_dl.add_argument("sound_id", type=int, help="Freesound numeric ID.")
    p_dl.add_argument("--category", choices=["sfx", "music"], default="sfx", help="Target folder (default: sfx).")
    p_dl.set_defaults(func=cmd_download)

    p_jm = sub.add_parser("jamendo", help="Search Jamendo API (Creative Commons music).")
    p_jm.add_argument("query", help="Search query (e.g., 'lofi', 'ambient tech').")
    p_jm.add_argument("--tags", default="", help="Optional Jamendo fuzzytags (e.g., 'electronic+ambient').")
    p_jm.add_argument("--instrumental", action="store_true", help="Instrumental tracks only (best for voiceover).")
    p_jm.add_argument("--limit", type=int, default=8, help="Number of results (default: 8).")
    p_jm.add_argument("--json", action="store_true", help="Output JSON.")
    p_jm.set_defaults(func=cmd_jamendo)

    p_jdl = sub.add_parser("jamendo-download", help="Download a Jamendo track by ID into assets/music/ and catalog it.")
    p_jdl.add_argument("track_id", type=int, help="Jamendo numeric track ID.")
    p_jdl.set_defaults(func=cmd_jamendo_download)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
