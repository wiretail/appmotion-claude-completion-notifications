"""AppMotion - desktop application completion monitor.

Sits in the system tray and watches a chosen window's screen region for
visual changes.  Once the image has been stable for a configurable number
of seconds, an MP3 (or system beep) is played to alert the user.

Usage
-----
    python main.py          # console stays open (handy for first run)
    pythonw main.py         # silent, no console window

Right-click the tray icon for all options, or press the global hotkey
(default **Ctrl+Shift+M**) to start / stop monitoring.
"""

import ctypes
import os
import threading
import time

# DPI awareness must be set before any GUI / win32 calls.
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)   # per-monitor v2
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

import keyboard      # global hotkeys
import pygame        # mp3 playback
import pystray       # system-tray icon
import win32gui
from PIL import Image, ImageDraw

from config import Config
from monitor import WindowMonitor
from ui import WindowSelector, SettingsDialog, enum_windows


class AppMotion:
    """Tray-icon application that monitors a window for completion."""

    def __init__(self):
        self.config = Config()
        self.monitor = None
        self.target_hwnd = None
        self.target_title = "(none)"
        self._status = "Idle"
        self._tray = None
        self._hotkey_id = None

        # Sound
        try:
            pygame.mixer.init()
        except Exception:
            pass

        self._register_hotkey()
        self._restore_last_target()

    # ── auto-reassociate ─────────────────────────────────────

    def _restore_last_target(self):
        """If the last-used process is running, pre-select its window.
        If not found, schedule a retry — the app may still be starting."""
        if self._try_associate():
            return
        # Retry once after 90 seconds for slow-starting apps.
        def _retry():
            time.sleep(90)
            if self.target_hwnd is None and self._try_associate():
                self._set_status(f"Target: {self.target_title} (auto)")
        threading.Thread(target=_retry, daemon=True).start()

    def _try_associate(self):
        """Scan running windows for last_process. Returns True if matched."""
        proc_name = self.config["last_process"]
        if not proc_name:
            return False
        for hwnd, title, pname, _size in enum_windows():
            if pname.lower() == proc_name.lower():
                self.target_hwnd = hwnd
                self.target_title = title if len(title) <= 50 else title[:47] + "\u2026"
                self._status = f"Target: {self.target_title} (auto)"
                return True
        return False

    # ── hotkey ────────────────────────────────────────────────

    def _register_hotkey(self):
        try:
            if self._hotkey_id is not None:
                keyboard.remove_hotkey(self._hotkey_id)
        except Exception:
            pass
        try:
            self._hotkey_id = keyboard.add_hotkey(
                self.config["hotkey"], self._toggle, suppress=False
            )
        except Exception as exc:
            print(f"Could not register hotkey: {exc}")

    # ── tray icon ─────────────────────────────────────────────

    @staticmethod
    def _icon_image(state="idle"):
        """Draw a 64x64 RGBA icon for the given state."""
        sz = 64
        img = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        palette = {
            "idle":  ((110, 110, 120), (70, 70, 80)),
            "watch": ((30, 185, 60),   (15, 120, 35)),
            "done":  ((255, 175, 25),  (210, 130, 0)),
        }
        outer, inner = palette.get(state, palette["idle"])
        d.ellipse([2, 2, sz - 2, sz - 2], fill=outer)
        d.ellipse([18, 18, sz - 18, sz - 18], fill=inner)
        if state == "watch":
            d.ellipse([27, 27, 37, 37], fill=(255, 255, 255))
        elif state == "done":
            d.line([(22, 34), (30, 44), (44, 22)], fill="white", width=4)
        return img

    def _set_icon(self, state):
        if self._tray:
            self._tray.icon = self._icon_image(state)

    def _set_status(self, text):
        self._status = text
        if self._tray:
            self._tray.title = f"AppMotion \u2014 {text}"
            try:
                self._tray.update_menu()
            except Exception:
                pass

    def _menu(self):
        return pystray.Menu(
            pystray.MenuItem(
                lambda _: f"Target: {self.target_title}", None, enabled=False
            ),
            pystray.MenuItem(lambda _: self._status, None, enabled=False),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Select Application\u2026", self._open_selector),
            pystray.MenuItem("Settings\u2026", self._open_settings),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                lambda _: (
                    "Stop Monitoring"
                    if self.monitor and self.monitor.is_running
                    else f"Start / Stop  ({self.config['hotkey']})"
                ),
                self._toggle,
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Exit", self._quit),
        )

    # ── monitoring ────────────────────────────────────────────

    def _toggle(self, *_args):
        if self.monitor and self.monitor.is_running:
            self.monitor.stop()
            self._set_status("Stopped")
            self._set_icon("idle")
        else:
            self._start()

    def _start(self):
        if not self.target_hwnd or not win32gui.IsWindow(self.target_hwnd):
            self._set_status("Select a target window first")
            self._open_selector()
            return

        self.monitor = WindowMonitor(
            self.target_hwnd, self.config, self._on_complete, self._set_status
        )
        if self.monitor.start():
            self._set_icon("watch")
        else:
            self._set_status("Could not start monitor")

    def _on_complete(self):
        """Called by the monitor thread when the window has been still."""
        self._set_icon("done")
        self._play_sound()
        if self._tray:
            try:
                self._tray.notify(
                    "AppMotion", f"{self.target_title} \u2014 task complete!"
                )
            except Exception:
                pass
        # Return to idle after a short display period.
        def _reset():
            time.sleep(5)
            self._set_icon("idle")
            self._set_status("Idle")
        threading.Thread(target=_reset, daemon=True).start()

    def _play_sound(self):
        sf = self.config["sound_file"]
        if sf and not os.path.isabs(sf):
            sf = os.path.join(os.path.dirname(__file__), sf)
        if sf and os.path.isfile(sf):
            try:
                pygame.mixer.music.load(sf)
                pygame.mixer.music.play()
                return
            except Exception:
                pass
        # Fallback: Windows system beep
        try:
            import winsound
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
        except Exception:
            pass

    # ── dialogs ───────────────────────────────────────────────

    def _open_selector(self, *_args):
        WindowSelector(self._on_window_picked)

    def _on_window_picked(self, hwnd, title):
        self.target_hwnd = hwnd
        self.target_title = title if len(title) <= 50 else title[:47] + "\u2026"
        # Save process name for auto-reassociate on next launch
        try:
            _, pid = __import__("win32process").GetWindowThreadProcessId(hwnd)
            proc_name = __import__("psutil").Process(pid).name()
            self.config["last_process"] = proc_name
            self.config.save()
        except Exception:
            pass
        self._set_status(f"Target set: {self.target_title}")
        self._start()

    def _open_settings(self, *_args):
        SettingsDialog(self.config, self._on_settings_saved)

    def _on_settings_saved(self):
        self._register_hotkey()
        self._set_status("Settings saved")

    # ── lifecycle ─────────────────────────────────────────────

    def _quit(self, *_args):
        if self.monitor:
            self.monitor.stop()
        try:
            keyboard.unhook_all()
        except Exception:
            pass
        try:
            pygame.mixer.quit()
        except Exception:
            pass
        if self._tray:
            self._tray.stop()

    def run(self):
        print("AppMotion running \u2014 look for the tray icon.")
        print(f"  Hotkey : {self.config['hotkey']}")
        print(f"  Stable : {self.config['stable_duration']}s")
        print("  Right-click the tray icon for options.\n")
        self._tray = pystray.Icon(
            "AppMotion",
            icon=self._icon_image("idle"),
            title="AppMotion \u2014 Idle",
            menu=self._menu(),
        )
        self._tray.run()


if __name__ == "__main__":
    AppMotion().run()
