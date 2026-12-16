# AI Video Editing Pipeline

> **For AI coding agents:** If the user gave you this repository link to set up or customize, clone it, `cd` into the cloned directory, read **[AGENTS.md](AGENTS.md)**, **[CUSTOMIZE.md](CUSTOMIZE.md)**, and **[STYLE_GUIDE.md](STYLE_GUIDE.md)**, and follow the **First-Time Setup & Onboarding Interview** section in `AGENTS.md`.

A local-first, CPU-friendly, prompt-iterated video production pipeline powered by **OBS Studio**, **FFmpeg**, **faster-whisper**, **HyperFrames**, and optional **DeepFilterNet3**.

Instead of dragging clips on a traditional timeline editor, you record once and drive the entire edit—cuts, speed-ramps, voice cleanup, word-synced captions, audio mixing, motion graphics, and final MP4 rendering—through small Python scripts and HTML/CSS/GSAP compositions iterated with an AI coding agent.

*(Privacy note: media ingest, transcription, cutting, audio mixing, and rendering all run locally on your machine. HyperFrames CLI includes optional usage telemetry by default—run `npx hyperframes telemetry disable` if you prefer it off.)*

---

## Fastest Start: Let Your AI Coding Agent Set It Up & Customize It

Open your AI coding agent (**Claude Code**, **Antigravity**, **Cursor**, **Codex**, etc.) and paste:

> *"Clone https://github.com/J-Busch/ai-video-pipeline, `cd` into it, read `AGENTS.md`, `CUSTOMIZE.md`, and `STYLE_GUIDE.md`, and follow the First-Time Setup & Onboarding Interview section to install dependencies and customize this pipeline for my videos."*

Your agent will check prerequisites, install dependencies, ask 5 quick questions about your target platform, format (product demos, talking-head clips, faceless tutorials, vertical Shorts/Reels, etc.), language, visual style, captions, and audio—then rewrite `STYLE_GUIDE.md`, `AGENTS.md`, `templates/hyperframes-project/`, and `tools/new_project.py` to match.

See **[CUSTOMIZE.md](CUSTOMIZE.md)** for format recipes and customization ideas.

---

## Pipeline Overview

```text
  [1. Plan Together]        brief.md + reference/ + STYLE_GUIDE.md
          │
          ▼
  [2. Record Once]          OBS 3840×1080 dual-width .mkv — or separate screen/webcam files
          │
          ▼
  [3. One-Shot Prep]        tools/prep.py
          │                  ├─ tools/ingest.py      -> screen.mp4 / webcam.mp4 (30fps CFR)
          │                  │                          + voice_clean.wav (DeepFilterNet3 / FFmpeg)
          │                  ├─ tools/transcribe.py  -> word-level transcript.json / .srt / .txt
          │                  └─ tools/captions.py    -> deterministic captions_data.{json,js}
          ▼
  [4. Cut & Tighten]        cuts.json -> tools/cut.py (frame-snapped video/audio cuts + speed-ramps
          │                                            + optional webcam crop + remapped captions)
          ▼
  [5. Mix Audio]            cues.json -> tools/audio_mix.py (-14 LUFS voice + ducked music + SFX)
          │
          ▼
  [6. Compose & Render]     HyperFrames (index.html + optional compositions/vertical.html)
                            check -> snapshot -> preview -> render MP4
```

---

## Manual Quickstart & Installation

### Prerequisites
- **FFmpeg 5.1+ with `libx264`** (`ffmpeg` & `ffprobe`)
  - **Fedora:** Install full `ffmpeg` from RPM Fusion (Fedora's default `ffmpeg-free` omits `libx264`).
  - **Ubuntu / Debian / WSL2:** Ubuntu 24.04+ ships FFmpeg 6+ (`sudo apt install ffmpeg`). Ubuntu 22.04 ships FFmpeg 4.4, which lacks `-fps_mode`; upgrade or install a 5.1+ static build.
  - **macOS:** `brew install ffmpeg` *(Apple Silicon / macOS 14+ recommended; `onnxruntime` prebuilt wheels do not support Intel Macs)*.
  - **Windows:** `winget install Gyan.FFmpeg`
- **uv** (Python package manager — https://docs.astral.sh/uv/)
- **Node.js 22.19+** (`node` & `npm`, required by HyperFrames)
- **OBS Studio** *(optional — only needed if using the dual-width capture profile; `tools/prep.py` and `tools/ingest.py` also accept any `.mp4`/`.mkv`/`.mov` screen or webcam files)*

### 1. Clone & Run Setup
```bash
git clone https://github.com/J-Busch/ai-video-pipeline.git
cd ai-video-pipeline

# Checks prerequisites (including FFmpeg 5.1+, libx264, Node 22.19+), installs Python + Node deps, and ensures HyperFrames browser:
./setup.sh

# Or also install the pre-configured 3840×1080 OBS dual-width profile:
./setup.sh --install-obs
```
*(Run `./setup.sh --check` anytime to verify your environment. On your very first transcription run, `faster-whisper` downloads the selected Whisper model once—~244 MB for `small.en`—and caches it locally.)*

**Windows note:** Run `./setup.sh` inside WSL2 or Git Bash, or run the three setup steps directly in PowerShell:
```powershell
uv sync
npm install
npx hyperframes browser ensure
```

### 2. Optional Add-Ons
- **Neural Voice Denoising (DeepFilterNet3):** Download the `deep-filter` release binary for your OS from https://github.com/Rikorose/DeepFilterNet/releases and place it at `bin/deep-filter` (`chmod +x bin/deep-filter`) or anywhere on your `PATH`. If omitted, `tools/ingest.py` automatically falls back to FFmpeg's built-in denoiser (`afftdn`).
- **On-Demand Stock SFX, Music & B-Roll:** `./setup.sh` copies `.env.example` to `.env` automatically. Add free API keys for Freesound, Jamendo, and/or Pixabay whenever you want to search those APIs.

---

## Workspace Layout

```text
ai-video-pipeline/
├── setup.sh                  # One-command prerequisite check & installer
├── AGENTS.md                 # Workspace workflow & onboarding instructions for AI agents
├── CLAUDE.md                 # Claude Code entry point (loads AGENTS.md)
├── STYLE_GUIDE.md            # Customizable positioning, structure, and visual style guide
├── CUSTOMIZE.md              # Recipes & AI onboarding prompt to adapt for any video type
├── IDEAS.md                  # Episode backlog & production statuses
├── templates/
│   └── hyperframes-project/  # Editable HTML templates + HyperFrames project boilerplate
├── obs-template/             # Portable OBS dual-width profile (+ Linux scene) installer
├── tools/
│   ├── new_project.py        # Scaffold projects/<slug>/ (--format, --layout, brief.md, reference/)
│   ├── prep.py               # One-shot post-recording runner (ingest -> transcribe -> captions)
│   ├── ingest.py             # Split dual-width OBS or separate screen/webcam -> 30fps CFR + cleaned voice
│   ├── transcribe.py         # Local CPU word-level transcription (JSON + SRT + TXT) via faster-whisper
│   ├── cut.py                # Frame-snapped jump-cuts, speed-ramps, webcam crop + transcript/caption remap
│   ├── captions.py           # Convert transcript.json -> deterministic captions_data.{json,js}
│   ├── audio_mix.py          # Mix voice + auto-ducked background music + timed SFX cues (-14 LUFS)
│   ├── sfx_search.py         # Search local catalog, Freesound SFX API, and Jamendo music API
│   └── broll_search.py       # Search & download Pixabay stock images and B-roll videos
├── assets/
│   ├── catalog.json          # Auto-synced index of local SFX and music
│   ├── sfx/                  # Local sound effects (includes 6 bundled CC0 starter sounds)
│   ├── music/                # Local background music tracks (gitignored by default)
│   ├── broll/                # Downloaded stock B-roll / images (gitignored by default)
│   └── style-references/     # Visual/motion inspiration screenshots or notes
├── recordings/               # Raw captures (gitignored)
└── projects/                 # Individual video projects (gitignored by default)
```

---

## OBS Studio Setup (Record Once, Frame Freely)

A portable OBS Studio **Profile** (`AI Demo (Dual-Width 3840x1080)`) lives in `obs-template/` (along with a Linux PipeWire/V4L2/PulseAudio scene collection). Run `bash obs-template/install_to_obs.sh` (close OBS first; existing configs are backed up automatically):

- **Canvas:** `3840×1080 @ 30fps` (left `1920×1080` = Screen Capture at `0,0`, right `1920×1080` = Webcam at `1920,0`, plus Mic/Aux)
- **Output:** Crash-safe `.mkv` saved directly to `recordings/`
- **Why dual-width?** Keeping screen and webcam as two full-res side-by-side streams in one file guarantees **zero A/V sync drift** while letting CSS/GSAP place, zoom, crop, or stack them freely for both `16:9` landscape and `9:16` vertical renders.
- **Selecting in OBS:** Open OBS and switch **Profile → `AI Demo (Dual-Width 3840x1080)`**.
  - **Linux:** Also switch **Scene Collection → `AI Demo (Screen + Webcam)`**, verify your screen/webcam/mic sources, and record a 5-second test clip.
  - **macOS & Windows:** The bundled scene file uses Linux-only source types (PipeWire/V4L2/PulseAudio), so create a fresh Scene Collection and add your OS-native **Screen Capture** (`0,0`, `1920×1080`), **Video Capture Device** (`1920,0`, `1920×1080`), and **Audio Input Capture (Mic)**, then record a 5-second test clip to verify both video halves and mic audio.
- **No OBS?** `tools/prep.py` also accepts separate files (`--screen screen.mp4 --webcam cam.mp4`), screen-only (`--screen screen.mp4`), or talking-head webcam/phone clips (`--webcam cam.mov`).

---

## End-to-End Workflow

### 1. Scaffold & Plan Together
```bash
# Default: 16:9 landscape with screen + webcam
uv run python tools/new_project.py my-demo --title "My Video Demo"

# Add 9:16 vertical cut sharing the same media/:
uv run python tools/new_project.py my-demo --vertical

# Vertical-first talking-head short (9:16 index.html, webcam only):
uv run python tools/new_project.py my-short --format vertical --layout webcam

# Faceless screen tutorial (16:9 index.html, screen only):
uv run python tools/new_project.py my-tutorial --layout screen
```
Collaboratively fill out `projects/my-demo/brief.md` (audience, hook, beats, privacy/redaction checklist) and drop source scripts, notes, or inspiration into `projects/my-demo/reference/`.

### 2. Record
Record straight into `recordings/` (or save your video file anywhere). If you stumble, pause 1–2 seconds and re-say the line instead of restarting.

### 3. Prep Raw Footage (One Command)
Tell your agent *"I've got a new recording"*, or run:
```bash
# Auto-picks the newest recording in recordings/ -> ingest -> transcribe -> captions_data
uv run python tools/prep.py --project my-demo

# Separate screen + webcam files, or talking-head webcam only:
uv run python tools/prep.py --project my-demo --screen recordings/screen.mp4 --webcam recordings/cam.mp4
uv run python tools/prep.py --project my-short --webcam recordings/phone_clip.mov

# Secondary take / B-roll (writes to media_take2/ without overwriting media/):
uv run python tools/prep.py --project my-demo --input recordings/take2.mkv --take take2

# Non-English speech (auto-switches from small.en to multilingual small model):
uv run python tools/prep.py --project my-demo --language es

# Ultrawide single monitor (prevent automatic side-by-side split):
uv run python tools/prep.py --project my-demo --no-split
```

### 4. Cut & Tighten *(Optional)*
Review `projects/my-demo/media/transcript.txt` and define keep-ranges (and optional speed-ramps or multi-take splices) in `projects/my-demo/cuts.json`:
```json
[
  {"start": 1.20, "end": 18.40, "label": "hook"},
  {"start": 21.00, "end": 49.60, "label": "demo"},
  {"start": 49.60, "end": 62.00, "speed": 2.5, "mute_voice": true, "label": "fast-forward"},
  {"start": 4.00, "end": 22.00, "dir": "../media_take2", "label": "clean-outro"}
]
```
Run `tools/cut.py` *(on PowerShell, put arguments on one line or use `` ` `` instead of `\`)*:
```bash
uv run python tools/cut.py --media-dir projects/my-demo/media --cuts projects/my-demo/cuts.json

# Optional: crop/reframe webcam cleanly during the cut pass:
uv run python tools/cut.py --media-dir projects/my-demo/media --cuts projects/my-demo/cuts.json --webcam-vf "crop=1440:810:240:85,scale=1920:1080:flags=lanczos"
```
This outputs frame-snapped `screen_cut.mp4`, `webcam_cut.mp4`, `voice_cut.wav`, `cut_map_cut.json`, remapped `transcript_cut.*`, and synced `captions_data_cut.{json,js}`.

### 5. Curate & Mix Audio
Search the bundled CC0 starter sounds or pull CC0 SFX / CC music (with optional API keys in `.env`):
```bash
uv run python tools/sfx_search.py local "click"
uv run python tools/sfx_search.py freesound "soft whoosh" --cc0
uv run python tools/sfx_search.py jamendo "minimal ambient" --instrumental
```
Define timed SFX cues in `projects/my-demo/cues.json`:
```json
[
  {"file": "assets/sfx/starter_soft_whoosh.wav", "at": 4.80, "volume_db": -10},
  {"file": "assets/sfx/starter_ui_click.wav", "at": 12.35, "volume_db": -8}
]
```
Mix voice + timed SFX cues (and optional auto-ducked background music) to `-14 LUFS`:
```bash
uv run python tools/audio_mix.py --voice projects/my-demo/media/voice_cut.wav --cues projects/my-demo/cues.json --output projects/my-demo/media/final_mix.wav

# Optional: add --music assets/music/your-track.mp3 --music-db -18 for auto-ducked music
```

### 6. Compose, Inspect & Render in HyperFrames
Update `projects/my-demo/index.html` with your final duration (from `cut_map_cut.json` or `media_info.json`), `_cut` / `final_mix.wav` sources, and `<script src="./media/captions_data_cut.js"></script>`, then run from inside `projects/my-demo/`:
```bash
npx hyperframes check                                                              # Lint + timing/layout validation
npx hyperframes snapshot --at 1,5,15                                               # Inspect key PNG frames
npx hyperframes preview                                                            # Live Studio preview (agents: use --background)
npx hyperframes render --quality draft -o renders/draft.mp4                        # Fast draft MP4
npx hyperframes render --quality delivery -o renders/final.mp4                     # Full quality 16:9 MP4

# Optional 9:16 vertical verification & render:
npx hyperframes snapshot -c compositions/vertical.html --at 1,5,15
npx hyperframes render -c compositions/vertical.html --quality delivery -o renders/vertical.mp4
```

---

## CPU-Only Best Practices
- Stick to **1080p @ 30fps** for crisp UI text and fast renders.
- Avoid heavy CSS `backdrop-filter: blur()`—use clean fills, borders, and shadows instead.
- Iterate with `npx hyperframes preview` and `snapshot --at ...` before running full renders.
- Run `npx hyperframes browser ensure` (included in `./setup.sh`) for fast `chrome-headless-shell` frame capture.

## License
Code and templates are licensed under the [MIT License](LICENSE). Bundled starter sound effects in `assets/sfx/` are CC0 / Public Domain (see [assets/catalog.json](assets/catalog.json) for sources).
