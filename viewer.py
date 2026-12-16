"""Kagami 段1b。文書の解釈と配置は kagami.layout に委ねる。"""

import tkinter as tk
from tkinter import filedialog, font, ttk

from kagami import DISABLED, HOST, MAX_BYTES, ViewerError, layout


class Viewer:
    def __init__(self, root):
        self.root = root
        root.title("Kagami")
        self.data = None
        self.rows = []
        self.width = 0
        self.zoom = tk.IntVar(root, 100)
        bar = ttk.Frame(root, padding=6)
        bar.pack(fill="x")
        self.open_button = ttk.Button(bar, text="開く…", command=self.choose)
        self.open_button.pack(side="left")
        for scale in (100, 200):
            ttk.Radiobutton(bar, text=f"{scale}%", variable=self.zoom,
                            value=scale, command=self.reflow).pack(side="left", padx=6)
        self.message = ttk.Label(root, foreground="#992222", padding=6)
        scroll = ttk.Scrollbar(root)
        scroll.pack(side="right", fill="y")
        self.canvas = tk.Canvas(root, bg="#f4f4f4", highlightthickness=0, bd=0,
                                yscrollcommand=scroll.set, yscrollincrement=1)
        self.canvas.pack(fill="both", expand=True)
        scroll.configure(command=self.canvas.yview)
        self.canvas.bind("<Configure>", self.resize)
        self.canvas.bind("<Button-4>", lambda e: self.canvas.yview_scroll(-60, "units"))
        self.canvas.bind("<Button-5>", lambda e: self.canvas.yview_scroll(60, "units"))
        # Tk が代替字体に置き換える場合も表示しない。
        if font.Font(root, family=HOST[2], size=-16).actual("family") != HOST[2]:
            self.error(f"{HOST[2]} unavailable / 指定字体を利用できません", disable=True)

    def choose(self):
        path = filedialog.askopenfilename(parent=self.root)
        if path:
            self.load(path)

    def load(self, path):
        try:
            with open(path, "rb", buffering=0) as stream:
                self.data = stream.read(MAX_BYTES + 1)
        except OSError as exc:
            self.error(f"読み込み失敗 ({exc.strerror})")
            return
        self.reflow()

    def error(self, reason, disable=False):
        self.data = None
        self.rows = []
        self.canvas.delete("all")
        self.canvas.configure(scrollregion=(0, 0, 0, 0))
        self.message.configure(text=reason)
        self.message.pack(before=self.canvas, fill="x")
        if disable:
            self.open_button.state(["disabled"])

    def resize(self, event):
        self.message.configure(wraplength=max(1, event.width - 12))
        if event.width != self.width:
            self.width = event.width
            self.reflow()

    def reflow(self):
        if self.data is None or not self.width:
            return
        try:
            self.rows = layout(self.data, self.width, self.zoom.get())
        except ViewerError as exc:
            self.error(str(exc), disable=str(exc) == DISABLED)
            return
        self.message.pack_forget()
        height = 0
        if self.rows:
            last = self.rows[-1]
            height = last["y"] + last["size"] * 5 // 4
        self.canvas.configure(scrollregion=(0, 0, self.width, height))
        self.canvas.yview_moveto(0)
        self.draw(height)

    def draw(self, height):
        canvas = self.canvas
        canvas.delete("all")
        canvas.create_rectangle(0, 0, self.width, height, fill="white", outline="")
        for row in self.rows:
            size = row["size"]
            for i, char in enumerate(row["text"]):
                canvas.create_text(row["x"] + i * size, row["y"], anchor="nw",
                                   text=char, fill=row["color"], font=(HOST[2], -size))


if __name__ == "__main__":
    window = tk.Tk()
    window.geometry("800x600")
    Viewer(window)
    window.mainloop()
