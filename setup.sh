#!/usr/bin/env bash
set -euo pipefail

# One-command setup & environment check for the AI Video Editing Pipeline.
#
# Usage:
#   ./setup.sh                  # Check prerequisites, install Python + Node deps, set up HyperFrames browser
#   ./setup.sh --check          # Verify prerequisites and local setup without installing anything
#   ./setup.sh --install-obs    # Also install the pre-configured 3840x1080 dual-width OBS profile & scene

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$REPO_ROOT"

CHECK_ONLY=0
INSTALL_OBS=0

for arg in "$@"; do
  case "$arg" in
    --check) CHECK_ONLY=1 ;;
    --install-obs) INSTALL_OBS=1 ;;
    -h|--help)
      sed -n '3,10p' "$0" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *)
      echo "Unknown option: $arg (use --help)" >&2
      exit 1
      ;;
  esac
done

missing=0
check_cmd() {
  local cmd="$1"
  local hint="$2"
  if command -v "$cmd" >/dev/null 2>&1; then
    printf "  [ok] %-12s %s\n" "$cmd" "$(command -v "$cmd")"
  else
    printf "  [missing] %-12s -> %s\n" "$cmd" "$hint"
    missing=1
  fi
}

check_ffmpeg_caps() {
  if ! command -v ffmpeg >/dev/null 2>&1; then
    return
  fi
  local ver_line ver major minor
  ver_line="$(ffmpeg -version 2>/dev/null | head -n 1 || true)"
  ver="$(echo "$ver_line" | sed -nE 's/^ffmpeg version n?([0-9]+\.[0-9]+).*/\1/p')"
  if [[ -n "$ver" ]]; then
    major="${ver%%.*}"
    minor="${ver#*.}"
    if (( major > 5 )) || { (( major == 5 )) && (( minor >= 1 )); }; then
      printf "  [ok] %-12s %s (>= 5.1 required for -fps_mode cfr)\n" "ffmpeg ver" "$ver"
    else
      printf "  [outdated] %-12s %s -> FFmpeg >= 5.1 is required (Ubuntu 22.04/WSL2 ships 4.4; upgrade or install a newer static build)\n" "ffmpeg ver" "$ver"
      missing=1
    fi
  else
    printf "  [ok] %-12s %s\n" "ffmpeg ver" "$ver_line"
  fi

  local encoders
  encoders="$(ffmpeg -hide_banner -encoders 2>/dev/null || true)"
  if grep -qE '[[:space:]]libx264([[:space:]]|$)' <<<"$encoders"; then
    printf "  [ok] %-12s libx264 encoder available\n" "ffmpeg x264"
  else
    printf "  [missing] %-12s libx264 encoder missing -> On Fedora install full FFmpeg from RPM Fusion (not ffmpeg-free); on Ubuntu install ffmpeg; on macOS 'brew install ffmpeg'\n" "ffmpeg x264"
    missing=1
  fi
}

check_node_version() {
  if ! command -v node >/dev/null 2>&1; then
    return
  fi
  local raw ver major minor
  raw="$(node -v 2>/dev/null || true)"
  ver="${raw#v}"
  major="${ver%%.*}"
  minor="$(echo "$ver" | cut -d. -f2)"
  if [[ -n "$major" && -n "$minor" ]] && { (( major > 22 )) || { (( major == 22 )) && (( minor >= 19 )); }; }; then
    printf "  [ok] %-12s %s (>= 22.19 required by HyperFrames)\n" "node ver" "$raw"
  else
    printf "  [outdated] %-12s %s -> HyperFrames requires Node.js >= 22.19.0 (https://nodejs.org/)\n" "node ver" "$raw"
    missing=1
  fi
}

echo "Checking prerequisites..."
check_cmd "ffmpeg"  "Install FFmpeg 5.1+ with libx264 (Fedora: RPM Fusion 'ffmpeg', Ubuntu 24.04+: 'sudo apt install ffmpeg', macOS: 'brew install ffmpeg', Windows: 'winget install Gyan.FFmpeg')"
check_ffmpeg_caps
check_cmd "ffprobe" "Included with FFmpeg"
check_cmd "uv"      "Install uv: https://docs.astral.sh/uv/getting-started/installation/"
check_cmd "node"    "Install Node.js 22.19+: https://nodejs.org/"
check_node_version
check_cmd "npm"     "Included with Node.js"

if [[ -x "$REPO_ROOT/bin/deep-filter" ]]; then
  printf "  [ok] %-12s %s (neural voice denoiser)\n" "deep-filter" "$REPO_ROOT/bin/deep-filter"
elif command -v deep-filter >/dev/null 2>&1; then
  printf "  [ok] %-12s %s (neural voice denoiser)\n" "deep-filter" "$(command -v deep-filter)"
else
  printf "  [optional] deep-filter not found (tools/ingest.py will use FFmpeg denoiser fallback)\n"
fi

if [[ "$missing" -ne 0 ]]; then
  echo ""
  echo "Install or upgrade the prerequisite(s) above and re-run ./setup.sh."
  exit 1
fi

if [[ "$CHECK_ONLY" -eq 1 ]]; then
  echo ""
  echo "Check complete."
  [[ -d "$REPO_ROOT/.venv" ]] && echo "  [ok] Python .venv present" || echo "  [todo] Run ./setup.sh (or 'uv sync') to create .venv"
  [[ -d "$REPO_ROOT/node_modules" ]] && echo "  [ok] node_modules present" || echo "  [todo] Run ./setup.sh (or 'npm install') to install HyperFrames"
  [[ -f "$REPO_ROOT/.env" ]] && echo "  [ok] .env present" || echo "  [optional] Copy .env.example -> .env if you want Freesound/Jamendo/Pixabay API search"
  exit 0
fi

echo ""
echo "1/4 Creating working directories..."
mkdir -p recordings projects assets/sfx assets/music assets/broll assets/style-references

if [[ ! -f "$REPO_ROOT/.env" && -f "$REPO_ROOT/.env.example" ]]; then
  cp "$REPO_ROOT/.env.example" "$REPO_ROOT/.env"
  echo "  Created .env from .env.example (optional API keys for SFX/music/B-roll search)."
fi

echo ""
echo "2/4 Installing Python environment (uv sync)..."
uv sync

echo ""
echo "3/4 Installing Node/HyperFrames dependencies (npm install)..."
npm install

echo ""
echo "4/4 Ensuring HyperFrames headless browser..."
npx hyperframes browser ensure || echo "  Note: 'npx hyperframes browser ensure' skipped or failed; system Chromium will be used."

if [[ "$INSTALL_OBS" -eq 1 ]]; then
  echo ""
  echo "Installing OBS Studio dual-width template..."
  bash "$REPO_ROOT/obs-template/install_to_obs.sh"
fi

echo ""
echo "Setup complete! Next steps:"
echo "  1. Customize workflow:  Read CUSTOMIZE.md (or ask your AI agent to interview you)"
echo "  2. Optional OBS setup:  bash obs-template/install_to_obs.sh"
echo "  3. Scaffold a project:  uv run python tools/new_project.py my-first-video"
echo "  4. Plan together in:    projects/my-first-video/brief.md"
