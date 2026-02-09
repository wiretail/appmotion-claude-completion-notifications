# AppMotion Completion Notifications

A Windows system-tray utility that watches any desktop application's window for visual activity and plays a sound when the task is done.

Note this project was entirely written by [Claude](https://claude.ai) as a practical tool to solve its own notification gap. Vibe coded is an overstatement; this was a one-shot prompt to application cycle, aside from a few edits in this readme.

## Why?

The [Claude Desktop](https://claude.ai) app has no way to notify you when a long-running request, such as deep research, finishes. You start a big prompt, switch to something else, and then have to keep checking back. **AppMotion** fixes that: point it at Claude's window, press a hotkey, and go do other work. When the response stops streaming (or the spinner stops spinning), you hear a sound.

It works with **any** application that shows some kind of on-screen motion while working — build tools, video encoders, file transfers, CI dashboards, deployment consoles, youtube video stopped, you name it.

Claude Code? Use hooks and have Claude write a script to play a file...or even run a prompt and use a TTS api to read you a quick summary.

## How It Works

This is a rough, brute-force approach but it works.

The app periodically captures the screen region occupied by the target window and compares consecutive frames using numpy. When the percentage of changed pixels drops below a threshold for a configurable duration, it considers the task complete and plays a sound.

No accessibility APIs, no process hooking, no OCR. Just "are the pixels still moving?" The app window can be on any screen, any size, as long as something like the loading spinner is visible. Otherwise you can continue to use the PC

Note: The monitoring will suspend if the displays are put to sleep, session is locked, or screensaver activates, but it will resume and detect activity when the displays wake up again. Set your timeouts accordingly. (Human note: this wasn't my use case, and I had Claude add it. This part has not be thoroughly tested.)

## Quick Start

**Requirements:** Python 3.10+, Windows

```
git clone https://github.com/wiretail/appmotion-claude-completion-notifications.git appmotion
cd appmotion
setup.bat          # installs dependencies via pip 
python main.py     # launches with console output (handy for first run)
```

Or for silent, console-free operation after setup:

```
run.bat
```

...edit the cd command in the file and create a shortcut to place it in your startup folder, etc to run on boot. (Win+R -> `shell:startup` to find this folder.)

On startup the app will attempt to reassociate with the last used target twice, once right away and again after 90 seconds to account for boot startup order.

### Usage

1. A gray icon appears in the system tray
2. Right-click the icon → **Select Application...** → pick your target window
3. Go do other things (on other monitors, etc.)
4. When the target window stops changing, a sound plays and the icon turns orange
5. Press **Ctrl+Shift+.** (period) to start (or stop) monitoring at any time

The target window just needs to remain **visible and uncovered** — it does not need to be focused. With a multi-monitor setup, keep the target on one display and work freely on the others.

## Configuration

Right-click the tray icon → **Settings...** to change any of these:

| Setting | Default         | Description                                                                        |
|---|-----------------|------------------------------------------------------------------------------------|
| Global Hotkey | `ctrl+shift+.`  | Toggle monitoring on/off                         |
| Stable Duration | `5.0` sec       | How long the window must be still before alerting                                  |
| Capture Interval | `0.5` sec       | Time between screen captures (~2 fps)                                              |
| Change Threshold | `0.01` %        | Percentage of pixels that must differ to count as activity. Lower = more sensitive |
| Sound File | `jobs-done.mp3` | Regen version of classic W3 sound... Leave empty for a Windows system beep         |

Settings are saved to `config.json` in the app directory.

### Hotkey Format

The global hotkey field accepts `+`-separated modifier names. Examples:

- `ctrl+shift+.`
- `ctrl+alt+\`
- `alt+f9`

The Windows key can be written as `win`, `windows`, `left windows`, or `right windows` but may not work in this version.

## Extending

The current action on completion is "play a sound," but the `_on_complete` callback in `main.py` is the obvious place to add other behaviors:

- Send a desktop toast with richer content
- Hit a webhook or API
- Run an arbitrary command
- Log timestamps for activity tracking
- Chain-start the next task

## Limitations

- **Windows only** — uses `win32gui` for window enumeration and `mss` for screen capture
- The target window must be **visible** (not minimized or covered by other windows)
- If the target app has a continuously updating element (clock, live feed) on the same window, it may prevent the stable-duration timer from completing — raise the change threshold to compensate
- This is screen-pixel comparison, not semantic understanding — it cannot distinguish "done" from "idle" if they look the same
- As it was designed for Claude, multiple windows with the same title or executible are not accounted for. Chrome seems to work when targeted, but may be unpredictable when restarted, etc.

## License

MIT
