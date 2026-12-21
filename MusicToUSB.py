"""MusicToUSB {version} • Windows desktop application."""
import json
import locale
import os
from pathlib import Path
import queue
import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import audio_core as core
import consent

CONFIG = Path(os.getenv("LOCALAPPDATA", Path.home())) / "MusicToUSB" / "settings.json"
VERSION = "2.0.3"
if __doc__:
    __doc__ = __doc__.format(version=VERSION)


def preferences(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (ValueError, OSError):
        return {}


def save(data, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.withdraw()
        self.title("MusicToUSB   •   " + VERSION)
        self.geometry("850x700")
        self.minsize(710, 620)
        data = preferences(CONFIG)
        self.accepted = data.get("accepted_notice")
        default_he = (locale.getlocale()[0] or "").lower().startswith(("he", "iw"))
        self.he = bool(data.get("he", default_he))
        self.dark = bool(data.get("dark", True))
        self.folder = tk.StringVar(value=data.get("folder") or str(Path.home() / "Music" / "MusicToUSB"))
        fmt = data.get("format", "MP3")
        self.fmt = tk.StringVar(value=fmt if fmt in core.FORMATS else "MP3")
        self.rate = tk.StringVar(value=data.get("rate", "192"))
        self.playlist = tk.BooleanVar(value=False)
        self.events = queue.Queue()
        self.stop = threading.Event()
        self.busy = False
        self.style = ttk.Style(self)
        self.style.theme_use("clam")
        self.build()
        self.protocol("WM_DELETE_WINDOW", self.close)

    def t(self, en, he):
        return he if self.he else en

    def remember(self):
        try:
            save(dict(folder=self.folder.get(), he=self.he, dark=self.dark,
                      format=self.fmt.get(), rate=self.rate.get(),
                      accepted_notice=self.accepted), CONFIG)
        except OSError as exc:
            messagebox.showwarning(self.t("Settings", "הגדרות"), str(exc))

    def notices(self, review=False):
        def prompt(pages):
            dialog = consent.Notice(self, pages, self.he, review)
            agreed = dialog.show()
            if agreed and dialog.hebrew != self.he:
                self.he = dialog.hebrew
                self.refresh_language()
            return agreed

        try:
            if review:
                prompt(consent.documents(consent.ROOT))
                return
            revision = consent.confirm(consent.ROOT, self.accepted, prompt)
        except (OSError, ValueError) as exc:
            messagebox.showerror(self.t("Cannot load terms", "לא ניתן לטעון את התנאים"), str(exc))
            return False
        if not revision:
            return False
        if revision != self.accepted:
            self.accepted = revision
            self.remember()
        return True

    def switch(self, field):
        setattr(self, field, not getattr(self, field))
        self.remember()
        if field == "he":
            self.refresh_language()
        else:
            self.build()

    def refresh_language(self):
        # Keep the widget tree, caret, history and progress intact.
        for var, en, he in self.translations:
            var.set(self.t(en, he))
        if self.status.cget("text") in ("Ready", "מוכן"):
            self.status.configure(text=self.t("Ready", "מוכן"))

    def build(self):
        t = self.t
        text = self.input.get("1.0", "end-1c") if hasattr(self, "input") else ""
        log = self.log.get("1.0", "end-1c") if hasattr(self, "log") else ""
        for w in self.winfo_children():
            w.destroy()
        bg, panel, fg, muted, accent, hover = (
            ("#101824", "#1c293a", "#f2f7fa", "#adc0d5", "#52e2bd", "#2b4056")
            if self.dark else ("#f1f5fa", "#ffffff", "#122139", "#455873", "#00745d", "#d9e6ef"))
        self.configure(bg=bg)
        self.option_add("*TCombobox*Listbox.background", panel)
        self.option_add("*TCombobox*Listbox.foreground", fg)
        s = self.style
        font = ("Segoe UI", 11)
        s.configure(".", background=bg, foreground=fg, font=font, borderwidth=0)
        s.configure("TButton", background=panel, padding=(13, 8))
        s.map("TButton", background=[("active", hover)], foreground=[("disabled", muted)])
        s.configure("Main.TButton", background=accent, foreground=bg, font=font + ("bold",))
        s.map("Main.TButton", background=[("disabled", panel), ("active", accent)],
              foreground=[("disabled", muted), ("active", bg)])
        s.configure("TProgressbar", troughcolor=panel, background=accent,
                    bordercolor=panel, lightcolor=accent, darkcolor=accent)
        s.configure("TCombobox", arrowcolor=fg, padding=6, background=panel)
        s.map("TCombobox", fieldbackground=[("readonly", panel)], foreground=[("readonly", fg)],
              selectbackground=[("readonly", panel)], selectforeground=[("readonly", fg)])
        s.map("TCheckbutton", background=[("active", bg)], indicatorbackground=[("selected", accent)])
        body = ttk.Frame(self, padding=(26, 18))
        body.pack(fill="both", expand=True)
        side, other, align = "left", "right", "w"
        self.translations = []

        def label_var(en, he):
            var = tk.StringVar(self, value=t(en, he))
            self.translations.append((var, en, he))
            return var

        self.controls = []

        def row():
            frame = ttk.Frame(body)
            frame.pack(fill="x", pady=5)
            return frame

        def button(parent, label, action, pos=side, main=False, lock=True, width=10):
            b = ttk.Button(parent, textvariable=label, command=action, width=width,
                           style="Main.TButton" if main else "TButton")
            b.pack(side=pos, padx=3)
            if lock:
                self.controls.append(b)
            return b

        head = row()
        ttk.Label(head, text="♫  MusicToUSB", font=("Segoe UI", 22, "bold"),
                  foreground=accent).pack(side=side)
        button(head, label_var("עברית", "English"), lambda: self.switch("he"), other)
        button(head, label_var("Terms", "תנאי שימוש"), lambda: self.notices(review=True), other)
        button(head, label_var("Light", "בהיר") if self.dark else label_var("Dark", "כהה"),
               lambda: self.switch("dark"), other)
        line = row()
        ttk.Label(line, textvariable=label_var("Paste links, one per line", "הדביקו קישורים, אחד בכל שורה"),
                  font=font + ("bold",)).pack(side=side)
        check = ttk.Checkbutton(line, textvariable=label_var("Download full playlists", "הורדת פלייליסטים מלאים"),
                                variable=self.playlist, width=24)
        check.pack(side=other)
        self.controls.append(check)
        box = dict(bg=panel, fg=fg, insertbackground=accent, borderwidth=0,
                   padx=12, pady=9, font=("Segoe UI", 10), wrap="word", undo=True)
        self.input = tk.Text(body, height=4, **box)
        self.input.pack(fill="x")
        self.input.insert("1.0", text)
        self.controls.append(self.input)
        line = row()
        for label, var, width in [(label_var("Format", "פורמט"), self.fmt, 7),
                                  (label_var("Quality", "איכות"), self.rate, 7)]:
            ttk.Label(line, textvariable=label, width=8).pack(side=side, padx=7)
            combo = ttk.Combobox(line, textvariable=var, width=width, state="readonly")
            combo.pack(side=side, padx=5)
            self.controls.append(combo)
            if var is self.fmt:
                combo.configure(values=list(core.FORMATS))
                combo.bind("<<ComboboxSelected>>", self.quality)
            else:
                self.rates = combo
        self.unit = ttk.Label(line, foreground=muted)
        self.unit.pack(side=side)
        self.quality()
        line = row()
        button(line, label_var("Save folder…", "תיקיית שמירה…"), self.choose, width=17)
        button(line, label_var("Open folder", "פתיחת תיקייה"), self.open, other, lock=False, width=15)
        tk.Entry(line, textvariable=self.folder, state="readonly", readonlybackground=panel,
                 fg=fg, relief="flat", font=("Segoe UI", 10)).pack(fill="x", expand=True, ipady=8, padx=5)
        line = row()
        button(line, label_var("Download", "הורדה"), self.download, main=True, width=13)
        button(line, label_var("Copy audio to USB…", "העתקה לכונן חיצוני"), self.copy, width=23)
        self.cancel = button(line, label_var("Stop", "עצירה"), self.cancel_job, other, lock=False)
        self.cancel.configure(state="disabled")
        self.bar = ttk.Progressbar(body, maximum=100)
        self.bar.pack(fill="x", pady=(10, 4))
        self.status = ttk.Label(body, text=t("Ready", "מוכן"), foreground=accent, wraplength=640)
        self.status.pack(anchor=align, pady=4)
        ttk.Label(body, foreground=muted, font=("Segoe UI", 9),
                  textvariable=label_var("Only download audio you have permission to save.",
                         "יש להוריד רק תוכן שמותר לכם לשמור.")).pack(side="bottom", anchor=align, pady=5)
        self.log = tk.Text(body, height=5, **box)
        self.log.pack(fill="both", expand=True)
        self.log.insert("1.0", log)
        self.log.configure(state="disabled")
        self.input.focus_set()

    def quality(self, event=None):
        rates = core.FORMATS[self.fmt.get()][1:]
        self.rates.configure(values=rates)
        if self.rate.get() not in rates:
            self.rate.set("192" if "192" in rates else rates[0])
        self.unit.configure(text="kbps" if len(rates) > 1 else "16 bit • 44.1 kHz")

    def choose(self):
        folder = filedialog.askdirectory(initialdir=self.folder.get())
        if folder:
            self.folder.set(folder)
            self.remember()

    def open(self):
        try:
            folder = Path(self.folder.get())
            folder.mkdir(parents=True, exist_ok=True)
            os.startfile(folder)
        except OSError as exc:
            messagebox.showerror("MusicToUSB", str(exc))

    def launch(self, job):
        self.remember()
        self.stop.clear()
        self.busy = True
        self.lock(True)
        self.status.configure(text=self.t("Starting…", "מתחיל…"))
        self.bar.configure(value=0)

        def worker():
            try:
                result = job()
            except Exception as exc:
                self.note(str(exc))
                result = self.t("Operation failed", "הפעולה נכשלה")
            if self.stop.is_set():
                result = self.t("Stopped", "נעצר")
            self.events.put(("done", result, 0 if self.stop.is_set() else None))
        threading.Thread(target=worker, daemon=True).start()

    def lock(self, busy):
        for widget in self.controls:
            normal = "readonly" if isinstance(widget, ttk.Combobox) else "normal"
            widget.configure(state="disabled" if busy else normal)
        self.cancel.configure(state="normal" if busy else "disabled")

    def note(self, text):
        self.events.put(("log", text, None))

    def poll(self):
        for _ in range(100):
            try:
                kind, text, percent = self.events.get_nowait()
            except queue.Empty:
                break
            if kind == "done":
                self.busy = False
                self.lock(False)
            if kind != "log":
                self.status.configure(text=text)
                if percent is not None:
                    self.bar.configure(value=percent)
            if kind != "progress":
                self.log.configure(state="normal")
                self.log.insert("end", text + "\n")
                self.log.see("end")
                self.log.configure(state="disabled")
        self.after(80, self.poll)

    def download(self):
        t = self.t
        try:
            urls = core.links(self.input.get("1.0", "end"))
        except ValueError:
            messagebox.showerror("MusicToUSB", t("Enter valid HTTP or HTTPS links.",
                                                "יש להזין קישורי HTTP או HTTPS תקינים."))
            return
        folder, fmt, rate = Path(self.folder.get()), self.fmt.get(), self.rate.get()
        playlists = self.playlist.get()

        def job():
            saved = skipped = failed = 0
            seen = set()

            def progress(pct, speed):
                label = t("Downloading", "מוריד")
                if pct == -1:
                    label = t("Converting", "ממיר") + " · " + fmt
                else:
                    if pct is not None:
                        label += f"  {pct:.0f}%"
                    label += f"   {speed / 1048576:.2f} MiB/s"
                self.events.put(("progress", f"#{len(seen)}   {label}", 100 if pct == -1 else pct or 0))

            for url in urls:
                if self.stop.is_set():
                    break
                try:
                    self.events.put(("progress", t("Reading links…", "קורא קישורים…"), 0))
                    for item in core.expand(url, playlists, self.stop):
                        if self.stop.is_set():
                            break
                        if not item:
                            failed += 1
                            self.note(t("Unavailable entry", "פריט לא זמין"))
                            continue
                        key = core.identity(item)
                        if key in seen:
                            skipped += 1
                            continue
                        seen.add(key)
                        try:
                            path, new = core.download(item, folder, fmt, rate, self.stop, progress)
                            saved += int(new)
                            skipped += int(not new)
                            self.note(("✓ " if new else "↷ ") + path.name)
                        except Exception as exc:
                            if self.stop.is_set():
                                break
                            failed += 1
                            self.note("× " + str(exc))
                except Exception as exc:
                    failed += 1
                    self.note("× " + str(exc))
            return t(f"Saved {saved}   •   Skipped {skipped}   •   Failed {failed}",
                     f"נשמרו {saved}   •   דולגו {skipped}   •   נכשלו {failed}")
        self.launch(job)

    def copy(self):
        t = self.t
        folder = Path(self.folder.get())
        try:
            files = sorted(p for p in folder.glob("*") if p.is_file() and
                           p.suffix[1:].upper() in core.FORMATS)
        except OSError as exc:
            messagebox.showerror("MusicToUSB", str(exc))
            return
        n = len(files)
        if not n:
            messagebox.showinfo("MusicToUSB", t("No audio files here.", "אין קובצי שמע בתיקייה."))
            return
        chosen = filedialog.askdirectory(title=t(f"Copy all {n} files to a drive or folder",
                                                  f"בחירת יעד להעתקת כל {n} הקבצים"))
        if not chosen:
            return
        dest = Path(chosen) / "MusicToUSB"
        if dest.resolve() == folder.resolve():
            messagebox.showwarning("MusicToUSB", t("Choose another destination.", "בחרו יעד אחר."))
            return

        def report(i, kind, name):
            label = {"error": t("Error", "שגיאה"), "verified": t("Verified", "אומת"),
                     "conflict": t("Name conflict, skipped", "שם קיים, הקובץ דולג")}[kind]
            self.note(f"{label} · {name}")
            self.events.put(("progress", f"{i} / {n}", i * 100 / n))

        def job():
            good, failed = core.copy_all(files, dest, self.stop, report)
            return t(f"Verified {good}   •   Not copied {failed}",
                     f"אומתו {good}   •   לא הועתקו {failed}")
        self.launch(job)

    def cancel_job(self):
        self.stop.set()
        self.status.configure(text=self.t("Stopping after the current operation…",
                                          "עוצר בסיום הפעולה הנוכחית…"))

    def close(self):
        if self.busy:
            self.cancel_job()
            return
        self.remember()
        self.destroy()


if __name__ == "__main__":
    app = App()
    if "--smoke-test" in sys.argv:
        app.withdraw()
        app.update()
        for hebrew in (True, False):
            app.he = hebrew
            app.dark = hebrew
            app.build()
            expected = "העתקה לכונן חיצוני" if hebrew else "Copy audio to USB…"
            assert any(isinstance(w, ttk.Button) and app.getvar(w.cget("textvariable")) == expected for w in app.controls)
            app.update()
        assert Path(core.imageio_ffmpeg.get_ffmpeg_exe()).is_file()
        app.destroy()
        # Exercise the packaged audio pipeline without touching any music library.
        import contextlib
        import io
        import unittest
        import test_naming
        sink = io.StringIO()
        with contextlib.redirect_stderr(sink), contextlib.redirect_stdout(sink):
            suite = unittest.defaultTestLoader.loadTestsFromModule(test_naming)
            result = unittest.TextTestRunner(stream=sink).run(suite)
        import tempfile
        (Path(tempfile.gettempdir()) / "MusicToUSB-test.log").write_text(
            sink.getvalue(), encoding="utf-8")
        if not result.wasSuccessful() or result.testsRun < 6:
            if sys.stderr:
                print(sink.getvalue(), file=sys.stderr)
            sys.exit(1)
    elif app.notices():
        app.deiconify()
        app.after(80, app.poll)
        app.mainloop()
    else:
        app.destroy()
