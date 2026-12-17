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



TAGS = ("h1", "h2", "h3", "h4", "h5", "h6", "p")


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
        if tag in TAGS:
            self.current = []
            self.blocks.append((tag, self.current))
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
        if tag in TAGS:
            self.current = None
        elif tag == "a":
            self.link = None
        elif tag == self.raw:
            self.raw = None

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
        elif self.raw is None and self.current is not None:
            self.current.append((data, self.link, self.control))

    def lines(self, width, zoom):
        y = 0
        for tag, parts in self.blocks:
            # 空白を畳んだ後も各セルとリンク番号を対応させる。
            text, links = [], []
            space = False
            for data, link, control in parts:
                if control and self.counter and self.button:
                    continue
                for char in data:
                    if char.isspace():
                        space = True
                        continue
                    if space and text:
                        text.append(" ")
                        links.append(link if links[-1] == link else None)
                    space = False
                    text.append(char)
                    links.append(link)
            text = "".join(text)
            size = (16 if tag == "p" else 24) * zoom // 100
            columns = max(1, width // size)
            for start in range(0, len(text), columns):
                row = dict(tag=tag, text=text[start:start + columns], x=0, y=y,
                           size=size, color=self.colors.get(tag, "#000000"))
                cells = links[start:start + columns]
                if any(cell is not None for cell in cells):
                    row["links"] = cells
                yield row
                y += size * 5 // 4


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
