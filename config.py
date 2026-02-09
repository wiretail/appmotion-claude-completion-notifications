"""Persistent JSON configuration for AppMotion."""

import json
from pathlib import Path

CONFIG_PATH = Path(__file__).parent / "config.json"

DEFAULTS = {
    "hotkey": "ctrl+shift+m",
    "stable_duration": 5.0,       # seconds of no change before alert
    "capture_interval": 0.5,     # seconds between screen captures
    "change_threshold": 0.01,     # % of pixels that must differ
    "sound_file": "jobs-done.mp3",             # path to mp3/wav; empty = system beep
    "last_process": "",           # process name of last target (for auto-reassociate)
}


class Config:
    """Read/write a JSON config file, falling back to DEFAULTS."""

    def __init__(self):
        self._data = dict(DEFAULTS)
        self._load()

    def _load(self):
        try:
            if CONFIG_PATH.exists():
                with open(CONFIG_PATH, "r") as f:
                    self._data.update(json.load(f))
        except (json.JSONDecodeError, OSError):
            pass

    def save(self):
        with open(CONFIG_PATH, "w") as f:
            json.dump(self._data, f, indent=2)

    def __getitem__(self, key):
        return self._data[key]

    def __setitem__(self, key, value):
        self._data[key] = value
