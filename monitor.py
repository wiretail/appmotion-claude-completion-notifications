"""Screen-region monitoring: captures a window's area and detects stillness."""

import ctypes
import time
import threading

import numpy as np
import mss
import win32gui

# Per-channel pixel difference below this is ignored as noise.
PIXEL_DIFF_THRESHOLD = 15

# If the mean brightness of a captured frame is below this, the monitor
# is almost certainly asleep (all-black output).  We pause rather than
# compare against these frames to avoid false completion alerts.
BLANK_SCREEN_THRESHOLD = 2


def _screen_obscured():
    """True when a screensaver or lock screen is active."""
    saver_running = ctypes.c_int(0)
    ctypes.windll.user32.SystemParametersInfoW(
        0x0072,  # SPI_GETSCREENSAVERRUNNING
        0,
        ctypes.byref(saver_running),
        0,
    )
    return bool(saver_running.value)


class WindowMonitor:
    """Periodically captures a window's screen region and fires a callback
    once the image has been stable for the configured duration."""

    def __init__(self, hwnd, config, on_stable, on_status):
        self.hwnd = hwnd
        self.config = config
        self.on_stable = on_stable      # called (once) when task looks done
        self.on_status = on_status      # called with status text strings
        self._running = False
        self._thread = None

    @property
    def is_running(self):
        return self._running

    def start(self):
        if self._running:
            return False
        if not win32gui.IsWindow(self.hwnd):
            self.on_status("Window no longer exists")
            return False
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        return True

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=2)
            self._thread = None

    # ── internals ─────────────────────────────────────────────

    def _capture(self):
        """Grab the screen rectangle occupied by the target window (RGB)."""
        try:
            if not win32gui.IsWindow(self.hwnd):
                return None
            if win32gui.IsIconic(self.hwnd):
                return None
            left, top, right, bottom = win32gui.GetWindowRect(self.hwnd)
            w, h = right - left, bottom - top
            if w <= 0 or h <= 0:
                return None
            with mss.mss() as sct:
                shot = sct.grab({"left": left, "top": top, "width": w, "height": h})
                return np.array(shot)[:, :, :3]   # BGRA → BGR (drop alpha)
        except Exception:
            return None

    def _has_changed(self, prev, curr):
        """True when enough pixels have changed between two frames."""
        if prev.shape != curr.shape:
            return True
        diff = np.abs(prev.astype(np.int16) - curr.astype(np.int16))
        max_ch = np.max(diff, axis=2)                       # max channel diff per pixel
        changed = np.count_nonzero(max_ch > PIXEL_DIFF_THRESHOLD)
        pct = changed / max_ch.size * 100.0
        return pct > self.config["change_threshold"]

    def _loop(self):
        prev_frame = None
        last_change = time.time()
        interval = self.config["capture_interval"]
        stable_dur = self.config["stable_duration"]

        self.on_status("Capturing baseline...")

        while self._running:
            # window gone?
            if not win32gui.IsWindow(self.hwnd):
                self.on_status("Window closed")
                self._running = False
                return

            # window minimised?
            if win32gui.IsIconic(self.hwnd):
                self.on_status("Window minimized - paused")
                time.sleep(1)
                continue

            # Screensaver or lock screen active → pause and reset so we
            # don't compare against screensaver animation frames.
            if _screen_obscured():
                self.on_status("Screensaver/lock screen - paused")
                prev_frame = None
                last_change = time.time()
                time.sleep(1)
                continue

            frame = self._capture()
            if frame is None:
                time.sleep(0.5)
                continue

            # Monitors asleep → screen is all-black.  Pause and reset the
            # timer so we don't false-fire while the display is off.
            if np.mean(frame) < BLANK_SCREEN_THRESHOLD:
                self.on_status("Display appears off - paused")
                prev_frame = None
                last_change = time.time()
                time.sleep(1)
                continue

            if prev_frame is not None:
                if self._has_changed(prev_frame, frame):
                    last_change = time.time()

                elapsed = time.time() - last_change
                if elapsed >= stable_dur:
                    self._running = False
                    self.on_status("Task complete!")
                    self.on_stable()
                    return
                self.on_status(
                    f"Stable {elapsed:.1f}s / {stable_dur:.1f}s"
                )
            else:
                self.on_status("Watching...")

            prev_frame = frame
            time.sleep(interval)

        self.on_status("Stopped")
