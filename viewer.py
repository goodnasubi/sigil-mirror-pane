"""Kagami 段3b。文書の解釈と配置は kagami.layout に委ねる。"""

import os
import stat
from collections import deque
from contextlib import ExitStack
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, font, ttk
from urllib.parse import urljoin

from fetch import fetch
from javascript import Page
from kagami import DISABLED, HOST, MAX_BYTES, ViewerError, layout


def read_link(root_fd, directory, href):
    """最初に選択したフォルダを起点に、記号リンクをたどらずに読む。"""
    path = href.strip().split("#", 1)[0].split("?", 1)[0]
    *folders, name = path.split("/")
    if (path.startswith("/") or name in ("", ".", "..")
            or ":" in path or "\\" in path or "\0" in path):
        raise ViewerError("対象外のリンクです")

    parts = []
    descriptors = [root_fd]
    with ExitStack() as stack:
        for part in [*directory, *folders]:
            if part in ("", "."):
                continue
            if part == "..":
                if not parts:
                    raise ViewerError("フォルダ外への移動はできません")
                parts.pop()
                descriptors.pop()
                continue
            fd = os.open(part, os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW,
                         dir_fd=descriptors[-1])
            stack.callback(os.close, fd)
            descriptors.append(fd)
            parts.append(part)
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                     dir_fd=descriptors[-1])
        stack.callback(os.close, fd)
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ViewerError("通常ファイルのみ開けます")
        return os.read(fd, MAX_BYTES + 1), parts


class Viewer:
    def __init__(self, root):
        self.root = root
        root.title("Kagami")
        self.data = None
        self.rows = []
        self.width = 0
        self.root_fd = None
        self.url = None
        self.history = deque(maxlen=32)
        self.links = []
        self.canvas_links = {}
        root.bind("<Destroy>", self.destroy, add="+")
        self.zoom = tk.IntVar(root, 100)
        bar = ttk.Frame(root, padding=6)
        bar.pack(fill="x")
        self.open_button = ttk.Button(bar, text="開く…", command=self.choose)
        self.open_button.pack(side="left")
        for scale in (100, 200):
            ttk.Radiobutton(bar, text=f"{scale}%", variable=self.zoom,
                            value=scale, command=self.reflow).pack(side="left", padx=6)
        self.back_button = ttk.Button(bar, text="戻る", width=5, command=self.back)
        self.back_button.pack(side="left")
        self.back_button.state(["disabled"])
        self.reload_button = ttk.Button(bar, text="再読込", width=6, command=self.reload)
        self.reload_button.pack(side="left")
        self.reload_button.state(["disabled"])
        self.page = None
        self.controls = []
        self.panel = ttk.Frame(root, padding=(6, 2))
        self.permission = tk.BooleanVar(root)
        self.toggle = ttk.Checkbutton(self.panel, text="この文書の JS を許可",
                                      variable=self.permission, command=self.change_permission)
        self.toggle.pack(side="left")
        self.add = ttk.Button(self.panel, text="+", width=4, command=self.increment)
        self.add.pack(side="left", padx=8)
        self.count = ttk.Label(self.panel, text="0", font=(HOST[2], -20))
        self.count.pack(side="left")
        address = ttk.Frame(root, padding=(6, 0, 6, 4))
        address.pack(fill="x")
        self.address = tk.StringVar(root)
        self.entry = ttk.Entry(address, textvariable=self.address)
        self.entry.pack(side="left", fill="x", expand=True)
        self.entry.bind("<Return>", self.submit)
        self.go = ttk.Button(address, text="HTTPSで開く", command=self.submit)
        self.go.pack(side="right")
        self.message = ttk.Label(root, foreground="#992222", padding=6)
        scroll = ttk.Scrollbar(root)
        scroll.pack(side="right", fill="y")
        self.canvas = tk.Canvas(root, bg="#f4f4f4", highlightthickness=0, bd=0,
                                yscrollcommand=scroll.set, yscrollincrement=1)
        self.canvas.pack(fill="both", expand=True)
        scroll.configure(command=self.canvas.yview)
        self.canvas.bind("<Button-1>", self.click)
        self.canvas.bind("<Configure>", self.resize)
        self.canvas.bind("<Button-4>", lambda e: self.canvas.yview_scroll(-60, "units"))
        self.canvas.bind("<Button-5>", lambda e: self.canvas.yview_scroll(60, "units"))
        # Tk が代替字体に置き換える場合も表示しない。
        if font.Font(root, family=HOST[2], size=-16).actual("family") != HOST[2]:
            self.error(f"{HOST[2]} unavailable / 指定字体を利用できません", disable=True)

    def reset_page(self):
        self.permission.set(False)
        self.page = None
        self.count.configure(text="0")
        self.panel.pack_forget()
        self.reload_button.state(["disabled"])

    def change_permission(self):
        self.message.pack_forget()
        if self.permission.get():
            try:
                self.page.allow()
            except ViewerError as exc:
                self.script_error(exc)
        else:
            self.page.reload()
            self.count.configure(text="0")

    def increment(self):
        try:
            self.count.configure(text=str(self.page.click()))
        except ViewerError as exc:
            self.script_error(exc)

    def script_error(self, exc):
        self.permission.set(False)
        self.message.configure(text=str(exc))
        self.message.pack(before=self.canvas, fill="x")

    def reload(self):
        if self.url is not None:
            self.navigate(self.url, reload=True)
        elif self.selected is not None:
            self.load(self.selected)
        else:
            self.open_link(*self.local_link)

    def choose(self):
        path = filedialog.askopenfilename(parent=self.root)
        if path:
            self.load(path)

    def destroy(self, event):
        if event.widget is self.root:
            self.close_folder()

    def close_folder(self):
        if self.root_fd is not None:
            os.close(self.root_fd)
            self.root_fd = None

    def load(self, path):
        self.reset_page()
        self.selected = path
        self.url = None
        self.history.clear()
        self.address.set("")
        self.back_button.state(["disabled"])
        path = Path(path)
        self.directory = []

        def open_selected(name, flags):
            self.close_folder()
            self.root_fd = os.open(path.parent, os.O_PATH | os.O_DIRECTORY)
            return os.open(name, flags, dir_fd=self.root_fd)

        try:
            with open(path.name, "rb", buffering=0, opener=open_selected) as stream:
                self.data = stream.read(MAX_BYTES + 1)
        except OSError as exc:
            self.error(f"読み込み失敗 ({exc.strerror})")
            return
        self.reflow()

    def submit(self, event=None):
        self.navigate(self.address.get())

    def navigate(self, target, reload=False):
        if self.go.instate(["disabled"]):
            return
        self.reset_page()
        if self.url is not None and not reload:
            self.history.append((self.url, self.data))
            self.back_button.state(["!disabled"])
        self.close_folder()
        self.url = self.data = None
        self.canvas.delete("all")
        self.canvas_links.clear()
        self.message.pack_forget()
        self.address.set(target)
        self.root.update_idletasks()
        try:
            self.url, self.data = fetch(target)
        except ViewerError as exc:
            self.error(str(exc), disable=str(exc) == DISABLED)
            return
        self.address.set(self.url)
        self.reflow()

    def back(self):
        if not self.history:
            return
        self.reset_page()
        self.url, self.data = self.history.pop()
        if not self.history:
            self.back_button.state(["disabled"])
        self.address.set(self.url)
        self.reflow()

    def click(self, event):
        current = self.canvas.find_withtag("current")
        if not current or current[0] not in self.canvas_links:
            return
        href = self.links[self.canvas_links[current[0]]]
        if self.url is not None:
            try:
                target = urljoin(self.url, href)
            except ValueError:
                target = href
            self.navigate(target)
            return
        self.open_link(self.directory, href)

    def open_link(self, directory, href):
        self.reset_page()
        try:
            self.data, self.directory = read_link(self.root_fd, directory, href)
        except (OSError, ViewerError) as exc:
            self.reflow()
            reason = exc.strerror if isinstance(exc, OSError) else str(exc)
            self.message.configure(text=f"リンクを開けません ({reason})")
            self.message.pack(before=self.canvas, fill="x")
            return
        self.selected = None
        self.local_link = directory, href
        self.reflow()

    def error(self, reason, disable=False):
        self.reset_page()
        self.close_folder()
        self.url = None
        self.links.clear()
        self.canvas_links.clear()
        self.data = None
        self.rows = []
        self.canvas.delete("all")
        self.canvas.configure(scrollregion=(0, 0, 0, 0))
        self.message.configure(text=reason)
        self.message.pack(before=self.canvas, fill="x")
        if disable:
            self.history.clear()
            for widget in (self.open_button, self.entry, self.go, self.back_button):
                widget.state(["disabled"])

    def resize(self, event):
        self.message.configure(wraplength=max(1, event.width - 12))
        if event.width != self.width:
            self.width = event.width
            self.reflow()

    def reflow(self):
        if self.data is None or not self.width:
            return
        try:
            self.rows = layout(self.data, self.width, self.zoom.get(), links=self.links,
                               controls=self.controls)
        except ViewerError as exc:
            self.error(str(exc), disable=str(exc) == DISABLED)
            return
        self.message.pack_forget()
        self.reload_button.state(["!disabled"])
        if self.controls and self.page is None:
            self.page = Page(self.data)
            self.panel.pack(before=self.canvas, fill="x")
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
        self.canvas_links.clear()
        canvas.create_rectangle(0, 0, self.width, height, fill="white", outline="")
        for row in self.rows:
            size = row["size"]
            for i, char in enumerate(row["text"]):
                link = row["links"][i] if "links" in row else None
                face = (HOST[2], -size)
                if link is not None:
                    face += ("underline",)
                item = canvas.create_text(row["x"] + i * size, row["y"], anchor="nw",
                                          text=char, fill=row["color"], font=face)
                if link is not None:
                    self.canvas_links[item] = link


if __name__ == "__main__":
    window = tk.Tk()
    window.geometry("800x600")
    Viewer(window)
    window.mainloop()
