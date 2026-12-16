#!/usr/bin/env python3
"""Scaffold a new HyperFrames video project with brief.md, reference/, and clean HTML templates.

Usage:
  uv run python tools/new_project.py my-demo
  uv run python tools/new_project.py my-demo --title "My Video Demo" --vertical
  uv run python tools/new_project.py my-short --format vertical --layout webcam
  uv run python tools/new_project.py my-tutorial --layout screen
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROJECTS_DIR = ROOT / "projects"
TEMPLATE_DIR = ROOT / "templates" / "hyperframes-project"


def validate_slug(slug: str) -> str:
    cleaned = slug.strip().lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-_]*", cleaned):
        raise SystemExit(
            f"Invalid project slug '{slug}'. Use lowercase letters, numbers, hyphens, or underscores."
        )
    return cleaned


def default_title(slug: str) -> str:
    return " ".join(part.capitalize() for part in re.split(r"[-_]+", slug) if part)


def make_brief(title: str, slug: str, fmt: str, layout: str) -> str:
    fmt_labels = {
        "landscape": "16:9 Landscape (`1920x1080`)",
        "vertical": "9:16 Vertical (`1080x1920`)",
        "both": "16:9 Landscape (`1920x1080`) + 9:16 Vertical (`1080x1920`)",
    }
    return f"""# Project Brief: {title}

- **Project folder:** `projects/{slug}/`
- **Target format(s):** {fmt_labels[fmt]}
- **Media layout:** `{layout}` *(dual = screen + webcam, screen = screen-only, webcam = talking-head)*
- **Target platform(s):** *(e.g., LinkedIn, YouTube, X, Shorts/Reels, portfolio)*
- **Rough target length:** *(Short form — no hard limit)*

## 1. Core Goal & Value
*(What does the viewer walk away with? What problem, demo, or story is at the center of this video?)*

- 

## 2. Key Details / Proof Points
*(Tools, architecture, talking points, data, or key steps worth showing clearly.)*

- 

## 3. Outline / Beats
1. **Hook:** 
2. **Core Demo / Point:** 
3. **Under the Hood / Walkthrough:** 
4. **Close / CTA:** 

## 4. Style & Mood Notes (Project-Specific)
*(Overrides or experiments relative to `STYLE_GUIDE.md` — colors, pacing, music vibe, captions, diagrams, etc.)*

- 

## 5. Reference Material
*(List source repos, scripts, screenshots, or inspiration dropped into `reference/`.)*

- `reference/` — 

## 6. Privacy & Redaction Checklist
*(Anything visible on screen that must be cropped, blurred, replaced with mock data, or double-checked: API keys, `.env`, emails, personal paths, customer/client data.)*

- [ ] No secrets / `.env` values / tokens visible
- [ ] Sensitive names, accounts, or private data masked/mocked
- [ ] Extra notes: 
"""


def render_media_clips(layout: str, duration: float, media_prefix: str) -> str:
    dur = f"{duration:g}"
    clips: list[str] = [
        f"""      <audio
        id="master-audio"
        class="clip"
        data-start="0"
        data-duration="{dur}"
        data-track-index="2"
        src="{media_prefix}voice_clean.wav"
      ></audio>"""
    ]

    if layout in ("dual", "screen"):
        screen_cls = "clip full-frame" if layout == "screen" else "clip"
        clips.append(
            f"""      <video
        id="screen-video"
        class="{screen_cls}"
        data-start="0"
        data-duration="{dur}"
        data-track-index="0"
        src="{media_prefix}screen.mp4"
        muted
        playsinline
      ></video>"""
        )

    if layout in ("dual", "webcam"):
        cam_cls = "clip full-frame" if layout == "webcam" else "clip"
        clips.append(
            f"""      <video
        id="webcam-video"
        class="{cam_cls}"
        data-start="0"
        data-duration="{dur}"
        data-track-index="1"
        src="{media_prefix}webcam.mp4"
        muted
        playsinline
      ></video>"""
        )

    return "\n\n".join(clips)


def render_html_template(
    template_name: str,
    *,
    composition_id: str,
    duration: float,
    media_prefix: str,
    layout: str,
) -> str:
    tpl_path = TEMPLATE_DIR / template_name
    if not tpl_path.exists():
        raise SystemExit(f"Missing HTML template: {tpl_path}")
    html = tpl_path.read_text(encoding="utf-8")
    replacements = {
        "{{COMPOSITION_ID}}": composition_id,
        "{{DURATION}}": f"{duration:g}",
        "{{MEDIA_PREFIX}}": media_prefix,
        "{{MEDIA_CLIPS}}": render_media_clips(layout, duration, media_prefix),
    }
    for token, value in replacements.items():
        html = html.replace(token, value)
    return html


def main() -> int:
    parser = argparse.ArgumentParser(description="Scaffold a new video project folder.")
    parser.add_argument("slug", help="Project directory name (e.g., my-demo).")
    parser.add_argument("--title", help="Human-readable project title (defaults to title-cased slug).")
    parser.add_argument(
        "--format",
        choices=["landscape", "vertical", "both"],
        default="landscape",
        help="Canvas format(s): landscape (16:9), vertical (9:16 primary), or both (default: landscape).",
    )
    parser.add_argument(
        "--vertical",
        action="store_true",
        help="Shorthand for --format both (16:9 index.html + 9:16 compositions/vertical.html).",
    )
    parser.add_argument(
        "--layout",
        choices=["dual", "screen", "webcam"],
        default="dual",
        help="Starter media layers: dual (screen + webcam), screen (screen-only), or webcam (talking-head).",
    )
    parser.add_argument(
        "--duration",
        type=float,
        default=10.0,
        help="Initial placeholder composition duration in seconds (default: 10).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Allow scaffolding into an existing directory (overwrites boilerplate files).",
    )
    args = parser.parse_args()

    fmt = "both" if args.vertical and args.format == "landscape" else args.format
    slug = validate_slug(args.slug)
    title = args.title or default_title(slug)
    proj_dir = PROJECTS_DIR / slug

    if proj_dir.exists() and not args.force:
        raise SystemExit(f"Project already exists: {proj_dir} (use --force to overwrite boilerplate)")

    for sub in ("media", "renders", "reference", "compositions"):
        (proj_dir / sub).mkdir(parents=True, exist_ok=True)

    # Copy HyperFrames project boilerplate from templates/hyperframes-project
    for fname in ("hyperframes.json", "AGENTS.md", "CLAUDE.md"):
        src = TEMPLATE_DIR / fname
        if src.exists():
            shutil.copy2(src, proj_dir / fname)

    scripts = {
        "dev": "npx hyperframes preview",
        "check": "npx hyperframes check",
        "render": f"npx hyperframes render --quality delivery -o renders/{slug}.mp4",
    }
    if fmt == "both":
        scripts["render:vertical"] = (
            f"npx hyperframes render -c compositions/vertical.html --quality delivery "
            f"-o renders/{slug}_vertical.mp4"
        )

    pkg_json = {
        "name": slug,
        "private": True,
        "type": "module",
        "scripts": scripts,
    }
    (proj_dir / "package.json").write_text(json.dumps(pkg_json, indent=2) + "\n", encoding="utf-8")

    meta_json = {
        "id": slug,
        "name": title,
        "createdAt": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
    }
    (proj_dir / "meta.json").write_text(json.dumps(meta_json, indent=2) + "\n", encoding="utf-8")

    (proj_dir / "cues.json").write_text("[]\n", encoding="utf-8")
    (proj_dir / "brief.md").write_text(make_brief(title, slug, fmt, args.layout), encoding="utf-8")
    (proj_dir / "reference" / "README.md").write_text(
        "# Reference Material\n\n"
        "Drop anything that helps explain or style this video here:\n"
        "- Source scripts, configs, or architecture notes\n"
        "- Screenshots, terminal outputs, or mock data\n"
        "- Visual/motion inspiration specific to this episode\n",
        encoding="utf-8",
    )

    if fmt == "vertical":
        (proj_dir / "index.html").write_text(
            render_html_template(
                "index.vertical.html",
                composition_id="main",
                duration=args.duration,
                media_prefix="./media/",
                layout=args.layout,
            ),
            encoding="utf-8",
        )
    else:
        (proj_dir / "index.html").write_text(
            render_html_template(
                "index.landscape.html",
                composition_id="main",
                duration=args.duration,
                media_prefix="./media/",
                layout=args.layout,
            ),
            encoding="utf-8",
        )

    if fmt == "both":
        (proj_dir / "compositions" / "vertical.html").write_text(
            render_html_template(
                "index.vertical.html",
                composition_id="vertical",
                duration=args.duration,
                media_prefix="../media/",
                layout=args.layout,
            ),
            encoding="utf-8",
        )

    print(f"Created project: {proj_dir}")
    print(f"  Format:     {fmt} (layout={args.layout})")
    print(f"  Brief:      {proj_dir / 'brief.md'}")
    print(f"  Reference:  {proj_dir / 'reference/'}")
    print(f"  Primary:    {proj_dir / 'index.html'}")
    if fmt == "both":
        print(f"  Vertical:   {proj_dir / 'compositions' / 'vertical.html'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
