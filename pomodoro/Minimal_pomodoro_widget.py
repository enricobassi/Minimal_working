#!/usr/bin/env python3
"""
Pomodoro Desktop Widget — frameless with settings & cycles
Size: 150×100 px, always on top
- Big bottom icons: ▶ ⏸ ⏹ ⚙ (Start, Pause, Stop, Settings)
- Click the time to edit directly (MM or MM:SS)
- Settings: work minutes, break minutes, cycles
- Auto-switch Work ↔ Break at zero, then **wait for Start** to begin the next phase
- Break screen changes background color

Run:  python3 pomodoro_widget.py
Esc to quit. Drag anywhere to move.
"""
import sys
import subprocess
import threading
import tkinter as tk
from tkinter import ttk

APP_W, APP_H = 150, 75
DEFAULTS = {
    "work_min": 25,
    "break_min": 5,
    "cycles": 4,
}

class PomodoroWidget(tk.Tk):
    def __init__(self):
        super().__init__()
        # Frameless, always on top, compact
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.geometry(f"{APP_W}x{APP_H}")
        self.resizable(False, False)

        # Colors
        self.bg_work = "#000000"
        self.fg_work = "#FFFFFF"
        self.bg_break = "#0e2a15"  # dark green
        self.fg_break = "#E9FFE9"

        # State
        self.settings = DEFAULTS.copy()
        self.mode = "work"  # "work" | "break"
        self.total_seconds = self.settings["work_min"] * 60
        self.remaining = self.total_seconds
        self.running = False
        self._after_id = None
        self._drag = {"x": 0, "y": 0}
        self.cycles_remaining = self.settings["cycles"]

        # UI
        self._build_ui()
        self._apply_mode_colors()
        self._update_time()

        # Shortcuts
        self.bind("<space>", lambda e: self.start() if not self.running else self.pause())
        self.bind("<Escape>", lambda e: self.quit())

        # Drag to move
        self.bind("<ButtonPress-1>", self._start_drag)
        self.bind("<B1-Motion>", self._on_drag)

    # ---------- UI ----------
    def _build_ui(self):
        style = ttk.Style(self)
        style.theme_use("clam")

        # Frame style (we'll recolor it on mode change)
        style.configure("Pane.TFrame", background=self.bg_work)

        # Bigger icon buttons
        style.configure(
            "Icon.TButton",
            padding=(4, 6),
            relief="flat",
            background="#111111",
            foreground="#EDEFF2",
            borderwidth=0,
            font=("Segoe UI Symbol", 10, "bold"),
        )
        style.map("Icon.TButton", background=[("active", "#1c1c1c")])

        self.container = ttk.Frame(self, style="Pane.TFrame", padding=(4, 2))
        self.container.pack(fill="both", expand=True)

        # Time display (click to edit)
        self.time_var = tk.StringVar(value="25:00")
        self.time_lbl = tk.Label(
            self.container,
            textvariable=self.time_var,
            font=("Consolas", 22, "bold"),
            bg=self.bg_work,
            fg=self.fg_work,
        )
        self.time_lbl.pack(side="top", pady=(0, 2))
        self.time_lbl.bind("<Button-1>", self._begin_edit_time)

        # Inline editor (hidden until edit)
        self.time_edit = tk.Entry(
            self.container,
            font=("Consolas", 16, "bold"),
            insertbackground="#FFFFFF",
            justify="center",
            relief="flat",
        )
        self.time_edit.place_forget()
        self.time_edit.bind("<Return>", self._end_edit_time)
        self.time_edit.bind("<Escape>", lambda e: self._cancel_edit_time())
        self.time_edit.bind("<FocusOut>", self._end_edit_time)

        # Controls row — 4 large icons filling width
        row = ttk.Frame(self.container, style="Pane.TFrame")
        row.pack(side="bottom", fill="x", pady=(2, 0))
        for i in range(4):
            row.columnconfigure(i, weight=1, uniform="icons")

        self.btn_start = ttk.Button(row, text="▶", style="Icon.TButton", command=self.start)
        self.btn_start.grid(row=0, column=0, sticky="nsew", padx=1)

        self.btn_pause = ttk.Button(row, text="⏸", style="Icon.TButton", command=self.pause)
        self.btn_pause.grid(row=0, column=1, sticky="nsew", padx=1)

        self.btn_stop = ttk.Button(row, text="⏹", style="Icon.TButton", command=self.stop)
        self.btn_stop.grid(row=0, column=2, sticky="nsew", padx=1)

        self.btn_settings = ttk.Button(row, text="⚙", style="Icon.TButton", command=self._open_settings)
        self.btn_settings.grid(row=0, column=3, sticky="nsew", padx=1)

    # --- Mode colors ---
    def _apply_mode_colors(self):
        if self.mode == "work":
            bg, fg = self.bg_work, self.fg_work
        else:
            bg, fg = self.bg_break, self.fg_break
        # Window & label/edit colors
        self.configure(bg=bg)
        ttk.Style().configure('Pane.TFrame', background=bg)
        self.time_lbl.configure(bg=bg, fg=fg)
        self.time_edit.configure(bg=bg, fg=fg, insertbackground=fg)

    # ---------- Drag window ----------
    def _start_drag(self, e):
        self._drag["x"], self._drag["y"] = e.x_root, e.y_root
        try:
            _, xy = self.geometry().split("x",1)
            x_str, y_str = xy.split("+")[1:3]
            self._orig = (int(x_str), int(y_str))
        except Exception:
            self._orig = (0, 0)

    def _on_drag(self, e):
        dx, dy = e.x_root - self._drag["x"], e.y_root - self._drag["y"]
        x = self._orig[0] + dx
        y = self._orig[1] + dy
        self.geometry(f"{APP_W}x{APP_H}+{x}+{y}")

    # ---------- Time editing ----------
    def _begin_edit_time(self, _):
        self.time_edit.delete(0, tk.END)
        self.time_edit.insert(0, self.time_var.get())
        # Position entry over the label
        self.time_edit.place(relx=0.5, rely=0.05, relwidth=1.0, height=26, anchor="n")
        self.time_edit.focus_set()
        self.time_edit.select_range(0, tk.END)

    def _cancel_edit_time(self):
        self.time_edit.place_forget()
        self.focus_set()

    def _end_edit_time(self, _=None):
        text = self.time_edit.get().strip()
        secs = self._parse_timestr(text)
        if secs is not None and secs > 0:
            self.total_seconds = secs
            self.remaining = secs
            if self.mode == "work":
                self.settings["work_min"] = max(1, secs // 60)
            else:
                self.settings["break_min"] = max(1, secs // 60)
            self._update_time()
        self._cancel_edit_time()

    def _parse_timestr(self, s: str):
        try:
            if ":" in s:
                m, ss = s.split(":", 1)
                return max(1, int(m)) * 60 + max(0, int(ss))
            else:
                return max(1, int(s)) * 60
        except Exception:
            return None

    # ---------- Timer ----------
    def _update_time(self):
        m, s = divmod(max(0, int(self.remaining)), 60)
        self.time_var.set(f"{m:02d}:{s:02d}")

    def start(self):
        if self.running:
            return
        self.running = True
        self._tick()

    def pause(self):
        if not self.running:
            return
        self.running = False
        if self._after_id:
            self.after_cancel(self._after_id)
            self._after_id = None

    def stop(self):
        self.pause()
        self.remaining = self.total_seconds
        self._update_time()

    def _complete(self):
        self.pause()
        self._ping()
        if self.mode == "work":
            self.mode = "break"
            self.total_seconds = self.settings["break_min"] * 60
            self.remaining = self.total_seconds
        else:
            if self.cycles_remaining > 0:
                self.cycles_remaining -= 1
            self.mode = "work"
            self.total_seconds = self.settings["work_min"] * 60
            self.remaining = self.total_seconds
        self._apply_mode_colors()
        self._update_time()
        # wait for Start

    def _tick(self):
        if not self.running:
            return
        if self.remaining <= 0:
            if self.mode == "break" and self.cycles_remaining == 0:
                self._complete()
                return
            self._complete()
            return
        self.remaining -= 1
        self._update_time()
        self._after_id = self.after(1000, self._tick)

    # ---------- Sound ----------
    def _ping(self):
        def _worker():
            try:
                if sys.platform.startswith("win"):
                    import winsound
                    winsound.Beep(880, 300)
                    winsound.Beep(660, 200)
                elif sys.platform == "darwin":
                    subprocess.Popen(["afplay", "/System/Library/Sounds/Ping.aiff"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                else:
                    import shutil
                    if shutil.which("paplay"):
                        subprocess.Popen(["paplay", "/usr/share/sounds/freedesktop/stereo/complete.oga"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    elif shutil.which("aplay"):
                        subprocess.Popen(["aplay", "/usr/share/sounds/alsa/Front_Center.wav"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    else:
                        raise RuntimeError("no player")
            except Exception:
                try:
                    self.bell()
                except Exception:
                    pass
        threading.Thread(target=_worker, daemon=True).start()

    # ---------- Settings popup ----------
    def _open_settings(self):
        if hasattr(self, "_settings_win") and self._settings_win.winfo_exists():
            try:
                self._settings_win.lift(); return
            except Exception:
                pass
        w = tk.Toplevel(self)
        self._settings_win = w
        w.attributes("-topmost", True)
        w.title("Settings")
        w.resizable(False, False)
        w.configure(bg="#111111")

        frm = ttk.Frame(w, padding=8)
        frm.pack(fill="both", expand=True)
        for i in range(2):
            frm.columnconfigure(i, weight=1)

        ttk.Label(frm, text="Work (min)").grid(row=0, column=0, sticky="w", pady=2)
        work_var = tk.IntVar(value=self.settings["work_min"])
        ttk.Spinbox(frm, from_=1, to=180, width=6, textvariable=work_var).grid(row=0, column=1, sticky="e")

        ttk.Label(frm, text="Break (min)").grid(row=1, column=0, sticky="w", pady=2)
        break_var = tk.IntVar(value=self.settings.get("break_min", DEFAULTS["break_min"]))
        ttk.Spinbox(frm, from_=1, to=120, width=6, textvariable=break_var).grid(row=1, column=1, sticky="e")

        ttk.Label(frm, text="Cycles").grid(row=2, column=0, sticky="w", pady=2)
        cycles_var = tk.IntVar(value=self.settings["cycles"])
        ttk.Spinbox(frm, from_=1, to=12, width=6, textvariable=cycles_var).grid(row=2, column=1, sticky="e")

        btns = ttk.Frame(frm)
        btns.grid(row=3, column=0, columnspan=2, pady=(8,0))
        ttk.Button(btns, text="Save", command=lambda: self._apply_settings(work_var.get(), break_var.get(), cycles_var.get())).pack(side="left", padx=4)
        ttk.Button(btns, text="Close", command=w.destroy).pack(side="left", padx=4)

    def _apply_settings(self, work_min, break_min, cycles):
        try:
            work_min = max(1, int(work_min))
            break_min = max(1, int(break_min))
            cycles = max(1, int(cycles))
        except Exception:
            return
        self.settings.update({"work_min": work_min, "break_min": break_min, "cycles": cycles})
        self.cycles_remaining = cycles
        if not self.running:
            if self.mode == "work":
                self.total_seconds = work_min * 60
            else:
                self.total_seconds = break_min * 60
            self.remaining = self.total_seconds
            self._update_time()

if __name__ == "__main__":
    app = PomodoroWidget()
    app.mainloop()
