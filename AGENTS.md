# AI Video Editing Pipeline — Agent Guide

This workspace produces local-first, prompt-iterated videos using **OBS Studio**, **FFmpeg**, **faster-whisper**, **HyperFrames**, and optional **DeepFilterNet3**.

---

## First-Time Setup & Onboarding Interview

When a user first clones this repository (or asks you to set up / adapt the pipeline for their own videos):

1. **Ensure the environment is set up:**
   - Check whether `.venv/` and `node_modules/` exist. If not, run `./setup.sh` (or `./setup.sh --install-obs` if they want the 3840×1080 dual-width OBS profile installed).
   - On Windows without Bash/WSL2, run the equivalent directly: `uv sync`, `npm install`, `npx hyperframes browser ensure`.
   - If any prerequisite is missing or outdated (`ffmpeg >= 5.1` with `libx264`, `ffprobe`, `uv`, or `node >= 22.19.0`), give the exact install command for their OS before continuing.
2. **Run the Onboarding Interview (if `STYLE_GUIDE.md` is still unconfigured or the user asks to customize):**
   - Ask **5 concise questions** (see [CUSTOMIZE.md](CUSTOMIZE.md)):
     1. **Target platform, aspect ratio & language** (e.g., LinkedIn 16:9, YouTube 16:9, Shorts/Reels/TikTok 9:16, or both; spoken language if non-English)
     2. **Video format & capture setup** (e.g., dual-width screen + webcam demo, talking-head only, faceless screen tutorial, product walkthrough, or pitch video)
     3. **Audience, tone & narrative arc** (e.g., practical builder-teacher, punchy creator, concise changelog)
     4. **Visual vibe & captions** (dark vs light theme, typography, framing, mute-first always-on captions vs minimal/none)
     5. **Audio & sound design** (voice-only vs subtle background music, UI SFX clicks/whooshes, optional DeepFilterNet3 neural denoiser)
   - After they answer, **rewrite**:
     - [STYLE_GUIDE.md](STYLE_GUIDE.md) with their settled format, positioning, visual identity, and audio rules
     - This `AGENTS.md` (default `--format`/`--layout`/`--language` flags and workflow tweaks)
     - Starter HTML templates in `templates/hyperframes-project/` (`index.landscape.html` and/or `index.vertical.html`) and the `brief.md` template in `tools/new_project.py` so every new project matches their workflow out of the box.

---

## Core Rules for Every Project

1. **Plan `brief.md` together before recording.**
   - Do not unilaterally finalize a video's angle, hook, or shot list—collaborate with the user in `projects/<slug>/brief.md` to align on audience, hook, core value, beats, and recording approach first.
2. **Read [STYLE_GUIDE.md](STYLE_GUIDE.md) before designing or editing.**
   - Honor every settled decision in `STYLE_GUIDE.md`.
   - Never assume visual style from a past project while items in `STYLE_GUIDE.md` are marked `TBD`. Propose 2–3 concise options and confirm with the user.
3. **Read the project's `brief.md` and `reference/` folder.**
   - Every project can include source scripts, architecture notes, screenshots, or style references in `projects/<slug>/reference/`.
4. **Handle `"I have a new recording"` end-to-end.**
   - When the user has a new recording ready:
     1. Confirm (or scaffold with `tools/new_project.py`) the target project slug under `projects/<slug>/`.
     2. Run `uv run python tools/prep.py --project <slug>` (pass `--screen`/`--webcam` for separate/talking-head files, `--take <name>` for additional B-roll/retakes so `media/` is not overwritten, `--no-split` for ultrawide single monitors, and `--language <code>` for non-English speech).
     3. Inspect `projects/<slug>/media/transcript.txt`, flag obvious retakes, pauses, or filler words, and align with the user on `cuts.json` before cutting.
5. **Enforce privacy & redaction checks.**
   - Screen recordings often expose `.env` files, API keys, local file paths, browser bookmarks, emails, or private customer data. Always inspect key frames and confirm nothing sensitive is visible before final render.
6. **Complete the Edit-to-Composition Handoff cleanly.**
   - Before running `npx hyperframes check` or rendering, verify `index.html` (and `compositions/vertical.html` if used) has been updated from the 10-second starter placeholder:
     - Set `data-duration` on `#root` and all media clips from `media/cut_map_cut.json` (`total_duration`)—or `media/media_info.json` (`duration_sec`) if uncut.
     - Point `<video>` / `<audio>` `src` attributes to the final cut/mixed files (`./media/screen_cut.mp4`, `./media/webcam_cut.mp4`, `./media/final_mix.wav`—or `voice_cut.wav`/`voice_clean.wav` if skipping `audio_mix.py`).
     - Include `<script src="./media/captions_data_cut.js"></script>` (or `captions_data.js` if uncut) so captions render deterministically from `window.__CAPTIONS__`.
7. **Follow the project's local HyperFrames `AGENTS.md`.**
   - Never nest `<video data-start=...>` or `<audio data-start=...>` inside another element with `data-start`.
   - Never animate `autoAlpha` or `visibility` on `.clip` elements (animate `opacity` only).
   - Never use `fetch()`, `Date.now()`, or `Math.random()` inside compositions.
   - Always run `npx hyperframes check`, visually inspect frames with `npx hyperframes snapshot --at ...` (and `-c compositions/vertical.html` when vertical exists), and use `npx hyperframes preview --background` for Studio handoff.

---

## The 6-Stage Workflow

1. **Scaffold & Plan Together**
   - `uv run python tools/new_project.py <slug> [--title "..."] [--format landscape|vertical|both] [--layout dual|screen|webcam]`
   - Collaboratively fill out `projects/<slug>/brief.md` and drop supporting files into `projects/<slug>/reference/`.
2. **Record (OBS Dual-Width or Separate Files)**
   - Recommended for demos: OBS `3840×1080 @ 30fps` (left = screen, right = webcam) saved to `recordings/*.mkv`.
   - Or use any `.mp4`/`.mkv`/`.mov` screen/webcam recording via `tools/prep.py --screen ... --webcam ...` (or `--webcam ...` alone for talking-head).
3. **Prep (One Command)**
   - `uv run python tools/prep.py --project <slug>` *(auto-picks the newest file in `recordings/`)*
   - Runs `ingest.py` (split streams + 30fps CFR + DeepFilterNet3 or FFmpeg voice cleanup) → `transcribe.py` (word-level JSON/SRT/TXT) → `captions.py` (deterministic `captions_data.{json,js}`).
   - Use `--take <name>` for additional takes or B-roll captures to splice in later.
4. **Cut & Tighten *(Optional)***
   - Review `media/transcript.txt` with the user, define keep-ranges (and optional speed-ramps or multi-take splices) in `projects/<slug>/cuts.json`, and run:
     `uv run python tools/cut.py --media-dir projects/<slug>/media --cuts projects/<slug>/cuts.json`
   - Optional: pass `--webcam-vf "crop=...,scale=1920:1080:flags=lanczos"` to reframe or crop the webcam during the cut pass.
   - Outputs frame-snapped `screen_cut.mp4`, `webcam_cut.mp4`, `voice_cut.wav`, `cut_map_cut.json`, remapped `transcript_cut.*`, and synced `captions_data_cut.{json,js}`.
5. **Audio Mix**
   - Search local SFX or optional APIs via `tools/sfx_search.py`, define timed cues in `projects/<slug>/cues.json`, and run `tools/audio_mix.py` → `media/final_mix.wav` (`-14 LUFS`, optional auto-ducked music).
6. **Compose, Verify & Render (HyperFrames)**
   - Primary master: `projects/<slug>/index.html`
   - Optional secondary vertical cut: `projects/<slug>/compositions/vertical.html` (`1080×1920`), verified with `npx hyperframes snapshot -c compositions/vertical.html --at ...` and rendered with `npx hyperframes render -c compositions/vertical.html --quality delivery`
   - Always validate with `npx hyperframes check` and inspect key moments with `npx hyperframes snapshot --at ...` before running `npx hyperframes render --quality delivery`.

---

## Workspace Layout

```text
ai-video-pipeline/
├── setup.sh                  # One-command prerequisite check & installer
├── AGENTS.md                 # This file — workflow & onboarding rules for AI agents
├── CLAUDE.md                 # Claude Code entry point (loads AGENTS.md)
├── STYLE_GUIDE.md            # Customizable brand, format, and visual style guide
├── CUSTOMIZE.md              # 5-question AI onboarding prompt & format recipes
├── IDEAS.md                  # Episode backlog & statuses
├── README.md                 # Setup & operator guide
├── templates/
│   └── hyperframes-project/  # Editable HTML templates + HyperFrames boilerplate
├── obs-template/             # Pre-configured OBS dual-width profile (+ Linux scene) installer
├── assets/
│   ├── catalog.json          # Indexed local SFX and music
│   ├── sfx/                  # Sound effects (bundled CC0 starter sounds)
│   ├── music/                # Local background music tracks
│   ├── broll/                # Downloaded stock clips/images
│   └── style-references/     # Visual/motion inspiration screenshots or notes
├── recordings/               # Raw captures (gitignored)
├── tools/
│   ├── new_project.py        # Scaffold project + brief.md + reference/ + HTML from templates/
│   ├── prep.py               # One-shot post-recording runner (ingest -> transcribe -> captions)
│   ├── ingest.py             # Split dual-width OBS or separate screen/webcam -> CFR + voice cleanup
│   ├── transcribe.py         # Local CPU faster-whisper word-level JSON + SRT + TXT
│   ├── cut.py                # Frame-snapped jump-cuts/speed-ramps + webcam crop + transcript remap
│   ├── captions.py           # Convert transcript.json -> deterministic captions_data.{json,js}
│   ├── audio_mix.py          # Mix voice + auto-ducked music + timed SFX cues (-14 LUFS)
│   ├── sfx_search.py         # Search local catalog, Freesound SFX API, Jamendo music API
│   └── broll_search.py       # Search/download Pixabay stock video & images
└── projects/                 # Individual video projects (gitignored by default)
```
