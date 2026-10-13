#!/usr/bin/env python3
import json
import subprocess
import sys
import time

WAVE_FRAMES = [
    " ▃▅▃",
    "▃▅▇▅",
    "▅▇█▇",
    "▇█▇▅",
    "█▇▅▃",
    "▇▅▃ ",
    "▅▃ ▂",
    "▃ ▂▃",
]

PLAYER_ICONS = {
    "spotify": "",
    "firefox": "󰈹",
    "chromium": "",
    "chrome": "",
    "brave": "󰈹",
    "vlc": "󰕼",
    "default": "",
}


def get_player_info():
    """Returns (is_playing, icon, tooltip)"""
    try:
        res = subprocess.run(
            [
                "playerctl",
                "-a",
                "metadata",
                "--format",
                "{{status}}|{{playerName}}|{{artist}}|{{title}}|{{xesam:url}}",
            ],
            capture_output=True,
            text=True,
            timeout=1,
        )
        if res.returncode != 0 or not res.stdout.strip():
            return False, PLAYER_ICONS["default"], ""

        for line in res.stdout.strip().split("\n"):
            parts = line.split("|")
            if len(parts) < 4:
                continue
            status, player, artist, title = parts[0], parts[1], parts[2], parts[3]
            url = parts[4] if len(parts) > 4 else ""

            # Ignore wallpaper / video players (e.g. mpvpaper)
            if player.lower() == "mpv" and (
                "wallpaper" in url.lower()
                or "wallpaper" in title.lower()
                or title.endswith(".mp4")
                or title.endswith(".mkv")
            ):
                continue

            if status.lower() == "playing":
                icon = PLAYER_ICONS.get(player.lower(), PLAYER_ICONS["default"])
                tooltip_parts = []
                if title:
                    tooltip_parts.append(title)
                if artist:
                    tooltip_parts.append(f"by {artist}")
                track_info = " ".join(tooltip_parts)
                tooltip = (
                    f"Playing ({player}): {track_info}"
                    if track_info
                    else f"Playing ({player})"
                )
                return True, icon, tooltip
    except Exception:
        pass

    return False, PLAYER_ICONS["default"], ""


def main():
    frame_idx = 0
    was_playing = None  # None indicates initial unprinted state

    while True:
        try:
            is_playing, icon, tooltip = get_player_info()

            if is_playing:
                was_playing = True
                # Run through 4 frames (~480ms) before checking playerctl again
                for _ in range(4):
                    frame = WAVE_FRAMES[frame_idx]
                    frame_idx = (frame_idx + 1) % len(WAVE_FRAMES)
                    data = {
                        "text": f"{icon} {frame}",
                        "tooltip": tooltip,
                        "class": "playing",
                    }
                    print(json.dumps(data), flush=True)
                    time.sleep(0.12)
            else:
                if was_playing is not False:
                    # Output empty text to immediately hide the module in Waybar
                    data = {
                        "text": "",
                        "tooltip": "",
                        "class": "stopped",
                    }
                    print(json.dumps(data), flush=True)
                    was_playing = False

                time.sleep(1.0)

        except KeyboardInterrupt:
            break
        except Exception:
            time.sleep(1.0)


if __name__ == "__main__":
    main()
