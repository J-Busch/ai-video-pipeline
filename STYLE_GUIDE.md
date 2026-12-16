# Video Style Guide

> **Status: Unconfigured starter template (`TBD`).**
> Run the 5-question AI onboarding interview in [CUSTOMIZE.md](CUSTOMIZE.md) to fill this out automatically, or edit the sections below directly.
> While items remain marked `TBD`, the AI agent will propose 2–3 concise options and confirm before styling a video.

Drop visual inspiration (screenshots, clips, color palettes, motion references) into `assets/style-references/`.

---

## 1. Audience, Purpose & Positioning
- **Primary Platform:** `TBD` *(e.g., LinkedIn, YouTube, X, TikTok/Reels/Shorts, internal docs)*
- **Audience:** `TBD` *(e.g., founders, developers, prospective clients, product users)*
- **Core Purpose:** `TBD` *(e.g., product demos, tutorials, thought leadership, changelogs)*
- **Tone:** `TBD` *(e.g., calm builder-teacher, fast-paced creator, concise explainer)*
- **On-Camera Presence:** `TBD` *(e.g., webcam + screen, talking-head only, faceless screen recording)*

## 2. Story & Structure
- **Target Length:** `TBD` *(e.g., 45–90s vertical, 1.5–3 min demo, 5–10 min tutorial)*
- **Standard Narrative Arc:**
  1. **Hook** — `TBD` *(immediate visual proof or value statement)*
  2. **Core Demo / Message** — `TBD`
  3. **How It Works / Proof** — `TBD`
  4. **Close / CTA** — `TBD`
- **Mute-First Readability:** `TBD` *(e.g., opening seconds must read clearly on mute with captions + strong visual beat)*
- **Recording Style:** `TBD` *(e.g., scripted hook/close + conversational middle tightened via `tools/cut.py`)*

## 3. Canvas & Formats
- **Primary Master:** `16:9` Landscape (`1920×1080 @ 30fps`) *(or change to `9:16` vertical if shorts-first)*
- **Secondary / Optional:** `9:16` Vertical (`1080×1920`) via `compositions/vertical.html` sharing the same `media/` assets

---

## 4. Visual Identity
- **Color Palette & Theme:** `TBD` *(light vs dark, background treatment, primary accent color)*
- **Typography:** `TBD` *(display font, caption font, monospace font for code/terminal — e.g., Inter + JetBrains Mono)*
- **Screen Framing:** `TBD` *(full-bleed vs framed/cropped window, rounded corners, browser chrome handling)*
- **Webcam / Presenter Framing:** `TBD` *(full-screen intro vs PiP shape/corner/size, split-screen, or none)*

## 5. Motion, Overlays & Explainers
- **Caption Styling:** `TBD` *(always on vs selective, word highlight vs phrase-level, position & mobile legibility)*
- **Zooms & Panning:** `TBD` *(frequency, speed, easing)*
- **Explainer Visuals:** `TBD` *(architecture diagrams, code/terminal spotlight cards, step badges, callout arrows)*
- **Privacy / Redaction Style:** `TBD` *(blur box, solid redaction bar, cropped frame, mock data)*

## 6. Audio & Sound Design
- **Voice Processing:** `tools/ingest.py` (optional `bin/deep-filter` DeepFilterNet3 + warm vocal EQ/compression/loudnorm, or built-in FFmpeg denoiser fallback).
- **Target Master Loudness:** `-14 LUFS` (default in `tools/audio_mix.py`).
- **Music Vibe & Level:** `TBD` *(subtle auto-ducked background bed vs none)*
- **SFX Style:** `TBD` *(subtle tactile UI clicks/whooshes vs none — see `assets/catalog.json`)*

## 7. References & Inspiration
*(Add links, creators, or filenames from `assets/style-references/` that capture the look or pacing you want.)*
- `TBD`
