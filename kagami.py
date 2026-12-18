"""Kagami 段2a。閲覧器からは layout を呼び、文書は隔離後にだけ解釈する。"""

import json
import os
import re
from html.parser import HTMLParser
from pathlib import Path
import subprocess
import sys

P2_SCRIPT = '<script type="module" src="./boot.mjs">'
MAX_BYTES = 64 * 1024
SECONDS = 2
MEMORY = 128 * 1024 * 1024
HOST = ("linux", "Tk Canvas", "Noto Sans CJK JP")
DISABLED = "隔離または上限を設定できないため閲覧を無効化しました"


class ViewerError(Exception):
    """閲覧器で表示する理由。"""


def layout(document: bytes, width: int, zoom: int = 100, *, links=None, controls=None) -> list[dict]:
    return _process(document, width, zoom, links, False, controls)


def check_https_document(document: bytes) -> None:
    _process(document, 1, 100, None, True)


def _process(document, width, zoom, links, check_https, controls=None):
    if len(document) > MAX_BYTES:
        raise ViewerError("入力が64 KiBを超えています")
    if not (type(width) is int and 1 <= width <= 16384
            and type(zoom) is int and zoom in (100, 200)):
        raise ViewerError("幅または拡大率が対象外です")
    if sys.platform != HOST[0]:
        raise ViewerError(DISABLED)
    try:
        worker = subprocess.run(
            [sys.executable, "-I", "-S", str(Path(__file__).resolve()),
             str(width), str(zoom), str(int(check_https))],
            input=document, capture_output=True, timeout=SECONDS,
            env={}, cwd="/", start_new_session=True,
        )
    except subprocess.TimeoutExpired:
        raise ViewerError("処理時間が2秒を超えました") from None
    except OSError:
        raise ViewerError(DISABLED) from None
    if worker.returncode:
        raise ViewerError({
            2: "メモリ上限128 MiBに達しました",
            3: "UTF-8の文書を指定してください",
            4: DISABLED,
            6: "混在コンテンツを遮断しました",
            5: "入力が64 KiBを超えています",
        }.get(worker.returncode, "文書処理を中止しました"))
    rows, targets, detected = json.loads(worker.stdout)
    if controls is not None:
        controls[:] = detected
    if links is None:
        for row in rows:
            row.pop("links", None)
    else:
        links[:] = targets
    return rows



HEADINGS = ("h1", "h2", "h3", "h4", "h5", "h6")
BLOCKS = HEADINGS + ("p", "div", "ul", "ol", "li", "blockquote", "pre")
TAGS = BLOCKS + ("span", "strong", "em", "code")


class MixedContent(Exception):
    pass


CSS_ATTRIBUTES = {
    "style", "fill", "stroke", "filter", "clip-path", "mask", "cursor",
    "marker", "marker-start", "marker-mid", "marker-end",
}
C0_SPACE = {code: " " for code in range(0x20)}
URL_BREAKS = {9: None, 10: None, 13: None}


def mixed_image_set(css):
    # 括弧の深さを追い、image-set の直下にある文字列候補だけを調べる。
    stack = []
    candidate = False
    for match in re.finditer(r"""image-set\s*\(|[(),]|"[^"]*"|'[^']*'|[^\s]""", css):
        token = match[0]
        if token.endswith("("):
            stack.append(token != "(")
            candidate = stack[-1]
        elif token == ")":
            if stack:
                stack.pop()
            candidate = False
        elif token == ",":
            candidate = bool(stack) and stack[-1]
        else:
            if candidate and token[0] in "'\"" and token[1:].lstrip().startswith("http:"):
                return True
            candidate = False
    return False


def check_resource(value, *, css=False, candidates=False):
    # srcset の区切りにもなるタブ・改行は、URL 内から取り除く前にも検査する。
    value = value.lower()
    if candidates and re.search(r"(?:^|[,\s])http:", value.translate(C0_SPACE)):
        raise MixedContent
    value = value.translate(URL_BREAKS)
    if css:
        value = re.sub(r"/\*.*?\*/", "", value, flags=re.S)
        value = re.sub(r"\\([0-9a-f]{1,6})\s?|\\(.)",
                       lambda m: chr(min(int(m[1], 16), 0x10ffff)) if m[1] else m[2],
                       value).lower().translate(C0_SPACE)
        mixed = re.search(r"""(?:url\s*\(\s*|@import\s*)['"]?\s*http:""", value)
        mixed = mixed or ("image-set" in value and mixed_image_set(value))
    elif candidates:
        mixed = re.search(r"(?:^|[,\s])http:", value.translate(C0_SPACE))
    else:
        mixed = value.translate(C0_SPACE).lstrip().startswith("http:")
    if mixed:
        raise MixedContent


class Document(HTMLParser):
    CDATA_CONTENT_ELEMENTS = ("script", "style", "textarea")

    def __init__(self, https=False):
        self.https = https
        super().__init__()
        self.blocks = []
        self.colors = {}
        self.targets = []
        self.link = None
        self.stack = []
        self.styles = []
        self.lists = []
        self.current = None
        self.raw = None
        self.templates = 0
        self.counter = self.button = self.wasm = False
        self.control = None

    def handle_startendtag(self, tag, attrs):
        if tag == "script":
            # HTML の script は /> でも終了タグまで生テキスト。
            self.handle_starttag(tag, attrs)
            self.set_cdata_mode(tag)
        else:
            super().handle_startendtag(tag, attrs)

    def handle_starttag(self, tag, attrs):
        if self.https:
            for name, value in attrs:
                if not value:
                    continue
                if name in CSS_ATTRIBUTES:
                    check_resource(value, css=True)
                elif name in ("srcset", "imagesrcset"):
                    check_resource(value, candidates=True)
                elif (name in ("src", "poster", "background", "xlink:href")
                      or (name == "data" and tag == "object")
                      or (name == "href" and tag not in ("a", "area"))):
                    check_resource(value)
        if tag == "template":
            self.templates += 1
        if not self.templates:
            if tag == "script" and self.get_starttag_text() == P2_SCRIPT:
                self.wasm = True
            element = (tag, dict(attrs).get("id"))
            if element == ("button", "add"):
                self.button = True
                self.control = tag
            elif element == ("span", "count"):
                self.counter = True
                self.control = tag
        if tag in TAGS and not self.templates:
            if tag == "li":
                self.close_element("li", stop_at_list=True)
            parent = self.stack[-1][1] if self.stack else None
            style = len(self.styles)
            self.styles.append((tag, parent))
            pre = tag == "pre" or bool(self.stack and self.stack[-1][2])
            self.stack.append((tag, style, pre))
            if tag in BLOCKS:
                self.current = None
            if tag in ("ul", "ol"):
                self.lists.append(0 if tag == "ol" else None)
            elif tag == "li" and self.lists:
                marker = "・"
                if self.lists[-1] is not None:
                    self.lists[-1] += 1
                    marker = f"{self.lists[-1]}. "
                self.add_text(marker)
        elif tag == "br":
            self.add_text(None)
        elif tag == "a":
            href = dict(attrs).get("href")
            self.link = None
            if href:
                self.link = len(self.targets)
                self.targets.append(href)
        elif tag in ("style", "script"):
            self.raw = tag

    def handle_endtag(self, tag):
        if tag == "template" and self.templates:
            self.templates -= 1
        if tag == self.control:
            self.control = None
        if tag in TAGS and not self.templates:
            self.close_element(tag)
        elif tag == "a":
            self.link = None
        elif tag == self.raw:
            self.raw = None

    def close_element(self, tag, *, stop_at_list=False):
        # 省略された終了タグも内側から閉じる。入れ子のリストでは外側の li を残す。
        for index in reversed(range(len(self.stack))):
            name = self.stack[index][0]
            if stop_at_list and name in ("ul", "ol"):
                return
            if name == tag:
                while len(self.stack) > index:
                    closed, _, _ = self.stack.pop()
                    if closed in BLOCKS:
                        self.current = None
                    if closed in ("ul", "ol"):
                        self.lists.pop()
                return

    def handle_data(self, data):
        if self.raw == "style":
            if self.https:
                check_resource(data, css=True)
            for rule in data.split("}")[:-1]:
                selector, _, declarations = rule.partition("{")
                tag = selector.strip().lower()
                if tag in TAGS:
                    for value in declarations.split(";"):
                        match = re.fullmatch(r"color\s*:\s*(#[0-9a-f]{6})", value.strip().lower())
                        if match:
                            self.colors[tag] = match[1]
        elif self.raw is None and self.stack and not self.templates:
            self.add_text(data)

    def add_text(self, data):
        if self.templates:
            return
        if self.current is None:
            tag = next((name for name, _, _ in reversed(self.stack) if name in BLOCKS),
                       self.stack[0][0] if self.stack else "br")
            self.current = []
            self.blocks.append((tag, self.current))
        _, style, pre = self.stack[-1] if self.stack else ("br", None, False)
        self.current.append((data, self.link, self.control, style, pre))

    def cells(self, parts, colors):
        space = False
        previous = None
        for data, link, control, style, pre in parts:
            if control and self.counter and self.button:
                continue
            if data is None:
                data = "\n"
                pre = True
            if pre:
                data = data.replace("\r\n", "\n").replace("\r", "\n")
            for char in data:
                if pre and char == "\n":
                    space = False
                    previous = None
                    yield None
                    continue
                if not pre and char.isspace():
                    space = True
                    continue
                color = colors[style]
                if space and previous is not None:
                    yield " ", link if previous[1] == link else None, previous[2]
                space = False
                previous = (char, link, color)
                yield previous

    def lines(self, width, zoom):
        # 後置の style も反映し、親から順に文字色を解決する。
        colors = []
        for name, parent in self.styles:
            inherited = colors[parent] if parent is not None else "#000000"
            colors.append(self.colors.get(name, inherited))
        y = 0
        for tag, parts in self.blocks:
            size = (24 if tag in HEADINGS else 16) * zoom // 100
            columns = max(1, width // size)
            line = []
            for cell in self.cells(parts, colors):
                if cell is None or len(line) == columns:
                    yield from runs(tag, line, y, size)
                    y += size * 5 // 4
                    line = []
                if cell is not None:
                    line.append(cell)
            if line:
                yield from runs(tag, line, y, size)
                y += size * 5 // 4


def runs(tag, line, y, size):
    # 折り返し位置を決めてから、同じ行を色ごとの描画単位に分ける。
    start = 0
    while start < len(line):
        color = line[start][2]
        end = start + 1
        while end < len(line) and line[end][2] == color:
            end += 1
        text, links, _ = zip(*line[start:end])
        row = dict(tag=tag, text="".join(text), x=start * size, y=y,
                   size=size, color=color)
        if any(link is not None for link in links):
            row["links"] = links
        yield row
        start = end


def isolate(memory=MEMORY):
    import ctypes as c
    import resource

    resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
    lib = c.CDLL("libseccomp.so.2")
    lib.seccomp_init.restype = c.c_void_p
    # SCMP_ACT_KILL_PROCESS。許可したシステムコール以外は処理を終了する。
    ctx = c.c_void_p(lib.seccomp_init(0x80000000))
    if not ctx:
        raise OSError()
    for name in (b"read", b"write", b"close", b"brk", b"mmap", b"munmap",
                 b"mremap", b"madvise", b"futex", b"clock_gettime",
                 b"rt_sigreturn", b"exit", b"exit_group"):
        number = lib.seccomp_syscall_resolve_name(name)
        if number < 0 or lib.seccomp_rule_add(ctx, 0x7fff0000, number, 0):
            raise OSError()
    if lib.seccomp_load(ctx):
        raise OSError()


def main():
    width, zoom, check_https = map(int, sys.argv[1:])
    try:
        isolate()
    except (ImportError, OSError, ValueError, AttributeError):
        return 4
    try:
        doc = Document(check_https)
        data = sys.stdin.buffer.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            return 5
        doc.feed(data.decode("utf-8"))
        doc.close()
        controls = ["counter"] if doc.counter and doc.button else []
        if doc.wasm:
            controls.append("wasm")
        output = ([], [], []) if check_https else (
            list(doc.lines(width, zoom)), doc.targets, controls)
        sys.stdout.buffer.write(json.dumps(output).encode())
        return 0
    except MixedContent:
        return 6
    except MemoryError:
        return 2
    except UnicodeDecodeError:
        return 3


if __name__ == "__main__":
    status = main()
    sys.stdout.buffer.flush()
    # 隔離後は Python の終了処理で追加のシステムコールを行わない。
    os._exit(status)
