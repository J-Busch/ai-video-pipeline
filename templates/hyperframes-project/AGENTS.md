# HyperFrames Composition Project

This folder is a [HyperFrames](https://hyperframes.heygen.com) video: HTML, CSS, and seekable
animations (GSAP by default) that the `hyperframes` CLI previews in the browser and renders to MP4.

## Documentation & Optional Skills

- **Local CLI docs (always available, offline):**
  ```bash
  npx hyperframes docs <topic>
  ```
  Topics: `data-attributes`, `gsap`, `compositions`, `rendering`, `examples`, `troubleshooting`
- **Online docs index:** `https://hyperframes.heygen.com/llms.txt`
- **Optional HyperFrames agent skills:** If the user has installed HyperFrames skills (e.g., `/hyperframes`, `/hyperframes-cli`), follow them. If not installed, the rules below and `npx hyperframes docs` are self-sufficient.

## Commands

Run from inside this project directory (resolves the workspace's installed `hyperframes` binary):

```bash
npm run dev                           # human-operated foreground Studio preview
npx hyperframes preview --background  # agent-safe persistent Studio preview
npx hyperframes preview --status      # verify the persistent preview is listening
npx hyperframes preview --stop        # stop it when review is finished
npx hyperframes check                 # lint + runtime + layout + motion + contrast
npx hyperframes snapshot --at 1,3,5   # capture PNG frames at those timestamps to inspect visually
npx hyperframes render --quality draft -o renders/draft.mp4      # fast draft render
npx hyperframes render --quality delivery -o renders/final.mp4   # full quality MP4
npx hyperframes docs <topic>          # local reference docs
```

> **Agents must use `npx hyperframes preview --background` for Studio handoff.** Verify with
> `preview --status`, keep it alive through user review, and stop it with `preview --stop` afterward.

## Project Structure

- `index.html` — main composition (root timeline)
- `compositions/` — optional alternate or sub-compositions (e.g., `vertical.html`)
- `media/` — ingested/cut video, audio, transcript, and `captions_data*.js`
- `reference/` — source scripts, screenshots, and notes for this episode
- `renders/` — rendered MP4 outputs
- `brief.md` — collaborative plan, hook, beats, and privacy checklist
- `meta.json` — project metadata (`id`, `name`, `createdAt`)

## Linting & Visual Verification — ALWAYS RUN AFTER CHANGES

After creating or editing any `.html` composition, **always** run:

```bash
npx hyperframes check
```

Fix all errors before presenting the result, and inspect key moments with:

```bash
npx hyperframes snapshot --at <seconds>
# For a standalone vertical cut:
npx hyperframes snapshot -c compositions/vertical.html --at <seconds>
```

A passing `check` does not guarantee visual polish—always read the captured PNG frames before rendering.

## Key Rules

1. Every timed element needs `data-start` and `data-duration` (do not nest `<video data-start=...>` or `<audio data-start=...>` inside another element that also has `data-start`).
2. Give timed visual elements `class="clip"`. Never animate `autoAlpha` or `visibility` on `.clip` elements—animate `opacity` only.
3. Register one paused root timeline per composition on `window.__timelines`:
   ```js
   window.__timelines = window.__timelines || {};
   window.__timelines["composition-id"] = gsap.timeline({ paused: true });
   ```
   Child timelines added to the root must not be paused.
4. Use a separate `<audio>` element for cleaned/mixed voiceover (`voice_clean.wav`, `voice_cut.wav`, or `final_mix.wav`), and keep `<video>` elements `muted` to avoid double audio.
5. Only deterministic logic — no `Date.now()`, no `Math.random()`, and no `fetch()` (load captions synchronously via `<script src="./media/captions_data.js"></script>`).
