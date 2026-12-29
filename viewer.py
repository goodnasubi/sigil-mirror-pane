"""Kagami 段5b。文書の解釈と配置は kagami.layout に委ねる。"""

import ipaddress
import json
import os
import socket
import stat
from bisect import bisect_right
from collections import deque, namedtuple
from contextlib import ExitStack
from dataclasses import dataclass, field
from itertools import groupby
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, font, ttk
from urllib.parse import unquote, urljoin

import wasm
import webmcp
from fetch import Rejected, check_public_ip, validate, REDIRECTS, SECONDS as FETCH_SECONDS, fetch
from javascript import Page
from kagami import DISABLED, HOST, MAX_BYTES, SECONDS as LAYOUT_SECONDS, ViewerError, layout


def local_parts(href):
    path = href.strip().split("#", 1)[0].split("?", 1)[0]
    *folders, name = path.split("/")
    if (path.startswith("/") or name in ("", ".", "..")
            or ":" in path or "\\" in path or "\0" in path):
        raise ViewerError("対象外のリンクです")
    return folders, name


def https_target(url, href):
    path, mark, name = href.strip().partition("#")
    return urljoin(url, path) + mark + name


def read_link(root_fd, directory, href):
    """最初に選択したフォルダを起点に、記号リンクをたどらずに読む。"""
    folders, name = local_parts(href)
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


def display_lines(rows):
    # 表のセルと罫線も描画位置順に戻し、同じ行の装飾の境目はつなぐ。
    ordered = sorted((r for r in rows if r["text"]), key=lambda r: r["y"])
    for y, rows_at_y in groupby(ordered, key=lambda r: r["y"]):
        # 表の罫線はセルの後に届く。同じ高さではコピー行の初出順を保つ。
        lines = {}
        for row in rows_at_y:
            lines.setdefault(tuple(row.get("copy_line", ())), []).append(row)
        for runs in lines.values():
            runs.sort(key=lambda r: r["x"])
            yield y, runs, "".join(r["text"] for r in runs)


def draw_y(row):
    return row["y"] + row.get("dy", 0)


def sticky_shift(row, scroll_y):
    sticky = row.get("sticky")
    if not sticky:
        return 0
    base, offset, limit = sticky
    return max(0, min(limit, scroll_y + offset - base))


def sticky_shift_bottom(row, scroll_y):
    # 段6bg: bottom の粘着。表示領域の下端（基準は配置時の表示領域高さ）より下にある分だけ上へ戻し、
    # 親ボックスの上端より上には動かさない。
    sticky = row.get("sticky_b")
    if not sticky:
        return 0
    base, offset, limit = sticky
    return max(-limit, min(0, scroll_y + offset - base))


def sticky_shift_x(row, scroll_x=0):
    # 段6bg: left / right の粘着。left は表示領域の左端から、right は右端（基準は配置時の幅）から
    # 内側へ入る分だけ動かし、親ボックスの外へは出さない。
    sticky = row.get("sticky_x")
    if not sticky:
        return 0
    side, base, offset, limit = sticky
    delta = scroll_x + offset - base
    if side == "l":
        return max(0, min(limit, delta))
    return max(-limit, min(0, delta))


def scroll_draw_y(row, scroll_y=0):
    y = draw_y(row)
    if row.get("fixed"):
        return y + scroll_y
    return y + sticky_shift(row, scroll_y) + sticky_shift_bottom(row, scroll_y)


def scroll_draw_x(row, scroll_x=0):
    if row.get("fixed"):
        return row["x"]
    return row["x"] + sticky_shift_x(row, scroll_x)


def scrolls(row):
    return bool(row.get("fixed") or row.get("sticky") or row.get("sticky_b") or row.get("sticky_x"))


def find_matches(rows, query):
    if not query:
        return
    # 同じ表示行で連続する書式だけをつなぐ。セル境界や非表示部分は越えない。
    end = 0
    while end < len(rows):
        start = end
        end += 1
        while end < len(rows) and rows[end].get("continued"):
            end += 1
        text = "".join(row["text"] for row in rows[start:end])
        offset = pos = 0
        while (pos := text.find(query, pos)) >= 0:
            stop = pos + len(query)
            spans = []
            while offset < stop:
                row = rows[start]
                limit = offset + len(row["text"])
                if row["text"] and limit > pos:
                    spans.append((row, max(pos - offset, 0), min(stop, limit) - offset))
                if limit >= stop:
                    break
                offset = limit
                start += 1
            yield spans
            pos = stop


def document_text(rows):
    return "\n".join(text for _, _, text in display_lines(rows))


Cell = namedtuple("Cell", "x y size item color row", defaults=(None,))


class BodySelection:
    """全体コピーと同じ文字位置を使う。各行末は改行または文書末の位置。"""

    def __init__(self, rows, items):
        self.cells = []
        self.lines = []
        self.tops = []
        self.line_rows = []
        self.marks = {}
        self.anchor = self.cursor = None
        self.has_scroll_rows = any(scrolls(r) for r in rows)
        text = []
        for y, line, line_text in display_lines(rows):
            self.lines.append(len(self.cells))
            self.tops.append(y)
            self.line_rows.append(line[0])
            text.append(line_text)
            for row in line:
                size = row["size"]
                for i, item in enumerate(items[id(row)]):
                    x = row["x"] + i * row.get("advance", size)
                    self.cells.append(Cell(x, draw_y(row), size, item, row["color"], row))
            last = self.cells[-1]
            self.cells.append(Cell(last.x + last.size, last.y, last.size, None, None, last.row))
        self.text = "\n".join(text)

    @staticmethod
    def cell_y(cell, scroll_y=0):
        if cell.row is None:
            return cell.y
        return scroll_draw_y(cell.row, scroll_y)

    @staticmethod
    def cell_x(cell, scroll_x=0):
        if cell.row is None:
            return cell.x
        return cell.x + sticky_shift_x(cell.row, scroll_x)

    @staticmethod
    def _scroll_x(canvas):
        left = canvas.canvasx(0)
        return max(0, round(left)) if isinstance(left, (int, float)) else 0

    @staticmethod
    def _scroll_y(canvas):
        top = canvas.canvasy(0)
        return max(0, round(top)) if isinstance(top, (int, float)) else 0

    def position(self, x, y, scroll_y=None, scroll_x=0):
        if scroll_y is not None and self.has_scroll_rows and self.line_rows:
            hits = []
            nearest = (float("inf"), 0)
            for idx, row in enumerate(self.line_rows):
                cy = scroll_draw_y(row, scroll_y)
                h = row["size"] * 5 // 4
                if cy <= y < cy + h:
                    hits.append((row.get("z", 0), idx))
                dist = min(abs(y - cy), abs(y - (cy + h)))
                if dist < nearest[0]:
                    nearest = (dist, idx)
            line = max(hits)[1] if hits else nearest[1]
        else:
            line = max(0, bisect_right(self.tops, y) - 1)
        start = self.lines[line]
        stop = self.lines[line + 1] if line + 1 < len(self.lines) else len(self.cells)
        return min(range(start, stop), key=lambda i: abs(self.cell_x(self.cells[i], scroll_x) - x))

    def step(self, key, scroll_x=0):
        if key in ("Left", "Right"):
            delta = 1 if key == "Right" else -1
            return max(0, min(len(self.text), self.cursor + delta))
        line = bisect_right(self.lines, self.cursor) - 1
        line += 1 if key == "Down" else -1
        if not 0 <= line < len(self.lines):
            return len(self.text) if line > 0 else 0
        return self.position(self.cell_x(self.cells[self.cursor], scroll_x), self.tops[line], None, scroll_x)

    def selected(self):
        if self.anchor is None:
            return ""
        start, stop = sorted((self.anchor, self.cursor))
        return self.text[start:stop]

    def move(self, canvas, pos):
        # ドラッグ中は前回から変化した文字だけを反転する。
        scroll_y = self._scroll_y(canvas)
        if self.anchor is None:
            self.anchor = self.cursor = pos
        start, stop = sorted((self.cursor, pos))
        for i in range(start, stop):
            cell = self.cells[i]
            if cell.item is None:
                continue
            if i in self.marks:
                canvas.delete(self.marks.pop(i))
                canvas.itemconfigure(cell.item, fill=cell.color)
            else:
                cy = self.cell_y(cell, scroll_y)
                cx = self.cell_x(cell, self._scroll_x(canvas))
                mark = canvas.create_rectangle(
                    cx, cy, cx + cell.size, cy + cell.size * 5 // 4, fill="#184c93",
                    outline="", state="disabled", tags="selection")
                canvas.tag_lower(mark, cell.item)
                canvas.itemconfigure(cell.item, fill="white")
                self.marks[i] = mark
        self.cursor = pos
        self._draw_carets(canvas, scroll_y)

    def _draw_carets(self, canvas, scroll_y):
        canvas.delete("caret")
        if self.anchor is None:
            return
        for i, color in ((self.anchor, "#db6900"), (self.cursor, "#007668")):
            cell = self.cells[i]
            cy = self.cell_y(cell, scroll_y)
            cx = self.cell_x(cell, self._scroll_x(canvas))
            canvas.create_line(cx, cy, cx, cy + cell.size * 5 // 4,
                               fill=color, width=2, state="disabled", tags="caret")

    def refresh_marks(self, canvas, scroll_y):
        if self.anchor is None:
            return
        for i, mark in self.marks.items():
            cell = self.cells[i]
            if cell.row is not None and scrolls(cell.row):
                cy = self.cell_y(cell, scroll_y)
                cx = self.cell_x(cell, self._scroll_x(canvas))
                canvas.coords(mark, cx, cy, cx + cell.size, cy + cell.size * 5 // 4)
        self._draw_carets(canvas, scroll_y)


MAX_TABS = 8


def new_history():
    # 現在の文書を含めて32件。履歴移動では前後の配分だけが変わる。
    return deque(maxlen=31)


@dataclass
class Document:
    data: bytes | None = None
    url: str | None = None
    fragment: str = ""
    root_fd: int | None = None
    directory: list = field(default_factory=list)
    selected: Path | str | None = None
    local_link: tuple | None = None
    history: deque = field(default_factory=new_history)
    future: list = field(default_factory=list)
    layout_width: int | None = None
    layout_height: int | None = None
    layout_scripting: bool = False
    error_reason: str | None = None
    rows: list = field(default_factory=list)
    toggled: set = field(default_factory=set)
    links: list = field(default_factory=list)
    controls: list = field(default_factory=list)
    anchors: dict = field(default_factory=dict)
    headings: list = field(default_factory=list)
    metadata: dict = field(default_factory=dict)


def layout_document(doc, width, zoom, viewport_height=None, scripting=False):
    doc.rows = layout(doc.data, width, zoom, links=doc.links, controls=doc.controls,
                      anchors=doc.anchors, headings=doc.headings, metadata=doc.metadata,
                      toggled=doc.toggled, viewport_height=viewport_height, scripting=scripting)
    doc.layout_width = width
    doc.layout_height = viewport_height
    doc.layout_scripting = scripting
    doc.error_reason = None


@dataclass
class Tab:
    document: Document = field(default_factory=Document)
    label: str = "新しいタブ"
    address: str = ""
    position: float = 0
    zoom: int = 100


class Viewer:
    tabs = None
    selection = None
    pressing = False
    find_query = None
    selected_link = None
    copy_target = None
    hovered_link = None
    link_status = None
    viewport_height = None
    scroll_groups = ()
    row_items = ()
    link_box_rows = ()

    def __init__(self, root):
        self.root = root
        root.title("Kagami")
        self.restore_document(Document())
        self.width = 0
        root.bind("<F6>", lambda event: self.show_list("見出し"))
        root.bind("<F7>", lambda event: self.show_list("リンク"))
        self.tabs = [Tab()]
        self.current = 0
        strip = ttk.Frame(root)
        strip.pack(fill="x")
        ttk.Button(strip, text="+", width=3, command=self.new_tab).pack(side="right")
        ttk.Button(strip, text="閉じる", width=6, command=self.close_tab).pack(side="right")
        self.strip = ttk.Frame(strip)
        self.strip.pack(fill="x", expand=True)
        self.tab_buttons = []
        ttk.Style(root).configure("Tab.TButton", anchor="w")
        for i in range(MAX_TABS):
            button = ttk.Button(self.strip, width=1, style="Tab.TButton",
                                command=lambda n=i: self.switch_tab(n))
            button.grid(row=0, column=i, sticky="ew")
            self.tab_buttons.append(button)
        self.refresh_tabs()
        self.canvas_links = {}
        root.bind("<Destroy>", self.destroy, add="+")
        self.zoom = tk.IntVar(root, 100)
        bar = ttk.Frame(root, padding=(6, 1))
        bar.pack(fill="x")
        self.open_button = ttk.Button(bar, text="開く…", command=self.choose)
        self.open_button.pack(side="left")
        for scale in (100, 200):
            ttk.Radiobutton(bar, text=f"{scale}%", variable=self.zoom,
                            value=scale, command=self.reflow).pack(side="left", padx=6)
        self.back_button = ttk.Button(bar, text="戻る", width=5, command=self.back)
        self.back_button.pack(side="left")
        self.forward_button = ttk.Button(bar, text="進む", width=5, command=self.forward)
        self.forward_button.pack(side="left")
        self.update_history_buttons()
        ttk.Button(bar, text="履歴", width=5,
                   command=lambda: self.show_list("履歴")).pack(side="left")
        ttk.Button(bar, text="ページ情報", command=self.show_page_info).pack(side="left")
        self.reload_button = ttk.Button(bar, text="再読込", width=6, command=self.reload)
        self.reload_button.pack(side="left")
        self.reload_button.state(["disabled"])
        self.page = None
        self.wasm_page = None
        self.form = None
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
        ttk.Button(bar, text="検索", width=5, command=self.start_find).pack(side="left")
        ttk.Button(bar, text="本文をコピー", command=self.copy_document).pack(side="left")
        root.bind("<F8>", self.copy_document)
        self.copy_status = ttk.Label(root)
        search = self.find_bar = ttk.Frame(root, padding=(6, 0, 6, 4))
        ttk.Label(search, text="ページ内検索").pack(side="left")
        self.find_query = tk.StringVar(root)
        self.find_entry = ttk.Entry(search, textvariable=self.find_query, width=8)
        self.find_entry.pack(side="left", fill="x", expand=True)
        self.find_status = ttk.Label(search, width=18)
        self.find_status.pack(side="right")
        for label, step in (("次", 1), ("前", -1)):
            ttk.Button(search, text=label, width=3,
                       command=lambda d=step: self.find(d)).pack(side="left")
        ttk.Button(search, text="終了", width=4, command=self.end_find).pack(side="left")
        root.bind("<Control-f>", self.start_find)
        self.find_entry.bind("<Return>", lambda e: self.find(1))
        self.find_entry.bind("<Shift-Return>", lambda e: self.find(-1))
        self.find_entry.bind("<Escape>", lambda e: self.end_find())
        self.matches = None
        self.find_query.trace_add("write", self.clear_matches)
        self.message = ttk.Label(root, foreground="#992222", padding=6)
        self.status_font = font.nametofont("TkDefaultFont", root=root)
        self.link_status = ttk.Label(root, width=1, font=self.status_font)
        self.link_status.pack(side="bottom", fill="x")
        self.pointer = None
        scroll = ttk.Scrollbar(root)
        scroll.pack(side="right", fill="y")
        self.canvas = tk.Canvas(root, bg="#f4f4f4", highlightthickness=0, bd=0,
                                yscrollincrement=1, takefocus=True)

        def scrolled(first, last):
            scroll.set(first, last)
            self.update_scroll_positions()
            self.update_hover()

        self.canvas.configure(yscrollcommand=scrolled)
        self.canvas.pack(fill="both", expand=True)
        scroll.configure(command=self.canvas.yview)
        for key in ("Prior", "Next", "Home", "End", "Up", "Down", "Tab",
                    "Shift-Tab", "ISO_Left_Tab", "Return", "KP_Enter", "space"):
            self.canvas.bind(f"<{key}>", self.body_key)
        self.canvas.bind("<Escape>", self.escape_body)
        for key in ("Left", "Right", "Up", "Down"):
            self.canvas.bind(f"<Shift-{key}>", self.extend_selection)
        self.canvas.bind("<Motion>", self.hover_link)
        self.canvas.bind("<Leave>", self.hover_link)
        self.canvas.bind("<Control-c>", self.copy_body)
        self.canvas.bind("<Button-1>", self.press_body)
        self.canvas.bind("<B1-Motion>", self.drag_body)
        self.canvas.bind("<ButtonRelease-1>", self.release_body)
        self.canvas.bind("<Configure>", self.resize)
        self.canvas.bind("<Button-4>", lambda e: self.canvas.yview_scroll(-60, "units"))
        self.canvas.bind("<Button-5>", lambda e: self.canvas.yview_scroll(60, "units"))
        # 段5b: WebMCP許可画面。ページ実行許可と呼出の一回許可は分ける。
        self.webmcp_page = None
        self.webmcp_tool = None
        self.webmcp_panel = ttk.Frame(root, padding=(6, 2))
        self.webmcp_permission = tk.BooleanVar(root)
        self.webmcp_toggle = ttk.Checkbutton(
            self.webmcp_panel, text="この文書の実行を許可（WebMCP列挙用）",
            variable=self.webmcp_permission, command=self.change_webmcp_permission)
        self.webmcp_toggle.grid(row=0, column=0, sticky="w")
        self.webmcp_enumerate = ttk.Button(
            self.webmcp_panel, text="読み取り専用操作を列挙",
            command=self.enumerate_webmcp)
        self.webmcp_enumerate.grid(row=0, column=1, padx=8, sticky="w")
        self.webmcp_status = ttk.Label(root, padding=(6, 2), wraplength=760)
        self.webmcp_args = tk.StringVar(root, "{}")
        self.webmcp_entry = ttk.Entry(self.webmcp_panel,
                                      textvariable=self.webmcp_args, width=24)
        self.webmcp_entry.grid(row=1, column=0, pady=2, sticky="w")
        self.webmcp_request = ttk.Button(
            self.webmcp_panel, text="呼出を要求", command=self.request_webmcp)
        self.webmcp_request.grid(row=1, column=1, padx=4, sticky="w")
        self.webmcp_allow = ttk.Button(
            self.webmcp_panel, text="一回だけ許可", command=self.allow_webmcp)
        self.webmcp_allow.grid(row=1, column=2, padx=4, sticky="w")
        self.webmcp_deny = ttk.Button(
            self.webmcp_panel, text="拒否", command=self.deny_webmcp)
        self.webmcp_deny.grid(row=1, column=3, padx=4, sticky="w")
        self.webmcp_allow.state(["disabled"])
        self.webmcp_deny.state(["disabled"])
        self.webmcp_result = ttk.Label(root, padding=(6, 2), wraplength=760)
        # Entry の編集操作や Canvas のリンク選択より先に処理する。
        for widget in (root, self.canvas, self.entry, self.find_entry, self.webmcp_entry):
            for key in ("t", "w", "Tab"):
                widget.bind(f"<Control-{key}>", self.tab_key)
        fixed = font.nametofont("TkFixedFont", root=root)
        self.code_family = fixed.actual("family") if fixed.metrics("fixed") else None
        # Tk が代替字体に置き換える場合も表示しない。
        if font.Font(root, family=HOST[2], size=-16).actual("family") != HOST[2]:
            self.error(f"{HOST[2]} unavailable / 指定字体を利用できません", disable=True)

    def tab_message(self, reason):
        self.message.configure(text=reason)
        self.message.pack(before=self.canvas, fill="x")

    def can_add(self):
        if len(self.tabs) >= MAX_TABS:
            self.tab_message(f"タブは最大{MAX_TABS}件です。追加するにはタブを閉じてください。")
            return False
        return not self.go.instate(["disabled"])

    def new_tab(self):
        if self.can_add():
            self.add_tab(Tab())

    def tab_key(self, event):
        if event.keysym == "t":
            self.new_tab()
        elif event.keysym == "w":
            self.close_tab()
        else:
            self.switch_tab((self.current + 1) % len(self.tabs))
        return "break"

    def refresh_tabs(self):
        if self.tabs is None:
            return
        if self.data is None:
            label = "エラー" if self.error_reason else "新しいタブ"
        else:
            label = self.metadata.get("title", "").strip() or self.url or self.local_name()
        self.tabs[self.current].label = " ".join(label.split())[:80]
        for i, button in enumerate(self.tab_buttons):
            if i < len(self.tabs):
                button.configure(text=("● " if i == self.current else "") + self.tabs[i].label)
                button.state(["pressed" if i == self.current else "!pressed"])
                button.grid()
                self.strip.columnconfigure(i, weight=1)
            else:
                button.grid_remove()
                self.strip.columnconfigure(i, weight=0)

    def add_tab(self, tab):
        self.tabs.append(tab)
        self.switch_tab(len(self.tabs) - 1)

    def close_tab(self):
        self.close_folder()
        self.tabs.pop(self.current)
        if not self.tabs:
            self.tabs.append(Tab())
        index = min(self.current, len(self.tabs) - 1)
        self.current = None
        self.switch_tab(index)

    def restore_document(self, document):
        for name, value in vars(document).items():
            setattr(self, name, value)

    def switch_tab(self, index):
        if index == self.current:
            return
        # 非表示の間は文書と配置結果だけを保持。実行環境や Tk の項目は共有しない。
        if self.current is not None:
            tab = self.tabs[self.current]
            for name in vars(tab.document):
                setattr(tab.document, name, getattr(self, name))
            tab.position = self.canvas.yview()[0]
            tab.address = self.address.get()
            tab.zoom = self.zoom.get()
        self.reset_page()
        self.end_find()
        self.clear_link_selection()
        self.message.pack_forget()
        self.current = index
        tab = self.tabs[index]
        self.restore_document(tab.document)
        # 表示中は Viewer が所有する。遷移後の古い fd や本文を残さない。
        tab.document = Document()
        self.address.set(tab.address)
        self.zoom.set(tab.zoom)
        self.update_history_buttons()
        if self.data is None or not self.width:
            self.canvas.delete("all")
            self.canvas_links.clear()
            self.link_boxes = {}
            self.selection = None
            self.canvas.configure(scrollregion=(0, 0, 0, 0))
            if self.error_reason:
                self.message.configure(text=self.error_reason)
                self.message.pack(before=self.canvas, fill="x")
            self.refresh_tabs()
            self.entry.focus_set()
        else:
            if (self.layout_width != self.width
                    or self.layout_scripting != self.scripting_allowed()
                    or (self.layout_height != self.current_viewport_height()
                        and any(scrolls(r) for r in self.rows))):
                self.reflow()
                if self.data is None:
                    self.entry.focus_set()
                    return
            else:
                self.display_layout()
            self.root.update_idletasks()
            self.canvas.yview_moveto(tab.position)
            self.update_scroll_positions()
            self.canvas.focus_set()

    def link_tab(self, index):
        if not self.can_add():
            return
        href = self.links[index]
        target, allowed = self.link_target(href)
        if not allowed:
            self.tab_message("リンクを開けません（許可されていないリンク先です）")
            return
        # 取得・検査・配置に成功してから新しいタブへ移る。
        doc = Document()
        try:
            if self.url:
                url, mark, name = target.partition("#")
                final, doc.data = fetch(url)
                doc.url, redirect, fragment = final.partition("#")
                doc.fragment = redirect + fragment if redirect else mark + name
            else:
                path, mark, name = href.strip().partition("#")
                doc.fragment = mark + name
                if path:
                    doc.data, doc.directory = read_link(self.root_fd, self.directory, href)
                    doc.local_link = self.directory, href
                else:
                    doc.data, doc.directory = self.data, self.directory
                    doc.selected, doc.local_link = self.selected, self.local_link
                doc.root_fd = os.dup(self.root_fd)
            layout_document(doc, self.width, self.zoom.get())
        except (OSError, ViewerError) as exc:
            if doc.root_fd is not None:
                os.close(doc.root_fd)
            self.tab_message(f"リンクを開けません ({exc})")
            return
        self.add_tab(Tab(document=doc, address=doc.url or "", zoom=self.zoom.get()))
        if doc.fragment:
            self.jump(doc.fragment)

    def clear_wasm(self):
        if self.wasm_page:
            self.wasm_page.reload()
        if self.form:
            self.form.destroy()
            self.form = None
            self.fields.clear()
            self.results.clear()

    def show_form(self, result):
        self.form = ttk.Frame(self.root, padding=(8, 4))
        self.form.pack(before=self.canvas, fill="x")
        self.form.columnconfigure(1, weight=1)
        self.fields = {}
        self.results = {}
        for row, (key, title) in enumerate((("name", "名前"), ("age", "年齢"))):
            ttk.Label(self.form, text=title).grid(row=row, column=0, sticky="w")
            field = ttk.Entry(self.form, exportselection=False)
            field.grid(row=row, column=1, sticky="ew", padx=8, pady=2)
            self.fields[key] = field
        self.send = ttk.Button(self.form, text="送信", command=self.send_wasm)
        self.send.grid(row=0, column=2, rowspan=2)
        for row, key in enumerate(("#out", "#n"), 2):
            ttk.Label(self.form, text=key).grid(row=row, column=0, sticky="w")
            label = ttk.Label(self.form, width=1, font=(HOST[2], -18))
            label.grid(row=row, column=1, sticky="ew", padx=8)
            self.results[key] = label
        self.show_result(result)
        self.fields["name"].focus_set()

    def show_result(self, result):
        for label, value in zip(self.results.values(), result):
            label.configure(text=value)

    def send_wasm(self):
        try:
            for name, field in self.fields.items():
                self.wasm_page.input(name, field.get())
            self.show_result(self.wasm_page.submit())
        except ViewerError as exc:
            self.clear_wasm()
            self.script_error(exc)

    def reset_webmcp(self):
        # 遷移・再読込・戻る・許可解除で未使用の一回許可と結果を破棄する。
        if self.webmcp_page:
            self.webmcp_page.reload()
        self.webmcp_page = None
        self.webmcp_tool = None
        self.webmcp_permission.set(False)
        self.webmcp_args.set("{}")
        self.webmcp_status.configure(text="")
        self.webmcp_result.configure(text="")
        self.webmcp_allow.state(["disabled"])
        self.webmcp_deny.state(["disabled"])
        self.webmcp_panel.pack_forget()
        self.webmcp_status.pack_forget()
        self.webmcp_result.pack_forget()

    def webmcp_error(self, exc):
        self.webmcp_status.configure(text=str(exc))
        self.webmcp_status.pack(before=self.canvas, fill="x")
        self.webmcp_allow.state(["disabled"])
        self.webmcp_deny.state(["disabled"])

    def change_webmcp_permission(self):
        if not self.webmcp_permission.get():
            page = self.webmcp_page
            self.reset_webmcp()
            # 文書自体は残し、実行許可だけを取り消して再び列挙できる形に戻す。
            self.webmcp_page = page
            if page:
                self.webmcp_panel.pack(before=self.canvas, fill="x")
            return
        try:
            self.webmcp_page.allow_page_execution()
        except ViewerError as exc:
            self.webmcp_permission.set(False)
            self.webmcp_error(exc)

    def enumerate_webmcp(self):
        # 再列挙で確認表示が置き換わるため、保留中の要求は破棄する。
        self.webmcp_page.deny()
        self.webmcp_allow.state(["disabled"])
        self.webmcp_deny.state(["disabled"])
        try:
            tools = self.webmcp_page.enumerate_tools()
        except ViewerError as exc:
            self.webmcp_error(exc)
            return
        self.webmcp_tool = tools[0]["name"] if tools else None
        lines = [f"操作: {tool['name']}"
                 + (f"（{tool['description']}）" if tool["description"] else "")
                 for tool in tools]
        lines += self.webmcp_page.rejected
        self.webmcp_status.configure(
            text="\n".join(lines) or "読み取り専用操作はありません")
        self.webmcp_status.pack(before=self.canvas, fill="x")
        self.webmcp_result.configure(text="")
        self.webmcp_result.pack_forget()

    def request_webmcp(self):
        if not self.webmcp_tool:
            self.webmcp_error(ViewerError("先に読み取り専用操作を列挙してください"))
            return
        try:
            arguments = json.loads(self.webmcp_args.get())
        except ValueError:
            self.webmcp_error(ViewerError("引数はJSONのオブジェクトで指定してください"))
            return
        try:
            prompt = self.webmcp_page.request(self.webmcp_tool, arguments)
        except ViewerError as exc:
            self.webmcp_error(exc)
            return
        # 許可画面には提供元・操作名・引数・結果の送付先を示す。まだ呼ばない。
        self.webmcp_status.configure(text=(
            f"提供元: {prompt['provider']}\n操作: {prompt['name']}\n"
            f"引数: {json.dumps(prompt['arguments'], ensure_ascii=False)}\n"
            f"結果の送付先: {prompt['destination']}"))
        self.webmcp_status.pack(before=self.canvas, fill="x")
        self.webmcp_allow.state(["!disabled"])
        self.webmcp_deny.state(["!disabled"])

    def allow_webmcp(self):
        try:
            result = self.webmcp_page.allow_once()
        except ViewerError as exc:
            self.webmcp_error(exc)
            return
        self.webmcp_allow.state(["disabled"])
        self.webmcp_deny.state(["disabled"])
        self.webmcp_result.configure(text=f"結果: {result}")
        self.webmcp_result.pack(before=self.canvas, fill="x")

    def deny_webmcp(self):
        self.webmcp_page.deny()
        self.webmcp_allow.state(["disabled"])
        self.webmcp_deny.state(["disabled"])
        self.webmcp_status.configure(text="拒否しました。操作は呼び出していません")

    def reset_page(self):
        self.clear_selection()
        self.copy_status.pack_forget()
        self.clear_wasm()
        self.reset_webmcp()
        self.wasm_page = None
        self.permission.set(False)
        if self.page:
            self.page.reload()
        self.page = None
        self.count.configure(text="0")
        self.panel.pack_forget()
        self.reload_button.state(["disabled"])

    def scripting_allowed(self):
        return bool((self.wasm_page and self.wasm_page.allowed)
                    or (self.page and self.page.allowed))

    def change_permission(self):
        self.message.pack_forget()
        if self.wasm_page:
            if not self.permission.get():
                self.clear_wasm()
                if self.layout_scripting != self.scripting_allowed():
                    self.reflow()
                return
            try:
                self.wasm_page.allow()
                self.show_form(self.wasm_page.start())
            except ViewerError as exc:
                self.clear_wasm()
                self.script_error(f"Wasm 起動失敗（{exc}）")
                return
            if self.layout_scripting != self.scripting_allowed():
                self.reflow()
            return
        if self.permission.get():
            try:
                self.page.allow()
            except ViewerError as exc:
                self.script_error(exc)
                return
        else:
            self.page.reload()
            self.count.configure(text="0")
        if self.layout_scripting != self.scripting_allowed():
            self.reflow()

    def increment(self):
        try:
            self.count.configure(text=str(self.page.click()))
        except ViewerError as exc:
            self.script_error(exc)

    def script_error(self, exc):
        self.permission.set(False)
        if self.layout_scripting != self.scripting_allowed():
            self.reflow()
        self.message.configure(text=str(exc))
        self.message.pack(before=self.canvas, fill="x")

    def reload(self):
        if self.url is not None:
            self.navigate(self.url + self.fragment, reload=True)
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
            if self.wasm_page:
                self.wasm_page.reload()
            if self.webmcp_page:
                self.webmcp_page.reload()
            for tab in self.tabs:
                if tab.document.root_fd is not None:
                    os.close(tab.document.root_fd)
            self.close_folder()

    def close_folder(self):
        if self.root_fd is not None:
            os.close(self.root_fd)
            self.root_fd = None

    def load(self, path):
        self.toggled = set()
        self.reset_page()
        self.fragment = ""
        self.selected = path
        self.url = None
        self.clear_history()
        self.address.set("")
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

    def local_name(self):
        name = Path(self.selected).name if self.selected else self.local_link[1].split("#")[0]
        return "ローカル " + name

    def page_info(self):
        if self.data is None or not self.width:
            return "表示中の文書はありません"

        def shorten(value):
            value = " ".join(value.split()).replace("\x00", "�")
            return value if len(value) <= 80 else value[:79] + "…"

        def state(allowed):
            return "許可中" if allowed else "無効"

        wasm_allowed = self.wasm_page and self.wasm_page.allowed
        js_allowed = wasm_allowed or (self.page and self.page.allowed)
        mcp_allowed = self.webmcp_page and self.webmcp_page.allowed
        if self.url:
            location = "最終URL " + shorten(self.url + self.fragment)
        else:
            location = shorten(self.local_name() + self.fragment)
        return "\n".join((
            "タイトル " + (shorten(self.metadata["title"]) or "（タイトルなし）"),
            location,
            f"文字コード {self.metadata['codec']}",
            f"本文（UTF-8換算） {self.metadata['size']} バイト",
            f"拡大率 {self.zoom.get()}%",
            f"HTTPS取得上限 全体{FETCH_SECONDS}秒・転送{REDIRECTS}回",
            f"本文上限 {MAX_BYTES // 1024} KiB・配置上限 {LAYOUT_SECONDS}秒",
            "文書取得時のサブリソース取得なし・Cookieなし",
            f"JS {state(js_allowed)}・Wasm {state(wasm_allowed)}",
            f"WebMCP ページ実行 {state(mcp_allowed)}（読み取り専用・呼出ごとに許可）",
        ))

    def show_page_info(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("ページ情報")
        dialog.transient(self.root)
        ttk.Label(dialog, text=self.page_info(), wraplength=480, padding=12).pack()
        close = ttk.Button(dialog, text="閉じる", command=dialog.destroy)
        close.pack(pady=6)
        dialog.bind("<Escape>", lambda event: dialog.destroy())
        dialog.grab_set()
        close.focus_set()

    def list_entries(self, kind):
        if kind == "履歴":
            entries = []
            for index, (url, _, fragment, _) in enumerate(self.timeline()):
                if url is None:
                    url = self.local_name()
                marker = "（現在）" if self.data is not None and index == len(self.history) else ""
                entries.append((f"{index + 1} {marker}{url}{fragment}", index))
            return entries
        if not self.rows:
            return []
        if kind == "見出し":
            return [(f"{tag}  {text}", y) for tag, text, y in self.headings]
        # 同じ href でも別の a 要素は別項目。折り返しや色の境界では分けない。
        labels = {}
        positions = {}
        for row in self.rows:
            for char, index in zip(row["text"], row.get("links", ())):
                if index is not None:
                    positions.setdefault(index, row["y"])
                    labels.setdefault(index, []).append(char)
        return [("".join(chars) + " → " + self.links[index], positions[index])
                for index, chars in labels.items()]

    def show_list(self, kind):
        history = self.history
        rows = self.rows
        entries = self.list_entries(kind)
        dialog = tk.Toplevel(self.root)
        dialog.title(kind + "一覧")
        dialog.transient(self.root)
        dialog.bind("<Escape>", lambda event: dialog.destroy())
        if entries:
            box = tk.Listbox(dialog, width=64, height=min(16, len(entries)),
                             exportselection=False)
            vertical = ttk.Scrollbar(dialog, command=box.yview)
            horizontal = ttk.Scrollbar(dialog, orient="horizontal", command=box.xview)
            box.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
            vertical.pack(side="right", fill="y")
            horizontal.pack(side="bottom", fill="x")
            box.pack(fill="both", expand=True)
            for label, _ in entries:
                box.insert("end", " ".join(label.split()))
            initial = len(self.history) if kind == "履歴" and self.data is not None else 0
            box.selection_set(initial)
            box.activate(initial)
            box.see(initial)
            box.focus_set()

            def select(event=None):
                selection = box.curselection()
                if selection:
                    dialog.destroy()
                    # 背後の文書が再配置されたら古い座標を使わない。
                    if self.history is not history:
                        return
                    if kind == "履歴":
                        self.move_history(entries[selection[0]][1])
                    elif self.rows is rows:
                        self.end_find()
                        self.canvas.yview_moveto(entries[selection[0]][1] / max(1, self.height))

            box.bind("<Return>", select)
            box.bind("<Double-Button-1>", select)
            ttk.Button(dialog, text="移動", command=select).pack(side="left")
        else:
            ttk.Label(dialog, text=kind + "はありません", padding=12).pack()
        ttk.Button(dialog, text="閉じる", command=dialog.destroy).pack(side="right")
        dialog.grab_set()
        return "break"

    def copy_document(self, event=None):
        self.copy_status.pack(side="top", before=self.canvas, fill="x")
        text = document_text(self.rows)
        if not text:
            self.copy_status.configure(text="本文がありません")
            return
        self.copy_text(text)

    def copy_text(self, text):
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
        except tk.TclError:
            self.copy_status.configure(text="コピーできませんでした")
        else:
            self.copy_status.configure(text="コピーしました")

    def start_find(self, event=None):
        self.find_bar.pack(before=self.canvas, fill="x")
        self.find_entry.focus_set()
        self.find_entry.selection_range(0, "end")

    def clear_matches(self, *_):
        self.matches = None
        self.canvas.delete("match")
        self.find_status.configure(text="")

    def end_find(self):
        if self.find_query is not None:
            self.find_query.set("")
            self.find_bar.pack_forget()

    def find(self, step):
        query = self.find_query.get()
        if self.matches is None:
            self.matches = []
            if query and self.data is not None:
                self.matches = list(find_matches(self.rows, query))
            self.match_index = 0 if step > 0 else len(self.matches) - 1
        elif self.matches:
            self.match_index = (self.match_index + step) % len(self.matches)
        if not self.matches:
            self.find_status.configure(text="0件")
            return
        self.find_status.configure(text=f"{len(self.matches)}件中{self.match_index + 1}件目")
        spans = self.matches[self.match_index]
        self.canvas.delete("match")
        if not spans[0][0].get("fixed"):
            self.canvas.yview_moveto(spans[0][0]["y"] / max(1, self.height))
            self.update_scroll_positions()
        top = self.canvas.canvasy(0)
        scroll_y = max(0, round(top)) if isinstance(top, (int, float)) else 0
        for row, start, end in spans:
            if row.get("clipped"):
                continue
            size = row["size"]
            x, y = scroll_draw_x(row, BodySelection._scroll_x(self.canvas)), scroll_draw_y(row, scroll_y)
            highlight = self.canvas.create_rectangle(
                x + start * row.get("advance", size), y,
                x + (end - 1) * row.get("advance", size) + size, y + size * 5 // 4,
                fill="#ffe680", outline="", tags="match")
            row_items = self.row_items.get(id(row)) if isinstance(self.row_items, dict) else None
            if row_items and row_items[0] is not None:
                self.canvas.tag_lower(highlight, row_items[0])
            else:
                self.canvas.tag_raise(highlight, "paper")

    def init_history(self):
        self.toggled = set()
        self.history = new_history()
        self.future = []

    def update_history_buttons(self):
        self.back_button.state(["!disabled" if self.history else "disabled"])
        self.forward_button.state(["!disabled" if self.future else "disabled"])

    def clear_history(self):
        self.history.clear()
        self.future.clear()
        self.update_history_buttons()

    def snapshot(self):
        return self.url, self.data, self.fragment, self.canvas.yview()[0]

    def timeline(self):
        current = [self.snapshot()] if self.data is not None else []
        return [*self.history, *current, *self.future]

    def remember(self):
        self.history.append(self.snapshot())
        self.future.clear()
        self.update_history_buttons()

    def jump(self, fragment, *, remember=False):
        self.clear_selection()
        try:
            identifier = unquote(fragment[1:], errors="strict")
        except UnicodeDecodeError:
            return
        y = self.anchors.get(identifier) if identifier else 0
        if y is None:
            return
        if remember:
            self.remember()
            # 許可状態を持つ文書では通常の遷移と同様に権限を破棄する。
            if self.page or self.wasm_page or self.webmcp_page:
                self.reset_page()
                self.reflow()
                if self.data is None:
                    return
        self.end_find()
        self.clear_link_selection()
        self.canvas.delete("link_focus")
        self.fragment = fragment
        if self.url:
            self.address.set(self.url + fragment)
        self.canvas.yview_moveto(y / max(1, self.height))
        self.update_scroll_positions()

    def navigate(self, target, reload=False):
        if self.go.instate(["disabled"]):
            return
        target, mark, name = target.partition("#")
        if mark and self.url and target == self.url and not reload:
            self.jump(mark + name, remember=True)
            return
        self.toggled = set()
        self.reset_page()
        if self.url is not None and not reload:
            self.remember()
        elif self.root_fd is not None:
            self.clear_history()
        elif not reload:
            self.future.clear()
            self.update_history_buttons()
        self.fragment = ""
        self.close_folder()
        self.url = self.data = None
        self.clear_link_selection()
        self.canvas.delete("all")
        self.link_boxes = {}
        self.canvas_links.clear()
        self.message.pack_forget()
        self.address.set(target)
        self.root.update_idletasks()
        try:
            self.url, self.data = fetch(target)
        except ViewerError as exc:
            self.error(str(exc), disable=str(exc) == DISABLED)
            return
        self.url, redirect_mark, redirect_name = self.url.partition("#")
        self.address.set(self.url)
        self.reflow()
        if self.data is not None and (mark or redirect_mark):
            self.jump(redirect_mark + redirect_name if redirect_mark else mark + name)

    def back(self):
        self.move_history(len(self.history) - 1)

    def forward(self):
        self.move_history(len(self.history) + int(self.data is not None))

    def move_history(self, index):
        entries = self.timeline()
        if not 0 <= index < len(entries):
            return
        if self.data is not None and index == len(self.history):
            return
        self.toggled = set()
        self.reset_page()
        self.history.clear()
        self.history.extend(entries[:index])
        self.future = entries[index + 1:]
        self.update_history_buttons()
        self.url, self.data, self.fragment, position = entries[index]
        self.address.set(self.url + self.fragment if self.url else "")
        self.reflow()
        self.canvas.yview_moveto(position)
        self.update_scroll_positions()

    def body_key(self, event):
        key = event.keysym
        if self.data is None or not self.rows:
            return
        if key in ("Tab", "ISO_Left_Tab"):
            if not self.canvas_links:
                return  # リンクがなければ通常のフォーカス移動
            self.select_link(-1 if key == "ISO_Left_Tab" or event.state & 1 else 1)
        elif key in ("Return", "KP_Enter", "space"):
            if self.selected_link is not None:
                if self.selected_link < 0:
                    self.toggle_detail(self.selected_link)
                elif key != "space":
                    self.activate_link(self.selected_link)
        else:
            page = self.canvas.winfo_height()
            top = self.canvas.canvasy(0)
            step = 60 * self.zoom.get() // 100
            target = {"Prior": top - page, "Next": top + page, "Home": 0,
                      "End": self.height, "Up": top - step, "Down": top + step}
            self.scroll_to(target[key])
        return "break"

    def scroll_to(self, y):
        limit = max(0, self.height - self.canvas.winfo_height())
        self.canvas.yview_moveto(max(0, min(limit, y)) / max(1, self.height))
        self.update_scroll_positions()

    def select_link(self, direction):
        # 表などで描画順が異なっても、開閉操作をリンクの文書順に挟む。
        order = sorted(self.link_boxes, key=lambda i: (self.detail_order[i], 0, -i)
                       if i < 0 else (i, 1, 0))
        if self.selected_link is None:
            index = 0 if direction > 0 else -1
        else:
            index = order.index(self.selected_link) + direction
        self.selected_link = order[index % len(order)]
        self.focus_target()

    def _draw_link_focus(self, scroll_y):
        canvas = self.canvas
        canvas.delete("link_focus")
        if self.selected_link is None or self.selected_link not in self.link_boxes:
            return None
        boxes = self.link_boxes[self.selected_link]
        rows = (self.link_box_rows.get(self.selected_link)
                if isinstance(self.link_box_rows, dict) else None)
        first_box = None
        first_row = None
        for i, box in enumerate(boxes):
            row = rows[i] if rows and i < len(rows) else None
            shift = (scroll_draw_y(row, scroll_y) - draw_y(row)) if row is not None else 0
            shift_x = sticky_shift_x(row, BodySelection._scroll_x(canvas)) if row is not None else 0
            coords = (box[0] + shift_x, box[1] + shift, box[2] + shift_x, box[3] + shift)
            canvas.create_rectangle(*coords, outline="#0046bb", width=2,
                                    state="disabled", tags="link_focus")
            if first_box is None:
                first_box, first_row = coords, row
        return first_box, first_row

    def focus_target(self, *, scroll=True):
        canvas = self.canvas
        top = canvas.canvasy(0)
        scroll_y = max(0, round(top)) if isinstance(top, (int, float)) else 0
        drawn = self._draw_link_focus(scroll_y)
        if drawn is not None:
            (_, y, _, bottom), first_row = drawn
            if (scroll and not (first_row is not None and first_row.get("fixed"))
                    and isinstance(top, (int, float))
                    and (y < top or bottom > top + canvas.winfo_height())):
                self.scroll_to(y)
        self.show_target()

    def clear_link_selection(self):
        self.pointer = None
        self.selected_link = self.hovered_link = None
        self.show_target()

    def hover_link(self, event):
        self.pointer = None if event.type == tk.EventType.Leave else (event.x, event.y)
        self.update_hover()

    def update_hover(self):
        # スクロールだけでは Tk の current が更新されない。
        index = None
        if self.pointer is not None:
            x, y = self.pointer
            y = self.canvas.canvasy(y)
            for item in reversed(self.canvas.find_overlapping(x, y, x, y)):
                if not {"link_focus", "caret", "selection"}.intersection(self.canvas.gettags(item)):
                    index = self.canvas_links.get(item)
                    break
        if self.hovered_link != index:
            self.hovered_link = index
            self.show_target()

    def link_target(self, href):
        # 名前解決・ファイル参照を伴わない検査だけを行う。
        try:
            if self.url is not None:
                target = https_target(self.url, href)
                host = validate(target.partition("#")[0]).hostname
                if ":" in host:
                    check_public_ip(ipaddress.IPv6Address(host))
                else:
                    # 名前解決せず、取得時に IPv4 と解釈される整数・16進・8進・省略形も調べる。
                    try:
                        packed = socket.inet_aton(host.removesuffix("."))
                    except OSError:
                        pass  # ホスト名の接続先は取得時に検査する。
                    else:
                        check_public_ip(ipaddress.IPv4Address(packed))
                return target, True
            path, mark, fragment = href.strip().partition("#")
            if mark and not path:
                filename = (Path(self.selected).name if self.selected else
                            self.local_link[1].strip().split("#")[0].split("?")[0])
                return filename + mark + fragment, True
            folders, name = local_parts(path)
            depth = len(self.directory)
            for part in folders:
                if part not in ("", "."):
                    depth += -1 if part == ".." else 1
                    if depth < 0:
                        return href, False
            return path.partition("?")[0] + mark + fragment, True
        except (Rejected, ValueError, ViewerError):
            return href, False

    def show_target(self):
        if self.link_status is None:
            return
        index = self.hovered_link if self.hovered_link is not None else self.selected_link
        self.copy_target = None
        text = ""
        if index is not None and index >= 0:
            self.copy_target, allowed = self.link_target(self.links[index])
            text = "" if allowed else "開けません: "
            text += "".join(c if c.isprintable() else " " for c in self.copy_target)
            width = self.link_status.winfo_width() - 4
            measure = self.status_font.measure
            if measure(text) > width:
                lo, hi = 0, len(text)
                while lo < hi:
                    mid = (lo + hi + 1) // 2
                    if measure(text[:mid] + "…") <= width:
                        lo = mid
                    else:
                        hi = mid - 1
                text = text[:lo] + "…"
        self.link_status.configure(text=text)

    def copy_body(self, event):
        text = self.selection.selected() if self.selection else ""
        if text or self.copy_target is not None:
            self.copy_status.pack(side="bottom", before=self.canvas, fill="x")
            self.copy_text(text or self.copy_target)
        return "break"

    def clear_selection(self):
        self.pressing = False
        if self.selection and self.selection.anchor is not None:
            self.selection.move(self.canvas, self.selection.anchor)
            self.selection.anchor = self.selection.cursor = None
            self.canvas.delete("caret")

    def escape_body(self, event):
        self.clear_selection()
        self.entry.focus_set()

    def press_body(self, event):
        self.canvas.focus_set()
        self.clear_selection()
        if self.selection:
            self.pressing = True
            self.press_point = (event.x, event.y)
            self.dragged = False
            if self.selection.cells:
                scroll_y = BodySelection._scroll_y(self.canvas)
                self.selection.move(self.canvas, self.selection.position(
                    event.x, self.canvas.canvasy(event.y), scroll_y, BodySelection._scroll_x(self.canvas)))

    def drag_body(self, event):
        self.hover_link(event)
        if self.pressing:
            x, y = self.press_point
            if not self.dragged and max(abs(x - event.x), abs(y - event.y)) < 3:
                return
            self.dragged = True
            if not self.selection.cells:
                return
            scroll_y = BodySelection._scroll_y(self.canvas)
            pos = self.selection.position(event.x, self.canvas.canvasy(event.y), scroll_y,
                                          BodySelection._scroll_x(self.canvas))
            if pos != self.selection.cursor:
                self.selection.move(self.canvas, pos)

    def release_body(self, event):
        if self.pressing:
            self.drag_body(event)
            self.pressing = False
            if not self.dragged:
                self.click(event)

    def extend_selection(self, event):
        sel = self.selection
        if not sel or not sel.cells:
            return
        top = self.canvas.canvasy(0)
        scroll_y = max(0, round(top)) if isinstance(top, (int, float)) else 0
        if sel.anchor is None:
            sel.move(self.canvas, sel.position(0, top, scroll_y))
        sel.move(self.canvas, sel.step(event.keysym, BodySelection._scroll_x(self.canvas)))
        cell = sel.cells[sel.cursor]
        cy = sel.cell_y(cell, scroll_y)
        bottom = cy + cell.size * 5 // 4
        if not (cell.row is not None and cell.row.get("fixed")) and (cy < top or bottom > top + self.canvas.winfo_height()):
            self.scroll_to(cy)
        return "break"

    def click(self, event):
        self.canvas.focus_set()
        current = self.canvas.find_withtag("current")
        if not current or current[0] not in self.canvas_links:
            return
        index = self.canvas_links[current[0]]
        if index < 0:
            self.toggle_detail(index)
        elif getattr(event, "state", 0) & 4:
            self.link_tab(index)
        else:
            self.activate_link(index)

    def toggle_detail(self, target):
        top = self.canvas.canvasy(0)
        self.toggled.symmetric_difference_update({-target - 1})
        self.reflow()
        if target in self.link_boxes:
            self.scroll_to(top)
            self.selected_link = target
            self.focus_target(scroll=False)

    def activate_link(self, index):
        href = self.links[index]
        if self.url is not None:
            try:
                target = https_target(self.url, href)
            except ValueError:
                target = href
            self.navigate(target)
            return
        self.open_link(self.directory, href)

    def open_link(self, directory, href):
        path, mark, name = href.strip().partition("#")
        if mark and not path:
            self.jump(mark + name, remember=True)
            return
        self.toggled = set()
        self.reset_page()
        try:
            self.data, self.directory = read_link(self.root_fd, directory, href)
        except (OSError, ViewerError) as exc:
            self.reflow()
            reason = exc.strerror if isinstance(exc, OSError) else str(exc)
            self.message.configure(text=f"リンクを開けません ({reason})")
            self.message.pack(before=self.canvas, fill="x")
            return
        self.clear_history()
        self.fragment = ""
        self.selected = None
        self.local_link = directory, href
        self.reflow()
        if mark and self.data is not None:
            self.jump(mark + name)

    def error(self, reason, disable=False):
        if self.root_fd is not None:
            self.clear_history()
        self.reset_page()
        self.close_folder()
        self.url = None
        self.links.clear()
        self.canvas_links.clear()
        self.data = None
        self.error_reason = reason
        self.metadata = {}
        self.headings = []
        self.end_find()
        self.rows = []
        self.selection = None
        self.clear_link_selection()
        self.canvas.delete("all")
        self.link_boxes = {}
        self.canvas.configure(scrollregion=(0, 0, 0, 0))
        self.message.configure(text=reason)
        self.message.pack(before=self.canvas, fill="x")
        self.refresh_tabs()
        if disable:
            self.clear_history()
            for widget in (self.open_button, self.entry, self.go, self.back_button):
                widget.state(["disabled"])

    def current_viewport_height(self):
        vh = self.viewport_height
        if type(vh) is int and 1 <= vh <= 16384:
            return vh
        h = self.canvas.winfo_height()
        return h if type(h) is int and 1 < h <= 16384 else None

    def update_scroll_positions(self):
        if not self.scroll_groups:
            return
        top = self.canvas.canvasy(0)
        if not isinstance(top, (int, float)):
            return
        scroll_y = max(0, round(top))
        scroll_x = BodySelection._scroll_x(self.canvas)
        moved = False
        for group in self.scroll_groups:
            spec, group_items, cur, cur_x = group
            if spec == "fixed":
                target, target_x = scroll_y, 0
            else:
                target = sticky_shift(spec, scroll_y) + sticky_shift_bottom(spec, scroll_y)
                target_x = sticky_shift_x(spec, scroll_x)
            delta, delta_x = target - cur, target_x - cur_x
            if delta or delta_x:
                moved = True
                for item in group_items:
                    self.canvas.move(item, delta_x, delta)
                group[2], group[3] = target, target_x
        if moved:
            if self.selected_link is not None:
                self._draw_link_focus(scroll_y)
            if self.selection is not None:
                self.selection.refresh_marks(self.canvas, scroll_y)

    def resize(self, event):
        self.message.configure(wraplength=max(1, event.width - 12))
        height = getattr(event, "height", None)
        height_changed = type(height) is int and 1 < height <= 16384 and height != self.viewport_height
        if height_changed:
            self.viewport_height = height
        if event.width != self.width:
            self.width = event.width
            self.reflow()
        elif height_changed and any(scrolls(r) for r in self.rows):
            self.reflow()

    def reflow(self):
        self.clear_selection()
        if self.data is None or not self.width:
            return
        try:
            self.headings = []
            self.metadata = {}
            layout_document(self, self.width, self.zoom.get(), self.current_viewport_height(),
                            scripting=self.scripting_allowed())
        except ViewerError as exc:
            self.error(str(exc), disable=str(exc) == DISABLED)
            return
        self.display_layout()

    def display_layout(self):
        self.refresh_tabs()
        self.end_find()
        self.reload_button.state(["!disabled"])
        if self.page is None and self.wasm_page is None:
            self.message.pack_forget()
            if self.url and "wasm" in self.controls:
                self.wasm_page = wasm.Page(self.url, document=self.data)
                self.toggle.configure(text=f"この文書の JS / Wasm を許可（{self.url}）")
                self.add.pack_forget()
                self.count.pack_forget()
                self.panel.pack(before=self.canvas, fill="x")
            elif "counter" in self.controls:
                self.page = Page(self.data)
                self.toggle.configure(text="この文書の JS を許可")
                self.add.pack(side="left", padx=8)
                self.count.pack(side="left")
                self.panel.pack(before=self.canvas, fill="x")
        if self.webmcp_page is None and "legacy" not in self.controls and b"modelContext" in self.data \
                and b"registerTool" in self.data:
            origin = self.url or "ローカル文書"
            self.webmcp_page = webmcp.Page(origin, self.data)
            self.webmcp_panel.pack(before=self.canvas, fill="x")
        # 末尾の visibility:hidden も配置上の高さに含める。
        height = self.metadata["height"]
        self.height = height
        self.canvas.configure(scrollregion=(0, 0, self.width, height))
        self.canvas.yview_moveto(0)
        self.draw(height)

    def draw(self, height):
        canvas = self.canvas
        self.clear_link_selection()
        canvas.delete("all")
        self.canvas_links.clear()
        self.link_boxes = {}
        self.link_box_rows = {}
        self.detail_order = {}
        self.scroll_groups = []
        canvas.create_rectangle(0, 0, self.width, height, fill="white", outline="", tags="paper")
        # 段6be: z-index の昇順、同値・auto は文書順で層ごとに背景・枠線→文字を描く。
        layers = {}
        for row in self.rows:
            layers.setdefault(row.get("z", 0), []).append(row)
        items = {}
        for z in sorted(layers):
            layer_rows = layers[z]
            row_groups = {}
            bg_paper = ("paper",) if z <= 0 else ()
            for row in layer_rows:
                group_items = None
                if scrolls(row):
                    group_items = []
                    # 段6bg: 粘着は行そのもの（top・bottom・left・right の記録を持つ）から追従量を求める。
                    spec = "fixed" if row.get("fixed") else row
                    row_groups[id(row)] = group_items
                    self.scroll_groups.append([spec, group_items, 0, 0])
                for left, top, right, bottom, color in row.get("fills", ()):
                    item = canvas.create_rectangle(left, top, right, bottom, fill=color,
                                                   outline="", tags=bg_paper + ("background",))
                    if group_items is not None:
                        group_items.append(item)
                for left, top, right, bottom, lines in row.get("borders", ()):
                    for side, width, style, color in lines:
                        half = width / 2
                        coords = ((left, top + half, right, top + half),
                                  (right - half, top, right - half, bottom),
                                  (left, bottom - half, right, bottom - half),
                                  (left + half, top, left + half, bottom))[side]
                        dash = {"dotted": (width, width), "dashed": (3 * width, 2 * width)}
                        item = canvas.create_line(*coords, width=width, fill=color,
                                                  dash=dash.get(style), tags=bg_paper + ("border",))
                        if group_items is not None:
                            group_items.append(item)
                for left, top, bottom, thickness, *colors in row.get("quotes", ()):
                    item = canvas.create_rectangle(left, top, left + thickness, bottom,
                                                   fill=colors[0] if colors else "#657589",
                                                   outline="", tags=bg_paper + ("quote",))
                    if group_items is not None:
                        group_items.append(item)
                if row.get("clipped"):
                    continue
                if row.get("background"):
                    x, y, size = row["x"], draw_y(row), row["size"]
                    count = len(row.get("decoration", row["text"]))
                    width = row.get("rule", (count - 1) * row.get("advance", size) + size)
                    item = canvas.create_rectangle(x, y, x + width, y + size * 5 // 4,
                                                   fill=row["background"], outline="",
                                                   tags=bg_paper + ("background",))
                    if group_items is not None:
                        group_items.append(item)
                elif "code" in row and not self.code_family:
                    size = row["size"]
                    for i, code in enumerate(row["code"]):
                        if code:
                            x, y = row["x"] + i * row.get("advance", size), draw_y(row)
                            item = canvas.create_rectangle(x, y, x + size, y + size * 5 // 4,
                                                           fill=row.get("code_background", "#e8eef5"),
                                                           outline="", tags=bg_paper + ("background",))
                            if group_items is not None:
                                group_items.append(item)
            for row in layer_rows:
                group_items = row_groups.get(id(row))
                if row.get("clipped"):
                    items[id(row)] = [None] * len(row["text"])
                    continue
                items[id(row)] = []
                size = row["size"]
                if "rule" in row:
                    x, y = row["x"], row["y"] + size * 5 // 8
                    item = canvas.create_line(x, y, x + row["rule"], y, fill=row["color"],
                                              width=max(1, size // 16))
                    if group_items is not None:
                        group_items.append(item)
                    continue
                # リンク番号は非負。開閉操作には文書内の details 番号を負に写す。
                detail = -1 - row["detail"] if "detail" in row else None
                if "preceding_links" in row:
                    self.detail_order[detail] = row["preceding_links"]
                previous = None
                for i, char in enumerate(row.get("decoration", row["text"])):
                    link = row["links"][i] if "links" in row else None
                    code = "code" in row and row["code"][i]
                    family = row.get("family")
                    if family == "monospace":
                        name = self.code_family or "monospace"
                    elif family == "serif":
                        name = "Noto Serif CJK JP"
                    elif family is None and code and self.code_family:
                        name = self.code_family
                    else:
                        name = HOST[2]
                    face = (name, -size)
                    if row.get("bold", code and not self.code_family and "background" in row):
                        face += ("bold",)
                    if row.get("italic"):
                        face += ("italic",)
                    if row.get("strike"):
                        face += ("overstrike",)
                    if link is not None and row.get("link_decoration", True):
                        face += ("underline",)
                    x, y = row["x"] + i * row.get("advance", size), draw_y(row)
                    item = canvas.create_text(x, y, anchor="nw",
                                              text=char, fill=row["color"], font=face)
                    items[id(row)].append(item)
                    if group_items is not None:
                        group_items.append(item)
                    target = link if link is not None else detail
                    if row.get("underline"):
                        thickness = max(1, size // 16)
                        baseline = y + size * 5 // 4 - 2 * thickness
                        line = canvas.create_line(x, baseline, x + size, baseline, fill=row["color"],
                                                  width=thickness, dash=(thickness, 2 * thickness))
                        if group_items is not None:
                            group_items.append(line)
                        if target is not None:
                            self.canvas_links[line] = target
                    if target is not None:
                        self.canvas_links[item] = target
                        # 折り返しをまたぐリンクは行ごとに枠を分ける。
                        boxes = self.link_boxes.setdefault(target, [])
                        box_rows = self.link_box_rows.setdefault(target, [])
                        if previous == target:
                            boxes[-1][2] = x + size
                        else:
                            boxes.append([x, y, x + size, y + size * 5 // 4])
                            box_rows.append(row)
                    previous = target
        self.row_items = items
        self.selection = BodySelection(self.rows, items)
        self.update_scroll_positions()


if __name__ == "__main__":
    window = tk.Tk()
    window.geometry("800x600")
    Viewer(window)
    window.mainloop()
