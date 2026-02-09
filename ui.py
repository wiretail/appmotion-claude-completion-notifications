"""Tkinter dialogs: window picker and settings editor."""

import tkinter as tk
from tkinter import ttk, filedialog
import threading

import win32gui
import win32process
import psutil


# ── helpers ───────────────────────────────────────────────────

def enum_windows():
    """Return [(hwnd, title, process_name, WxH), ...] for visible windows."""
    results = []

    def _cb(hwnd, _):
        if not win32gui.IsWindowVisible(hwnd):
            return True
        title = win32gui.GetWindowText(hwnd)
        if not title or title == "Program Manager":
            return True
        try:
            left, top, right, bottom = win32gui.GetWindowRect(hwnd)
            w, h = right - left, bottom - top
            if w < 50 or h < 50:
                return True
            size = f"{w}\u00d7{h}"
        except Exception:
            size = "?"
        try:
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            name = psutil.Process(pid).name()
        except Exception:
            name = "\u2014"
        results.append((hwnd, title, name, size))
        return True

    win32gui.EnumWindows(_cb, None)
    results.sort(key=lambda r: r[2].lower())
    return results


# ── Window Selector ───────────────────────────────────────────

class WindowSelector:
    """Pop-up list of running windows; calls *callback(hwnd, title)* on pick."""

    def __init__(self, callback):
        self._cb = callback
        threading.Thread(target=self._build, daemon=True).start()

    def _build(self):
        root = tk.Tk()
        root.title("AppMotion \u2014 Select Target Window")
        root.geometry("720x440")
        root.attributes("-topmost", True)

        frm = ttk.Frame(root, padding=10)
        frm.pack(fill=tk.BOTH, expand=True)
        ttk.Label(
            frm,
            text="Double-click a window to select it as the monitoring target:",
        ).pack(anchor=tk.W, pady=(0, 6))

        cols = ("process", "title", "size")
        tree = ttk.Treeview(frm, columns=cols, show="headings", height=15)
        tree.heading("process", text="Process")
        tree.heading("title", text="Window Title")
        tree.heading("size", text="Size")
        tree.column("process", width=130, stretch=False)
        tree.column("title", width=420)
        tree.column("size", width=90, stretch=False)

        vsb = ttk.Scrollbar(frm, orient=tk.VERTICAL, command=tree.yview)
        tree.configure(yscrollcommand=vsb.set)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)

        btn_frm = ttk.Frame(root, padding=10)
        btn_frm.pack(fill=tk.X)

        def refresh():
            tree.delete(*tree.get_children())
            for hwnd, title, proc, size in enum_windows():
                disp = title if len(title) <= 90 else title[:87] + "..."
                tree.insert("", tk.END, iid=str(hwnd), values=(proc, disp, size))

        def select(_event=None):
            sel = tree.selection()
            if not sel:
                return
            hwnd = int(sel[0])
            title = tree.item(sel[0])["values"][1]
            root.destroy()
            self._cb(hwnd, title)

        ttk.Button(btn_frm, text="Refresh", command=refresh).pack(side=tk.LEFT)
        ttk.Button(btn_frm, text="Cancel", command=root.destroy).pack(
            side=tk.RIGHT, padx=(5, 0)
        )
        ttk.Button(btn_frm, text="Select", command=select).pack(side=tk.RIGHT)
        tree.bind("<Double-1>", select)

        refresh()
        root.mainloop()


# ── Settings ──────────────────────────────────────────────────

class SettingsDialog:
    """Edit configuration values; calls *on_save()* when the user saves."""

    def __init__(self, config, on_save):
        self._cfg = config
        self._on_save = on_save
        threading.Thread(target=self._build, daemon=True).start()

    def _build(self):
        root = tk.Tk()
        root.title("AppMotion \u2014 Settings")
        root.geometry("500x360")
        root.attributes("-topmost", True)
        root.resizable(False, False)

        frm = ttk.Frame(root, padding=15)
        frm.pack(fill=tk.BOTH, expand=True)
        frm.columnconfigure(1, weight=1)

        r = 0

        # -- hotkey
        ttk.Label(frm, text="Global Hotkey:").grid(row=r, column=0, sticky=tk.W, pady=4)
        hotkey_var = tk.StringVar(value=self._cfg["hotkey"])
        ttk.Entry(frm, textvariable=hotkey_var, width=24).grid(
            row=r, column=1, sticky=tk.W, pady=4
        )
        r += 1

        # -- stable duration
        ttk.Label(frm, text="Stable Duration (sec):").grid(
            row=r, column=0, sticky=tk.W, pady=4
        )
        dur_var = tk.DoubleVar(value=self._cfg["stable_duration"])
        ttk.Spinbox(frm, textvariable=dur_var, from_=1, to=300, increment=1, width=10).grid(
            row=r, column=1, sticky=tk.W, pady=4
        )
        r += 1

        # -- capture interval
        ttk.Label(frm, text="Capture Interval (sec):").grid(
            row=r, column=0, sticky=tk.W, pady=4
        )
        intv_var = tk.DoubleVar(value=self._cfg["capture_interval"])
        ttk.Spinbox(
            frm, textvariable=intv_var, from_=0.1, to=5.0, increment=0.05, width=10
        ).grid(row=r, column=1, sticky=tk.W, pady=4)
        r += 1

        # -- change threshold
        ttk.Label(frm, text="Change Threshold (%):").grid(
            row=r, column=0, sticky=tk.W, pady=4
        )
        thresh_var = tk.DoubleVar(value=self._cfg["change_threshold"])
        ttk.Spinbox(
            frm, textvariable=thresh_var, from_=0.001, to=5.0, increment=0.005, width=10
        ).grid(row=r, column=1, sticky=tk.W, pady=4)
        r += 1

        # -- sound file
        ttk.Label(frm, text="Sound File:").grid(row=r, column=0, sticky=tk.W, pady=4)
        sf = ttk.Frame(frm)
        sf.grid(row=r, column=1, sticky=tk.W, pady=4)
        sound_var = tk.StringVar(value=self._cfg["sound_file"])
        ttk.Entry(sf, textvariable=sound_var, width=28).pack(side=tk.LEFT)

        def browse():
            p = filedialog.askopenfilename(
                title="Select Sound File",
                filetypes=[("Audio", "*.mp3 *.wav *.ogg"), ("All files", "*.*")],
            )
            if p:
                sound_var.set(p)

        ttk.Button(sf, text="Browse\u2026", command=browse).pack(side=tk.LEFT, padx=4)
        r += 1

        # -- help text
        ttk.Label(
            frm,
            text=(
                "Threshold: % of pixels that must change to count as activity.\n"
                "Lower = more sensitive.  Empty sound file = system beep."
            ),
            foreground="gray",
        ).grid(row=r, column=0, columnspan=2, sticky=tk.W, pady=(12, 0))
        r += 1

        # -- buttons
        bf = ttk.Frame(frm)
        bf.grid(row=r, column=0, columnspan=2, pady=14)

        def save():
            self._cfg["hotkey"] = hotkey_var.get().strip()
            self._cfg["stable_duration"] = dur_var.get()
            self._cfg["capture_interval"] = intv_var.get()
            self._cfg["change_threshold"] = thresh_var.get()
            self._cfg["sound_file"] = sound_var.get().strip()
            self._cfg.save()
            root.destroy()
            self._on_save()

        ttk.Button(bf, text="Save", command=save).pack(side=tk.LEFT, padx=8)
        ttk.Button(bf, text="Cancel", command=root.destroy).pack(side=tk.LEFT, padx=8)

        root.mainloop()
