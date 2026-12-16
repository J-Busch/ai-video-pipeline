# Customize This Pipeline for Your Own Videos

Because the entire workflow is plain Markdown (`AGENTS.md`, `STYLE_GUIDE.md`, `brief.md`), small Python scripts (`tools/`), and editable HTML/CSS/GSAP templates (`templates/hyperframes-project/`), you can reshape it for almost any video format—without writing an editing plugin from scratch.

---

## Option 1: Let Your AI Agent Customize It for You *(Fastest)*

Open this repo in your AI coding agent (**Claude Code**, **Antigravity**, **Cursor**, **Codex**, etc.) and paste this onboarding prompt:

> *"Read `README.md`, `AGENTS.md`, and `STYLE_GUIDE.md`. Make sure my local environment is set up (`./setup.sh`), then interview me with 5 quick questions about my target platform/language, video format (screen demo, talking-head, faceless explainer, vertical shorts, etc.), audience/tone, visual vibe & captions, and audio preferences. Once I answer, update `STYLE_GUIDE.md`, `AGENTS.md`, the HTML templates in `templates/hyperframes-project/`, and the brief template in `tools/new_project.py` to match my workflow."*

Your agent will install dependencies, interview you, lock in your house rules in `STYLE_GUIDE.md`, and tailor your starter templates so every future video matches your style out of the box.

---

## Option 2: Recipes by Video Type

| Video Type | Recording / Input | Key Tweaks |
|---|---|---|
| **Software / Automation Demos** *(default)* | Dual-width OBS (`3840×1080`) or `--screen` + `--webcam` | `new_project.py my-demo` (`16:9` dual layout), word-synced captions, zooms, architecture diagrams, code spotlight cards. |
| **Talking-Head LinkedIn / Shorts / Reels** | Webcam or phone clip (`tools/prep.py --project my-short --webcam cam.mov`) | `new_project.py my-short --format vertical --layout webcam` (`1080×1920`), bold centered kinetic captions from `captions_data.js`, tight jump-cuts via `cut.py`. |
| **Faceless Tutorials / Product Changelogs** | Screen-only recording (`tools/prep.py --project my-tut --screen screen.mp4`) | `new_project.py my-tut --layout screen` (no webcam layer), smooth zoom/pan keyframes, window framing, and step badges. |
| **Personalized Client Pitch / Outreach Videos** | Reusable HTML template + HyperFrames `--variables` | Declare variables in `index.html` (`company`, `headline`, `accentColor`) and batch-render with `npx hyperframes render --batch rows.json`. |

---

## Option 3: Build Your Own From Scratch *(The 5-Part Blueprint)*

You don't even have to use this exact repo—the pattern works with any local tools you prefer:

1. **Capture clean synced inputs** — Record screen + webcam in one dual-width OBS file (`3840×1080`) *or* any separate files; convert to 30fps CFR with 1-second keyframes so frame seeking stays exact.
2. **Automate boring prep with scripts** — Split streams, denoise/normalize voice (FFmpeg + optional DeepFilterNet3), and extract word-level timestamps locally (`faster-whisper`).
3. **Keep cuts & audio as plain JSON** — Store keep-ranges/speed-ramps in `cuts.json` and SFX timestamps in `cues.json` so both humans and AI agents can read, diff, and re-run them deterministically.
4. **Represent the edit as code** — Use HTML/CSS/GSAP via HyperFrames (or Remotion / Motion Canvas) so layout, captions, diagrams, and zooms are editable through prompts and verifiable via frame snapshots.
5. **Give your AI agent persistent context** — Put your rules in `AGENTS.md`, your brand/format decisions in `STYLE_GUIDE.md`, and each episode's plan in `projects/<slug>/brief.md`.
