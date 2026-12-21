"""Offline first-run notice. Store only a digest of the accepted documents."""
import hashlib
from pathlib import Path
import tkinter as tk
from tkinter import ttk


def documents(root):
    texts = []
    for filename in ("TERMS.md", "DISCLAIMER.md"):
        text = (root / filename).read_text(encoding="utf-8-sig").strip()
        parts = text.split("\n---\n")
        if len(parts) != 2 or not all(part.strip() for part in parts):
            raise ValueError(filename)
        texts.append(parts)
    return tuple("\n\n".join(doc[i].strip() for doc in texts) for i in (0, 1))


def confirm(root, previous, prompt):
    pages = documents(root)
    revision = hashlib.sha256("\0".join(pages).encode("utf-8")).hexdigest()
    if previous == revision or prompt(pages):
        return revision
    return None


class Notice(tk.Toplevel):
    def __init__(self, parent, pages, hebrew, review=False):
        super().__init__(parent)
        self.withdraw()
        self.title("MusicToUSB")
        self.accepted = False
        self.hebrew = hebrew
        self.pages = pages
        self.review = review
        self.geometry("690x580")
        self.minsize(480, 360)
        self.configure(bg="#101824")
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.bind("<Escape>", lambda event: self.destroy())
        header = tk.Frame(self, bg="#101824")
        header.pack(fill="x", padx=20, pady=16)
        self.language = ttk.Button(header, command=self.toggle, width=10)
        self.language.pack(side="right")
        self.heading = tk.Label(header, bg="#101824", fg="#52e2bd",
                                font=("Segoe UI", 15, "bold"))
        self.heading.pack(side="left")
        footer = tk.Frame(self, bg="#101824")
        footer.pack(side="bottom", fill="x", padx=20, pady=16)
        self.exit_button = ttk.Button(footer, command=self.destroy, width=12)
        self.exit_button.pack(side="left")
        if not review:
            self.agree = ttk.Button(footer, command=self.accept, width=16, style="Main.TButton")
            self.agree.pack(side="right")
        frame = tk.Frame(self, bg="#1c293a")
        frame.pack(fill="both", expand=True, padx=20)
        self.body = tk.Text(frame, wrap="word", bg="#1c293a", fg="#f2f7fa",
                            font=("Segoe UI", 11), padx=16, pady=10, spacing2=3,
                            relief="flat", cursor="arrow")
        scroll = ttk.Scrollbar(frame, command=self.body.yview)
        scroll.pack(side="right", fill="y")
        self.body.configure(yscrollcommand=scroll.set)
        self.body.pack(fill="both", expand=True)
        self.render()
        self.deiconify()

    def render(self):
        he = self.hebrew
        self.heading.configure(text="תנאי שימוש והבהרת אחריות" if he else "Terms and disclaimer")
        self.language.configure(text="English" if he else "עברית")
        if self.review:
            self.exit_button.configure(text="סגירה" if he else "Close")
        else:
            self.exit_button.configure(text="יציאה" if he else "Exit")
            self.agree.configure(text="אני מסכים" if he else "I agree")
        self.body.configure(state="normal")
        self.body.delete("1.0", "end")
        self.body.tag_configure("title", font=("Segoe UI", 13, "bold"), foreground="#52e2bd")
        self.body.tag_configure("sub", font=("Segoe UI", 11, "bold"))
        self.body.tag_configure("align", justify="right" if he else "left")
        for line in self.pages[int(he)].splitlines():
            tag = "title" if line.startswith("# ") else "sub" if line.startswith("## ") else "body"
            self.body.insert("end", ("\u200f" if he else "") + line.lstrip("# ") + "\n", ("align", tag))
        self.body.yview_moveto(0)
        self.body.configure(state="disabled")

    def toggle(self):
        self.hebrew = not self.hebrew
        self.render()

    def accept(self):
        self.accepted = True
        self.destroy()

    def show(self):
        self.wait_visibility()
        self.grab_set()
        self.exit_button.focus_set()
        self.wait_window()
        return self.accepted


ROOT = Path(__file__).resolve().parent
