#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
RECORDINGS_DIR="${RECORDINGS_DIR:-$REPO_ROOT/recordings}"

OS_TYPE="$(uname -s)"

# Auto-detect OBS Studio config directory across Linux (Flatpak or native), macOS, and Windows Git Bash
detect_obs_dir() {
  if [[ -n "${OBS_CONFIG_DIR:-}" ]]; then
    echo "$OBS_CONFIG_DIR"
    return
  fi
  case "$OS_TYPE" in
    Darwin)
      echo "$HOME/Library/Application Support/obs-studio"
      ;;
    MINGW*|MSYS*|CYGWIN*)
      if [[ -n "${APPDATA:-}" ]]; then
        if command -v cygpath >/dev/null 2>&1; then
          echo "$(cygpath -u "$APPDATA")/obs-studio"
        else
          echo "$APPDATA/obs-studio"
        fi
      else
        echo "Error: Could not detect %APPDATA% for Windows OBS. Set OBS_CONFIG_DIR manually." >&2
        exit 1
      fi
      ;;
    *)
      if [[ -d "$HOME/.var/app/com.obsproject.Studio/config/obs-studio" ]]; then
        echo "$HOME/.var/app/com.obsproject.Studio/config/obs-studio"
      elif [[ -d "$HOME/.config/obs-studio" ]]; then
        echo "$HOME/.config/obs-studio"
      elif command -v flatpak >/dev/null 2>&1 && flatpak info com.obsproject.Studio >/dev/null 2>&1; then
        echo "$HOME/.var/app/com.obsproject.Studio/config/obs-studio"
      else
        echo "$HOME/.config/obs-studio"
      fi
      ;;
  esac
}

if command -v pgrep >/dev/null 2>&1 && pgrep -x obs >/dev/null 2>&1; then
  echo "Warning: OBS Studio appears to be running. Close OBS before installing (or restart OBS afterward) so changes are not overwritten." >&2
fi

OBS_CONFIG_DIR="$(detect_obs_dir)"
PROFILE_DIR="$OBS_CONFIG_DIR/basic/profiles/AI_Demo_DualWidth"
SCENES_DIR="$OBS_CONFIG_DIR/basic/scenes"
TIMESTAMP="$(date +%Y%m%d-%H%M%S)"

mkdir -p "$RECORDINGS_DIR" "$PROFILE_DIR" "$SCENES_DIR"

# On Windows Git Bash, convert POSIX path to Windows path for OBS basic.ini
INI_RECORDINGS_DIR="$RECORDINGS_DIR"
case "$OS_TYPE" in
  MINGW*|MSYS*|CYGWIN*)
    if command -v cygpath >/dev/null 2>&1; then
      INI_RECORDINGS_DIR="$(cygpath -m "$RECORDINGS_DIR")"
    fi
    ;;
esac

# Back up any previously customized profile/scene before updating
if [[ -f "$PROFILE_DIR/basic.ini" ]]; then
  cp "$PROFILE_DIR/basic.ini" "$PROFILE_DIR/basic.ini.bak.$TIMESTAMP"
  echo "Backed up existing profile to: $PROFILE_DIR/basic.ini.bak.$TIMESTAMP"
fi

escaped_dir="${INI_RECORDINGS_DIR//&/\\&}"
sed "s|__RECORDINGS_DIR__|${escaped_dir}|g" \
  "$SCRIPT_DIR/profiles/AI_Demo_DualWidth/basic.ini" \
  > "$PROFILE_DIR/basic.ini"

if [[ "$OS_TYPE" == "Linux" ]]; then
  if [[ -f "$SCENES_DIR/AI_Demo_Screen_Webcam.json" ]]; then
    cp "$SCENES_DIR/AI_Demo_Screen_Webcam.json" "$SCENES_DIR/AI_Demo_Screen_Webcam.json.bak.$TIMESTAMP"
    echo "Backed up existing scene to:   $SCENES_DIR/AI_Demo_Screen_Webcam.json.bak.$TIMESTAMP"
  fi
  cp "$SCRIPT_DIR/scenes/AI_Demo_Screen_Webcam.json" \
     "$SCENES_DIR/AI_Demo_Screen_Webcam.json"
fi

# Only seed global.ini and user.ini on a brand-new OBS install (Linux only for scene collection)
if [[ ! -f "$OBS_CONFIG_DIR/user.ini" && "$OS_TYPE" == "Linux" ]]; then
  cp "$SCRIPT_DIR/user.ini" "$OBS_CONFIG_DIR/user.ini"
fi
if [[ ! -f "$OBS_CONFIG_DIR/global.ini" ]]; then
  cp "$SCRIPT_DIR/global.ini" "$OBS_CONFIG_DIR/global.ini"
fi

echo ""
echo "Installed OBS 3840x1080 dual-width profile into: $OBS_CONFIG_DIR"
echo "Recordings will save to:                         $INI_RECORDINGS_DIR"
echo ""
echo "Next steps in OBS Studio:"
echo "  1. Select Profile -> 'AI Demo (Dual-Width 3840x1080)'."
if [[ "$OS_TYPE" == "Linux" ]]; then
  echo "  2. Select Scene Collection -> 'AI Demo (Screen + Webcam)'."
  echo "  3. Confirm Screen Capture, Webcam, and Mic/Aux levels, then record a 5-second test clip."
else
  echo "  2. Create a new Scene Collection (the bundled scene JSON uses Linux PipeWire/V4L2/PulseAudio sources)."
  echo "  3. Add your OS-native Screen Capture (position 0,0 size 1920x1080), Video Capture Device / Webcam"
  echo "     (position 1920,0 size 1920x1080), and Audio Input Capture (Mic), then record a 5-second test clip."
fi
