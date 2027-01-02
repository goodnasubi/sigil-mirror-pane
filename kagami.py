"""Kagami 段2a。閲覧器からは layout を呼び、文書は隔離後にだけ解釈する。"""

import base64
from bisect import bisect_left
import codecs
from collections import Counter, namedtuple
from email.message import Message
import itertools
import json
from fractions import Fraction
from functools import lru_cache
import math
import operator
import os
import copy
import re
from html import unescape
from html.parser import HTMLParser
from itertools import islice
from pathlib import Path
import struct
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


# 隔離後はモジュールを読み込めない。宣言から任意のコーデックを引かない。
CHARSETS = {
    "utf-8": "utf-8", "utf8": "utf-8",
    "shift_jis": "cp932", "shift-jis": "cp932", "sjis": "cp932",
    "cp932": "cp932", "windows-31j": "cp932", "ms932": "cp932",
    "euc-jp": "euc_jp", "euc_jp": "euc_jp",
    "iso-2022-jp": "iso2022_jp", "iso2022jp": "iso2022_jp",
}


class CheckedDocument(bytes):
    """混在検査済みの UTF-8。再配置時に元の meta を再適用しない。"""


class CharsetParser(HTMLParser):
    charset = None

    def handle_starttag(self, tag, attrs):
        if tag != "meta" or self.charset is not None:
            return
        fields = dict(attrs)
        if "charset" in fields:
            self.charset = fields["charset"] or ""
        elif (fields.get("http-equiv") or "").strip().lower() == "content-type":
            message = Message()
            message["Content-Type"] = fields.get("content") or ""
            self.charset = message.get_param("charset")


def document_codec(data, charset):
    if not charset:
        parser = CharsetParser()
        # ASCII の宣言だけを探すため、バイト位置を保ったまま仮読みする。
        parser.feed(data.decode("latin1"))
        parser.close()
        charset = parser.charset
    if charset is None:
        # ISO-2022-JP の漢字指定も ASCII 範囲に収まる。推定変換はしない。
        if b"\x1b$B" in data or b"\x1b$@" in data:
            return None
        return "utf-8"
    if isinstance(charset, str) and charset.isascii():
        return CHARSETS.get(charset.strip().lower())


def layout(document: bytes, width: int, zoom: int = 100, *, links=None, controls=None,
           anchors=None, headings=None, metadata=None, toggled=(),
           viewport_height=None, scripting: bool = False) -> list[dict]:
    return _process(document, width, zoom, links, False, controls,
                    anchors=anchors, headings=headings, metadata=metadata, toggled=toggled,
                    viewport_height=viewport_height, scripting=scripting)


def check_https_document(document: bytes, charset="") -> bytes:
    return _process(document, 1, 100, None, True, charset=charset)


def _process(document, width, zoom, links, check_https, controls=None, charset="",
             anchors=None, headings=None, metadata=None, toggled=(), viewport_height=None,
             scripting=False):
    if len(document) > MAX_BYTES:
        raise ViewerError("入力が64 KiBを超えています")
    if not (type(width) is int and 1 <= width <= 16384
            and type(zoom) is int and zoom in (100, 200)):
        raise ViewerError("幅または拡大率が対象外です")
    if viewport_height is not None and not (type(viewport_height) is int and 1 <= viewport_height <= 16384):
        raise ViewerError("幅または拡大率が対象外です")
    if type(scripting) is not bool:
        raise ViewerError("スクリプト許可状態が対象外です")
    vh = DEFAULT_VIEWPORT_HEIGHT * (zoom // 100) if viewport_height is None else viewport_height
    if sys.platform != HOST[0]:
        raise ViewerError(DISABLED)
    if isinstance(document, CheckedDocument):
        charset = "utf-8"
    try:
        worker = subprocess.run(
            [sys.executable, "-I", "-S", str(Path(__file__).resolve()),
             str(width), str(zoom), str(int(check_https)), charset, json.dumps(sorted(toggled)),
             str(vh), str(int(scripting))],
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
            3: "宣言された文字コード（宣言なしはUTF-8）で読めないバイト列です",
            7: "charsetの宣言がないか未対応です",
            8: "UTF-8変換後の本文が64 KiBを超えています",
            4: DISABLED,
            6: "混在コンテンツを遮断しました",
            5: "入力が64 KiBを超えています",
        }.get(worker.returncode, "文書処理を中止しました"))
    if check_https:
        codec, body = json.loads(worker.stdout)
        checked = CheckedDocument(body.encode())
        checked.codec = codec
        checked.legacy = codec != "utf-8"
        return checked
    rows, targets, detected, positions, outline, title, codec, size, height = json.loads(worker.stdout)
    if metadata is not None:
        if isinstance(document, CheckedDocument):
            codec = document.codec
        metadata.update(title=title, codec=codec, size=size, height=height)
    if headings is not None:
        headings[:] = outline
    if anchors is not None:
        anchors.clear()
        anchors.update(positions)
    if isinstance(document, CheckedDocument) and document.legacy:
        detected = ["legacy"]
    if controls is not None:
        controls[:] = detected
    if links is None:
        for row in rows:
            row.pop("links", None)
    else:
        links[:] = targets
    return rows



HEADINGS = ("h1", "h2", "h3", "h4", "h5", "h6")
# 段6d の表要素。table から tr までは構造だけを持ち、文字はセルと caption に置く。
GROUPS = ("thead", "tbody", "tfoot")
ROW_PARTS = GROUPS + ("tr",)
TABLE_PARTS = ("table",) + GROUPS + ("tr",)
CELLS = ("td", "th")
TABLE_TAGS = TABLE_PARTS + ("caption",) + CELLS
ITEMS = ("dt", "dd")
BODY_TAGS = ("details", "summary", "figure", "figcaption", "dl") + ITEMS
SECTIONS = ("header", "footer", "main", "nav", "article", "section", "aside", "search", "hgroup")
LISTS = ("ul", "ol", "menu")
INLINE = ("small", "big", "sub", "sup", "mark", "time", "abbr", "acronym", "cite", "dfn", "q",
          "kbd", "samp", "var", "tt", "ins", "del", "s", "strike", "u", "b", "i",
          "font", "nobr", "rb", "rtc")
INLINE += ("ruby", "rt", "rp", "bdi", "bdo", "data", "meter", "progress")
FORM_INLINE = ("label", "input", "select", "option", "optgroup", "textarea", "button", "datalist", "output")
MEDIA_VOID = ("embed", "source", "track", "area")
MEDIA = MEDIA_VOID + ("audio", "video", "iframe", "canvas", "svg", "object", "picture", "map")
INLINE += FORM_INLINE + MEDIA
BLOCKS = HEADINGS + ("p", "div", "ul", "ol", "li", "blockquote", "pre") + TABLE_TAGS + BODY_TAGS
BLOCKS += SECTIONS + ("address", "dialog", "menu", "hr", "form", "fieldset", "legend")
HEAD_CONTENT = ("title", "script", "style", "template", "base", "link", "meta", "basefont", "bgsound")
UNSTACKED = HEAD_CONTENT + ("head", "col", "param", "wbr", "frame", "keygen")
TAGS = BLOCKS + INLINE + ("a", "img", "span", "strong", "em", "code")
MAX_SPAN = 1000
MAX_TABLE_DEPTH = 8
MAX_STRETCH_SEPARATORS = 4096   # 段6es: 高さを余らせた表の行へ足す区切りの装飾の、文書全体の上限
SEPARATOR = "│"


# 段6bt: 列要素・列グループの数は表ごとに MAX_COLS まで（超えた分は無視）。
MAX_COLS = 64


TABLE_PART_DISPLAYS = {
    "table-column": "col",
    "table-column-group": "colgroup",
    "table-row-group": "tbody",
    "table-header-group": "thead",
    "table-footer-group": "tfoot",
    "table-row": "tr",
    "table-cell": "td",
    "table-caption": "caption",
}


class Collapse:
    """visibility: collapse の値。偽として扱い（hidden 相当）、行・列だけが区別して詰める（段6bu）。"""

    def __bool__(self):
        return False

    def __repr__(self):
        return "COLLAPSE"


COLLAPSE = Collapse()


class Table:
    def __init__(self, style, css=False):
        self.style = style
        self.css = css
        self.caption = []
        self.rows = []
        self.current_row = None
        self.group = None
        self.group_id = 0
        # 段6bt: 列要素の幅指定（列ごと。指定なしは None）、table-layout・border-collapse・border-spacing。
        self.cols = []
        self.fixed = getattr(style, "tlay", None) == "fixed"
        self.collapse = getattr(style, "bcoll", None) == "collapse"
        self.spacing = getattr(style, "bspace", None)
        # 段6bu: visibility: collapse の列（列の番号）と、キャプションを表の下に置くか。
        self.collapsed = set()
        self.caption_bottom = False
        # 段6bw: <tr height> 属性（px）。次のセルへ引き継ぐ。
        self.row_height = None
        # 段6bx: 列ごとの min-width / max-width（列要素）と、表自身の width / height 系。
        # 表自身の寸法は作成時に写す（flex / grid の子では配置時に枠の幅が中和されるため）。
        self.col_limits = []
        # 段6bz: 列ごとの背景・罫線（paint_spec）。
        self.col_paint = []
        # 段6ce: 表自身の罫線から省く区間（辺, 下限, 上限）、列の hidden の境界、hidden で隠れるセルの辺。
        self.omit = []
        # 段6ch: display: table の要素を持たない暗黙の CSS 表（行・セルだけ）。親要素の枠は表自身の枠ではない。
        self.implicit = False
        self.col_hide = set()
        self.derived = {}
        self.row_borders = []
        self.row_winners = {}
        self.own_widths = (None, None, None)
        self.own_heights = (None, None, None)
        # 段6ek: display: inline-table の表自身の枠。表自身の罫線は行内の箱（包み）が持ち、中身の配置では中和された枠に置き換わるため、
        # 置き換える前の枠を残す（表自身の罫線と列・列グループの罫線の競合解決に使う）。
        self.wrapper_frame = None


class CssTable:
    def __init__(self, parent_depth, container_depth, table, base_boxes_len):
        self.parent_depth = parent_depth
        self.container_depth = container_depth
        self.table = table
        self.base_boxes_len = base_boxes_len
        self.implicit_row = False


StackedCell = namedtuple("StackedCell", "rowspan own_bg overlay")


class Cell:
    def __init__(self, header, span, rowspan, visible, valign=None):
        self.visible = visible
        self.header = header
        self.span = span
        self.rowspan = rowspan
        self.valign = valign
        self.width = None
        # 段6bx: セルの min-width / max-width。
        self.min_width = None
        self.max_width = None
        # 段6dy: セル自身の内在寸法の枠（width / min-width / max-width のキーワード。固定配置・なしは None）。
        self.intrinsic = None
        self.edges = None
        # 段6ee: 長さの min-width / max-width の content-box 換算に使う、box-sizing と
        # border-collapse: collapse かどうか、競合解決後の左右の枠線幅（px。配置時に求める）。
        self.border_box = False
        self.collapse = False
        self.resolved = None
        self.measured = {}
        # 段6dz: fit-content（引数なし）の利用できる幅（字数）。表の列幅を決める間だけ表が設定する（なければ表の幅）。
        self.fit = None
        # 段6bz: セル自身の背景と、罫線のある辺。
        self.own_bg = None
        self.overlay = None
        self.own_sides = {}
        self.hidden = frozenset()
        # 段6ce: 行・行グループ自身の hidden の辺と、行グループの番号（HTML の tr・thead・tbody・tfoot）。
        self.row_lines = self.group_lines = ()
        self.row_hidden = frozenset()
        self.group_hidden = frozenset()
        self.group_id = 0
        self.hide_empty = False
        self.fixed_height = False
        # 段6bw: height 属性（px）。CSS の height があれば CSS を優先して使わない。
        self.attr_height = None
        self.blocks = []


def colspan(value):
    # 非負整数の解釈。0・不正値は 1、巨大な値は MAX_SPAN で打ち切る。
    match = re.match(r"[ \t\n\f\r]*\+?([0-9]+)", value or "")
    digits = match[1].lstrip("0") if match else ""
    if not digits:
        return 1
    return MAX_SPAN if len(digits) > 4 else min(int(digits), MAX_SPAN)


def legacy_width(text):
    # 段6bt: HTML 属性の width（"100" は px、"30%" は割合）。不正な値は None。
    match = re.fullmatch(r"[ \t\n\f\r]*([0-9]+(?:\.[0-9]+)?)(%?)[ \t\n\f\r]*", text or "")
    if not match:
        return None
    return min(16384.0, float(match[1])), bool(match[2])


def paint_spec(background, edges):
    # 段6bz: 列要素の背景と罫線（辺の番号 0 上・1 右・2 下・3 左、幅、種類、色）。どちらもなければ None。
    # 段6ce: 3 つ目は border-style: hidden の辺（collapse の競合解決で、隣の辺も描かない）。
    lines = tuple((side, e.width, e.style, e.color) for side, e in enumerate(edges or ())
                  if e.width and e.style != "none" and e.color != "transparent")
    hidden = frozenset(side for side, e in enumerate(edges or ()) if e.style == "hidden")
    return (background, lines, hidden) if background or lines or hidden else None


def merge_paint(own, group):
    # 段6bz: 列の指定を優先し、背景・罫線のないほうだけを列グループの指定で補う。
    if own is None or group is None:
        return own or group
    return (own[0] or group[0], own[1] or group[1], own[2])


def group_background(paint):
    # 段6ca: 列グループの背景だけを子の列へ及ぼす（罫線はグループ全体を囲む枠として frame_group が描く）。
    return (paint[0], (), frozenset()) if paint and paint[0] else None


def frame_group(table, start, paint):
    # 段6ca: 列グループの罫線は、グループ全体を囲む枠にする。左は最初の列の左、右は最後の列の右、上は最初の行、下は最後の行。
    # 詰めた列（visibility: collapse）は列として数えない。列要素自身の同じ辺の罫線を優先し、セル自身の罫線は paint_columns が優先する。
    # 段6ce: 列グループの hidden の辺も同じ辺に載せる（列要素自身がその辺に罫線・hidden を持つときは列要素が優先）。
    if not paint or not (paint[1] or paint[2]) or not table.collapse:   # 段6eh: separate では罫線を描かない
        return
    columns = [c for c in range(start, len(table.cols)) if c not in table.collapsed]
    if not columns:
        return
    first, last = columns[0], columns[-1]
    for column in columns:
        sides = {0, 2} | ({3} if column == first else set()) | ({1} if column == last else set())
        own = table.col_paint[column]
        taken = ({line[0] for line in own[1]} | set(own[2])) if own else set()
        # 段6eh: 列と列グループの罫線は、太さ・線種（実線、破線、点線の順）で競合を解決し、同順位なら列が勝つ
        # （列の hidden はその辺のすべての罫線に勝つ）。列グループのほうが強い辺は、列の罫線に代えて載せる。
        weight = {"solid": 3, "dashed": 2, "dotted": 1}
        mine = {line[0]: line for line in own[1]} if own else {}
        beaten = {side for side, line in mine.items() if side in sides and side not in (own[2] if own else ())
                  and side not in paint[2]
                  for group in [next((l for l in paint[1] if l[0] == side), None)]
                  if group and (group[1], weight.get(group[2], 0)) > (line[1], weight.get(line[2], 0))}
        extra = tuple(line for line in paint[1] if line[0] in sides and (line[0] not in taken or line[0] in beaten))
        # 列グループの hidden は、列自身の罫線があってもその辺のすべての罫線に勝つ（列の罫線は消す）。
        hidden = frozenset(side for side in paint[2] if side in sides)
        if extra or hidden:
            kept = tuple(line for line in (own[1] if own else ()) if line[0] not in beaten and line[0] not in hidden)
            table.col_paint[column] = (own[0] if own else None, kept + extra,
                                       (own[2] if own else frozenset()) | hidden)


def subtract_ranges(parts, low, high):
    # 段6ce: 区間の並び parts から [low, high) を取り除く。
    out = []
    for a, b in parts:
        if high <= a or low >= b:
            out.append((a, b))
            continue
        if a < low:
            out.append((a, low))
        if high < b:
            out.append((high, b))
    return out


def own_sides(style):
    # 段6bz: セル自身に罫線がある辺（辺の番号 → 幅・線種・色。列の罫線はその辺には及ぼさない）。
    frame = own_frame(style)
    if frame is None or frame.edges is EMPTY_EDGES:
        return {}
    return {side: (e.width, e.style, e.color) for side, e in enumerate(frame.edges) if e.width and e.style != "none"}


def hidden_sides(style):
    # 段6cb: border-style: hidden の辺（border-collapse: collapse の競合解決で、重なる隣の辺も描かない）。
    frame = own_frame(style)
    if frame is None or frame.edges is EMPTY_EDGES:
        return frozenset()
    return frozenset(side for side, e in enumerate(frame.edges) if e.style == "hidden")


def column_hidden(table, column, side):
    # 段6ce・6cf: 列要素・列グループの border-style: hidden の辺。
    paint = table.col_paint[column] if 0 <= column < len(table.col_paint) else None
    return paint is not None and side in paint[2]


def spanned_paint(table, column, span):
    # 段6cb: 縦並びのセルに載せる列要素の指定。跨ぐ列のうち、詰めた列（visibility: collapse）と指定のない列を除く。
    # 1 列だけなら、その列の指定。複数列を跨ぐときは、背景は左から数えて最初に背景のある列、罫線は辺ごとに
    # 左は最初の列の左・右は最後の列の右・上と下は左から数えて最初にその辺の罫線がある列を使う（食い違えば左の列が優先）。
    # 戻り値は (そのセルが属する列（跨ぐ列の最も左の指定のある列）, 指定)。なければ (None, None)。
    if column is None:
        return None, None
    columns = [c for c in range(column, column + span) if c < len(table.col_paint) and c not in table.collapsed]
    paints = [(c, table.col_paint[c]) for c in columns if table.col_paint[c]]
    if not paints:
        return None, None
    if span == 1:
        return paints[0]
    background = next((p[0] for _, p in paints if p[0]), None)
    lines = []
    for side in (0, 1, 2, 3):
        if side == 3:
            pool = [table.col_paint[columns[0]]]
        elif side == 1:
            pool = [table.col_paint[columns[-1]]]
        else:
            pool = [p for _, p in paints]
        line = next((l for p in pool if p for l in p[1] if l[0] == side), None)
        if line:
            lines.append(line)
    return paints[0][0], (background, tuple(lines), frozenset()) if background or lines else None


def add_columns(table, spec, count, collapsed=False, limits=(None, None)):
    # 列要素 1 つ分（span 列）の幅指定を表の列へ追加する。列数は MAX_COLS まで。
    # 段6bz: limits の 3 つ目は列の背景・罫線（paint_spec）。
    room = MAX_COLS - len(table.cols)
    if room > 0:
        start = len(table.cols)
        # 段6eh: border-collapse: separate では列・列グループの罫線を無視する（背景だけを残す）。
        paint = limits[2] if len(limits) > 2 else None
        if not table.collapse:
            paint = group_background(paint)
        table.col_paint.extend([paint] * min(count, room))
        table.cols.extend([spec] * min(count, room))
        # 段6bx: min-width / max-width も列ごとに並べる。
        table.col_limits.extend([limits] * min(count, room))
        if collapsed:
            table.collapsed.update(range(start, len(table.cols)))


def fixed_height(boxes):
    # 段6bv: 表の部品（行グループ・行・セル）の枠のどれかに、確定した height（px・calc() など）があるか。
    return any(frame.heights[0] is not None for frame in boxes)


def own_width(style):
    # 段6bv: その要素自身の width が指定されているか（auto・未指定は偽）。
    return len(style.boxes) > style.container and style.boxes[style.container].widths[0] is not None


def own_frame(style):
    # 段6bx: その要素自身の枠（作成時に追加された枠）。なければ None。
    return style.boxes[-1] if len(style.boxes) > style.container else None


def table_frame(table):
    # 段6ek: 表自身の罫線を持つ枠。通常は表自身の枠、inline-table では行内の箱が持つ枠（置き換え前のもの）。
    frame = own_frame(table.style)
    if table.wrapper_frame is not None and (frame is None or frame.edges is EMPTY_EDGES):
        return table.wrapper_frame
    return frame


def set_own_size(table, style):
    # 段6bx: 表自身の width / height 系を作成時の枠から写す。
    frame = own_frame(style)
    if frame is not None:
        table.own_widths = frame.widths
        table.own_heights = frame.heights


def own_table_width(table):
    # 段6bw: 表自身の width（HTML の <table>・display: table とも）が指定されているか。auto・未指定・% 以外の不明は偽。
    # 段6bx: inline-table・float・絶対配置・flex / grid の子・非ブロック要素の display: table でも同じ。
    return table.own_widths[0] is not None


def frame_height(boxes):
    # 段6bw: 行グループ・行・セルの枠に指定された確定した height のうち最大のもの（なければ 0）。
    return max((frame.heights[0] for frame in boxes if frame.heights[0] is not None), default=0)


def legacy_height(text):
    # 段6bw: HTML 属性の height。px だけ対応し、% と不正な値は None。
    value = legacy_width(text)
    return None if value is None or value[1] else value[0]


def collapse_columns(table, rows, count):
    # 段6bu: visibility: collapse の列を詰める。全部の列が詰まったセルは表示せず、またがるセルは残る列だけにまたがる。
    keep = [column for column in range(count) if column not in table.collapsed]
    index = {column: position for position, column in enumerate(keep)}
    out = []
    for row in rows:
        cells = []
        for cell, column, span in row:
            left = [index[c] for c in range(column, column + span) if c in index]
            if left:
                cells.append((cell, left[0], len(left)))
        if cells or not row:
            out.append(cells)
    view = copy.copy(table)
    view.cols = [spec for column, spec in enumerate(table.cols) if column not in table.collapsed]
    view.col_limits = [limits for column, limits in enumerate(table.col_limits)
                       if column not in table.collapsed]
    view.col_paint = [paint for column, paint in enumerate(table.col_paint) if column not in table.collapsed]
    return out, len(keep), view


def table_grid(ordered, limit):
    # 列ごとに再利用できる最初の行を記録。表示幅を超えたら縦並びに切り替える。
    widest = max((len(cells) for _, _, cells in ordered), default=0)
    rows = []
    count = 0
    previous = None
    for index, (_, group, cells) in enumerate(ordered):
        if group != previous:
            free_at = []
            previous = group
        row = []
        column = 0
        for cell in cells:
            span = min(cell.span, widest)
            # colspan の途中に占有列があれば、その右から連続した空きを探す。
            end = column
            while end < column + span:
                if end >= limit:
                    return None
                if end < len(free_at) and free_at[end] > index:
                    column = end + 1
                end += 1
            row.append((cell, column, span))
            free_at[column:end] = [index + cell.rowspan] * span
            column = end
        count = max(count, column)
        rows.append(row)
    return rows, count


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


def gauge_label(tag, attrs):
    def number(name):
        raw = (attrs.get(name) or "").strip()
        if re.fullmatch(r"-?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", raw):
            value = float(raw)
            if math.isfinite(value):
                return int(value) if value.is_integer() and abs(value) < 1e16 else value
        return None

    value = number("value")
    high = number("max")
    if tag == "progress":
        high = high if high is not None and high > 0 else 1
        if value is None:
            return f"[?/{high}]"
        return f"[{min(high, max(0, value))}/{high}]"
    low = number("min") or 0
    high = max(low, 1 if high is None else high)
    value = min(high, max(low, value or 0))
    return f"[{value} ({low}〜{high})]"


INPUT_TYPES = frozenset("""
    text search email url tel number date datetime-local month week time range color
    checkbox radio submit button reset image file password hidden
""".split())


def form_label(tag, attrs):
    kind = tag
    if tag in ("input", "button"):
        kind = (attrs.get("type") or "").strip().lower()
        if tag == "button":
            if kind not in ("button", "reset", "submit"):
                kind = "submit"
        elif kind not in INPUT_TYPES:
            kind = "text"
        if kind == "hidden":
            return ""
    fields = [kind]
    for key in ("id", "name", "list", "placeholder"):
        if attrs.get(key):
            fields.append(f"{key}={attrs[key]}")
    if kind in ("checkbox", "radio"):
        fields.append("選択中" if "checked" in attrs else "未選択")
    if kind == "password":
        fields.append("非表示")
    elif kind == "image":
        fields.append(attrs.get("alt") or "送信")
    elif tag == "input" and kind != "file" and attrs.get("value"):
        fields.append("value=" + attrs["value"])
    return "[" + " ".join(fields) + "]"


class Selection:
    """単一選択の印は後続の selected を読み終えてから確定する。"""

    def __init__(self, attrs):
        self.multiple = "multiple" in attrs
        self.choice = None

    def mark(self, parts, attrs, disabled):
        selected = "selected" in attrs
        if self.multiple:
            if selected:
                self.select(parts, len(parts) - 1)
        elif selected or (self.choice is None and not disabled):
            self.choice = (parts, len(parts) - 1)

    @staticmethod
    def select(parts, index):
        parts[index] = ("[選択中]", *parts[index][1:])


NAMED_COLORS = {
    "black": "#000000", "silver": "#c0c0c0", "gray": "#808080", "white": "#ffffff",
    "maroon": "#800000", "red": "#ff0000", "purple": "#800080", "fuchsia": "#ff00ff",
    "green": "#008000", "lime": "#00ff00", "olive": "#808000", "yellow": "#ffff00",
    "navy": "#000080", "blue": "#0000ff", "teal": "#008080", "aqua": "#00ffff",
    "orange": "#ffa500",
}


def unclosed_variables(source):
    # 閉じ忘れた attr(・var( や数式は宣言・規則の区切りを覆い隠さない。
    stack = []
    if VAR_OPEN.search(source) or MATH_OPEN.search(source) or ATTR_OPEN.search(source):
        for token in VALUE_TOKEN.finditer(source):
            if token[0] == "(" or token[0].lower() == "var(":
                stack.append(token)
            elif token[0] == ")" and stack:
                stack.pop()
    openings = {match.end() - 1 for match in MATH_OPEN.finditer(source)} if stack else set()
    if stack:
        openings.update(match.end() - 1 for match in ATTR_OPEN.finditer(source))
    broken = set()
    for token in stack:
        if token[0] != "(" or token.start() in openings or broken:
            broken.add(token.end() - 1)
    return broken


def unclosed_blocks(source):
    openings = []
    for token in re.finditer(r"""\\.|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|[{}]""", source, re.S):
        if token[0] == "{":
            openings.append(token.start())
        elif token[0] == "}" and openings:
            openings.pop()
    return set(openings)


def css_parts(source, *, stylesheet=False):
    broken = unclosed_variables(source)
    discard = False
    unclosed = unclosed_blocks(source) if stylesheet and "@" in source else set()
    # 引用符・関数・入れ子の内部の区切りを、別の規則や宣言として扱わない。
    start = 0
    ends = []
    quote = None
    escaped = False
    declaration = 0
    for i, char in enumerate(source):
        if escaped:
            escaped = False
        elif char == "\\":
            escaped = True
        elif quote:
            if char == quote:
                quote = None
        elif char in "'\"":
            # content の閉じ忘れで後続の宣言や規則まで文字列にしない。
            if not (CONTENT_START.match(source, declaration) and not CONTENT_TOKEN.match(source, i)):
                quote = char
        elif char in "([{" and i not in broken:
            if stylesheet and char == "{":
                # 条件や論理疑似クラスの閉じ忘れを規則の境界で回復する。
                if ends and ends[0] != "}" and SUPPORTS_RULE.match(source[start:i].lstrip()):
                    ends.clear()
                while ends and ends[-1] == ")":
                    ends.pop()
                if i in unclosed and not ends and (MEDIA_RULE.match(source[start:i].lstrip())
                        or SUPPORTS_RULE.match(source[start:i].lstrip())
                        or CONTAINER_RULE.match(source[start:i].lstrip())
                        or LAYER_RULE.match(source[start:i].lstrip())):
                    # 最初の子規則を無効な前置部と一緒に捨て、次の規則から復帰。
                    discard = True
                    start = i + 1
                    continue
            if not ends and char == "{":
                opening = i
            if char == "{":
                declaration = i + 1
            ends.append({"(": ")", "[": "]", "{": "}"}[char])
        elif ends:
            if char == ";":
                declaration = i + 1
            if char == ends[-1]:
                ends.pop()
                if not ends and char == "}":
                    if not discard:
                        yield source[start:opening].lstrip(), source[opening + 1:i]
                    discard = False
                    start = i + 1
        elif char == ";":
            yield source[start:i].strip(), None
            start = declaration = i + 1
    if not ends and not quote:
        yield source[start:].strip(), None


DISPLAY = set("""
none contents block inline run-in flow flow-root table flex grid ruby list-item
inline-block inline-table inline-flex inline-grid table-row-group table-header-group
table-footer-group table-row table-cell table-column-group table-column table-caption
ruby-base ruby-text ruby-base-container ruby-text-container
""".split())
# 外側・内側の二語指定（inline flex など）と list-item の組み合わせ。
DISPLAY_OUTSIDE = {"block", "inline", "run-in"}
DISPLAY_INSIDE = {"flow", "flow-root", "table", "flex", "grid", "ruby"}


def valid_display(value):
    if value in DISPLAY:
        return True
    words = value.split()
    if len(words) not in (2, 3) or len(set(words)) != len(words):
        return False
    parts = set(words)
    if "list-item" in parts:
        parts.remove("list-item")
        if not parts <= DISPLAY_OUTSIDE | {"flow", "flow-root"}:
            return False
    return (parts <= DISPLAY_OUTSIDE | DISPLAY_INSIDE
            and len(parts & DISPLAY_OUTSIDE) <= 1 and len(parts & DISPLAY_INSIDE) <= 1)


Rule = namedtuple("Rule", "style identifiers")
Style = namedtuple("Style", "color size background displayed visible reduced script weight italic align decoration leading family boxes inline lang "
                   "indent letter word transform opacity ink paper container definite enlarged flexc valign table_role "
                   "tlay bcoll bspace cwid cside ecells disp cmin cmax bsizing obg cpaint space owrap wbreak tover ltype lpos row_paint cell_paper "
                   "obg_ink obg_alpha scheme",
                   defaults=(None, None, 0, 0, "none", 1, "#000000", "#ffffff", 0, None, False, False, None, None,
                             None, None, None, None, None, None, None, None, None, "content-box", None, None,
                             None, None, None, None, None, None, None, False, None, 1, "normal"))
DEFAULT_STYLE = Style("#000000", None, None, True, True, False, 0, None, None, "left", None, None, None, (), None)


SIDES = ("top", "right", "bottom", "left")
BOX_PROPERTY = re.compile(r"(margin|padding|border)(?:-(top|right|bottom|left))?(?:-(width|style|color))?")
RGB_COMPONENT = re.compile(r"([+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?)(%?)")
HUE_COMPONENT = re.compile(r"([+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?)(deg|grad|rad|turn)?", re.I)


def color_parts(color):
    if isinstance(color, tuple):
        return color
    return color, 1.0


def parse_rgb_component(token, max_value):
    match = RGB_COMPONENT.fullmatch(token)
    if not match:
        return None
    raw = float(match[1])
    if not math.isfinite(raw):
        return None
    percent = bool(match[2])
    value = raw * max_value / 100 if percent else raw
    return max(0.0, min(float(max_value), value)), percent


def parse_hue_component(token):
    match = HUE_COMPONENT.fullmatch(token)
    if not match:
        return None
    raw = float(match[1])
    if not math.isfinite(raw):
        return None
    unit = (match[2] or "deg").lower()
    if unit == "deg":
        degrees = raw
    elif unit == "grad":
        degrees = raw * 0.9
    elif unit == "rad":
        degrees = math.degrees(raw)
    else:
        degrees = raw * 360.0
    if not math.isfinite(degrees):
        return None
    hue = degrees % 360.0
    return 0.0 if hue >= 360.0 else hue


def _round_byte(scaled):
    # 段6hx: 0〜255 の値を 8 ビット整数にする唯一の箇所。CSS Color 4 §5.1・§16.2 に従い .5 は +∞ 方向へ丸める
    # （Python の round() は偶数丸め）。行列や補間の誤差（約 1e-13）で .5 の境界が割れないよう、先に 9 桁へ揃える。
    return max(0, min(255, math.floor(round(scaled, 9) + 0.5)))


def _srgb_float_to_byte(val):
    return _round_byte(max(0.0, min(1.0, val)) * 255)


def _hsl_to_srgb_float(hue, sat, light):
    # CSS Color Module Level 4 §7.1 の HSL -> sRGB 変換算法。
    s = sat / 100.0
    l = light / 100.0
    a = s * min(l, 1.0 - l)

    def channel(n):
        k = (n + hue / 30.0) % 12.0
        return l - a * max(-1.0, min(k - 3.0, 9.0 - k, 1.0))

    return channel(0), channel(8), channel(4)


def hsl_to_rgb(hue, sat, light):
    return tuple(_srgb_float_to_byte(v) for v in _hsl_to_srgb_float(hue, sat, light))


def _hwb_to_srgb_float(hue, white, black):
    # CSS Color Module Level 4 §8.1 の HWB -> sRGB 変換算法。白み・黒みは 0〜1 の割合で、負値や 1 超は変換前に切り詰めず
    # 式どおりに計算する。
    if white + black >= 1.0:
        gray = white / (white + black)
        return gray, gray, gray

    def channel(n):
        k = (n + hue / 30.0) % 12.0
        return 0.5 - 0.5 * max(-1.0, min(k - 3.0, 9.0 - k, 1.0))

    scale = 1.0 - white - black
    return tuple(channel(n) * scale + white for n in (0, 8, 4))


def hwb_to_rgb(hue, white, black):
    return tuple(_srgb_float_to_byte(v) for v in _hwb_to_srgb_float(hue, white, black))


LAB_D50 = (0.3457 / 0.3585, 1.0, (1.0 - 0.3457 - 0.3585) / 0.3585)
LAB_KAPPA = 24389 / 27
LAB_EPSILON = 216 / 24389
LAB_CBRT_EPSILON = 6 / 29


def _linear_srgb_to_srgb_float(lr, lg, lb, saturate=True):
    # 線形 sRGB -> sRGB 伝達関数（CSS Color 4 §10.2 / §19、符号を保つ拡張定義）。
    out = []
    for val in (lr, lg, lb):
        mag = abs(val)
        if saturate and mag > 1e100:
            srgb = math.copysign(1.0, val)
        elif mag > 0.0031308:
            srgb = math.copysign(1.055 * (mag ** (1.0 / 2.4)) - 0.055, val)
        else:
            srgb = 12.92 * val
        out.append(srgb)
    return tuple(out)


def _linear_srgb_to_rgb(lr, lg, lb):
    # 線形 sRGB -> sRGB 伝達関数（CSS Color 4 §10.2 / §19）。
    # 拡張定義では負値も符号を保って負側へ写すが、最終 RGB 成分を 0〜1 に切り詰めて 0〜255 に丸める方針では
    # 0 以下は 0.0、1 以上は 1.0 と一致し、極端な有限値でのべき乗オーバーフローも防げる。
    out = []
    for val in (lr, lg, lb):
        if val <= 0.0:
            srgb = 0.0
        elif val >= 1.0:
            srgb = 1.0
        elif val > 0.0031308:
            srgb = 1.055 * (val ** (1.0 / 2.4)) - 0.055
        else:
            srgb = 12.92 * val
        out.append(_srgb_float_to_byte(srgb))
    return tuple(out)


_P3_TO_SRGB_ROWS = (
    (1.2249401762805598, -0.22494017628055996, 0.0),
    (-0.04205695470968816, 1.0420569547096881, 0.0),
    (-0.019637554590334432, -0.07863604555063188, 1.0982736001409764),
)

# 段6fj: 線形 a98-rgb -> 線形 sRGB。CSS Color 4 §19 の線形 a98-rgb -> XYZ (D65) の行列と、XYZ (D65) -> 線形 sRGB の
# 有理数行列の積（有理数で厳密に計算して最近接の float にしたもの）。a98-rgb と sRGB は青の原色が同じため、
# 赤・緑の行は青成分に依存しない（積に残る 1e-16 台の誤差は 0 とした）。
_A98_TO_SRGB_ROWS = (
    (1.3983557439607777, -0.39835574396077844, 0.0),
    (0.0, 1.0, 0.0),
    (0.0, -0.04292898929447321, 1.042928989294473),
)
_A98_GAMMA = 563 / 256


def _srgb_to_linear(c):
    mag = abs(c)
    mag = mag / 12.92 if mag <= 0.04045 else ((mag + 0.055) / 1.055) ** 2.4
    return math.copysign(mag, c)


def _a98_to_linear(c):
    return math.copysign(abs(c) ** _A98_GAMMA, c)


# CSS Color 4 conversions.js の XYZ_to_lin_sRGB × D50_to_D65（Bradford）× lin_ProPhoto_to_XYZ。
_PROPHOTO_TO_SRGB_ROWS = (
    (2.0343808495169955, -0.7276357899341349, -0.30674505958286163),
    (-0.2288257316330504, 1.231742541190105, -0.002916809557054527),
    (-0.008558828783917418, -0.15326670213803723, 1.1618255309219545),
)
_PROPHOTO_GAMMA = 1.8


def _prophoto_to_linear(c):
    if abs(c) <= 16 / 512:
        return c / 16
    return math.copysign(abs(c) ** _PROPHOTO_GAMMA, c)


def _linear_to_prophoto(c):
    mag = abs(c)
    if mag >= 1 / 512:
        return math.copysign(mag ** (1 / _PROPHOTO_GAMMA), c)
    return 16.0 * c


# 段6fl: 線形 rec2020 -> 線形 sRGB。CSS Color 4 §19 の線形 rec2020 -> XYZ (D65) の有理数行列と、XYZ (D65) -> 線形 sRGB の
# 有理数行列の積（有理数で厳密に計算して最近接の float にしたもの）。仕様の rec2020 -> XYZ 行列は BT.2020 の原色と
# D65 白色点から導出した行列と有理数として完全に一致する。
_REC2020_TO_SRGB_ROWS = (
    (1.6604910021084345, -0.5876411387885495, -0.07284986331988488),
    (-0.12455047452159074, 1.1328998971259603, -0.008349422604369477),
    (-0.018150763354905303, -0.10057889800800739, 1.1187296613629127),
)
_REC2020_EXPONENT = 2.4


def _rec2020_to_linear(c):
    # ITU-R BT.1886 ガンマ 2.4 伝達関数の逆変換（CSS Color 4 §10.8 / §19 lin_2020）。
    return math.copysign(abs(c) ** _REC2020_EXPONENT, c)


def _linear_to_rec2020(c):
    # ITU-R BT.1886 ガンマ 2.4 伝達関数の順変換（CSS Color 4 §10.8 / §19 gam_2020）。
    return math.copysign(abs(c) ** (1 / _REC2020_EXPONENT), c)


# 段6fm: XYZ (D65) -> 線形 sRGB（CSS Color 4 §19 の有理数行列。段6fc〜6fk の lab()/lch()/oklab()/oklch() と同じ行列）。
# color(xyz …) の成分は線形なので伝達関数の逆変換は無く、恒等と指数 1 で共通の変換経路（極端値の比率保存を含む）を使う。
_XYZ65_TO_SRGB_ROWS = (
    (12831 / 3959, -329 / 214, -1974 / 3959),
    (-851781 / 878810, 1648619 / 878810, 36519 / 878810),
    (705 / 12673, -2585 / 12673, 705 / 667),
)

# 段6fn: XYZ (D50) -> 線形 sRGB（CSS Color 4 §19 の Bradford 色順応 D50 -> D65 行列と XYZ (D65) -> 線形 sRGB の
# 有理数行列の積を有理数で厳密に計算して最近接の float にしたもの。段6fc の lab_to_rgb の LAB_D50・Bradford と同じ導出）。
_XYZ50_TO_SRGB_ROWS = (
    (3.1341358529001178, -1.617385998018042, -0.49066221791109754),
    (-0.9787954765557777, 1.9162543773959884, 0.03344287339036693),
    (0.07195539255794735, -0.22897675981518203, 1.4053860351131182),
)


def _xyz_identity(c):
    return c


def _predefined_rgb_to_srgb_float(comps, rows, to_linear, exponent, saturate=True):
    linear = []
    saturated = []
    for row in rows:
        used = [c for c, k in zip(comps, row) if k != 0.0]
        peak = max(abs(c) for c in used)
        if saturate and peak > 1e100:
            lin = [math.copysign((abs(c) / peak) ** exponent, c) if k != 0.0 else 0.0 for c, k in zip(comps, row)]
            saturated.append(sum(k * v for k, v in zip(row, lin)) > 0.0)
            linear.append(None)
        else:
            lin = [to_linear(c) if k != 0.0 else 0.0 for c, k in zip(comps, row)]
            saturated.append(None)
            linear.append(sum(k * v for k, v in zip(row, lin)))
    exact = _linear_srgb_to_srgb_float(*(v if v is not None else 0.0 for v in linear), saturate=saturate)
    return tuple(
        (1.0 if sat else 0.0) if sat is not None else value
        for sat, value in zip(saturated, exact)
    )


def _predefined_rgb_to_rgb(comps, rows, to_linear, exponent):
    # 線形化した成分に線形 -> 線形 sRGB の行列 rows を掛けてから既存のガンマ補正へ渡す。XYZ を経由すると、極端な値で
    # 大きな項どうしの桁落ちが符号を壊すため、積を先に取った行列を使う。sRGB ガマット外は最終 RGB 成分を 0〜1 に
    # 切り詰める（厳密なガマットマッピングは対象外）。
    return tuple(_srgb_float_to_byte(v) for v in _predefined_rgb_to_srgb_float(comps, rows, to_linear, exponent))


def _display_p3_to_rgb(pr, pg, pb):
    # CSS Color 4 §10.2・§10.3 の display-p3: sRGB と同じ伝達関数の逆変換で線形 Display P3 にし、
    # 線形 Display P3 -> XYZ (D65) -> 線形 sRGB（§19 conversions.js の行列の積）で線形 sRGB へ。
    return _predefined_rgb_to_rgb((pr, pg, pb), _P3_TO_SRGB_ROWS, _srgb_to_linear, 2.4)


def _a98_rgb_to_rgb(ar, ag, ab):
    # CSS Color 4 §10.4 の a98-rgb: 成分をガンマ 563/256 の逆変換（符号は保つ）で線形 a98-rgb にし、
    # 線形 a98-rgb -> XYZ (D65) -> 線形 sRGB（§19 の行列の積）で線形 sRGB へ。
    return _predefined_rgb_to_rgb((ar, ag, ab), _A98_TO_SRGB_ROWS, _a98_to_linear, _A98_GAMMA)


_SRGB_TO_XYZ65_ROWS = (
    (506752 / 1228815, 87881 / 245763, 12673 / 70218),
    (87098 / 409605, 175762 / 245763, 12673 / 175545),
    (7918 / 409605, 87881 / 737289, 1001167 / 1053270),
)


# CSS Color 4 §19 (conversions.js) の XYZ_to_lin_P3。
_XYZ65_TO_P3_ROWS = (
    (446124 / 178915, -333277 / 357830, -72051 / 178915),
    (-14852 / 17905, 63121 / 35810, 423 / 17905),
    (11844 / 330415, -50337 / 660830, 316169 / 330415),
)


# CSS Color 4 conversions.js の XYZ_to_lin_a98rgb。
_XYZ65_TO_A98_ROWS = (
    (1829569 / 896150, -506331 / 896150, -308931 / 896150),
    (-851781 / 878810, 1648619 / 878810, 36519 / 878810),
    (16779 / 1248040, -147721 / 1248040, 1266979 / 1248040),
)


# CSS Color 4 conversions.js の XYZ_to_lin_ProPhoto（入力は CIE XYZ D50）。
_XYZ50_TO_PROPHOTO_ROWS = (
    (1.34578688164715830, -0.25557208737979464, -0.05110186497554526),
    (-0.54463070512490190, 1.50824774284514680, 0.02052744743642139),
    (0.0, 0.0, 1.21196754563894520),
)


# CSS Color 4 §19 (conversions.js) の XYZ_to_lin_2020（BT.2020 原色と D65 白色点から導出した有理数行列）。
_XYZ65_TO_REC2020_ROWS = (
    (30757411 / 17917100, -6372589 / 17917100, -4539589 / 17917100),
    (-19765991 / 29648200, 47925759 / 29648200, 467509 / 29648200),
    (792561 / 44930125, -1921689 / 44930125, 42328811 / 44930125),
)


def _linear_srgb_to_xyz65(lr, lg, lb):
    return tuple(r0 * lr + r1 * lg + r2 * lb for r0, r1, r2 in _SRGB_TO_XYZ65_ROWS)


def _xyz50_to_xyz65(x50, y50, z50):
    x65 = 0.955473421488075 * x50 - 0.02309845494876471 * y50 + 0.06325924320057072 * z50
    y65 = -0.0283697093338637 * x50 + 1.0099953980813041 * y50 + 0.021041441191917323 * z50
    z65 = 0.012314014864481998 * x50 - 0.020507649298898964 * y50 + 1.330365926242124 * z50
    return x65, y65, z65


def _xyz65_to_xyz50(x65, y65, z65):
    x50 = 1.0479297925449969 * x65 + 0.022946870601609652 * y65 - 0.05019226628920524 * z65
    y50 = 0.02962780877005599 * x65 + 0.9904344267538799 * y65 - 0.017073799063418826 * z65
    z50 = -0.009243040646204504 * x65 + 0.015055191490298152 * y65 + 0.7518742814281371 * z65
    return x50, y50, z50


def _xyz65_to_lab(x65, y65, z65):
    # CSS Color Module Level 4 §19 (conversions.js) の D65_to_D50（Bradford）と XYZ_to_Lab。
    def f(v):
        return _cbrt(v) if v > LAB_EPSILON else (LAB_KAPPA * v + 16.0) / 116.0

    fx, fy, fz = (f(v / white) for v, white in zip(_xyz65_to_xyz50(x65, y65, z65), LAB_D50))
    return 116.0 * fy - 16.0, 500.0 * (fx - fy), 200.0 * (fy - fz)


def _cbrt(val):
    if hasattr(math, "cbrt"):
        return math.cbrt(val)
    return math.copysign(abs(val) ** (1.0 / 3.0), val)


def _xyz65_to_oklab(x65, y65, z65):
    # CSS Color Module Level 4 §19 (conversions.js) の XYZ_to_OKLab。
    l_c = 0.8190224379967030 * x65 + 0.3619062600528904 * y65 - 0.1288737815209879 * z65
    m_c = 0.0329836539323885 * x65 + 0.9292868615863434 * y65 + 0.0361446663506424 * z65
    s_c = 0.0481771893596242 * x65 + 0.2642395317527308 * y65 + 0.6335478284694307 * z65
    l_nl, m_nl, s_nl = _cbrt(l_c), _cbrt(m_c), _cbrt(s_c)
    return (
        0.2104542683093140 * l_nl + 0.7936177747023054 * m_nl - 0.0040720430116193 * s_nl,
        1.9779985324311684 * l_nl - 2.4285922420485799 * m_nl + 0.4505937096174110 * s_nl,
        0.0259040424655478 * l_nl + 0.7827717124575296 * m_nl - 0.8086757549230774 * s_nl,
    )


def _xyz65_to_srgb_float(x65, y65, z65):
    lr = (12831 / 3959) * x65 + (-329 / 214) * y65 + (-1974 / 3959) * z65
    lg = (-851781 / 878810) * x65 + (1648619 / 878810) * y65 + (36519 / 878810) * z65
    lb = (705 / 12673) * x65 + (-2585 / 12673) * y65 + (705 / 667) * z65
    return _linear_srgb_to_srgb_float(lr, lg, lb)


def _xyz65_to_rgb(x65, y65, z65):
    # XYZ (D65) -> 線形 sRGB（CSS Color 4 §19 の有理数行列）-> ガンマ補正。sRGB ガマット外は最終 RGB 成分を 0〜1 に切り詰める。
    lr = (12831 / 3959) * x65 + (-329 / 214) * y65 + (-1974 / 3959) * z65
    lg = (-851781 / 878810) * x65 + (1648619 / 878810) * y65 + (36519 / 878810) * z65
    lb = (705 / 12673) * x65 + (-2585 / 12673) * y65 + (705 / 667) * z65
    return _linear_srgb_to_rgb(lr, lg, lb)


def _lab_to_xyz50(lightness, a_axis, b_axis, clamp_l=True, *, white=LAB_D50):
    l_clamped = max(0.0, min(100.0, lightness)) if clamp_l else lightness
    lightness116 = l_clamped / 116.0
    a500 = a_axis / 500.0
    b200 = b_axis / 200.0
    f1 = lightness116 + 16.0 / 116.0
    f0 = f1 + a500
    f2 = f1 - b200

    x_r = min(f0, 1e90) ** 3 if f0 > LAB_CBRT_EPSILON else (lightness116 + a500) * (116.0 / LAB_KAPPA)
    y_r = (min(l_clamped + 16.0, 1e92) / 116.0) ** 3 if l_clamped > LAB_KAPPA * LAB_EPSILON else l_clamped / LAB_KAPPA
    z_r = min(f2, 1e90) ** 3 if f2 > LAB_CBRT_EPSILON else (lightness116 - b200) * (116.0 / LAB_KAPPA)

    return x_r * white[0], y_r * white[1], z_r * white[2]


def _lab_to_xyz65(lightness, a_axis, b_axis, clamp_l=True):
    return _xyz50_to_xyz65(*_lab_to_xyz50(lightness, a_axis, b_axis, clamp_l=clamp_l))


def _lab_to_srgb_float(lightness, a_axis, b_axis, clamp_l=True):
    return _xyz65_to_srgb_float(*_lab_to_xyz65(lightness, a_axis, b_axis, clamp_l=clamp_l))


def lab_to_rgb(lightness, a_axis, b_axis):
    # CSS Color Module Level 4 §9.3・§19 (conversions.js) の CIE Lab (D50) -> XYZ (D50) ->
    # XYZ (D65, Bradford 色順応) -> 線形 sRGB -> ガンマ補正。sRGB ガマット外は最終 RGB 成分を 0〜1 に切り詰める。
    return tuple(_srgb_float_to_byte(v) for v in _lab_to_srgb_float(lightness, a_axis, b_axis))


def _oklab_to_srgb_float(lightness, a_axis, b_axis, clamp_l=True):
    return _xyz65_to_srgb_float(*_oklab_to_xyz65(lightness, a_axis, b_axis, clamp_l=clamp_l))


def _oklab_to_xyz65(lightness, a_axis, b_axis, clamp_l=True):
    l_val = max(0.0, min(1.0, lightness)) if clamp_l else lightness
    peak = max(abs(a_axis), abs(b_axis)) if clamp_l else max(abs(l_val), abs(a_axis), abs(b_axis))
    if peak > 1e90:
        scale = 1e90 / peak
        if not clamp_l:
            l_val *= scale
        a_axis *= scale
        b_axis *= scale

    l_nl = l_val + 0.3963377773761749 * a_axis + 0.2158037573099136 * b_axis
    m_nl = l_val - 0.1055613458156586 * a_axis - 0.0638541728258133 * b_axis
    s_nl = l_val - 0.0894841775298119 * a_axis - 1.2914855480194092 * b_axis

    l_c = l_nl ** 3
    m_c = m_nl ** 3
    s_c = s_nl ** 3

    x65 = 1.2268798758459243 * l_c - 0.5578149944602171 * m_c + 0.2813910456659647 * s_c
    y65 = -0.0405757452148008 * l_c + 1.1122868032803170 * m_c - 0.0717110580655164 * s_c
    z65 = -0.0763729366746601 * l_c - 0.4214933324022432 * m_c + 1.5869240198367816 * s_c

    return x65, y65, z65


def oklab_to_rgb(lightness, a_axis, b_axis):
    # CSS Color Module Level 4 §9.2・§19 (conversions.js) の Oklab -> LMS (立方) ->
    # XYZ (D65) -> 線形 sRGB -> ガンマ補正。sRGB ガマット外は最終 RGB 成分を 0〜1 に切り詰める。
    return tuple(_srgb_float_to_byte(v) for v in _oklab_to_srgb_float(lightness, a_axis, b_axis))


# 段6if。文書上限とは独立に、復号・タグ検査に使う作業量を制限する。
ICC_URL_LIMIT = 32768
_URL_TRIM = "".join(map(chr, range(0x21)))
ICC_BYTE_LIMIT = 24576
ICC_RULE_LIMIT = 16
ICC_TAG_LIMIT = 128


def _icc_curve(tag):
    # ICC curveType / parametricCurveType。順変換と（単調で逆が一意な場合の）逆変換を返す。
    # 共有タグの表は展開せず、必要な点だけ読む。
    if len(tag) < 12 or any(tag[4:8]):
        raise ValueError
    if tag[:4] == b"curv":
        count, = struct.unpack_from(">I", tag, 8)
        if len(tag) != 12 + count * 2:
            raise ValueError
        if not count:
            return (lambda x: x), (lambda y: y)
        if count == 1:
            gamma = struct.unpack_from(">H", tag, 12)[0] / 256
            if not gamma:
                raise ValueError
            inv_gamma = 1.0 / gamma
            return (lambda x: x ** gamma), (lambda y: y ** inv_gamma)

        def sample(x):
            pos = x * (count - 1)
            i = min(int(pos), count - 2)
            a, b = struct.unpack_from(">HH", tag, 12 + 2 * i)
            return (a + (pos - i) * (b - a)) / 65535

        # 逆変換は非減少かつ定数でない表（v[0] < v[-1]）のみ受理する。
        prev = struct.unpack_from(">H", tag, 12)[0]
        first = prev
        monotonic = True
        for i in range(1, count):
            cur = struct.unpack_from(">H", tag, 12 + 2 * i)[0]
            if cur < prev:
                monotonic = False
                break
            prev = cur
        if not monotonic or prev <= first:
            return sample, None
        last = prev

        def inv_sample(y):
            scaled = y * 65535.0
            if scaled <= first:
                return 0.0
            if scaled >= last:
                return 1.0
            lo, hi = 0, count - 1
            while lo + 1 < hi:
                mid = (lo + hi) // 2
                if struct.unpack_from(">H", tag, 12 + 2 * mid)[0] < scaled:
                    lo = mid
                else:
                    hi = mid
            a, b = struct.unpack_from(">HH", tag, 12 + 2 * lo)
            return (lo + (scaled - a) / (b - a)) / (count - 1)

        return sample, inv_sample
    if tag[:4] != b"para":
        raise ValueError
    kind, reserved = struct.unpack_from(">HH", tag, 8)
    if reserved or kind > 4:
        raise ValueError
    n = (1, 3, 4, 5, 7)[kind]
    params = [v / 65536 for v in struct.unpack(">" + "i" * n, tag[12:])]
    gamma, a, b, c, d, e, f = params + [0] * (7 - n)
    if gamma <= 0 or (kind and a <= 0):
        raise ValueError
    inv_gamma = 1.0 / gamma
    if kind == 0:
        return (lambda x: x ** gamma), (lambda y: y ** inv_gamma)
    if kind <= 2:
        fwd = lambda x: math.pow(max(0, a * x + b), gamma) + c
        if a + b <= 0:
            return fwd, None
        floor_x = max(0.0, -b / a)

        def inv_pow(y):
            if y <= c:
                return min(1.0, floor_x)
            return max(0.0, min(1.0, (math.pow(y - c, inv_gamma) - b) / a))

        return fwd, inv_pow

    def piecewise(x):
        return math.pow(a * x + b, gamma) + e if x >= d else c * x + f

    if d <= 0:
        if b < 0:
            return piecewise, None
        inv_pw = lambda y: max(0.0, min(1.0, (math.pow(max(0.0, y - e), inv_gamma) - b) / a))
        return piecewise, inv_pw
    if d > 1:
        if c <= 0:
            return piecewise, None
        inv_pw = lambda y: max(0.0, min(1.0, (y - f) / c))
        return piecewise, inv_pw
    if c < 0 or a * d + b < 0:
        return piecewise, None
    y_lin = c * d + f
    y_pow = math.pow(a * d + b, gamma) + e
    if y_lin > y_pow + 0.0001 or piecewise(0.0) >= piecewise(1.0):
        return piecewise, None

    def inv_piecewise(y):
        if y >= y_pow:
            return max(d, min(1.0, (math.pow(max(0.0, y - e), inv_gamma) - b) / a))
        if c > 0 and y <= y_lin:
            return max(0.0, min(d, (y - f) / c))
        return d

    return piecewise, inv_piecewise


_ICC_ALLOWED_CLASSES = (b"scnr", b"mntr", b"prtr", b"spac")


class _InvalidICC(ValueError):
    """未ロード・復号失敗・構造破損・CSS が許可しないクラス・不正なデータ色空間・PCS。未対応機能・上限超過とは区別する。"""


def _icc_tags(data):
    if len(data) > ICC_BYTE_LIMIT:
        raise ValueError
    if len(data) < 132 or struct.unpack_from(">I", data)[0] != len(data) or data[36:40] != b"acsp":
        raise _InvalidICC
    count, = struct.unpack_from(">I", data, 128)
    if count > ICC_TAG_LIMIT:
        raise ValueError
    end = 132 + 12 * count
    if end > len(data):
        raise _InvalidICC
    tags = {}
    spans = set()
    for name, start, size in struct.iter_unpack(">4sII", data[132:end]):
        if (name in tags or start < end or start % 4 or size < 8 or start + size > len(data)):
            raise _InvalidICC
        spans.add((start, start + size))
        tags[name] = memoryview(data)[start:start + size]
    # 完全に同じ範囲の共有だけを認める。
    for start, stop in sorted(spans):
        if start < end:
            raise _InvalidICC
        end = stop
    # 段6jz: CSS Color 5 が有効とするのは許可4クラスだけ。禁止3クラスも未知の
    # クラス署名も無効色にする。
    if data[12:16] not in _ICC_ALLOWED_CLASSES:
        raise _InvalidICC
    # 段6kb: 許可4クラスのデータ色空間署名が ICC.1/ICC.2 上で不正なら無効色にする。
    if not _icc_valid_data_space(data):
        raise _InvalidICC
    # 段6kc: 許可4クラスの PCS 署名が ICC.1/ICC.2 上で不正なら無効色にする。
    if not _icc_valid_pcs(data):
        raise _InvalidICC
    return tags


def _icc_table(tag, inputs, outputs):
    # 段6ij・6im: ICC.1 の lut8Type（mft1）・lut16Type（mft2）。入力表 → 格子の多重線形補間
    # → 出力表の順に適用する。表は展開せず必要な点だけ読む。戻り値は (幅が16ビットか, 行列, 適用関数)。
    if len(tag) < 48 or tag[:4] not in (b"mft1", b"mft2") or any(tag[4:8]):
        raise ValueError
    wide = tag[:4] == b"mft2"
    grid, padding = tag[10:12]
    if tag[8] != inputs or tag[9] != outputs or grid < 2 or padding:
        raise ValueError
    matrix = struct.unpack_from(">9i", tag, 12)
    if wide:
        if len(tag) < 52:
            raise ValueError
        entries, out_entries = struct.unpack_from(">HH", tag, 48)
        if not (2 <= entries <= 4096 and 2 <= out_entries <= 4096):
            raise ValueError
        offset, size, full, code = 52, 2, 65535, ">H"
    else:
        entries = out_entries = 256
        offset, size, full, code = 48, 1, 255, ">B"
    clut = offset + inputs * entries * size
    out_table = clut + grid ** inputs * outputs * size
    if len(tag) != out_table + outputs * out_entries * size:
        raise ValueError

    def at(start):
        return struct.unpack_from(code, tag, start)[0] / full

    def sample(start, count, x):
        pos = x * (count - 1)
        i = min(int(pos), count - 2)
        low = at(start + i * size)
        return low + (pos - i) * (at(start + (i + 1) * size) - low)

    def apply(values):
        corners = [(0, 1.0)]  # (格子点の番号, 重み)
        for channel, x in enumerate(values):
            y = sample(offset + channel * entries * size, entries, min(1.0, max(0.0, x)))
            pos = y * (grid - 1)
            i = min(int(pos), grid - 2)
            # 最初の入力チャンネルが最も遅く変化する。
            stride = grid ** (inputs - 1 - channel)
            corners = [(node + (i + step) * stride, weight * part) for node, weight in corners
                       for step, part in ((0, 1.0 - (pos - i)), (1, pos - i))]
        result = []
        for channel in range(outputs):
            y = sum(weight * at(clut + (node * outputs + channel) * size) for node, weight in corners)
            result.append(sample(out_table + channel * out_entries * size, out_entries, min(1.0, y)))
        return result

    return wide, matrix, apply


_ICC_IDENTITY = (65536, 0, 0, 0, 65536, 0, 0, 0, 65536)

# LUT 型で受理する装置色空間の署名と成分数。MCHn は含めない。
# 段6iw: ICC.1:2022 表19 の nCLR（2CLR〜9CLR・ACLR〜FCLR）は先頭の16進1桁が成分数。
# 13色以上は順方向の格子が ICC_BYTE_LIMIT に収まらず、長さの照合で登録されない。
# 段6ix: 'LMS ' は ICC.2:2019 表15 の署名（3成分）。_icc_standard_v5 を満たすものだけ受理する。
_ICC_DEVICE_CHANNELS = {
    b"GRAY": 1, b"RGB ": 3, b"CMYK": 4, b"Lab ": 3, b"XYZ ": 3,
    b"CMY ": 3, b"Luv ": 3, b"Yxy ": 3, b"YCbr": 3, b"HSV ": 3, b"HLS ": 3,
    b"LMS ": 3,
    **{f"{n:X}CLR".encode(): n for n in range(2, 16)},
}


def _icc_device_channels(device):
    # 段6iy: ICC.2:2019 §6.2（表9）・§7.2.8（表15）の N チャンネル装置色空間は
    # 上位 16 ビットが 'nc'（6e63h）、下位 16 ビットが 1〜65535 の成分数（0 は無効）。
    if device in _ICC_DEVICE_CHANNELS:
        return _ICC_DEVICE_CHANNELS[device]
    if device[:2] == b"nc":
        channels = int.from_bytes(device[2:4], "big")
        if channels:
            return channels
    raise ValueError


_ICC_V1_DATA_SPACES = frozenset(_ICC_DEVICE_CHANNELS) - {b"LMS "}
_ICC_SPECTRAL_PREFIXES = (b"rs", b"ts", b"es", b"bs", b"sm")


def _icc_valid_data_space(data):
    # 段6kb: 許可4クラスのデータ色空間署名を ICC.1 表19・ICC.2 表15/21（改訂含む）と照合する。
    # 1CLR（iccDEV・Little CMS が受理）と版6以上（将来版）は誤った黒化を避けて保留へ残す。
    version = data[8]
    device = bytes(data[16:20])
    if version > 5:
        return True
    if device in _ICC_V1_DATA_SPACES or device == b"1CLR":
        return True
    if version == 5:
        if device == b"LMS " or device[:2] in _ICC_SPECTRAL_PREFIXES:
            return True
        if device[:2] == b"nc":
            return bool(int.from_bytes(device[2:4], "big"))
    return False


def _icc_valid_spectral_pcs(spectral):
    # 段6kd: ICC.2 表21 の分光 PCS 署名は rs/ts/es/bs/sm の 5 種 + チャンネル数 1〜65535。
    # 0 チャンネル（0000h）や上記以外の非ゼロ署名は不正。波長範囲（104:116）との整合は未検証。
    return spectral[:2] in _ICC_SPECTRAL_PREFIXES and any(spectral[2:4])


def _icc_valid_spectral_range(data):
    # 段6ke: 分光 PCS の波長範囲（104:110）と双分光の波長範囲（110:116）。
    # iccDEV の CheckHeader が CriticalError とする組だけを不正にする。署名は検査済み。
    prefix = data[100:102]
    channels = int.from_bytes(data[102:104], "big")

    def read(offset):
        start, end, steps = struct.unpack_from(">eeH", data, offset)
        return steps, steps >= 2 and math.isfinite(start) and math.isfinite(end) and end > start

    steps, ok = read(104)
    if prefix in (b"rs", b"ts", b"es"):
        return ok and channels == steps and not any(data[110:116])
    bisteps, biok = read(110)
    # sm（疎行列）の署名の数はステップ数の積と照合しない。
    return ok and biok and (prefix == b"sm" or channels == steps * bisteps)


def _icc_valid_pcs(data):
    # 段6kc・6kd: 許可4クラス（DeviceLink ではない）の PCS は ICC.1 7.2 で XYZ か Lab。
    # ICC.2（版5）は分光 PCS がある場合に限りゼロも認める。
    # 段6ke: 版5の非ゼロの分光 PCS 欄は PCS の値によらず署名と波長範囲を照合する。
    # 版4以下の予約域は無視し、版6以上は保留へ残す。
    version = data[8]
    pcs = bytes(data[20:24])
    if version > 5:
        return True
    if version == 5 and any(data[100:104]):
        return (pcs in (b"XYZ ", b"Lab ", bytes(4))
                and _icc_valid_spectral_pcs(bytes(data[100:104]))
                and _icc_valid_spectral_range(data))
    return pcs in (b"XYZ ", b"Lab ")


def _icc_standard_svcn(tag):
    # 段6iz: 分光データを省略した固定長形式だけを照合する。
    if len(tag) != 60:
        return False
    kind, reserved, observer, cmf, light, cct, spd, x, y, z, sx, sy, sz = struct.unpack(
        ">4sII8sIf8s6f", tag)
    # cmf・spd は各々、波長範囲・点数・予約域。標準観察者と光源を列挙値で指定。
    if (kind != b"svcn" or reserved or observer != 1 or light != 1
            or cmf != bytes(8) or spd != bytes(8) or cct not in (5000, 5003)):
        return False

    def d50(a, b, c):
        return (math.isfinite(b) and b > 0 and abs(a / b - 0.9642) < 0.0004
                and abs(c / b - 0.8249) < 0.0004)

    return d50(x, y, z) and ((sx == sy == sz == 0) or (sy <= y and d50(sx, sy, sz)))


def _icc_cvst(body, channels):
    # 段6jf: 各成分に単一区間の curf を1本。位置は cvst 先頭からのバイト数。
    start = 12 + 8 * channels
    if len(body) != start + 40 * channels:
        return None
    curves = []
    for i in range(channels):
        offset = start + 40 * i
        if struct.unpack_from(">II", body, 12 + 8 * i) != (offset, 40):
            return None
        header = struct.unpack_from(">4sIHH4sIHH", body, offset)
        if header != (b"curf", 0, 1, 0, b"parf", 0, 0, 0):
            return None
        params = struct.unpack_from(">4f", body, offset + 24)
        g, a, b, c = params
        # 負の中間値でも実数。iccDEV が微小な b・c を省く g=1 は倍率だけに限る。
        if not all(map(math.isfinite, params)) or g not in (1, 2, 3) or (g == 1 and (b or c)):
            return None
        curves.append(params)
    return curves


def _icc_mpet_clut(body, inputs, outputs):
    # 段6jg: 12 バイトのヘッダ、16 バイトの格子点数、float32 の格子値。
    # 入力数 16 は iccDEV の CIccMpeCLUT::Read の上限。格子点数の積は長さの一致で抑える。
    if inputs > 16 or len(body) < 28:
        return None
    grids = tuple(body[12:12 + inputs])
    if any(body[12 + inputs:28]) or any(g < 2 for g in grids):
        return None
    count = math.prod(grids) * outputs
    if len(body) != 28 + 4 * count:
        return None
    values = struct.unpack_from(f">{count}f", body, 28)
    if not all(map(math.isfinite, values)):
        return None
    return grids, values


# 段6jh: xclt の格子値の型（iccDEV の icValueEncodingType）。(符号, バイト数, 除数)。
_ICC_XCLT_STORAGE = (("f", 4, 1), ("e", 2, 1), ("H", 2, 65535), ("B", 1, 255))


def _icc_mpet_xclt(body, inputs, outputs):
    # 段6jh: 12 バイトのヘッダ、uint16 の格子値の型と予約域、16 バイトの格子点数、格子値。
    # 型と長さ以外は clut と同じ。整数型は最大値で割って 0〜1 にする。
    if inputs > 16 or len(body) < 32:
        return None
    storage, reserved = struct.unpack_from(">HH", body, 12)
    grids = tuple(body[16:16 + inputs])
    if (storage >= len(_ICC_XCLT_STORAGE) or reserved or any(body[16 + inputs:32])
            or any(g < 2 for g in grids)):
        return None
    code, width, full = _ICC_XCLT_STORAGE[storage]
    count = math.prod(grids) * outputs
    if len(body) != 32 + width * count:
        return None
    values = struct.unpack_from(f">{count}{code}", body, 32)
    if full != 1:
        values = tuple(v / full for v in values)
    if not all(map(math.isfinite, values)):
        return None
    return grids, values


def _icc_interpolate(grids, values, outputs, point):
    # 多重線形補間。最初の入力が最も遅く変化する。入力は格子の範囲 0〜1 に収める。
    corners = [(0, 1.0)]  # (格子点の番号, 重み)
    for grid, x in zip(grids, point):
        pos = _icc_clamp01(x) * (grid - 1)
        i = min(int(pos), grid - 2)
        corners = [(node * grid + i + step, weight * part) for node, weight in corners
                   for step, part in ((0, 1.0 - (pos - i)), (1, pos - i))]
    return [sum(weight * values[node * outputs + channel] for node, weight in corners)
            for channel in range(outputs)]


def _icc_mpet_chain(tag, inputs, outputs):
    # 段6jj: 変換・恒等判定・未使用 D タグの検証で同じ形式だけを受理する。
    if len(tag) < 16:
        return None
    head = struct.unpack_from(">4sIHHI", tag)
    count = head[4]
    position = 16 + 8 * count
    if head[:4] != (b"mpet", 0, inputs, outputs) or not count or position > len(tag):
        return None
    chain = []
    channels = inputs
    for index in range(count):
        offset, size = struct.unpack_from(">II", tag, 16 + 8 * index)
        if offset != position or size < 12 or offset + size > len(tag):
            return None
        kind, reserved, source, target = struct.unpack_from(">4sIHH", tag, offset)
        # 255 は iccDEV の CIccMpeMatrix::Read の上限。
        if reserved or source != channels or not 1 <= target <= 255:
            return None
        if kind == b"cvst" and source == target:
            values = _icc_cvst(tag[offset:offset + size], source)
            if values is None:
                return None
        elif kind == b"clut":
            values = _icc_mpet_clut(tag[offset:offset + size], source, target)
            if values is None:
                return None
        elif kind == b"xclt":
            values = _icc_mpet_xclt(tag[offset:offset + size], source, target)
            if values is None:
                return None
        elif kind == b"matf":
            matrix_size = 12 + 4 * source * target
            if size not in (matrix_size, matrix_size + 4 * target):
                return None
            values = struct.unpack_from(f">{(size - 12) // 4}f", tag, offset + 12)
            if not all(map(math.isfinite, values)):
                return None
        else:
            return None
        chain.append((kind, source, target, values))
        channels = target
        position += size
        # 段6jh: 整数型・float16 の xclt だけは長さが4の倍数にならない。iccDEV の Write は
        # 要素長に含めない 0 で次の境界まで埋める。末尾の要素は埋めないタグも認める。
        if size % 4 and not (index == count - 1 and position == len(tag)):
            padding = tag[position:position + 4 - size % 4]
            if len(padding) != 4 - size % 4 or any(padding):
                return None
            position += len(padding)
    if channels != outputs or position != len(tag):
        return None
    return chain


_ICC_PCC_MAX_ELEMENTS = 32
_ICC_PCC_MAX_BITS = 2048
_ICC_PCC_MAX_DEGREE = 9
_ICC_PCC_MAX_TERMS = 64
_ICC_PCC_MAX_OPS = 2048


def _icc_poly_valid(poly):
    return len(poly) <= _ICC_PCC_MAX_TERMS and all(
        v.numerator.bit_length() <= _ICC_PCC_MAX_BITS
        and v.denominator.bit_length() <= _ICC_PCC_MAX_BITS
        and abs(v) <= sys.float_info.max for v in poly.values())


def _icc_poly_mul(left, right):
    if not left or not right:
        return {}
    out = {}
    for (x1, y1, z1), c1 in left.items():
        for (x2, y2, z2), c2 in right.items():
            key = (x1 + x2, y1 + y2, z1 + z2)
            value = out.get(key, Fraction(0)) + c1 * c2
            if value:
                out[key] = value
            elif key in out:
                del out[key]
    return out if _icc_poly_valid(out) else None


def _icc_identity_pcc(tag):
    chain = _icc_mpet_chain(tag, 3, 3)
    if chain is None or len(chain) > _ICC_PCC_MAX_ELEMENTS:
        return False
    # 段6jk: matf と cvst（g=1・2・3）の合成は Q[X, Y, Z] の多項式写像になる。
    # float32 の格納値を有理数のまま厳密に展開し、実数全域で恒等かを係数一致で証明する。
    # 標準接続ではこの変換は実行しない。
    identity = [{(1, 0, 0): Fraction(1)}, {(0, 1, 0): Fraction(1)}, {(0, 0, 1): Fraction(1)}]
    polys = identity
    ops = 0
    for kind, source, target, values in chain:
        next_polys = []
        if kind == b"matf":
            matrix = list(map(Fraction, values))
            constants = matrix[source * target:] or [Fraction(0)] * target
            for i, constant in enumerate(constants):
                acc = {}
                if constant:
                    acc[(0, 0, 0)] = constant
                for weight, poly in zip(matrix[i * source:(i + 1) * source], polys):
                    ops += len(poly) if weight else 1
                    if ops > _ICC_PCC_MAX_OPS:
                        return False
                    if not weight:
                        continue
                    for mon, coeff in poly.items():
                        value = acc.get(mon, Fraction(0)) + weight * coeff
                        if value:
                            acc[mon] = value
                        elif mon in acc:
                            del acc[mon]
                if not _icc_poly_valid(acc):
                    return False
                next_polys.append(acc)
        elif kind == b"cvst":
            for poly, (g, a, b, c) in zip(polys, values):
                fa, fb, fc = Fraction(a), Fraction(b), Fraction(c)
                ops += len(poly) if fa else 1
                if ops > _ICC_PCC_MAX_OPS:
                    return False
                if g == 1:
                    # _icc_cvst で b=c=0 が保証されている。
                    acc = {mon: coeff * fa for mon, coeff in poly.items()} if fa else {}
                    if not _icc_poly_valid(acc):
                        return False
                    next_polys.append(acc)
                    continue
                base = {mon: coeff * fa for mon, coeff in poly.items()} if fa else {}
                if fb:
                    value = base.get((0, 0, 0), Fraction(0)) + fb
                    if value:
                        base[(0, 0, 0)] = value
                    elif (0, 0, 0) in base:
                        del base[(0, 0, 0)]
                if not _icc_poly_valid(base):
                    return False
                degree = max((x + y + z for x, y, z in base), default=0)
                if degree * int(g) > _ICC_PCC_MAX_DEGREE:
                    return False
                ops += len(base) * len(base)
                if ops > _ICC_PCC_MAX_OPS:
                    return False
                acc = _icc_poly_mul(base, base)
                if acc is None:
                    return False
                if g == 3:
                    ops += len(acc) * len(base)
                    if ops > _ICC_PCC_MAX_OPS:
                        return False
                    acc = _icc_poly_mul(acc, base)
                    if acc is None:
                        return False
                if fc:
                    value = acc.get((0, 0, 0), Fraction(0)) + fc
                    if value:
                        acc[(0, 0, 0)] = value
                    elif (0, 0, 0) in acc:
                        del acc[(0, 0, 0)]
                    if not _icc_poly_valid(acc):
                        return False
                next_polys.append(acc)
        else:
            # clut・xclt は入力を 0〜1 に切り詰めるので、実数の PCS 全体では恒等にならない。
            return False
        polys = next_polys
    return polys == identity


def _icc_d_tags_valid(tags, channels):
    # 段6jm: 番号は 0〜3 だけ。使わない intent の表でも方向と形式を確認できなければ拒否する。
    for name, tag in tags.items():
        if name[:3] not in (b"D2B", b"B2D"):
            continue
        if name[3:] not in (b"0", b"1", b"2", b"3"):
            return False
        inputs, outputs = (channels, 3) if name[:3] == b"D2B" else (3, channels)
        if _icc_mpet_chain(tag, inputs, outputs) is None:
            return False
    return True


def _icc_standard_v5(data, tags):
    # 段6ix・6iy: 'LMS ' と 'nc' N チャンネルは ICC.2（版5）にしかない。ICC.2 固有の処理が
    # 要らないもの、つまり分光 PCS を持たず、接続条件が標準（D50・2度視野）で、
    # c2sp・s2cp があれば恒等で、D2B・B2D は 0〜3 の形式を確認できるプロファイルに限る。
    return (data[8] == 5 and not any(data[100:104])
            # D50 の近似値（Z = 0.8251 など）を認める。許容差は iccDEV の icIsIllumD50Approx と同じ。
            and all(abs(v / 65536 - d) < 0.0004
                    for v, d in zip(struct.unpack_from(">iii", data, 68), (0.9642, 1.0, 0.8249)))
            and (b"svcn" not in tags or _icc_standard_svcn(tags[b"svcn"]))
            and all(_icc_identity_pcc(tags[name]) for name in (b"c2sp", b"s2cp") if name in tags)
            and _icc_d_tags_valid(tags, _icc_device_channels(data[16:20])))


def _icc_clamp01(value):
    if not math.isfinite(value):
        raise ValueError
    return min(1.0, max(0.0, value))


def _icc_curve_set(tag, offset, count):
    curves = []
    pos = offset
    for idx in range(count):
        if pos + 12 > len(tag) or any(tag[pos + 4:pos + 8]):
            raise ValueError
        kind = tag[pos:pos + 4]
        if kind == b"curv":
            n, = struct.unpack_from(">I", tag, pos + 8)
            size = 12 + n * 2
        elif kind == b"para":
            func, reserved = struct.unpack_from(">HH", tag, pos + 8)
            if reserved or func > 4:
                raise ValueError
            size = 12 + (1, 3, 4, 5, 7)[func] * 4
        else:
            raise ValueError
        if pos + size > len(tag):
            raise ValueError
        fwd, _ = _icc_curve(tag[pos:pos + size])
        for edge in (0.0, 1.0):
            if not math.isfinite(fwd(edge)):
                raise ValueError
        curves.append(fwd)
        pos += size
        if idx + 1 < count:
            pos += (-size) % 4
    return curves, pos


def _icc_mab_clut(tag, offset, inputs, outputs):
    if inputs > 16 or offset + 20 > len(tag):
        raise ValueError
    grids = tuple(tag[offset:offset + inputs])
    if any(tag[offset + inputs:offset + 16]) or any(g < 2 for g in grids):
        raise ValueError
    prec = tag[offset + 16]
    if prec not in (1, 2) or any(tag[offset + 17:offset + 20]):
        raise ValueError
    points = math.prod(grids)
    data_offset = offset + 20
    end = data_offset + points * outputs * prec
    if end > len(tag):
        raise ValueError
    full, code = (65535, ">H") if prec == 2 else (255, ">B")
    strides = [1] * inputs
    for idx in range(inputs - 2, -1, -1):
        strides[idx] = strides[idx + 1] * grids[idx + 1]

    def eval_clut(values):
        corners = [(0, 1.0)]
        for grid, stride, x in zip(grids, strides, values):
            pos = _icc_clamp01(x) * (grid - 1)
            i = min(int(pos), grid - 2)
            frac = pos - i
            corners = [(node + (i + step) * stride, weight * part)
                       for node, weight in corners
                       for step, part in ((0, 1.0 - frac), (1, frac))]
        return [
            sum(weight * (struct.unpack_from(code, tag, data_offset + (node * outputs + ch) * prec)[0] / full)
                for node, weight in corners)
            for ch in range(outputs)
        ]

    return eval_clut, end


def _icc_multi_lut(tag, inputs, outputs, reverse=False):
    # 段6io・6ip: ICC.1 の lutAToBType（mAB ）と lutBToAType（mBA ）。
    # mAB 順方向: A カーブ → CLUT → M カーブ → 行列 → B カーブ。
    # mBA 逆方向: B カーブ → 行列 → M カーブ → CLUT → A カーブ。
    # 許可される組は B / M+行列+B / A+CLUT+B / 全 5 段。
    sig = b"mBA " if reverse else b"mAB "
    if len(tag) < 32 or tag[:4] != sig or any(tag[4:8]):
        raise ValueError
    if tag[8] != inputs or tag[9] != outputs or tag[10] or tag[11]:
        raise ValueError
    off_b, off_mat, off_m, off_clut, off_a = struct.unpack_from(">5I", tag, 12)
    if not off_b or bool(off_mat) != bool(off_m) or bool(off_a) != bool(off_clut):
        raise ValueError
    if not off_clut and inputs != outputs:
        raise ValueError
    for off in (off_b, off_mat, off_m, off_clut, off_a):
        if off and (off < 32 or off % 4 or off >= len(tag)):
            raise ValueError
    b_count = inputs if reverse else outputs
    a_count = outputs if reverse else inputs
    spans = set()
    a_curves = eval_clut = m_curves = matrix_rows = matrix_off = None
    if off_a:
        a_curves, end = _icc_curve_set(tag, off_a, a_count)
        spans.add((off_a, end))
    if off_clut:
        eval_clut, end = _icc_mab_clut(tag, off_clut, inputs, outputs)
        spans.add((off_clut, end))
    if off_m:
        m_curves, end = _icc_curve_set(tag, off_m, b_count)
        spans.add((off_m, end))
    if off_mat:
        if off_mat + 48 > len(tag):
            raise ValueError
        raw = struct.unpack_from(">12i", tag, off_mat)
        matrix_rows = [[v / 65536 for v in raw[i:i + 3]] for i in (0, 3, 6)]
        matrix_off = [v / 65536 for v in raw[9:12]]
        spans.add((off_mat, off_mat + 48))
    b_curves, end = _icc_curve_set(tag, off_b, b_count)
    spans.add((off_b, end))
    # 完全に同じ範囲の共有だけを認め、部分的な重なりは無効にする。
    cursor = 32
    for start, stop in sorted(spans):
        if start < cursor:
            raise ValueError
        cursor = stop

    def apply(values):
        v = [_icc_clamp01(x) for x in values]
        if reverse:
            v = [_icc_clamp01(curve(x)) for curve, x in zip(b_curves, v)]
            if matrix_rows is not None:
                v = [sum(k * x for k, x in zip(row, v)) + bias
                     for row, bias in zip(matrix_rows, matrix_off)]
            if m_curves is not None:
                v = [_icc_clamp01(curve(_icc_clamp01(x))) for curve, x in zip(m_curves, v)]
            if eval_clut is not None:
                v = eval_clut(v)
            if a_curves is not None:
                v = [_icc_clamp01(curve(_icc_clamp01(x))) for curve, x in zip(a_curves, v)]
            return v
        if a_curves is not None:
            v = [_icc_clamp01(curve(x)) for curve, x in zip(a_curves, v)]
        if eval_clut is not None:
            v = eval_clut(v)
        if m_curves is not None:
            v = [_icc_clamp01(curve(_icc_clamp01(x))) for curve, x in zip(m_curves, v)]
        if matrix_rows is not None:
            v = [sum(k * x for k, x in zip(row, v)) + bias
                 for row, bias in zip(matrix_rows, matrix_off)]
        return [_icc_clamp01(curve(_icc_clamp01(x))) for curve, x in zip(b_curves, v)]

    apply([0.0] * inputs)
    apply([1.0] * inputs)
    return apply


def _icc_mpet_transform(tag, inputs, outputs):
    chain = _icc_mpet_chain(tag, inputs, outputs)
    if chain is None:
        raise ValueError
    steps = []
    for kind, source, target, values in chain:
        if kind == b"matf":
            rows = [values[i * source:(i + 1) * source] for i in range(target)]
            values = rows, values[source * target:] or (0.0,) * target
        steps.append((kind, target, values))

    def apply(point):
        # 要素間では切り詰めない（clut・xclt の入力だけは格子の範囲に収める）。
        # 定数省略の行列にも上でゼロを補ってある。
        for kind, target, values in steps:
            if kind == b"cvst":
                point = [(a * v + b) ** g + c for v, (g, a, b, c) in zip(point, values)]
            elif kind in (b"clut", b"xclt"):
                point = _icc_interpolate(*values, target, point)
            else:
                point = [sum(k * v for k, v in zip(row, point)) + bias
                         for row, bias in zip(*values)]
        if not all(map(math.isfinite, point)):
            raise ValueError
        return point

    return apply


def _icc_lut(data, tag, lab_white):
    # 段6ij・6io: A2Bn。PCS（XYZ か Lab）を XYZ D50 にする。
    # 段6iu・6iv: CSS の装置成分は署名の意味（Lab・色相など）に依らず LUT の正規化値。PCS の復号とは独立。
    device = data[16:20]
    channels = _icc_device_channels(device)
    pcs = data[20:24]
    if pcs not in (b"XYZ ", b"Lab "):
        raise ValueError
    if tag[:4] == b"mpet":
        # 段6jc: mpet の PCS は符号化しない実数値（iccDEV の CIccXformMpe::Apply）。
        # 13 色以上は段6iw・6iy と同じく対象外（行列は小さく、上限だけでは除けない）。
        if channels > 12:
            raise ValueError
        transform = _icc_mpet_transform(tag, channels, 3)

        def convert_mpet(values):
            out = transform([_icc_clamp01(v) for v in values])
            if pcs == b"XYZ ":
                return out
            return list(_lab_to_xyz50(*out, clamp_l=False, white=lab_white))

        convert_mpet.channels = channels
        return convert_mpet
    if tag[:4] == b"mAB ":
        apply = _icc_multi_lut(tag, channels, 3, reverse=False)

        def convert_mab(values):
            out = apply(values)
            if pcs == b"XYZ ":
                return [y * (65535 / 32768) for y in out]
            # ICC v4 PCSLAB 符号化: L* は 0〜100、a*・b* は -128〜+127（0 が 0x8080 = 128/255）。
            return list(_lab_to_xyz50(
                out[0] * 100.0, out[1] * 255.0 - 128.0, out[2] * 255.0 - 128.0, clamp_l=False, white=lab_white
            ))

        convert_mab.channels = channels
        return convert_mab
    wide, matrix, apply = _icc_table(tag, channels, 3)
    # 8 ビットの PCSXYZ は定義が無い。行列は入力が XYZ の時だけ使える。
    if (pcs == b"XYZ " and not wide) or (device != b"XYZ " and matrix != _ICC_IDENTITY):
        raise ValueError
    rows = [[v / 65536 for v in matrix[i:i + 3]] for i in (0, 3, 6)] if matrix != _ICC_IDENTITY else None
    full = 65535 if wide else 255

    def convert(values):
        if rows is not None:
            values = [_icc_clamp01(v) for v in values]
            values = [sum(k * v for k, v in zip(row, values)) for row in rows]
        raw = [y * full for y in apply(values)]
        if pcs == b"XYZ ":
            return [v / 32768 for v in raw]
        # lut16Type の Lab は旧来の符号化（L* = 100 が 0xFF00、a*・b* = 0 が 0x8000）。
        if wide:
            lab = raw[0] * 100 / 0xff00, raw[1] / 256 - 128, raw[2] / 256 - 128
        else:
            lab = raw[0] * 100 / 255, raw[1] - 128, raw[2] - 128
        return list(_lab_to_xyz50(*lab, clamp_l=False, white=lab_white))

    convert.channels = channels
    return convert


def _icc_lut_inverse(data, tag, channels, lab_white):
    # 段6im・6ip: B2An。XYZ D50 を A2Bn と同じ PCS の符号化にして表を適用し、装置の成分を得る。
    pcs = data[20:24]
    if tag[:4] == b"mpet":
        transform = _icc_mpet_transform(tag, 3, channels)

        def inverse_mpet(xyz):
            if not all(math.isfinite(v) for v in xyz):
                raise ValueError
            if pcs != b"XYZ ":
                fx, fy, fz = (_cbrt(t) if t > LAB_EPSILON else (LAB_KAPPA * t + 16.0) / 116.0
                              for t in (v / white for v, white in zip(xyz, lab_white)))
                xyz = 116.0 * fy - 16.0, 500.0 * (fx - fy), 200.0 * (fy - fz)
            # mpet の途中は切り詰めないので、装置の成分は他の逆変換と同じく 0〜1 に収める。
            return tuple(_icc_clamp01(v) for v in transform(xyz))

        return inverse_mpet
    if tag[:4] == b"mBA ":
        apply = _icc_multi_lut(tag, 3, channels, reverse=True)

        def inverse_mba(xyz):
            if not all(math.isfinite(v) for v in xyz):
                raise ValueError
            if pcs == b"XYZ ":
                encoded = [v * 32768 / 65535 for v in xyz]
            else:
                fx, fy, fz = (_cbrt(t) if t > LAB_EPSILON else (LAB_KAPPA * t + 16.0) / 116.0
                              for t in (v / white for v, white in zip(xyz, lab_white)))
                lightness, a_axis, b_axis = 116.0 * fy - 16.0, 500.0 * (fx - fy), 200.0 * (fy - fz)
                # ICC v4 PCSLAB 符号化の逆向き: L* は 0〜100、a*・b* は -128〜+127（0 が 128/255）。
                encoded = [lightness / 100.0, (a_axis + 128.0) / 255.0, (b_axis + 128.0) / 255.0]
            return tuple(min(1.0, max(0.0, v)) for v in apply(encoded))

        return inverse_mba
    wide, matrix, apply = _icc_table(tag, 3, channels)
    # 行列は PCS が XYZ の時だけ使える（Lab では恒等）。
    if (pcs == b"XYZ " and not wide) or (pcs == b"Lab " and matrix != _ICC_IDENTITY):
        raise ValueError
    rows = [[v / 65536 for v in matrix[i:i + 3]] for i in (0, 3, 6)]

    def inverse(xyz):
        if not all(math.isfinite(v) for v in xyz):
            raise ValueError
        if pcs == b"XYZ ":
            encoded = [v * 32768 / 65535 for v in xyz]
            encoded = [sum(k * v for k, v in zip(row, encoded)) for row in rows]
        else:
            fx, fy, fz = (_cbrt(t) if t > LAB_EPSILON else (LAB_KAPPA * t + 16.0) / 116.0
                          for t in (v / white for v, white in zip(xyz, lab_white)))
            lightness, a_axis, b_axis = 116.0 * fy - 16.0, 500.0 * (fx - fy), 200.0 * (fy - fz)
            if wide:
                encoded = [v / 65535 for v in (lightness * 0xff00 / 100,
                                               (a_axis + 128) * 256, (b_axis + 128) * 256)]
            else:
                encoded = [lightness / 100, (a_axis + 128) / 255, (b_axis + 128) / 255]
        return tuple(min(1.0, max(0.0, v)) for v in apply(encoded))

    return inverse


# CSS Color 5 §5.3。absolute も表の選択には colorimetric を使う。
_ICC_INTENTS = {
    "perceptual": b"0",
    "relative-colorimetric": b"1",
    "absolute-colorimetric": b"1",
    "saturation": b"2",
}


# 段6jm: 版5 の iccDEV が D2B・B2D を探す番号の順（IccCmm.cpp）。入力側と出力側で違う。
_ICC_D_ORDER = {
    b"D2B": {"perceptual": (b"0", b"1", b"3"), "relative-colorimetric": (b"1", b"3", b"0"),
             "absolute-colorimetric": (b"3", b"1", b"0"), "saturation": (b"2", b"0", b"1", b"3")},
    b"B2D": {"perceptual": (b"0", b"1", b"3"), "relative-colorimetric": (b"1", b"0", b"3"),
             "absolute-colorimetric": (b"3", b"0", b"1"), "saturation": (b"2", b"0", b"1", b"3")},
}

# 段6ki: 版5 の A2B は D2B と同じ番号の順で探す（_ICC_D_ORDER[b"D2B"]）。
# B2A は iccDEV の出力側の順で、absolute だけ B2D と違う。
_ICC_B2A_ORDER = {
    "perceptual": (b"0", b"1", b"3"), "relative-colorimetric": (b"1", b"0", b"3"),
    "absolute-colorimetric": (b"3", b"1", b"0"), "saturation": (b"2", b"0", b"1", b"3"),
}


def _icc_scale_output(convert, scale, op):
    def scaled(values):
        return [op(v, k) for v, k in zip(convert(values), scale)]

    scaled.channels = getattr(convert, "channels", 3)
    return scaled


def _icc_scale_input(inverse, scale, op):
    def scaled(xyz):
        return inverse([op(v, k) for v, k in zip(xyz, scale)])

    return scaled


def _icc_media_white(tags):
    tag = tags[b"wtpt"]
    if len(tag) != 20 or tag[:8] != b"XYZ " + bytes(4):
        raise ValueError
    white = struct.unpack_from(">iii", tag, 8)
    if min(white) <= 0:
        raise ValueError
    return white


# 段6ir: ICC PCS D50 の s15Fixed16 値。
_ICC_D50 = (0xf6d6, 0x10000, 0xd32d)


def _icc_pcs_illuminant(data, tags):
    # 段6jn・6jo: 版5・標準接続条件に限って使う。iccDEV の getNormIlluminantXYZ と同じく、
    # 標準の svcn があれば D50、無ければヘッダの値（D50 の近似値）。
    return _ICC_D50 if b"svcn" in tags else struct.unpack_from(">iii", data, 68)


def _icc_absolute_d_scale(data, tags, intent):
    # 段6jn: iccDEV は番号 3 の表を、absolute では 0・1 番と同じ相対値（_icc_profile の
    # 倍率だけを使う）、他の intent が代替に使うときは絶対値として扱う。後者の
    # 絶対 = 相対 × wtpt / PCS 照明の倍率を返す。倍率が要らなければ None。
    if intent == "absolute-colorimetric" or b"wtpt" not in tags:
        return None
    illuminant = _icc_pcs_illuminant(data, tags)
    scale = tuple(v / d for v, d in zip(_icc_media_white(tags), illuminant))
    return None if scale == (1, 1, 1) else scale


def _icc_profile(data, intent="relative-colorimetric"):
    tags = _icc_tags(data)
    device = data[16:20]
    # 段6ji: mc は別欄（116:120）の MCS 署名。装置色空間としては
    # iccDEV のヘッダ検証を通らず、成分数が LUT と一致しても nc として扱えない。
    if device[:2] == b"mc":
        raise ValueError
    standard = _icc_standard_v5(data, tags)
    if (device == b"LMS " or device[:2] == b"nc") and not standard:
        raise ValueError
    illuminant = _icc_pcs_illuminant(data, tags) if standard else _ICC_D50
    # 段6jp: Lab PCS の基準白色だけを切り替える。CSS と従来の接続は LAB_D50 のまま。
    lab_white = LAB_D50
    if standard and data[20:24] == b"Lab ":
        lab_white = tuple(v / 65536 for v in illuminant)
    convert, inverse = _icc_transforms(data, tags, intent, standard, lab_white)
    if intent != "absolute-colorimetric" or b"wtpt" not in tags:
        return convert, inverse

    # 段6ir: Lab も XYZ に戻した境界で補正する。
    white = _icc_media_white(tags)
    # 段6is: 版 4 未満の表示用は wtpt に D65 等を書くものがあるため D50 とみなす（Little CMS と同じ）。
    if data[12:16] == b"mntr" and data[8:12] < b"\x04\x00\x00\x00":
        return convert, inverse
    # 段6jo: 版5・標準接続条件の分母は PCS 照明。版4以下と確認できない条件は固定 D50 のまま。
    scale = tuple(v / d for v, d in zip(white, illuminant))

    absolute = _icc_scale_output(convert, scale, operator.mul)
    if inverse is None:
        return absolute, None
    return absolute, _icc_scale_input(inverse, scale, operator.truediv)


def _icc_check_lut(tag, pcs):
    # 段6kg: 順変換の LUT の内部が読めないものだけを無効色にする。予約域・詰め物・
    # 余分な末尾・整列・重なり・未知の関数型・曲線の値は保留に残す。
    # 入力数・出力数・固定ヘッダの長さは呼び出し側（段6kf）で確認済み。
    inputs = tag[8]
    if tag[:4] != b"mAB ":
        wide = tag[:4] == b"mft2"
        grid = tag[10]
        if grid < 2 or (not wide and pcs == b"XYZ "):  # 8 ビットの PCSXYZ は定義が無い。
            raise _InvalidICC
        if wide:
            entries, out_entries = struct.unpack_from(">HH", tag, 48)
            if not (2 <= entries <= 4096 and 2 <= out_entries <= 4096):
                raise _InvalidICC
            end = 52 + (inputs * entries + grid ** inputs * 3 + 3 * out_entries) * 2
        else:
            end = 48 + inputs * 256 + grid ** inputs * 3 + 3 * 256
        if len(tag) < end:
            raise _InvalidICC
        return
    off_b, off_mat, off_m, off_clut, off_a = struct.unpack_from(">5I", tag, 12)
    if (not off_b or bool(off_mat) != bool(off_m) or bool(off_a) != bool(off_clut)
            or (not off_clut and inputs != 3)
            or any(off and (off < 32 or off >= len(tag))
                   for off in (off_b, off_mat, off_m, off_clut, off_a))):
        raise _InvalidICC
    if off_mat and off_mat + 48 > len(tag):
        raise _InvalidICC
    if off_clut:
        if off_clut + 20 > len(tag):
            raise _InvalidICC
        grids = tag[off_clut:off_clut + inputs]
        precision = tag[off_clut + 16]
        if (any(g < 2 for g in grids) or precision not in (1, 2)
                or off_clut + 20 + math.prod(grids) * 3 * precision > len(tag)):
            raise _InvalidICC
    for pos, count in ((off_a, inputs), (off_m, 3), (off_b, 3)):
        for _ in range(count if pos else 0):
            if pos + 12 > len(tag):
                raise _InvalidICC
            kind = tag[pos:pos + 4]
            if kind == b"curv":
                size = 12 + 2 * struct.unpack_from(">I", tag, pos + 8)[0]
            elif kind == b"para":
                func, = struct.unpack_from(">H", tag, pos + 8)
                if func > 4:  # 長さが分からないので以降は読まない。
                    break
                size = 12 + 4 * (1, 3, 4, 5, 7)[func]
            else:
                raise _InvalidICC
            if pos + size > len(tag):
                raise _InvalidICC
            pos += size + (-size) % 4


def _icc_check_forward(data, tags, forward, standard):
    # 段6ki: 版5の標準接続条件で順方向の経路が一つも無ければ無効色にする。
    # 経路があるときの内部不備と、標準接続条件でない版5・版6以上は判定しない。
    # 段6kf: 版4以下（ICC.1）の順変換に使うタグが、規定上あり得ない形なら無効色にする。
    # 欠落・型違い・規定より短い・LUT のチャンネル数違いだけを扱う。予約域の非ゼロ・
    # 余分な末尾・未知の関数型・値の異常は保留に残し、版5以上は型が拡張されるので見ない。
    if data[8] > 4 and not standard:
        return
    if forward is not None:
        if standard:
            return
        minimum = {b"mft1": 48, b"mft2": 52, b"mAB ": 32}.get(bytes(forward[:4]))
        if (minimum is None or len(forward) < minimum
                or forward[8] != _icc_device_channels(data[16:20]) or forward[9] != 3):
            raise _InvalidICC
        _icc_check_lut(forward, data[20:24])
        return
    # 段6kh: ICC.1 の優先順は指定 intent の表 → A2B0 → 行列型・GRAY の色材タグ。
    # 別の intent の A2B は使わない。版4の D2B は未実装なので保留する。
    if not standard and any(name[:3] == b"D2B" for name in tags):
        return
    if data[16:20] == b"GRAY":
        columns, curves = (), (b"kTRC",)
    elif data[16:24] == b"RGB XYZ ":
        columns, curves = (b"rXYZ", b"gXYZ", b"bXYZ"), (b"rTRC", b"gTRC", b"bTRC")
    else:
        raise _InvalidICC
    if any(name not in tags for name in columns + curves):
        raise _InvalidICC
    if standard:
        return
    for name in columns:
        if tags[name][:4] != b"XYZ " or len(tags[name]) < 20:
            raise _InvalidICC
    for name in curves:
        tag = tags[name]
        if tag[:4] not in (b"curv", b"para") or len(tag) < 12:
            raise _InvalidICC
        if tag[:4] == b"curv":
            if len(tag) < 12 + 2 * struct.unpack_from(">I", tag, 8)[0]:
                raise _InvalidICC
        else:
            kind, = struct.unpack_from(">H", tag, 8)
            if kind <= 4 and len(tag) < 12 + 4 * (1, 3, 4, 5, 7)[kind]:
                raise _InvalidICC


def _icc_transforms(data, tags, intent, standard, lab_white):
    suffix = _ICC_INTENTS[intent]

    def readable(tag):
        # 段6jc: mpet は版5・標準接続条件に限る。
        return tag[:4] != b"mpet" or standard

    def first(prefix, order):
        return next((prefix + n for n in order if prefix + n in tags), None)

    # 段6jl・6jm: 版5の iccDEV は、D2B・B2D を方向ごとに A2B・B2A より先に使う。
    # 段6ki: 版5の A2B・B2A も iccDEV の順で代替する（3番を含む）。
    # 標準接続条件を満たさないプロファイルは、指定 intent の表 → 0番のまま。
    d2b_name = b2d_name = None
    if standard:
        d2b_name = first(b"D2B", _ICC_D_ORDER[b"D2B"][intent])
        b2d_name = first(b"B2D", _ICC_D_ORDER[b"B2D"][intent])
        a2b_name = first(b"A2B", _ICC_D_ORDER[b"D2B"][intent])
        b2a_name = first(b"B2A", _ICC_B2A_ORDER[intent])
    else:
        a2b_name = first(b"A2B", (suffix, b"0"))
        b2a_name = first(b"B2A", (suffix, b"0"))
    forward_name = d2b_name or a2b_name
    forward = tags.get(forward_name)
    b2d, reverse = tags.get(b2d_name), tags.get(b2a_name)

    def table_inverse(channels):
        # 逆表の不備は順方向の登録に影響させない。
        try:
            if b2d is not None:
                name, tag = b2d_name, b2d
            elif reverse is not None and readable(reverse):
                name, tag = b2a_name, reverse
            else:
                return None
            inverse = _icc_lut_inverse(data, tag, channels, lab_white)
            if name.endswith(b"3"):
                scale = _icc_absolute_d_scale(data, tags, intent)
                if scale is not None:
                    inverse = _icc_scale_input(inverse, scale, operator.mul)
            return inverse
        except (KeyError, ValueError, OverflowError, struct.error):
            return None

    _icc_check_forward(data, tags, forward, standard)
    if forward is not None:
        if not readable(forward):
            raise ValueError
        convert = _icc_lut(data, forward, lab_white)
        # 3番の表は absolute 以外では絶対値として読み、相対値に直す（段6jn）。
        if forward_name.endswith(b"3"):
            scale = _icc_absolute_d_scale(data, tags, intent)
            if scale is not None:
                convert = _icc_scale_output(convert, scale, operator.truediv)
        return convert, table_inverse(convert.channels)
    # 段6kh・6ki: 版4以下は順方向に使わない別 intent の A2B と逆方向の表があっても、
    # 版5の標準接続条件は順方向に選ばれない表があっても、行列型・GRAY に代替する。
    # 標準接続条件でない版5と版6以上は各関数が保留する。
    if standard:
        unused = (b"A2B", b"B2A", b"D2B", b"B2D")
    else:
        unused = (b"A2B", b"B2A", b"B2D") if data[8] <= 4 else ()
    fallback = {name: tag for name, tag in tags.items() if name[:3] not in unused}
    if data[16:20] == b"GRAY":
        return _icc_gray(data, fallback, lab_white), None
    convert, inverse = _icc_matrix(data, fallback)
    # 逆方向は B2D、B2A の順に行列の逆より優先する。版4以下の B2D は未実装。
    if not standard and any(name[:3] == b"B2D" for name in tags):
        inverse = None
    elif b2d is not None or reverse is not None:
        inverse = table_inverse(3)
    return convert, inverse


def _icc_gray(data, tags, lab_white):
    # 段6il: ICC.1 の monochrome プロファイル。kTRC の値が PCS の無彩色成分で、
    # XYZ なら D50 白色点の倍率、Lab なら L* / 100（a* = b* = 0）。逆変換は持たない。
    pcs = data[20:24]
    if pcs not in (b"XYZ ", b"Lab ") or any(name[:3] in (b"A2B", b"B2A", b"D2B", b"B2D") for name in tags):
        raise ValueError
    curve = _icc_curve(tags[b"kTRC"])[0]

    def convert(values):
        gray = curve(min(1.0, max(0.0, values[0])))
        if not (math.isfinite(gray) and -0.0001 <= gray <= 1.0001):
            raise ValueError
        if pcs == b"XYZ ":
            return [gray * white for white in LAB_D50]
        return list(_lab_to_xyz50(gray * 100, 0.0, 0.0, clamp_l=False, white=lab_white))

    # 参照色が端点を使わなくても壊れた曲線は登録しない。
    convert([0])
    convert([1])
    convert.channels = 1
    return convert


def _icc_matrix(data, tags):
    if data[16:24] != b"RGB XYZ " or any(name[:3] in (b"A2B", b"B2A", b"D2B", b"B2D") for name in tags):
        raise ValueError
    columns = []
    curves = []
    inv_curves = []
    for channel in (b"r", b"g", b"b"):
        xyz = tags[channel + b"XYZ"]
        if xyz[:8] != b"XYZ " + bytes(4):
            raise ValueError
        columns.append(tuple(v / 65536 for v in struct.unpack(">iii", xyz[8:])))
        fwd_curve, inv_curve = _icc_curve(tags[channel + b"TRC"])
        curves.append(fwd_curve)
        inv_curves.append(inv_curve)

    def convert(values):
        linear = [curve(min(1, max(0, x))) for curve, x in zip(curves, values)]
        # para の固定小数点係数を丸めた結果、端点がわずかに範囲外になることがある。
        if not all(math.isfinite(x) and -0.0001 <= x <= 1.0001 for x in linear):
            raise ValueError
        return [sum(x * v for x, v in zip(linear, row)) for row in zip(*columns)]

    # 参照色が端点を使わなくても壊れた曲線は登録しない。
    convert([0] * 3)
    convert([1] * 3)

    # 段6ih: 補間色空間指定用の逆変換（XYZ D50 → 線形 RGB → 符号化 RGB）。
    # 特異行列または逆 TRC が一意でないプロファイルでは inverse=None とし、順方向登録は維持する。
    inverse = None
    if all(inv_curves):
        r0, r1, r2 = zip(*columns)
        c00 = r1[1] * r2[2] - r1[2] * r2[1]
        c01 = r1[2] * r2[0] - r1[0] * r2[2]
        c02 = r1[0] * r2[1] - r1[1] * r2[0]
        det = r0[0] * c00 + r0[1] * c01 + r0[2] * c02
        if math.isfinite(det) and abs(det) > 1e-12:
            inv_rows = (
                (c00 / det, (r0[2] * r2[1] - r0[1] * r2[2]) / det, (r0[1] * r1[2] - r0[2] * r1[1]) / det),
                (c01 / det, (r0[0] * r2[2] - r0[2] * r2[0]) / det, (r0[2] * r1[0] - r0[0] * r1[2]) / det),
                (c02 / det, (r0[1] * r2[0] - r0[0] * r2[1]) / det, (r0[0] * r1[1] - r0[1] * r1[0]) / det),
            )

            def inverse(xyz):
                linear = [sum(v * c for v, c in zip(row, xyz)) for row in inv_rows]
                if not all(math.isfinite(x) for x in linear):
                    raise ValueError
                # ICC Matrix/TRC の定義域と段6if の順方向（0〜1 切り詰め）に揃える。
                encoded = [inv(min(1.0, max(0.0, x))) for inv, x in zip(inv_curves, linear)]
                if not all(math.isfinite(x) for x in encoded):
                    raise ValueError
                return tuple(min(1.0, max(0.0, x)) for x in encoded)

    return convert, inverse


def _profile_components(value, count=3):
    # CSS Color 5 §5.3。装置の各成分に一意に対応する名前だけを束縛する。
    names = [part.strip() for part in value.split(",", count)]
    if len(names) != count or not all(re.fullmatch(IDENT, name) for name in names):
        return None
    try:
        names = tuple(css_decode(name).lower() for name in names)
    except ValueError:
        return None
    # 段6jx: 記述子が禁じる名前は none だけ。alpha という名前はその成分を指す。
    if len(set(names)) != count or "none" in names:
        return None
    return names


def _profile_bytes(url):
    if not url or len(url) > ICC_URL_LIMIT:
        raise ValueError
    url = url.strip(_URL_TRIM).replace("\t", "").replace("\n", "").replace("\r", "")
    # 段6ka: 外部 URL は取得せず、未ロードとして扱う。
    if url[:5].lower() != "data:":
        raise _InvalidICC
    header, separator, payload = url[5:].partition("#")[0].partition(",")
    if not separator:
        raise _InvalidICC
    try:
        raw = re.sub(rb"%([0-9a-fA-F]{2})", lambda m: bytes([int(m[1], 16)]), payload.encode("ascii"))
        if re.search(r"; *base64$", header.strip(" \t\n\r\f"), re.I | re.ASCII):
            # Fetch の forgiving-base64。余分な = や途中の = は許さない。
            raw = raw.translate(None, b" \t\n\f\r")
            if len(raw) % 4 == 0:
                raw = raw.removesuffix(b"=").removesuffix(b"=")
            if len(raw) % 4 == 1 or b"=" in raw:
                raise ValueError
            raw = base64.b64decode(raw + b"=" * (-len(raw) % 4), validate=True)
    except ValueError as error:  # 非 ASCII または不正な Base64
        raise _InvalidICC from error
    return raw


def _embedded_profile(block):
    intent = "relative-colorimetric"
    declared = []
    url = None
    for part, nested in css_parts(block):
        name, _, value = part.partition(":")
        if nested is None and name.strip().lower() == "rendering-intent":
            candidate = value.strip().lower()
            if candidate in _ICC_INTENTS:
                intent = candidate
        if nested is None and name.strip().lower() == "components":
            declared.append(value)
        if nested is None and name.strip().lower() == "src":
            match = re.fullmatch(r"""url\(\s*(?:"([^"\n\r]*)"|'([^'\n\r]*)'|([^\s"'()]+))\s*\)""",
                                 value.strip(), re.I)
            if match:
                url = next(v for v in match.groups() if v is not None)
    try:
        convert, inverse = _icc_profile(_profile_bytes(url), intent)
    except _InvalidICC:
        # 段6ju: 成分名は記述子で決まる。ICC の成分数は使わず、上限は装置色の 15。
        names = None
        for value in declared:
            count = value.count(",") + 1
            if count <= 15:
                names = _profile_components(value, count) or names
        return None, None, names
    count = getattr(convert, "channels", 3)
    components = None
    for value in declared:
        components = _profile_components(value, count) or components
    return convert, inverse, components


CUSTOM_COLOR = re.compile(r"(?<![\w-])color\(\s*(?=--)", re.I)


def _resolve_custom_colors(value, profiles):
    # 段6ig・6jr: color(--名前 …) を同じ値の color(xyz-d50 …) または無効色の color(srgb 0 0 0 / 1)
    # に置き換え、color-mix()・相対色・light-dark() の既存経路へ渡す。解決できない参照が1つでもあれば None。
    parts = []
    done = 0
    for match in CUSTOM_COLOR.finditer(value):
        if match.start() < done:
            return None  # カスタム色の成分に別のカスタム色は書けない。
        depth = 1
        for end in range(match.end(), len(value)):
            depth += (value[end] == "(") - (value[end] == ")")
            if not depth:
                break
        else:
            return None
        sides = _split_top_level_slash(value[match.end():end].strip())
        parsed = _parse_absolute_color(sides, profiles) if sides else None
        if parsed is None:
            return None
        space, channels, alpha = parsed
        x, y, z = (repr(float(c or 0)) for c in channels)
        alpha = "none" if alpha is None else repr(float(alpha))
        parts += value[done:match.start()], f"color({space} {x} {y} {z} / {alpha})"
        done = end + 1
    return "".join(parts) + value[done:]


def css_color(value, current_color=None, scheme="light", profiles=None):
    if value.lower().startswith("light-dark("):
        # 両枝と複合関数の深さを一度検証し、選択色は通常の直列化経路へ戻す。
        if _parse_color_to_srgb(value, depth=0, current_color=current_color, scheme=scheme, profiles=profiles) is None:
            return None
        original = value
        while value.lower().startswith("light-dark("):
            value = _split_top_level_comma(value[len("light-dark("):-1])[scheme == "dark"]
        lower_branch = value.lower()
        if lower_branch == "currentcolor":
            return CurrentColorMix(original, profiles) if current_color is None else current_color
        if lower_branch == "transparent":
            return ("#000000", 0.0)
    lower = value.lower()
    if lower in NAMED_COLORS:
        return NAMED_COLORS[lower]
    if re.fullmatch(r"#[0-9a-f]{3}", lower):
        return "#" + "".join(c * 2 for c in lower[1:])
    if re.fullmatch(r"#[0-9a-f]{4}", lower):
        r, g, b, a = lower[1:]
        hex_color = f"#{r}{r}{g}{g}{b}{b}"
        alpha_byte = int(a * 2, 16)
        return hex_color if alpha_byte == 255 else (hex_color, alpha_byte / 255)
    if re.fullmatch(r"#[0-9a-f]{6}", lower):
        return lower
    if re.fullmatch(r"#[0-9a-f]{8}", lower):
        digits = lower[1:]
        hex_color = "#" + digits[:6]
        alpha_byte = int(digits[6:], 16)
        return hex_color if alpha_byte == 255 else (hex_color, alpha_byte / 255)
    if lower.endswith(")") and (lower.startswith("rgb(") or lower.startswith("rgba(")):
        body = value[value.index("(") + 1:-1].strip()
        if not body:
            return None
        sides = _split_top_level_slash(body)
        if sides is None:
            return None
        if len(sides) <= 2:
            head_tokens = _split_top_level_ws(sides[0])
            if head_tokens is None:
                return None
            if head_tokens and head_tokens[0].lower() == "from":
                return _parse_relative_rgb_css_color(value, sides, head_tokens, current_color=current_color, scheme=scheme, profiles=profiles)
        parsed = _parse_absolute_rgb(sides)
        if parsed is None:
            return None
        channels, alpha = parsed
        channels = [_round_byte(v) if v is not None else 0 for v in channels]
        if alpha is None:
            alpha = 0.0
        hex_color = f"#{channels[0]:02x}{channels[1]:02x}{channels[2]:02x}"
        return hex_color if alpha == 1.0 else (hex_color, alpha)
    if lower.endswith(")") and (lower.startswith("hsl(") or lower.startswith("hsla(")):
        body = value[value.index("(") + 1:-1].strip()
        if not body:
            return None
        sides = _split_top_level_slash(body)
        if sides is None:
            return None
        if len(sides) <= 2:
            head_tokens = _split_top_level_ws(sides[0])
            if head_tokens is None:
                return None
            if head_tokens and head_tokens[0].lower() == "from":
                return _parse_relative_hsl_css_color(value, sides, head_tokens, current_color=current_color, scheme=scheme, profiles=profiles)
        parsed = _parse_absolute_hsl(sides)
        if parsed is None:
            return None
        hue, sat, light, alpha = (0.0 if v is None else v for v in parsed)
        r, g, b = hsl_to_rgb(hue, sat, light)
        hex_color = f"#{r:02x}{g:02x}{b:02x}"
        return hex_color if alpha == 1.0 else (hex_color, alpha)
    if lower.endswith(")") and lower.startswith("hwb("):
        # 段6fb: hwb()、段6gv: hwb() の相対色構文（from …）。仕様に旧来のカンマ区切り形式と hwba() は無いので、空白区切り（と / のアルファ）だけを受け付ける。
        body = value[value.index("(") + 1:-1].strip()
        if not body:
            return None
        sides = _split_top_level_slash(body)
        if sides is None:
            return None
        if len(sides) <= 2:
            head_tokens = _split_top_level_ws(sides[0])
            if head_tokens is None:
                return None
            if head_tokens and head_tokens[0].lower() == "from":
                return _parse_relative_hwb_css_color(value, sides, head_tokens, current_color=current_color, scheme=scheme, profiles=profiles)
        parsed = _parse_absolute_hwb(sides)
        if parsed is None:
            return None
        hue, white, black, alpha = (0.0 if v is None else v for v in parsed)
        r, g, b = hwb_to_rgb(hue, white / 100.0, black / 100.0)
        hex_color = f"#{r:02x}{g:02x}{b:02x}"
        return hex_color if alpha == 1.0 else (hex_color, alpha)
    if lower.endswith(")") and lower.startswith("lab("):
        # 段6fc: lab()、段6fp: lab() の none 成分（L・a・b・アルファ）、段6gw: 相対色構文（from …）。
        # 空白区切り（と / のアルファ）だけを受け付ける。カンマ区切りは無効。
        body = value[value.index("(") + 1:-1].strip()
        if not body:
            return None
        sides = _split_top_level_slash(body)
        if sides is None:
            return None
        if len(sides) <= 2:
            head_tokens = _split_top_level_ws(sides[0])
            if head_tokens is None:
                return None
            if head_tokens and head_tokens[0].lower() == "from":
                return _parse_relative_lab_css_color(value, sides, head_tokens, current_color=current_color, scheme=scheme, profiles=profiles)
        parsed = _parse_absolute_lab(sides)
        if parsed is None:
            return None
        light, a, b, alpha = (0.0 if v is None else v for v in parsed)
        r, g, b = lab_to_rgb(light, a, b)
        hex_color = f"#{r:02x}{g:02x}{b:02x}"
        return hex_color if alpha == 1.0 else (hex_color, alpha)
    if lower.endswith(")") and lower.startswith("lch("):
        # 段6fd: lch()、段6fq: lch() の none 成分、段6gx: 相対色構文（from …）。
        # lab() の極座標形式。空白区切り（と / のアルファ）だけを受け付ける。カンマ区切りは無効。
        body = value[value.index("(") + 1:-1].strip()
        if not body:
            return None
        sides = _split_top_level_slash(body)
        if sides is None:
            return None
        if len(sides) <= 2:
            head_tokens = _split_top_level_ws(sides[0])
            if head_tokens is None:
                return None
            if head_tokens and head_tokens[0].lower() == "from":
                return _parse_relative_lch_css_color(value, sides, head_tokens, current_color=current_color, scheme=scheme, profiles=profiles)
        parsed = _parse_absolute_lch(sides)
        if parsed is None:
            return None
        # 段6fq: 直接描画では欠落成分を 0（色相は 0 度）として変換する。
        l_val, c_val, hue, alpha = (0.0 if v is None else v for v in parsed)
        radians = math.radians(hue)
        r, g, b = lab_to_rgb(l_val, c_val * math.cos(radians), c_val * math.sin(radians))
        hex_color = f"#{r:02x}{g:02x}{b:02x}"
        return hex_color if alpha == 1.0 else (hex_color, alpha)
    if lower.endswith(")") and lower.startswith("oklab("):
        # 段6fe: oklab()、段6gy: 相対色構文（from …）。空白区切り（と / のアルファ）だけを受け付ける。カンマ区切りは無効。
        body = value[value.index("(") + 1:-1].strip()
        if not body:
            return None
        sides = _split_top_level_slash(body)
        if sides is None:
            return None
        if len(sides) <= 2:
            head_tokens = _split_top_level_ws(sides[0])
            if head_tokens is None:
                return None
            if head_tokens and head_tokens[0].lower() == "from":
                return _parse_relative_oklab_css_color(value, sides, head_tokens, current_color=current_color, scheme=scheme, profiles=profiles)
        parsed = _parse_absolute_oklab(sides)
        if parsed is None:
            return None
        # 段6fr: 直接描画では欠落成分を 0 にする。アルファ省略時は従来どおり不透明。
        l_val, a_val, b_val, alpha = (0.0 if v is None else v for v in parsed)
        r, g, b = oklab_to_rgb(l_val, a_val, b_val)
        hex_color = f"#{r:02x}{g:02x}{b:02x}"
        return hex_color if alpha == 1.0 else (hex_color, alpha)
    if lower.endswith(")") and lower.startswith("oklch("):
        # 段6ff: oklch()（oklab() の極座標形式）、段6gz: 相対色構文（from …）。空白区切り（と / のアルファ）だけを受け付ける。カンマ区切りは無効。
        body = value[value.index("(") + 1:-1].strip()
        if not body:
            return None
        sides = _split_top_level_slash(body)
        if sides is None:
            return None
        if len(sides) <= 2:
            head_tokens = _split_top_level_ws(sides[0])
            if head_tokens is None:
                return None
            if head_tokens and head_tokens[0].lower() == "from":
                return _parse_relative_oklch_css_color(value, sides, head_tokens, current_color=current_color, scheme=scheme, profiles=profiles)
        parsed = _parse_absolute_lch(sides, oklch=True)
        if parsed is None:
            return None
        # 直接描画では欠落成分を 0 として変換する。
        l_val, c_val, hue, alpha = (0.0 if v is None else v for v in parsed)
        radians = math.radians(hue)
        r, g, b = oklab_to_rgb(l_val, c_val * math.cos(radians), c_val * math.sin(radians))
        hex_color = f"#{r:02x}{g:02x}{b:02x}"
        return hex_color if alpha == 1.0 else (hex_color, alpha)
    if lower.endswith(")") and lower.startswith("color("):
        # 段6fg: color(srgb r g b) / color(srgb r g b / alpha)。
        # 段6fh: color(srgb-linear r g b) / color(srgb-linear r g b / alpha) を追加。
        # 段6fi: color(display-p3 r g b) / color(display-p3 r g b / alpha) を追加。
        # 段6fj: color(a98-rgb r g b) / color(a98-rgb r g b / alpha) を追加。
        # 段6fk: prophoto-rgb を追加。
        # 段6fl: rec2020 を追加。
        # 段6fm: xyz（xyz-d65 の別名）を追加。
        # 段6fn: xyz-d50 を追加。
        # 段6fo: xyz-d65 を追加。
        # 段6fw: 定義済み色空間すべてで各成分・アルファの欠落成分 none を受け付け、
        # 直接描画では 0 として扱う。
        # 段6ha: 相対色構文 color(from <origin> <space> c0 c1 c2 [ / alpha ]) を追加。
        body = value[value.index("(") + 1:-1].strip()
        if not body:
            return None
        sides = _split_top_level_slash(body)
        if sides is None:
            return None
        if len(sides) <= 2:
            head_tokens = _split_top_level_ws(sides[0])
            if head_tokens is None:
                return None
            if head_tokens and head_tokens[0].lower() == "from":
                return _parse_relative_color_css_color(value, sides, head_tokens, current_color=current_color, scheme=scheme, profiles=profiles)
        parsed = _parse_absolute_color(sides)
        if parsed is None:
            return None
        space, channels, alpha = parsed
        # 段6fw: 直接描画では欠落成分を 0 にする。
        raw_channels = [0.0 if c is None else c for c in channels]
        if alpha is None:
            alpha = 0.0
        if space == "srgb-linear":
            r, g, b = _linear_srgb_to_rgb(*raw_channels)
        elif space == "display-p3-linear":
            r, g, b = _predefined_rgb_to_rgb(raw_channels, _P3_TO_SRGB_ROWS, _xyz_identity, 1.0)
        elif space == "display-p3":
            r, g, b = _display_p3_to_rgb(*raw_channels)
        elif space == "a98-rgb":
            r, g, b = _a98_rgb_to_rgb(*raw_channels)
        elif space == "prophoto-rgb":
            r, g, b = _predefined_rgb_to_rgb(
                raw_channels, _PROPHOTO_TO_SRGB_ROWS, _prophoto_to_linear, _PROPHOTO_GAMMA
            )
        elif space == "rec2020":
            r, g, b = _predefined_rgb_to_rgb(
                raw_channels, _REC2020_TO_SRGB_ROWS, _rec2020_to_linear, _REC2020_EXPONENT
            )
        elif space == "xyz":
            r, g, b = _predefined_rgb_to_rgb(raw_channels, _XYZ65_TO_SRGB_ROWS, _xyz_identity, 1.0)
        elif space == "xyz-d50":
            r, g, b = _predefined_rgb_to_rgb(raw_channels, _XYZ50_TO_SRGB_ROWS, _xyz_identity, 1.0)
        else:
            # 最終 RGB 成分は 0〜1 に切り詰めて 0〜255 に丸める（ガマット外の既存方針と同じ）。
            r, g, b = (_srgb_float_to_byte(c) for c in raw_channels)
        hex_color = f"#{r:02x}{g:02x}{b:02x}"
        return hex_color if alpha == 1.0 else (hex_color, alpha)
    if lower.endswith(")") and lower.startswith("color-mix("):
        return _parse_color_mix(value, current_color, scheme, profiles=profiles)


def _split_top_level_comma(text):
    parts = []
    start = depth = 0
    for i, ch in enumerate(text):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth < 0:
                return None
        elif not depth and ch == ",":
            parts.append(text[start:i].strip())
            start = i + 1
    if depth != 0:
        return None
    parts.append(text[start:].strip())
    return parts


def _has_top_level_comma(text):
    depth = 0
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth < 0:
                return False
        elif not depth and ch == ",":
            return True
    return False


def _split_top_level_ws(text):
    tokens = []
    start = depth = 0
    for i, ch in enumerate(text):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth < 0:
                return None
        elif not depth and ch.isspace():
            if start < i:
                tokens.append(text[start:i])
            start = i + 1
    if depth != 0:
        return None
    if start < len(text):
        tokens.append(text[start:])
    return tokens


def _split_top_level_slash(text):
    parts = []
    start = depth = 0
    for i, ch in enumerate(text):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth < 0:
                return None
        elif not depth and ch == "/":
            parts.append(text[start:i].strip())
            start = i + 1
    if depth != 0:
        return None
    parts.append(text[start:].strip())
    return parts


_REL_RGB_CALC_NUM = re.compile(r"([+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?)(%|[A-Za-z_][A-Za-z0-9_-]*)?")
_REL_RGB_CALC_IDENT = re.compile(r"(?:--|-?[^\W\d])[\w-]*")
_COLOR_CALC_CONSTANTS = {"pi": math.pi, "e": math.e, "infinity": math.inf, "-infinity": -math.inf, "nan": math.nan}


_ANGLE_UNITS = ("deg", "grad", "rad", "turn")


_ABSOLUTE_COLOR_SPACES = (
    "srgb", "srgb-linear", "display-p3", "display-p3-linear", "a98-rgb", "prophoto-rgb", "rec2020", "xyz", "xyz-d50",
)


_COLOR_MATH_FUNCTIONS = (
    "calc", "min", "max", "clamp",
    "sin", "cos", "tan", "asin", "acos", "atan", "atan2",
    "pow", "sqrt", "hypot", "log", "exp",
    "abs", "sign",
    "round", "mod", "rem",
)
_ROUNDING_STRATEGIES = ("nearest", "up", "down", "to-zero")


def _split_color_math_token(token):
    if not token.endswith(")"):
        return None
    lower = token.lower()
    for name in _COLOR_MATH_FUNCTIONS:
        prefix = name + "("
        if lower.startswith(prefix):
            return name, token[len(prefix):-1]
    return None


def _parse_absolute_color(sides, profiles=None, raw_custom=False):
    # 段6hi・6hm: 絶対 color() の3成分とアルファで calc()・min()・max()・clamp() を受け付ける。
    # 戻り値は (色空間, [c0, c1, c2], アルファ) で、None は欠落。xyz-d65 は xyz にそろえる。
    if len(sides) > 2 or any(_has_top_level_comma(side) for side in sides):
        return None
    tokens = _split_top_level_ws(sides[0])
    if not tokens or len(tokens) < 2:
        return None
    name = tokens.pop(0)
    space = name.lower()
    convert = None
    invalid_profile = False
    if profiles is not None and name.startswith("--"):
        try:
            key = custom_name(name)
        except ValueError:
            return None
        if key in profiles:
            convert = profiles[key][1]
        elif not isinstance(profiles, ColorProfiles) or profiles.overflow or key in profiles.rejected:
            return None
        # 段6js: 未定義名も禁止クラスと同じく、構文検証後に不透明な黒にする。
        if convert is None:
            invalid_profile = True
        else:
            space = name if raw_custom else "xyz-d50"
    if space == "xyz-d65":
        space = "xyz"
    if not invalid_profile and not (raw_custom and convert is not None) and space not in _ABSOLUTE_COLOR_SPACES:
        return None
    if len(sides) == 2:
        alpha = _split_top_level_ws(sides[1])
        if not alpha or len(alpha) != 1:
            return None
    else:
        alpha = []
    # 段6ij・6ik: カスタム色は CSS Color 5 §5 どおり、不足した成分を 0 とし、余りは検証して無視する。
    count = len(tokens)
    if convert is None and not invalid_profile and count != 3:
        return None
    tokens += alpha[:1]

    values = []
    for index, token in enumerate(tokens):
        if token.lower() == "none":
            values.append(None)
            continue
        math_fn = _split_color_math_token(token)
        if math_fn is not None:
            result = _eval_color_calc(
                math_fn[1], {}, (), basis=1.0, unbounded=index < count, strict_tokens=True, fn=math_fn[0]
            )
            if result is None:
                return None
            value, percent = result[1], result[0] == "p"
        else:
            match = RGB_COMPONENT.fullmatch(token)
            if not match:
                return None
            value, percent = float(match[1]), match[2]
        # 100% = 1.0。色成分は範囲外も保持し、アルファだけ [0, 1] に収める。
        if percent:
            value /= 100.0
        if not math.isfinite(value):
            return None
        if index == count:
            value = max(0.0, min(1.0, value))
        values.append(value)
    if invalid_profile:
        # 段6jr: CSS Color 4 §10.1・Color 5 §5.1/§5.3。禁止クラス参照は無効色で、使用値は不透明な黒。
        return "srgb", [0.0, 0.0, 0.0], 1.0
    components = values[:count]
    if convert:
        channels = getattr(convert, "channels", 3)
        components = (components + [0.0] * channels)[:channels]
        if not raw_custom:
            try:
                components = convert([v or 0 for v in components])
            except (ValueError, OverflowError):
                return None
    return space, components, values[count] if len(values) > count else 1.0


def _parse_absolute_rgb(sides):
    # 段6hb: calc 内の除算・空白は区切りにせず、旧文法では評価後の型を比較する。
    if len(sides) > 2:
        return None
    legacy = _has_top_level_comma(sides[0])
    if legacy:
        if len(sides) != 1:
            return None
        tokens = _split_top_level_comma(sides[0])
        if not tokens or len(tokens) not in (3, 4):
            return None
    else:
        tokens = _split_top_level_ws(sides[0])
        if not tokens or len(tokens) != 3:
            return None
        if len(sides) == 2:
            tokens.append(sides[1])

    values = []
    kinds = set()
    for index, token in enumerate(tokens):
        limit = 255 if index < 3 else 1
        if not legacy and token.lower() == "none":
            values.append(None)
            continue
        math_fn = _split_color_math_token(token)
        if math_fn is not None:
            result = _eval_color_calc(
                math_fn[1], {}, (), basis=limit, strict_tokens=True, fn=math_fn[0]
            )
            if result is None:
                return None
            percent = result[0] == "p"
            value = result[1]
            if percent:
                value = min(100.0, max(0.0, value)) * limit / 100
            if not math.isfinite(value):
                return None
            value = max(0.0, min(float(limit), value))
        else:
            parsed = parse_rgb_component(token, limit)
            if parsed is None:
                return None
            value, percent = parsed
        values.append(value)
        if index < 3:
            kinds.add(percent)
    if legacy and len(kinds) > 1:
        return None
    return values[:3], values[3] if len(values) == 4 else 1.0


def _parse_absolute_hsl(sides, computed=False):
    # 段6hc: 絶対 hsl()/hsla() の4位置で calc() を受け付ける。評価後は直値と同じ範囲へそろえる。
    # 戻り値は (色相, 彩度, 明度, アルファ) で、None は欠落。computed=True は混合結果の読み直し。
    if len(sides) > 2:
        return None
    legacy = _has_top_level_comma(sides[0])
    if legacy:
        if len(sides) != 1:
            return None
        tokens = _split_top_level_comma(sides[0])
        if not tokens or len(tokens) not in (3, 4):
            return None
    else:
        tokens = _split_top_level_ws(sides[0])
        if not tokens or len(tokens) != 3:
            return None
        if len(sides) == 2:
            tokens.append(sides[1].strip())

    values = []
    for index, token in enumerate(tokens):
        is_hue = index == 0
        limit = 1 if index == 3 else 100
        if not legacy and token.lower() == "none":
            values.append(None)
            continue
        math_fn = _split_color_math_token(token)
        if math_fn is not None:
            result = _eval_color_calc(
                math_fn[1], {}, (), allow_pct=not is_hue, allow_angle=is_hue,
                basis=limit, strict_tokens=True, fn=math_fn[0]
            )
            if result is None:
                return None
            kind, value = result[0], result[1]
            if not math.isfinite(value):
                return None
            percent = kind == "p"
            if is_hue:
                value %= 360.0
                value = 0.0 if value >= 360.0 else value
            else:
                if percent:
                    value = min(100.0, max(0.0, value)) * limit / 100
                value = max(0.0, min(float(limit), value))
        elif is_hue:
            value = parse_hue_component(token)
            if value is None:
                return None
            percent = False
        else:
            parsed = parse_rgb_component(token, limit)
            if parsed is None:
                return None
            value, percent = parsed
            if computed and index in (1, 2):
                value = float(token)
        # 旧文法の彩度・明度は百分率だけ。
        if legacy and index in (1, 2) and not percent:
            return None
        values.append(value)
    return values[0], values[1], values[2], values[3] if len(values) == 4 else 1.0


def _parse_absolute_lab(sides, computed=False):
    # 段6he: 欠落成分は補間・相対色のために None のまま返す。
    if len(sides) > 2 or any(_has_top_level_comma(side) for side in sides):
        return None
    tokens = _split_top_level_ws(sides[0])
    if not tokens or len(tokens) != 3:
        return None
    if len(sides) == 2:
        alpha = _split_top_level_ws(sides[1])
        if not alpha or len(alpha) != 1:
            return None
        tokens.append(alpha[0])

    values = []
    for index, token in enumerate(tokens):
        if token.lower() == "none":
            values.append(None)
            continue
        math_fn = _split_color_math_token(token)
        if math_fn is not None:
            result = _eval_color_calc(
                math_fn[1], {}, (), basis=(100, 125, 125, 1)[index], unbounded=index in (1, 2),
                strict_tokens=True, fn=math_fn[0]
            )
            if result is None:
                return None
            value, percent = result[1], result[0] == "p"
        else:
            match = RGB_COMPONENT.fullmatch(token)
            if not match:
                return None
            value, percent = float(match[1]), match[2]
        if percent:
            # L は 100% = 100。a・b は ±125 を超えても保持する。
            if index in (1, 2):
                value *= 1.25
            elif index == 3:
                value /= 100.0
        if not math.isfinite(value):
            return None
        # 内側の color-mix() の計算結果を読み直すときだけ L を保持する。
        if index == 0 and not computed:
            value = max(0.0, min(100.0, value))
        elif index == 3:
            value = max(0.0, min(1.0, value))
        values.append(value)
    return values[0], values[1], values[2], values[3] if len(values) == 4 else 1.0


def _parse_absolute_lch(sides, computed=False, *, oklch=False):
    # 段6hf・6hh: 絶対 lch()・oklch() の4位置で calc() を受け付ける。
    # 戻り値は (明度, 彩度, 色相(度), アルファ) で、欠落成分は補間・相対色のために None のまま返す。
    if len(sides) > 2 or any(_has_top_level_comma(side) for side in sides):
        return None
    tokens = _split_top_level_ws(sides[0])
    if not tokens or len(tokens) != 3:
        return None
    if len(sides) == 2:
        alpha = _split_top_level_ws(sides[1])
        if not alpha or len(alpha) != 1:
            return None
        tokens.append(alpha[0])

    values = []
    for index, token in enumerate(tokens):
        is_hue = index == 2
        if token.lower() == "none":
            values.append(None)
            continue
        math_fn = _split_color_math_token(token)
        if math_fn is not None:
            result = _eval_color_calc(
                math_fn[1], {}, (), allow_pct=not is_hue, allow_angle=is_hue,
                basis=((1, 0.4, None, 1) if oklch else (100, 150, None, 1))[index],
                unbounded=index == 1, strict_tokens=True, fn=math_fn[0]
            )
            if result is None:
                return None
            value, percent = result[1], result[0] == "p"
        elif is_hue:
            value, percent = parse_hue_component(token), False
            if value is None:
                return None
        else:
            match = RGB_COMPONENT.fullmatch(token)
            if not match:
                return None
            value, percent = float(match[1]), match[2]
        if percent:
            # 100% の L, C は LCH で 100, 150、OkLCh で 1, 0.4。
            if index == 1:
                value *= 0.004 if oklch else 1.5
            elif index == 3 or (oklch and index == 0):
                value /= 100.0
        if not math.isfinite(value):
            return None
        # 内側の color-mix() の計算結果を読み直すときだけ L を保持する。
        if index == 0 and not computed:
            value = max(0.0, min(1.0 if oklch else 100.0, value))
        elif index == 1:
            value = max(0.0, value)
        elif is_hue:
            value %= 360.0
            value = 0.0 if value >= 360.0 else value
        elif index == 3:
            value = max(0.0, min(1.0, value))
        values.append(value)
    return values[0], values[1], values[2], values[3] if len(values) == 4 else 1.0


def _parse_absolute_oklab(sides, computed=False):
    # 段6hg: 絶対 oklab() の4位置で calc() を受け付ける。
    # 戻り値は (明度, a, b, アルファ) で、欠落成分は補間・相対色のために None のまま返す。
    if len(sides) > 2 or any(_has_top_level_comma(side) for side in sides):
        return None
    tokens = _split_top_level_ws(sides[0])
    if not tokens or len(tokens) != 3:
        return None
    if len(sides) == 2:
        alpha = _split_top_level_ws(sides[1])
        if not alpha or len(alpha) != 1:
            return None
        tokens.append(alpha[0])

    values = []
    for index, token in enumerate(tokens):
        if token.lower() == "none":
            values.append(None)
            continue
        math_fn = _split_color_math_token(token)
        if math_fn is not None:
            result = _eval_color_calc(
                math_fn[1], {}, (), basis=(1, 0.4, 0.4, 1)[index], unbounded=index in (1, 2),
                strict_tokens=True, fn=math_fn[0]
            )
            if result is None:
                return None
            value, percent = result[1], result[0] == "p"
        else:
            match = RGB_COMPONENT.fullmatch(token)
            if not match:
                return None
            value, percent = float(match[1]), match[2]
        if percent:
            # L は 100% = 1.0、a・b は ±100% = ±0.4（範囲外も保持）、アルファは 100% = 1.0。
            if index in (1, 2):
                value *= 0.004
            else:
                value /= 100.0
        if not math.isfinite(value):
            return None
        # 内側の color-mix() の計算結果を読み直すときだけ L を保持する。
        if index == 0 and not computed:
            value = max(0.0, min(1.0, value))
        elif index == 3:
            value = max(0.0, min(1.0, value))
        values.append(value)
    return values[0], values[1], values[2], values[3] if len(values) == 4 else 1.0


def _parse_absolute_hwb(sides):
    # 段6hd: 絶対 hwb() の4位置で calc() を受け付ける。
    # CSS Color 4 §8 に旧来のカンマ区切り形式と hwba() は無いので、空白区切り（と / のアルファ）のみ。
    # 戻り値は (色相, 白み(0〜100規模), 黒み(0〜100規模), アルファ) で、None は欠落。
    # 白み・黒みは直値と同じく範囲外を切り詰めず保持する。
    if len(sides) > 2:
        return None
    if any(_has_top_level_comma(side) for side in sides):
        return None
    tokens = _split_top_level_ws(sides[0])
    if not tokens or len(tokens) != 3:
        return None
    if len(sides) == 2:
        alpha_tokens = _split_top_level_ws(sides[1])
        if not alpha_tokens or len(alpha_tokens) != 1:
            return None
        tokens.append(alpha_tokens[0])

    values = []
    for index, token in enumerate(tokens):
        if token.lower() == "none":
            values.append(None)
            continue
        is_hue = index == 0
        is_alpha = index == 3
        math_fn = _split_color_math_token(token)
        if math_fn is not None:
            result = _eval_color_calc(
                math_fn[1], {}, (), allow_pct=not is_hue, allow_angle=is_hue,
                basis=1 if is_alpha else 100, strict_tokens=True, fn=math_fn[0]
            )
            if result is None:
                return None
            kind, value = result[0], result[1]
            if not math.isfinite(value):
                return None
            if is_hue:
                value %= 360.0
                value = 0.0 if value >= 360.0 else value
            elif is_alpha:
                if kind == "p":
                    value = value / 100.0
                value = max(0.0, min(1.0, value))
            # 白み・黒み: 百分率でも数値でも 100 が 100%（§8）。範囲外は切り詰めない。
        elif is_hue:
            value = parse_hue_component(token)
            if value is None:
                return None
        elif is_alpha:
            parsed = parse_rgb_component(token, 1)
            if parsed is None:
                return None
            value = parsed[0]
        else:
            match = RGB_COMPONENT.fullmatch(token)
            if not match:
                return None
            value = float(match[1])
            if not math.isfinite(value):
                return None
        values.append(value)
    return values[0], values[1], values[2], values[3] if len(values) == 4 else 1.0


def _css_min(a, b):
    if math.isnan(a) or math.isnan(b):
        return math.nan
    if a == 0.0 and b == 0.0:
        return -0.0 if (math.copysign(1.0, a) < 0 or math.copysign(1.0, b) < 0) else 0.0
    return a if a < b else b


def _css_max(a, b):
    if math.isnan(a) or math.isnan(b):
        return math.nan
    if a == 0.0 and b == 0.0:
        return 0.0 if (math.copysign(1.0, a) > 0 or math.copysign(1.0, b) > 0) else -0.0
    return a if a > b else b


def _eval_log(value, base=math.e):
    # CSS Values 4 §10.5.1: 真数の特殊値は底が 1 未満でも同じ。
    if math.isnan(value) or math.isnan(base) or value < 0 or base < 0 or base == 1:
        return math.nan
    if value == 0:
        return -math.inf
    if value == 1:
        return 0.0
    if math.isinf(value):
        return math.inf
    # 底 0 は底の変換式で ln(±0) = -∞ とする。
    return math.log(value) / (-math.inf if base == 0 else math.log(base))


def _eval_relative_color_calc(
    expr_body, keywords, allowed_keywords, max_value, allow_pct=True, allow_angle=False, unbounded=False, fn="calc"
):
    result = _eval_color_calc(
        expr_body, keywords, allowed_keywords, allow_pct, allow_angle,
        basis=max_value, unbounded=unbounded, fn=fn,
    )
    if result is None:
        return None
    return result[1] * (max_value / 100.0) if result[0] == "p" else result[1]


def _eval_trig_angle_deg(name, deg):
    # CSS Values 4 §10.4・§10.4.1: 度単位の特殊角・漸近線と非有限値を扱う。
    if not math.isfinite(deg):
        return math.nan
    rem = deg % 360.0
    if name == "sin":
        if deg == 0.0:
            return deg
        if rem == 0.0 or rem == 180.0:
            return 0.0
        if rem == 90.0:
            return 1.0
        if rem == 270.0:
            return -1.0
        if rem == 30.0 or rem == 150.0:
            return 0.5
        if rem == 210.0 or rem == 330.0:
            return -0.5
        return math.sin(math.radians(rem))
    if name == "cos":
        if rem == 0.0:
            return 1.0
        if rem == 90.0 or rem == 270.0:
            return 0.0
        if rem == 180.0:
            return -1.0
        if rem == 60.0 or rem == 300.0:
            return 0.5
        if rem == 120.0 or rem == 240.0:
            return -0.5
        return math.cos(math.radians(rem))
    if deg == 0.0:
        return deg
    if rem == 0.0 or rem == 180.0:
        return 0.0
    if rem == 90.0:
        return math.inf
    if rem == 270.0:
        return -math.inf
    if rem == 45.0 or rem == 225.0:
        return 1.0
    if rem == 135.0 or rem == 315.0:
        return -1.0
    return math.tan(math.radians(rem))


def _eval_trig_rad(name, rad):
    if not math.isfinite(rad):
        return math.nan
    if name == "sin":
        return math.sin(rad)
    if name == "cos":
        return math.cos(rad)
    return math.tan(rad)


def _is_odd_integer(val):
    return math.isfinite(val) and abs(val) < 9007199254740992.0 and val.is_integer() and int(val) % 2 != 0


def _eval_pow(base, exp):
    # CSS Values 4 §10.5・§10.5.1・§10.9.1: いずれかの引数が NaN なら NaN、他は IEEE 754 準拠。
    if math.isnan(base) or math.isnan(exp):
        return math.nan
    if base == 0.0 and exp < 0.0:
        if math.copysign(1.0, base) < 0.0 and _is_odd_integer(exp):
            return -math.inf
        return math.inf
    try:
        return math.pow(base, exp)
    except ValueError:
        return math.nan
    except OverflowError:
        return -math.inf if (base < 0.0 and _is_odd_integer(exp)) else math.inf


def _eval_sqrt(val):
    # CSS Values 4 §10.5・§10.5.1・§10.9.1: 負数（-∞ 含む）は NaN、-0 は -0、+∞ は +∞。
    if math.isnan(val) or val < 0.0:
        return math.nan
    return math.sqrt(val)


def _step_remainder(a, b):
    # 有限の a と 0 でない有限の b の余り。符号は a に従う。0.3 と 0.1 のような10進小数の
    # 二進誤差は、a の数 ulp 以内（間隔の 1e-9 倍まで）なら整数倍とみなす。
    step = abs(b)
    r = math.fmod(a, step)
    slack = min(4 * math.ulp(a), step * 1e-9)
    if abs(r) <= slack or step - abs(r) <= slack:
        return math.copysign(0.0, a), slack
    return r, slack


def _eval_round(strategy, a, b):
    # CSS Values 4 §10.3・§10.3.1: 下側の 0 は +0、上側の 0 は -0。
    if math.isnan(a) or math.isnan(b) or b == 0.0 or (math.isinf(a) and math.isinf(b)):
        return math.nan
    if math.isinf(a):
        return a
    if math.isinf(b):
        negative = math.copysign(1.0, a) < 0
        if strategy == "up" and a > 0:
            return math.inf
        if strategy == "down" and a < 0:
            return -math.inf
        if strategy in ("up", "down") and a != 0.0:
            return -0.0 if strategy == "up" else 0.0
        return -0.0 if negative else 0.0
    r, slack = _step_remainder(a, b)
    if r == 0.0:
        return a
    step = abs(b)
    toward = a - r if abs(a) > abs(r) else math.copysign(0.0, a)
    away = toward + math.copysign(step, a)
    lower, upper = (toward, away) if a > 0 else (away, toward)
    if strategy == "up":
        return upper
    if strategy == "down":
        return lower
    if strategy == "to-zero":
        return toward
    if abs(2 * abs(r) - step) <= 2 * slack:
        return upper
    return toward if 2 * abs(r) < step else away


def _eval_mod_rem(name, a, b):
    # CSS Values 4 §10.3・§10.3.1: mod() の符号は除数、rem() の符号は被除数に従う。
    if math.isnan(a) or math.isnan(b) or b == 0.0 or math.isinf(a):
        return math.nan
    opposite = math.copysign(1.0, a) != math.copysign(1.0, b)
    if math.isinf(b):
        return math.nan if name == "mod" and opposite else a
    r, _ = _step_remainder(a, b)
    if name == "rem":
        return r
    if r == 0.0:
        return math.copysign(0.0, b)
    return r + b if (r < 0) != (b < 0) else r


def _eval_color_calc(
    expr_body, keywords, allowed_keywords, allow_pct=True, allow_angle=False, *, basis, unbounded=False,
    strict_tokens=False, mixed_percent=True, fn="calc",
):
    # CSS Color 5 §4.1〜§4.2 / CSS Values 4 §10.2〜§10.6, §10.9: 成分キーワードはすべて数値型。
    # 段6hk: 数値と百分率の加減算のみ、出力成分の基準による拡張を行う。
    # 段6hm: min()・max()・clamp() を同じ評価器で処理する。
    # 段6hv: sin()・cos()・tan()・asin()・acos()・atan()・atan2() を同じ評価器へ接続する。
    # 段6hy: abs()・sign() を同じ評価器へ接続する。
    # 段6ib: pow()・sqrt() を同じ評価器へ接続する。
    # 段6id: round()・mod()・rem() を同じ評価器へ接続する。
    tokens, i, n = [], 0, len(expr_body)
    while i < n:
        ch = expr_body[i]
        if ch.isspace():
            i += 1
            continue
        if len(tokens) > MAX_CALC_TOKENS or (strict_tokens and len(tokens) == MAX_CALC_TOKENS):
            return None
        lower_rest = expr_body[i:i + 6].lower()
        if lower_rest.startswith("calc("):
            tokens.append(("(",))
            i += 5
            continue
        fn_matched = None
        for fn_name in _COLOR_MATH_FUNCTIONS[1:]:
            prefix = fn_name + "("
            if lower_rest.startswith(prefix):
                fn_matched = fn_name
                i += len(prefix)
                break
        if fn_matched is not None:
            tokens.append(("fn", fn_matched))
            continue
        if ch in "(),*/":
            tokens.append((ch,))
            i += 1
        elif ch in "+-" and tokens and tokens[-1][0] not in ("(", ",", "fn", "+", "-", "*", "/"):
            if not (expr_body[i - 1].isspace() and i + 1 < n and expr_body[i + 1].isspace()):
                return None
            tokens.append((ch,))
            i += 1
        elif ch.isdigit() or ch in ".+" or (ch == "-" and not _REL_RGB_CALC_IDENT.match(expr_body, i)):
            match = _REL_RGB_CALC_NUM.match(expr_body, i)
            if not match:
                return None
            unit = None if match[2] is None else match[2].lower()
            value = float(match[1]) or 0.0  # リテラルの -0 は正のゼロ。
            if unit is None:
                kind = "n"
            elif unit == "%":
                # 段6hw: 除算や atan2() でも percent hint は残る。
                # 百分率を許さない色相では入れ子の深さによらず不適合。
                if not allow_pct:
                    return None
                kind = "p"
            elif unit in _ANGLE_UNITS:
                if unit == "grad":
                    value *= 0.9
                elif unit == "rad":
                    value = math.degrees(value)
                elif unit == "turn":
                    value *= 360.0
                kind = "a"
            else:
                return None
            tokens.append(("num", value, kind))
            i = match.end()
        else:
            match = _REL_RGB_CALC_IDENT.match(expr_body, i)
            if not match:
                return None
            ident = match[0].lower()
            # 丸め戦略は round( の直後だけで有効。
            if ident in _ROUNDING_STRATEGIES and (
                    tokens[-1] == ("fn", "round") if tokens else fn == "round"):
                tokens.append(("strategy", ident))
                i = match.end()
                continue
            if ident in _COLOR_CALC_CONSTANTS:
                tokens.append(("num", _COLOR_CALC_CONSTANTS[ident], "n"))
                i = match.end()
                continue
            if ident == "none":
                tokens.append(("none",))
                i = match.end()
                continue
            if ident not in allowed_keywords:
                return None
            # CSS Color 5 §4.4: 計算式中の欠落成分は 0 として扱う。
            kw_val = keywords[ident]
            tokens.append(("num", 0.0 if kw_val is None else kw_val, "n"))
            i = match.end()
    if not tokens:
        return None
    pos = 0
    can_mix_pct = allow_pct and mixed_percent and basis is not None

    def peek():
        return tokens[pos][0] if pos < len(tokens) else None

    def unify_args(args):
        kinds = {k for k, _ in args}
        if len(kinds) == 1:
            kind = next(iter(kinds))
            return kind, [v for _, v in args]
        if not can_mix_pct or kinds != {"n", "p"}:
            return None
        return "n", [v / 100.0 * basis if k == "p" else v for k, v in args]

    def eval_math_fn(name, depth, require_close):
        nonlocal pos
        if depth > MAX_CALC_DEPTH:
            return None
        if name == "sqrt":
            arg = expr(depth)
            if arg is None or arg[0] != "n":
                return None
            if require_close:
                if peek() != ")":
                    return None
                pos += 1
            elif pos != len(tokens):
                return None
            return "n", _eval_sqrt(arg[1])
        if name == "pow":
            arg0 = expr(depth)
            if arg0 is None or arg0[0] != "n" or peek() != ",":
                return None
            pos += 1
            arg1 = expr(depth)
            if arg1 is None or arg1[0] != "n":
                return None
            if require_close:
                if peek() != ")":
                    return None
                pos += 1
            elif pos != len(tokens):
                return None
            return "n", _eval_pow(arg0[1], arg1[1])
        if name in ("abs", "sign"):
            arg = expr(depth)
            if arg is None:
                return None
            if require_close:
                if peek() != ")":
                    return None
                pos += 1
            elif pos != len(tokens):
                return None
            kind, val = arg
            if name == "abs":
                return kind, abs(val)
            if math.isnan(val):
                return "n", math.nan
            if val == 0.0:
                return "n", val
            return "n", 1.0 if val > 0.0 else -1.0
        if name in ("sin", "cos", "tan"):
            arg = expr(depth)
            if arg is None or arg[0] not in ("n", "a"):
                return None
            if require_close:
                if peek() != ")":
                    return None
                pos += 1
            elif pos != len(tokens):
                return None
            val = _eval_trig_angle_deg(name, arg[1]) if arg[0] == "a" else _eval_trig_rad(name, arg[1])
            return "n", val
        if name in ("asin", "acos", "atan"):
            arg = expr(depth)
            if arg is None or arg[0] != "n":
                return None
            if require_close:
                if peek() != ")":
                    return None
                pos += 1
            elif pos != len(tokens):
                return None
            val = arg[1]
            if name == "atan":
                return "a", math.nan if math.isnan(val) else math.degrees(math.atan(val))
            if math.isnan(val) or val < -1.0 or val > 1.0:
                return "a", math.nan
            return "a", math.degrees(math.asin(val) if name == "asin" else math.acos(val))
        if name == "atan2":
            arg0 = expr(depth)
            if arg0 is None or peek() != ",":
                return None
            pos += 1
            arg1 = expr(depth)
            if arg1 is None or arg0[0] != arg1[0]:
                return None
            if require_close:
                if peek() != ")":
                    return None
                pos += 1
            elif pos != len(tokens):
                return None
            return "a", math.degrees(math.atan2(arg0[1], arg1[1]))
        if name == "clamp":
            if peek() == "none":
                pos += 1
                if peek() != ",":
                    return None
                arg0 = "none"
            else:
                arg0 = expr(depth)
                if arg0 is None:
                    return None
            if peek() != ",":
                return None
            pos += 1
            arg1 = expr(depth)
            if arg1 is None or peek() != ",":
                return None
            pos += 1
            if peek() == "none":
                pos += 1
                if (peek() != ")") if require_close else (pos != len(tokens)):
                    return None
                arg2 = "none"
            else:
                arg2 = expr(depth)
                if arg2 is None:
                    return None
                if require_close and peek() != ")":
                    return None
            if require_close:
                pos += 1
            non_none = [a for a in (arg0, arg1, arg2) if a != "none"]
            unified = unify_args(non_none)
            if unified is None:
                return None
            kind, vals = unified
            idx = 0
            min_v = vals[idx] if arg0 != "none" else None
            if arg0 != "none":
                idx += 1
            val = vals[idx]
            idx += 1
            max_v = vals[idx] if arg2 != "none" else None
            if max_v is not None:
                val = _css_min(val, max_v)
            if min_v is not None:
                val = _css_max(min_v, val)
            return kind, val

        strategy = "nearest"
        if name == "round" and peek() == "strategy":
            strategy = tokens[pos][1]
            pos += 1
            if peek() != ",":
                return None
            pos += 1
        args = []
        start = pos
        while True:
            val = expr(depth)
            if val is None:
                return None
            args.append(val)
            if peek() == ",":
                pos += 1
                continue
            break
        if require_close:
            if peek() != ")":
                return None
            pos += 1
        if name in ("log", "exp"):
            if any(kind != "n" for kind, _ in args):
                return None
            if name == "log":
                if len(args) not in (1, 2):
                    return None
                return "n", _eval_log(*(v for _, v in args))
            if len(args) != 1:
                return None
            try:
                return "n", math.exp(args[0][1])
            except OverflowError:
                return "n", math.inf
        if name in ("mod", "rem"):
            # 引数は同じ型に限り、数値と百分率の混在も許さない。
            if len(args) != 2 or args[0][0] != args[1][0]:
                return None
            return args[0][0], _eval_mod_rem(name, args[0][1], args[1][1])
        if name == "round":
            if len(args) == 1:
                # B を省略できるのは A が数値型のときだけ（percent hint があれば不可）。
                if args[0][0] != "n" or any(t[0] == "num" and t[2] == "p" for t in tokens[start:pos]):
                    return None
                args.append(("n", 1.0))
            if len(args) != 2:
                return None
        unified = unify_args(args)
        if unified is None:
            return None
        kind, vals = unified
        if name == "round":
            return kind, _eval_round(strategy, *vals)
        if name == "hypot":
            # math.hypot と異なり、∞ と NaN が混在しても NaN が優先。
            return kind, math.nan if any(map(math.isnan, vals)) else math.hypot(*vals)
        acc = vals[0]
        step = _css_min if name == "min" else _css_max
        for v in vals[1:]:
            acc = step(acc, v)
        return kind, acc

    def expr(depth):
        nonlocal pos
        left = term(depth)
        while left is not None and peek() in ("+", "-"):
            op = tokens[pos][0]
            pos += 1
            right = term(depth)
            if right is None:
                return None
            if left[0] != right[0]:
                if not can_mix_pct or {left[0], right[0]} != {"n", "p"}:
                    return None
                if left[0] == "p":
                    left = ("n", left[1] / 100.0 * basis)
                else:
                    right = ("n", right[1] / 100.0 * basis)
            val = left[1] + right[1] if op == "+" else left[1] - right[1]
            left = (left[0], val)
        return left

    def term(depth):
        nonlocal pos
        left = factor(depth)
        while left is not None and peek() in ("*", "/"):
            op = tokens[pos][0]
            pos += 1
            right = factor(depth)
            if right is None:
                return None
            if op == "*":
                if left[0] != "n" and right[0] != "n":
                    return None
                kind = right[0] if left[0] == "n" else left[0]
                val = left[1] * right[1]
                left = (kind, val)
            else:
                if left[0] == right[0] == "p":
                    kind = "n"  # 百分率の指数が相殺し、成分の基準を掛けない。
                elif right[0] == "n":
                    kind = left[0]
                else:
                    return None
                # Python はゼロ除算で例外を投げる。符号付きゼロの逆数を使い、
                # 0 × ±∞ は NaN として外側の式まで伝播させる。
                val = (left[1] / right[1] if right[1] != 0.0
                       else left[1] * math.copysign(math.inf, right[1]))
                left = (kind, val)
        return left

    def factor(depth):
        nonlocal pos
        if depth > MAX_CALC_DEPTH or pos >= len(tokens):
            return None
        token = tokens[pos]
        if token[0] == "(":
            pos += 1
            value = expr(depth + 1)
            if value is None or peek() != ")":
                return None
            pos += 1
            return value
        if token[0] == "fn":
            pos += 1
            return eval_math_fn(token[1], depth + 1, require_close=True)
        if token[0] == "num":
            pos += 1
            return (token[2], token[1])
        return None

    result = expr(0) if fn == "calc" else eval_math_fn(fn, 0, require_close=False)
    if result is None or pos != len(tokens):
        return None
    kind, value = result
    if (kind == "p" and not allow_pct) or (kind == "a" and not allow_angle):
        return None
    # CSS Values 4 §10.9.1: 最外層でのみ非有限値を解消する。
    scaled = value * (basis / 100.0) if kind == "p" else value
    if value == 0.0 or math.isnan(scaled) or (allow_angle and math.isinf(scaled)):
        return kind, 0.0
    if math.isinf(scaled):
        if unbounded:
            # 無界の軸では変換行列・べき乗に余裕を残す単精度最大値を代用。
            return "n", math.copysign(float.fromhex("0x1.fffffep127"), scaled)
        upper = 100.0 if kind == "p" else basis
        return kind, upper if scaled > 0 else 0.0
    return result


def _parse_relative_rgb_channel(token, keywords, max_value):
    lower = token.lower()
    if lower == "none":
        return True, None
    if lower in ("r", "g", "b", "alpha"):
        return True, keywords[lower]
    math_fn = _split_color_math_token(token)
    if math_fn is not None:
        val = _eval_relative_color_calc(
            math_fn[1], keywords, ("r", "g", "b", "alpha"), max_value,
            allow_pct=True, allow_angle=False, fn=math_fn[0],
        )
        return (False, None) if val is None else (True, val)
    match = RGB_COMPONENT.fullmatch(token)
    if not match:
        return False, None
    raw = float(match[1])
    if not math.isfinite(raw):
        return False, None
    val = raw * (max_value / 100.0) if match[2] else raw
    if not math.isfinite(val):
        return False, None
    return True, val


def _parse_relative_rgb(sides, head_tokens, depth=1, current_color=None, used_current=None, scheme="light", profiles=None):
    if depth > MAX_COLOR_MIX_DEPTH or len(head_tokens) != 5:
        return None
    alpha_token = None
    if len(sides) == 2:
        alpha_tokens = _split_top_level_ws(sides[1])
        if alpha_tokens is None or len(alpha_tokens) != 1:
            return None
        alpha_token = alpha_tokens[0]
    origin_used_current = [False]
    origin = _parse_color_to_srgb(
        head_tokens[1], target="srgb", depth=depth, current_color=current_color, scheme=scheme, used_current=origin_used_current, profiles=profiles
    )
    if origin is None:
        return None
    if origin_used_current[0] and used_current is not None:
        used_current[0] = True
    orig_r, orig_g, orig_b, orig_a = origin
    keywords = {
        "r": None if orig_r is None else orig_r * 255.0,
        "g": None if orig_g is None else orig_g * 255.0,
        "b": None if orig_b is None else orig_b * 255.0,
        "alpha": orig_a,
    }
    channels = []
    for token in head_tokens[2:]:
        ok, val = _parse_relative_rgb_channel(token, keywords, 255.0)
        if not ok:
            return None
        channels.append(val)
    if alpha_token is None:
        alpha = orig_a
    else:
        ok, a_val = _parse_relative_rgb_channel(alpha_token, keywords, 1.0)
        if not ok:
            return None
        alpha = None if a_val is None else max(0.0, min(1.0, a_val))
    return channels[0], channels[1], channels[2], alpha


def _parse_relative_rgb_css_color(value, sides, head_tokens, current_color=None, scheme="light", profiles=None):
    used_current = [False]
    parsed = _parse_relative_rgb(sides, head_tokens, depth=1, current_color=current_color, scheme=scheme, used_current=used_current, profiles=profiles)
    if parsed is None:
        return None
    if current_color is None and used_current[0]:
        return CurrentColorMix(value, profiles)
    r_val, g_val, b_val, alpha = parsed
    r, g, b = (_srgb_float_to_byte(0.0 if c is None else c / 255.0) for c in (r_val, g_val, b_val))
    a_out = 0.0 if alpha is None else alpha
    hex_color = f"#{r:02x}{g:02x}{b:02x}"
    return hex_color if a_out == 1.0 else (hex_color, a_out)


def _parse_relative_polar_channel(
    token, keywords, allowed_keywords, is_hue=False, max_value=100.0, deferred=False, unbounded=False
):
    lower = token.lower()
    if lower == "none":
        return True, None
    if lower in allowed_keywords:
        val = keywords[lower]
        if is_hue and not deferred and val is not None:
            val = val % 360.0
            val = 0.0 if val >= 360.0 else val
        return True, val
    math_fn = _split_color_math_token(token)
    if math_fn is not None:
        val = _eval_relative_color_calc(
            math_fn[1], keywords, allowed_keywords, max_value,
            allow_pct=not is_hue, allow_angle=is_hue, unbounded=unbounded, fn=math_fn[0],
        )
        if val is None:
            return False, None
        if is_hue and not deferred:
            val = val % 360.0
            val = 0.0 if val >= 360.0 else val
        return True, val
    if is_hue:
        hue = parse_hue_component(token)
        return (False, None) if hue is None else (True, hue)
    match = RGB_COMPONENT.fullmatch(token)
    if not match:
        return False, None
    raw = float(match[1])
    if not math.isfinite(raw):
        return False, None
    val = raw * (max_value / 100.0) if match[2] else raw
    if not math.isfinite(val):
        return False, None
    return True, val


def _parse_relative_hsl(sides, head_tokens, depth=1, current_color=None, used_current=None, scheme="light", profiles=None):
    if depth > MAX_COLOR_MIX_DEPTH or len(head_tokens) != 5:
        return None
    alpha_token = None
    if len(sides) == 2:
        alpha_tokens = _split_top_level_ws(sides[1])
        if alpha_tokens is None or len(alpha_tokens) != 1:
            return None
        alpha_token = alpha_tokens[0]
    origin_used_current = [False]
    origin = _parse_color_to_srgb(
        head_tokens[1], target="hsl", depth=depth, current_color=current_color, scheme=scheme, used_current=origin_used_current, profiles=profiles
    )
    if origin is None:
        return None
    if origin_used_current[0] and used_current is not None:
        used_current[0] = True
    deferred = current_color is None and origin_used_current[0]
    # _parse_color_to_srgb(..., target="hsl") の内部順は (L, S, H, alpha)。
    orig_l, orig_s, orig_h, orig_a = origin
    allowed = ("h", "s", "l", "alpha")
    keywords = {"h": orig_h, "s": orig_s, "l": orig_l, "alpha": orig_a}
    ok_h, h_val = _parse_relative_polar_channel(
        head_tokens[2], keywords, allowed, is_hue=True, max_value=None, deferred=deferred
    )
    if not ok_h:
        return None
    ok_s, s_val = _parse_relative_polar_channel(
        head_tokens[3], keywords, allowed, is_hue=False, max_value=100.0, deferred=deferred
    )
    if not ok_s:
        return None
    ok_l, l_val = _parse_relative_polar_channel(
        head_tokens[4], keywords, allowed, is_hue=False, max_value=100.0, deferred=deferred
    )
    if not ok_l:
        return None
    if alpha_token is None:
        alpha = orig_a
    else:
        ok_a, a_val = _parse_relative_polar_channel(
            alpha_token, keywords, allowed, is_hue=False, max_value=1.0, deferred=deferred
        )
        if not ok_a:
            return None
        alpha = None if a_val is None else max(0.0, min(1.0, a_val))
    return h_val, s_val, l_val, alpha


def _parse_relative_hsl_css_color(value, sides, head_tokens, current_color=None, scheme="light", profiles=None):
    used_current = [False]
    parsed = _parse_relative_hsl(sides, head_tokens, depth=1, current_color=current_color, scheme=scheme, used_current=used_current, profiles=profiles)
    if parsed is None:
        return None
    if current_color is None and used_current[0]:
        return CurrentColorMix(value, profiles)
    h_val, s_val, l_val, alpha = parsed
    r_f, g_f, b_f = _hsl_to_srgb_float(
        0.0 if h_val is None else h_val,
        0.0 if s_val is None else s_val,
        0.0 if l_val is None else l_val,
    )
    r, g, b = (_srgb_float_to_byte(c) for c in (r_f, g_f, b_f))
    a_out = 0.0 if alpha is None else alpha
    hex_color = f"#{r:02x}{g:02x}{b:02x}"
    return hex_color if a_out == 1.0 else (hex_color, a_out)


def _parse_relative_hwb(sides, head_tokens, depth=1, current_color=None, used_current=None, scheme="light", profiles=None):
    if depth > MAX_COLOR_MIX_DEPTH or len(head_tokens) != 5:
        return None
    alpha_token = None
    if len(sides) == 2:
        alpha_tokens = _split_top_level_ws(sides[1])
        if alpha_tokens is None or len(alpha_tokens) != 1:
            return None
        alpha_token = alpha_tokens[0]
    origin_used_current = [False]
    origin = _parse_color_to_srgb(
        head_tokens[1], target="hwb", depth=depth, current_color=current_color, scheme=scheme, used_current=origin_used_current, profiles=profiles
    )
    if origin is None:
        return None
    if origin_used_current[0] and used_current is not None:
        used_current[0] = True
    deferred = current_color is None and origin_used_current[0]
    # _parse_color_to_srgb(..., target="hwb") の内部順は (W, B, H, alpha) で W・B は 0〜1 の割合。
    # CSS Color 5 §4.3 では成分キーワード w・b は 100% = 100 相当の数値として解決する。
    orig_w, orig_b, orig_h, orig_a = origin
    w_kw = None if orig_w is None else orig_w * 100.0
    b_kw = None if orig_b is None else orig_b * 100.0
    if (w_kw is not None and not math.isfinite(w_kw)) or (b_kw is not None and not math.isfinite(b_kw)):
        return None
    allowed = ("h", "w", "b", "alpha")
    keywords = {"h": orig_h, "w": w_kw, "b": b_kw, "alpha": orig_a}
    ok_h, h_val = _parse_relative_polar_channel(
        head_tokens[2], keywords, allowed, is_hue=True, max_value=None, deferred=deferred
    )
    if not ok_h:
        return None
    ok_w, w_val = _parse_relative_polar_channel(
        head_tokens[3], keywords, allowed, is_hue=False, max_value=100.0, deferred=deferred
    )
    if not ok_w:
        return None
    ok_b, b_val = _parse_relative_polar_channel(
        head_tokens[4], keywords, allowed, is_hue=False, max_value=100.0, deferred=deferred
    )
    if not ok_b:
        return None
    if alpha_token is None:
        alpha = orig_a
    else:
        ok_a, a_val = _parse_relative_polar_channel(
            alpha_token, keywords, allowed, is_hue=False, max_value=1.0, deferred=deferred
        )
        if not ok_a:
            return None
        alpha = None if a_val is None else max(0.0, min(1.0, a_val))
    return h_val, w_val, b_val, alpha


def _parse_relative_hwb_css_color(value, sides, head_tokens, current_color=None, scheme="light", profiles=None):
    used_current = [False]
    parsed = _parse_relative_hwb(sides, head_tokens, depth=1, current_color=current_color, scheme=scheme, used_current=used_current, profiles=profiles)
    if parsed is None:
        return None
    if current_color is None and used_current[0]:
        return CurrentColorMix(value, profiles)
    h_val, w_val, b_val, alpha = parsed
    r_f, g_f, b_f = _hwb_to_srgb_float(
        0.0 if h_val is None else h_val,
        0.0 if w_val is None else w_val / 100.0,
        0.0 if b_val is None else b_val / 100.0,
    )
    if not all(math.isfinite(c) for c in (r_f, g_f, b_f)):
        return None
    r, g, b = (_srgb_float_to_byte(c) for c in (r_f, g_f, b_f))
    a_out = 0.0 if alpha is None else alpha
    hex_color = f"#{r:02x}{g:02x}{b:02x}"
    return hex_color if a_out == 1.0 else (hex_color, a_out)


def _parse_relative_lab(sides, head_tokens, depth=1, current_color=None, used_current=None, scheme="light", profiles=None):
    if depth > MAX_COLOR_MIX_DEPTH or len(head_tokens) != 5:
        return None
    alpha_token = None
    if len(sides) == 2:
        alpha_tokens = _split_top_level_ws(sides[1])
        if alpha_tokens is None or len(alpha_tokens) != 1:
            return None
        alpha_token = alpha_tokens[0]
    origin_used_current = [False]
    origin = _parse_color_to_srgb(
        head_tokens[1], target="lab", depth=depth, current_color=current_color, scheme=scheme, used_current=origin_used_current, profiles=profiles
    )
    if origin is None:
        return None
    if origin_used_current[0] and used_current is not None:
        used_current[0] = True
    deferred = current_color is None and origin_used_current[0]
    # _parse_color_to_srgb(..., target="lab") の順は (L, a, b, alpha)。
    orig_l, orig_a, orig_b, orig_alpha = origin
    allowed = ("l", "a", "b", "alpha")
    keywords = {"l": orig_l, "a": orig_a, "b": orig_b, "alpha": orig_alpha}
    ok_l, l_val = _parse_relative_polar_channel(
        head_tokens[2], keywords, allowed, is_hue=False, max_value=100.0, deferred=deferred
    )
    if not ok_l:
        return None
    ok_a, a_val = _parse_relative_polar_channel(
        head_tokens[3], keywords, allowed, is_hue=False, max_value=125.0, unbounded=True, deferred=deferred
    )
    if not ok_a:
        return None
    ok_b, b_val = _parse_relative_polar_channel(
        head_tokens[4], keywords, allowed, is_hue=False, max_value=125.0, unbounded=True, deferred=deferred
    )
    if not ok_b:
        return None
    if alpha_token is None:
        alpha = orig_alpha
    else:
        ok_alpha, alpha_val = _parse_relative_polar_channel(
            alpha_token, keywords, allowed, is_hue=False, max_value=1.0, deferred=deferred
        )
        if not ok_alpha:
            return None
        alpha = None if alpha_val is None else max(0.0, min(1.0, alpha_val))
    return l_val, a_val, b_val, alpha


def _parse_relative_lab_css_color(value, sides, head_tokens, current_color=None, scheme="light", profiles=None):
    used_current = [False]
    parsed = _parse_relative_lab(sides, head_tokens, depth=1, current_color=current_color, scheme=scheme, used_current=used_current, profiles=profiles)
    if parsed is None:
        return None
    if current_color is None and used_current[0]:
        return CurrentColorMix(value, profiles)
    l_val, a_val, b_val, alpha = parsed
    r_f, g_f, b_f = _lab_to_srgb_float(
        0.0 if l_val is None else l_val,
        0.0 if a_val is None else a_val,
        0.0 if b_val is None else b_val,
        clamp_l=True,
    )
    if not all(math.isfinite(c) for c in (r_f, g_f, b_f)):
        return None
    r, g, b = (_srgb_float_to_byte(c) for c in (r_f, g_f, b_f))
    a_out = 0.0 if alpha is None else alpha
    hex_color = f"#{r:02x}{g:02x}{b:02x}"
    return hex_color if a_out == 1.0 else (hex_color, a_out)


def _parse_relative_oklab(sides, head_tokens, depth=1, current_color=None, used_current=None, scheme="light", profiles=None):
    if depth > MAX_COLOR_MIX_DEPTH or len(head_tokens) != 5:
        return None
    alpha_token = None
    if len(sides) == 2:
        alpha_tokens = _split_top_level_ws(sides[1])
        if alpha_tokens is None or len(alpha_tokens) != 1:
            return None
        alpha_token = alpha_tokens[0]
    origin_used_current = [False]
    origin = _parse_color_to_srgb(
        head_tokens[1], target="oklab", depth=depth, current_color=current_color, scheme=scheme, used_current=origin_used_current, profiles=profiles
    )
    if origin is None:
        return None
    if origin_used_current[0] and used_current is not None:
        used_current[0] = True
    deferred = current_color is None and origin_used_current[0]
    # _parse_color_to_srgb(..., target="oklab") の順は (L, a, b, alpha)。
    orig_l, orig_a, orig_b, orig_alpha = origin
    allowed = ("l", "a", "b", "alpha")
    keywords = {"l": orig_l, "a": orig_a, "b": orig_b, "alpha": orig_alpha}
    channels = []
    # 百分率の 100% は L が 1.0、a・b が 0.4。
    for token, max_value in zip(head_tokens[2:], (1.0, 0.4, 0.4)):
        ok, val = _parse_relative_polar_channel(
            token, keywords, allowed, is_hue=False, max_value=max_value, unbounded=max_value != 1.0, deferred=deferred
        )
        if not ok:
            return None
        channels.append(val)
    if alpha_token is None:
        alpha = orig_alpha
    else:
        ok_alpha, alpha_val = _parse_relative_polar_channel(
            alpha_token, keywords, allowed, is_hue=False, max_value=1.0, deferred=deferred
        )
        if not ok_alpha:
            return None
        alpha = None if alpha_val is None else max(0.0, min(1.0, alpha_val))
    return channels[0], channels[1], channels[2], alpha


def _parse_relative_oklab_css_color(value, sides, head_tokens, current_color=None, scheme="light", profiles=None):
    used_current = [False]
    parsed = _parse_relative_oklab(sides, head_tokens, depth=1, current_color=current_color, scheme=scheme, used_current=used_current, profiles=profiles)
    if parsed is None:
        return None
    if current_color is None and used_current[0]:
        return CurrentColorMix(value, profiles)
    l_val, a_val, b_val, alpha = parsed
    try:
        r_f, g_f, b_f = _oklab_to_srgb_float(
            0.0 if l_val is None else l_val,
            0.0 if a_val is None else a_val,
            0.0 if b_val is None else b_val,
            clamp_l=True,
        )
    except OverflowError:
        return None
    if not all(math.isfinite(c) for c in (r_f, g_f, b_f)):
        return None
    r, g, b = (_srgb_float_to_byte(c) for c in (r_f, g_f, b_f))
    a_out = 0.0 if alpha is None else alpha
    hex_color = f"#{r:02x}{g:02x}{b:02x}"
    return hex_color if a_out == 1.0 else (hex_color, a_out)


def _parse_relative_oklch(sides, head_tokens, depth=1, current_color=None, used_current=None, scheme="light", profiles=None):
    if depth > MAX_COLOR_MIX_DEPTH or len(head_tokens) != 5:
        return None
    alpha_token = None
    if len(sides) == 2:
        alpha_tokens = _split_top_level_ws(sides[1])
        if alpha_tokens is None or len(alpha_tokens) != 1:
            return None
        alpha_token = alpha_tokens[0]
    origin_used_current = [False]
    origin = _parse_color_to_srgb(
        head_tokens[1], target="oklch", depth=depth, current_color=current_color, scheme=scheme, used_current=origin_used_current, profiles=profiles
    )
    if origin is None:
        return None
    if origin_used_current[0] and used_current is not None:
        used_current[0] = True
    deferred = current_color is None and origin_used_current[0]
    # _parse_color_to_srgb(..., target="oklch") の順は (L, C, H, alpha)。
    orig_l, orig_c, orig_h, orig_alpha = origin
    allowed = ("l", "c", "h", "alpha")
    keywords = {"l": orig_l, "c": orig_c, "h": orig_h, "alpha": orig_alpha}
    # 百分率の 100% は L が 1.0、C が 0.4。
    ok_l, l_val = _parse_relative_polar_channel(
        head_tokens[2], keywords, allowed, is_hue=False, max_value=1.0, deferred=deferred
    )
    if not ok_l:
        return None
    ok_c, c_val = _parse_relative_polar_channel(
        head_tokens[3], keywords, allowed, is_hue=False, max_value=0.4, unbounded=True, deferred=deferred
    )
    if not ok_c:
        return None
    # CSS Color 4: 彩度 C の負値は 0 に切り詰め、上限は切り詰めない。
    if c_val is not None:
        c_val = max(0.0, c_val)
    ok_h, h_val = _parse_relative_polar_channel(
        head_tokens[4], keywords, allowed, is_hue=True, max_value=None, deferred=deferred
    )
    if not ok_h:
        return None
    if alpha_token is None:
        alpha = orig_alpha
    else:
        ok_alpha, alpha_val = _parse_relative_polar_channel(
            alpha_token, keywords, allowed, is_hue=False, max_value=1.0, deferred=deferred
        )
        if not ok_alpha:
            return None
        alpha = None if alpha_val is None else max(0.0, min(1.0, alpha_val))
    return l_val, c_val, h_val, alpha


def _parse_relative_oklch_css_color(value, sides, head_tokens, current_color=None, scheme="light", profiles=None):
    used_current = [False]
    parsed = _parse_relative_oklch(sides, head_tokens, depth=1, current_color=current_color, scheme=scheme, used_current=used_current, profiles=profiles)
    if parsed is None:
        return None
    if current_color is None and used_current[0]:
        return CurrentColorMix(value, profiles)
    l_val, c_val, h_val, alpha = parsed
    c_num = 0.0 if c_val is None else c_val
    radians = math.radians(0.0 if h_val is None else h_val)
    try:
        r_f, g_f, b_f = _oklab_to_srgb_float(
            0.0 if l_val is None else l_val,
            c_num * math.cos(radians),
            c_num * math.sin(radians),
            clamp_l=True,
        )
    except OverflowError:
        return None
    if not all(math.isfinite(c) for c in (r_f, g_f, b_f)):
        return None
    r, g, b = (_srgb_float_to_byte(c) for c in (r_f, g_f, b_f))
    a_out = 0.0 if alpha is None else alpha
    hex_color = f"#{r:02x}{g:02x}{b:02x}"
    return hex_color if a_out == 1.0 else (hex_color, a_out)


def _parse_relative_lch(sides, head_tokens, depth=1, current_color=None, used_current=None, scheme="light", profiles=None):
    if depth > MAX_COLOR_MIX_DEPTH or len(head_tokens) != 5:
        return None
    alpha_token = None
    if len(sides) == 2:
        alpha_tokens = _split_top_level_ws(sides[1])
        if alpha_tokens is None or len(alpha_tokens) != 1:
            return None
        alpha_token = alpha_tokens[0]
    origin_used_current = [False]
    origin = _parse_color_to_srgb(
        head_tokens[1], target="lch", depth=depth, current_color=current_color, scheme=scheme, used_current=origin_used_current, profiles=profiles
    )
    if origin is None:
        return None
    if origin_used_current[0] and used_current is not None:
        used_current[0] = True
    deferred = current_color is None and origin_used_current[0]
    # _parse_color_to_srgb(..., target="lch") の順は (L, C, H, alpha)。
    orig_l, orig_c, orig_h, orig_alpha = origin
    allowed = ("l", "c", "h", "alpha")
    keywords = {"l": orig_l, "c": orig_c, "h": orig_h, "alpha": orig_alpha}
    ok_l, l_val = _parse_relative_polar_channel(
        head_tokens[2], keywords, allowed, is_hue=False, max_value=100.0, deferred=deferred
    )
    if not ok_l:
        return None
    ok_c, c_val = _parse_relative_polar_channel(
        head_tokens[3], keywords, allowed, is_hue=False, max_value=150.0, unbounded=True, deferred=deferred
    )
    if not ok_c:
        return None
    # CSS Color 4 §9.1 / CSS Color 5 §4.8: 彩度 C の負値は 0 に切り詰め、上限は切り詰めない。
    if c_val is not None:
        c_val = max(0.0, c_val)
    ok_h, h_val = _parse_relative_polar_channel(
        head_tokens[4], keywords, allowed, is_hue=True, max_value=None, deferred=deferred
    )
    if not ok_h:
        return None
    if alpha_token is None:
        alpha = orig_alpha
    else:
        ok_alpha, alpha_val = _parse_relative_polar_channel(
            alpha_token, keywords, allowed, is_hue=False, max_value=1.0, deferred=deferred
        )
        if not ok_alpha:
            return None
        alpha = None if alpha_val is None else max(0.0, min(1.0, alpha_val))
    return l_val, c_val, h_val, alpha


def _parse_relative_lch_css_color(value, sides, head_tokens, current_color=None, scheme="light", profiles=None):
    used_current = [False]
    parsed = _parse_relative_lch(sides, head_tokens, depth=1, current_color=current_color, scheme=scheme, used_current=used_current, profiles=profiles)
    if parsed is None:
        return None
    if current_color is None and used_current[0]:
        return CurrentColorMix(value, profiles)
    l_val, c_val, h_val, alpha = parsed
    l_num = 0.0 if l_val is None else l_val
    c_num = 0.0 if c_val is None else max(0.0, c_val)
    h_num = 0.0 if h_val is None else h_val
    radians = math.radians(h_num)
    try:
        r_f, g_f, b_f = _lab_to_srgb_float(
            l_num,
            c_num * math.cos(radians),
            c_num * math.sin(radians),
            clamp_l=True,
        )
    except OverflowError:
        return None
    if not all(math.isfinite(c) for c in (r_f, g_f, b_f)):
        return None
    r, g, b = (_srgb_float_to_byte(c) for c in (r_f, g_f, b_f))
    a_out = 0.0 if alpha is None else alpha
    hex_color = f"#{r:02x}{g:02x}{b:02x}"
    return hex_color if a_out == 1.0 else (hex_color, a_out)


_PREDEFINED_RGB_SPACES = ("srgb", "srgb-linear", "display-p3", "display-p3-linear", "a98-rgb", "prophoto-rgb", "rec2020")
_PREDEFINED_XYZ_SPACES = ("xyz", "xyz-d50")


def _parse_relative_color(sides, head_tokens, depth=1, current_color=None, used_current=None, scheme="light", profiles=None):
    if depth > MAX_COLOR_MIX_DEPTH or len(head_tokens) < 4:
        return None
    alpha_token = None
    if len(sides) == 2:
        alpha_tokens = _split_top_level_ws(sides[1])
        if alpha_tokens is None or len(alpha_tokens) != 1:
            return None
        alpha_token = alpha_tokens[0]
    raw_space = head_tokens[2].lower()
    space = "xyz" if raw_space == "xyz-d65" else raw_space
    forward = None
    invalid_space = False
    if raw_space.startswith("--"):
        if profiles is None:
            return None
        try:
            key = custom_name(head_tokens[2])
        except ValueError:
            return None
        # 段6jt: CSS Color 5 color() の <custom-params>。禁止クラス・未定義名は無効色。
        # 段6ju: 禁止クラスに components があれば、その成分名も受け付ける。
        # 未定義名と components の無い禁止クラスは、数値・百分率・none だけ。
        if key in profiles:
            invalid_space = profiles[key][1] is None
        elif isinstance(profiles, ColorProfiles) and not profiles.overflow and key not in profiles.rejected:
            invalid_space = True
        else:
            return None
        if invalid_space:
            inverse, channel_names = "xyz-d50", (profiles[key][3] or () if key in profiles else ())
        else:
            _, forward, inverse, channel_names = profiles[key]
            if inverse is None or channel_names is None:
                return None
    elif len(head_tokens) != 6:
        return None
    elif space in _PREDEFINED_RGB_SPACES:
        channel_names = ("r", "g", "b")
    elif space in _PREDEFINED_XYZ_SPACES:
        channel_names = ("x", "y", "z")
    else:
        return None
    count = getattr(forward, "channels", 3)
    # 段6im・6in: 3成分以外は、基色を XYZ D50 で解析してから逆変換する（欠落は 0）。
    if invalid_space:
        origin_target = inverse
    elif forward is None:
        origin_target = space
    else:
        origin_target = inverse if count == 3 else "xyz-d50"
    origin_used_current = [False]
    origin = _parse_color_to_srgb(
        head_tokens[1], target=origin_target, depth=depth,
        current_color=current_color, scheme=scheme, used_current=origin_used_current, profiles=profiles
    )
    if origin is None:
        return None
    if origin_used_current[0] and used_current is not None:
        used_current[0] = True
    deferred = current_color is None and origin_used_current[0]
    *orig, orig_alpha = origin
    if any(c is not None and not math.isfinite(c) for c in orig):
        return None
    if count != 3:
        try:
            orig = inverse([c or 0.0 for c in orig])
        except (ValueError, OverflowError):
            return None
    # 段6jv・6jw: CSS Color 5 §5.1。カスタム色空間では components の名前だけを
    # 成分・計算式・スラッシュ後で許す。alpha を追加できるのは定義済み RGB と XYZ。
    if invalid_space:
        # 禁止クラスの成分値は決まらない。結果は黒なので、構文検証用に 1 を置く。
        keywords = dict.fromkeys(channel_names, 1.0)
    else:
        keywords = dict(zip(channel_names, orig))
        if forward is None:
            keywords["alpha"] = orig_alpha
    allowed = tuple(keywords)
    channels = []
    for token in head_tokens[3:]:
        ok, val = _parse_relative_polar_channel(
            token, keywords, allowed, is_hue=False, max_value=1.0, unbounded=True, deferred=deferred
        )
        if not ok:
            return None
        if len(channels) < count:
            channels.append(val)
    if alpha_token is None:
        alpha = orig_alpha
    else:
        ok_alpha, alpha_val = _parse_relative_polar_channel(
            alpha_token, keywords, allowed, is_hue=False, max_value=1.0, deferred=deferred
        )
        if not ok_alpha:
            return None
        alpha = None if alpha_val is None else max(0.0, min(1.0, alpha_val))
    if invalid_space:
        # 基色と全引数を検証した後、CSS Color 4 の無効色の使用値（不透明な黒）にする。
        return "srgb", 0.0, 0.0, 0.0, 1.0
    if forward is not None:
        # §5.1: 不足分は 0、余分な値も構文検証する。段6ih と同じ逆変換を
        # target に渡し、計算後にだけ段6if の順方向変換で XYZ D50 に戻す。
        channels.extend([0.0] * (count - len(channels)))
        try:
            channels = forward([0.0 if c is None else c for c in channels])
        except (ValueError, OverflowError):
            return None
        space = "xyz-d50"
    return space, channels[0], channels[1], channels[2], alpha


def _parse_relative_color_css_color(value, sides, head_tokens, current_color=None, scheme="light", profiles=None):
    used_current = [False]
    parsed = _parse_relative_color(sides, head_tokens, depth=1, current_color=current_color, scheme=scheme, used_current=used_current, profiles=profiles)
    if parsed is None:
        return None
    if current_color is None and used_current[0]:
        return CurrentColorMix(value, profiles)
    space, c0, c1, c2, alpha = parsed
    raw_channels = [0.0 if c is None else c for c in (c0, c1, c2)]
    if space == "srgb-linear":
        r, g, b = _linear_srgb_to_rgb(*raw_channels)
    elif space == "display-p3-linear":
        r, g, b = _predefined_rgb_to_rgb(raw_channels, _P3_TO_SRGB_ROWS, _xyz_identity, 1.0)
    elif space == "display-p3":
        r, g, b = _display_p3_to_rgb(*raw_channels)
    elif space == "a98-rgb":
        r, g, b = _a98_rgb_to_rgb(*raw_channels)
    elif space == "prophoto-rgb":
        r, g, b = _predefined_rgb_to_rgb(
            raw_channels, _PROPHOTO_TO_SRGB_ROWS, _prophoto_to_linear, _PROPHOTO_GAMMA
        )
    elif space == "rec2020":
        r, g, b = _predefined_rgb_to_rgb(
            raw_channels, _REC2020_TO_SRGB_ROWS, _rec2020_to_linear, _REC2020_EXPONENT
        )
    elif space == "xyz":
        r, g, b = _predefined_rgb_to_rgb(raw_channels, _XYZ65_TO_SRGB_ROWS, _xyz_identity, 1.0)
    elif space == "xyz-d50":
        r, g, b = _predefined_rgb_to_rgb(raw_channels, _XYZ50_TO_SRGB_ROWS, _xyz_identity, 1.0)
    else:
        r, g, b = (_srgb_float_to_byte(c) for c in raw_channels)
    a_out = 0.0 if alpha is None else alpha
    hex_color = f"#{r:02x}{g:02x}{b:02x}"
    return hex_color if a_out == 1.0 else (hex_color, a_out)


def _parse_mix_percentage(token):
    # 段6hl・6hm: 百分率を返す calc()・min()・max()・clamp()。範囲外は無効にせず [0, 100] に収める（CSS Values 4 §10.12）。
    # NaN と ±∞ は評価器が最外層で解消する（§10.9.2）。割合位置に数値の基準は無いので、数値との加減算・混在はしない。
    math_fn = _split_color_math_token(token)
    if math_fn is not None:
        result = _eval_color_calc(
            math_fn[1], {}, (), basis=100.0, strict_tokens=True, mixed_percent=False, fn=math_fn[0]
        )
        if result is None or result[0] != "p":
            return None
        return max(0.0, min(100.0, result[1]))
    match = RGB_COMPONENT.fullmatch(token)
    if not match or not match[2]:
        return None
    val = float(match[1])
    if not math.isfinite(val) or val < 0.0 or val > 100.0:
        return None
    return val


_RGB_LIKE_TARGETS = ("srgb-linear", "xyz", "xyz-d50", "display-p3", "display-p3-linear", "a98-rgb", "prophoto-rgb", "rec2020")
_OKLCH_EPSILON = 0.000004
_LCH_EPSILON = 0.0015
_HSL_EPSILON = 1e-5
_POLAR_TARGETS = ("oklch", "lch", "hsl", "hwb")
MAX_COLOR_MIX_DEPTH = 8   # 段6gp: color-mix() の入れ子の上限（最も外側を1と数える）。


class CurrentColorMix:
    # 段6gq・6hn・6ih: currentcolor や light-dark() を使う色を、要素の文脈が決まるまで保留する。
    __slots__ = ("value", "profiles")

    def __init__(self, value, profiles=None):
        self.value = value
        self.profiles = profiles

    def __eq__(self, other):
        return isinstance(other, CurrentColorMix) and self.value == other.value

    def __hash__(self):
        return hash((CurrentColorMix, self.value))

    def __repr__(self):
        return f"CurrentColorMix({self.value!r})"


def declared_color(value, profiles=None):
    # 宣言の順序に依存せず、カスケード後に要素の配色で再評価する。
    if profiles is not None and "--" in value:
        # プロファイル名は大文字・小文字を区別するので、先にカスタム色参照を解決する。
        value = _resolve_custom_colors(value, profiles)
        if value is None:
            return None
    parsed = css_color(value, profiles=profiles)
    if parsed is not None and "light-dark(" in value.lower():
        return CurrentColorMix(value, profiles)
    return parsed


def resolve_color(value, current_color, scheme="light"):
    if isinstance(value, CurrentColorMix):
        # 選好なし。normal はページ既定の light、リストは先頭を使う。
        used = "dark" if scheme.partition(" ")[0] == "dark" else "light"
        return css_color(value.value, current_color, used, profiles=value.profiles)
    return value


def _srgb_to_hwb(r, g, b):
    # CSS Color 4 §8.2。内部順は W, B, H。ガマット外でも HSL の彩度補正は行わない。
    hi, white = max(r, g, b), min(r, g, b)
    black = 1.0 - hi
    delta = hi - white
    if not math.isfinite(delta):
        return math.nan, math.nan, math.nan
    if white + black >= 0.99999 or delta == 0:
        return white, 1.0 - white, None
    if hi == r:
        sector = (g - b) / delta
    elif hi == g:
        sector = (b - r) / delta + 2
    else:
        sector = (r - g) / delta + 4
    return white, black, (sector * 60) % 360


def _carry_missing_to_hwb(coords, missing_hue, missing_pair, alpha):
    # H は個別に、残る L と S/C は両方欠落した場合のみ W と B に引き継ぐ。
    white, black, hue = coords
    if missing_pair:
        white = black = None
    return white, black, None if missing_hue else hue, alpha


def _srgb_to_hsl(r, g, b):
    # CSS Color 4 §7.2 (better-rgbToHsl.js)。内部表現は _POLAR_TARGETS 共通の (L, S, H)。
    hi = max(r, g, b)
    lo = min(r, g, b)
    light = (lo + hi) / 2.0
    d = hi - lo
    if not (math.isfinite(light) and math.isfinite(d)):
        return math.nan, math.nan, math.nan
    hue = None
    sat = 0.0
    if d != 0.0:
        if abs(light) <= _HSL_EPSILON or abs(1.0 - light) < _HSL_EPSILON:
            sat = 0.0
        else:
            sat = (hi - light) / min(light, 1.0 - light)
        if hi == r:
            hue = (g - b) / d + (6.0 if g < b else 0.0)
        elif hi == g:
            hue = (b - r) / d + 2.0
        else:
            hue = (r - g) / d + 4.0
        hue *= 60.0
    if sat < 0.0:
        hue += 180.0
        sat = abs(sat)
    if hue is not None:
        hue %= 360.0
    if sat <= _HSL_EPSILON:
        hue = None
        sat = 0.0
    l_pct = light * 100.0
    s_pct = sat * 100.0
    if not (math.isfinite(l_pct) and math.isfinite(s_pct)):
        return math.nan, math.nan, math.nan
    return l_pct, s_pct, hue


def _lab_to_lch(l_val, a_val, b_val):
    c_val = math.hypot(a_val, b_val)
    if c_val <= _LCH_EPSILON:
        return l_val, 0.0, None
    return l_val, c_val, math.degrees(math.atan2(b_val, a_val)) % 360.0


def _oklab_to_oklch(l_val, a_val, b_val):
    c_val = math.hypot(a_val, b_val)
    if c_val <= _OKLCH_EPSILON:
        return l_val, 0.0, None
    return l_val, c_val, math.degrees(math.atan2(b_val, a_val)) % 360.0


def _srgb_to_mix_space(r, g, b, target):
    # target は "srgb-linear"・"oklab"・"oklch"・"lch"・"hsl"・"hwb"・"lab"・"xyz"・"xyz-d50"・"display-p3"・"display-p3-linear"・"a98-rgb"・"prophoto-rgb"・"rec2020" のいずれか。
    if target == "srgb-linear":
        return _srgb_to_linear(r), _srgb_to_linear(g), _srgb_to_linear(b)
    if target == "hsl":
        return _srgb_to_hsl(r, g, b)
    if target == "hwb":
        return _srgb_to_hwb(r, g, b)
    xyz = _linear_srgb_to_xyz65(_srgb_to_linear(r), _srgb_to_linear(g), _srgb_to_linear(b))
    return _xyz65_to_mix_space(xyz, target)


def _xyz65_to_mix_space(xyz, target):
    if callable(target):
        return target(_xyz65_to_xyz50(*xyz))
    if target == "xyz":
        return xyz
    if target == "srgb-linear":
        return tuple(sum(k * v for k, v in zip(row, xyz)) for row in _XYZ65_TO_SRGB_ROWS)
    if target == "xyz-d50":
        return _xyz65_to_xyz50(*xyz)
    if target == "a98-rgb":
        linear = (sum(k * v for k, v in zip(row, xyz)) for row in _XYZ65_TO_A98_ROWS)
        return tuple(math.copysign(abs(c) ** (1 / _A98_GAMMA), c) for c in linear)
    if target == "prophoto-rgb":
        xyz50 = _xyz65_to_xyz50(*xyz)
        linear = (sum(k * v for k, v in zip(row, xyz50)) for row in _XYZ50_TO_PROPHOTO_ROWS)
        return tuple(_linear_to_prophoto(c) for c in linear)
    if target == "rec2020":
        linear = (sum(k * v for k, v in zip(row, xyz)) for row in _XYZ65_TO_REC2020_ROWS)
        return tuple(_linear_to_rec2020(c) for c in linear)
    if target == "display-p3-linear":
        return tuple(sum(k * v for k, v in zip(row, xyz)) for row in _XYZ65_TO_P3_ROWS)
    if target == "display-p3":
        # Display P3 の伝達関数は sRGB と同じ。
        return _linear_srgb_to_srgb_float(*(sum(k * v for k, v in zip(row, xyz)) for row in _XYZ65_TO_P3_ROWS))
    if target == "oklch":
        return _oklab_to_oklch(*_xyz65_to_oklab(*xyz))
    if target == "lch":
        return _lab_to_lch(*_xyz65_to_lab(*xyz))
    if target in ("hsl", "hwb"):
        lin_srgb = tuple(sum(k * v for k, v in zip(row, xyz)) for row in _XYZ65_TO_SRGB_ROWS)
        return _srgb_to_mix_space(*_linear_srgb_to_srgb_float(*lin_srgb), target)
    return _xyz65_to_lab(*xyz) if target == "lab" else _xyz65_to_oklab(*xyz)


def _parse_color_to_srgb(value, target="srgb", depth=1, computed=False, current_color=None, used_current=None, scheme="light", profiles=None):
    # color-mix() の引数色を (c0, c1, c2, alpha) に変換する（target="srgb" は sRGB、target="oklab" は Oklab、target="oklch" は Oklch、target="lch" は CIE LCH、target="hwb" は HWB（内部順 W, B, H）、target="hsl" は HSL（内部順 L, S, H）、target="lab" は CIE Lab（D50）、target="xyz" は XYZ（D65）、target="xyz-d50" は XYZ（D50）、target="display-p3" は Display P3、target="display-p3-linear" は線形 Display P3、target="a98-rgb" は A98 RGB、target="prophoto-rgb" は ProPhoto RGB、target="rec2020" は Rec.2020、callable はカスタム色空間の XYZ D50 逆変換）。
    # 各成分は float または None（欠落成分 none）。
    # depth は呼び出し元の color-mix() の入れ子の深さ。computed=True は内側の color-mix() の結果の読み直しで、指定値の範囲への切り詰めをしない。
    lower = value.lower()
    if lower.startswith("light-dark(") and lower.endswith(")"):
        if depth >= MAX_COLOR_MIX_DEPTH:
            return None
        parts = _split_top_level_comma(value[len("light-dark("):-1])
        if not parts or len(parts) != 2 or not all(parts):
            return None
        # 選択しない側も <color> であること。補間前の欠落成分と精度を保つ。
        index = int(scheme == "dark")
        if _parse_color_to_srgb(parts[1 - index], target, depth + 1, scheme=scheme, profiles=profiles) is None:
            return None
        return _parse_color_to_srgb(parts[index], target, depth + 1, current_color=current_color,
                                    used_current=used_current, scheme=scheme, profiles=profiles)
    if lower.startswith("color-mix(") and lower.endswith(")"):
        mixed = _mix_colors(value, depth + 1, current_color=current_color, scheme=scheme, used_current=used_current, profiles=profiles)
        if mixed is None:
            return None
        try:
            return _parse_color_to_srgb(_serialize_mixed(*mixed[:4]), target=target, computed=True, profiles=profiles)
        except (OverflowError, ValueError):
            return None
    try:
        if not computed and lower == "currentcolor":
            if used_current is not None:
                used_current[0] = True
            if current_color is None:
                r, g, b, a = 0.0, 0.0, 0.0, 1.0
            elif current_color == "transparent":
                if callable(target):
                    return (*target((0.0, 0.0, 0.0)), 0.0)
                if target == "hwb":
                    return 0.0, 1.0, None, 0.0
                return (0.0, 0.0, None, 0.0) if target in _POLAR_TARGETS else (0.0, 0.0, 0.0, 0.0)
            else:
                hex_rgb, a = color_parts(current_color)
                r, g, b = int(hex_rgb[1:3], 16) / 255.0, int(hex_rgb[3:5], 16) / 255.0, int(hex_rgb[5:7], 16) / 255.0
            return (*_srgb_to_mix_space(r, g, b, target), a) if target != "srgb" else (r, g, b, a)
        if lower == "transparent":
            if callable(target):
                return (*target((0.0, 0.0, 0.0)), 0.0)
            if target == "hwb":
                return 0.0, 1.0, None, 0.0
            return (0.0, 0.0, None, 0.0) if target in _POLAR_TARGETS else (0.0, 0.0, 0.0, 0.0)
        if lower in NAMED_COLORS:
            h = NAMED_COLORS[lower]
            r, g, b = int(h[1:3], 16) / 255.0, int(h[3:5], 16) / 255.0, int(h[5:7], 16) / 255.0
            return (*_srgb_to_mix_space(r, g, b, target), 1.0) if target != "srgb" else (r, g, b, 1.0)
        if re.fullmatch(r"#[0-9a-f]{3}", lower):
            r, g, b = int(lower[1] * 2, 16) / 255.0, int(lower[2] * 2, 16) / 255.0, int(lower[3] * 2, 16) / 255.0
            return (*_srgb_to_mix_space(r, g, b, target), 1.0) if target != "srgb" else (r, g, b, 1.0)
        if re.fullmatch(r"#[0-9a-f]{4}", lower):
            r, g, b = int(lower[1] * 2, 16) / 255.0, int(lower[2] * 2, 16) / 255.0, int(lower[3] * 2, 16) / 255.0
            a = int(lower[4] * 2, 16) / 255.0
            return (*_srgb_to_mix_space(r, g, b, target), a) if target != "srgb" else (r, g, b, a)
        if re.fullmatch(r"#[0-9a-f]{6}", lower):
            r, g, b = int(lower[1:3], 16) / 255.0, int(lower[3:5], 16) / 255.0, int(lower[5:7], 16) / 255.0
            return (*_srgb_to_mix_space(r, g, b, target), 1.0) if target != "srgb" else (r, g, b, 1.0)
        if re.fullmatch(r"#[0-9a-f]{8}", lower):
            r, g, b = int(lower[1:3], 16) / 255.0, int(lower[3:5], 16) / 255.0, int(lower[5:7], 16) / 255.0
            a = int(lower[7:9], 16) / 255.0
            return (*_srgb_to_mix_space(r, g, b, target), a) if target != "srgb" else (r, g, b, a)
    except (OverflowError, ValueError):
        return None
    if not lower.endswith("(") and lower.endswith(")"):
        if lower.startswith("rgb(") or lower.startswith("rgba("):
            body = value[value.index("(") + 1:-1].strip()
            if not body:
                return None
            sides = _split_top_level_slash(body)
            if sides is None:
                return None
            if len(sides) <= 2:
                head_tokens = _split_top_level_ws(sides[0])
                if head_tokens is None:
                    return None
                if head_tokens and head_tokens[0].lower() == "from":
                    parsed_rel = _parse_relative_rgb(
                        sides, head_tokens, depth=depth + 1, current_color=current_color, scheme=scheme, used_current=used_current, profiles=profiles
                    )
                    if parsed_rel is None:
                        return None
                    r_val, g_val, b_val, alpha = parsed_rel
                    channels = [
                        None if r_val is None else r_val / 255.0,
                        None if g_val is None else g_val / 255.0,
                        None if b_val is None else b_val / 255.0,
                    ]
                    if target != "srgb":
                        if all(c is None for c in channels):
                            return None, None, None, alpha
                        try:
                            coords = _srgb_to_mix_space(*(0.0 if c is None else c for c in channels), target)
                            if callable(target) or target in _RGB_LIKE_TARGETS:
                                coords = [None if c is None else v for c, v in zip(channels, coords)]
                            return (*coords, alpha)
                        except (OverflowError, ValueError):
                            return None
                    return channels[0], channels[1], channels[2], alpha
            parsed = _parse_absolute_rgb(sides)
            if parsed is None:
                return None
            channels, alpha = parsed
            channels = [None if v is None else v / 255.0 for v in channels]
            if target != "srgb":
                if all(c is None for c in channels):
                    return None, None, None, alpha
                try:
                    coords = _srgb_to_mix_space(*(0.0 if c is None else c for c in channels), target)
                    if callable(target) or target in _RGB_LIKE_TARGETS:
                        # CSS Color 4: R/G/B と X/Y/Z はそれぞれ類似成分。変換後に欠落を戻す。
                        coords = [None if c is None else v for c, v in zip(channels, coords)]
                    return (*coords, alpha)
                except (OverflowError, ValueError):
                    return None
            return channels[0], channels[1], channels[2], alpha

        if lower.startswith("hsl(") or lower.startswith("hsla("):
            body = value[value.index("(") + 1:-1].strip()
            if not body:
                return None
            sides = _split_top_level_slash(body)
            if sides is None:
                return None
            if len(sides) <= 2:
                head_tokens = _split_top_level_ws(sides[0])
                if head_tokens is None:
                    return None
                if head_tokens and head_tokens[0].lower() == "from":
                    parsed_rel = _parse_relative_hsl(
                        sides, head_tokens, depth=depth + 1, current_color=current_color, scheme=scheme, used_current=used_current, profiles=profiles
                    )
                    if parsed_rel is None:
                        return None
                    h_val, s_val, l_val, alpha = parsed_rel
                    if h_val is None and s_val is None and l_val is None:
                        return None, None, None, alpha
                    if target == "hsl":
                        return l_val, s_val, h_val, alpha
                    h_missing = h_val is None
                    s_missing = s_val is None
                    l_missing = l_val is None
                    h_num = 0.0 if h_missing else h_val
                    s_num = 0.0 if s_missing else s_val
                    l_num = 0.0 if l_missing else l_val
                    if not s_missing and abs(s_num) <= 100 * _HSL_EPSILON:
                        s_num = 0.0
                        h_missing = True
                    r, g, b = _hsl_to_srgb_float(h_num, s_num, l_num)
                    if target == "hwb":
                        return _carry_missing_to_hwb(_srgb_to_hwb(r, g, b), h_missing, s_missing and l_missing, alpha)
                    if target != "srgb":
                        try:
                            okl, oka, okb = _srgb_to_mix_space(r, g, b, target)
                        except (OverflowError, ValueError):
                            return None
                        if callable(target) or target in _RGB_LIKE_TARGETS:
                            return okl, oka, okb, alpha
                        if target in _POLAR_TARGETS:
                            return (
                                None if l_missing else okl,
                                None if s_missing else oka,
                                None if h_missing else okb,
                                alpha,
                            )
                        if l_missing:
                            okl = None
                        if h_missing and s_missing:
                            oka = okb = None
                        return okl, oka, okb, alpha
                    return r, g, b, alpha
            parsed = _parse_absolute_hsl(sides, computed=computed)
            if parsed is None:
                return None
            hue, sat, light, alpha = parsed
            missing = [v is None for v in (hue, sat, light)]
            all_missing = all(missing)
            hue = 0.0 if hue is None else hue
            sl_values = [0.0 if v is None else v for v in (sat, light)]
            if all_missing:
                return None, None, None, alpha
            if target == "hsl":
                # 同じ色空間では S=0・L=0/100 でも明示した色相を保持する（CSS Color 4 §4.4.1）。
                return (
                    None if missing[2] else sl_values[1],
                    None if missing[1] else sl_values[0],
                    None if missing[0] else hue,
                    alpha,
                )
            # CSS Color 4 §4.4・§13.4: 変換前に入力空間で powerless な色相を処理する。
            if not missing[1] and sl_values[0] <= 100 * _HSL_EPSILON:
                sl_values[0] = 0.0
                missing[0] = True
            r, g, b = _hsl_to_srgb_float(hue, sl_values[0], sl_values[1])
            if target == "hwb":
                return _carry_missing_to_hwb(_srgb_to_hwb(r, g, b), missing[0], missing[1] and missing[2], alpha)
            if target != "srgb":
                try:
                    okl, oka, okb = _srgb_to_mix_space(r, g, b, target)
                except (OverflowError, ValueError):
                    return None
                if callable(target) or target in _RGB_LIKE_TARGETS:
                    return okl, oka, okb, alpha
                if target in _POLAR_TARGETS:
                    return (
                        None if missing[2] else okl,
                        None if missing[1] else oka,
                        None if missing[0] else okb,
                        alpha,
                    )
                if missing[2]:
                    okl = None
                if missing[0] and missing[1]:
                    oka = okb = None
                return okl, oka, okb, alpha
            return r, g, b, alpha

        if lower.startswith("hwb("):
            body = value[value.index("(") + 1:-1].strip()
            if not body:
                return None
            sides = _split_top_level_slash(body)
            if sides is None:
                return None
            if len(sides) <= 2:
                head_tokens = _split_top_level_ws(sides[0])
                if head_tokens is None:
                    return None
                if head_tokens and head_tokens[0].lower() == "from":
                    parsed_rel = _parse_relative_hwb(
                        sides, head_tokens, depth=depth + 1, current_color=current_color, scheme=scheme, used_current=used_current, profiles=profiles
                    )
                    if parsed_rel is None:
                        return None
                    h_val, w_val, b_val, alpha = parsed_rel
                    if h_val is None and w_val is None and b_val is None:
                        return None, None, None, alpha
                    if target == "hwb":
                        return (
                            None if w_val is None else w_val / 100.0,
                            None if b_val is None else b_val / 100.0,
                            h_val,
                            alpha,
                        )
                    h_missing = h_val is None
                    w_missing = w_val is None
                    b_missing = b_val is None
                    hue = 0.0 if h_missing else h_val
                    white = 0.0 if w_missing else w_val
                    black = 0.0 if b_missing else b_val
                    if white + black >= 99.999:
                        h_missing = True
                        if white + black < 100.0:
                            if w_missing:
                                black = 100.0
                            elif b_missing:
                                white = 100.0
                            else:
                                black = 100.0 - white
                    r, g, b = _hwb_to_srgb_float(hue, white / 100.0, black / 100.0)
                    if not all(math.isfinite(c) for c in (r, g, b)):
                        return None
                    if target != "srgb":
                        try:
                            coords = _srgb_to_mix_space(r, g, b, target)
                        except (OverflowError, ValueError):
                            return None
                        if not all(c is None or math.isfinite(c) for c in coords):
                            return None
                        if target in ("lch", "hsl") and w_missing and b_missing:
                            coords = (None, None, coords[2])
                        if target in _POLAR_TARGETS and h_missing:
                            coords = (coords[0], coords[1], None)
                        return (*coords, alpha)
                    return r, g, b, alpha
            parsed = _parse_absolute_hwb(sides)
            if parsed is None:
                return None
            hue, white, black, alpha = parsed
            missing = [v is None for v in (hue, white, black)]
            if all(missing):
                return None, None, None, alpha
            hue = 0.0 if hue is None else hue
            white = 0.0 if white is None else white
            black = 0.0 if black is None else black
            if target == "hwb":
                # 同一空間では変換しない。無彩色でも明示した色相を保持する。
                return (None if missing[1] else white / 100.0,
                        None if missing[2] else black / 100.0,
                        None if missing[0] else hue, alpha)
            # CSS Color 4 §4.4: HWB は百分率のまま閾値を判定する。
            if white + black >= 99.999:
                missing[0] = True
                if white + black < 100.0:
                    if missing[1]:
                        black = 100.0
                    elif missing[2]:
                        white = 100.0
                    else:
                        black = 100.0 - white
            r, g, b = _hwb_to_srgb_float(hue, white / 100.0, black / 100.0)
            if not all(math.isfinite(c) for c in (r, g, b)):
                return None
            if target != "srgb":
                try:
                    coords = _srgb_to_mix_space(r, g, b, target)
                except (OverflowError, ValueError):
                    return None
                if target in ("lch", "hsl") and missing[1] and missing[2]:
                    coords = (None, None, coords[2])
                if target in _POLAR_TARGETS and missing[0]:
                    coords = (coords[0], coords[1], None)
                return (*coords, alpha)
            return r, g, b, alpha

        if lower.startswith("lab("):
            body = value[value.index("(") + 1:-1].strip()
            if not body:
                return None
            sides = _split_top_level_slash(body)
            if sides is None:
                return None
            if len(sides) <= 2:
                head_tokens = _split_top_level_ws(sides[0])
                if head_tokens is None:
                    return None
                if head_tokens and head_tokens[0].lower() == "from":
                    parsed_rel = _parse_relative_lab(
                        sides, head_tokens, depth=depth + 1, current_color=current_color, scheme=scheme, used_current=used_current, profiles=profiles
                    )
                    if parsed_rel is None:
                        return None
                    l_val, a_val, b_val, alpha = parsed_rel
                    if l_val is None and a_val is None and b_val is None:
                        return None, None, None, alpha
                    if target == "lab":
                        return l_val, a_val, b_val, alpha
                    l_missing = l_val is None
                    a_missing = a_val is None
                    b_missing = b_val is None
                    l_num = 0.0 if l_missing else l_val
                    a_num = 0.0 if a_missing else a_val
                    b_num = 0.0 if b_missing else b_val
                    try:
                        if target == "xyz-d50":
                            coords = _lab_to_xyz50(l_num, a_num, b_num, clamp_l=False)
                        elif callable(target):
                            coords = target(_lab_to_xyz50(l_num, a_num, b_num, clamp_l=False))
                        elif target in _RGB_LIKE_TARGETS or target == "hwb":
                            coords = _xyz65_to_mix_space(_lab_to_xyz65(l_num, a_num, b_num, clamp_l=False), target)
                        elif target == "lch":
                            if a_missing and b_missing:
                                return l_val, None, None, alpha
                            light, chroma, hue = _lab_to_lch(l_num, a_num, b_num)
                            coords = (None if l_missing else light, chroma, hue)
                        elif target == "hsl":
                            light, sat, hue = _xyz65_to_mix_space(_lab_to_xyz65(l_num, a_num, b_num, clamp_l=False), target)
                            if a_missing and b_missing:
                                return (None if l_missing else light), None, None, alpha
                            coords = (None if l_missing else light, sat, hue)
                        elif target == "oklch":
                            okl, okc, okh = _oklab_to_oklch(*_xyz65_to_oklab(*_lab_to_xyz65(l_num, a_num, b_num, clamp_l=False)))
                            coords = (None if l_missing else okl, okc, okh)
                        elif target == "oklab":
                            okl, oka, okb = _xyz65_to_oklab(*_lab_to_xyz65(l_num, a_num, b_num, clamp_l=False))
                            coords = (None if l_missing else okl, None if a_missing else oka, None if b_missing else okb)
                        else:
                            coords = _lab_to_srgb_float(l_num, a_num, b_num, clamp_l=False)
                    except (OverflowError, ValueError):
                        return None
                    if not all(c is None or math.isfinite(c) for c in coords):
                        return None
                    return (*coords, alpha)
            parsed = _parse_absolute_lab(sides, computed=computed)
            if parsed is None:
                return None
            missing = [v is None for v in parsed[:3]]
            all_missing = all(missing)
            l_val, *ab_values = (0.0 if v is None else v for v in parsed[:3])
            alpha = parsed[3]
            if all_missing:
                return None, None, None, alpha
            if target == "xyz-d50":
                return (*_lab_to_xyz50(l_val, *ab_values, clamp_l=not computed), alpha)
            if callable(target):
                try:
                    return (*target(_lab_to_xyz50(l_val, *ab_values, clamp_l=not computed)), alpha)
                except (OverflowError, ValueError):
                    return None
            if target in _RGB_LIKE_TARGETS or target == "hwb":
                return (*_xyz65_to_mix_space(_lab_to_xyz65(l_val, *ab_values, clamp_l=not computed), target), alpha)
            if target == "lch":
                if missing[1] and missing[2]:
                    return l_val, None, None, alpha
                light, chroma, hue = _lab_to_lch(l_val, *ab_values)
                return None if missing[0] else light, chroma, hue, alpha
            if target == "hsl":
                light, sat, hue = _xyz65_to_mix_space(_lab_to_xyz65(l_val, *ab_values, clamp_l=not computed), target)
                if missing[1] and missing[2]:
                    return None if missing[0] else light, None, None, alpha
                return None if missing[0] else light, sat, hue, alpha
            if target == "oklch":
                okl, okc, okh = _oklab_to_oklch(*_xyz65_to_oklab(*_lab_to_xyz65(l_val, ab_values[0], ab_values[1], clamp_l=not computed)))
                return None if missing[0] else okl, okc, okh, alpha
            if target != "srgb":
                if target == "lab":
                    okl, oka, okb = l_val, ab_values[0], ab_values[1]
                else:
                    okl, oka, okb = _xyz65_to_oklab(*_lab_to_xyz65(l_val, ab_values[0], ab_values[1], clamp_l=not computed))
                return (
                    None if missing[0] else okl,
                    None if missing[1] else oka,
                    None if missing[2] else okb,
                    alpha,
                )
            r, g, b = _lab_to_srgb_float(l_val, ab_values[0], ab_values[1], clamp_l=not computed)
            return r, g, b, alpha

        if lower.startswith("lch("):
            body = value[value.index("(") + 1:-1].strip()
            if not body:
                return None
            sides = _split_top_level_slash(body)
            if sides is None:
                return None
            if len(sides) <= 2:
                head_tokens = _split_top_level_ws(sides[0])
                if head_tokens is None:
                    return None
                if head_tokens and head_tokens[0].lower() == "from":
                    parsed_rel = _parse_relative_lch(
                        sides, head_tokens, depth=depth + 1, current_color=current_color, scheme=scheme, used_current=used_current, profiles=profiles
                    )
                    if parsed_rel is None:
                        return None
                    l_val, c_val, h_val, alpha = parsed_rel
                    if l_val is None and c_val is None and h_val is None:
                        return None, None, None, alpha
                    if target == "lch":
                        # 同じ色空間では C=0 でも明示した色相を保持する。
                        return l_val, c_val, h_val, alpha
                    l_missing = l_val is None
                    c_missing = c_val is None
                    h_missing = h_val is None
                    l_num = 0.0 if l_missing else l_val
                    c_num = 0.0 if c_missing else max(0.0, c_val)
                    h_num = 0.0 if h_missing else h_val
                    if not c_missing and c_num <= _LCH_EPSILON:
                        c_num = 0.0
                        h_missing = True
                    radians = math.radians(h_num)
                    a_axis = c_num * math.cos(radians)
                    b_axis = c_num * math.sin(radians)
                    try:
                        if target == "xyz-d50":
                            coords = _lab_to_xyz50(l_num, a_axis, b_axis, clamp_l=False)
                        elif callable(target):
                            coords = target(_lab_to_xyz50(l_num, a_axis, b_axis, clamp_l=False))
                        elif target in _RGB_LIKE_TARGETS:
                            coords = _xyz65_to_mix_space(_lab_to_xyz65(l_num, a_axis, b_axis, clamp_l=False), target)
                        elif target in ("oklch", "hsl", "hwb"):
                            xyz = _lab_to_xyz65(l_num, a_axis, b_axis, clamp_l=False)
                            coords = _xyz65_to_mix_space(xyz, target)
                            if target == "hwb":
                                res = _carry_missing_to_hwb(coords, h_missing, l_missing and c_missing, alpha)
                                if not all(c is None or math.isfinite(c) for c in res[:3]):
                                    return None
                                return res
                            light, chroma, angle = coords
                            coords = (
                                None if l_missing else light,
                                None if c_missing else chroma,
                                None if h_missing else angle,
                            )
                        elif target == "lab":
                            coords = (
                                None if l_missing else l_num,
                                None if (c_missing and h_missing) else a_axis,
                                None if (c_missing and h_missing) else b_axis,
                            )
                        elif target == "oklab":
                            okl, oka, okb = _xyz65_to_oklab(*_lab_to_xyz65(l_num, a_axis, b_axis, clamp_l=False))
                            coords = (
                                None if l_missing else okl,
                                None if (c_missing and h_missing) else oka,
                                None if (c_missing and h_missing) else okb,
                            )
                        else:
                            coords = _lab_to_srgb_float(l_num, a_axis, b_axis, clamp_l=False)
                    except (OverflowError, ValueError):
                        return None
                    if not all(c is None or math.isfinite(c) for c in coords):
                        return None
                    return (*coords, alpha)
            parsed = _parse_absolute_lch(sides, computed=computed)
            if parsed is None:
                return None
            l_val, c_val, hue, alpha = parsed
            missing = [v is None for v in (l_val, c_val, hue)]
            all_missing = all(missing)
            l_val, c_val, hue = (0.0 if v is None else v for v in (l_val, c_val, hue))
            if all_missing:
                return None, None, None, alpha
            if target != "lch" and not missing[1] and c_val <= _LCH_EPSILON:
                c_val = 0.0
                missing[2] = True
            radians = math.radians(hue)
            if target == "xyz-d50":
                return (*_lab_to_xyz50(l_val, c_val * math.cos(radians), c_val * math.sin(radians), clamp_l=not computed), alpha)
            if callable(target):
                try:
                    return (*target(_lab_to_xyz50(l_val, c_val * math.cos(radians), c_val * math.sin(radians), clamp_l=not computed)), alpha)
                except (OverflowError, ValueError):
                    return None
            if target in _RGB_LIKE_TARGETS:
                return (*_xyz65_to_mix_space(_lab_to_xyz65(l_val, c_val * math.cos(radians), c_val * math.sin(radians), clamp_l=not computed), target), alpha)
            if target == "lch":
                # 同じ色空間では C=0 でも明示した色相を保持する。
                return (
                    None if missing[0] else l_val,
                    None if missing[1] else c_val,
                    None if missing[2] else hue,
                    alpha,
                )
            if target in ("oklch", "hsl", "hwb"):
                xyz = _lab_to_xyz65(l_val, c_val * math.cos(radians), c_val * math.sin(radians), clamp_l=not computed)
                coords = _xyz65_to_mix_space(xyz, target)
                if target == "hwb":
                    return _carry_missing_to_hwb(coords, missing[2], missing[0] and missing[1], alpha)
                light, chroma, angle = coords
                return (
                    None if missing[0] else light,
                    None if missing[1] else chroma,
                    None if missing[2] else angle,
                    alpha,
                )
            if target != "srgb":
                if target == "lab":
                    okl, oka, okb = l_val, c_val * math.cos(radians), c_val * math.sin(radians)
                else:
                    okl, oka, okb = _xyz65_to_oklab(
                        *_lab_to_xyz65(l_val, c_val * math.cos(radians), c_val * math.sin(radians), clamp_l=not computed)
                    )
                if missing[0]:
                    okl = None
                if missing[1] and missing[2]:
                    oka = okb = None
                return okl, oka, okb, alpha
            r, g, b = _lab_to_srgb_float(l_val, c_val * math.cos(radians), c_val * math.sin(radians), clamp_l=not computed)
            return r, g, b, alpha

        if lower.startswith("oklab("):
            body = value[value.index("(") + 1:-1].strip()
            if not body:
                return None
            sides = _split_top_level_slash(body)
            if sides is None:
                return None
            head_tokens = _split_top_level_ws(sides[0]) if len(sides) <= 2 else None
            if head_tokens and head_tokens[0].lower() == "from":
                parsed_rel = _parse_relative_oklab(
                    sides, head_tokens, depth=depth + 1, current_color=current_color, scheme=scheme, used_current=used_current, profiles=profiles
                )
                if parsed_rel is None:
                    return None
                *components, alpha = parsed_rel
                missing = [c is None for c in components]
                all_missing = all(missing)
                l_val, *ab_values = (0.0 if c is None else c for c in components)
                # 相対色の結果は計算値なので、L の指定値の切り詰めをしない。
                computed = True
            else:
                parsed = _parse_absolute_oklab(sides, computed=computed)
                if parsed is None:
                    return None
                l_val, a_val, b_val, alpha = parsed
                missing = [v is None for v in (l_val, a_val, b_val)]
                all_missing = all(missing)
                l_val, *ab_values = (0.0 if v is None else v for v in (l_val, a_val, b_val))
            try:
                if all_missing:
                    return None, None, None, alpha
                if callable(target) or target in _RGB_LIKE_TARGETS or target == "hwb":
                    return (*_xyz65_to_mix_space(_oklab_to_xyz65(l_val, *ab_values, clamp_l=not computed), target), alpha)
                if target in ("lch", "hsl"):
                    light, chroma, hue = _xyz65_to_mix_space(_oklab_to_xyz65(l_val, *ab_values, clamp_l=not computed), target)
                    if missing[1] and missing[2]:
                        return None if missing[0] else light, None, None, alpha
                    return None if missing[0] else light, chroma, hue, alpha
                if target == "oklch":
                    okl, okc, okh = _oklab_to_oklch(l_val, ab_values[0], ab_values[1])
                    return None if missing[0] else okl, okc, okh, alpha
                if target != "srgb":
                    if target == "lab":
                        l_val, *ab_values = _xyz65_to_lab(*_oklab_to_xyz65(l_val, ab_values[0], ab_values[1], clamp_l=not computed))
                    return (
                        None if missing[0] else l_val,
                        None if missing[1] else ab_values[0],
                        None if missing[2] else ab_values[1],
                        alpha,
                    )
                r, g, b = _oklab_to_srgb_float(l_val, ab_values[0], ab_values[1], clamp_l=not computed)
                return r, g, b, alpha
            except (OverflowError, ValueError):
                return None

        if lower.startswith("oklch("):
            body = value[value.index("(") + 1:-1].strip()
            if not body:
                return None
            sides = _split_top_level_slash(body)
            if sides is None:
                return None
            head_tokens = _split_top_level_ws(sides[0]) if len(sides) <= 2 else None
            if head_tokens and head_tokens[0].lower() == "from":
                parsed = _parse_relative_oklch(
                    sides, head_tokens, depth=depth + 1, current_color=current_color, scheme=scheme, used_current=used_current, profiles=profiles
                )
                # 相対色の結果は計算値なので、L の指定値の切り詰めをしない。
                computed = True
            else:
                parsed = _parse_absolute_lch(sides, computed=computed, oklch=True)
            if parsed is None:
                return None
            *components, alpha = parsed
            missing = [c is None for c in components]
            all_missing = all(missing)
            l_val, c_val, hue = (0.0 if c is None else c for c in components)
            try:
                if all_missing:
                    return None, None, None, alpha
                if target != "oklch" and not missing[1] and c_val <= _OKLCH_EPSILON:
                    c_val = 0.0
                    missing[2] = True
                if target in ("lch", "hsl", "hwb"):
                    radians = math.radians(hue)
                    xyz = _oklab_to_xyz65(l_val, c_val * math.cos(radians), c_val * math.sin(radians), clamp_l=not computed)
                    coords = _xyz65_to_mix_space(xyz, target)
                    if target == "hwb":
                        return _carry_missing_to_hwb(coords, missing[2], missing[0] and missing[1], alpha)
                    light, chroma, angle = coords
                    return (
                        None if missing[0] else light,
                        None if missing[1] else chroma,
                        None if missing[2] else angle,
                        alpha,
                    )
                if target == "oklch":
                    return (
                        None if missing[0] else l_val,
                        None if missing[1] else c_val,
                        None if missing[2] else hue,
                        alpha,
                    )
                radians = math.radians(hue)
                if target != "srgb":
                    okl, oka, okb = l_val, c_val * math.cos(radians), c_val * math.sin(radians)
                    if callable(target) or target in _RGB_LIKE_TARGETS:
                        return (*_xyz65_to_mix_space(_oklab_to_xyz65(okl, oka, okb, clamp_l=not computed), target), alpha)
                    if target == "lab":
                        okl, oka, okb = _xyz65_to_lab(*_oklab_to_xyz65(okl, oka, okb, clamp_l=not computed))
                    if missing[0]:
                        okl = None
                    if missing[1] and missing[2]:
                        oka = okb = None
                    return okl, oka, okb, alpha
                r, g, b = _oklab_to_srgb_float(l_val, c_val * math.cos(radians), c_val * math.sin(radians), clamp_l=not computed)
                return r, g, b, alpha
            except (OverflowError, ValueError):
                return None

        if lower.startswith("color("):
            body = value[value.index("(") + 1:-1].strip()
            if not body:
                return None
            sides = _split_top_level_slash(body)
            if sides is None:
                return None
            head_tokens = _split_top_level_ws(sides[0]) if len(sides) <= 2 else None
            if head_tokens and head_tokens[0].lower() == "from":
                parsed_rel = _parse_relative_color(
                    sides, head_tokens, depth=depth + 1, current_color=current_color, scheme=scheme, used_current=used_current, profiles=profiles
                )
                if parsed_rel is None:
                    return None
                space, *components, alpha = parsed_rel
                missing_flags = [c is None for c in components]
                raw_channels = [0.0 if c is None else c for c in components]
                computed = True
            else:
                parsed = _parse_absolute_color(sides, profiles, raw_custom=True)
                if parsed is None:
                    return None
                space, channels, alpha = parsed
                missing_flags = [c is None for c in channels]
                raw_channels = [0.0 if c is None else c for c in channels]
                if space.startswith("--") and len(channels) != 3:
                    # 段6in: 装置の欠落成分は XYZ・RGB の列に対応しないので 0 とする。
                    missing_flags = [False] * 3
            if target != "srgb":
                if all(missing_flags):
                    return None, None, None, alpha
                try:
                    if space.startswith("--"):
                        raw_channels = profiles[custom_name(space)][1](raw_channels)
                        space = "xyz-d50"
                    if space == "display-p3" and target == "display-p3-linear":
                        # 同じ原色なので伝達関数の逆変換だけで線形化する（XYZ を往復しない）。
                        coords = tuple(_srgb_to_linear(c) for c in raw_channels)
                    elif space == "display-p3-linear" and target == "display-p3":
                        coords = _linear_srgb_to_srgb_float(*raw_channels, saturate=not computed)
                    elif space == target and target in ("srgb-linear", "display-p3", "display-p3-linear", "a98-rgb", "prophoto-rgb", "rec2020", "xyz-d50"):
                        coords = raw_channels  # 補間先と同じ空間は往復変換しない。
                    elif space == "xyz":
                        coords = _xyz65_to_mix_space(raw_channels, target)
                    elif space == "xyz-d50":
                        coords = target(raw_channels) if callable(target) else _xyz65_to_mix_space(_xyz50_to_xyz65(*raw_channels), target)
                    elif space == "srgb-linear":
                        if target in ("hsl", "hwb"):
                            coords = _srgb_to_mix_space(*_linear_srgb_to_srgb_float(*raw_channels, saturate=not computed), target)
                        else:
                            coords = _xyz65_to_mix_space(_linear_srgb_to_xyz65(*raw_channels), target)
                    elif space == "srgb":
                        coords = _srgb_to_mix_space(*raw_channels, target)
                    else:
                        rows, to_linear = {
                            "display-p3": (_P3_TO_SRGB_ROWS, _srgb_to_linear),
                            "display-p3-linear": (_P3_TO_SRGB_ROWS, _xyz_identity),
                            "a98-rgb": (_A98_TO_SRGB_ROWS, _a98_to_linear),
                            "prophoto-rgb": (_PROPHOTO_TO_SRGB_ROWS, _prophoto_to_linear),
                            "rec2020": (_REC2020_TO_SRGB_ROWS, _rec2020_to_linear),
                        }[space]
                        lin = [to_linear(c) for c in raw_channels]
                        lin_srgb = tuple(sum(k * v for k, v in zip(row, lin)) for row in rows)
                        if target == "srgb-linear":
                            coords = lin_srgb
                        elif target in ("hsl", "hwb"):
                            coords = _srgb_to_mix_space(*_linear_srgb_to_srgb_float(*lin_srgb, saturate=not computed), target)
                        else:
                            coords = _xyz65_to_mix_space(_linear_srgb_to_xyz65(*lin_srgb), target)
                except (OverflowError, ValueError):
                    return None
                if not all(c is None or math.isfinite(c) for c in coords):
                    return None
                if callable(target) or target in _RGB_LIKE_TARGETS:
                    coords = [None if missing else v for missing, v in zip(missing_flags, coords)]
                return (*coords, alpha)
            if all(missing_flags):
                return None, None, None, alpha
            try:
                if space.startswith("--"):
                    raw_channels = profiles[custom_name(space)][1](raw_channels)
                    space = "xyz-d50"
                if space == "srgb-linear":
                    srgb = _linear_srgb_to_srgb_float(*raw_channels, saturate=not computed)
                elif space == "display-p3-linear":
                    srgb = _predefined_rgb_to_srgb_float(
                        raw_channels, _P3_TO_SRGB_ROWS, _xyz_identity, 1.0, saturate=not computed
                    )
                elif space == "display-p3":
                    srgb = _predefined_rgb_to_srgb_float(raw_channels, _P3_TO_SRGB_ROWS, _srgb_to_linear, 2.4, saturate=not computed)
                elif space == "a98-rgb":
                    srgb = _predefined_rgb_to_srgb_float(raw_channels, _A98_TO_SRGB_ROWS, _a98_to_linear, _A98_GAMMA, saturate=not computed)
                elif space == "prophoto-rgb":
                    srgb = _predefined_rgb_to_srgb_float(
                        raw_channels, _PROPHOTO_TO_SRGB_ROWS, _prophoto_to_linear, _PROPHOTO_GAMMA,
                        saturate=not computed,
                    )
                elif space == "rec2020":
                    srgb = _predefined_rgb_to_srgb_float(
                        raw_channels, _REC2020_TO_SRGB_ROWS, _rec2020_to_linear, _REC2020_EXPONENT,
                        saturate=not computed,
                    )
                elif space == "xyz":
                    srgb = _predefined_rgb_to_srgb_float(raw_channels, _XYZ65_TO_SRGB_ROWS, _xyz_identity, 1.0, saturate=not computed)
                elif space == "xyz-d50":
                    srgb = _predefined_rgb_to_srgb_float(raw_channels, _XYZ50_TO_SRGB_ROWS, _xyz_identity, 1.0, saturate=not computed)
                else:
                    srgb = tuple(raw_channels)
            except (OverflowError, ValueError):
                return None
            if not all(math.isfinite(c) for c in srgb):
                return None
            # CSS Color 4 §12.2・§13.4: 定義済み RGB/XYZ 系色空間（R/X・G/Y・B/Z）は sRGB の R/G/B と類似成分として欠落を引き継ぐ。
            r, g, b = (None if is_missing else c for c, is_missing in zip(srgb, missing_flags))
            return r, g, b, alpha
    return None


def _fix_up_hues(h1, h2, method):
    # CSS Color 4 §12.4。欠落した色相は呼び出し前に相手の値で埋めるので、longer では1周する。
    # 色空間変換の浮動小数の誤差で、等しい色相や180度差の判定が変わらないように、判定だけは丸めた差で行う。
    # 補間に使う色相は丸めない（彩度が極端に大きいと、わずかな角度の違いが結果の色を変える）。
    h1, h2 = (h - 360.0 if round(h, 9) >= 360.0 else h for h in (h1 % 360.0, h2 % 360.0))
    diff = round(h2 - h1, 9)
    if method == "shorter":
        if diff > 180.0:
            h1 += 360.0
        elif diff < -180.0:
            h2 += 360.0
    elif method == "longer":
        if 0.0 < diff < 180.0:
            h1 += 360.0
        elif -180.0 < diff <= 0.0:
            h2 += 360.0
    elif method == "increasing":
        if diff < 0.0:
            h2 += 360.0
    elif diff > 0.0:  # decreasing
        h1 += 360.0
    return h1, h2


def _serialize_mixed(space, coords, alpha, missing):
    # CSS Color 5 の計算値の形にする（内側の color-mix() の結果を、外側の入力色として読み直すため）。
    values = [None if gone else v for v, gone in zip(coords, missing)]
    tail = " / none" if alpha is None else f" / {float(alpha)!r}"

    def text(items):
        return " ".join("none" if v is None else repr(float(v)) for v in items)

    if space in ("oklab", "oklch", "lab", "lch"):
        return f"{space}({text(values)}{tail})"
    if space in ("hsl", "hwb"):
        # 欠落があれば元の関数の形を保ち、なければ sRGB にする（hsl の内部順は L, S, H、hwb は W, B, H で割合）。
        if alpha is None or any(missing):
            first, second, hue = values
            if space == "hsl":
                return f"hsl({text((hue, second, first))}{tail})"
            percent = tuple(None if v is None else v * 100.0 for v in (first, second))
            return f"hwb({text((hue, *percent))}{tail})"
        first, second, hue = coords
        rgb = _hsl_to_srgb_float(hue, second, first) if space == "hsl" else _hwb_to_srgb_float(hue, first, second)
        return f"color(srgb {text(rgb)}{tail})"
    return f"color({space} {text(values)}{tail})"


def _interpolate_mix_pair(c1, c2, w1, w2, space, hue_method):
    if len(c1) != 4:
        # 段6im・6in: 1成分（GRAY）と4成分（CMYK）の装置色。欠落はアルファだけで、扱いは下の直交座標と同じ。
        a1, a2 = c1[-1], c2[-1]
        a1, a2 = (a2 if a1 is None else a1), (a1 if a2 is None else a2)
        a_interp = None if a1 is None else (a1 if a1 == a2 else w1 * a1 + w2 * a2)
        if not a_interp:
            out = [w1 * v1 + w2 * v2 for v1, v2 in zip(c1[:-1], c2[:-1])]
        else:
            out = [(w1 * v1 * a1 + w2 * v2 * a2) / a_interp for v1, v2 in zip(c1[:-1], c2[:-1])]
        return (*out, a_interp)
    # CSS Color 4 §13.4: 片方だけ欠落（None）の成分は他方の成分値で補う。
    r1, g1, b1, a1 = c1
    r2, g2, b2, a2 = c2
    if r1 is None and r2 is not None:
        r1 = r2
    elif r2 is None and r1 is not None:
        r2 = r1
    if g1 is None and g2 is not None:
        g1 = g2
    elif g2 is None and g1 is not None:
        g2 = g1
    if b1 is None and b2 is not None:
        b1 = b2
    elif b2 is None and b1 is not None:
        b2 = b1
    if a1 is None and a2 is not None:
        a1 = a2
    elif a2 is None and a1 is not None:
        a2 = a1
    # CSS Color 4 §13.5: アルファ事前乗算補間。極座標（oklch・lch・hsl・hwb）の色相は事前乗算せず、指定の色相補間法（既定 shorter）で補間する。
    linear_pairs = ((r1, r2), (g1, g2)) if space in _POLAR_TARGETS else ((r1, r2), (g1, g2), (b1, b2))
    if a1 is None and a2 is None:
        out = [
            None if (v1 is None and v2 is None) else (w1 * v1 + w2 * v2)
            for v1, v2 in linear_pairs
        ]
        a_interp = None
    else:
        a_interp = a1 if a1 == a2 else (w1 * a1 + w2 * a2)
        out = []
        for v1, v2 in linear_pairs:
            if v1 is None and v2 is None:
                out.append(None)
            elif a_interp == 0.0:
                out.append(w1 * v1 + w2 * v2)
            else:
                out.append((w1 * v1 * a1 + w2 * v2 * a2) / a_interp)
    if space in _POLAR_TARGETS:
        if b1 is None and b2 is None:
            out.append(None)
        else:
            h1, h2 = _fix_up_hues(b1, b2, hue_method)
            out.append((w1 * h1 + w2 * h2) % 360.0)
    if any(v is not None and not math.isfinite(v) for v in out):
        return None
    return out[0], out[1], out[2], a_interp


def _mix_colors(value, depth, current_color=None, used_current=None, scheme="light", profiles=None):
    # 段6fx〜6gs・6ih: CSS Color 5 の color-mix()（1色以上）を補間色空間の値まで計算する（省略時は既定 oklab）。
    # 戻り値は (補間色空間, 3成分, アルファ（欠落は None）, 成分ごとの欠落, 描画用アルファ)。無効は None。
    if depth > MAX_COLOR_MIX_DEPTH:
        return None
    body = value[value.index("(") + 1:-1].strip()
    if not body:
        return None
    parts = _split_top_level_comma(body)
    if parts is None or not parts:
        return None
    hue_method = "shorter"
    custom_forward = None
    custom_inverse = None
    method_tokens = parts[0].split()
    if method_tokens and method_tokens[0].lower() == "in":
        if len(parts) < 2 or len(method_tokens) not in (2, 4):
            return None
        raw_space = method_tokens[1]
        if raw_space.startswith("--"):
            # CSS Color 5 §9.1: <custom-color-space> は大文字小文字を区別し、色相補間法は付けられない。
            if len(method_tokens) != 2 or not profiles:
                return None
            try:
                _, custom_forward, custom_inverse, _ = profiles[custom_name(raw_space)]
            except (KeyError, ValueError):
                return None
            if custom_inverse is None:
                return None
            space = raw_space
        else:
            space = raw_space.lower()
            if len(method_tokens) == 4:
                # CSS Color 4 §12.4: 色相補間法は極座標の補間色空間にだけ指定できる。
                hue_method = method_tokens[2].lower()
                if (space not in _POLAR_TARGETS or method_tokens[3].lower() != "hue"
                        or hue_method not in ("shorter", "longer", "increasing", "decreasing")):
                    return None
            if space == "xyz-d65":
                space = "xyz"  # CSS Color 4: xyz は xyz-d65 の別名。
            if space not in (
                "srgb", "srgb-linear", "oklab", "oklch", "lab", "lch", "hsl", "hwb", "xyz", "xyz-d50",
                "display-p3", "display-p3-linear", "a98-rgb", "prophoto-rgb", "rec2020",
            ):
                return None
        color_parts = parts[1:]
    else:
        space = "oklab"
        color_parts = parts
    # 段6im・6in: 3成分以外は、各色を XYZ D50 で解析してから逆変換する。
    wide_custom = getattr(custom_forward, "channels", 3) != 3
    target = (
        "xyz-d50"
        if wide_custom
        else custom_inverse
        if custom_inverse is not None
        else (
            space
            if space in (
                "oklab", "oklch", "lab", "lch", "hsl", "hwb", "xyz", "xyz-d50",
                "display-p3", "display-p3-linear", "a98-rgb", "prophoto-rgb", "rec2020",
            )
            else "srgb"
        )
    )
    items = []
    for part in color_parts:
        if not part:
            return None
        tokens = _split_top_level_ws(part)
        if tokens is None or len(tokens) not in (1, 2):
            return None
        if len(tokens) == 1:
            color = _parse_color_to_srgb(
                tokens[0], target=target, depth=depth, current_color=current_color, scheme=scheme, used_current=used_current, profiles=profiles
            )
            if color is None:
                return None
            items.append((color, None))
        else:
            p0 = _parse_mix_percentage(tokens[0])
            p1 = _parse_mix_percentage(tokens[1])
            if (p0 is None) == (p1 is None):
                return None
            if p0 is not None:
                color = _parse_color_to_srgb(
                    tokens[1], target=target, depth=depth, current_color=current_color, scheme=scheme, used_current=used_current, profiles=profiles
                )
                pct = p0
            else:
                color = _parse_color_to_srgb(
                    tokens[0], target=target, depth=depth, current_color=current_color, scheme=scheme, used_current=used_current, profiles=profiles
                )
                pct = p1
            if color is None:
                return None
            items.append((color, pct))
    # CSS Values 5 §6.1 / CSS Color 5 §3.2〜3.3 の割合正規化（forced normalization=true）とアルファ乗数。
    specified_sum = min(100.0, sum(pct for _, pct in items if pct is not None))
    omitted = sum(1 for _, pct in items if pct is None)
    omitted_pct = (100.0 - specified_sum) / omitted if omitted else 0.0
    raw_pcts = [omitted_pct if pct is None else pct for _, pct in items]
    total = sum(raw_pcts)
    alpha_mult = 1.0 if (omitted or total >= 100.0) else total / 100.0
    colors = [color for color, _ in items]
    if wide_custom:
        try:
            colors = [(*custom_inverse([c or 0.0 for c in color[:3]]), color[3]) for color in colors]
        except (OverflowError, ValueError):
            return None
    if space == "srgb-linear":
        # sRGB と Display P3 は同じ伝達関数を使う。欠落とアルファは変換しない。
        def linearize(color):
            return tuple(None if c is None else _srgb_to_linear(c) for c in color[:3]) + (color[3],)

        try:
            colors = [linearize(c) for c in colors]
        except OverflowError:
            return None
    # CSS Color 5 §3.3: 1色は変換のみ、2色以上は先頭から逐次混合（左畳み込み）する。
    # 全体正規化は全割合への定数倍であり各段の比は不変のため、微小割合間の比を保つよう raw_pcts から直接計算する。
    acc_color = colors[0]
    acc_pct = raw_pcts[0]
    for next_color, next_pct in zip(colors[1:], raw_pcts[1:]):
        combined = acc_pct + next_pct
        if combined > 0.0:
            w1 = acc_pct / combined
            w2 = next_pct / combined
        else:
            w1 = 0.5
            w2 = 0.5
        acc_color = _interpolate_mix_pair(acc_color, next_color, w1, w2, space, hue_method)
        if acc_color is None:
            return None
        acc_pct = combined
    *coords, a_interp = acc_color
    if any(v is not None and not math.isfinite(v) for v in coords):
        return None
    missing = tuple(v is None for v in coords)
    out_rgb = [0.0 if v is None else v for v in coords]
    if custom_forward is not None and not all(missing):
        try:
            xyz50 = custom_forward(out_rgb)
        except (OverflowError, ValueError):
            return None
        if not all(math.isfinite(v) for v in xyz50):
            return None
    if a_interp is None:
        alpha = None
        a_out = 0.0
    else:
        # CSS Color 5 §3.3 / §3.5: un-premultiply の後に alpha_mult を掛ける。
        a_out = max(0.0, min(1.0, a_interp * alpha_mult))
        alpha = a_out
    return space, out_rgb, alpha, missing, a_out


def _parse_color_mix(value, current_color=None, scheme="light", profiles=None):
    used_current = [False]
    mixed = _mix_colors(value, 1, current_color=current_color, scheme=scheme, used_current=used_current, profiles=profiles)
    if mixed is None:
        return None
    if current_color is None and used_current[0]:
        return CurrentColorMix(value, profiles)
    space, out_rgb, _, missing, a_out = mixed
    if space.startswith("--"):
        if not all(missing):
            try:
                out_rgb = profiles[custom_name(space)][1](out_rgb)
            except (OverflowError, ValueError):
                return None
        out_rgb = _predefined_rgb_to_srgb_float(out_rgb, _XYZ50_TO_SRGB_ROWS, _xyz_identity, 1.0)
    elif space == "srgb-linear":
        out_rgb = _linear_srgb_to_srgb_float(*out_rgb)
    elif space == "xyz":
        out_rgb = _predefined_rgb_to_srgb_float(out_rgb, _XYZ65_TO_SRGB_ROWS, _xyz_identity, 1.0)
    elif space == "xyz-d50":
        out_rgb = _predefined_rgb_to_srgb_float(out_rgb, _XYZ50_TO_SRGB_ROWS, _xyz_identity, 1.0)
    elif space == "display-p3":
        out_rgb = _predefined_rgb_to_srgb_float(out_rgb, _P3_TO_SRGB_ROWS, _srgb_to_linear, 2.4)
    elif space == "display-p3-linear":
        out_rgb = _predefined_rgb_to_srgb_float(out_rgb, _P3_TO_SRGB_ROWS, _xyz_identity, 1.0)
    elif space == "a98-rgb":
        out_rgb = _predefined_rgb_to_srgb_float(out_rgb, _A98_TO_SRGB_ROWS, _a98_to_linear, _A98_GAMMA)
    elif space == "prophoto-rgb":
        out_rgb = _predefined_rgb_to_srgb_float(
            out_rgb, _PROPHOTO_TO_SRGB_ROWS, _prophoto_to_linear, _PROPHOTO_GAMMA
        )
    elif space == "rec2020":
        out_rgb = _predefined_rgb_to_srgb_float(
            out_rgb, _REC2020_TO_SRGB_ROWS, _rec2020_to_linear, _REC2020_EXPONENT
        )
    elif space == "oklab":
        out_rgb = _oklab_to_srgb_float(*out_rgb, clamp_l=False)
    elif space == "oklch":
        rad = math.radians(out_rgb[2])
        out_rgb = _oklab_to_srgb_float(
            out_rgb[0], out_rgb[1] * math.cos(rad), out_rgb[1] * math.sin(rad), clamp_l=False
        )
    elif space in ("lab", "lch"):
        if space == "lch":
            light, chroma, hue = out_rgb
            rad = math.radians(hue)
            out_rgb = [light, chroma * math.cos(rad), chroma * math.sin(rad)]
        # 極端な値が立方で溢れないよう、比を保って縮める（結果は 0〜1 に切り詰められる）。
        peak = max(abs(c) for c in out_rgb)
        if peak > 1e90:
            out_rgb = [c * (1e90 / peak) for c in out_rgb]
        out_rgb = _lab_to_srgb_float(*out_rgb, clamp_l=False)
    elif space == "hwb":
        white, black, hue = out_rgb
        out_rgb = _hwb_to_srgb_float(hue, white, black)
    elif space == "hsl":
        light, sat, hue = out_rgb
        out_rgb = _hsl_to_srgb_float(hue, sat, light)
    r, g, b = (_srgb_float_to_byte(c) for c in out_rgb)
    hex_color = f"#{r:02x}{g:02x}{b:02x}"
    return hex_color if a_out == 1.0 else (hex_color, a_out)



MATH_OPEN = re.compile(r"(?<![\w-])(?:calc|min|max|clamp)\(", re.I)
MATH_NUMBER = re.compile(r"([+-]?(?:[0-9]*\.[0-9]+|[0-9]+))(px|pt|rem|em|%|cq(?:min|max|[whib]))?")
Relative = namedtuple("Relative", "source cq", defaults=(None,))


def common_math_type(left, right):
    if left is None:
        return right
    if right is not None and left != right:
        raise ValueError
    return left


class Calculation:
    """値と長さかどうかを対で返す。同じ優先度の演算は反復で処理する。"""

    def __init__(self, source, basis, cq=None):
        self.source = source
        self.basis = basis
        self.cq = cq
        self.pos = 0

    def peek(self):
        while self.source[self.pos:self.pos + 1].isspace():
            self.pos += 1
        return self.source[self.pos:self.pos + 1]

    def atom(self, depth):
        char = self.peek()
        # @supports では変数の値・型は未確定。実際の宣言は展開後に解析する。
        if self.source.startswith("var(--x)", self.pos):
            self.pos += len("var(--x)")
            return None, None
        if match := MATH_NUMBER.match(self.source, self.pos):
            self.pos = match.end()
            number, unit = match.groups()
            if self.basis is None:  # opacity は百分率も数として扱う。
                if unit not in (None, "%"):
                    raise ValueError
                return float(number) / (100 if unit else 1), False
            if unit == "%":
                return float(number) * (self.basis / 100), True
            if unit and unit.startswith("cq"):
                if self.cq is None:
                    return None, True
                w, h = self.cq
                base = (w if unit in ("cqw", "cqi") else h if unit in ("cqh", "cqb")
                        else min(w, h) if unit == "cqmin" else max(w, h))
                return float(number) * (base / 100), True
            factor = {None: 1, "px": 1, "pt": 96 / 72, "em": 16, "rem": 16}[unit]
            return float(number) * factor, bool(unit)
        if depth >= MAX_VAR_DEPTH:
            raise ValueError
        if char == "(":
            function = "calc"
            self.pos += 1
        elif match := MATH_OPEN.match(self.source, self.pos):
            function = match[0][:-1]
            self.pos = match.end()
        else:
            raise ValueError
        value, length = self.expression(depth + 1)
        args = [value]
        while self.peek() == ",":
            self.pos += 1
            value, other = self.expression(depth + 1)
            length = common_math_type(length, other)
            args.append(value)
        if self.peek() != ")":
            raise ValueError
        self.pos += 1
        if ((function == "calc" and len(args) != 1) or
                (function == "clamp" and len(args) != 3)):
            raise ValueError
        if None in args:
            return None, length
        if function == "calc":
            return args[0], length
        if function == "min":
            return min(args), length
        if function == "max":
            return max(args), length
        return max(args[0], min(args[1], args[2])), length

    def expression(self, depth, product=False):
        operand = self.atom if product else self.product
        value, length = operand(depth)
        if value is not None and not math.isfinite(value):
            raise ValueError
        while (op := self.peek()) in (("*", "/") if product else ("+", "-")):
            self.pos += 1
            if not product and not (self.source[self.pos - 2].isspace() and
                                    self.source[self.pos:self.pos + 1].isspace()):
                raise ValueError
            right, other = operand(depth)
            if right is not None and not math.isfinite(right):
                raise ValueError
            unknown = value is None or right is None
            if op == "*":
                if length and other:
                    raise ValueError
                if length or other:
                    length = True
                elif other is None:
                    length = None
                value = None if unknown else value * right
            elif op == "/":
                if other or right == 0:
                    raise ValueError
                value = None if unknown else value / right
            else:
                length = common_math_type(length, other)
                value = None if unknown else value + (right if op == "+" else -right)
            if value is not None and not math.isfinite(value):
                raise ValueError
        return value, length

    def product(self, depth):
        return self.expression(depth, True)


@lru_cache(maxsize=128)
def calculate(source, basis=16, cq=None):
    if len(source) > MAX_VAR_LENGTH or not MATH_OPEN.match(source):
        return None
    parser = Calculation(source, basis, cq)
    try:
        value, length = parser.atom(0)
        if not parser.peek() and (value is None or math.isfinite(value)):
            return value, length
    except ValueError:
        return None


def relative_px(value, basis, cq=None):
    result = calculate(value.source, basis, value.cq if cq is None else cq)
    return result[0] if result else 0


def box_words(value):
    # 数式の途中の空白は辺の区切りにしない。
    start = depth = 0
    for i, char in enumerate(value):
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
        elif not depth and char.isspace():
            if start < i:
                yield value[start:i]
            start = i + 1
    if start < len(value):
        yield value[start:]


def box_value(kind, word, profiles=None):
    if kind == "color":
        return word if word in ("currentcolor", "transparent") else declared_color(word, profiles)
    if kind == "style":
        return word if word in ("none", "hidden", "solid", "dashed", "dotted") else None
    if kind == "width" and word in ("thin", "medium", "thick"):
        return {"thin": 1, "medium": 3, "thick": 5}[word]
    if kind == "margin" and word == "auto":
        return "auto"
    if MATH_OPEN.match(word):
        result = calculate(word)
        if result and result[1] is not False:
            if result[0] is None:
                if "var(" in word:
                    return 0 if kind != "width" or "%" not in word else None
                return Relative(word) if kind != "width" or "%" not in word else None
            if "%" in word:
                return Relative(word) if kind in ("margin", "padding") else None
            return round(max(0, min(result[0], 8 if kind == "width" else 32)))
        return None
    if word == "0":
        return 0
    if match := re.fullmatch(r"([0-9]+|[0-9]*\.[0-9]+)(px|cq(?:min|max|[whib]))", word):
        if match[2] == "px":
            return round(min(float(match[1]), 8 if kind == "width" else 32))
        if math.isfinite(float(match[1])):
            return Relative(f"calc({word})")


def box_px(value, basis):
    if isinstance(value, Relative):
        return round(max(0, min(32, relative_px(value, basis))))
    return value


def box_declaration(result, match, words, profiles=None):
    # カスケードの前に辺・成分に展開する。不正な省略形は全体を無視する。
    name, side, component = match.groups()
    sides = (side,) if side else SIDES
    if not words:
        return
    if name == "border" and not component:
        values = {"style": "none", "width": 3, "color": "currentcolor"}
        seen = set()
        for word in words:
            for kind in values:
                value = box_value(kind, word, profiles)
                if kind not in seen and value is not None:
                    values[kind] = value
                    seen.add(kind)
                    break
            else:
                return
        for edge in sides:
            for kind, value in values.items():
                result[kind, edge] = value
    elif len(words) <= len(sides) and (name == "border" or not component):
        kind = component or name
        values = [box_value(kind, word, profiles) for word in words]
        if None not in values:
            if len(values) < 3:
                values *= 4
            elif len(values) == 3:
                values.append(values[1])
            for edge, value in zip(sides, values):
                if kind == "margin":
                    # 段6bm: auto は 0 として持ち、flex アイテムの余り吸収の印だけを別に残す。
                    result["auto", edge] = value == "auto"
                    value = 0 if value == "auto" else value
                result[kind, edge] = value


Edge = namedtuple("Edge", "margin padding width style color auto", defaults=(False,))


def computed_scheme(props, parent):
    scheme = props.get("color-scheme", "inherit")
    return parent.scheme if scheme == "inherit" else scheme


def box_edges(props, color, parent, opacity, cq=None, block_auto=False, keep_hidden=False, current_ink=None):
    if not any(isinstance(key, tuple) for key in props):
        return None
    edges = []
    for side in SIDES:
        style = props.get(("style", side), "none")
        # 段6cb: hidden は通常の表示では none と同じ（幅 0）。表の部品だけ、collapse の競合解決のために印を残す。
        width = props.get(("width", side), 3) if style not in ("none", "hidden") else 0
        if isinstance(width, Relative):
            width = round(max(0, min(8, relative_px(width, 16, cq))))
        ink = props.get(("color", side), "currentcolor")
        if ink == "currentcolor":
            ink = color
        else:
            ink = resolve_color(ink, parent.ink if current_ink is None else current_ink, computed_scheme(props, parent))
            if ink is None:
                ink = color
            elif ink != "transparent":
                ink_rgb, ink_alpha = color_parts(ink)
                ink = composite(ink_rgb, parent.paper, parent.background, opacity * ink_alpha)
        margin = props.get(("margin", side), 0)
        padding = props.get(("padding", side), 0)
        if isinstance(margin, Relative):
            margin = margin._replace(cq=cq)
        if isinstance(padding, Relative):
            padding = padding._replace(cq=cq)
        # 段6bm/6bo: margin:auto は flex アイテムの辺と、通常の流れのブロック（block_auto）の左右だけが余りを吸収する。
        # それ以外では 0 のまま（従来どおり）。
        auto = bool(props.get(("auto", side), False)) and (
            parent.flexc == "flex" or (block_auto and not parent.flexc and side in ("left", "right")
                                       and props.get("float") not in ("left", "right")))
        edges.append(Edge(margin, padding, width, style, ink, auto))
    if any(e.margin or e.padding or e.width or e.auto for e in edges) or (
            keep_hidden and any(e.style == "hidden" for e in edges)):
        return tuple(edges)
    return None


def ratio_height(ratio, box, inner_w):
    # 段6ck: 配置で決まった内容の幅 inner_w（配置単位）から、aspect-ratio による内容の高さを求める。
    # ratio は (比率, 外寸に掛けるか)。外寸（border-box）では枠の寸法に掛けて、上下の枠・余白を引く。
    value, outer = ratio
    if outer:
        horizontal = box.inset[1] + box.inset[3] - box.margin[1] - box.margin[3]
        vertical = box.inset[0] + box.inset[2] - box.margin[0] - box.margin[2]
        return max(0, round((inner_w + horizontal) / value - vertical))
    return max(0, round(inner_w / value))


def clamp_shrink_width(child, outer, sides, scale):
    # 段6cr: 収縮幅の計算で、flex-basis × 比率の幅にアイテムの min-width / max-width（% は基準が無いので数えない）と
    # 下限（最小 1px）を数える。outer は border-box 比率なら外寸、そうでなければ内容の幅（sides を除いた値で比べる）。
    content = max(0, outer - sides) if child.ratio[1] else outer
    low, high = child.widths[1], child.widths[2]
    low_v = pixels(low, 0, scale) if low is not None and not percent_spec(low) else 0
    high_v = pixels(high, 0, scale, float("inf")) if high is not None and not percent_spec(high) else float("inf")
    return max(1, low_v, min(content, high_v)) + sides


def border_box_width(spec, edges):
    # 段6by: box-sizing: border-box の width / min-width / max-width は padding・border を含む外寸。
    # 枠の作成時に内容寸法へ換算し、以降の配置（ブロック・inline-block・表・flex / grid の子など）は
    # 従来の content-box の計算をそのまま使う。margin は外寸に含めない。内容寸法は 0 未満にしない
    # （指定が padding・border の合計より小さいときは、外寸がその合計まで広がる）。
    if spec is None or not edges:
        return spec
    pair = (edges[1], edges[3])
    border = sum(e.width for e in pair)
    if not any(isinstance(e.padding, Relative) for e in pair):
        extra = border + sum(e.padding for e in pair)
        if not extra:
            return spec
        if not isinstance(spec, Relative) and not spec[1]:
            return max(0, spec[0] - extra), False
        expr = spec.source if isinstance(spec, Relative) else f"{spec[0]}%"
        cq = spec.cq if isinstance(spec, Relative) else None
        return Relative(f"max(0px, calc({expr} - {extra}px))", cq)
    # padding が calc()（%・cq 単位を含む）のときは、式のまま差し引く。
    # 配置時の Box は padding を 0〜32px に丸めるため、同じ丸めを式にも入れる。
    terms = [f"max(0px, min(32px, {e.padding.source}))" if isinstance(e.padding, Relative)
             else f"{e.padding}px" for e in pair]
    if border:
        terms.append(f"{border}px")
    expr = spec.source if isinstance(spec, Relative) else f"{spec[0]}{'%' if spec[1] else 'px'}"
    cq = spec.cq if isinstance(spec, Relative) else next(
        e.padding.cq for e in pair if isinstance(e.padding, Relative))
    return Relative(f"max(0px, calc({expr} - {' - '.join(terms)}))", cq)


def border_box_height(value, edges):
    # 段6by: height / min-height / max-height も同様に、上下の padding・border を差し引いて内容の高さにする。
    # 上下 padding が calc() で % を含む場合は、基準（包含ブロックの幅）が枠の作成時に定まらないため、
    # % の分は差し引かない（cq 単位の分は差し引く）。未対応の組み合わせとして docs/spec の記録に明記する。
    if value is None or not edges:
        return value
    pair = (edges[0], edges[2])
    extra = sum(e.width + box_px(e.padding, 0) for e in pair)
    return max(0, value - extra)


def clip_rows(rows, first, bottom, skip_ids=None, top=None, token=None):
    # Tk の文字は一字単位。収まらない文字もコピー用の行順とリンクを保つ。
    # 段6do 追補4: 負の配置（align-items: end / center のはみ出し等）で上端より上へ出た
    # 文字・装飾も、下端と同じく切り取る（top が与えられたとき）。
    for i in range(first, len(rows)):
        row = rows[i]
        if (skip_ids and id(row) in skip_ids) or row.get("fixed"):
            continue
        before = clip_state(row) if token is not None else None
        if top is not None and row["y"] + row.get("dy", 0) < top:
            row["clipped"] = True
            if row["y"] < top:
                row.setdefault("copy_line", (first, row["y"]))
                row["y"] = top
        if row["y"] + row.get("dy", 0) + row["size"] * 5 // 4 > bottom:
            row["clipped"] = True
            if row["y"] >= bottom:
                row.setdefault("copy_line", (first, row["y"]))
            row["y"] = min(bottom, row["y"])
        if "fills" in row:
            row["fills"] = [(x, y if top is None else max(y, top), right, min(end, bottom), color)
                            for x, y, right, end, color in row["fills"]
                            if y < bottom and (top is None or end > top)]
        if "borders" in row:
            borders = []
            for x, y, right, end, lines in row["borders"]:
                if y >= bottom or (top is not None and end <= top):
                    continue
                if end > bottom:
                    # 子の下枠を切り捨て境界へ移動させない。
                    lines = [(side, min(w, bottom - y) if side == 0 else w, style, color)
                             for side, w, style, color in lines if side != 2]
                if top is not None and y < top:
                    # 子の上枠を切り捨て境界へ移動させない。左右の枠は上端で切る。
                    # 残る高さが下枠より小さいと、下枠が上端より上へ漏れるため太さも切る。
                    lines = [(side, min(w, max(0, min(end, bottom) - top)) if side == 2 else w,
                              style, color)
                             for side, w, style, color in lines if side != 0]
                    y = top
                borders.append((x, y, right, min(end, bottom), lines))
            row["borders"] = borders
        if "quotes" in row:
            row["quotes"] = [(x, y if top is None else max(y, top), min(end, bottom), *rest)
                             for x, y, end, *rest in row["quotes"]
                             if y < bottom and (top is None or end > top)]
        if token is not None:
            # 段6do 追補8: 後で stretch・flex-grow で使用高さが伸びたときに切り直せるよう、切る前後の状態を残す。
            row.setdefault("_clips", []).append((token, before, clip_state(row)))


def clip_state(row):
    # 段6do 追補8: clip_rows が書き換える項目（位置・装飾・clipped・copy_line）の写し。
    # 装飾のリストは行と共有しない（Box.paint() などが後で同じリストへ追加・挿入するため、コピーで残す）。
    return {key: ((list(row[key]) if isinstance(row[key], list) else row[key]) if key in row else None, key in row)
            for key in ("x", "y", "dy", "fills", "borders", "quotes", "clipped", "copy_line")}


def shift_decorations(state, dx, dy):
    # 段6do 追補8: 写しの装飾座標を、クリップ後に動いた分（position:relative など）だけずらす。
    shifted = dict(state)
    if dx or dy:
        if state["fills"][1]:
            shifted["fills"] = ([(l + dx, t + dy, r + dx, b + dy, c) for l, t, r, b, c in state["fills"][0]], True)
        if state["borders"][1]:
            shifted["borders"] = ([(l + dx, t + dy, r + dx, b + dy, lines) for l, t, r, b, lines in state["borders"][0]], True)
        if state["quotes"][1]:
            shifted["quotes"] = ([(l + dx, t + dy, b + dy, *rest) for l, t, b, *rest in state["quotes"][0]], True)
    return shifted


def clip_token(frame):
    # 段6do 追補8: 初回クリップと切り直しを結び付ける識別子。配置時に作り直される幅・浮動・clear・
    # アイテム情報・内在寸法・縦横比（place_flex / place_grid は中立な Frame で初回クリップし、比率も外すことがある）は除く。
    return frame._replace(widths=(None, None, None), float=None, clear=None, item=None, intrinsic=None, ratio=None)


def clean_rows(rows):
    # 段6do 追補8: 切り直し用の写し（_clips）は出力に含めない。
    for row in rows:
        row.pop("_clips", None)
    return rows


def reclip_rows(rows, first, stop, token, bottom, top):
    # 段6do 追補8: アイテム自身のクリップ（token）を取り消して、確定した使用高さ（bottom）で切り直す。
    # クリップ後に付いた自身の装飾（背景・枠線）は残す。クリップ後に動かされた行は触らない。
    for row in rows[first:stop]:
        clips = row.get("_clips")
        if not clips or clips[-1][0] != token:
            continue
        _, before, after = clips.pop()
        if row.get("y") != after["y"][0]:
            clips.append((token, before, after))
            continue
        # クリップ後に動かされた分（描画位置だけを動かす position:relative 等）を、写しと切り取り境界に反映する。
        dx = row["x"] - (after["x"][0] or 0)
        dy = row.get("dy", 0) - (after["dy"][0] or 0)
        before, after = shift_decorations(before, dx, dy), shift_decorations(after, dx, dy)
        # クリップ後に付いた自身の装飾（背景・枠線）は切り直しの対象にせず、あとで先頭へ戻す。
        extras = {key: [e for e in row.get(key, []) if e not in (after[key][0] or [])]
                  for key in ("fills", "borders", "quotes")}
        for key in ("fills", "borders", "quotes"):
            if before[key][1]:
                row[key] = list(before[key][0])
            else:
                row.pop(key, None)
        for key in ("y", "clipped"):
            if before[key][1]:
                row[key] = before[key][0]
            else:
                row.pop(key, None)
        # copy_line は、クリップが付けたものだけ取り消す（クリップ後に put() などが付けた識別子は保つ）。
        if row.get("copy_line") == after["copy_line"][0]:
            if before["copy_line"][1]:
                row["copy_line"] = before["copy_line"][0]
            else:
                row.pop("copy_line", None)
        clip_rows([row], 0, bottom + dy, top=top + dy, token=token)
        for key, own in extras.items():
            if own:
                row[key] = own + row.get(key, [])


class Box:
    def __init__(self, edges, width, reserve, scale):
        # 可能なら本文二文字分を確保し、左右の装飾を比例縮小する。
        limit = max(0, width - (2 * reserve if width >= 3 * reserve else reserve))
        if any(isinstance(v, Relative) for e in edges for v in (e.margin, e.padding)):
            edges = [e._replace(margin=box_px(e.margin, width / scale),
                                padding=box_px(e.padding, width / scale)) for e in edges]
        horizontal = sum((e.margin + e.padding + e.width) * scale
                         for e in (edges[1], edges[3]))
        # 段6bc/6bd/6be: 浮動・絶対・固定・粘着の状態、包含ブロックの幅、未解決の子要素。
        self.floating = None
        self.absolute = False
        self.fixed = False
        self.sticky = False
        self.pending_absolutes = None
        self.pending_stickies = None
        self.containing = width
        self.inset = []
        self.margin = []
        self.border = []
        self.lines = []
        for i, edge in enumerate(edges):
            total = (edge.margin + edge.padding + edge.width) * scale
            if i in (1, 3) and horizontal > limit:
                total = total * limit // horizontal
            stroke = min(total, edge.width * scale)
            self.inset.append(total)
            self.margin.append(min(edge.margin * scale, total - stroke))
            self.border.append(stroke)
            if stroke and edge.color != "transparent":
                self.lines.append((i, stroke, edge.style, edge.color))

    def paint(self, row, x, y, width, height):
        top, right, bottom, left = self.margin
        if self.lines:
            l, t, r, b = x + left, y + top, x + width - right, y + height - bottom
            omit = getattr(self, "omit", None)
            if not omit:
                row.setdefault("borders", []).append((l, t, r, b, self.lines))
                return
            # 段6ce: 表自身の罫線は、セルの辺が勝つ区間（omit。表の内容の原点からの相対位置）だけ描かない。
            ox, oy = x + self.inset[3], y + self.inset[0]
            keep, extra = [], []
            for line in self.lines:
                side = line[0]
                full = (t, b) if side in (1, 3) else (l, r)
                parts = [full]
                for s_, low, high in omit:
                    if s_ == side:
                        shift = oy if side in (1, 3) else ox
                        parts = subtract_ranges(parts, low + shift, high + shift)
                if parts == [full]:
                    keep.append(line)
                elif side in (1, 3):
                    extra.extend((l, a, r, c, [line]) for a, c in parts)
                else:
                    extra.extend((a, t, c, b, [line]) for a, c in parts)
            borders = row.setdefault("borders", [])
            if keep:
                borders.append((l, t, r, b, keep))
            borders.extend(extra)


MAX_VAR_DEPTH = 32
MAX_VAR_LENGTH = 4096
ATTR_OPEN = re.compile(r"(?<![\w-])attr\(", re.I)
VAR_OPEN = re.compile(r"(?<![\w-])var\(", re.I)
VALUE_TOKEN = re.compile(r"""\\.|"[^"\\]*(?:\\.[^"\\]*)*"|'[^'\\]*(?:\\.[^'\\]*)*'|(?<![\w-])var\(|[(),]""", re.I)
Pending = namedtuple("Pending", "name parts")


def custom_name(name):
    if name.startswith("--") and len(name) > 2 and re.fullmatch(IDENT, name):
        return css_decode(name)
    raise ValueError


def variable_parts(value):
    # 文字列はそのまま残し、var の最初の直下のカンマだけで分ける。
    parts = []
    stack = []
    start = 0
    for token in VALUE_TOKEN.finditer(value):
        word = token[0].lower()
        if word == "var(":
            parts.append(value[start:token.start()])
            stack.append((parts, token.end(), None))
            parts = []
            start = token.end()
        elif word == "(":
            stack.append(None)
        elif word == "," and stack and stack[-1] and stack[-1][2] is None:
            outer, pos, _ = stack[-1]
            stack[-1] = outer, pos, custom_name(value[pos:token.start()].strip())
            start = token.end()
        elif word == ")":
            if not stack:
                raise ValueError
            frame = stack.pop()
            if frame:
                outer, pos, name = frame
                if name is None:
                    name = custom_name(value[pos:token.start()].strip())
                    fallback = None
                else:
                    parts.append(value[start:token.start()])
                    fallback = parts
                parts = outer
                parts.append((name, fallback))
                start = token.end()
    if stack:
        raise ValueError
    parts.append(value[start:])
    return parts


def references(parts):
    pending = [parts]
    while pending:
        for part in pending.pop():
            if isinstance(part, tuple):
                name, fallback = part
                yield name
                if fallback:
                    pending.append(fallback)


def expand(parts, variables, remaining=MAX_VAR_DEPTH):
    output = []
    length = depth = 0
    for part in parts:
        if isinstance(part, tuple):
            name, fallback = part
            if not remaining:
                return None
            result = variables.get(name)
            if result is None and fallback is not None:
                result = expand(fallback, variables, remaining - 1)
            if result is None:
                return None
            part, used = result
            depth = max(depth, used + 1)
            if depth > remaining:
                return None
        length += len(part)
        if length > MAX_VAR_LENGTH:
            return None
        output.append(part)
    return "".join(output), depth


def compute_variables(local, inherited):
    # 定義した要素で一度だけ評価する。長い依存列でも Python の再帰を使わない。
    values = inherited.copy()
    active = {}
    cyclic = set()
    done = set()
    for name in local:
        if name in done:
            continue
        stack = [(name, references(local[name]))]
        active[name] = 0
        while stack:
            key, dependencies = stack[-1]
            for dep in dependencies:
                if dep not in local or dep in done:
                    continue
                if dep in active:
                    # 未使用のフォールバックを通る循環も無効。
                    for member, _ in stack[active[dep]:]:
                        cyclic.add(member)
                    continue
                active[dep] = len(stack)
                stack.append((dep, references(local[dep])))
                break
            else:
                values[key] = None if key in cyclic else expand(local[key], values)
                done.add(key)
                stack.pop()
                del active[key]
    return values


def computed_properties(props, inherited, profiles=None):
    local = {key: props.pop(key) for key in list(props)
             if isinstance(key, str) and key.startswith("--")}
    variables = compute_variables(local, inherited) if local else inherited
    resolved = {}
    for key, pending in list(props.items()):
        if not isinstance(pending, Pending):
            continue
        # 省略形は一度だけ解釈し、勝った辺・成分に限って反映する。
        if pending.name not in resolved:
            result = expand(pending.parts, variables)
            resolved[pending.name] = (parse_value(pending.name, result[0].strip(), profiles)
                                      if result else {})
        parsed = resolved[pending.name]
        if key in parsed:
            props[key] = parsed[key]
        else:
            del props[key]
    return variables


IMPORTANT = re.compile(r"![ \t\r\n\f]*important", re.I | re.ASCII)


def priority(value):
    if "!" in value:
        quote = None
        escaped = False
        for i, char in enumerate(value):
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif quote:
                if char == quote:
                    quote = None
            elif char in "'\"":
                quote = char
            elif char == "!":
                if not IMPORTANT.fullmatch(value, i) or not value[:i].strip():
                    raise ValueError
                return value[:i].rstrip(), True
    return value, False


class Declarations(dict):
    def __init__(self):
        super().__init__()
        self.important = set()


def declarations(source, profiles=None):
    normal = Declarations()
    important = {}
    for part, block in css_parts(source):
        if block is not None:
            continue
        name, colon, value = part.partition(":")
        if not colon:
            continue
        name, value = name.strip(), value.strip()
        try:
            value, marked = priority(value)
            result = important if marked else normal
            if name.startswith("--"):
                result[custom_name(name)] = variable_parts(value)
                continue
            name = name.lower()
            if VAR_OPEN.search(value):
                pending = Pending(name, variable_parts(value))
                if match := BOX_PROPERTY.fullmatch(name):
                    kind, side, component = match.groups()
                    if kind != "border" and component:
                        continue
                    kinds = (component or kind,)
                    if kind == "border" and not component:
                        kinds = ("style", "width", "color")
                    for edge in (side,) if side else SIDES:
                        for field in kinds:
                            result[field, edge] = pending
                            if field == "margin":
                                result["auto", edge] = pending
                elif name == "container":
                    # 省略形は展開後の成分ごとに比較する（枠線等の省略形と同じ扱い）。
                    result["container-name"] = result["container-type"] = pending
                else:
                    result[name] = pending
            else:
                parsed = parse_value(name, value, profiles)
                spec = parsed.get(name)
                # 段6da: 配置時に負になる式に備えて直前の指定を残す。
                if isinstance(spec, (IntrinsicWidth, IntrinsicLimit)) and isinstance(spec.limit, Relative):
                    previous = result.get(name, normal.get(name))
                    if not isinstance(previous, Pending):
                        spec.previous = previous
                result.update(parsed)
        except ValueError:
            continue
    normal.update(important)
    normal.important.update(important)
    return normal


LENGTH = re.compile(r"([+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+))(px|em|rem|%|cq(?:min|max|[whib]))?")
WIDTH_KEYS = ("width", "min-width", "max-width")
HEIGHT_KEYS = ("height", "min-height", "max-height")
CONTENT_SIZES = ("min-content", "max-content", "fit-content")
class IntrinsicWidth(str):
    # 段6cu: width: min-content / max-content / fit-content。width の値そのものに持たせ、var()・calc() の後勝ちにも追随する。
    # 様式の組み立ての先頭で取り出し、props の width は未指定（auto）に戻す（表・列など他の消費者には渡らない）。
    # 段6cv: fit-content(<長さ>) は limit に（数, %か）を持つ。min-width / max-width の内在寸法は lo / hi（IntrinsicLimit）に載せ替える。
    limit = previous = None
    lo = None
    hi = None
    border_box = False
    cq = None
    # 段6dz: 表のセルの fit-content（引数なし）の「利用できる幅」（外寸 px）。表を配置する間だけ表が設定し、なければ包含幅（列幅）。
    fit = None

    def __bool__(self):
        return True

    @property
    def kind(self):
        return str(self) or None


class IntrinsicLimit(str):
    # 段6cv: min-width / max-width の min-content / max-content / fit-content / fit-content(<長さ>)。値そのものに持たせる。
    limit = previous = None


def column_limit(value, cq=None):
    # 段6cv: 列（col・colgroup）の min-width / max-width。内在寸法（IntrinsicLimit）は列では解釈せず auto と同じ None に戻す。
    if isinstance(value, IntrinsicLimit):
        return None
    return value._replace(cq=cq) if isinstance(value, Relative) else value


def content_size(value, *, width=False):
    # 段6cv: 内在寸法キーワード（fit-content(<長さ>) を含む）なら (種類, 上限) を返す。上限は (数, %か) または配置時に解決する Relative。
    if value in CONTENT_SIZES:
        return value, None
    if not (value.startswith("fit-content(") and value.endswith(")")):
        return None
    arg = value[len("fit-content("):-1].strip()
    if arg.startswith("calc("):
        parsed = calculate(arg)
        if not parsed or parsed[1] is False:
            return None
        if "%" in arg or parsed[0] is None:
            return "fit-content", Relative(arg)
        if parsed[0] < 0:
            return None
        return "fit-content", (min(1638400, parsed[0]), False)
    if match := LENGTH.fullmatch(arg):
        number, unit = float(match[1]), match[2]
        if number < 0 or not math.isfinite(number) or (not unit and number):
            return None
        if unit and unit.startswith("cq"):
            # 段6dc: 高さの fit-content() も cq 単位の直接引数を解釈する（幅と同じく配置時に解決する式にする）。
            return "fit-content", Relative(f"calc({arg})")
        if unit in ("em", "rem"):
            number *= 16
        return "fit-content", (min(1638400, number), unit == "%")
    return None


CONTENT_HEIGHT = "content"   # height: min-content 等の値（指定なしと同じだが、aspect-ratio で高さを決めない）
SIZE_KEYS = WIDTH_KEYS + HEIGHT_KEYS
# 段6bc: position:relative のずらし量。負の値と auto を受け付け、継承しない。
OFFSET_KEYS = ("top", "right", "bottom", "left")
# 段6bh: display:flex の限定対応。gap と flex-basis は長さ（負の値は不可）。
GAP_KEYS = ("gap", "row-gap", "column-gap")
FLEX_LENGTHS = ("row-gap", "column-gap", "flex-basis")
LENGTH_KEYS = SIZE_KEYS + OFFSET_KEYS + FLEX_LENGTHS
FLEX_DIRECTIONS = ("row", "row-reverse", "column", "column-reverse")
FLEX_WRAPS = ("nowrap", "wrap", "wrap-reverse")
FLEX_JUSTIFY = {"flex-start": "start", "start": "start", "left": "left", "normal": "normal",
                "flex-end": "end", "end": "end", "right": "right", "center": "center",
                "space-between": "between", "space-around": "around", "space-evenly": "evenly",
                "stretch": "stretch"}
ALIGN_CONTENT = {"flex-start": "start", "start": "start", "normal": "normal",
                 "flex-end": "end", "end": "end", "center": "center",
                 "space-between": "between", "space-around": "around", "space-evenly": "evenly",
                 "stretch": "stretch"}
FLEX_ALIGN = {"stretch": "stretch", "normal": "stretch", "flex-start": "start", "start": "start",
              "self-start": "start", "baseline": "start", "flex-end": "end", "end": "end",
              "self-end": "end", "center": "center"}
# 配置領域（flex コンテナ）ごとに flex アイテムとして並べる子の上限。超えた分は縦に積む。
MAX_FLEX_ITEMS = 64
FLEX_DEFAULTS = {"flex-direction": "row", "flex-wrap": "nowrap", "justify-content": "normal",
                 "align-items": "stretch", "align-self": None, "order": 0, "flex-grow": 0.0,
                 "flex-shrink": 1.0, "flex-basis": None, "row-gap": (0.0, False), "column-gap": (0.0, False)}
FlexBox = namedtuple("FlexBox", "direction wrap row_gap column_gap justify align align_content inline",
                     defaults=("normal", False))
FlexItem = namedtuple("FlexItem", "order grow shrink basis align border_box", defaults=(False,))
# 段6bi・段6bj・段6bk: display:grid / inline-grid の限定対応。トラックは ("len", px)・("pct", %)・
# ("fr", 数)・("auto",)・("minmax", lo, hi) と、配置時に展開する ("auto-fill"|"auto-fit", (トラック, ...))。
GridBox = namedtuple("GridBox",
                     "columns rows areas row_gap column_gap justify align justify_content align_content "
                     "auto_flow auto_columns auto_rows inline",
                     defaults=(("row", False), (), (), False))
GridItem = namedtuple("GridItem", "order align justify col_start col_end row_start row_end")
VERTICAL_ALIGNS = frozenset(("baseline", "sub", "super", "text-top", "text-bottom", "middle", "top", "bottom"))
InlineGrid = namedtuple("InlineGrid", "frame index blocks style valign is_table", defaults=(None, False))
# 段6bo: display:inline-block の枠の印（flex の位置に置く）。中身は通常の流れ（ブロックの並び）で、行内の 1 つの箱になる。
# kind: "inline"（行内の箱）・"flow-root"（浮動要素を内包するブロック）・"table"（収縮幅のブロック。display:table と、中央寄せする table 要素）。
BlockBox = namedtuple("BlockBox", "inline kind", defaults=("inline",))
MAX_GRID_TRACKS = 32
MAX_GRID_ITEMS = 64
MAX_GRID_LINE = 65
GRID_JUSTIFY = {"stretch": "stretch", "normal": "stretch", "flex-start": "start", "start": "start",
                "self-start": "start", "left": "start", "baseline": "start", "flex-end": "end",
                "end": "end", "self-end": "end", "right": "end", "center": "center"}
GRID_DEFAULTS = {"grid-template-columns": (), "grid-template-rows": (), "grid-template-areas": (),
                 "grid-auto-flow": ("row", False), "grid-auto-columns": (), "grid-auto-rows": (),
                 "justify-items": "stretch", "justify-self": None, "align-content": "normal",
                 "grid-column-start": None, "grid-column-end": None,
                 "grid-row-start": None, "grid-row-end": None}
FLEX_DEFAULTS.update(GRID_DEFAULTS)
TRACK_WORD = re.compile(r"([0-9]*\.[0-9]+|[0-9]+)(px|em|rem|%|fr)?")
AREA_NAME = re.compile(r"(?:[A-Za-z_\u0080-\uffff]|-[A-Za-z_\u0080-\uffff])[A-Za-z0-9_\-\u0080-\uffff]*")
AREA_STRING = re.compile(r'"([^"\\\n\r\f]*)"|\'([^\'\\\n\r\f]*)\'')
AREA_CELL = re.compile(r"\s+|(\.+)|((?:[A-Za-z_\u0080-\uffff]|-[A-Za-z_\u0080-\uffff])[A-Za-z0-9_\-\u0080-\uffff]*)|(\S)")
GRID_AREA_RESERVED = frozenset(("initial", "inherit", "unset", "revert", "revert-layer", "span"))


class TrackList(tuple):
    # 行名つきのトラック一覧。`names[i]` は i 番目の線（0 起点。長さは トラック数 + 1）の名前の組。
    # 比較と hash は名前も含める。行名がないときは names が None。
    names = None
    auto_names = None     # repeat(auto-fill|auto-fit, ...) の 1 回ぶんの中の行名（トラック数 + 1 本の線ぶん。段6bn）

    def __new__(cls, tracks=(), names=None, auto_names=None):
        self = super().__new__(cls, tracks)
        self.names = names
        self.auto_names = auto_names
        return self

    def __eq__(self, other):
        return (tuple.__eq__(self, other) and getattr(other, "names", None) == self.names
                and getattr(other, "auto_names", None) == self.auto_names)

    def __ne__(self, other):
        return not self.__eq__(other)

    def __hash__(self):
        return hash((tuple(self), self.names, self.auto_names))


class Subgrid(tuple):
    # 段6bn: `grid-template-columns|rows: subgrid [名前 ...] ...`。トラックは持たず（空の組）、親 grid のトラックを
    # 配置時に引き継ぐ。`names[i]` は i 番目の線に足す行名の組（足りない分は名前なし）。
    names = ()

    def __new__(cls, names=()):
        self = super().__new__(cls, ())
        self.names = names
        return self

    def __eq__(self, other):
        return isinstance(other, Subgrid) and other.names == self.names

    def __ne__(self, other):
        return not self.__eq__(other)

    def __hash__(self):
        return hash(("subgrid", self.names))


MAX_LINE_NAMES = 16
MAX_CALC_TOKENS = 64
MAX_CALC_DEPTH = 8
CALC_NUMBER = re.compile(r"([0-9]*\.[0-9]+|[0-9]+)(px|em|rem|%)?")
LINE_IDENT = re.compile(r"(?:[A-Za-z_\u0080-\uffff]|-[A-Za-z_\u0080-\uffff])[A-Za-z0-9_\-\u0080-\uffff]*")
LINE_RESERVED = frozenset(("auto", "span", "none", "initial", "inherit", "unset", "revert", "revert-layer"))
INTRINSIC_TRACKS = ("min-content", "max-content")


def _calc_tokens(text):
    # 数・演算子・括弧へ分ける。`+` `-` は前後に空白が要る（符号は数の直前のみ）。入れ子の `calc(` は括弧として扱う。
    tokens, i, n = [], 0, len(text)
    while i < n:
        ch = text[i]
        if ch.isspace():
            i += 1
            continue
        if len(tokens) > MAX_CALC_TOKENS:
            return None
        if text.startswith("calc(", i):
            tokens.append(("(",))
            i += 5
        elif ch in "()*/":
            tokens.append((ch,))
            i += 1
        elif ch in "+-":
            prev = tokens[-1] if tokens else None
            sign = prev is None or prev[0] in ("(", "+", "-", "*", "/")
            if sign and i + 1 < n and (text[i + 1].isdigit() or text[i + 1] == "."):
                match = CALC_NUMBER.match(text, i + 1)
                if not match:
                    return None
                value = float(match[1]) * (-1 if ch == "-" else 1)
                if not math.isfinite(value):
                    return None
                tokens.append(("num", value, match[2]))
                i = match.end()
            elif not sign and i > 0 and text[i - 1].isspace() and i + 1 < n and text[i + 1].isspace():
                tokens.append((ch,))
                i += 1
            else:
                return None
        else:
            match = CALC_NUMBER.match(text, i)
            if not match:
                return None
            value = float(match[1])
            if not math.isfinite(value):
                return None
            tokens.append(("num", value, match[2]))
            i = match.end()
    return tokens


def parse_calc(text):
    # calc() の中身を (px, pct) の一次式にする（長さ・% の加減算、数との乗除算）。不正・ゼロ除算・長さでない結果は None。
    tokens = _calc_tokens(text)
    if not tokens:
        return None
    pos = 0

    def peek():
        return tokens[pos][0] if pos < len(tokens) else None

    # 値は (kind, number, px, pct)。kind は "n"（数）か "l"（長さ・%）。
    def expr(depth):
        nonlocal pos
        left = term(depth)
        while left is not None and peek() in ("+", "-"):
            op = tokens[pos][0]
            pos += 1
            right = term(depth)
            if right is None or right[0] != left[0]:
                return None
            sign = 1 if op == "+" else -1
            left = (left[0], left[1] + sign * right[1], left[2] + sign * right[2], left[3] + sign * right[3])
        return left

    def term(depth):
        nonlocal pos
        left = factor(depth)
        while left is not None and peek() in ("*", "/"):
            op = tokens[pos][0]
            pos += 1
            right = factor(depth)
            if right is None:
                return None
            if op == "*":
                if left[0] == "n":
                    left, right = right, left
                if right[0] != "n":
                    return None
                k = right[1]
                left = (left[0], left[1] * k, left[2] * k, left[3] * k)
            else:
                if right[0] != "n" or right[1] == 0:
                    return None
                k = right[1]
                left = (left[0], left[1] / k, left[2] / k, left[3] / k)
        return left

    def factor(depth):
        nonlocal pos
        if depth > MAX_CALC_DEPTH or pos >= len(tokens):
            return None
        token = tokens[pos]
        if token[0] == "(":
            pos += 1
            value = expr(depth + 1)
            if value is None or peek() != ")":
                return None
            pos += 1
            return value
        if token[0] != "num":
            return None
        pos += 1
        _, number, unit = token
        if unit is None:
            return ("n", number, 0.0, 0.0)
        if unit == "%":
            return ("l", 0.0, 0.0, number)
        return ("l", 0.0, number * (16 if unit in ("em", "rem") else 1), 0.0)

    result = expr(0)
    if result is None or pos != len(tokens) or result[0] != "l":
        return None
    if not (math.isfinite(result[2]) and math.isfinite(result[3])):
        return None  # 桁あふれで inf・nan になる式は不正
    return result[2], result[3]


def _calc_track(body):
    value = parse_calc(body)
    if value is None:
        return None
    px, pct = value
    if px < 0 and pct == 0 or pct < 0 and px == 0 or px < 0 and pct < 0:
        return None
    px = min(1638400.0, px)
    if pct == 0:
        return ("len", px)
    if px == 0:
        return ("pct", min(1638400.0, pct))
    return ("calc", px, min(1638400.0, pct))


def _is_calc_word(word):
    return word.startswith("calc(") and word.endswith(")")


CQ_TRACK_UNIT = re.compile(r"\[[^\]]*\]|(?<![\w.])(-?(?:[0-9]*\.[0-9]+|[0-9]+))(cq(?:w|i|h|b|min|max))(?![\w-])", re.I)


class CqTracks(str):
    # 段6cy: cq 単位を含む grid のトラック指定。コンテナの寸法が分かる枠の組み立てで px に置き換えてから解釈する。
    pass


def resolve_cq_tracks(text, cq):
    # <数>cqw 等を、コンテナの寸法 cq = (幅, 高さ) で求めた px の語に置き換える。
    def px(match):
        if match[2] is None:
            return match[0]   # 行名（[...]）の中は置き換えない（`[x-50cqw]` は行名のまま）。
        result = calculate(f"calc({match[1]}{match[2].lower()})", 16, cq)
        value = result[0] if result and result[0] is not None else 0
        return f"{max(-1638400.0, min(1638400.0, value)):.4f}px"

    return CQ_TRACK_UNIT.sub(px, str(text))


CQ_PROBES = tuple((w, h) for w in (0, 10000, 1000000) for h in (0, 10000, 1000000))


def has_cq_unit(text):
    # 行名（[...]）の外に cq 単位があるか。
    return any(match[2] is not None for match in CQ_TRACK_UNIT.finditer(text))


def cq_tracks_valid(text, parse):
    # cq を 0px と大きい値の組み合わせ（幅・高さを 0・10000・1000000 で振った 9 通り）で置き換え、どれかで解釈できれば書き方は有効。
    return any(parse(resolve_cq_tracks(text, size)) is not None for size in CQ_PROBES)


def deferred_tracks(text, parse):
    # 段6cz: 省略形も長手ごとに保持し、後続の宣言で片方だけ上書きできるようにする。
    if has_cq_unit(text):
        return CqTracks(text) if cq_tracks_valid(text, parse) else None
    return parse(text)


def grid_track(word):
    if word == "auto":
        return ("auto",)
    if word in INTRINSIC_TRACKS:
        return (word,)
    if _is_calc_word(word):
        return _calc_track(word[5:-1])
    match = TRACK_WORD.fullmatch(word)
    if not match or (not match[2] and float(match[1])):
        return None
    number, unit = min(1638400.0, float(match[1])), match[2]
    if unit in ("em", "rem"):
        number *= 16
    return ("fr" if unit == "fr" else "pct" if unit == "%" else "len", number)


def _split_grid_tokens(text):
    # 空白で区切る。括弧の入れ子は 5 段まで。最上位の `[...]`（行名）は 1 語にする。
    tokens, depth, start, bracket = [], 0, None, False
    for i, ch in enumerate(text):
        if bracket:
            if ch == "]":
                tokens.append(text[start:i + 1])
                start, bracket = None, False
            elif ch in "[()":
                return None
        elif ch == "[" and depth == 0:
            if start is not None:
                return None
            start, bracket = i, True
        elif ch == "(":
            if start is None:
                return None
            depth += 1
            if depth > 5:
                return None
        elif ch == ")":
            depth -= 1
            if depth < 0:
                return None
            if depth == 0:
                tokens.append(text[start:i + 1])
                start = None
        elif ch.isspace():
            if depth == 0 and start is not None:
                tokens.append(text[start:i])
                start = None
        elif start is None:
            start = i
    if depth != 0 or bracket:
        return None
    if start is not None:
        tokens.append(text[start:])
    return tokens


def _split_top_comma(text):
    parts, depth, begin = [], 0, 0
    for i, ch in enumerate(text):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth < 0:
                return None
        elif ch == "," and depth == 0:
            parts.append(text[begin:i])
            begin = i + 1
    if depth != 0:
        return None
    parts.append(text[begin:])
    return parts


def _grid_track_item(token):
    if token.startswith("minmax(") and token.endswith(")"):
        parts = _split_top_comma(token[7:-1])
        if parts is None or len(parts) != 2:
            return None
        hi_text = parts[1].strip()
        if hi_text.startswith("fit-content(") and hi_text.endswith(")"):
            # 段6co: minmax(auto, fit-content(<長さ>)) は fit-content(<長さ>) と同じ（下限は auto の内容の最小）。
            fit = _grid_track_item(hi_text)
            if fit is None:
                return None
            if parts[0].strip().lower() == "auto":
                return fit
            # 段6cq: minmax(<長さ・%・calc()>, fit-content(<長さ>)) は、下限を保ったまま fit-content の大きさまで伸びる。
            lo = grid_track(parts[0].strip())
            if lo is not None and lo[0] in ("len", "pct", "calc"):
                return ("minmax", lo, fit)
            return None
        lo, hi = grid_track(parts[0].strip()), grid_track(hi_text)
        if lo is None or hi is None or lo[0] == "fr":
            return None
        return ("minmax", lo, hi)
    if token.startswith("fit-content(") and token.endswith(")"):
        arg = grid_track(token[12:-1].strip())
        if arg is None or arg[0] not in ("len", "pct", "calc"):
            return None
        return ("fit-content", arg)
    if "(" in token and not _is_calc_word(token):
        return None
    if ")" in token and not _is_calc_word(token):
        return None
    return grid_track(token)


def _is_fixed_track(track):
    if track[0] in ("len", "pct", "calc"):
        return True
    if track[0] == "minmax":
        return track[1][0] in ("len", "pct", "calc") or track[2][0] in ("len", "pct", "calc")
    return False


def _uses_new_grid_syntax(track):
    # 段6bl で加えた書き方（calc()・min-content・max-content・fit-content()）を含むか。
    if track[0] in ("calc", "min-content", "max-content", "fit-content"):
        return True
    return track[0] == "minmax" and (_uses_new_grid_syntax(track[1]) or _uses_new_grid_syntax(track[2]))


def _has_intrinsic(track):
    # min-content・max-content・fit-content() を（minmax() の中を含めて）含むか。
    if track[0] in INTRINSIC_TRACKS or track[0] == "fit-content":
        return True
    return track[0] == "minmax" and (_has_intrinsic(track[1]) or _has_intrinsic(track[2]))


def _line_names(token):
    # `[a b]` の中身を名前の組にする。名前は大文字小文字を区別する識別子。不正は None。
    names = tuple(token[1:-1].split())
    if len(names) > MAX_LINE_NAMES:
        return None
    for name in names:
        if not LINE_IDENT.fullmatch(name) or name.lower() in LINE_RESERVED:
            return None
    return names


def grid_tracks(value):
    # none | <トラック>+ 。トラックは長さ・%・fr・auto・calc()・min-content・max-content・fit-content()・minmax() と
    # repeat(<回数|auto-fill|auto-fit>, <トラック>+)。トラックの前後に行名 `[名前 ...]` を置ける（段6bl）。
    # 値の組み合わせが解釈できないときは None（宣言を無視）。固定展開が MAX_GRID_TRACKS を超えるとき、
    # 段6bl の書き方（行名・calc()・内在寸法）を含む宣言は 32 本で切り詰め、含まない宣言は従来どおり None。
    text = value.strip()
    if text.lower() == "none":
        return ()
    tokens = _split_grid_tokens(text)
    if not tokens:
        return None
    if tokens[0].lower() == "subgrid":
        # 段6bn: `subgrid` に続けて線の名前 `[名前 ...]` だけを置ける（線の本数は MAX_GRID_TRACKS + 1 まで）。
        names = []
        for word in tokens[1:]:
            if not word.startswith("[") or len(names) > MAX_GRID_TRACKS:
                return None
            found = _line_names(word)
            if found is None:
                return None
            names.append(found)
        return Subgrid(tuple(names))
    tracks = []
    auto_names = None
    lines = [[]]          # 線ごとの名前（線 i は トラック i の前）
    auto_repeat = False
    fixed_count = 0
    truncated = False
    new_syntax = False
    named = False

    def add_names(names):
        # 1 本の線へまとめた名前は MAX_LINE_NAMES 個まで。超えたら False（宣言を無視）。
        nonlocal named
        if names and not truncated:
            named = True
            line = lines[-1]
            for n in names:
                if n not in line:
                    line.append(n)
            if len(line) > MAX_LINE_NAMES:
                return False
        return True

    def add_track(track):
        # 32 本を超える分は加えない（切り詰め。後続の語は検査だけ続ける）。
        nonlocal fixed_count, new_syntax, truncated
        if truncated:
            return
        if fixed_count >= MAX_GRID_TRACKS:
            truncated = True
            return
        new_syntax = new_syntax or _uses_new_grid_syntax(track)
        fixed_count += 1
        tracks.append(track)
        lines.append([])

    for token in tokens:
        if token.startswith("["):
            names = _line_names(token)
            if names is None or not add_names(names):
                return None
        elif token.lower().startswith("repeat(") and token.endswith(")"):
            body = token[7:-1]
            comma = body.find(",")
            if comma < 0:
                return None
            head, rest = body[:comma].strip().lower(), body[comma + 1:].strip()
            inner_tokens = _split_grid_tokens(rest)
            if not inner_tokens:
                return None
            inner = []       # ("N", 名前の組) か ("T", トラック) の並び
            for word in inner_tokens:
                if word.startswith("["):
                    names = _line_names(word)
                    if names is None:
                        return None
                    inner.append(("N", names))
                else:
                    item = _grid_track_item(word.lower())
                    if item is None:
                        return None
                    inner.append(("T", item))
            inner_tracks = [e[1] for e in inner if e[0] == "T"]
            if not inner_tracks:
                return None
            if head in ("auto-fill", "auto-fit"):
                # 自動繰り返しの中は、回数を決められる固定のトラック（長さ・%・calc()、または片側が固定の minmax()。
                # 反対側に min-content・max-content を置ける）と行名。内在寸法だけのトラックは CSS でも不正（段6bn）。
                if auto_repeat or not all(_is_fixed_track(t) for t in inner_tracks):
                    return None
                inner_lines = [[]]
                for kind, entry in inner:
                    if kind == "T":
                        inner_lines.append([])
                    else:
                        for n in entry:
                            if n not in inner_lines[-1]:
                                inner_lines[-1].append(n)
                        if len(inner_lines[-1]) > MAX_LINE_NAMES:
                            return None
                if any(inner_lines):
                    auto_names = tuple(tuple(line) for line in inner_lines)
                # 1 回ぶんと他のトラックを合わせて MAX_GRID_TRACKS を超える宣言は、従来どおり無視する。
                if truncated or fixed_count + len(inner_tracks) > MAX_GRID_TRACKS:
                    return None
                auto_repeat = True
                new_syntax = new_syntax or any(_uses_new_grid_syntax(t) for t in inner_tracks)
                fixed_count += len(inner_tracks)
                tracks.append((head, tuple(inner_tracks)))
                lines.append([])
            elif re.fullmatch(r"[0-9]{1,3}", head) and int(head) >= 1:
                count = int(head)
                if count > MAX_GRID_TRACKS and not (new_syntax or named or any(
                        _uses_new_grid_syntax(t) for t in inner_tracks)
                        or len(inner_tracks) != len(inner)):
                    return None
                for _ in range(0 if truncated else min(count, MAX_GRID_TRACKS)):
                    for kind, entry in inner:
                        if kind == "T":
                            add_track(entry)
                        elif not add_names(entry):
                            return None
                    if truncated:
                        break
            else:
                return None
        else:
            track = _grid_track_item(token.lower())
            if track is None:
                return None
            add_track(track)
    if truncated and not (new_syntax or named):
        return None
    if auto_repeat and any(t[0] not in ("auto-fill", "auto-fit") and not _is_fixed_track(t) for t in tracks):
        return None
    if not tracks:
        return None
    if named or auto_names:
        return TrackList(tracks, tuple(tuple(names) for names in lines), auto_names)
    return tuple(tracks)


def concrete_track(track, base, scale):
    # calc() を、% の基準（base。確定しないときは None）が分かった時点の長さへ直す。
    # % を含む calc() は基準が未確定なら auto 扱い。結果が負なら 0 に切り上げる。
    kind = track[0]
    if kind == "calc":
        if base is None:
            return ("auto",)
        return ("len", max(0.0, track[1] + base / scale * track[2] / 100))
    if kind == "minmax":
        return ("minmax", concrete_track(track[1], base, scale), concrete_track(track[2], base, scale))
    if kind == "fit-content":
        inner = concrete_track(track[1], base, scale)
        return ("auto",) if inner[0] == "auto" else ("fit-content", inner)
    if kind in ("auto-fill", "auto-fit"):
        return (kind, tuple(concrete_track(t, base, scale) for t in track[1]))
    return track


def concrete_tracks(tracks, base, scale):
    result = tuple(concrete_track(t, base, scale) for t in tracks)
    if isinstance(tracks, TrackList):
        return TrackList(result, tracks.names, tracks.auto_names)   # 行名は引き継ぐ
    return result


def _fixed_track_size(track, avail, scale):
    if track[0] == "len":
        return round(track[1] * scale)
    if track[0] == "pct":
        return round(avail * track[1] / 100) if avail is not None else 0
    if track[0] == "minmax":
        lo, hi = track[1], track[2]
        lo_fixed, hi_fixed = lo[0] in ("len", "pct"), hi[0] in ("len", "pct")
        lo_px = _fixed_track_size(lo, avail, scale) if lo_fixed else 0
        hi_px = _fixed_track_size(hi, avail, scale) if hi_fixed else 0
        if hi_fixed:
            return max(lo_px, hi_px) if lo_fixed else hi_px
        return lo_px
    return 0


def _merge_names(*groups):
    merged = []
    for group in groups:
        for name in group or ():
            if name not in merged:
                merged.append(name)
    return tuple(merged[:MAX_LINE_NAMES])


def expand_line_names(names, auto_names, pos, k, n):
    # 展開前の線ごとの名前（names。自動繰り返しは 1 本ぶん）と、1 回ぶんの中の名前（auto_names）から、
    # 展開後（自動繰り返しを n 回に広げた後）の線ごとの名前を作る。繰り返しの境目の線は両側の名前を合わせる。
    if names is None:
        return None
    inner = auto_names or ((),) * (k + 1)
    out = [tuple(x) for x in names[:pos]]
    out.append(_merge_names(names[pos], inner[0]))
    for rep in range(n):
        out.extend(inner[1:k])
        if rep < n - 1:
            out.append(_merge_names(inner[k], inner[0]))
        else:
            out.append(_merge_names(inner[k], names[pos + 1] if pos + 1 < len(names) else ()))
    out.extend(tuple(x) for x in names[pos + 2:])
    return tuple(out)


def expand_grid_tracks(tracks, avail, gap, scale):
    # repeat(auto-fill/auto-fit, ...) を利用可能寸法から展開する。MAX_GRID_TRACKS を超える場合は切り詰める。
    # 戻り値は (展開後のトラック, auto-fit の索引, 展開後の線ごとの名前（行名がなければ None）)。
    for pos, entry in enumerate(tracks):
        if entry[0] in ("auto-fill", "auto-fit"):
            mode, inner = entry
            other = [t for i, t in enumerate(tracks) if i != pos]
            k_other, k_rep = len(other), len(inner)
            max_n = max(1, (MAX_GRID_TRACKS - k_other) // k_rep)
            if avail is None:
                n = 1
            else:
                other_sum = sum(_fixed_track_size(t, avail, scale) for t in other)
                rep_sum = sum(_fixed_track_size(t, avail, scale) for t in inner)
                denom = rep_sum + k_rep * gap
                numer = avail - other_sum - (k_other - 1) * gap
                n = max_n if denom <= 0 else max(1, min(max_n, int(numer // denom)))
            expanded = list(tracks[:pos]) + list(inner) * n + list(tracks[pos + 1:])
            fit_indices = set(range(pos, pos + k_rep * n)) if mode == "auto-fit" else set()
            names = getattr(tracks, "names", None)
            return expanded, fit_indices, expand_line_names(names, getattr(tracks, "auto_names", None), pos, k_rep, n)
    return list(tracks), set(), getattr(tracks, "names", None)


def _split_top_slash(text):
    # 括弧・`[]`・引用符の外の `/` で分ける。閉じていないときは None。
    parts, depth, begin, quote, bracket = [], 0, 0, None, False
    for i, ch in enumerate(text):
        if quote:
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif bracket:
            if ch == "]":
                bracket = False
        elif ch == "[":
            bracket = True
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth < 0:
                return None
        elif ch == "/" and depth == 0:
            parts.append(text[begin:i])
            begin = i + 1
    if depth or quote or bracket:
        return None
    parts.append(text[begin:])
    return parts


def _template_rows_with_areas(text):
    # `[名前]? "領域の行" <高さ>? [名前]? ...` を (行の一覧, 領域) にする。不正は None。
    # 文字列は grid-template-areas と同じ規則で検査し、行の高さは省略すると auto。
    lines, tracks, strings = [[]], [], []
    pos, last_string = 0, False
    while pos < len(text):
        if text[pos].isspace():
            pos += 1
            continue
        if text[pos] in "\"'":
            match = AREA_STRING.match(text, pos)
            if not match:
                return None
            if len(tracks) >= MAX_GRID_TRACKS:
                return None
            strings.append(match[0])
            tracks.append(("auto",))
            lines.append([])
            pos, last_string = match.end(), True
            continue
        if text[pos] == "[":
            end = text.find("]", pos)
            if end < 0:
                return None
            names = _line_names(text[pos:end + 1])
            if names is None:
                return None
            for n in names:
                if n not in lines[-1]:
                    lines[-1].append(n)
            if len(lines[-1]) > MAX_LINE_NAMES:
                return None
            pos, last_string = end + 1, False
            continue
        end, depth = pos, 0
        while end < len(text) and (depth or not text[end].isspace()):
            depth += (text[end] == "(") - (text[end] == ")")
            end += 1
        if not last_string:
            return None            # 高さは文字列のすぐ後ろにだけ置ける
        track = deferred_tracks(text[pos:end].lower(), _grid_track_item)
        if track is None:
            return None
        tracks[-1] = track
        pos, last_string = end, False
    if not strings:
        return None
    areas = grid_areas(" ".join(strings))
    if areas is None or not areas:
        return None
    rows = TrackList(tracks, tuple(tuple(line) for line in lines)) if any(lines) else tuple(tracks)
    return rows, areas


def grid_template(value):
    # 段6bn: grid-template 短縮形。対応する形:
    #   none
    #   <rows> / <columns>      （どちらも grid-template-rows / -columns の値。`none`・repeat()・行名可。subgrid は不可）
    #   [名前]? "領域" <高さ>? [名前]? ... [ / <columns> ]   （領域名つきの形。列は省略すると none）
    # 対応外（`grid-template: auto-flow ...` など grid 本体の短縮形）は宣言を無視する。
    text = value.strip()
    if text.lower() == "none":
        return {"grid-template-columns": (), "grid-template-rows": (), "grid-template-areas": ()}
    parts = _split_top_slash(text)
    if parts is None or len(parts) > 2 or not parts[0].strip():
        return {}
    rows_text = parts[0].strip()
    columns = ()
    if len(parts) == 2:
        columns = deferred_tracks(parts[1].strip(), grid_tracks) if parts[1].strip() else None
        if columns is None or isinstance(columns, Subgrid):
            return {}
    if "\"" in rows_text or "'" in rows_text:
        parsed = _template_rows_with_areas(rows_text)
        if parsed is None:
            return {}
        rows, areas = parsed
    else:
        if len(parts) != 2:
            return {}
        rows, areas = deferred_tracks(rows_text, grid_tracks), ()
        if rows is None or isinstance(rows, Subgrid):
            return {}
    return {"grid-template-columns": columns, "grid-template-rows": rows, "grid-template-areas": areas}


def grid_areas(value):
    # none | <文字列>+。各文字列は空白区切りの領域名または空セル（.+）。
    # 列数不一致・空行・不正文字・非矩形（L字や分離領域）・上限超過は None（宣言を無視）。
    stripped = value.strip()
    if stripped.lower() == "none":
        return ()
    rows, pos = [], 0
    while pos < len(stripped):
        match = AREA_STRING.match(stripped, pos)
        if not match:
            return None
        text = match[1] if match[1] is not None else match[2]
        cells = []
        for token in AREA_CELL.finditer(text):
            if token[3] is not None:
                return None
            if token[1] is not None:
                cells.append(None)
            elif token[2] is not None:
                cells.append(token[2])
        if not cells:
            return None
        rows.append(cells)
        pos = match.end()
        while pos < len(stripped) and stripped[pos].isspace():
            pos += 1
    if not rows or len(rows) > MAX_GRID_TRACKS:
        return None
    col_count = len(rows[0])
    if col_count > MAX_GRID_TRACKS or any(len(row) != col_count for row in rows):
        return None
    coords = {}
    for r, row in enumerate(rows):
        for c, cell in enumerate(row):
            if cell is not None:
                coords.setdefault(cell, []).append((r, c))
    entries = []
    for name, points in sorted(coords.items()):
        r0, r1 = min(r for r, _ in points), max(r for r, _ in points)
        c0, c1 = min(c for _, c in points), max(c for _, c in points)
        if len(points) != (r1 - r0 + 1) * (c1 - c0 + 1):
            return None
        entries.append((name, r0 + 1, r1 - r0 + 1, c0 + 1, c1 - c0 + 1))
    return (len(rows), col_count, tuple(entries))


def content_alignment(value):
    # 段6co: align-content の safe / unsafe（余りがあるときだけ効く本実装では修飾なしと同じ）と baseline
    # （first baseline は start、last baseline は end のフォールバック）。
    words = value.split()
    if len(words) == 2 and words[0] in ("safe", "unsafe") and words[1] in ("center", "start", "end", "flex-start", "flex-end"):
        return words[1]
    if words in (["baseline"], ["first", "baseline"]):
        return "start"
    if words == ["last", "baseline"]:
        return "end"
    return value


OVERFLOW_POSITIONS = ("start", "end", "center", "flex-start", "flex-end", "self-start", "self-end", "left", "right")


def resolve_content_mode(mode, free):
    # 段6dm: flex の align-content の safe-center / safe-end を、余り free に応じて修飾なしの揃えへ解く。
    # 収まる（free >= 0）なら修飾なしと同じ、はみ出す（free < 0）なら始端詰め。はみ出すときの space-between も始端詰め。
    if mode in ("safe-center", "safe-end"):
        if free < 0:
            return "start"
        return mode[5:]
    if free < 0 and mode == "between":
        return "start"
    return mode


def overflow_content_lead(mode, free):
    # 段6dm: はみ出し（free < 0）のときの先頭へのずらし量。center・around・evenly は両側、end は終端側へはみ出す。
    if mode == "end":
        return free
    if mode in ("center", "around", "evenly"):
        return int(round(free / 2))
    return 0


def cross_align_offset(align, delta):
    # 段6do: 交差軸の align-items / align-self のずらし量。delta は配置領域（行・セル・列）の
    # 大きさからアイテム外寸を引いた余り。修飾なし・unsafe は、はみ出す（delta < 0）ときも
    # center は両側・end は終端側へ出し、safe-center / safe-end は始端へ寄せる。
    # safe-start / safe-center-flip は wrap-reverse で交差軸の始端が反対側にある場合
    # （収まるときは start / center、はみ出すときは始端＝終端側へ寄せる）。
    if align == "center":
        return delta // 2
    if align == "end":
        return delta
    if align == "safe-center":
        return max(0, delta // 2)
    if align == "safe-end":
        return max(0, delta)
    if align == "safe-start":
        return min(0, delta)
    if align == "safe-center-flip":
        return delta // 2 if delta >= 0 else delta
    return 0


def used_container_height(container, scale, content=None):
    # 段6do 追補: 配置に使うコンテナの使用高さ。height に min-height / max-height を適用し
    # （min が max に勝つ）、内容依存の上下限（min-height / max-height: fit-content()。
    # container.content_bounds）も close_boxes と同じ順序で適用する。content は内容の高さ
    # （px、scale 済み）で、渡さない場合は数値の上下限だけを適用した確定高さ（height が
    # auto なら None）を返す。適用しないと height:50px;min-height:fit-content(100px) の
    # コンテナは内容高さまで広がるのに、収まるアイテムが 50px 基準で配置され上へはみ出す。
    height, low, high = container.heights
    if height is None and content is None:
        return None
    value = content if height is None else round(height * scale)
    if high is not None:
        value = min(value, round(high * scale))
    if content is not None and container.content_bounds:
        if "max-height" in container.content_bounds:
            value = min(value, content)
        if "min-height" in container.content_bounds:
            value = max(value, content)
    return max(value, round((low or 0) * scale))


def overflow_alignment(value, table, safe_grid=False, safe_flex=False):
    # 段6dj: <overflow-position> <揃え位置>（safe / unsafe 修飾付き）。table は修飾なしの揃え値の表。
    # 修飾なし・unsafe は同じ位置。safe は、収まる場合は修飾なしと同じで、はみ出す場合だけ始端へ寄せる。
    # safe_grid（grid の justify-items / justify-self）では、はみ出す箱が左へ出る配置（center・end）だけを
    # "safe-center" / "safe-end" として持つ（配置時に収まるかを見て決める）。それ以外の揃えは、はみ出しても始端から詰める
    # 既存の配置で始端へのはみ出しが起きないため、修飾なしと同じ。無効な形は None。
    words = value.split()
    if len(words) != 2 or words[0] not in ("safe", "unsafe") or words[1] not in OVERFLOW_POSITIONS or words[1] not in table:
        return None
    result = table[words[1]]
    if (safe_grid or safe_flex) and words[0] == "safe" and result in ("center", "end"):
        return "safe-" + result
    return result


GRID_AUTO_RESET = {"grid-auto-flow": ("row", False), "grid-auto-columns": (), "grid-auto-rows": ()}
AUTO_FLOW_WORD = re.compile(r"auto-flow(?=\s|$)", re.I)
DENSE_WORD = re.compile(r"dense(?=\s|$)", re.I)


def grid_shorthand(value):
    # 段6co: grid 短縮形。grid-template の形に加えて、
    #   auto-flow [dense] [<自動行>] / <列>      （grid-auto-flow: row）
    #   <行> / auto-flow [dense] [<自動列>]      （grid-auto-flow: column）
    # 対応外の書き方は宣言を無視する。どの形でも、短縮形が設定する暗黙トラックの長手は（書かなければ）初期値に戻す。
    text = value.strip()
    parts = _split_top_slash(text)
    if parts is None or len(parts) != 2:
        template = grid_template(value)
        return {**GRID_AUTO_RESET, **template} if template else {}
    left, right = parts[0].strip(), parts[1].strip()

    def flow(words):
        # words: auto-flow [dense] [<自動トラック>]。 (dense, 自動トラック) を返す。
        rest = AUTO_FLOW_WORD.sub("", words, count=1).strip()
        dense = False
        if match := DENSE_WORD.match(rest):
            dense, rest = True, rest[match.end():].strip()
        auto = ()
        if rest:
            auto = deferred_tracks(rest.lower(), grid_auto_tracks)
            if auto is None:
                return None
        return dense, auto

    if AUTO_FLOW_WORD.match(left):
        if AUTO_FLOW_WORD.match(right):
            return {}
        columns = deferred_tracks(right, grid_tracks)
        parsed = flow(left)
        if columns is None or isinstance(columns, Subgrid) or parsed is None:
            return {}
        return {"grid-template-columns": columns, "grid-template-rows": (), "grid-template-areas": (),
                "grid-auto-flow": ("row", parsed[0]), "grid-auto-rows": parsed[1], "grid-auto-columns": ()}
    if AUTO_FLOW_WORD.match(right):
        rows = deferred_tracks(left, grid_tracks)
        parsed = flow(right)
        if rows is None or isinstance(rows, Subgrid) or parsed is None:
            return {}
        return {"grid-template-rows": rows, "grid-template-columns": (), "grid-template-areas": (),
                "grid-auto-flow": ("column", parsed[0]), "grid-auto-columns": parsed[1], "grid-auto-rows": ()}
    template = grid_template(value)
    return {**GRID_AUTO_RESET, **template} if template else {}


def grid_auto_flow(value):
    # row | column | dense | row dense | dense row | column dense | dense column。
    words = value.split()
    if not 1 <= len(words) <= 2 or len(set(words)) != len(words):
        return None
    parts = set(words)
    if not parts <= {"row", "column", "dense"} or ("row" in parts and "column" in parts):
        return None
    return ("column" if "column" in parts else "row", "dense" in parts)


def grid_auto_tracks(value):
    # <トラック>+（repeat() と行名は不可。calc()・min-content・max-content・fit-content()・minmax() は可）。最大 MAX_GRID_TRACKS 個。
    tokens = _split_grid_tokens(value)
    if not tokens or len(tokens) > MAX_GRID_TRACKS:
        return None
    tracks = [_grid_track_item(token) for token in tokens]
    if None in tracks:
        return None
    return tuple(tracks)


def _line_ident(word):
    return word if LINE_IDENT.fullmatch(word) and word.lower() not in LINE_RESERVED else None


def grid_line_edge(value):
    # auto | <非ゼロ整数> | span <正の整数> | <名前> | <非ゼロ整数> <名前> | span <名前> | span <正の整数> <名前>。
    # 名前は大文字小文字を区別する（auto・span などの予約語は不可）。有効な auto は None、不正値は False を返す。
    text = value.strip()
    if text.lower() == "auto":
        return None
    if re.fullmatch(r"-?[1-9][0-9]{0,2}", text):
        num = int(text)
        return ("line", num) if -MAX_GRID_LINE <= num <= MAX_GRID_LINE else False
    words = text.split()
    if words and words[0].lower() == "span":
        rest = words[1:]
        if not 1 <= len(rest) <= 2:
            return False
        counts = [w for w in rest if re.fullmatch(r"[1-9][0-9]?", w)]
        names = [w for w in rest if w not in counts and _line_ident(w)]
        if len(counts) > 1 or len(names) > 1 or len(counts) + len(names) != len(rest):
            return False
        count = int(counts[0]) if counts else 1
        return ("spanname", names[0], count) if names else ("span", count)
    if len(words) == 1 and _line_ident(words[0]):
        return ("name", words[0], 1)
    if len(words) == 2:
        num, name = (words[0], words[1]) if re.fullmatch(r"-?[1-9][0-9]{0,2}", words[0]) else (words[1], words[0])
        if re.fullmatch(r"-?[1-9][0-9]{0,2}", num) and _line_ident(name) and -MAX_GRID_LINE <= int(num) <= MAX_GRID_LINE:
            return ("name", name, int(num))
    return False


def _copy_name(edge):
    return edge if edge is not None and edge[0] == "name" and edge[2] == 1 else None


def grid_line_shorthand(axis, value):
    # <端> | <開始端> / <終端>。grid-column-start/end または grid-row-start/end に展開する。
    parts = [part.strip() for part in value.split("/")]
    if len(parts) == 1:
        start = grid_line_edge(parts[0])
        if start is False:
            return {}
        return {f"{axis}-start": start, f"{axis}-end": _copy_name(start)}
    if len(parts) == 2:
        start, end = grid_line_edge(parts[0]), grid_line_edge(parts[1])
        if start is False or end is False:
            return {}
        return {f"{axis}-start": start, f"{axis}-end": end}
    return {}


def grid_area(value):
    # auto | <領域名> | <行開始> / <列開始> [/ <行終端> [/ <列終端>]]。4つの個別指定へ展開する。
    raw = value.strip()
    if not raw:
        return {}
    parts = [part.strip() for part in raw.split("/")]
    if len(parts) == 1:
        low = parts[0].lower()
        if low == "auto":
            return {"grid-row-start": None, "grid-column-start": None,
                    "grid-row-end": None, "grid-column-end": None}
        if AREA_NAME.fullmatch(parts[0]) and low not in GRID_AREA_RESERVED:
            mark = ("area", parts[0])
            return {"grid-row-start": mark, "grid-column-start": mark,
                    "grid-row-end": mark, "grid-column-end": mark}
        edge = grid_line_edge(parts[0])
        if edge is not False:
            return {"grid-row-start": edge, "grid-column-start": None,
                    "grid-row-end": None, "grid-column-end": None}
        return {}
    if not 2 <= len(parts) <= 4:
        return {}
    edges = [grid_line_edge(part) for part in parts]
    if any(edge is False for edge in edges):
        return {}
    # 省いた終端は、対応する始端が名前なら同じ名前（`<名前>-end` を引く）、そうでなければ auto。
    return {
        "grid-row-start": edges[0],
        "grid-column-start": edges[1],
        "grid-row-end": edges[2] if len(edges) >= 3 else _copy_name(edges[0]),
        "grid-column-end": edges[3] if len(edges) == 4 else _copy_name(edges[1]),
    }
FLOATS = ("left", "right", "none")
CLEARS = ("left", "right", "both", "none")
POSITIONS = ("static", "relative", "absolute", "fixed", "sticky")
# 配置領域（文書・表のセル）ごとに同時に回り込み対象とする浮動要素の上限。
MAX_FLOATS = 64
# 段6bd: 配置領域（文書・表のセル）ごとに絶対配置とする要素の上限。
MAX_ABSOLUTES = 64
# 段6be: 固定配置（文書ごと）・粘着配置（配置領域ごと）の上限と既定表示領域高さ。
MAX_FIXED = 64
MAX_STICKY = 64
DEFAULT_VIEWPORT_HEIGHT = 600
BoxStart = namedtuple("BoxStart", "style")
# 段6bg: 粘着要素の行と、各方向の指定（px）。top は bottom より、left は right より優先する。
# xspec は ["l"|"r", 辺の x, 基準の x（l は left、r は表示領域の幅 - right）, 親の内側へ動ける最大量]。
StickyEntry = namedtuple("StickyEntry", "rows top bottom top_px bottom_px xspec parent_top")
# float は "left"・"right"、clear は "left"・"right"・"both"、offset は position の
# (top, right, bottom, left)、position は "relative"・"absolute"・"fixed"・"sticky"、
# z_index は配置済み要素の整数値。いずれも継承しない。
def cell_style(style, fixed):
    # 段6et: 列の上に重なる背景を文字の幅だけ再び塗らない。
    if not style.obg or style.obg_alpha < 1:
        style = style._replace(cell_paper=True)
    # 段6dx: table-layout:fixed の表のセルでは、セル自身の width の内在寸法キーワードを数えない（従来どおり）。
    # 段6ec: min-width / max-width の内在寸法キーワードは残す（固定配置でも、長さの上下限と同じく列幅・中身へ反映する）。
    if fixed and style.boxes and style.boxes[-1].intrinsic and getattr(style.boxes[-1].intrinsic, "cell", False):
        keyword = style.boxes[-1].intrinsic
        kept = None
        if keyword.lo or keyword.hi:
            kept = IntrinsicWidth("")
            kept.lo, kept.hi, kept.cq, kept.border_box, kept.cell = keyword.lo, keyword.hi, keyword.cq, keyword.border_box, True
        return style._replace(boxes=style.boxes[:-1] + (style.boxes[-1]._replace(intrinsic=kept),))
    return style


def has_fit(keyword):
    # 段6dz: width / min-width / max-width の指定（previous の連鎖を含む）に fit-content（引数なし）があるか（calc() の符号は見ない）。
    if not keyword:
        return False
    for item in (keyword if keyword.kind else None, keyword.lo, keyword.hi):
        while item:
            if item == "fit-content" and item.limit is None:
                return True
            item = item.previous if isinstance(item.previous, (IntrinsicWidth, IntrinsicLimit)) else None
    return False


def fits_available(keyword, room=0, scale=1):
    # 段6dz: セルの width / min-width / max-width のどれかが、実際に有効な指定として fit-content（引数なし）か。
    # room は配置時にセルが受け取る幅（px。配置と同じ基準幅で calc() を評価する）。calc() の引数がその幅で負になるときだけ、
    # 配置時と同じく直前の指定（previous）へ戻る（正なら後勝ちのその指定が有効で、上書きされた過去の宣言は数えない）。
    if not keyword:
        return False

    def reaches(item):
        while item:
            if item == "fit-content" and item.limit is None:
                return True
            if not isinstance(item.limit, Relative):
                return False
            px = pixels(item.limit._replace(cq=keyword.cq), room, scale, None)
            if px is not None and px >= 0:
                return False
            item = item.previous if isinstance(item.previous, (IntrinsicWidth, IntrinsicLimit)) else None
        return False

    return any(reaches(item) for item in (keyword if keyword.kind else None, keyword.lo, keyword.hi))


def cell_intrinsic(style, cell, collapse=False):
    # 段6dy: セル自身の枠の内在寸法と枠線・余白（セルの列幅の上下限に使う）を、セルへ写す。
    # 段6ee: 内在寸法キーワードがなくても、長さの min-width / max-width の換算のため枠線・余白と
    # box-sizing・border-collapse を写す（祖先の枠は数えない）。
    cell.border_box = style.bsizing == "border-box"
    cell.collapse = collapse
    if len(style.boxes) > style.container:
        frame = style.boxes[-1]
        cell.edges = frame.edges if frame.edges is not EMPTY_EDGES else None
        if frame.intrinsic and getattr(frame.intrinsic, "cell", False):
            cell.intrinsic = frame.intrinsic


Frame = namedtuple("Frame", "edges widths heights clip background float clear offset position z_index flex item ratio intrinsic content_bounds",
                   defaults=(None,) * 10)
EMPTY_EDGES = (Edge(0, 0, 0, "none", "transparent"),) * 4


def percent_spec(spec):
    # 段6by: % を含む寸法指定か。border-box の換算で % 指定は calc() 式になるため、式の中も見る。
    return (isinstance(spec, Relative) and "%" in spec.source) or (
        not isinstance(spec, Relative) and isinstance(spec, tuple) and bool(spec[1]))


def intrinsic_resolver(keyword, box, width, scale, measure, minimum=False):
    sides = box.inset[1] + box.inset[3]
    # 段6da: 外寸から margin を除く枠線と padding だけを引いてから内在幅と比較する。
    trim = sides - box.margin[1] - box.margin[3] if keyword.border_box else 0

    def content_px(spec):
        while True:
            limit = spec.limit
            # 祖先の最小内容幅を測る間は % の基準幅が不定なので auto と同じ扱い。
            if minimum and percent_spec(limit):
                return None
            if not isinstance(limit, Relative):
                break
            parsed = calculate(limit.source, width / scale, keyword.cq)
            if parsed and parsed[0] is not None and parsed[0] >= 0:
                limit = (min(parsed[0], 1638400), False)
                break
            spec = spec.previous
            if spec is None:
                return None
            if isinstance(spec, Relative):
                spec = spec._replace(cq=keyword.cq)
            if not isinstance(spec, (IntrinsicWidth, IntrinsicLimit)):
                return max(0, pixels(spec, width, scale) - trim)
        if spec == "min-content" or (minimum and spec == "fit-content" and limit is None):
            return measure(True)
        most = measure(False)
        if spec != "fit-content" or (isinstance(spec, IntrinsicWidth) and limit is None and keyword.fit is None):
            return most
        least = measure(True)
        available = pixels(limit, width, scale) - trim if limit else max(1, (width if keyword.fit is None else keyword.fit) - sides)
        return min(most, max(least, available))

    return content_px, trim


def item_frame(frame, box_width, scale, unit, measure):
    # 段6dc: flex・grid アイテムの内在寸法（width / min-width / max-width の min-content・max-content・fit-content）を
    # 通常の内容幅指定へ変換した枠を返す。box_width は利用できる幅（flex はコンテナの内容幅、grid はセルの幅）。
    # 変換後も intrinsic は残す（呼び出し側が「内在寸法を持つアイテム」と判別する印）。
    if frame is None or not frame.intrinsic:
        return frame
    box = Box(frame.edges, box_width, unit, scale)
    widths, _ = shrink_widths(frame, box, box_width, scale, measure)
    return frame._replace(widths=tuple(widths))


def item_bounds(frame, content, scale):
    # 段6dc: 内在寸法を持つアイテムの内容幅を、変換済みの min-width / max-width で挟む。
    # 寸法を測るだけの経路（入れ子の inline-flex / inline-grid・浮動・絶対配置のコンテナの幅）で使う。
    if frame is None or not frame.intrinsic:
        return content
    # 内在寸法から変換した上下限だけを数える。通常の長さ指定（% を含む）は、px 指定の子と同じく測定では数えず、
    # 配置時に包含幅を基準に解決する（測定時の基準は収縮幅そのものになり循環するため）。
    low = frame.widths[1] if frame.intrinsic.lo else None
    high = frame.widths[2] if frame.intrinsic.hi else None
    if high is not None:
        content = min(content, pixels(high, 0, scale))
    if low is not None:
        content = max(content, pixels(low, 0, scale))
    return max(1, content)


def shrink_widths(frame, box, width, scale, measure, minimum=False):
    # 段6db: 収縮幅を決める前に内在寸法を通常の内容幅指定へ変換する。
    keyword = frame.intrinsic
    resolve, trim = intrinsic_resolver(keyword, box, width, scale, measure, minimum)
    widths = list(frame.widths)
    floor = 1
    for i, spec in enumerate((keyword.kind and keyword, keyword.lo, keyword.hi)):
        if spec and (value := resolve(spec)) is not None:
            widths[i] = (value / scale, False)
            if i != 1 and trim and spec.limit:
                floor = 0
    return widths, floor


def pixels(length, containing, scale, fallback=0):
    if length is None:
        return fallback
    if isinstance(length, Relative):
        return round(max(-1638400, min(1638400, relative_px(length, containing / scale))) * scale)
    number, percent = length
    return round(number * containing / 100 if percent else number * scale)


def border_padding(edges, scale):
    # 左右の枠線と padding の合計（margin を含まない）。border-box の flex-basis の換算に使う。
    return sum(box_px(e.padding, 0) + e.width for e in (edges[1], edges[3])) * scale


def height_px(value, basis, cq=None):
    if value is None or value == CONTENT_HEIGHT:
        return None
    if isinstance(value, Relative) or value[1]:
        if basis is None and ((isinstance(value, tuple) and value[1])
                              or (isinstance(value, Relative) and "%" in value.source)):
            return None
        number = relative_px(value, basis or 0, cq) if isinstance(value, Relative) else value[0] * basis / 100
    else:
        number = value[0]
    return max(0, min(16384, number))


def composite(ink, paper, background, alpha):
    # Tk の紙面は不透明。親の合成済み背景から、塗り替える分だけを差し替える。
    if alpha == 1:
        return ink
    result = "#"
    for i in (1, 3, 5):
        base, old, new = (int(rgb[i:i+2], 16) for rgb in (background or "#ffffff", paper, ink))
        result += f"{_round_byte(base + alpha * (new - old)):02x}"
    return result


def flex_shorthand(value):
    # flex: none | auto | initial | <grow> [<shrink>] [<basis>] | <basis>。basis は長さ・%・auto。
    words = list(box_words(value))
    if not 1 <= len(words) <= 3:
        return {}
    if len(words) == 1 and words[0] in ("none", "auto", "initial"):
        grow, shrink = {"none": (0.0, 0.0), "auto": (1.0, 1.0), "initial": (0.0, 1.0)}[words[0]]
        return {"flex-grow": grow, "flex-shrink": shrink, "flex-basis": None}

    def number(word):
        match = LENGTH.fullmatch(word)
        return float(match[1]) if match and not match[2] and float(match[1]) >= 0 else None

    numbers, basis = [], None
    for word in words:
        n = number(word)
        if n is not None and len(numbers) < 2:
            numbers.append(min(1000000.0, n))
        elif basis is None and (parsed := parse_value("flex-basis", word)):
            basis = parsed
        else:
            return {}
    grow = numbers[0] if numbers else 1.0
    shrink = numbers[1] if len(numbers) > 1 else 1.0
    return {"flex-grow": grow, "flex-shrink": shrink, **(basis or {"flex-basis": (0.0, True)})}


# 段6cc: white-space の対応値と list-style-type の対応値。SPACE_MODES は文字列の空白の扱い
# （False: 圧縮、True: 空白と改行を保持、"line": 改行だけ保持して空白は圧縮）。
SPACE_MODES = {"normal": False, "nowrap": False, "pre": True, "pre-wrap": True, "pre-line": "line", "break-spaces": True}
WHITE_SPACES = ("normal", "nowrap", "pre", "pre-wrap", "pre-line", "break-spaces")
LIST_TYPES = ("none", "disc", "circle", "square", "decimal", "decimal-leading-zero", "lower-alpha", "upper-alpha",
              "lower-latin", "upper-latin", "lower-roman", "upper-roman")


REVERSED_MARK = "\x00"


def list_int(text):
    # 段6cc: ol の start・li の value（整数。不正な値は指定なし）。
    match = re.fullmatch(r"[ \t\n\f\r]*([+-]?[0-9]{1,9})[ \t\n\f\r]*", text or "")
    return int(match[1]) if match else None


ORDERED_TYPES = {"1": "decimal", "a": "lower-alpha", "A": "upper-alpha", "i": "lower-roman", "I": "upper-roman"}
UNORDERED_TYPES = {"disc": "disc", "circle": "circle", "square": "square"}


def type_attribute(ordered, text):
    # 段6cd: ol・li（ol 内）の type 属性は 1・a・A・i・I（大文字小文字を区別する）、ul・li（ul 内）は disc・circle・square
    # （大文字小文字を区別しない）。それ以外は指定なしとして扱う。CSS の list-style-type が指定されていればそちらが優先する。
    if text is None:
        return None
    return ORDERED_TYPES.get(text) if ordered else UNORDERED_TYPES.get(text.lower())


class ListState:
    # 段6cc: 開いているリストの番号の状態（number は直前の項目の番号、items は逆順の番号を後で確定する項目）。
    def __init__(self, ordered, start, reversed_, kind=None):
        self.kind = kind
        self.ordered = ordered
        self.start = start
        self.reversed = reversed_
        self.number = None
        self.items = []

    def finish(self):
        # 逆順のリストは、start がなければ項目数から数え始め、li の value があればそこから続ける。
        number = self.start if self.start is not None else len(self.items)
        for current, index, kind, value in self.items:
            if value is not None:
                number = value
            if current is not None and index < len(current) and current[index][0] == REVERSED_MARK:
                current[index] = (list_marker(kind, number),) + tuple(current[index][1:])
            number -= 1


def alpha_number(n, base):
    out = ""
    while n > 0:
        n, rest = divmod(n - 1, 26)
        out = chr(base + rest) + out
    return out


def roman_number(n):
    out = ""
    for value, text in ((1000, "m"), (900, "cm"), (500, "d"), (400, "cd"), (100, "c"), (90, "xc"), (50, "l"),
                        (40, "xl"), (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")):
        while n >= value:
            out += text
            n -= value
    return out


def list_marker(kind, n):
    # 段6cc: list-style-type ごとのマーカー。none は空（描かない）。範囲外（0 以下の英字・ローマ数字、4000 以上のローマ数字）は decimal。
    if kind == "none":
        return ""
    if kind == "disc":
        return "・"
    if kind == "circle":
        return "◦ "
    if kind == "square":
        return "▪ "
    if kind == "decimal-leading-zero":
        return f"{'-' if n < 0 else ''}{abs(n):02d}. "
    if kind in ("lower-alpha", "lower-latin", "upper-alpha", "upper-latin") and n >= 1:
        return alpha_number(n, 97 if kind.startswith("lower") else 65) + ". "
    if kind in ("lower-roman", "upper-roman") and 1 <= n <= 3999:
        text = roman_number(n)
        return (text if kind.startswith("lower") else text.upper()) + ". "
    return f"{n}. "


def wrap_mode(style):
    # 段6cc: 折り返しの位置。指定がなければ従来どおり（None: 行の幅に達した文字で折り返す）。
    # break-all・break-word・anywhere は文字単位（"break"）。overflow-wrap: normal・word-break: normal は
    # 空白の後と日本語の文字の間で折り返し、長い語ははみ出す（"word"）。word-break: keep-all は日本語も空白の後だけ（"keep"）。
    if style.wbreak == "break-all" or style.owrap in ("break-word", "anywhere"):
        return "break"
    if style.wbreak == "keep-all":
        return "keep"
    if style.owrap == "normal" or style.wbreak == "normal":
        return "word"
    return None


# 段6cd: 禁則の代表的な文字。行頭に置かない文字（句読点・閉じ括弧・長音・小書きの仮名など）と行末に置かない文字（開き括弧）。
NO_LINE_START = frozenset("、。，．・：；？！）〕］｝〉》」』】〟ゝゞヽヾー々ぁぃぅぇぉっゃゅょゎァィゥェォッャュョヮヵヶ")
NO_LINE_END = frozenset("（〔［｛〈《「『【〝")


def list_style(value):
    # 段6cc: list-style 省略形は 種類・位置（順不同）。画像（url()・関数）や不正な語を含む宣言は全体を無視する。
    # 省略した成分は初期値（種類は disc・位置は outside）に戻す。none は種類として扱う。
    words = value.split()
    if not 1 <= len(words) <= 2:
        return {}
    kind = position = None
    for word in words:
        if word in ("inside", "outside") and position is None:
            position = word
        elif word in LIST_TYPES and kind is None:
            kind = word
        else:
            return {}
    # 段6cd: 位置を省略した省略形は、ぶら下げを行わない従来の表示のまま（"initial"）にする。outside と書いたときだけぶら下げる。
    return {"list-style-type": kind or "disc", "list-style-position": position or "initial"}


def parse_value(name, value, profiles=None):
    if name == "content":
        return parse_content(value)
    if name in CONTAINER_PROPERTIES:
        return parse_container(name, value)
    if name == "grid-template-areas":
        areas = grid_areas(value)
        return {name: areas} if areas is not None else {}
    if name == "grid-template":
        return grid_template(value)
    if name == "grid":
        return grid_shorthand(value)
    if name == "grid-area":
        return grid_area(value)
    if name in ("grid-template-columns", "grid-template-rows"):
        tracks = deferred_tracks(value, grid_tracks)
        return {name: tracks} if tracks is not None else {}
    if name in ("grid-auto-columns", "grid-auto-rows"):
        tracks = deferred_tracks(value.lower(), grid_auto_tracks)
        return {name: tracks} if tracks is not None else {}
    if name in ("grid-column-start", "grid-column-end", "grid-row-start", "grid-row-end"):
        edge = grid_line_edge(value)
        return {name: edge} if edge is not False else {}
    if name in ("grid-column", "grid-row"):
        return grid_line_shorthand(name, value)
    # dashed-ident は大文字・小文字を区別する。
    original = value
    value = value.lower()
    result = {}
    if name == "aspect-ratio":
        # 段6ck: auto・<比率>・auto <比率>・<比率> auto。比率は <数> [/ <数>]。auto と退化した比率（0 を含む）は 0.0 として
        # 比率なしを表す（先に宣言された比率を打ち消す）。継承しない。
        words = value.replace("/", " / ").split()
        ratio = None
        if words and words[0] == "auto":
            words = words[1:]
            ratio = 0.0
        elif words and words[-1] == "auto" and len(words) > 1:
            words = words[:-1]
        if not words:
            if ratio is not None:
                result[name] = 0.0
        else:
            text = " ".join(words)
            match = re.fullmatch(r"\+?([0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?: / \+?([0-9]+(?:\.[0-9]+)?|\.[0-9]+))?", text)
            if match:
                top, bottom = float(match[1]), float(match[2]) if match[2] is not None else 1.0
                result[name] = min(1e6, top / bottom) if top and bottom and math.isfinite(top / bottom) else 0.0
        return result
    if name == "object-fit":
        if value in ("fill", "contain", "cover", "none", "scale-down"):
            result[name] = value
        return result
    if name == "object-position":
        # 段6ck: <position>。1 語（キーワードまたは長さ・%）、2 語（[横キーワード|長さ] [縦キーワード|長さ]、または
        # キーワード 2 つの任意の順）、3〜4 語（横 left|right と縦 top|bottom のキーワードに、それぞれ長さ・% を 0〜1 個ずつ。
        # 3 語は片方だけ、4 語は両方）。長さは px・em・rem・%・0。値は解釈するだけで描画には使わない。
        words = value.split()
        horizontal, vertical = ("left", "right"), ("top", "bottom")
        keywords = horizontal + vertical + ("center",)

        def offset(word):
            m = LENGTH.fullmatch(word)
            return bool(m) and m[2] in (None, "px", "em", "rem", "%") and bool(m[2] or not float(m[1]))

        def pair(first, rest):
            # キーワード + 長さ（任意）。
            return first, (rest[0] if rest and offset(rest[0]) else None)

        ok = False
        if len(words) == 1:
            ok = words[0] in keywords or offset(words[0])
        elif len(words) == 2:
            x, y = words
            ok = ((x in horizontal + ("center",) or offset(x)) and (y in vertical + ("center",) or offset(y))) or (
                x in keywords and y in keywords and (
                    (x in vertical) != (y in vertical) or "center" in (x, y)) and not (
                    x in horizontal and y in horizontal) and not (x in vertical and y in vertical))
        elif len(words) in (3, 4):
            def axis(group, names):
                # center、または 名前 + 長さ（任意）。
                if group == ["center"]:
                    return True
                return 1 <= len(group) <= 2 and group[0] in names and (len(group) == 1 or offset(group[1]))

            for cut in (1, 2, 3):
                first, second = words[:cut], words[cut:]
                if (axis(first, horizontal) and axis(second, vertical)) or (axis(first, vertical) and axis(second, horizontal)):
                    ok = True
                    break
        if ok:
            result[name] = " ".join(words)
        return result
    if name == "gap":
        words = list(box_words(value))
        if 1 <= len(words) <= 2:
            row, column = parse_value("row-gap", words[0]), parse_value("column-gap", words[-1])
            if row and column:
                return {**row, **column}
        return result
    if name == "flex":
        return flex_shorthand(value)
    if MATH_OPEN.match(value) and not BOX_PROPERTY.fullmatch(name):
        scalar = name in ("opacity", "z-index")
        parsed = calculate(value, None if scalar else 16)
        if not parsed:
            return result
        number, length = parsed
        if number is None:
            if "var(" in value:
                # @supports の未展開変数は確定した型・単位の制約だけを検査する。
                if scalar or name == "line-height" or (name == "font-weight" and not length):
                    return {name: None}
                if length is False:
                    return result
                if name in LENGTH_KEYS or name in ("font-size", "text-indent", "vertical-align"):
                    return {name: None}
                if name in ("letter-spacing", "word-spacing") and "%" not in value:
                    return {name: None}
            elif length:
                if (name in LENGTH_KEYS or name in ("text-indent", "font-size", "line-height", "vertical-align")
                        or (name in ("letter-spacing", "word-spacing") and "%" not in value)):
                    result[name] = Relative(value)
            return result
        if scalar:
            if name == "opacity":
                result[name] = max(0, min(1, number))
            elif not length:
                result[name] = max(-2147483648, min(2147483647, round(number)))
        elif name == "font-weight" and not length and 100 <= number <= 900 and number % 100 == 0:
            result[name] = number >= 600
        elif name == "line-height":
            if "%" in value:
                result[name] = Relative(value)
            elif number > 0:
                result[name] = min(number, 192 if length else 4), length
        elif length:
            if name in FLEX_LENGTHS and number < 0 and "%" not in value:
                return result
            if name in LENGTH_KEYS or name in ("text-indent", "vertical-align"):
                result[name] = Relative(value) if "%" in value else (max(-1638400, min(1638400, number)), False)
            elif name in ("letter-spacing", "word-spacing") and "%" not in value:
                result[name] = max(-1638400, min(1638400, number))
            elif name == "font-size":
                result[name] = Relative(value) if "%" in value else round(max(8, min(48, number)))
    elif name == "display" and valid_display(value):
        result[name] = " ".join(value.split())
    elif name == "overflow" and value in ("visible", "hidden", "clip", "auto", "scroll"):
        result[name] = value
    elif name == "visibility" and value in ("visible", "hidden", "collapse"):
        result[name] = COLLAPSE if value == "collapse" else value == "visible"
    elif name == "font-weight":
        if value in ("normal", "bold"):
            result[name] = value == "bold"
        elif re.fullmatch(r"[1-9]00", value):
            result[name] = int(value) >= 600
    elif name == "font-style" and value in ("normal", "italic"):
        result[name] = value == "italic"
    elif name == "text-transform" and value in ("none", "uppercase", "lowercase", "capitalize"):
        result[name] = value
    elif name == "white-space" and value in WHITE_SPACES:
        result[name] = value
    elif name == "overflow-wrap" and value in ("normal", "break-word", "anywhere"):
        result[name] = value
    elif name == "word-break" and value in ("normal", "break-all", "keep-all"):
        result[name] = value
    elif name == "text-overflow" and value in ("clip", "ellipsis"):
        result[name] = value
    elif name == "list-style-type" and value in LIST_TYPES:
        result[name] = value
    elif name == "list-style-position" and value in ("inside", "outside"):
        result[name] = value
    elif name == "list-style":
        return list_style(value)
    elif name == "opacity":
        if (match := LENGTH.fullmatch(value)) and match[2] in (None, "%"):
            result[name] = min(1, max(0, float(match[1]) / (100 if match[2] else 1)))
    elif name in LENGTH_KEYS or name in ("text-indent", "letter-spacing", "word-spacing"):
        spacing = name.endswith("-spacing")
        if spacing and value == "normal":
            result[name] = 0
        elif name in GAP_KEYS and value == "normal":
            result[name] = (0.0, False)
        elif name in LENGTH_KEYS and name not in GAP_KEYS and value == ("none" if name.startswith("max-") else "auto"):
            result[name] = None
        elif name == "width" and (spec := content_size(value, width=True)):
            result[name] = IntrinsicWidth(spec[0])
            result[name].limit = spec[1]
        elif name in ("min-width", "max-width") and (spec := content_size(value, width=True)):
            # 段6cv: min-width / max-width の内在寸法キーワード（ブロックだけが解釈する）。
            result[name] = IntrinsicLimit(spec[0])
            result[name].limit = spec[1]
        elif name in HEIGHT_KEYS and (spec := content_size(value)) and spec[1] is not None:
            result[name] = IntrinsicLimit(spec[0])
            result[name].limit = spec[1]
        elif name in HEIGHT_KEYS and value in CONTENT_SIZES:
            # 段6ct: 高さの min-content / max-content / fit-content は内容の高さ。高さ auto と同じ（指定なし）だが、
            # height では aspect-ratio から高さを求めない（値そのものに印を持つので、var()・calc() の後勝ちでも追随する）。
            result[name] = CONTENT_HEIGHT if name in ("height", "max-height") else None
        elif match := LENGTH.fullmatch(value):
            number, unit = float(match[1]), match[2]
            if ((not unit and number) or (spacing and unit == "%")
                    or (number < 0 and (name in SIZE_KEYS or name in FLEX_LENGTHS))):
                return result
            if unit and unit.startswith("cq"):
                if math.isfinite(number):
                    result[name] = Relative(f"calc({value})")
                return result
            if unit in ("em", "rem"):
                number *= 16
            # 表示幅の上限 16384px を超える値も有限のまま扱う。
            number = min(1638400, max(-1638400, number))
            result[name] = number if spacing else (number, unit == "%")
    elif name == "float" and value in FLOATS:
        result[name] = value
    elif name == "clear" and value in CLEARS:
        result[name] = value
    elif name == "position" and value in POSITIONS:
        result[name] = value
    elif name == "flex-direction" and value in FLEX_DIRECTIONS:
        result[name] = value
    elif name == "flex-wrap" and value in FLEX_WRAPS:
        result[name] = value
    elif name == "justify-content" and (value in FLEX_JUSTIFY or overflow_alignment(value, FLEX_JUSTIFY, safe_flex=True)):
        # 段6dk: flex の safe center / safe flex-end（safe-center / safe-end）は配置時にはみ出しを見て決める。grid は読み替える。
        result[name] = FLEX_JUSTIFY[value] if value in FLEX_JUSTIFY else overflow_alignment(value, FLEX_JUSTIFY, safe_flex=True)
        if value.split() in (["safe", "left"], ["safe", "right"]):
            result[name] = "safe-" + value.split()[1]   # 段6dl: grid の safe-right。段6dn: flex も物理方向の safe を配置時に解く
    elif name == "align-content" and content_alignment(value) in ALIGN_CONTENT:
        result[name] = ALIGN_CONTENT[content_alignment(value)]
        if value.split() in (["safe", "center"], ["safe", "end"], ["safe", "flex-end"]):
            result[name] = "safe-" + result[name]   # 段6dl: grid が使う。段6dm: flex の折り返し行・列の分布も使う
    elif name == "align-items" and (value in FLEX_ALIGN or overflow_alignment(value, FLEX_ALIGN, True)):
        # 段6do: safe center / safe flex-end は配置時にはみ出しを見て決める（safe-center / safe-end で保持）。
        result[name] = FLEX_ALIGN[value] if value in FLEX_ALIGN else overflow_alignment(value, FLEX_ALIGN, True)
    elif name == "align-self" and (value == "auto" or value in FLEX_ALIGN or overflow_alignment(value, FLEX_ALIGN, True)):
        result[name] = (None if value == "auto" else FLEX_ALIGN[value] if value in FLEX_ALIGN
                        else overflow_alignment(value, FLEX_ALIGN, True))
    elif name == "grid-auto-flow":
        if (flow := grid_auto_flow(value)) is not None:
            result[name] = flow
    elif name == "justify-items" and (value in GRID_JUSTIFY or overflow_alignment(value, GRID_JUSTIFY, True)):
        result[name] = GRID_JUSTIFY[value] if value in GRID_JUSTIFY else overflow_alignment(value, GRID_JUSTIFY, True)
    elif name == "justify-self" and (value == "auto" or value in GRID_JUSTIFY or overflow_alignment(value, GRID_JUSTIFY, True)):
        result[name] = (None if value == "auto" else GRID_JUSTIFY[value] if value in GRID_JUSTIFY
                        else overflow_alignment(value, GRID_JUSTIFY, True))
    elif name == "order" and re.fullmatch(r"[+-]?[0-9]+", value):
        result[name] = max(-2147483648, min(2147483647, int(value)))
    elif name in ("flex-grow", "flex-shrink"):
        if (match := LENGTH.fullmatch(value)) and not match[2] and float(match[1]) >= 0:
            result[name] = min(1000000.0, float(match[1]))
    elif name == "z-index":
        if value == "auto":
            result[name] = None
        elif re.fullmatch(r"[+-]?[0-9]+", value):
            result[name] = max(-2147483648, min(2147483647, int(value)))
    elif name == "text-align" and value in ("left", "center", "right", "justify"):
        result[name] = value
    elif name == "vertical-align":
        if value in VERTICAL_ALIGNS:
            result[name] = value
        elif match := LENGTH.fullmatch(value):
            number, unit = float(match[1]), match[2]
            if (not unit and number) or not math.isfinite(number):
                return result
            if unit and unit.startswith("cq"):
                result[name] = Relative(f"calc({value})")
                return result
            if unit in ("em", "rem"):
                number *= 16
            number = min(1638400, max(-1638400, number))
            result[name] = (number, unit == "%")
    elif name == "box-sizing" and value in ("content-box", "border-box", "inherit", "initial", "unset"):
        # 段6by: 継承しない（初期値は content-box）。inherit は親の計算値、initial / unset は初期値。
        # revert / revert-layer は未対応で、その宣言だけを無視する。
        result[name] = value
    elif name == "table-layout" and value in ("auto", "fixed"):
        result[name] = value
    elif name == "border-collapse" and value in ("collapse", "separate"):
        result[name] = value
    elif name == "caption-side" and value in ("top", "bottom"):
        result[name] = value
    elif name == "empty-cells" and value in ("show", "hide"):
        result[name] = value
    elif name == "border-spacing":
        # 段6bt: 1 値（縦横共通）または 2 値（横 縦）。負の値・% は不可。単位は px・em・rem。
        words = value.split()
        sizes = []
        for word in words if 1 <= len(words) <= 2 else ():
            match = LENGTH.fullmatch(word)
            if not match or (match[2] not in (None, "px", "em", "rem")) or (not match[2] and float(match[1])):
                sizes = None
                break
            number = float(match[1])
            if number < 0 or not math.isfinite(number):
                sizes = None
                break
            sizes.append(min(4096.0, number * (16 if match[2] in ("em", "rem") else 1)))
        if sizes:
            result[name] = (sizes[0], sizes[-1])
    elif name == "text-decoration":
        lines = frozenset(value.split())
        if value == "none":
            result[name] = frozenset()
        elif lines and lines <= {"underline", "line-through"}:
            result[name] = lines
    elif name == "line-height":
        if value == "normal":
            result[name] = None
        elif match := re.fullmatch(r"([0-9]*\.[0-9]+|[0-9]+)(px|%|cq(?:min|max|[whib]))?", value):
            number, unit = match.groups()
            amount = float(number)
            if amount > 0:
                if unit and unit.startswith("cq"):
                    if math.isfinite(amount):
                        result[name] = Relative(f"calc({value})")
                else:
                    if unit == "%":
                        amount /= 100
                    result[name] = (min(amount, 192 if unit == "px" else 4), unit == "px")
    elif name == "font-size":
        if re.fullmatch(r"[0-9]+px", value):
            digits = value[:-2].lstrip("0")
            if 1 <= len(digits) <= 2 and 8 <= int(digits) <= 48:
                result[name] = int(digits)
        elif match := re.fullmatch(r"([0-9]*\.[0-9]+|[0-9]+)(cq(?:min|max|[whib]))", value):
            if math.isfinite(float(match[1])):
                result[name] = Relative(f"calc({value})")
    elif name == "color-scheme":
        words = value.split()
        if value in ("normal", "initial"):
            result[name] = "normal"
        elif value in ("inherit", "unset"):
            result[name] = "inherit"
        else:
            only = "only" in words
            if words and words[0] == "only":
                words.pop(0)
            elif words and words[-1] == "only":
                words.pop()
            if words and all(word in ("light", "dark") for word in words):
                # style() の比較にはリストと only も残す。
                result[name] = " ".join(words) + (" only" if only else "")
    elif name in ("color", "background-color"):
        if name == "background-color" and value == "transparent":
            result[name] = None
        elif color := declared_color(original, profiles):
            if name == "background-color" and isinstance(color, tuple) and color[1] == 0:
                result[name] = None
            else:
                result[name] = color
    elif name == "font-family":
        for family in value.split(","):
            if family.strip() in ("monospace", "serif", "sans-serif"):
                result[name] = family.strip()
                break
    elif match := BOX_PROPERTY.fullmatch(name):
        words = [w if profiles is not None and "--" in w and ("color(" in w.lower() or "color-mix(" in w.lower()) else w.lower()
                 for w in box_words(original)]
        box_declaration(result, match, words, profiles)
    return result


CSS_WORD = re.compile(r"[^ \t\r\n\f]+")
ESCAPE = r"\\(?>[0-9a-fA-F]{1,6}(?:\r\n|[ \t\n\r\f])?|[^\r\n\f])"
ESCAPED = re.compile(ESCAPE)
IDENT = rf"(?:--|-?(?:[^\W\d]|{ESCAPE}))(?:[\w-]|{ESCAPE})*+"
PROFILE_RULE = re.compile(rf"@color-profile\s+({IDENT})", re.I)
TYPE_SELECTOR = re.compile(rf"\*|{IDENT}")
QUALIFIER = re.compile(
    rf'([.#])({IDENT})|\[\s*({IDENT})\s*'
    rf'''(?:([*^$~|]?=)\s*(?:"((?:[^"\\\r\n\f]|{ESCAPE})*)"'''
    rf"""|'((?:[^'\\\r\n\f]|{ESCAPE})*)'|({IDENT}))\s*([iIsS])?\s*)?\]""")
SELECTOR_SEPARATOR = re.compile(r"\s*([>+~,])\s*|\s+")
ASCII_LOWER = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")


def css_decode(token):
    def decode(match):
        raw = match[0][1:]
        if raw[0] not in "0123456789abcdefABCDEF":
            return raw
        code = int(raw, 16)
        if not code or code > 0x10ffff or 0xd800 <= code <= 0xdfff:
            raise ValueError
        return chr(code)

    return ESCAPED.sub(decode, token)


# 段6az: クエリコンテナの登録（container-type・container-name・container）。
CONTAINER_PROPERTIES = ("container-type", "container-name", "container")
CONTAINER_TYPES = ("normal", "size", "inline-size")
CONTAINER_RESERVED = frozenset("""
none and or not default initial inherit unset revert revert-layer
""".split())
MAX_CONTAINER_NAMES = 32


def container_names(value):
    # none または名前の並び。名前は英字の大小を区別し、エスケープは解いて比較する。
    words = value.split()
    if len(words) == 1 and words[0].lower() == "none":
        return frozenset()
    if not words or len(words) > MAX_CONTAINER_NAMES:
        return None
    names = set()
    for word in words:
        if not re.fullmatch(IDENT, word) or word.lower() in CONTAINER_RESERVED:
            return None
        try:
            name = css_decode(word)
        except ValueError:
            return None
        # -- で始まる値はカスタムプロパティ名の形で、<custom-ident> に使えない。
        if name.startswith("--"):
            return None
        names.add(name)
    return frozenset(names)


def parse_container(name, value):
    value = value.strip()
    if name == "container-type":
        kind = value.lower()
        return {name: kind} if kind in CONTAINER_TYPES else {}
    if name == "container-name":
        names = container_names(value)
        return {} if names is None else {name: names}
    # container: <名前> [ / <種類> ]。種類の省略は normal。
    names, slash, kind = value.partition("/")
    names = container_names(names)
    kind = kind.strip().lower() if slash else "normal"
    if names is None or kind not in CONTAINER_TYPES:
        return {}
    return {"container-name": names, "container-type": kind}


CONTENT_START = re.compile(r"\s*content\s*:", re.I)
CONTENT_TOKEN = re.compile(
    rf'"((?:[^"\\\r\n\f]|{ESCAPE}|\\(?:\r\n|[\r\n\f]))*+)"'
    rf"|'((?:[^'\\\r\n\f]|{ESCAPE}|\\(?:\r\n|[\r\n\f]))*+)'"
    rf"|(?i:attr)\(\s*({IDENT})\s*\)")


def parse_content(value):
    if value.lower() in ("none", "normal"):
        return {"content": ()}
    parts = []
    pos = 0
    try:
        while pos < len(value):
            if value[pos].isspace():
                pos += 1
                continue
            token = CONTENT_TOKEN.match(value, pos)
            if not token:
                return {}
            double, single, attr = token.groups()
            if attr:
                parts.append((None, css_decode(attr).lower()))
            else:
                raw = double if double is not None else single
                parts.append((css_decode(re.sub(r"\\(?:\r\n|[\r\n\f])", "", raw)), None))
            pos = token.end()
    except ValueError:
        return {}
    return {"content": parts} if parts else {}


def attribute_matches(actual, op, expected):
    if op == "=":
        return actual == expected
    if op == "|=":
        return actual == expected or actual.startswith(expected + "-")
    if not expected:
        return False
    if op == "^=":
        return actual.startswith(expected)
    if op == "$=":
        return actual.endswith(expected)
    return expected in actual  # *=


PSEUDO = re.compile(rf":({IDENT})")
NTH = re.compile(r"([+-]?[0-9]*)n(?:[ \t\r\n\f]*([+-])[ \t\r\n\f]*([0-9]+))?", re.ASCII)


def pseudo_selector(source, name, pos):
    if name in ("root", "empty"):
        return (name,), pos
    for suffix in ("-child", "-of-type"):
        if name.endswith(suffix):
            kind = name[:-len(suffix)]
            break
    else:
        raise ValueError
    if kind in ("first", "last", "only"):
        return ("position", suffix, kind, 0, 1), pos
    if kind not in ("nth", "nth-last") or not source.startswith("(", pos):
        raise ValueError
    end = source.index(")", pos)
    expr = source[pos+1:end].strip(" \t\r\n\f").translate(ASCII_LOWER)
    # エスケープはキーワードだけで復号し、数字や演算子には変換しない。
    parity = css_decode(expr).translate(ASCII_LOWER) if "\\" in expr else expr
    if parity in ("odd", "even"):
        a, b = 2, int(parity == "odd")
    elif re.fullmatch(r"[+-]?[0-9]+", expr):
        a, b = 0, int(expr)
    elif formula := NTH.fullmatch(expr):
        coefficient, sign, offset = formula.groups()
        a = int(coefficient + "1" if coefficient in ("", "+", "-") else coefficient)
        b = int(sign + offset) if offset else 0
    else:
        raise ValueError
    return ("position", suffix, kind, a, b), end + 1


class Structure:
    """表の再生後の要素を親ごと・タグごとに記録。本文の空白も残す。"""

    __slots__ = ("by_tag", "count", "index", "text", "relative", "following")

    def __init__(self, index=0):
        self.relative = self.following = 0
        self.by_tag = {}
        self.count = 0
        self.text = False
        self.index = index

    def append(self, tag):
        self.count += 1
        child = Structure(self.count)
        self.by_tag.setdefault(tag, []).append(child)
        return child

    def facts(self, tag, ordinal, tests, facts):
        group = self.by_tag.get(tag, ())
        if ordinal >= len(group):
            return None
        child = group[ordinal]
        if tag == "html" and not self.index:
            facts.add(("root",))
        if not child.count and not child.text:
            facts.add(("empty",))
        for test in tests:
            _, suffix, kind, a, b = test
            if suffix == "-child":
                index, total = child.index, self.count
            else:
                index, total = ordinal + 1, len(group)
            if kind == "only" and total != 1:
                continue
            if kind in ("last", "nth-last"):
                index = total + 1 - index
            delta = index - b
            if delta == 0 or (a and delta % a == 0 and delta // a >= 0):
                facts.add(test)
        return child


MAX_LOGICAL_DEPTH = 8
MAX_LOGICAL_ARGUMENTS = 128


class InvalidRule(Exception):
    """外側が :is / :where でも規則全体を無効にする。"""


def logical_arguments(source, opening):
    # 引用符・エスケープを除いた括弧だけを数える。閉じ忘れがある場合は
    # 最後の閉じ括弧を外側に割り当て、壊れた引数を個別に検証する。
    levels = [[]]
    end = None
    for token in VALUE_TOKEN.finditer(source, opening + 1):
        if token[0] == "(" or token[0].lower() == "var(":
            levels.append([])
        elif token[0] == ")":
            end = token.start()
            commas = levels.pop()
            if not levels:
                break
        elif token[0] == ",":
            levels[-1].append(token.start())
    if end is None:
        raise ValueError
    if levels:
        commas = [pos for level in levels for pos in level if pos < end] + commas
    start = opening + 1
    args = []
    for pos in commas:
        args.append(source[start:pos].lstrip())
        start = pos + 1
    args.append(source[start:end].lstrip())
    return args, end + 1


def logical_selector(source, opening, name, depth, budget, strict, inside_has):
    if depth >= MAX_LOGICAL_DEPTH:
        raise InvalidRule
    relative = name == "has"
    if relative and inside_has:
        raise InvalidRule
    args, end = logical_arguments(source, opening)
    budget[0] -= len(args)
    if budget[0] < 0:
        raise InvalidRule
    choices = set()
    maximum = (0, 0, 0)
    for arg in args:
        try:
            relation = " "
            if relative and arg.startswith((">", "+", "~")):
                relation, arg = arg[0], arg[1:].lstrip()
            parsed = selector_list(arg, depth + 1, budget, strict, inside_has or relative)
        except ValueError:
            parsed = []
        if len(parsed) != 1 or (not relative and len(parsed[0][1]) != 1):
            if strict or name in ("not", "has"):
                raise InvalidRule
            continue
        specificity, chain, _ = parsed[0]
        if relative:
            chain[0] = relation, chain[0][1]
            choices.add(tuple(chain))
        else:
            choices.add(chain[0][1])
        if name != "where":
            maximum = max(maximum, specificity)
    if not choices:
        raise InvalidRule
    if relative:
        return ("has", frozenset(choices)), maximum, end
    return ("logical", name == "not", frozenset(choices)), maximum, end


def selectors(source, *, strict=False):
    try:
        return selector_list(source, 0, [MAX_LOGICAL_ARGUMENTS], strict)
    except (ValueError, InvalidRule):
        # 無効な符号位置を含む場合も一覧全体を捨てる。
        return []


def selector_list(source, depth, budget, strict, inside_has=False):
    # 属性値内の空白・カンマ・> は区切らない。不正な一覧は規則ごと捨てる。
    result = []
    chain = []
    relation = None
    ids = qualifiers = tags = pos = 0
    while True:
        pseudo = None
        parts = set()
        if match := TYPE_SELECTOR.match(source, pos):
            if match[0] == "*":
                parts.add(("*",))
            else:
                parts.add(("tag", css_decode(match[0]).lower()))
                tags += 1
            pos = match.end()
        while True:
            double = source.startswith("::", pos)
            if match := PSEUDO.match(source, pos + double):
                name = css_decode(match[1]).translate(ASCII_LOWER)
                if inside_has and (double or name in ("before", "after", "marker", "first-line", "first-letter")):
                    raise InvalidRule
                if not depth and (name in ("before", "after") or (double and name == "marker")):
                    pseudo = name
                    tags += 1
                    pos = match.end()
                    if not parts:
                        parts.add(("*",))
                    break
                if double:
                    return []
                if name in ("not", "is", "where", "has") and source.startswith("(", match.end()):
                    part, score, pos = logical_selector(
                        source, match.end(), name, depth, budget, strict, inside_has)
                    ids += score[0]
                    qualifiers += score[1]
                    tags += score[2]
                else:
                    part, pos = pseudo_selector(source, name, match.end())
                    qualifiers += 1
                parts.add(part)
                continue
            if not (match := QUALIFIER.match(source, pos)):
                break
            prefix, name, attr, op, double, single, bare, flag = match.groups()
            if prefix:
                parts.add((prefix, css_decode(name)))
            else:
                value = next((v for v in (double, single, bare) if v is not None), None)
                attr = css_decode(attr).lower()
                if op is None:
                    parts.add(("attr", attr, None))
                elif op == "=" and flag not in ("i", "I"):
                    parts.add(("attr", attr, css_decode(value)))
                else:
                    insensitive = flag in ("i", "I")
                    value = css_decode(value)
                    if insensitive:
                        value = value.translate(ASCII_LOWER)
                    parts.add(("test", attr, op, value, insensitive))
            if prefix == "#":
                ids += 1
            else:
                qualifiers += 1
            pos = match.end()
        if not parts:
            return []
        chain.append((relation, frozenset(parts)))
        if pos == len(source):
            return result + [((ids, qualifiers, tags), chain, pseudo)]
        separator = SELECTOR_SEPARATOR.match(source, pos)
        if not separator:
            return []
        pos = separator.end()
        relation = separator[1] or " "
        if relation == " " and pos == len(source):
            return result + [((ids, qualifiers, tags), chain, pseudo)]
        if pseudo and relation != ",":
            return []
        if relation == ",":
            result.append(((ids, qualifiers, tags), chain, pseudo))
            chain = []
            relation = None
            ids = qualifiers = tags = 0


class SelectorState:
    __slots__ = ("children", "descendants", "adjacent", "siblings", "node", "seen", "variables",
                 "baseline", "visible", "generated", "context", "table")

    def __init__(self, children=0, descendants=0):
        self.generated = None
        # 子孫から見た最も近いクエリコンテナ（段6az）と、表の内部かどうか。
        self.context = None
        self.table = False
        self.variables = {}
        self.baseline = self.variables
        self.visible = True
        self.node = self.seen = None
        self.children = children
        self.descendants = descendants
        self.adjacent = self.siblings = 0


MEDIA_DEPTH = 8
MEDIA_QUERIES = 128
MEDIA_CONDITIONS = 32
MEDIA_RULE = re.compile(r"@media(?=\s|\(|$)", re.I | re.ASCII)
MEDIA_WIDTH = re.compile(
    r"\(\s*((?:min-|max-)?width)\s*:\s*"
    r"([+]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+))(px|em|rem)\s*\)", re.ASCII)
# 段6ho: Media Queries 5 の prefers-color-scheme。値を省いた真偽文脈は light / dark のどちらでも真。
# OS や利用者の設定は読まず、選好は常に light とする（段6hn のページ既定と同じ）。
MEDIA_SCHEME = re.compile(r"\(\s*prefers-color-scheme\s*(?::\s*(light|dark)\s*)?\)", re.ASCII)
# 段6hp: Media Queries 5 §12.4 の forced-colors。OS 設定は読まず色の強制上書きも行わないため常に none。
# 値を省いた真偽文脈 (forced-colors) は実値が none のため偽（Media Queries 5 §2.4.2）。
MEDIA_FORCED_COLORS = re.compile(r"\(\s*forced-colors\s*(?::\s*(none|active)\s*)?\)", re.ASCII)
# 段6hq: OS 設定は読まず no-preference 固定。真偽文脈では偽（Media Queries 5 §12.3）。
MEDIA_CONTRAST = re.compile(
    r"\(\s*prefers-contrast\s*(?::\s*(no-preference|less|more|custom)\s*)?\)", re.ASCII)
# 段6hr: Media Queries 5 §12.1 の prefers-reduced-motion。OS 設定は読まず no-preference 固定で、
# アニメーションの低減は行わない。真偽文脈では偽。
MEDIA_MOTION = re.compile(r"\(\s*prefers-reduced-motion\s*(?::\s*(no-preference|reduce)\s*)?\)", re.ASCII)
# 段6hs: Media Queries 5 §12.2 の prefers-reduced-transparency。OS 設定は読まず no-preference 固定で、
# 透明度の低減は行わない。真偽文脈では偽。
MEDIA_TRANSPARENCY = re.compile(
    r"\(\s*prefers-reduced-transparency\s*(?::\s*(no-preference|reduce)\s*)?\)", re.ASCII)
# 段6ht: Media Queries 5 §12.7。OS 設定は読まず no-preference 固定。通信量は変更しない。
MEDIA_REDUCED_DATA = re.compile(
    r"\(\s*prefers-reduced-data\s*(?::\s*(no-preference|reduce)\s*)?\)", re.ASCII)
# 段6hu: Media Queries 5 §6.6 の inverted-colors。OS 設定は読まず色反転なし（none）固定で、
# 描画色の反転は行わない。真偽文脈では偽。
MEDIA_INVERTED = re.compile(r"\(\s*inverted-colors\s*(?::\s*(none|inverted)\s*)?\)", re.ASCII)
# 段6ia / 6ie: Media Queries 5 §9.1 の scripting。既定（未許可）は none、利用者許可時は enabled。
# 真偽文脈（§2.4.2）では none が偽、enabled が真。
MEDIA_SCRIPTING = re.compile(r"\(\s*scripting\s*(?::\s*(none|initial-only|enabled)\s*)?\)", re.ASCII)


def media_query(query, width, scripting=False):
    query = " ".join(query.split())
    prefix = re.match(r"(not|only) ", query)
    if prefix:
        query = query[prefix.end():]
    parts = query.split(" and ")
    matches = True
    if not query.startswith("("):
        kind = parts.pop(0)
        if not re.fullmatch(r"[a-z_][a-z0-9_-]*", kind) or kind in {
                "and", "or", "only", "not"}:
            return False
        matches = kind in ("all", "screen")
    for part in parts:
        if scheme := MEDIA_SCHEME.fullmatch(part):
            matches &= scheme[1] != "dark"
            continue
        if forced := MEDIA_FORCED_COLORS.fullmatch(part):
            matches &= forced[1] == "none"
            continue
        if script := MEDIA_SCRIPTING.fullmatch(part):
            # §3: タイプなしでは only は使えず、not の対象は括弧一組に限る。
            if prefix and query.startswith("(") and (prefix[1] == "only" or len(parts) > 1):
                return False
            actual = "enabled" if scripting else "none"
            matches &= scripting if script[1] is None else script[1] == actual
            continue
        if preference := (
                MEDIA_CONTRAST.fullmatch(part)
                or MEDIA_MOTION.fullmatch(part)
                or MEDIA_TRANSPARENCY.fullmatch(part)
                or MEDIA_REDUCED_DATA.fullmatch(part)
                or MEDIA_INVERTED.fullmatch(part)):
            # §3: タイプなしでは only は使えず、not の対象は括弧一組に限る。
            if prefix and query.startswith("(") and (prefix[1] == "only" or len(parts) > 1):
                return False
            matches &= preference[1] in ("no-preference", "none")
            continue
        condition = MEDIA_WIDTH.fullmatch(part)
        if not condition:
            return False
        name, number, unit = condition.groups()
        pixels = float(number) * (1 if unit == "px" else 16)
        if pixels == float("inf"):
            return False
        if name == "width":
            matches &= width == pixels
        elif name == "min-width":
            matches &= width >= pixels
        else:
            matches &= width <= pixels
    # 不正な条件は途中で除外し、有効なクエリだけを全体として反転する。
    return not matches if prefix and prefix[1] == "not" else matches


def media_matches(source, width, scripting=False):
    queries = source.lower().split(",", MEDIA_QUERIES)
    # 一致する枝が先にあっても、上限超過なら規則全体を無効にする。
    return (len(queries) <= MEDIA_QUERIES
            and all(q.count("(") <= MEDIA_CONDITIONS for q in queries)
            and any(media_query(q, width, scripting) for q in queries))


SUPPORTS_RULE = re.compile(r"@supports(?=\s|\(|$)", re.I | re.ASCII)
# 段6bq: @layer 規則。名前はドットで区切った識別子（入れ子）。個数と入れ子の深さに上限を設ける。
LAYER_RULE = re.compile(r"@layer(?=\s|$)", re.I | re.ASCII)
LAYER_NAME = re.compile(r"-?[A-Za-z_][A-Za-z0-9_-]*(?:\.-?[A-Za-z_][A-Za-z0-9_-]*)*")
MAX_LAYERS = 64
MAX_LAYER_DEPTH = 8
LAYER_TOP = 1 << 30
VARIABLE_PROPERTIES = set(LENGTH_KEYS) | set("""
content display overflow visibility font-weight font-style text-transform white-space overflow-wrap word-break
text-overflow list-style-type list-style-position list-style opacity text-indent
letter-spacing word-spacing text-align text-decoration line-height font-size vertical-align
table-layout border-collapse border-spacing caption-side empty-cells box-sizing
aspect-ratio object-fit object-position
color background-color color-scheme font-family container-type container-name container
float clear position z-index
flex-direction flex-wrap justify-content align-items align-self order flex-grow flex-shrink gap flex
grid grid-template grid-template-columns grid-template-rows grid-template-areas grid-auto-flow grid-auto-columns grid-auto-rows
grid-column grid-row grid-area grid-column-start grid-column-end grid-row-start grid-row-end
justify-items justify-self align-content
""".split())
SUPPORTS_TERM = re.compile(r"([\w-]*)\(")
SUPPORTS_OPERATOR = re.compile(r"\s+(and|or)\s+", re.I | re.ASCII)
SUPPORTS_DECL = re.compile(rf"({IDENT})\s*:\s*")
SUPPORTED_DISPLAYS = frozenset(("none", "block", "inline", "flex", "grid", "inline-grid", "block grid", "inline grid",
                                "inline-flex", "inline flex", "inline-block", "inline flow-root", "flow-root", "block flow-root",
                                "table", "block table", "inline-table", "inline table",
                                "table-row-group", "table-header-group", "table-footer-group",
                                "table-row", "table-cell", "table-caption", "table-column", "table-column-group"))


def supports_declaration(name, value):
    value, _ = priority(value.strip())
    if not value or ";" in value:
        raise ValueError
    if name.startswith("--"):
        custom_name(name)
        variable_parts(value)
        return True
    name, value = name.lower(), value.lower()
    # 単独の var() は要素ごとに展開される。未知のプロパティを
    # declarations の保留値だけで対応済みと判定しない。
    if value.startswith("var("):
        parts = variable_parts(value)
        if len(parts) != 3 or parts[0] or parts[-1]:
            return False
        if box := BOX_PROPERTY.fullmatch(name):
            return box[1] == "border" or not box[3]
        return name in VARIABLE_PROPERTIES
    if VAR_OPEN.search(value) and MATH_OPEN.search(value):
        # 要素によって変わる var() の型は条件判定時には未確定。
        # 数または長さを代入できる形か、通常の宣言と同じ解析器で確認する。
        if len(value) > MAX_VAR_LENGTH:
            return False
        parts = variable_parts(value)
        value = "".join("var(--x)" if isinstance(p, tuple) else p for p in parts)
    # display の受理だけでは inline-flex・inline-block 等の配置には対応していない。
    if name == "display" and " ".join(value.split()) not in SUPPORTED_DISPLAYS:
        return False
    return bool(parse_value(name, value))


def supports_matches(source):
    # 括弧を一度だけ対応付け、深さ・項数は既存の条件数以内に抑える。
    ends = {}
    stack = []
    for token in VALUE_TOKEN.finditer(source):
        if token[0].lower() in ("(", "var("):
            stack.append(token.end() - 1)
            if len(stack) > MEDIA_CONDITIONS:
                return False
        elif token[0] == ")":
            if not stack or len(ends) >= MEDIA_CONDITIONS:
                return False
            ends[stack.pop()] = token.start()
    if stack:
        return False

    def condition(start, stop):
        while start < stop and source[start].isspace():
            start += 1
        while start < stop and source[stop - 1].isspace():
            stop -= 1
        negated = source[start:start + 3].lower() == "not" and source[start + 3:start + 4].isspace()
        if negated:
            start += 3
            while start < stop and source[start].isspace():
                start += 1
        operator = None
        results = []
        while True:
            term = SUPPORTS_TERM.match(source, start, stop)
            if not term or term.end() - 1 not in ends:
                raise ValueError
            end = ends[term.end() - 1]
            inner = source[term.end():end].strip()
            if term[1]:
                name = term[1].lower()
                if name in ("not", "and", "or") or not re.fullmatch(IDENT, term[1]):
                    raise ValueError
                result = name == "selector" and len(selectors(inner, strict=True)) == 1
            elif decl := SUPPORTS_DECL.match(inner):
                result = supports_declaration(decl[1], inner[decl.end():])
            else:
                result = condition(term.end(), end)
            results.append(result)
            if end + 1 == stop:
                break
            join = SUPPORTS_OPERATOR.match(source, end + 1, stop)
            if negated or not join or (operator and operator != join[1].lower()):
                raise ValueError
            operator = join[1].lower()
            start = join.end()
        if negated:
            return not results[0]
        return any(results) if operator == "or" else all(results)

    try:
        return condition(0, len(source))
    except ValueError:
        return False


# 段6az: @container 規則。寸法の数値は @media と同じ px・em・rem（1em=16px）。
CONTAINER_RULE = re.compile(r"@container(?=\s|\(|$)", re.I | re.ASCII)
CONTAINER_LENGTH = re.compile(r"([+]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+))(px|em|rem)", re.I | re.ASCII)
CONTAINER_AXES = {"width": 0, "inline-size": 0, "height": 1, "block-size": 1}
CONTAINER_PLAIN = re.compile(r"\s*([A-Za-z-]+)\s*:\s*(\S+)\s*", re.ASCII)
CONTAINER_RANGE = re.compile(r"\s*(<=|>=|<|>|=)\s*", re.ASCII)
CONTAINER_TERM = re.compile(rf"\(|({IDENT})\(")
UNKNOWN = ("unknown",)
Query = namedtuple("Query", "name condition height")
STYLE_SPACE = re.compile(r"""(\\.|"[^"\\]*(?:\\.[^"\\]*)*"|'[^'\\]*(?:\\.[^'\\]*)*')|[ \t\r\n\f]+""")
UNQUOTED_SEMI = re.compile(r"""\\.|"[^"\\]*(?:\\.[^"\\]*)*"|'[^'\\]*(?:\\.[^'\\]*)*'|(;)""")


def normalize_style_value(value):
    return STYLE_SPACE.sub(lambda m: m[1] if m[1] else " ", value.strip())


def freeze_parts(parts):
    return tuple((name, freeze_parts(fb) if fb is not None else None) if isinstance(p, tuple) else p
                 for p in parts for name, fb in ([p] if isinstance(p, tuple) else [(None, None)]))


def style_feature(source):
    source = source.strip()
    if not source or any(m.group(1) for m in UNQUOTED_SEMI.finditer(source)):
        return UNKNOWN
    name, colon, value = source.partition(":")
    if not colon:
        try:
            return ("style_var_bool", custom_name(source))
        except ValueError:
            return UNKNOWN
    name, value = name.strip(), value.strip()
    if not name or not value:
        return UNKNOWN
    try:
        value, marked = priority(value)
    except ValueError:
        return UNKNOWN
    if marked or not value:
        return UNKNOWN
    if name.startswith("--"):
        try:
            cname = custom_name(name)
        except ValueError:
            return UNKNOWN
        if VAR_OPEN.search(value):
            try:
                return ("style_var", cname, freeze_parts(variable_parts(value)), True)
            except ValueError:
                return UNKNOWN
        return ("style_var", cname, normalize_style_value(value), False)
    name = name.lower()
    box = BOX_PROPERTY.fullmatch(name)
    if box:
        if box[1] != "border" and box[3]:
            return UNKNOWN
    elif name == "content" or name not in VARIABLE_PROPERTIES:
        return UNKNOWN
    val_lower = value.lower()
    if VAR_OPEN.search(val_lower):
        try:
            parts = variable_parts(value)
        except ValueError:
            return UNKNOWN
        if val_lower.startswith("var("):
            if len(parts) != 3 or parts[0] or parts[-1]:
                return UNKNOWN
            return ("style_prop", name, freeze_parts(parts), True)
        if MATH_OPEN.search(val_lower):
            if len(value) > MAX_VAR_LENGTH:
                return UNKNOWN
            test_val = "".join("var(--x)" if isinstance(p, tuple) else p for p in parts).lower()
            if not parse_value(name, test_val):
                return UNKNOWN
            return ("style_prop", name, freeze_parts(parts), True)
        return UNKNOWN
    if name == "display" and " ".join(val_lower.split()) not in SUPPORTED_DISPLAYS:
        return UNKNOWN
    parsed = parse_value(name, value)
    if not parsed:
        return UNKNOWN
    return ("style_prop", name, tuple(sorted(parsed.items(), key=lambda kv: str(kv[0]))), False)


def style_condition(source):
    source = source.strip()
    if not source:
        return UNKNOWN
    if source[0] == "(" or (source[:3].lower() == "not" and source[3:4].isspace()):
        ends = {}
        stack = []
        for token in VALUE_TOKEN.finditer(source):
            if token[0].lower() in ("(", "var("):
                stack.append(token.end() - 1)
                if len(stack) > MEDIA_CONDITIONS:
                    return UNKNOWN
            elif token[0] == ")":
                if not stack or len(ends) >= MEDIA_CONDITIONS:
                    return UNKNOWN
                ends[stack.pop()] = token.start()
            elif token[0] == "," and not stack:
                return UNKNOWN
        if stack:
            return UNKNOWN

        def condition(start, stop):
            while start < stop and source[start].isspace():
                start += 1
            while start < stop and source[stop - 1].isspace():
                stop -= 1
            negated = source[start:start + 3].lower() == "not" and source[start + 3:start + 4].isspace()
            if negated:
                start += 4
                while start < stop and source[start].isspace():
                    start += 1
            operator = None
            terms = []
            while True:
                if start >= stop or source[start] != "(" or start not in ends:
                    raise ValueError
                end = ends[start]
                inner = source[start + 1:end].strip()
                if not inner:
                    terms.append(UNKNOWN)
                elif inner[0] == "(" or (inner[:3].lower() == "not" and inner[3:4].isspace()):
                    try:
                        terms.append(condition(start + 1, end))
                    except ValueError:
                        terms.append(UNKNOWN)
                else:
                    terms.append(style_feature(inner))
                if end + 1 == stop:
                    break
                join = SUPPORTS_OPERATOR.match(source, end + 1, stop)
                if negated or not join or (operator and operator != join[1].lower()):
                    raise ValueError
                operator = join[1].lower()
                start = join.end()
            if negated:
                return ("not", terms[0])
            if len(terms) == 1:
                return terms[0]
            return (operator, tuple(terms))

        try:
            return condition(0, len(source))
        except ValueError:
            return UNKNOWN
    return style_feature(source)


def container_prop_keys(name):
    if match := BOX_PROPERTY.fullmatch(name):
        kind, side, component = match.groups()
        kinds = (component or kind,)
        if kind == "border" and not component:
            kinds = ("style", "width", "color")
        return tuple((field, edge) for edge in ((side,) if side else SIDES) for field in kinds)
    if name == "container":
        return ("container-name", "container-type")
    if name == "gap":
        return ("row-gap", "column-gap")
    if name == "flex":
        return ("flex-grow", "flex-shrink", "flex-basis")
    if name == "grid-template":
        return ("grid-template-columns", "grid-template-rows", "grid-template-areas")
    if name == "grid":
        return ("grid-template-columns", "grid-template-rows", "grid-template-areas",
                "grid-auto-flow", "grid-auto-columns", "grid-auto-rows")
    if name == "grid-column":
        return ("grid-column-start", "grid-column-end")
    if name == "grid-row":
        return ("grid-row-start", "grid-row-end")
    if name == "grid-area":
        return ("grid-row-start", "grid-column-start", "grid-row-end", "grid-column-end")
    return (name,)


def container_prop_value(key, tag, props, style, attributes):
    if isinstance(key, tuple):
        kind, side = key
        if kind in ("margin", "padding"):
            return props.get(key, 0)
        if kind == "style":
            return props.get(key, "none")
        if kind == "width":
            return props.get(key, 3 if props.get(("style", side), "none") != "none" else 0)
        val = props.get(key, "currentcolor")
        if val == "currentcolor":
            return style.ink
        resolved = resolve_color(val, style.ink, style.scheme)
        return style.ink if resolved is None else resolved
    if key == "color-scheme":
        return style.scheme
    if key == "color":
        return style.ink
    if key == "font-size":
        return 16 if style.size is None else style.size
    if key == "font-weight":
        return bool(style.weight)
    if key == "font-style":
        return bool(style.italic)
    if key == "text-decoration":
        return frozenset() if style.decoration is None else style.decoration
    if key == "font-family":
        return "sans-serif" if style.family is None else style.family
    if key == "text-indent":
        return (0.0, False) if style.indent == 0 else style.indent
    if key == "visibility":
        return style.visible
    if key == "text-align":
        return style.align
    if key == "text-transform":
        return style.transform
    if key == "white-space":
        return style.space or "normal"
    if key == "list-style-type":
        return style.ltype or "disc"
    if key == "list-style-position":
        return style.lpos if style.lpos in ("inside", "outside") else "outside"
    if key == "overflow-wrap":
        return style.owrap or "normal"
    if key == "word-break":
        return style.wbreak or "normal"
    if key == "letter-spacing":
        return style.letter
    if key == "word-spacing":
        return style.word
    if key == "line-height":
        return style.leading
    if key == "vertical-align":
        return props.get("vertical-align", "baseline")
    if key == "opacity":
        return props.get("opacity", 1)
    if key == "background-color":
        val = resolve_color(props.get("background-color", None), style.ink, style.scheme)
        return None if isinstance(val, tuple) and val[1] == 0 else val
    if key == "display":
        return props.get("display", "none" if "hidden" in attributes else "block" if tag in BLOCKS else "inline")
    if key == "overflow":
        return props.get("overflow", "visible")
    if key in ("float", "clear"):
        return props.get(key, "none")
    if key == "position":
        return props.get(key, "static")
    if key in FLEX_DEFAULTS:
        return props.get(key, FLEX_DEFAULTS[key])
    if key == "table-layout":
        return props.get("table-layout", "auto")
    if key == "border-collapse":
        return style.bcoll or "separate"
    if key == "border-spacing":
        return style.bspace or (0.0, 0.0)
    if key == "caption-side":
        return style.cside or "top"
    if key == "empty-cells":
        return style.ecells or "show"
    if key == "aspect-ratio":
        # 段6ck: 初期値は auto（内部表現は 0.0）。
        return props.get(key, 0.0)
    if key == "object-fit":
        return props.get(key, "fill")
    if key == "object-position":
        return props.get(key, "50% 50%")
    if key == "box-sizing":
        # 段6by: 計算値（inherit / initial / unset は解決済み）と比較する。
        return style.bsizing
    if key == "container-type":
        return props.get("container-type", "normal")
    if key == "container-name":
        return props.get("container-name", frozenset())
    return props.get(key, None)


def collect_style_queries(node, queried_vars, queried_props):
    kind = node[0]
    if kind == "style_var_bool":
        queried_vars.add(node[1])
        return False
    if kind == "style_var":
        queried_vars.add(node[1])
        return node[3]
    if kind == "style_prop":
        queried_props.add("color-scheme")
        if node[3]:
            for key in container_prop_keys(node[1]):
                queried_props.add(key)
                if key == "background-color" or (isinstance(key, tuple) and key[0] == "color"):
                    queried_props.add("color")
            return True
        for key, val in node[2]:
            queried_props.add(key)
            if (key == "background-color" and isinstance(val, CurrentColorMix)) or (
                    isinstance(key, tuple) and key[0] == "color"):
                queried_props.add("color")
        return False
    if kind == "not":
        return collect_style_queries(node[1], queried_vars, queried_props)
    if kind in ("and", "or"):
        has_var = False
        for child in node[1]:
            if collect_style_queries(child, queried_vars, queried_props):
                has_var = True
        return has_var
    return False


def container_length(source):
    if not (match := CONTAINER_LENGTH.fullmatch(source)):
        return None
    number = float(match[1]) * (1 if match[2].lower() == "px" else 16)
    return number if math.isfinite(number) else None


def container_feature(source):
    # 寸法条件1個を軸と区間（下限・上限と境界を含むか）に正規化する。
    # 解釈できない括弧内は CSS の <general-enclosed> と同じく「不明」とする。
    if plain := CONTAINER_PLAIN.fullmatch(source):
        name, value = plain[1].lower(), container_length(plain[2])
        prefix, _, base = name.partition("-") if name[:4] in ("min-", "max-") else ("", "", name)
        if base not in CONTAINER_AXES or value is None:
            return UNKNOWN
        low = value if prefix != "max" else None
        high = value if prefix != "min" else None
        return ("feature", CONTAINER_AXES[base], low, True, high, True)
    parts = CONTAINER_RANGE.split(source.strip())
    if len(parts) == 3:
        left, op, right = parts
        if left.lower() in CONTAINER_AXES:
            name, value = left.lower(), container_length(right)
        elif right.lower() in CONTAINER_AXES:
            # 値 op 名前 は 名前 (逆の op) 値 と同じ。
            name, value = right.lower(), container_length(left)
            op = {"<": ">", ">": "<", "<=": ">=", ">=": "<=", "=": "="}[op]
        else:
            return UNKNOWN
        if value is None:
            return UNKNOWN
        if op == "=":
            return ("feature", CONTAINER_AXES[name], value, True, value, True)
        if op[0] == ">":
            return ("feature", CONTAINER_AXES[name], value, op == ">=", None, True)
        return ("feature", CONTAINER_AXES[name], None, True, value, op == "<=")
    if len(parts) == 5:
        first, op1, name, op2, last = parts
        low, high = container_length(first), container_length(last)
        if (name.lower() not in CONTAINER_AXES or low is None or high is None
                or "=" in (op1, op2) or op1[0] != op2[0]):
            return UNKNOWN
        if op1[0] == "<":
            return ("feature", CONTAINER_AXES[name.lower()], low, op1 == "<=", high, op2 == "<=")
        return ("feature", CONTAINER_AXES[name.lower()], high, op2 == ">=", low, op1 == ">=")
    return UNKNOWN


def container_condition(source):
    # 括弧を一度だけ対応付ける。上限は @supports と同じ32組。
    ends = {}
    stack = []
    for token in VALUE_TOKEN.finditer(source):
        if token[0].lower() in ("(", "var("):
            stack.append(token.end() - 1)
            if len(stack) > MEDIA_CONDITIONS:
                return None
        elif token[0] == ")":
            if not stack or len(ends) >= MEDIA_CONDITIONS:
                return None
            ends[stack.pop()] = token.start()
        elif token[0] == "," and not stack:
            return None
    if stack:
        return None

    def condition(start, stop):
        while start < stop and source[start].isspace():
            start += 1
        while start < stop and source[stop - 1].isspace():
            stop -= 1
        negated = source[start:start + 3].lower() == "not" and source[start + 3:start + 4].isspace()
        if negated:
            start += 4
            while start < stop and source[start].isspace():
                start += 1
        operator = None
        terms = []
        while True:
            term = CONTAINER_TERM.match(source, start, stop)
            if not term or term.end() - 1 not in ends:
                raise ValueError
            end = ends[term.end() - 1]
            if term[1]:
                if term[1].lower() in ("not", "and", "or"):
                    raise ValueError
                if term[1].lower() == "style":
                    terms.append(style_condition(source[term.end():end]))
                else:
                    terms.append(UNKNOWN)
            elif "(" in source[term.end():end]:
                try:
                    terms.append(condition(term.end(), end))
                except ValueError:
                    terms.append(UNKNOWN)
            else:
                terms.append(container_feature(source[term.end():end]))
            if end + 1 == stop:
                break
            join = SUPPORTS_OPERATOR.match(source, end + 1, stop)
            if negated or not join or (operator and operator != join[1].lower()):
                raise ValueError
            operator = join[1].lower()
            start = join.end()
        if negated:
            return ("not", terms[0])
        if len(terms) == 1:
            return terms[0]
        return (operator, tuple(terms))

    try:
        return condition(0, len(source))
    except ValueError:
        return None


def container_query(source):
    # [名前] 条件。名前だけの規則やカンマ区切りの複数条件は無視する。
    source = source.strip()
    name = None
    word = re.match(IDENT, source)
    if word and source[word.end():word.end() + 1] != "(" and word[0].lower() != "not":
        if word[0].lower() in CONTAINER_RESERVED:
            return None
        try:
            name = css_decode(word[0])
        except ValueError:
            return None
        if name.startswith("--"):
            return None
        source = source[word.end():]
        if not source[:1].isspace():
            return None
    condition = container_condition(source)
    if condition is None:
        return None
    return Query(name, condition, condition_axes(condition))


def condition_axes(node):
    # 高さを調べる条件は container-type: size のコンテナだけが答えられる。
    if node[0] == "feature":
        return node[1] == 1
    if node[0] == "not":
        return condition_axes(node[1])
    if node[0] in ("and", "or"):
        return any(condition_axes(child) for child in node[1])
    return False


def evaluate_condition(node, sizes, style_state=None):
    # 三値論理（真・偽・不明=None）。不明は最終的に一致しない。
    kind = node[0]
    if kind == "feature":
        _, axis, low, low_closed, high, high_closed = node
        size = sizes[axis]
        if size is None:
            return None
        if low is not None and (size < low or (size == low and not low_closed)):
            return False
        return high is None or size < high or (size == high and high_closed)
    if kind == "style_var_bool":
        if style_state is None:
            return None
        val = style_state.variables.get(node[1])
        return val is not None and bool(val[0].strip())
    if kind == "style_var":
        if style_state is None:
            return None
        _, name, expected, is_var = node
        val = style_state.variables.get(name)
        if val is None:
            return False
        if is_var:
            expanded = expand(expected, style_state.variables)
            if expanded is None:
                return False
            expected = normalize_style_value(expanded[0])
        return normalize_style_value(val[0]) == expected
    if kind == "style_prop":
        if style_state is None:
            return None
        _, name, expected, is_var = node
        if is_var:
            expanded = expand(expected, style_state.variables)
            if expanded is None:
                return False
            parsed = parse_value(name, expanded[0].strip())
            if not parsed:
                return False
            expected_items = parsed.items()
        else:
            expected_items = expected
        scheme = style_state.style_props["color-scheme"]
        for key, val in expected_items:
            if isinstance(key, tuple) and key[0] == "color":
                if val == "currentcolor":
                    val = style_state.style_props["color"]
                elif isinstance(val, CurrentColorMix):
                    val = resolve_color(val, style_state.style_props["color"], scheme)
            elif key == "color" and isinstance(val, CurrentColorMix):
                val = resolve_color(val, style_state.style_props["color"], scheme)
            elif key == "background-color" and isinstance(val, CurrentColorMix):
                val = resolve_color(val, style_state.style_props.get("color", "#000000"), scheme)
                if isinstance(val, tuple) and val[1] == 0:
                    val = None
            if style_state.style_props.get(key) != val:
                return False
        return True
    if kind == "not":
        result = evaluate_condition(node[1], sizes, style_state)
        return None if result is None else not result
    if kind == "and":
        results = [evaluate_condition(child, sizes, style_state) for child in node[1]]
        return False if False in results else None if None in results else True
    if kind == "or":
        results = [evaluate_condition(child, sizes, style_state) for child in node[1]]
        return True if True in results else None if None in results else False
    return None


# 名前探索の記録はコンテナごとに件数を限り、判定結果の再利用も全体で上限を設ける。
LOOKUP_LIMIT = 64
RESULT_LIMIT = 1 << 16
BLOCKED_LIMIT = 4096


class QueryContainer:
    # 祖先のクエリコンテナを親方向へたどる連結。named・sized は名前を持つ・size 型の
    # 最も近い自身または祖先で、名前のないコンテナや inline-size 型を飛ばして探索する。
    # signature は名前・種類・寸法・スタイル状態と祖先の並びが等しいコンテナで共有する番号。
    __slots__ = ("names", "kind", "sizes", "parent", "named", "sized", "lookup", "signature",
                 "usable_width", "usable_height", "variables", "style_props")

    def __init__(self, names, kind, sizes, parent, signature, variables=None, style_props=None):
        self.names, self.kind, self.sizes, self.parent = names, kind, sizes, parent
        self.named = self if names else parent and parent.named
        self.sized = self if kind == "size" else parent and parent.sized
        self.usable_width = sizes[0] if sizes[0] is not None else (parent.usable_width if parent is not None else None)
        self.usable_height = sizes[1] if (kind == "size" and sizes[1] is not None) else (
            parent.usable_height if parent is not None else None)
        self.signature = signature
        self.variables = variables if variables is not None else {}
        self.style_props = style_props if style_props is not None else {}
        self.lookup = {}

    def find(self, name, height):
        # 名前（指定時）と、高さを調べる場合は size 型を満たす最も近い祖先。
        if name is None:
            return self.sized if height else self
        key = name, height
        node, path, found = self.named, [], None
        while node is not None:
            if key in node.lookup:
                found = node.lookup[key]
                break
            if name in node.names and (not height or node.kind == "size"):
                found = node
                break
            path.append(node)
            node = node.parent and node.parent.named
        for visited in path:
            if len(visited.lookup) < LOOKUP_LIMIT:
                visited.lookup[key] = found
        return found


class ColorProfiles(dict):
    """登録できなかった定義と、定義のない名前を区別する。"""
    def __init__(self):
        super().__init__()
        self.rejected = set()
        self.overflow = False


class Stylesheet:
    def __init__(self, width=0, zoom=100, scripting=False):
        self.width = width
        self.scripting = scripting
        # コンテナ寸法は配置と同じ拡大後の画素で計算し、拡大前の px で比較する。
        self.scale = zoom // 100
        self.available = round(width * self.scale)
        self.last_computed = [None, None]
        self.rules = []
        self.profiles = ColorProfiles()
        self.profile_count = 0
        self.ready = False
        self.queried = 0
        # 段6az: 宣言された名前、コンテナの共有番号、判定結果（いずれも上限付きで再利用）。
        self.declared = set()
        self.signatures = {}
        self.results = {}
        self.blocked_cache = {}
        self.query_ids = {}
        self.style_signatures = {}
        self.style_queried_vars = ()
        self.style_queried_props = ()
        self.style_query_has_var = False
        self.has_style_queries = False
        # 段6bq: レイヤーの順序。(親の道筋, 名前) → 兄弟の中での番号（最初に現れた順）。匿名は毎回新しい番号。
        self.layer_index = {}
        self.layer_next = {}
        self.layer_count = 0
        self.layered = False

    def layer_path(self, base, names, anonymous=False):
        # 名前（ドット区切りは入れ子）を base からの道筋に解決する。深さか個数の上限を超えるときは
        # 何も登録せずに None を返す（途中までの親レイヤーも登録しない）。
        parts = [None] if anonymous else names.split(".")
        if len(base) + len(parts) > MAX_LAYER_DEPTH:
            return None
        path, fresh = base, len(parts)
        for name in parts:
            if name is None or (path, name) not in self.layer_index:
                break
            path += (self.layer_index[path, name],)
            fresh -= 1
        if self.layer_count + fresh > MAX_LAYERS:
            return None
        path = base
        for name in parts:
            key = path, name
            if name is None or key not in self.layer_index:
                self.layer_count += 1
                number = self.layer_next.get(path, 0)
                self.layer_next[path] = number + 1
                if name is not None:
                    self.layer_index[key] = number
            else:
                number = self.layer_index[key]
            path = path + (number,)
        return path

    def add(self, source, depth=0, conditional=False, queries=(), layer=()):
        for selector, block in css_parts(source, stylesheet=True):
            if selector.startswith("@") and (rule := LAYER_RULE.match(selector)):
                if depth >= MEDIA_DEPTH:
                    continue
                prelude = selector[rule.end():].strip()
                if block is None:
                    # 順序宣言 @layer a, b.c;（空の宣言や不正な名前を含むときは文全体を無視）。
                    names = [name.strip() for name in prelude.split(",")]
                    if all(LAYER_NAME.fullmatch(name) for name in names):
                        for name in names:
                            # 上限を超える名前だけを飛ばし、後ろの名前の判定は続ける。
                            self.layer_path(layer, name)
                    continue
                if prelude and not LAYER_NAME.fullmatch(prelude):
                    continue
                if (path := self.layer_path(layer, prelude, anonymous=not prelude)) is not None:
                    self.layered = True
                    self.add(block, depth + 1, conditional, queries, path)
                continue
            if block is None:
                continue
            if selector.startswith("@"):
                # 要素ごとに真偽が異なる @container 内は文書共通の定義に含めない。
                if profile := PROFILE_RULE.fullmatch(selector.strip()):
                    if queries or self.profile_count < ICC_RULE_LIMIT:
                        if not queries:
                            self.profile_count += 1
                        try:
                            name = custom_name(profile[1])
                        except ValueError:
                            continue
                        if queries:
                            self.profiles.rejected.add(name)
                            self.ready = False
                            continue
                        try:
                            convert, inverse, components = _embedded_profile(block)
                        except (KeyError, ValueError, OverflowError, struct.error):
                            self.profiles.rejected.add(name)
                            self.ready = False
                            continue
                        order = layer + (LAYER_TOP,)
                        if name not in self.profiles or order >= self.profiles[name][0]:
                            self.profiles[name] = order, convert, inverse, components
                            self.ready = False
                    else:
                        # 上限以降の名前は収集せず、未登録名の判定を保留する。
                        self.profiles.overflow = True
                        self.ready = False
                    continue
                if depth >= MEDIA_DEPTH:
                    continue
                if ((media := MEDIA_RULE.match(selector))
                        and media_matches(selector[media.end():], self.width, self.scripting)):
                    self.add(block, depth + 1, conditional, queries, layer)
                elif (supports := SUPPORTS_RULE.match(selector)) and supports_matches(selector[supports.end():]):
                    self.add(block, depth + 1, True, queries, layer)
                elif ((container := CONTAINER_RULE.match(selector))
                        and (query := container_query(selector[container.end():]))):
                    # 条件は要素ごとに判定する。入れ子の @container はすべて満たす必要がある。
                    self.add(block, depth + 1, conditional, queries + (query,), layer)
                continue
            # 後続の style にも定義があり得るので参照候補は compile まで保留する。
            if values := (block if "--" in block and ("color(" in block.lower() or "color-mix(" in block.lower()) else declarations(block)):
                for specificity, chain, pseudo in selectors(selector):
                    self.rules.append((specificity, chain, values, conditional, pseudo, queries, layer + (LAYER_TOP,)))
                    self.ready = False

    def compile(self):
        # 複合セレクターごとに1ビット。詳細度の安定ソートで上位ビットほど優先。
        self.starts = self.children = self.descendants = 0
        self.adjacent = self.siblings = 0
        self.positions = set()
        self.structural = False
        self.tests = {}
        self.last_tests = {}
        self.last_computed = [None, None]
        self.properties = {}
        self.important = {}
        self.values = {}
        masks = {}
        frequency = Counter()
        pos = 0
        self.conditional = 0
        self.queried = 0
        self.query_of = {}
        self.pseudos = {"before": 0, "after": 0, "marker": 0}
        self.important_key = {}
        # 段6bq: 通常の宣言はレイヤー外が最優先で、レイヤーは後に宣言されたものほど優先。
        deferred = {}
        for specificity, chain, values, conditional, pseudo, queries, layer in sorted(
                self.rules, key=lambda rule: (rule[6], rule[0])):
            if isinstance(values, str):
                if values not in deferred:
                    deferred[values] = declarations(values, self.profiles)
                values = deferred[values]
                if not values:
                    continue
            for relation, parts in chain:
                bit = 1 << pos
                if relation is None:
                    self.starts |= bit
                elif relation == ">":
                    self.children |= bit
                elif relation == "+":
                    self.adjacent |= bit
                elif relation == "~":
                    self.siblings |= bit
                else:
                    self.descendants |= bit
                if parts not in masks:
                    frequency.update(parts)
                masks[parts] = masks.get(parts, 0) | bit
                pos += 1
            if pseudo:
                self.pseudos[pseudo] |= bit
            if conditional:
                self.conditional |= bit
            if queries:
                # @container は対象要素の最終成分だけに掛かり、詳細度は変えない。
                self.queried |= bit
                self.query_of[pos - 1] = tuple(
                    (self.query_ids.setdefault(query, len(self.query_ids)), query) for query in queries)
            self.values[pos] = values
            # !important ではレイヤーの順序が反転する（先のレイヤーほど優先、レイヤー外が最下位）。
            self.important_key[pos] = tuple(-n for n in layer), specificity, pos
            for name in values.important:
                self.important[name] = self.important.get(name, 0) | bit
            for name in values:
                self.properties[name] = self.properties.get(name, 0) | bit
        # 内側から順に評価し、結果を通常の成分と同じ照合用集合に加える。
        self.logical = {}
        self.logical_inputs = set()
        self.last_inputs = None
        self.index = {}

        self.relative = {}
        self.records = []
        self.by_source = {}

        def register(parts):
            for part in parts:
                if part[0] == "has" and part not in self.relative:
                    self.structural = True
                    self.relative[part] = part[1]
                    for chain in part[1]:
                        for _, compound in chain:
                            register(compound)
                if part[0] == "logical" and part not in self.logical:
                    for choice in part[2]:
                        register(choice)
                        self.logical_inputs.update(choice)
                    self.logical[part] = part[2]
                if part[0] in ("root", "empty", "position"):
                    self.structural = True
                    if part[0] == "position":
                        self.positions.add(part)
                if part[0] == "test":
                    self.tests.setdefault(part[1], set()).add(part)

        for parts, mask in masks.items():
            register(parts)
            key = min(parts, key=frequency.get)
            self.index.setdefault(key, []).append((parts, mask))
        if self.relative:
            self.compile_relative()
        queried_vars = set()
        queried_props = set()
        has_var = False
        for query in self.query_ids:
            if collect_style_queries(query.condition, queried_vars, queried_props):
                has_var = True
        self.style_queried_vars = tuple(sorted(queried_vars))
        self.style_queried_props = tuple(sorted(queried_props, key=str))
        self.style_query_has_var = has_var
        self.has_style_queries = bool(queried_vars or queried_props)
        self.ready = True

    def compile_relative(self):
        # 各列の先頭に起点用の1ビットを置く。末尾から右シフトして
        # 直前の成分へ進む。異なる列の間には一致を伝えない。
        self.anchors = {}
        self.anchor_mask = 0
        self.reverse_index = {}
        self.ends = 0
        self.edges = dict.fromkeys((" ", ">", "+", "~"), 0)
        masks = {}
        bit = 1
        for part, chains in self.relative.items():
            for chain in chains:
                self.anchors[bit.bit_length()] = part
                self.anchor_mask |= bit
                for relation, parts in chain:
                    self.edges[relation] |= bit
                    bit <<= 1
                    masks[parts] = masks.get(parts, 0) | bit
                self.ends |= bit
                bit <<= 1
        frequency = Counter(part for parts in masks for part in parts)
        for parts, mask in masks.items():
            key = min(parts, key=frequency.get)
            self.reverse_index.setdefault(key, []).append((parts, mask))

    def resolve_relative(self):
        # 親より子、兄より弟を先に処理。子孫と後続兄弟だけは累積し、
        # 直後の兄弟の結果は要素ごとに置き換える。深さによる再帰は不要。
        edges = self.edges
        while self.records:
            parent, tag, ordinal, facts = self.records.pop()
            node = parent.facts(tag, ordinal, self.positions, facts)
            self.add_logical(facts)
            matched = self.match_mask(facts, self.reverse_index)
            candidates = node.relative | parent.following
            previous = (matched & (self.ends | candidates)) >> 1
            parent.relative |= (previous & edges[">"]) | ((previous | node.relative) & edges[" "])
            parent.following = ((previous & edges["+"]) |
                                ((previous | parent.following) & edges["~"]))
            node.relative = candidates & self.anchor_mask


    def attribute_facts(self, name, value):
        # 同じ属性値が続く場合は再利用。保持する値は属性名ごとに直近の一つ。
        previous = self.last_tests.get(name)
        if previous and previous[0] == value:
            return previous[1]
        folded = value.translate(ASCII_LOWER)
        words = {}
        hits = set()
        for test in self.tests[name]:
            _, _, op, expected, insensitive = test
            actual = folded if insensitive else value
            if op == "~=":
                if insensitive not in words:
                    words[insensitive] = set(CSS_WORD.findall(actual))
                if expected in words[insensitive]:
                    hits.add(test)
            elif attribute_matches(actual, op, expected):
                hits.add(test)
        self.last_tests[name] = value, hits
        return hits

    def add_logical(self, facts):
        if self.logical:
            # 引数に関係する成分が同じなら直前の結果を再利用する。
            inputs = facts & self.logical_inputs
            if inputs != self.last_inputs:
                self.last_inputs = inputs
                self.last_logical = inputs.copy()
                for part, choices in self.logical.items():
                    if any(choice <= self.last_logical for choice in choices) != part[1]:
                        self.last_logical.add(part)
            facts.update(self.last_logical)

    @staticmethod
    def match_mask(facts, index):
        matched = 0
        for key in facts:
            for parts, mask in index.get(key, ()):
                if parts <= facts:
                    matched |= mask
        return matched

    def match(self, tag, attributes, parent, position=None):
        if not self.rules:
            state = SelectorState()
            state.context = parent.context
            state.table = parent.table or tag in TABLE_TAGS
            return self.compute(0, attributes, parent, state)
        if not self.ready:
            self.compile()
        facts = {("*",), ("tag", tag), ("#", attributes.get("id"))}
        facts.update((".", cls) for cls in (attributes.get("class") or "").split())
        for name, value in attributes.items():
            facts.add(("attr", name, None))
            facts.add(("attr", name, value or ""))
            if name in self.tests:
                facts.update(self.attribute_facts(name, value or ""))
        node = None
        if parent.node is not None or parent.seen is not None:
            if parent.seen is None:
                node = parent.node.append(tag)
                if self.relative:
                    ordinal = len(parent.node.by_tag[tag]) - 1
                    self.records.append((parent.node, tag, ordinal, facts.copy()))
                    if position is not None:
                        self.by_source[position] = parent.node, ordinal
            else:
                # :has() で表の移動先が変わっても、元の開始タグに対応する
                # 構造解析時の親と番号を使う。暗黙要素は従来どおり順に照合。
                container, ordinal = parent.node, parent.seen[tag]
                if self.relative and position is not None:
                    container, ordinal = self.by_source.get(position, (None, 0))
                if container is not None:
                    node = container.facts(tag, ordinal, self.positions, facts)
                parent.seen[tag] += 1
                if node is not None and self.relative:
                    bits = node.relative
                    while bits:
                        facts.add(self.anchors[bits.bit_length()])
                        bits ^= 1 << (bits.bit_length() - 1)
        self.add_logical(facts)
        matched = self.match_mask(facts, self.index)
        # 親で成立した接頭部を1つ進める。子孫候補だけはさらに下へ引き継ぐ。
        matched &= (self.starts | parent.children | parent.descendants |
                    parent.adjacent | parent.siblings)
        following = matched << 1
        # 親のフレームに直前の要素と先行要素の和を記録。子の兄弟履歴は空から始める。
        parent.adjacent = following & self.adjacent
        parent.siblings |= following & self.siblings
        state = SelectorState(following & self.children,
                              parent.descendants | (following & self.descendants))
        state.node = node
        state.context = parent.context
        state.table = parent.table or tag in TABLE_TAGS
        if parent.seen is not None:
            state.seen = Counter()
        # 疑似要素は兄弟履歴に加えず、対象の継承値が決まってから計算する。
        generated = matched & (self.pseudos["before"] | self.pseudos["after"] | self.pseudos["marker"])
        if (generated and "hidden" not in attributes and tag not in MEDIA
                and tag not in TABLE_PARTS
                and tag not in ("br", "hr", "img", "input", "textarea", "select", "meter", "progress")
                and (tag in TAGS or tag in ("html", "body"))):
            state.generated = generated, attributes
        own = matched ^ generated
        if own & self.queried:
            # 要素自身の規則は祖先のコンテナで判定する（自身の寸法には戻らない）。
            own &= ~self.blocked(parent.context, own & self.queried)
        return self.compute(own, attributes, parent, state)

    def blocked(self, context, bits):
        # 条件を満たさない @container 内の規則のビット。寸法と祖先の並びが等しい
        # コンテナ（共有番号が同じ）の間で結果を再利用する。
        if context is None:
            return bits
        key = context.signature, bits
        cached = self.blocked_cache.get(key)
        if cached is not None:
            return cached
        result = 0
        rest = bits
        while rest:
            index = rest.bit_length() - 1
            rest ^= 1 << index
            if not all(self.holds(context, number, query) for number, query in self.query_of[index]):
                result |= 1 << index
        if len(self.blocked_cache) < BLOCKED_LIMIT:
            self.blocked_cache[key] = result
        return result

    def holds(self, context, number, query):
        key = context.signature, number
        result = self.results.get(key)
        if result is None:
            # どの祖先も宣言していない名前は探索せずに不一致とする。
            if query.name is not None and query.name not in self.declared:
                result = False
            else:
                target = context.find(query.name, query.height)
                result = target is not None and evaluate_condition(query.condition, target.sizes, target) is True
            if len(self.results) < RESULT_LIMIT:
                self.results[key] = result
        return result

    def container(self, names, kind, sizes, parent, style_sig=0, variables=None, style_props=None):
        self.declared.update(names)
        key = names, kind, sizes, style_sig, parent and parent.signature
        signature = self.signatures.setdefault(key, len(self.signatures))
        return QueryContainer(names, kind, sizes, parent, signature, variables, style_props)

    def compute(self, matched, attributes, parent, state):
        inline = declarations(attributes["style"], self.profiles) if attributes.get("style") else {}
        props, state.variables = self.cascade(matched, inline, parent.variables)
        # 条件付き規則が変数経由で非表示指定を覆う場合も、元の非表示を守る。
        ordinary = matched & ~self.conditional if matched else 0
        if ordinary != matched or parent.variables is not parent.baseline:
            base, state.baseline = self.cascade(ordinary, inline, parent.baseline, baseline=True)
            if base.get("display", "none" if "hidden" in attributes else "inline") == "none":
                props["display"] = "none"
        else:
            base, state.baseline = props, state.variables
        state.visible = base.get("visibility", parent.visible)
        if not state.visible:
            props["visibility"] = state.visible
        return props, state

    def important_winner(self, winners):
        # !important は、先に宣言されたレイヤーほど優先（レイヤー外が最下位）。同じなら詳細度、出現順。
        best = None
        while winners:
            pos = winners.bit_length()
            winners ^= 1 << (pos - 1)
            if best is None or self.important_key[pos] > self.important_key[best]:
                best = pos
        return best

    def cascade(self, matched, inline, variables, *, baseline=False):
        if not inline and self.last_computed[baseline]:
            bits, inherited, computed, props = self.last_computed[baseline]
            if bits == matched and (variables is inherited or variables is computed):
                return props.copy(), computed
        props = dict(inline)
        if matched:
            for name, mask in self.properties.items():
                # 重要度を先に比較し、同じならインライン、詳細度、出現順の順。
                winners = matched & self.important.get(name, 0)
                if name in inline and (not winners or name in inline.important):
                    continue
                if winners:
                    pos = self.important_winner(winners) if self.layered else winners.bit_length()
                else:
                    pos = (matched & mask).bit_length()
                if pos:
                    props[name] = self.values[pos][name]
        computed = computed_properties(props, variables, self.profiles)
        if not inline:
            self.last_computed[baseline] = matched, variables, computed, props.copy()
        return props, computed

    def container_sizes(self, context):
        if context is None:
            return self.width, 0
        return (self.width if context.usable_width is None else context.usable_width,
                0 if context.usable_height is None else context.usable_height)

    def resolve(self, tag, attributes, parent, states=None, *, push=False, position=None):
        props, state = self.match(tag, attributes, states[-1] if states else SelectorState(), position)
        if push:
            states.append(state)
        kind = props.get("container-type")
        names = props.get("container-name", frozenset())
        cq = self.container_sizes(state.context)
        style = self.style(tag, attributes, parent, props, cq)
        if style.table_role is not None:
            state.table = True
        if kind in ("size", "inline-size"):
            # 祖先と自身の様式は確定済み。子孫の照合前に寸法を1回だけ求める。
            style_sig, variables, style_props = 0, None, None
            if self.has_style_queries:
                variables = state.variables
                if self.style_query_has_var:
                    var_key = frozenset((k, v[0] if v is not None else None) for k, v in variables.items())
                else:
                    var_key = tuple((k, variables[k][0] if variables.get(k) is not None else None)
                                    for k in self.style_queried_vars)
                style_props = {k: container_prop_value(k, tag, props, style, attributes) for k in self.style_queried_props}
                prop_key = tuple(style_props.items())
                style_sig = self.style_signatures.setdefault((var_key, prop_key), len(self.style_signatures) + 1)
            state.context = self.container(names, kind, self.measure(tag, kind, style, parent, props, state, cq),
                                           state.context, style_sig, variables, style_props)
        return style

    def measure(self, tag, kind, style, parent, props, state, cq=None):
        # 既存の配置と同じ枠の幅計算（place）をたどり、内容の幅を求める。
        # 表の内部・行内要素・非表示の要素は寸法が定まらない（条件は一致しない）。
        if (not style.displayed or state.table or tag in TABLE_TAGS
                or not (tag in BLOCKS or tag in ("html", "body"))):
            return None, None
        scale = self.scale
        width = self.available
        for frame in style.boxes:
            box = Box(frame.edges, width, 16 * scale, scale)
            sides = box.inset[1] + box.inset[3]
            preferred, minimum, maximum = frame.widths
            target = min(pixels(preferred, width, scale, width), pixels(maximum, width, scale, width))
            content = max(1, pixels(minimum, width, scale), target)
            width = min(width, content + sides) - sides
        height = None
        if kind == "size":
            # 寸法の封じ込め: 内容によらず、指定がなければ高さ0として判定する。
            preferred = low = high = None
            if len(style.boxes) > style.container:
                preferred, low, high = (height_px(props.get(key), parent.definite, cq) for key in HEIGHT_KEYS)
                if style.bsizing == "border-box":
                    # 段6by: 枠の高さは内容の高さへ換算済み。測定でも同じ換算をする。
                    own = style.boxes[-1].edges
                    preferred, low, high = (border_box_height(v, own) for v in (preferred, low, high))
            height = preferred or 0
            if high is not None:
                height = min(height, high)
            height = max(height, low or 0)
        return width / scale, height

    @staticmethod
    def style(tag, attributes, parent, props, cq=None):
        width_kw = props.get("width") if isinstance(props.get("width"), IntrinsicWidth) else None
        if width_kw:
            props["width"] = None   # 段6cu: 幅の内在寸法キーワードは枠だけが持つ（他の消費者には auto に見せる）。
        lo_kw, hi_kw = (props.get(key) if isinstance(props.get(key), IntrinsicLimit) else None for key in ("min-width", "max-width"))
        for key, found in (("min-width", lo_kw), ("max-width", hi_kw)):
            if found:
                props[key] = None   # 段6cv: min-width / max-width の内在寸法キーワードも枠だけが持つ。
        intrinsic = None
        if width_kw or lo_kw or hi_kw:
            intrinsic = IntrinsicWidth(width_kw or "")
            intrinsic.limit = width_kw.limit if width_kw else None
            intrinsic.lo, intrinsic.hi = lo_kw, hi_kw
            intrinsic.previous = width_kw.previous if width_kw else None
            intrinsic.cq = cq
        # 段6da: 高さの両内在寸法は一致する。引数は有効性だけを判定し、上下限は枠を閉じるときに適用する。
        content_bounds = set()
        for key in HEIGHT_KEYS:
            spec = props.get(key)
            while isinstance(spec, IntrinsicLimit):
                limit = spec.limit
                relative = isinstance(limit, Relative)
                percent = "%" in limit.source if relative else limit[1]
                valid = not percent or parent.definite is not None
                if valid and relative:
                    parsed = calculate(limit.source, parent.definite or 0, cq)
                    if not parsed or parsed[0] is None or parsed[0] < 0:
                        spec = props[key] = spec.previous
                        continue
                props[key] = CONTENT_HEIGHT if valid else None
                if valid and key != "height":
                    content_bounds.add(key)
                break
        if tag == "mark":
            props.setdefault("background-color", "#ffff00")
        elif tag in ("code", "pre", "kbd", "samp", "var", "tt"):
            props.setdefault("font-family", "monospace")
        if tag == "b":
            props.setdefault("font-weight", True)
        elif tag in ("i", "dfn"):
            props.setdefault("font-style", True)
        if isinstance(props.get("font-size"), Relative):
            props["font-size"] = round(max(8, min(48, relative_px(props["font-size"], parent.size or 16, cq))))
        for key in ("letter-spacing", "word-spacing"):
            if isinstance(props.get(key), Relative):
                props[key] = max(-1638400, min(1638400, relative_px(props[key], 16, cq)))
        if isinstance(props.get("line-height"), Relative):
            props["line-height"] = props["line-height"]._replace(cq=cq)
        va = props.get("vertical-align")
        if isinstance(va, Relative):
            va = va._replace(cq=cq)
        if "font-size" in props:
            reduced = enlarged = False
        elif tag in ("small", "sub", "sup"):
            reduced, enlarged = True, False
        elif tag == "big":
            reduced, enlarged = False, True
        else:
            reduced, enlarged = parent.reduced, parent.enlarged
        script = 0 if va is not None else (-1 if tag == "sup" else 1 if tag == "sub" else parent.script)
        display = props.get("display", "none" if "hidden" in attributes else "inline")
        # 透明なセルには親の背景が透ける。背景自体は継承しない。
        scheme = computed_scheme(props, parent)
        ink = resolve_color(props.get("color", parent.ink), parent.ink, scheme)
        if ink is None:
            ink = parent.ink
        opacity = parent.opacity * props.get("opacity", 1)
        ink_rgb, ink_alpha = color_parts(ink)
        color = composite(ink_rgb, parent.paper, parent.background, opacity * ink_alpha)
        boxes, inline = parent.boxes, parent.inline
        visible = props.get("visibility", parent.visible)
        raw_bg = resolve_color(props.get("background-color"), ink, scheme) if visible else None
        if isinstance(raw_bg, tuple) and raw_bg[1] == 0:
            raw_bg = None
        if raw_bg:
            bg_rgb, bg_alpha = color_parts(raw_bg)
            paper = composite(bg_rgb, parent.paper, parent.paper, bg_alpha) if bg_alpha < 1 else bg_rgb
            background = composite(bg_rgb, parent.paper, parent.background, opacity * bg_alpha)
            obg_ink, obg_alpha = bg_rgb, opacity * bg_alpha
        else:
            paper = parent.paper
            background = None
            obg_ink, obg_alpha = None, 1
        disp_val = props.get("display")
        table_role = None
        if (disp_val is not None and disp_val in TABLE_PART_DISPLAYS
                and tag not in ("html", "body") and tag not in TABLE_TAGS and tag not in ("col", "colgroup")
                and not parent.flexc):
            pos_val = props.get("position")
            if not (visible and (pos_val in ("absolute", "fixed") or props.get("float") in ("left", "right"))):
                table_role = TABLE_PART_DISPLAYS[disp_val]
        # 段6bu: 行・行グループに指定した visibility: collapse は、その行を詰める（親が collapse の表なら hidden 相当のまま）。
        row_collapsed = (visible is COLLAPSE and parent.visible is not COLLAPSE
                         and (table_role in ROW_PARTS or (table_role is None and tag in ROW_PARTS
                                                          and disp_val is None)))
        # 段6by: box-sizing は継承しない。inherit は親の計算値、initial / unset / 未指定は content-box。
        bsizing = props.get("box-sizing")
        bsizing = parent.bsizing if bsizing == "inherit" else bsizing if bsizing in (
            "content-box", "border-box") else "content-box"
        if intrinsic:
            intrinsic.border_box = bsizing == "border-box"
        # 段6bx: 非ブロック要素の display: table / inline-table も表自身の枠を持つ。
        is_table_disp = (disp_val in ("table", "block table", "inline-table", "inline table")
                         and tag not in ("html", "body") and tag not in TABLE_TAGS)
        # 段6ef: セル（td・th・display: table-cell）の margin は CSS Tables 3 では適用されない。td・th は display を指定しない限り
        # セルなので、table_role を持たなくても同じく無視する（display: block などを指定した td・th はセルではない）。
        is_table_cell = table_role == "td"
        ignores_margin = is_table_cell or (disp_val is None and tag in CELLS)
        # 段6eg: 行・行グループは通常の箱を作らず、collapse 用の罫線だけを保持する。
        is_row = table_role in ROW_PARTS or (
            tag in ROW_PARTS and (disp_val is None or TABLE_PART_DISPLAYS.get(disp_val) in ROW_PARTS))
        row_paint = None
        if is_row and visible:
            row_paint = paint_spec(None, box_edges(props, color, parent, opacity, cq, keep_hidden=True, current_ink=ink))
        is_table_caption = table_role == "caption"
        is_table_struct = table_role is not None and not is_table_cell and not is_table_caption
        if is_table_struct or is_row:
            edges = None
        else:
            edges = box_edges(props, color, parent, opacity, cq,
                              (tag in BLOCKS and (tag not in TABLE_TAGS or tag == "table"))
                              or is_table_cell or is_table_caption or is_table_disp,
                              is_table_cell or is_table_disp or tag == "table" or tag in CELLS,
                              current_ink=ink)
            if ignores_margin and edges:
                edges = tuple(edge._replace(margin=0, auto=False) for edge in edges)
                if edges == EMPTY_EDGES:
                    edges = None
            # 段6ei: border-collapse: collapse の表自身の padding は適用しない（枠はセルの外縁の罫線と一致する）。
            # separate では従来どおり表の内側の余白になる。表自身の border・margin は変えない。
            if edges and (tag == "table" or is_table_disp) and props.get("border-collapse", parent.bcoll) == "collapse":
                edges = tuple(edge._replace(padding=0) for edge in edges)
                if edges == EMPTY_EDGES:
                    edges = None
        if edges and not visible:
            # 子が visible に戻っても、親の枠は幅だけを残す。
            edges = tuple(edge._replace(color="transparent") for edge in edges)
        # 段6bz: 列要素・列グループ自身の背景と罫線（親から引き継がない）。
        cpaint = None
        if table_role in ("col", "colgroup") or tag == "colgroup":
            cpaint = paint_spec(background, box_edges(props, color, parent, opacity, cq, keep_hidden=True, current_ink=ink) if visible else None)
        indent, container = parent.indent, parent.container
        definite = parent.definite
        flexc = False
        is_inline_grid = (visible and tag not in ("html", "body") and tag not in TABLE_TAGS
                          and disp_val in ("inline-grid", "inline grid"))
        is_inline_flex = (visible and tag not in ("html", "body") and tag not in TABLE_TAGS
                          and disp_val in ("inline-flex", "inline flex"))
        is_inline_block = (visible and tag not in ("html", "body") and (tag not in TABLE_TAGS or tag == "table")
                           and (disp_val in ("inline-table", "inline table") if tag == "table"
                                else disp_val in ("inline-block", "inline flow-root", "inline-table", "inline table")))
        is_inline_box = is_inline_grid or is_inline_flex or is_inline_block
        is_grid_child = parent.flexc == "grid" and tag not in ("html", "body") and tag not in TABLE_TAGS
        if tag in BLOCKS or tag in ("html", "body") or is_inline_box or is_grid_child or table_role is not None or is_table_disp:
            container = len(boxes)
            if tag in ("html", "body"):
                # 余白・枠は従来どおり無視する。body の左右の margin:auto（中央寄せ）の印だけ残す（段6bo）。
                autos = {side: bool(props.get(("auto", side), False)) for side in ("left", "right")}
                edges = (tuple(Edge(0, 0, 0, "none", "transparent", autos.get(side, False)) for side in SIDES)
                         if tag == "body" and not parent.flexc and any(autos.values()) else None)
            if isinstance(props.get("text-indent"), Relative):
                indent = props["text-indent"]._replace(cq=cq)
            else:
                indent = props.get("text-indent", indent)
            inline = None
            # 深い入れ子でも各ブロックで走査する枠数は一定以下。
            limits = tuple(v._replace(cq=cq) if isinstance(v, Relative) else v
                           for v in (props.get(key) for key in WIDTH_KEYS))
            heights = tuple(height_px(props.get(key), parent.definite, cq) for key in HEIGHT_KEYS)
            ratio = props.get("aspect-ratio") or None
            if props.get("height") == CONTENT_HEIGHT:
                ratio = None   # 段6ct: 高さが内容（min-content / max-content）なら、比率で高さを決めない。
            if props.get("max-height") == CONTENT_HEIGHT and heights[0] is None:
                ratio = None   # 段6cu: max-height が内容の高さなら、比率の最小の高さは内容の高さに抑えられて効かない。
            ratio_frame = None
            if ratio and not table_role and not is_table_disp and tag not in TABLE_TAGS and tag not in ("html", "body"):
                # 段6ck: aspect-ratio（限定対応）。幅が px（%・calc でない）で高さが auto なら、比率から求めた高さを
                # 最小の高さにする（内容が高ければ伸びる）。高さが px で幅が auto なら幅を比率から決める。
                # box-sizing: border-box では比率は外寸（枠の寸法）に掛かるため、換算前の指定にそのまま掛ける。
                plain = lambda v: isinstance(v, tuple) and not v[1]
                wide = limits[0]
                if heights[0] is None and wide is None and is_inline_box and (heights[1] or heights[2] is not None):
                    # 段6cl: 幅が auto の inline-block（収縮幅）は、min-height / max-height を比率で幅の下限・上限へ移す。
                    # 幅が収縮幅のまま、下限（最小の高さ × 比率）より狭ければ広げ、上限（最大の高さ × 比率）より広ければ狭める。
                    # 段6cm: 明示した min-width / max-width が %・calc() のときは、式（max() / min()）にして配置時に解決する。
                    def merge(spec, px, fn):
                        if spec is None:
                            return (min(1638400, px), False)
                        if isinstance(spec, tuple) and not spec[1]:
                            return (min(1638400, (max if fn == "max" else min)(spec[0], px)), False)
                        source = spec.source if isinstance(spec, Relative) else f"{spec[0]}%"
                        return Relative(f"{fn}({min(1638400, px)}px, {source})", spec.cq if isinstance(spec, Relative) else None)

                    low_w, high_w = limits[1], limits[2]
                    if heights[1]:
                        low_w = merge(low_w, heights[1] * ratio, "max")
                    if heights[2] is not None:
                        high_w = merge(high_w, heights[2] * ratio, "min")
                    limits = (limits[0], low_w, high_w)
                # % や calc の min-width / max-width は配置で幅が決まるまで分からないため、閉じるときの経路へ回す。
                fixed_limits = all(v is None or plain(v) for v in limits[1:])
                # flex アイテムの flex-basis（auto 以外）があると主軸の大きさは width と別に決まるため、配置後の幅から求める経路へ回す。
                # 段6de: 内在寸法の min-width / max-width は配置で幅が決まるまで分からないため、同じ経路へ回す。
                # 段6df: flex アイテムは grow / shrink で配置後の幅が変わるため、flex-basis の有無によらず同じ経路へ回す。
                if heights[0] is None and plain(wide) and fixed_limits and not (lo_kw or hi_kw) and not (
                        parent.flexc == "flex" and props.get("position") not in ("absolute", "fixed")):
                    size = wide[0]
                    if plain(limits[2]):
                        size = min(size, limits[2][0])
                    if plain(limits[1]):
                        size = max(size, limits[1][0])
                    derived = min(16384, size / ratio)
                    if heights[2] is not None:
                        derived = min(derived, heights[2])
                    heights = (None, max(heights[1] or 0, derived), heights[2])
                elif heights[0] is not None and wide is None and not width_kw:
                    size = heights[0]
                    if heights[2] is not None:
                        size = min(size, heights[2])
                    if heights[1] is not None:
                        size = max(size, heights[1])
                    limits = ((min(1638400, size * ratio), False),) + limits[1:]
                elif heights[0] is None:
                    # 上の経路に入らなかった（幅が auto・%・calc・cq、または min/max が px でない）高さ auto の箱は、
                    # 配置で決まった幅から閉じるときに高さを求める（Frame.ratio）。
                    ratio_frame = (ratio, bsizing == "border-box")
            if bsizing == "border-box":
                # 段6by: 指定寸法は padding・border を含む外寸として、内容寸法へ換算して枠に持つ。
                # 表自身の寸法（own_widths / own_heights）もこの枠から写すため、配分は内寸で行われる。
                # セル・列の width / min-width / max-width（cwid / cmin / cmax）は列幅そのもの
                # （padding を含む外寸）として従来どおり扱うため、ここでは換算しない。
                limits = tuple(border_box_width(v, edges) for v in limits)
                heights = tuple(border_box_height(v, edges) for v in heights)
            definite, low, high = heights
            if definite is not None:
                definite = max(low or 0, min(definite, high if high is not None else definite))
            sized = any(v is not None for v in heights) or ratio_frame is not None or bool(content_bounds)
            floating = clear = offset = position = z_index = flex = item = None
            if ((tag in BLOCKS and tag not in TABLE_TAGS) or is_table_disp) and table_role is None:
                # 段6bc/6bd/6be: 表の内部・html・body・行内要素の指定は無視する。非表示の要素は浮動・絶対・固定・粘着・重なり順の対象にしない。
                pos = props.get("position")
                if pos == "relative":
                    position = "relative"
                    offset = tuple(v._replace(cq=cq) if isinstance(v, Relative) else v
                                   for v in (props.get(key) for key in OFFSET_KEYS))
                    if not any(v is not None for v in offset):
                        offset = None
                elif pos in ("absolute", "fixed") and visible:
                    position = pos
                    offset = tuple(v._replace(cq=cq) if isinstance(v, Relative) else v
                                   for v in (props.get(key) for key in OFFSET_KEYS))
                elif pos == "sticky" and visible:
                    position = "sticky"
                    offset = tuple(v._replace(cq=cq) if isinstance(v, Relative) else v
                                   for v in (props.get(key) for key in OFFSET_KEYS))
                    if not any(v is not None for v in offset):
                        offset = None
                if visible and position is not None and props.get("z-index") is not None:
                    z_index = props["z-index"]
                if position not in ("absolute", "fixed") and not parent.flexc:
                    if visible and props.get("float") in ("left", "right"):
                        floating = props["float"]
                    if props.get("clear") in ("left", "right", "both"):
                        clear = props["clear"]
            # 段6bh/6bi/6bj/6bk: flex・grid・inline-grid コンテナと直接の子アイテム。
            if tag not in ("html", "body") and tag not in TABLE_TAGS and table_role is None:
                def flex_length(key):
                    v = props.get(key, (0.0, False))
                    return v._replace(cq=cq) if isinstance(v, Relative) else v

                if (tag in BLOCKS and visible and disp_val in ("flex", "block flex")) or is_inline_flex:
                    inline_flex = (is_inline_flex and not parent.flexc and position not in ("absolute", "fixed")
                                   and not floating)
                    flex = FlexBox(props.get("flex-direction", "row"), props.get("flex-wrap", "nowrap"),
                                   flex_length("row-gap"), flex_length("column-gap"),
                                   props.get("justify-content", "start"),
                                   props.get("align-items", "stretch"),
                                   props.get("align-content", "normal"), inline_flex)
                if visible and ((tag in BLOCKS and disp_val in ("grid", "block grid")) or is_inline_grid):
                    inline_box = is_inline_grid and not parent.flexc and position not in ("absolute", "fixed") and not floating
                    def grid_spec(key, auto=False):
                        # 段6cy: cq 単位を含むトラック指定は、置かれたコンテナの寸法で px にしてから解釈する。
                        spec = props.get(key, ())
                        if isinstance(spec, CqTracks):
                            text = resolve_cq_tracks(spec, cq)
                            parsed = grid_auto_tracks(text) if auto else grid_tracks(text)
                            return () if parsed is None else parsed
                        # 領域つきの行は高さだけが解決対象。領域文字列と行名はそのまま保つ。
                        if key == "grid-template-rows" and isinstance(spec, tuple) and any(
                                isinstance(t, CqTracks) for t in spec):
                            tracks = [_grid_track_item(resolve_cq_tracks(t, cq)) if isinstance(t, CqTracks) else t
                                      for t in spec]
                            if None in tracks:
                                return ()
                            return TrackList(tracks, spec.names) if isinstance(spec, TrackList) else tuple(tracks)
                        return spec

                    flex = GridBox(grid_spec("grid-template-columns"), grid_spec("grid-template-rows"),
                                   props.get("grid-template-areas", ()),
                                   flex_length("row-gap"), flex_length("column-gap"),
                                   props.get("justify-items", "stretch"), props.get("align-items", "stretch"),
                                   props.get("justify-content", "normal").replace("safe-right", "safe-end"),
                                   props.get("align-content", "normal"),
                                   props.get("grid-auto-flow", ("row", False)),
                                   grid_spec("grid-auto-columns", True), grid_spec("grid-auto-rows", True),
                                   inline_box)
                if is_inline_block and not parent.flexc and position not in ("absolute", "fixed") and not floating:
                    # 段6bo: 行内の箱。flex・grid の子、浮動、絶対・固定配置では（CSS と同じく）ブロック化して通常のブロックとして置く。
                    flex = BlockBox(True, "inline-table" if disp_val in ("inline-table", "inline table") else "inline")
                elif tag in BLOCKS and tag not in TABLE_TAGS and visible and not parent.flexc and position not in (
                        "absolute", "fixed") and not floating and disp_val in ("flow-root", "block flow-root"):
                    # 段6bp: 浮動要素を内包するブロック。
                    flex = BlockBox(False, "flow-root")
                elif tag not in TABLE_TAGS and visible and not parent.flexc and position not in (
                        "absolute", "fixed") and not floating and disp_val in ("table", "block table"):
                    # 段6bp: 収縮幅のブロック（表の部品を含むときは段6bsで表配置へ接続する）。
                    flex = BlockBox(False, "table")
                if parent.flexc == "grid" and position not in ("absolute", "fixed"):
                    item = GridItem(props.get("order", 0), props.get("align-self"), props.get("justify-self"),
                                    props.get("grid-column-start"), props.get("grid-column-end"),
                                    props.get("grid-row-start"), props.get("grid-row-end"))
                elif (tag in BLOCKS or is_table_disp) and parent.flexc and position not in ("absolute", "fixed"):
                    basis = props.get("flex-basis")
                    item = FlexItem(props.get("order", 0), props.get("flex-grow", 0.0),
                                    props.get("flex-shrink", 1.0),
                                    basis._replace(cq=cq) if isinstance(basis, Relative) else basis,
                                    props.get("align-self"), bsizing == "border-box")
            if (tag == "table" and is_inline_block and visible and not parent.flexc and not floating
                    and position not in ("absolute", "fixed")):
                # 段6bp: inline-table の表は、行内の箱に包んで置く（inline-block と同じ仕組み）。
                flex = BlockBox(True, "inline-table")
            elif (tag == "table" and flex is None and visible and not parent.flexc and not floating
                    and position not in ("absolute", "fixed") and edges and (edges[1].auto or edges[3].auto)):
                # 段6bp: 左右 margin:auto の表は、表の幅（収縮幅）に合わせて中央に寄せる。
                flex = BlockBox(False, "table")
            if tag in TABLE_TAGS or is_table_disp or is_table_struct or table_role is not None:
                # 段6dv: 自動レイアウトの表自身だけ、段6cv の枠で幅と上下限を解決する。
                table_self = tag == "table" or (is_table_disp and tag not in TABLE_TAGS)
                if (tag in CELLS or table_role == "td") and intrinsic:
                    # 段6dx・6dy: セル自身の width / min-width / max-width の内在寸法キーワード（fit-content(<長さ>) を含む）は
                    # 枠が持つ（組み立て済みの枠をそのまま使う。border_box などを含む）。
                    intrinsic.cell = True
                elif not table_self or props.get("table-layout") == "fixed":
                    intrinsic = None
                # 段6dw: 表自身の min-width / max-width の fit-content(<長さ>) も、width と同じく段6cv の枠で解決する。
                width_kw = None
            out_of_flow = position in ("absolute", "fixed")
            # 段6bv: display: table-row / 行グループの height は、中のセルへ引き継ぐ高さだけの枠にする。
            real_frame = (is_table_struct and heights[0] is not None) or (
                not is_table_struct
                and bool(edges or any(limits) or sized or floating or clear or offset
                         or out_of_flow or z_index is not None or flex or item or intrinsic))
            real_count = sum(1 for f in boxes
                             if f.edges is not EMPTY_EDGES or any(f.widths)
                             or any(v is not None for v in f.heights)
                             or f.float or f.clear or f.offset or f.flex or f.item
                             or f.position in ("absolute", "fixed") or f.z_index is not None or f.ratio or f.intrinsic or f.content_bounds)
            if (real_frame and real_count < 8) or (not is_table_struct and position in ("relative", "sticky") and not real_frame and len(boxes) < 64):
                clip = (sized or out_of_flow) and props.get("overflow") in ("hidden", "clip")
                frame_bg = background if (sized or out_of_flow or is_inline_box) else None
                if ignores_margin or is_row:
                    # 段6et: 高さ指定のあるセルも、内容の箱でなく配分後の行で一度だけ塗る。
                    frame_bg = None
                boxes += (Frame(edges or EMPTY_EDGES, limits, heights, clip, frame_bg,
                                floating, clear, offset, position, z_index, flex, item, ratio_frame, intrinsic,
                                frozenset(content_bounds) or None),)
                flexc = (False if flex is None or isinstance(flex, BlockBox)
                         else "grid" if isinstance(flex, GridBox) else "flex")
        elif edges:
            inline = edges
        if is_inline_box or tag in CELLS or is_table_cell:
            valign = va
        elif tag in BLOCKS or tag in ("html", "body") or is_grid_child or table_role is not None or is_table_disp:
            valign = None
        else:
            valign = va if va is not None else parent.valign
        return Style(color, props.get("font-size", parent.size),
                     background or parent.background,
                     parent.displayed and display != "none" and not row_collapsed, visible,
                     reduced, script, props.get("font-weight", parent.weight),
                     props.get("font-style", parent.italic), props.get("text-align", parent.align),
                     props.get("text-decoration", parent.decoration),
                     props.get("line-height", parent.leading),
                     props.get("font-family", parent.family), boxes, inline,
                     attributes.get("lang", parent.lang), indent,
                     props.get("letter-spacing", parent.letter),
                     props.get("word-spacing", parent.word),
                     props.get("text-transform", parent.transform), opacity, ink, paper, container, definite, enlarged,
                     flexc, valign, table_role, props.get("table-layout"),
                     props.get("border-collapse", parent.bcoll), props.get("border-spacing", parent.bspace),
                     props.get("width")._replace(cq=cq) if isinstance(props.get("width"), Relative) else props.get("width"),
                     props.get("caption-side", parent.cside),
                     props.get("empty-cells", parent.ecells), disp_val,
                     column_limit(props.get("min-width"), cq),
                     column_limit(props.get("max-width"), cq),
                     bsizing, background, cpaint,
                     props.get("white-space", parent.space), props.get("overflow-wrap", parent.owrap),
                     props.get("word-break", parent.wbreak),
                     # text-overflow は継承しない。overflow: hidden / clip の要素自身と、その中の行内の文字だけが使う。
                     (props.get("text-overflow") if props.get("overflow") in ("hidden", "clip") else None)
                     if display != "inline" or "text-overflow" in props else parent.tover,
                     props.get("list-style-type", parent.ltype), props.get("list-style-position", parent.lpos),
                     row_paint, parent.cell_paper and not background, obg_ink, obg_alpha, scheme)


class Disclosure:
    def __init__(self, index, opened, style, preceding_links):
        self.index = index
        self.preceding_links = preceding_links
        self.opened = opened
        self.style = style
        self.summary = None


Effects = namedtuple("Effects", "bold italic strike underline note align leading decoration family inline letter word code_background valign "
                                "nowrap wrap tover keepsp hang",
                     defaults=(None, False, None, None))


class TableEvents:
    """表前へ移す本文と表構造を分け、HTML に戻さずに解析イベントを再生する。"""

    def __init__(self, attrs, css, style, state, position):
        self.position = position
        self.attrs = attrs
        self.css = css
        self.styles = [style]
        self.states = [state]
        self.wrappers = {}
        self.before = []
        self.inside = []
        self.depth = 0
        self.parts = []
        self.destination = self.before
        self.opaque = None
        self.opaque_depth = 0

    def can_move(self):
        if self.parts and self.parts[-1] in CELLS + ("caption",):
            return False
        style = self.styles[-1]
        return style.displayed and style.visible

    def structure(self, start, tag, value):
        # 終了タグ省略は open_table_part と同じ境界で扱う。
        if start:
            # 新しい表構造より前に開いた要素は、次の表を包まない。
            self.wrappers.clear()
        if tag == "col":
            if start:
                self.css.match(tag, dict(value[0]), self.states[-1], value[2])
            return
        if start:
            stops = GROUPS if tag == "tr" else GROUPS + ("tr",) if tag in CELLS else ()
            while self.parts and self.parts[-1] not in stops:
                self.parts.pop()
        elif tag in self.parts:
            del self.parts[self.parts.index(tag):]
        else:
            return
        # 仮照合は元の行・行グループ等の非表示判定専用。実際の継承と照合は再生時に行う。
        del self.styles[len(self.parts) + 1:]
        del self.states[len(self.parts) + 1:]
        if start:
            # 再生時と同じ暗黙の行と caption を兄弟セレクターの履歴に残す。
            if tag in CELLS and (not self.parts or self.parts[-1] != "tr"):
                self.push_part("tr", {})
            self.push_part(tag, dict(value[0]), value[2])

    def push_part(self, tag, attrs, position=None):
        self.parts.append(tag)
        style = self.css.resolve(tag, attrs, self.styles[-1], self.states, push=True, position=position)
        self.styles.append(style)

    def append(self, event, tag, value=None):
        start = event == "start"
        if self.opaque:
            if tag == self.opaque:
                self.opaque_depth += 1 if start else -1
                if not self.opaque_depth:
                    self.opaque = None
        elif tag == "table":
            if not self.depth:
                if not start:
                    return True
                # 表直下の次の表は兄弟にする。移動中の要素内ならその要素ごと移す。
                if self.can_move():
                    if not self.wrappers:
                        return True
                    self.destination = self.before
                else:
                    self.destination = self.inside
            self.depth += 1 if start else -1
        elif not self.depth:
            if tag in TABLE_TAGS or tag in ("col", "colgroup"):
                self.structure(start, tag, value)
                self.destination = self.inside
            else:
                move = self.can_move() and tag not in HEAD_CONTENT
                self.destination = self.before if move else self.inside
                if start and tag in ("template", "title", "svg", "iframe", "style", "script"):
                    self.opaque = tag
                    self.opaque_depth = 1
                elif move and tag and tag not in UNSTACKED + MEDIA_VOID + ("br", "img", "hr", "input"):
                    if start:
                        self.wrappers[tag] = self.wrappers.get(tag, 0) + 1
                    elif tag in self.wrappers:
                        self.wrappers[tag] -= 1
                        if not self.wrappers[tag]:
                            del self.wrappers[tag]
        self.destination.append((event, tag, value))
        return False


class PageParser(HTMLParser):
    CDATA_CONTENT_ELEMENTS = ("script", "style", "textarea")

    def handle_startendtag(self, tag, attrs):
        if tag == "script":
            # HTML の script は /> でも終了タグまで生テキスト。
            self.handle_starttag(tag, attrs)
            self.set_cdata_mode(tag)
        else:
            super().handle_startendtag(tag, attrs)


class RootAttributes(PageParser):
    """表の並び替え前に、文書順で最初の値（空値も含む）を確定する。"""

    def __init__(self):
        super().__init__()
        self.values = {"html": {}, "body": {}}
        self.opaque = None
        self.depth = 0

    def handle_starttag(self, tag, attrs):
        if self.opaque:
            if tag == self.opaque and tag != "title":
                self.depth += 1
        elif tag in ("template", "title", "svg", "iframe"):
            self.opaque = tag
            self.depth = 1
        elif tag in self.values:
            for name, value in attrs:
                self.values[tag].setdefault(name, value)

    def handle_endtag(self, tag):
        if tag == self.opaque:
            self.depth -= 1
            if not self.depth:
                self.opaque = None


class Document(PageParser):
    def __init__(self, https=False, css=None, roots=None, width=0, zoom=100, scripting=False):
        self.roots = roots
        self.started_roots = set()
        self.https = https
        super().__init__()
        # UTF-8 は1文字最大4バイト。空の attr() の繰り返しも制限する。
        self.generated_left = MAX_BYTES // 4
        self.content_tokens_left = MAX_BYTES
        self.blocks = []
        self.css = css or Stylesheet(width, zoom, scripting)
        self.collected = Stylesheet(width, zoom, scripting) if css is None else None
        self.selector_states = [SelectorState()]
        self.head_state = self.raw_state = None
        self.before_body = True
        self.in_head = False
        self.content_tags = []
        self.targets = []
        self.pending_ids = []
        self.anchors = {}
        self.anchor_mask = 0
        self.anchor_order = []
        self.headings = []
        self.seen_ids = set()
        self.link = None
        self.link_stack = []
        self.notes = []
        self.time_text = []
        self.stack = []
        self.toggled = set()
        self.details = []
        self.detail_count = 0
        self.summaries = {}
        self.text_blocks = []
        self.sections = [object()]  # 同名の隣接要素も区別する。
        self.positions = {tag: [] for tag in TAGS + ("frameset", "noframes")}
        self.lists = []
        self.selections = []
        self.disabled_groups = []
        self.containers = [(self.blocks, 0, 0)]
        # 段6bc: clear を持つブロック要素の開始時点のブロック列と長さ（スタックの位置ごと）。
        self.clear_starts = {}
        self.inline_grids = []
        self.tables = []
        self.css_tables = []
        self.css_parts = []
        self.colgroups = []
        self.buffered_table = None
        self.before_depth = 0
        self.ignored = 0
        self.ignored_text = False
        self.current = None
        self.raw = None
        self.title_parts = []
        self.in_title = self.title_seen = self.collect_title = False
        self.templates = 0
        self.embedded = None
        self.embedded_depth = 0
        self.svg_text = None
        self.counter = self.button = self.wasm = False
        self.control = None

    def handle_starttag(self, tag, attrs):
        self.start_element(tag, attrs, self.get_starttag_text(), self.getpos())

    def start_element(self, tag, attrs, source, position=None, *, replay=False):
        # 暗黙生成と明示開始のどちらでも一度だけ積む。後続タグは表の構造にも数えない。
        if self.roots and tag in self.roots:
            if self.templates or self.embedded or self.in_title or tag in self.started_roots:
                return
            self.started_roots.add(tag)
            attrs = self.roots[tag].items()
        if self.buffered_table:
            if not self.buffered_table.append("start", tag, (attrs, source, position)):
                return
            self.flush_table(True)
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
        # 埋め込み内でも上の参照先検査と style の検査は省かない。
        if self.embedded:
            if tag == self.embedded:
                self.embedded_depth += 1
            elif tag in ("style", "script", "textarea"):
                self.raw = tag
            elif self.embedded == "svg" and tag in ("title", "desc") and not self.svg_text:
                self.svg_text = tag
                self.svg_style = self.css.resolve(tag, dict(attrs), self.stack[-1][1], self.selector_states)
                self.add_text(f"[{tag}]")
            return
        if tag == "title" and not self.templates and not self.raw:
            self.collect_title = not self.title_seen
            self.in_title = self.title_seen = True
        if not self.templates:
            # </head> 後も本文が始まるまでは同じ head の兄弟履歴を使う。
            # 省略された html・body は明示タグと同じ経路で継承と照合を行う。
            if self.before_body and tag != "html":
                if self.head_state is None:
                    if not self.stack and not self.https:
                        self.start_element("html", [], None)
                    attrs_head = dict(attrs) if tag == "head" else {}
                    _, self.head_state = self.css.match("head", attrs_head, self.selector_states[-1])
                # 明示的な head の外の template は、本文先頭でも兄弟に数える。
                if tag == "head":
                    self.in_head = True
                elif tag not in HEAD_CONTENT or (tag == "template" and not self.in_head):
                    self.before_body = False
                    if tag not in ("body", "frameset") and not self.https:
                        self.start_element("body", [], None)
            if tag in UNSTACKED and tag != "head":
                parent_state = self.head_state if self.before_body else self.selector_states[-1]
                col_props, child_state = self.css.match(tag, dict(attrs), parent_state, position)
                if tag in ("style", "script", "title"):
                    self.raw_state = child_state
                elif tag == "col" and self.tables and not self.ignored and not self.tables[-1].css and not self.https:
                    self.add_col(col_props, dict(attrs), self.css.container_sizes(child_state.context))
        if tag == "template":
            self.templates += 1
        if not self.templates:
            if tag == "script" and source == P2_SCRIPT:
                self.wasm = True
            element = (tag, dict(attrs).get("id"))
            if element == ("button", "add"):
                self.button = True
                self.control = tag
            elif element == ("span", "count"):
                self.counter = True
                self.control = tag
        # 表示対象外のラッパーも、子孫の表示判定にだけ使う。
        wrapper = not self.https and tag not in UNSTACKED
        if (tag in TAGS or wrapper) and not self.templates:
            if (tag == "table" and not replay and not self.https
                    and len(self.tables) + self.before_depth < MAX_TABLE_DEPTH):
                # 元の表が非表示なら移動で本文を復活させない。仮照合は兄弟履歴を進めない。
                state = self.selector_states[-1]
                probe = SelectorState(state.children, state.descendants)
                probe.variables = state.variables
                probe.baseline, probe.visible = state.baseline, state.visible
                probe.adjacent, probe.siblings = state.adjacent, state.siblings
                # 仮照合は集計に含めず、再生時も本照合の位置を進めない。
                if state.seen is not None:
                    probe.node = state.node
                    probe.seen = Counter(table=state.seen["table"])
                parent = self.stack[-1][1] if self.stack else DEFAULT_STYLE
                states = [probe]
                visibility = self.css.resolve(tag, dict(attrs), parent, states, push=True, position=position)
                closed_details = (self.stack and self.stack[-1][0] == "details"
                                  and not self.details[-1].opened)
                if visibility.displayed and visibility.visible and not closed_details:
                    self.buffered_table = TableEvents(attrs, self.css, visibility, states[-1], position)
                    return
            if tag in TABLE_TAGS and not self.open_table_part(tag):
                return
            if tag == "colgroup" and self.ignored:
                return
            if tag == "colgroup" and not self.ignored and self.tables and not self.tables[-1].css \
                    and not self.https:
                # 終了タグを省略した直前の colgroup は、中の未閉鎖の要素ごと、次の colgroup の開始で閉じる。
                for index in range(len(self.stack) - 1, -1, -1):
                    name = self.stack[index][0]
                    if name == "colgroup":
                        while len(self.stack) > index:
                            self.pop_element()
                        break
                    if name in ("table", "caption") + CELLS:
                        break
            if tag in BLOCKS:
                while self.positions["rt"] or self.positions["rp"]:
                    self.pop_element()
            if tag in ("option", "optgroup"):
                self.close_element("option", ("select", "datalist"))
                if tag == "optgroup":
                    self.close_element("optgroup", ("select", "datalist"))
            elif tag == "li":
                self.close_element("li", LISTS)
            elif tag in ("rt", "rp"):
                self.close_element(max(("rt", "rp"), key=self.last), ("ruby",))
            elif tag in ITEMS:
                # 直前の項目だけを閉じ、外側の dl や表のセルを越えない。
                previous = max(ITEMS, key=self.last)
                self.close_element(previous)
            elif tag == "img" and not (alt := dict(attrs).get("alt")):
                self.css.match(tag, dict(attrs), self.selector_states[-1], position)
                return
            parent = self.stack[-1][1] if self.stack else DEFAULT_STYLE
            if self.stack and self.stack[-1][0] == "frameset" and tag not in ("frameset", "noframes"):
                parent = parent._replace(displayed=False)
            attributes = dict(attrs)
            # 閉じた本文も解析し、入れ子の番号・参照先検査・CSS収集を保つ。
            summary = None
            if self.stack and self.stack[-1][0] == "details":
                detail = self.details[-1]
                if tag == "summary" and detail.summary is None:
                    summary = detail
                elif not detail.opened:
                    parent = parent._replace(displayed=False)
            style = self.css.resolve(tag, attributes, parent, self.selector_states, push=True, position=position)
            if tag == "details":
                index = self.detail_count
                self.detail_count += 1
                opened = ("open" in attributes) ^ (index in self.toggled)
                detail = Disclosure(index, opened, style, len(self.targets))
                self.details.append(detail)
                if style.displayed and style.visible:
                    # 直下に summary が見つからなかった場合だけ先頭に配置する。
                    self.add_block(detail)
            elif summary is not None:
                summary.summary = style
                summary.preceding_links = len(self.targets)
                if style.displayed and style.visible:
                    self.summaries[len(self.stack)] = summary
            if tag in ("html", "body"):
                # 文字の継承と表示判定を保ち、ルート自身の背景や枠は描かない。
                style = style._replace(background=parent.background, paper=parent.paper, inline=parent.inline)
            elif tag in ("frameset", "noframes"):
                style = parent._replace(displayed=style.displayed, visible=style.visible)
            if style.displayed and (identifier := attributes.get("id")):
                if identifier not in self.seen_ids:
                    self.seen_ids.add(identifier)
                    self.pending_ids.append((len(self.stack), identifier))
            if tag in TAGS:
                self.content_tags.append(tag)
            if tag == "a":
                self.link_stack.append(self.link)
                href = attributes.get("href") if style.displayed else None
                self.link = len(self.targets) if href else None
                if href:
                    self.targets.append(href)
            pre = tag in ("pre", "textarea") or bool(self.stack and self.stack[-1][2])
            self.positions.setdefault(tag, []).append(len(self.stack))
            self.stack.append((tag, style, pre))
            if tag in ("abbr", "acronym", "time"):
                key = "datetime" if tag == "time" else "title"
                value = " ".join((attributes.get(key) or "").split())
                self.notes.append((value, len(self.time_text)))
            if tag in ("br", "img"):
                if (self.css_tables and len(self.containers) == self.css_tables[-1].container_depth
                        and len(self.stack) - 1 == self.css_tables[-1].parent_depth):
                    self.close_css_tables_at(len(self.stack) - 1)
                self.add_text(None if tag == "br" else alt)
                self.pop_element()
                return
            is_inline_grid = (style.displayed and style.boxes
                              and isinstance(style.boxes[-1].flex, (GridBox, FlexBox, BlockBox))
                              and style.boxes[-1].flex.inline
                              and len(style.boxes) > len(parent.boxes))
            in_colgroup = (self.css_parts and self.css_parts[-1][1] == "colgroup"
                           and self.css_parts[-1][0] == len(self.stack) - 2)
            role = style.table_role if ((style.displayed or (in_colgroup and style.table_role == "col"))
                                        and not is_inline_grid) else None
            css_active = False
            if role is None:
                if self.css_tables and len(self.containers) == self.css_tables[-1].container_depth:
                    if len(self.stack) - 1 == self.css_tables[-1].parent_depth:
                        self.close_css_tables_at(len(self.stack) - 1)
                    elif style.displayed and self.css_parts and self.css_parts[-1][1] in ("tr",) + GROUPS:
                        ct = self.css_tables[-1]
                        table = ct.table
                        if table.current_row is None:
                            table.current_row = []
                            table.rows.append((table.group, table.group_id, table.current_row))
                            ct.implicit_row = True
                        cell = Cell(False, 1, 1, style.visible, None)
                        cell.min_width, cell.max_width = style.cmin, style.cmax
                        cell.hide_empty = style.ecells == "hide"
                        # 段6bw: 表の外側の祖先の枠は、通常のセルと同じく数えない。
                        cell.fixed_height = fixed_height(style.boxes[ct.base_boxes_len:])
                        self.row_border_sides(cell)
                        table.current_row.append(cell)
                        self.enter_container(cell.blocks)
                        self.css_parts.append((len(self.stack) - 1, "anon_td", ct, True))
                        self.current = None
            else:
                ct = self.ensure_css_table(parent, len(self.stack) - 1)
                if ct is not None:
                    css_active = True
                    self.current = None
                    table = ct.table
                    if role in GROUPS:
                        table.current_row = None
                        ct.implicit_row = False
                        table.group_id += 1
                        table.group = role
                        # 段6bv: 行グループ・行の height は、中のセルの枠として引き継ぐ（表の部品の枠は余白・罫線を持たない）。
                        drop = ct.base_boxes_len if len(self.stack) - 1 == ct.parent_depth else 0
                        trimmed = style._replace(boxes=style.boxes[drop:], container=0)
                        self.stack[-1] = (tag, trimmed, pre)
                        style = trimmed
                        self.css_parts.append((len(self.stack) - 1, role, ct, False))
                    elif role == "tr":
                        table.current_row = []
                        if style.displayed:
                            # 段6bu: visibility: collapse の行・行グループの中の行は、表の行に加えない。
                            table.rows.append((table.group, table.group_id, table.current_row))
                        ct.implicit_row = False
                        drop = ct.base_boxes_len if len(self.stack) - 1 == ct.parent_depth else 0
                        trimmed = style._replace(boxes=style.boxes[drop:], container=0)
                        self.stack[-1] = (tag, trimmed, pre)
                        style = trimmed
                        self.css_parts.append((len(self.stack) - 1, "tr", ct, False))
                    elif role == "td":
                        if table.current_row is None:
                            table.current_row = []
                            if style.displayed:
                                table.rows.append((table.group, table.group_id, table.current_row))
                            ct.implicit_row = True
                        style = cell_style(style, table.fixed)
                        cell = Cell(False, 1, 1, style.visible, style.valign)
                        cell_intrinsic(style, cell, table.collapse)
                        cell.width = style.cwid
                        cell.min_width, cell.max_width = style.cmin, style.cmax
                        cell.hide_empty = style.ecells == "hide"
                        table.current_row.append(cell)
                        drop = ct.base_boxes_len if len(self.stack) - 1 == ct.parent_depth else 0
                        trimmed = style._replace(valign=None, boxes=style.boxes[drop:],
                                                 container=max(0, style.container - drop))
                        cell.own_bg, cell.own_sides = style.obg, own_sides(trimmed)
                        cell.hidden = hidden_sides(trimmed)
                        cell.fixed_height = fixed_height(trimmed.boxes)
                        cell.attr_height = frame_height(trimmed.boxes) or None
                        self.stack[-1] = (tag, trimmed, pre)
                        self.row_border_sides(cell)
                        style = trimmed
                        self.enter_container(cell.blocks)
                        self.css_parts.append((len(self.stack) - 1, "td", ct, True))
                    elif role == "col":
                        # 段6bt: display:table-column は列の幅指定。内容は表示しない。
                        trimmed = style._replace(displayed=False, boxes=(), container=0)
                        self.stack[-1] = (tag, trimmed, pre)
                        style = trimmed
                        grouped = bool(self.colgroups and self.colgroups[-1][0] is table)
                        if grouped:
                            self.colgroups[-1][3] = True
                        # 段6bu: visibility: collapse の列は詰める（親が collapse の表なら hidden 相当のまま）。
                        # 列グループの collapse は、子の列が visible でも優先する（HTML の <col> と同じ）。
                        collapsed = (grouped and self.colgroups[-1][4]) or (
                            style.visible is COLLAPSE and parent.visible is not COLLAPSE)
                        add_columns(table, style.cwid, 1, collapsed, (style.cmin, style.cmax, merge_paint(
                            style.cpaint, group_background(self.colgroups[-1][5][2]) if grouped else None)))
                        self.css_parts.append((len(self.stack) - 1, "col", ct, False))
                    elif role == "colgroup":
                        # 内容は表示しない。子の table-column だけは列の指定として拾う（下の role の判定）。
                        trimmed = style._replace(displayed=False, boxes=(), container=0)
                        self.stack[-1] = (tag, trimmed, pre)
                        style = trimmed
                        self.colgroups.append([table, 1, style.cwid, False,
                                               style.visible is COLLAPSE and parent.visible is not COLLAPSE,
                                               (style.cmin, style.cmax, style.cpaint), len(table.cols)])
                        self.css_parts.append((len(self.stack) - 1, "colgroup", ct, False))
                    elif role == "caption":
                        table.current_row = None
                        ct.implicit_row = False
                        drop = ct.base_boxes_len if len(self.stack) - 1 == ct.parent_depth else 0
                        trimmed = style._replace(boxes=style.boxes[drop:],
                                                 container=max(0, style.container - drop))
                        self.stack[-1] = (tag, trimmed, pre)
                        style = trimmed
                        self.enter_container(table.caption)
                        table.caption_bottom = style.cside == "bottom"
                        self.css_parts.append((len(self.stack) - 1, "caption", ct, True))
                elif role in ("col", "colgroup"):
                    # 表の入れ子の上限で構造を作れないときも、列要素の内容は表示しない。
                    style = style._replace(displayed=False, boxes=(), container=0)
                    self.stack[-1] = (tag, style, pre)
            if is_inline_grid:
                saved_current = self.current
                self.current = None
                ig_blocks = []
                self.enter_container(ig_blocks)
                ig_ids = [identifier for _, identifier in self.pending_ids]
                if ig_ids:
                    self.pending_ids = []
                ig_valign = style.valign
                ig_is_table = (tag == "table" or (isinstance(style.boxes[-1].flex, BlockBox)
                                                  and style.boxes[-1].flex.kind == "inline-table"))
                inner_style = style._replace(valign=None)
                self.stack[-1] = (tag, inner_style, pre)
                self.inline_grids.append((len(self.stack) - 1, style.boxes[-1], len(style.boxes) - 1,
                                          ig_blocks, saved_current, inner_style, ig_ids, ig_valign, ig_is_table))
            css_struct = css_active and role in GROUPS + ("tr", "col", "colgroup")
            if tag in BLOCKS and style.displayed:
                if not is_inline_grid:
                    self.current = None
                if tag not in TABLE_PARTS and not css_struct:
                    self.text_blocks.append(tag)
                if tag in SECTIONS:
                    self.sections.append(object())
                # 本文のないブロックでも高さと背景を確保する。
                if (tag not in TABLE_TAGS and not css_struct and tag != "hr" and len(style.boxes) > style.container
                        and (any(v is not None for v in style.boxes[-1].heights) or style.boxes[-1].ratio
                             or (style.boxes[-1].position in ("absolute", "fixed")
                                 and style.boxes[-1].offset[0] is not None
                                 and style.boxes[-1].offset[2] is not None))):
                    self.add_block(BoxStart(style))
                elif (tag not in TABLE_TAGS and not css_struct and tag != "hr" and len(style.boxes) > style.container
                        and style.boxes[-1].clear and not style.boxes[-1].float):
                    # 段6bc: 本文のない要素の clear は閉じるときに印を置く（pop_element）。
                    blocks = self.containers[-1][0]
                    self.clear_starts[len(self.stack) - 1] = blocks, len(blocks)
            elif css_active and role == "td" and len(style.boxes) > style.container and any(
                    v is not None for v in style.boxes[-1].heights):
                self.add_block(BoxStart(style))
            elif style.displayed and parent.flexc == "grid" and tag not in TABLE_TAGS and not is_inline_grid:
                # grid / inline-grid の直接の子（span 等の非ブロック要素）も独立アイテムとして切る。
                self.current = None
                if len(style.boxes) > style.container and any(v is not None for v in style.boxes[-1].heights):
                    self.add_block(BoxStart(style))
            if summary is not None and summary.summary.displayed and summary.summary.visible:
                self.add_text("")  # 空の summary にも印を置く
            if tag == "hr":
                if style.displayed and not self.positions["rp"]:
                    self.add_block(Rule(style, self.pending_ids if style.visible else ()))
                    if style.visible:
                        self.pending_ids = []
                self.pop_element()
                return
            if tag in MEDIA:
                values = dict(reversed(attrs))
                names = ("alt", "aria-label", "title", "label") if tag == "track" else ("alt", "aria-label", "title")
                fields = [f"{name}={value}" for name in names if (value := (values.get(name) or "").strip())]
                self.add_text("[" + " ".join([tag] + fields) + "]")
                if tag in MEDIA_VOID:
                    self.pop_element()
                elif tag in ("iframe", "svg"):
                    self.embedded = tag
                    self.embedded_depth = 1
                return
            if tag in FORM_INLINE:
                self.show_form_part(tag, dict(reversed(attrs)))
                if tag == "input":
                    self.pop_element()
                    return
            elif tag == "q":
                self.add_text("「")
            elif tag == "rt":
                self.add_text("（")
            elif tag in ("meter", "progress"):
                self.add_text(gauge_label(tag, dict(attrs)))
            if tag in LISTS:
                self.lists.append(ListState(tag == "ol", list_int(dict(attrs).get("start")) if tag == "ol" else None,
                                            tag == "ol" and "reversed" in dict(attrs),
                                            type_attribute(tag == "ol", dict(attrs).get("type")) if tag != "menu" else None))
            elif tag == "li" and self.lists:
                self.list_item(style, list_int(dict(attrs).get("value")), dict(attrs).get("type"))
            elif tag == "table":
                table = Table(style)
                set_own_size(table, style)
                # 表全体の枠は外側で配置済み。セル内では数え直す。
                self.stack[-1] = (tag, style._replace(boxes=()), pre)
                if style.displayed:
                    self.add_block(table)
                self.tables.append(table)
            elif tag == "colgroup" and self.tables and not self.ignored and not self.tables[-1].css and not self.https:
                # 段6bt: 子の <col> が無ければ、colgroup 自身の span 列と幅が列の指定になる。
                spec = style.cwid if style.cwid is not None else legacy_width(attributes.get("width"))
                parent_visible = self.stack[-2][1].visible if len(self.stack) > 1 else True
                self.colgroups.append([self.tables[-1], colspan(attributes.get("span")), spec, False,
                                       style.visible is COLLAPSE and parent_visible is not COLLAPSE,
                                       (style.cmin, style.cmax, style.cpaint), len(self.tables[-1].cols)])
            elif tag == "caption":
                self.enter_container(self.tables[-1].caption)
                self.tables[-1].caption_bottom = style.cside == "bottom"
            elif tag in GROUPS and style.displayed:
                self.tables[-1].group_id += 1
                self.tables[-1].group = tag
            elif tag == "tr":
                table = self.tables[-1]
                table.current_row = []
                table.row_height = legacy_height(dict(attrs).get("height"))
                if style.displayed:
                    table.rows.append((table.group, table.group_id, table.current_row))
            elif tag in CELLS:
                values = dict(attrs)
                style = cell_style(style, self.tables[-1].fixed)
                cell = Cell(tag == "th", colspan(values.get("colspan")),
                            colspan(values.get("rowspan")), style.visible, style.valign)
                self.stack[-1] = (tag, style._replace(valign=None), pre)
                cell_intrinsic(style, cell, self.tables[-1].collapse)
                cell.width = style.cwid if style.cwid is not None else legacy_width(values.get("width"))
                cell.min_width, cell.max_width = style.cmin, style.cmax
                cell.hide_empty = style.ecells == "hide"
                cell.own_bg, cell.own_sides = style.obg, own_sides(style)
                cell.hidden = hidden_sides(style)
                self.row_border_sides(cell)
                cell.fixed_height = fixed_height(style.boxes)
                # 段6bw: 最低限の高さ。CSS の height（空のセルでも行を伸ばす）があればそれを使い、なければ height 属性（td・th と、その行の tr）。
                wanted = frame_height(style.boxes)
                if not cell.fixed_height:
                    wanted = max(legacy_height(values.get("height")) or 0, self.tables[-1].row_height or 0)
                if wanted:
                    cell.attr_height = wanted
                    cell.fixed_height = True
                if style.displayed:
                    self.tables[-1].current_row.append(cell)
                self.enter_container(cell.blocks)
            if self.selector_states[-1].generated:
                self.generate("before")
        # wbr は全セル境界で折り返せるため、文字も強制改行も追加しない。
        elif tag == "br":
            self.add_text(None)
        elif tag in ("style", "script"):
            self.raw = tag

    def show_form_part(self, tag, attrs):
        if tag == "label":
            if attrs.get("for"):
                self.add_text(f"[for={attrs['for']}]")
        elif tag == "optgroup":
            self.disabled_groups.append("disabled" in attrs)
            self.add_text("[" + (attrs.get("label") or tag) + "]")
        elif tag == "option":
            in_select = self.last("select") > self.last("datalist")
            if in_select and not self.positions["rp"] and self.stack[-1][1].displayed:
                self.add_text("[ ]")
                group = self.last("optgroup") > self.last("select")
                disabled = "disabled" in attrs or (group and self.disabled_groups[-1])
                self.selections[-1].mark(self.current, attrs, disabled)
            else:
                self.add_text("[候補]")
            for key in ("label", "value"):
                if attrs.get(key):
                    self.add_text(f"[{key}={attrs[key]}]")
        else:
            if tag == "select":
                self.selections.append(Selection(attrs))
            if label := form_label(tag, attrs):
                self.add_text(label)

    def flush_table(self, closed):
        table = self.buffered_table
        self.buffered_table = None
        level = len(self.stack)
        # 移動した要素内の表も再生の深さに数える。
        self.before_depth += 1
        self.replay_events(table.before, level)
        self.before_depth -= 1
        while len(self.stack) > level:
            self.pop_element()
        self.start_element("table", table.attrs, None, table.position, replay=True)
        self.replay_events(table.inside)
        if closed:
            self.handle_endtag("table")

    def replay_events(self, events, min_level=0):
        for event, tag, value in events:
            if event == "start":
                self.start_element(tag, *value)
            elif event == "end":
                self.handle_endtag(tag, min_level)
            else:
                self.text_data(*value)

    def handle_endtag(self, tag, min_level=0):
        if self.buffered_table:
            if self.buffered_table.append("end", tag):
                self.flush_table(True)
            return
        if self.embedded:
            if tag == self.raw:
                self.raw = None
            if tag == self.svg_text:
                self.svg_text = None
            if tag == self.embedded:
                self.embedded_depth -= 1
                if not self.embedded_depth:
                    self.embedded = self.svg_text = None
                    self.pop_element()
            return
        if tag == "head" and not self.templates:
            self.in_head = False
        if tag == "title":
            self.in_title = False
        if tag == "template" and self.templates:
            self.templates -= 1
        if tag == self.control:
            self.control = None
        if tag in TABLE_TAGS and self.ignored and not self.templates:
            if tag == "table":
                self.ignored -= 1
        elif tag in self.positions and not self.templates:
            # 表前へ移した終了タグは、再生中に開いた要素だけを閉じる。
            if self.last(tag) >= min_level:
                self.close_element(tag)
        elif tag == self.raw:
            self.raw = None

    def add_col(self, props, attributes, cq=None):
        # 段6bt: <col>（span 列）。CSS の width を優先し、なければ width 属性（px・%）。非表示の列は幅を数えない。
        if not self.stack[-1][1].displayed:
            return
        if self.colgroups and self.colgroups[-1][0] is self.tables[-1]:
            # 子の <col> がある colgroup は、子がすべて非表示でも自身の width・span を使わない。
            self.colgroups[-1][3] = True
        if props.get("display", "none" if "hidden" in attributes else None) == "none":
            return
        spec = props.get("width")
        if isinstance(spec, IntrinsicWidth):
            spec = None   # 段6cu: <col> は様式の組み立てを通らないので、ここで auto に戻す。
        elif isinstance(spec, Relative):
            spec = spec._replace(cq=cq)   # 段6cw: cq 単位は <col> の置かれたコンテナの寸法で解決する（様式の組み立てを通らないため）。
        if spec is None:
            spec = legacy_width(attributes.get("width"))
        count = colspan(attributes.get("span"))
        # 段6bu: visibility: collapse の列は詰める。colgroup の collapse は子の col も詰める（col 自身が collapse でも同じ）。
        grouped = bool(self.colgroups and self.colgroups[-1][0] is self.tables[-1])
        collapsed = (grouped and self.colgroups[-1][4]) or (
            props.get("visibility") is COLLAPSE and self.stack[-1][1].visible is not COLLAPSE)
        parent_style = self.stack[-1][1]
        shown = props.get("visibility", parent_style.visible)
        opacity = parent_style.opacity * props.get("opacity", 1)
        scheme = computed_scheme(props, parent_style)
        col_ink = resolve_color(props.get("color", parent_style.ink), parent_style.ink, scheme)
        if col_ink is None:
            col_ink = parent_style.ink
        ink_rgb, ink_alpha = color_parts(col_ink)
        ink = composite(ink_rgb, parent_style.paper, parent_style.background, opacity * ink_alpha)
        raw_bg = resolve_color(props.get("background-color"), col_ink, scheme) if shown else None
        if isinstance(raw_bg, tuple) and raw_bg[1] == 0:
            raw_bg = None
        if raw_bg:
            bg_rgb, bg_alpha = color_parts(raw_bg)
            background = composite(bg_rgb, parent_style.paper, parent_style.background, opacity * bg_alpha)
        else:
            background = None
        paint = paint_spec(background, box_edges(props, ink, parent_style, opacity, cq, keep_hidden=True, current_ink=col_ink) if shown else None)
        if grouped:
            paint = merge_paint(paint, group_background(self.colgroups[-1][5][2]))
        add_columns(self.tables[-1], spec, count, collapsed, (column_limit(props.get("min-width"), cq), column_limit(props.get("max-width"), cq), paint))

    def ensure_css_table(self, parent, stack_depth):
        cur_depth = len(self.containers)
        if self.css_tables and self.css_tables[-1].container_depth == cur_depth:
            return self.css_tables[-1]
        if len(self.tables) >= MAX_TABLE_DEPTH:
            return None
        table = Table(parent, css=True)
        # 段6bx: 表自身の寸法は、行グループ等を挟んでも display: table / inline-table の要素から写す。
        # 表の部品でない要素を挟んだ匿名表には、外側の表の寸法を及ぼさない。
        table.implicit = True
        for _, ancestor, _ in reversed(self.stack[:-1]):
            if ancestor.disp in ("table", "block table", "inline-table", "inline table"):
                set_own_size(table, ancestor)
                table.implicit = False
                break
            if ancestor.table_role is None or ancestor.table_role in ("td", "caption"):
                # 段6cj: キャプションも外側の表との境界（キャプションの罫線は暗黙の表の枠ではない）。
                # 段6ch: セル（table-cell）は外側の表との境界。その内側の表に外側の表の寸法・枠は及ばない。
                break
        self.add_block(table)
        self.tables.append(table)
        ct = CssTable(stack_depth, cur_depth, table, len(parent.boxes))
        self.css_tables.append(ct)
        return ct

    def close_css_tables_at(self, depth):
        while self.css_tables and self.css_tables[-1].parent_depth >= depth:
            self.css_tables.pop()
            self.tables.pop()

    def open_table_part(self, tag):
        # 表の開始タグ。省略された終了タグは表の内側だけ閉じ、表の外の要素には触れない。
        if self.ignored:
            # 入れ子の上限を超えた表は構造を作らず、行を改行、セルを空白で区切る。
            if tag == "table":
                self.ignored += 1
            elif tag == "tr" and self.ignored_text:
                self.ignored_text = False
                self.add_text(None)
            elif tag in CELLS:
                self.add_text(" ")
            return False
        if tag == "table":
            if len(self.tables) >= MAX_TABLE_DEPTH:
                self.ignored = 1
                return False
            return True
        if not self.tables or self.tables[-1].css:
            return False
        if tag == "tr":
            stops = TABLE_PARTS[:-1]
        elif tag in CELLS:
            stops = TABLE_PARTS
        else:
            stops = ("table",)
        while self.stack[-1][0] not in stops:
            self.pop_element()
        if tag in CELLS and self.stack[-1][0] != "tr":
            self.start_element("tr", [], None)
        return True

    def close(self):
        super().close()
        while self.buffered_table:
            self.flush_table(False)
        # 文末まで閉じられなかった引用・ルビ・選択欄・注記・inline-grid・CSS表部品も、内側から順に閉じる。
        while (self.positions["q"] or self.positions["rt"] or self.selections
               or self.notes or self.inline_grids or self.css_parts):
            self.pop_element()
        if any(state.generated for state in self.selector_states):
            while self.stack:
                self.pop_element()
        self.close_css_tables_at(0)
        # 段6cc: 終了タグのない逆順のリストも、文書の末尾で番号を確定する。
        for state in reversed(self.lists):
            state.finish()

    def same_time(self, start, value):
        # 長さが一致する場合だけ比較し、深い入れ子で本文を何度も走査しない。
        text = self.time_text
        end = len(text)
        if end > start and text[-1] == " ":
            end -= 1
        if start < end and text[start] == " ":
            start += 1
        return end - start == len(value) and value == "".join(text[start:end])

    def generate(self, pseudo):
        state = self.selector_states[-1]
        parent = self.stack[-1][1]
        if (not state.generated or not parent.displayed or not parent.visible
                or not self.generated_left or parent.table_role in ("thead", "tbody", "tfoot", "tr")):
            return
        matched, attrs = state.generated
        bits = matched & self.css.pseudos[pseudo]
        if bits & self.css.queried:
            # 疑似要素は対象要素自身も含む祖先のコンテナで判定する。
            bits &= ~self.css.blocked(state.context, bits & self.css.queried)
        if not bits:
            return
        props, _ = self.css.compute(bits, {}, state, SelectorState())
        if not props.get("content") or props.get("display") == "none" or not props.get("visibility", True):
            return
        remaining = min(MAX_VAR_LENGTH, self.generated_left)
        parts = []
        for literal, name in props["content"]:
            if not self.content_tokens_left:
                break
            self.content_tokens_left -= 1
            value = literal if name is None else attrs.get(name) or ""
            parts.append(value[:remaining])
            remaining -= len(parts[-1])
            if not remaining:
                break
        text = "".join(parts)
        block = props.get("display") == "block"
        # 段6bc: content:"" の display:block 生成文字の clear（clearfix）は文字なしで効かせる。
        clearing = block and props.get("clear") in ("left", "right", "both")
        if not text and not clearing:
            return
        self.generated_left -= len(text)
        style = self.css.style("div" if block else "span", {}, parent, props,
                               self.css.container_sizes(state.context))
        if not text:
            if len(style.boxes) > style.container and style.boxes[-1].clear:
                self.current = None
                self.add_block(BoxStart(style))
                self.current = None
            return
        if block:
            self.current = None
        self.add_text(text, generated=style)
        if block:
            self.current = None

    def pop_element(self):
        if self.selector_states[-1].generated:
            self.generate("after")
        if self.stack[-1][0] == "q":
            self.add_text("」")
        elif self.stack[-1][0] == "rt":
            self.add_text("）")
        tag, style, _ = self.stack[-1]
        if tag in ("abbr", "acronym", "time"):
            value, start = self.notes.pop()
            if value and style.displayed and style.visible:
                if tag != "time" or not self.same_time(start, value):
                    self.add_text(f"（{value}）", note=True)
        if self.clear_starts and (start := self.clear_starts.pop(len(self.stack) - 1, None)) is not None:
            # 段6bc: 子ブロックを持たなかった clear 要素だけ、後続の配置に効く印を置く。
            # stack・positions・sections が開始時と同じ状態のうちに置く。
            blocks, count = start
            if blocks is self.containers[-1][0] and all(self.empty_block(entry[4]) for entry in blocks[count:]):
                self.current = None
                self.add_block(BoxStart(style))
                self.current = None
        closed, style, _ = self.stack.pop()
        self.selector_states.pop()
        if self.css_tables:
            self.close_css_tables_at(len(self.stack) + 1)
        # 表示文字を持たずに閉じた要素の id だけを失効させる。
        if self.pending_ids and self.pending_ids[-1][0] == len(self.stack):
            _, identifier = self.pending_ids.pop()
            self.seen_ids.discard(identifier)
        if closed in TAGS:
            self.content_tags.pop()
        self.positions[closed].pop()
        if closed == "details":
            self.details.pop()
        elif closed == "summary":
            self.summaries.pop(len(self.stack), None)
        if closed == "a":
            self.link = self.link_stack.pop()
        ig_done = None
        if self.inline_grids and self.inline_grids[-1][0] == len(self.stack):
            ig_done = self.inline_grids.pop()
            self.containers.pop()
            self.current = ig_done[4]
        css_part = None
        if self.css_parts and self.css_parts[-1][0] == len(self.stack):
            css_part = self.css_parts.pop()
        css_struct = css_part is not None and css_part[1] in GROUPS + ("tr", "col", "colgroup")
        if closed in BLOCKS and style.displayed:
            if closed not in TABLE_PARTS and not css_struct:
                self.text_blocks.pop()
            if closed in SECTIONS:
                self.sections.pop()
            if ig_done is None:
                self.current = None
        elif (ig_done is None and style.displayed and self.stack
              and self.stack[-1][1].flexc == "grid" and closed not in TABLE_TAGS):
            self.current = None
        if css_part is not None:
            _, role, ct, pushed_container = css_part
            if pushed_container:
                self.containers.pop()
                self.current = None
            elif role == "tr":
                ct.table.current_row = None
                self.current = None
            elif role in GROUPS:
                ct.table.group_id += 1
                ct.table.group = None
                ct.table.current_row = None
                self.current = None
            elif role == "colgroup" and self.colgroups:
                table, count, spec, has_cols, collapsed, limits, start = self.colgroups.pop()
                if not has_cols:
                    add_columns(table, spec, count, collapsed, (limits[0], limits[1], group_background(limits[2])))
                frame_group(table, start, limits[2])
        if closed == "select":
            selection = self.selections.pop()
            if selection.choice:
                selection.select(*selection.choice)
        elif closed == "optgroup":
            self.disabled_groups.pop()
        elif closed in LISTS:
            self.lists.pop().finish()
        elif closed in CELLS or closed == "caption":
            self.containers.pop()
        elif closed == "colgroup" and self.colgroups:
            table, count, spec, has_cols, collapsed, limits, start = self.colgroups.pop()
            if not has_cols and style.displayed:
                add_columns(table, spec, count, collapsed, (limits[0], limits[1], group_background(limits[2])))
            frame_group(table, start, limits[2])
        elif closed in GROUPS and style.displayed:
            self.tables[-1].group_id += 1
            self.tables[-1].group = None
        elif closed == "table":
            self.tables.pop()
        if ig_done is not None:
            _, ig_frame, ig_index, ig_blocks, _, ig_style, ig_ids, ig_valign, ig_is_table = ig_done
            sized_box = (isinstance(ig_frame.flex, BlockBox) and ig_frame.edges is not EMPTY_EDGES
                         or any(v is not None for v in ig_frame.widths[:1] + ig_frame.heights[:1]) or ig_frame.ratio)
            if (ig_blocks or (isinstance(ig_frame.flex, BlockBox) and sized_box)) and ig_style.displayed:
                if ig_ids:
                    self.pending_ids.extend((len(self.stack), i) for i in ig_ids)
                self.add_text(InlineGrid(ig_frame, ig_index, ig_blocks, ig_style, ig_valign, ig_is_table))
            elif ig_ids:
                for i in ig_ids:
                    self.seen_ids.discard(i)

    def last(self, tag):
        # 深い入れ子で対応のない終了タグが続いても、毎回スタックを走査しない。
        positions = self.positions[tag]
        return positions[-1] if positions else -1

    def close_element(self, tag, stops=()):
        index = self.last(tag)
        if index < 0:
            return
        if tag in TABLE_TAGS:
            if tag != "table":
                stops += ("table",)
        else:
            stops += ("table", "caption") + CELLS
            if tag in ITEMS:
                stops += ("dl",)
            elif tag == "summary":
                stops += ("details",)
            elif tag == "figcaption":
                stops += ("figure",)
        if any(self.last(name) > index for name in stops):
            return
        while len(self.stack) > index:
            self.pop_element()

    def handle_data(self, data):
        self.text_data(data, self.cdata_elem)

    def text_data(self, data, cdata):
        if self.buffered_table:
            self.buffered_table.append("data", None, (data, cdata))
            return
        if (self.before_body and not self.https and not self.in_title and not self.raw
                and not self.templates and data.strip(" \t\n\r\f")):
            self.start_element("body", [], None)
        state = self.selector_states[-1]
        if (self.in_title or self.raw) and self.raw_state and not self.embedded:
            state = self.raw_state
        if data and state.node is not None and state.seen is None:
            state.node.text = True
        if self.in_title and not self.raw and not self.embedded and not self.templates:
            if self.collect_title:
                self.title_parts.append(data)
            return
        if self.raw == "style":
            if self.https:
                check_resource(data, css=True)
            if self.embedded:
                return
            if self.collected and not self.templates:
                self.collected.add(data)
        elif self.embedded:
            if self.svg_text and not self.raw:
                self.add_text(data)
        elif self.raw is None and not self.templates:
            if self.last("frameset") > self.last("noframes"):
                return
            if not self.content_tags:
                if self.https or self.before_body:
                    return
                if self.current is None and data.isspace():
                    return
            # 裸テキストも同じ文字列に流し込み、インライン要素との間の空白を保つ。
            if cdata == "textarea":
                data = unescape(data)
            if self.ignored and not data.isspace():
                self.ignored_text = True
            if self.css_tables and len(self.containers) == self.css_tables[-1].container_depth:
                if not data.strip(" \t\n\r\f"):
                    return
                if len(self.stack) == self.css_tables[-1].parent_depth:
                    self.close_css_tables_at(len(self.stack))
                else:
                    cur_style = self.stack[-1][1] if self.stack else DEFAULT_STYLE
                    if not cur_style.displayed:
                        return
                    ct = self.css_tables[-1]
                    table = ct.table
                    if table.current_row is None:
                        table.current_row = []
                        table.rows.append((table.group, table.group_id, table.current_row))
                        ct.implicit_row = True
                    cell = Cell(False, 1, 1, cur_style.visible, None)
                    cell.hide_empty = cur_style.ecells == "hide"
                    self.row_border_sides(cell, False)
                    table.current_row.append(cell)
                    self.enter_container(cell.blocks)
                    self.current = None
                    self.add_text(data)
                    self.containers.pop()
                    self.current = None
                    return
            self.add_text(data)

    def enter_container(self, blocks):
        # 表の外の引用と図の字下げは表全体に一度だけ適用する。
        self.containers.append((blocks, len(self.positions["blockquote"]), len(self.positions["figure"])))

    def add_block(self, block):
        blocks, quotes, figures = self.containers[-1]
        depth = len(self.positions["blockquote"]) - quotes
        quote = self.stack[self.last("blockquote")][1] if depth else None
        blocks.append((depth, quote,
                       len(self.positions["figure"]) - figures, self.sections[-1], block))

    MARKER_PROPERTIES = ("color", "font-weight", "font-style", "font-family", "text-decoration", "background-color",
                         "opacity")

    def marker_style(self, style):
        # 段6cd: li::marker の color・font-weight・font-style・font-family・text-decoration・background-color・opacity を
        # マーカーだけに掛ける（li の本文の文字には影響しない）。ほかのプロパティ（font-size・content・display など）は無視する。
        state = self.selector_states[-1]
        if not state.generated or not style.visible:
            return None
        matched, _ = state.generated
        bits = matched & self.css.pseudos["marker"]
        if bits & self.css.queried:
            bits &= ~self.css.blocked(state.context, bits & self.css.queried)
        if not bits:
            return None
        props, _ = self.css.compute(bits, {}, state, SelectorState())
        props = {key: value for key, value in props.items() if key in self.MARKER_PROPERTIES}
        if not props:
            return None
        return self.css.style("span", {}, style, props, self.css.container_sizes(state.context))

    def row_border_sides(self, cell, own=True):
        # 段6ce: HTML の td・th を含む tr・行グループの罫線（最も近い行・行グループだけ）。
        # 段6cf: display: table-row 系の CSS 行・行グループも同じ扱い。
        cell.group_id = self.tables[-1].group_id
        row = group = False
        cell_style = self.stack[-1][1]
        if cell.own_bg and cell_style.obg_alpha < 1:
            cell.overlay = (cell_style.obg_ink, cell_style.obg_alpha)
        for tag, style, _ in reversed(self.stack[:-1] if own else self.stack):
            role = style.table_role or tag
            # 段6cf: セル（td・th・table-cell）を越えた外側の行・行グループは、内側の表には及ばない。
            if tag in CELLS or role == "td":
                break
            if tag == "table" or style.disp in ("table", "block table", "inline-table", "inline table"):
                break
            if role == "tr" and not row:
                row = True
                if style.row_paint:
                    _, cell.row_lines, cell.row_hidden = style.row_paint
            elif role in ("thead", "tbody", "tfoot") and not group:
                group = True
                if style.row_paint:
                    _, cell.group_lines, cell.group_hidden = style.row_paint
            else:
                continue
            if style.obg:
                # 行・行グループの色は親の合成済み背景にも反映済み。
                if not cell.own_bg:
                    cell.own_bg = style.obg
                    if style.obg_alpha < 1:
                        cell.overlay = (style.obg_ink, style.obg_alpha)
                else:
                    cell.overlay = None

    def list_item(self, style, value, type_text=None):
        # 段6cc: li のマーカー。種類は list-style-type（継承。指定がなければ ul・menu は「・」、ol は「1. 」）。
        # 番号は表示される項目だけを数え（display: none は数えない）、入れ子のリストは別に数える。
        state = self.lists[-1]
        if not style.displayed:
            return
        kind = (style.ltype or type_attribute(state.ordered, type_text) or state.kind
                or ("decimal" if state.ordered else "disc"))
        if state.reversed:
            # 逆順の番号は、リストの項目数が分かる終了タグで確定する（それまで仮の文字を置く）。
            # none の項目は文字を置かないが、番号の進行（項目数と value）には数える。
            if kind == "none":
                state.items.append((None, 0, kind, value))
                return
            before = len(self.current) if self.current is not None else 0
            self.add_text(REVERSED_MARK, generated=self.marker_style(style), hang=style.lpos == "outside")
            if self.current is not None and len(self.current) > before:
                state.items.append((self.current, len(self.current) - 1, kind, value))
            else:
                state.items.append((None, 0, kind, value))
            return
        if state.ordered:
            state.number = value if value is not None else (
                (state.start if state.start is not None else 1) if state.number is None else state.number + 1)
        else:
            state.number = 1 if state.number is None else state.number + 1
        marker = list_marker(kind, state.number)
        if marker:
            self.add_text(marker, generated=self.marker_style(style), hang=style.lpos == "outside")

    def add_text(self, data, note=False, *, generated=None, hang=False):
        _, style, pre = self.stack[-1] if self.stack else ("br", DEFAULT_STYLE, False)
        if self.stack and self.stack[-1][0] == "details" and not self.details[-1].opened:
            return
        if self.svg_text:
            style = self.svg_style
        if generated is not None:
            style = generated
        if style.space is not None:
            pre = SPACE_MODES[style.space]
        if not style.displayed or self.templates or self.positions["rp"]:
            return
        if self.current is None:
            # セルの外の表内の文字は、表の前後の本文として表の親に置く。
            tag = self.content_tags[0] if self.content_tags else "br"
            if self.text_blocks:
                tag = self.text_blocks[-1]
            self.current = []
            label = max(self.last(name) for name in ("summary", "figcaption", "dt"))
            indent = len(self.positions["dd"])
            summary = self.summaries.get(self.last("summary"))
            self.add_block((tag, self.current, label > self.last("dd"), indent, summary))
        pos = self.positions
        if pos["time"] and style.visible and isinstance(data, str) and data and not note:
            for char in data:
                if char.isspace():
                    if self.time_text and self.time_text[-1] == " ":
                        continue
                    char = " "
                self.time_text.append(char)
        # 未指定と明示的な normal / none を区別し、固定装飾を解除できるようにする。
        weight = style.weight
        if weight is None and (pos["mark"] or pos["kbd"]):
            weight = True
        italic = style.italic
        if italic is None:
            italic = bool(pos["cite"] or pos["var"] or pos["figcaption"])
        lines = style.decoration
        strike = bool(pos["del"] or pos["s"] or pos["strike"]) if lines is None else "line-through" in lines
        underline = bool(pos["ins"] or pos["u"]) if lines is None else "underline" in lines
        fixed = bool(pos["code"] or pos["pre"] or pos["samp"] or pos["kbd"] or pos["tt"])
        code = fixed or bool(pos["var"])
        # コードの等幅書体は文字ごとの code で描画し、本文との境界で行を分けない。
        family = None if code and style.family == "monospace" else style.family
        code_background = None
        if code and not style.background and style.opacity != 1:
            code_background = composite("#e8eef5", style.paper, style.background, style.opacity)
        valign = (data.valign if data.valign is not None else style.valign) if isinstance(data, InlineGrid) else style.valign
        effects = Effects(weight, italic, strike, underline, note, style.align, style.leading,
                          lines is not None, family, style.inline, style.letter, style.word, code_background, valign,
                          style.space in ("nowrap", "pre"), wrap_mode(style), style.tover if style.space in ("nowrap", "pre") else None,
                          style.space == "break-spaces", hang)
        identifiers = ()
        if not note and style.visible and data and (isinstance(data, InlineGrid) or pre or not data.isspace()):
            identifiers = [identifier for _, identifier in self.pending_ids]
            self.pending_ids = []
        self.current.append((data, self.link, self.control, style, pre, effects, code, identifiers))

    def cells(self, parts, default, pending=None):
        space = None
        previous = None
        for data, link, control, style, pre, effects, code, identifiers in parts:
            if control and self.counter and self.button:
                continue
            if isinstance(data, InlineGrid):
                color = style.color if style.visible else None
                px, background = style.size, None if style.cell_paper else style.background
                size = px * self.zoom // 100 if px else default
                shift = style.script * (size // 3)
                if space and previous is not None:
                    yield " ", link if previous[1] == link else None, *space
                space = None
                if identifiers and pending is not None:
                    pending.extend(identifiers)
                    identifiers = ()
                previous = (data, link, code, color, effects, background, shift, size)
                yield previous
                continue
            if data is None:
                data = "\n"
                pre = True
            if data == REVERSED_MARK:
                # 段6cc: 確定しなかった逆順の番号の仮の文字は描かない。
                continue
            if style.transform == "uppercase":
                data = data.upper()
            elif style.transform == "lowercase":
                data = data.lower()
            elif style.transform == "capitalize":
                # 行内書式の切り替えや自動折り返しは単語の境界にしない。
                prefix = "x" if previous and not space and isinstance(previous[0], str) and previous[0].isalnum() else ""
                data = re.sub(r"(?<!\w)[^\W\d_]", lambda m: m[0].title(), prefix + data)[len(prefix):]
            if pre:
                data = data.replace("\r\n", "\n").replace("\r", "\n")
            # 色なしのセルは幅と行高だけを持ち、描画単位には含めない。
            color = style.color if style.visible else None
            px, background = style.size, None if style.cell_paper else style.background
            size = px * self.zoom // 100 if px else default
            if style.reduced:
                size = max(8 * self.zoom // 100, size * 3 // 4)
            elif style.enlarged:
                size = min(48 * self.zoom // 100, size * 5 // 4)
            shift = style.script * (size // 3)
            if effects.note:
                # 添え書きは本文の空白圧縮やリンク範囲に影響させない。
                for char in data:
                    yield char, None, code, color, effects, background, shift, size
                continue
            for char in data:
                if pre and char == "\n":
                    space = None
                    previous = None
                    yield char, None, code, color, effects, background, shift, size
                    continue
                if (not pre or pre == "line") and char.isspace():
                    if space is None:
                        space = (code, color, effects, background, shift, size)
                    continue
                if space and previous is not None:
                    yield " ", link if previous[1] == link else None, *space
                space = None
                if identifiers and pending is not None:
                    pending.extend(identifiers)
                    identifiers = ()
                previous = (char, link, code, color, effects, background, shift, size)
                yield previous

    def lines(self, width, zoom, viewport_height=None):
        self.marked = set()
        self.custom_heights = self.box_count = 0
        self.subgrids = {}
        self.zoom = zoom
        self.stretch_budget = MAX_STRETCH_SEPARATORS
        self.viewport_width = width
        self.inline_measures = {}
        self.viewport_height = (DEFAULT_VIEWPORT_HEIGHT * (zoom // 100)
                                if viewport_height is None else viewport_height)
        self.fixed_count = 0
        out = []
        self.height = self.place(self.blocks, 0, width, 0, out, False, root=True)
        used = {i for row in out for i in row.get("links", ()) if i is not None}
        if len(used) != len(self.targets):
            visible = sorted(used)
            indices = {old: new for new, old in enumerate(visible)}
            self.targets = [self.targets[i] for i in indices]
            for row in out:
                if "preceding_links" in row:
                    row["preceding_links"] = bisect_left(visible, row["preceding_links"])
                if "links" in row:
                    row["links"] = [indices.get(i) for i in row["links"]]
        return out

    def stick_rows(self, entry, parent_bottom):
        # 段6bg: 親ボックスの下端が定まったあとで、粘着の行へ各方向の追従量の元を記録する。
        # top が指定されていれば bottom は使わず、left が指定されていれば right は使わない。
        for r in entry.rows:
            if entry.top_px is not None:
                r["sticky"] = [entry.top, entry.top_px, max(0, parent_bottom - entry.bottom)]
            elif entry.bottom_px is not None:
                r["sticky_b"] = [entry.bottom, self.viewport_height - entry.bottom_px,
                                 max(0, entry.top - entry.parent_top)]
            if entry.xspec is not None:
                r["sticky_x"] = list(entry.xspec)

    @staticmethod
    def shift_sticky(row, dx, dy):
        # 粘着の行が動いたとき、記録した基準位置も同じ量だけ動かす。
        if dy:
            if "sticky" in row:
                row["sticky"][0] += dy
            if "sticky_b" in row:
                row["sticky_b"][0] += dy
        if dx and "sticky_x" in row:
            row["sticky_x"][1] += dx

    def resolve_absolutes(self, pending, cb_left, cb_top, cb_width, cb_height, scale, clip_bottom=None, clip_top=None):
        limit = 16384 * scale
        max_bottom = cb_top
        for (aframe, abox, awidth, anatural, ah, arows,
             static_x, static_y, a_start, a_end, h_start, h_end) in pending:
            atop, aright, abottom, aleft = aframe.offset
            final_h = ah
            if atop is not None and abottom is not None and aframe.heights[0] is None:
                t_px = pixels(atop, cb_height, scale)
                b_px = pixels(abottom, cb_height, scale)
                _, low, high = aframe.heights
                content_h = cb_height - t_px - b_px - abox.inset[0] - abox.inset[2]
                if high is not None:
                    content_h = min(content_h, round(high * scale))
                content_h = max(0, content_h, round((low or 0) * scale))
                if aframe.clip and content_h < anatural:
                    # 追補7: 下端クリップ境界も padding の外縁（コンテンツ下端 +
                    # padding-bottom）。padding 内に収まる子は残す。
                    clip_y = (abox.inset[0] + content_h
                              + abox.inset[2] - abox.margin[2] - abox.border[2])
                    # 追補6: 上端クリップ境界はコンテンツ上端（inset[0]）ではなく
                    # padding の外縁（margin + border）。padding 内の子は残す。
                    clip_rows(arows, 0, clip_y, top=abox.margin[0] + abox.border[0])
                    for key in self.anchor_order[a_start:a_end]:
                        self.anchors[key] = min(self.anchors[key], clip_y)
                    for i in range(h_start, h_end):
                        tag, title, pos = self.headings[i]
                        self.headings[i] = tag, title, min(pos, clip_y)
                    final_h = abox.inset[0] + content_h + abox.inset[2]
                else:
                    final_h = abox.inset[0] + max(content_h, anatural) + abox.inset[2]
            inner_bottom = final_h
            if abox.pending_absolutes:
                pad_l = abox.margin[3] + abox.border[3]
                pad_t = abox.margin[0] + abox.border[0]
                pad_w = max(0, awidth - abox.margin[1] - abox.margin[3] - abox.border[1] - abox.border[3])
                pad_h = max(0, final_h - abox.margin[0] - abox.margin[2] - abox.border[0] - abox.border[2])
                # 追補7: 入れ子の絶対配置へ渡す下端も padding の外縁。
                child_clip = (final_h - abox.margin[2] - abox.border[2]) if aframe.clip else None
                inner_bottom = max(inner_bottom,
                                   self.resolve_absolutes(abox.pending_absolutes, pad_l, pad_t,
                                                          pad_w, pad_h, scale, child_clip,
                                                          (abox.margin[0] + abox.border[0]) if aframe.clip else None))
            if abox.pending_stickies and not abox.fixed:
                parent_bottom = final_h - abox.inset[2]
                for sentry in abox.pending_stickies:
                    self.stick_rows(sentry, parent_bottom)
            if arows:
                if aframe.background and final_h > abox.margin[0] + abox.margin[2]:
                    mt, mr, mb, ml = abox.margin
                    arows[0].setdefault("fills", []).insert(
                        0, (ml, mt, awidth - mr, final_h - mb, aframe.background))
                abox.paint(arows[0], 0, 0, awidth, final_h)
            if aleft is not None:
                ax = cb_left + pixels(aleft, cb_width, scale)
            elif aright is not None:
                ax = cb_left + cb_width - awidth - pixels(aright, cb_width, scale)
            else:
                ax = static_x
            if atop is not None:
                ay = cb_top + pixels(atop, cb_height, scale)
            elif abottom is not None:
                ay = cb_top + cb_height - final_h - pixels(abottom, cb_height, scale)
            else:
                ay = static_y
            ax = max(-limit, min(limit, ax))
            ay = max(-limit, min(limit, ay))
            if ax or ay:
                for row in arows:
                    if row.get("fixed"):
                        continue
                    row["x"] += ax
                    row["y"] += ay
                    self.shift_sticky(row, ax, ay)
                    if "fills" in row:
                        row["fills"] = [(l + ax, t + ay, r + ax, b + ay, c)
                                        for l, t, r, b, c in row["fills"]]
                    if "borders" in row:
                        row["borders"] = [(l + ax, t + ay, r + ax, b + ay, lines)
                                          for l, t, r, b, lines in row["borders"]]
                    if "quotes" in row:
                        row["quotes"] = [(l + ax, t + ay, b + ay, *rest)
                                         for l, t, b, *rest in row["quotes"]]
            if abox.fixed:
                for row in arows:
                    if not row.get("fixed"):
                        row["fixed"] = True
                        for key in ("sticky", "sticky_b", "sticky_x"):
                            row.pop(key, None)
                        row.setdefault("copy_line", (-1000 - abox.fixed_id, row["y"]))
            else:
                for row in arows:
                    if not row.get("fixed"):
                        row.setdefault("copy_line", (-1 - abox.abs_id, row["y"]))
            if aframe.z_index is not None:
                for row in arows:
                    row.setdefault("z", aframe.z_index)
            if ay:
                for key in self.anchor_order[a_start:a_end]:
                    self.anchors[key] += ay
                for i in range(h_start, h_end):
                    tag, title, pos = self.headings[i]
                    self.headings[i] = tag, title, pos + ay
            bottom_y = ay + inner_bottom
            if clip_bottom is not None and not abox.fixed:
                clip_rows(arows, 0, clip_bottom, top=clip_top)
                bottom_y = min(bottom_y, clip_bottom)
            if arows and not abox.fixed:
                max_bottom = max(max_bottom, bottom_y)
        return max_bottom

    def place(self, blocks, left, available, y, out, bold, root=False, budget=None):
        # x と幅の範囲に本文を並べ、次の y を返す。
        previous = None
        scale = self.zoom // 100
        active = []
        # 段6bc: この配置領域の浮動要素（向き、左端、右端、上端、下端）。
        floats = []
        # 段6bd/6be: 絶対・固定・粘着配置の解決用状態（出現時のみ確保）。
        cur_out = out
        initial_y = y
        # 段6bh: flex アイテムの配置領域は、コンテナと絶対・粘着配置の個数の上限を共有する。
        abs_count, sticky_count = budget if budget else (0, 0)
        root_absolutes = None
        root_stickies = None
        abs_row_ids = None
        max_abs_bottom = initial_y

        def band(y, x, width, minimum):
            # 浮動要素を避けた [x, x + width) の範囲。minimum に満たなければ
            # 重なる浮動要素の最も浅い下端まで下げる。y は毎回増えるため必ず止まる。
            while True:
                lo, hi, bottoms = x, x + width, []
                for side, fl, fr, top, bottom in floats:
                    if top <= y < bottom and fl < x + width and fr > x:
                        if side == "left":
                            lo = max(lo, fr)
                        else:
                            hi = min(hi, fl)
                        bottoms.append(bottom)
                if not bottoms or hi - lo >= min(minimum, width):
                    return y, lo, max(0, hi - lo)
                y = min(bottoms)

        def cleared(y, side):
            # 段6bp: 内側の clear は、直近の flow-root を開く前にあった（外側の）浮動要素を見ない。
            outer = ()
            for entry in reversed(active):
                held = getattr(entry[1], "outer_floats", None)
                if held is not None:
                    outer = {id(f) for f in held}
                    break
            for entry in floats:
                if id(entry) in outer:
                    continue
                floated, bottom = entry[0], entry[4]
                if side in ("both", floated):
                    y = max(y, bottom)
            return y

        def close_boxes(count):
            nonlocal y, previous, cur_out, max_abs_bottom, root_absolutes, root_stickies, abs_row_ids
            while len(active) > count:
                frame, box, x, top, width, first = active.pop()
                start = top + box.inset[0]
                natural = y - start
                if (isinstance(frame.flex, BlockBox) and frame.flex.kind == "flow-root"
                        and not (box.absolute or box.fixed)):
                    # 段6bp: 内側の浮動要素の下端まで高さに含め、外の流れには回り込ませない。
                    # 開いた時点で既にあった（外側の）浮動要素は対象にしない。
                    outer_ids = {id(f) for f in getattr(box, "outer_floats", ())}
                    inside = [f for f in floats if id(f) not in outer_ids]
                    if inside:
                        natural = max(natural, max(f[4] for f in inside) - start)
                        floats[:] = [f for f in floats if id(f) in outer_ids]
                preferred, low, high = frame.heights
                height = natural if preferred is None else round(preferred * scale)
                if preferred is None and frame.ratio:
                    # 段6ck: 配置で決まった幅から比率で高さを求める。内容が高ければ内容の高さ（最小の高さとして働く）。
                    height = max(height, ratio_height(frame.ratio, box, box.width - box.inset[1] - box.inset[3]))
                if high is not None:
                    height = min(height, round(high * scale))
                if frame.content_bounds:
                    if "max-height" in frame.content_bounds:
                        height = min(height, natural)
                    if "min-height" in frame.content_bounds:
                        height = max(height, natural)
                height = max(height, round((low or 0) * scale))
                if box.absolute or box.fixed:
                    if frame.clip:
                        # 段6do 追補4: 内容の高さが収まっていても、負の配置で上端より上へ
                        # 出た分（grid の固定行等）は切り取るため、常に対象にする。
                        # 追補7: 下端クリップ境界はコンテンツ下端ではなく
                        # padding の外縁（+ padding-bottom）。
                        bottom = start + height + box.inset[2] - box.margin[2] - box.border[2]
                        # 追補6: 上端クリップ境界は padding の外縁（start は
                        # padding を含むコンテンツ上端なので、そのまま使うと
                        # padding 内に収まる子まで消える）。
                        clip_top = top + box.margin[0] + box.border[0]
                        clip_rows(cur_out, 0, bottom, abs_row_ids, top=clip_top)
                        for key in self.anchor_order[box.first_anchor:]:
                            self.anchors[key] = max(clip_top, min(self.anchors[key], bottom))
                        for i in range(box.first_heading, len(self.headings)):
                            tag, title, pos = self.headings[i]
                            self.headings[i] = tag, title, max(clip_top, min(pos, bottom))
                    else:
                        height = max(height, natural)
                    abs_h = start + height + box.inset[2]
                    needs_paint = bool(frame.background or box.lines)
                    stretched = frame.offset[0] is not None and frame.offset[2] is not None
                    if not cur_out and needs_paint and (any(v is not None for v in frame.heights) or stretched):
                        cur_out.append(dict(tag="div", text="", x=0, y=0, size=unit, color="#000000"))
                    elif cur_out and needs_paint and abs_row_ids and id(cur_out[0]) in abs_row_ids:
                        cur_out.insert(0, dict(tag="div", text="", x=0, y=0, size=unit, color="#000000"))
                    abs_rows = cur_out
                    if abs_rows:
                        if abs_row_ids is None:
                            abs_row_ids = set()
                        abs_row_ids.update(id(r) for r in abs_rows)
                    cur_out = box.saved_out
                    cur_out.extend(abs_rows)
                    y = box.flow
                    previous = box.saved_previous
                    floats[:] = box.saved_floats
                    entry = (frame, box, width, natural, abs_h, abs_rows,
                             box.static_x, box.static_y,
                             box.first_anchor, len(self.anchor_order),
                             box.first_heading, len(self.headings))
                    if box.fixed:
                        # 段6be: 固定配置要素はビューポート基準で即時解決し、文書高さには含めない。
                        self.resolve_absolutes(
                            [entry], 0, 0, self.viewport_width, self.viewport_height, scale)
                    elif box.cb_box is not None:
                        if box.cb_box.pending_absolutes is None:
                            box.cb_box.pending_absolutes = []
                        box.cb_box.pending_absolutes.append(entry)
                    else:
                        if root_absolutes is None:
                            root_absolutes = []
                        root_absolutes.append(entry)
                    continue
                if frame.clip:
                    # 段6do 追補4: 同上（負の配置の上端側も切り取る）。
                    # 追補7: 下端クリップ境界は padding の外縁（同上）。
                    bottom = start + height + box.inset[2] - box.margin[2] - box.border[2]
                    # 追補6: 上端クリップ境界は padding の外縁（同上）。
                    clip_top = top + box.margin[0] + box.border[0]
                    clip_rows(cur_out, first, bottom, abs_row_ids, top=clip_top, token=clip_token(frame))
                    for key in self.anchor_order[box.first_anchor:]:
                        self.anchors[key] = max(clip_top, min(self.anchors[key], bottom))
                    for i in range(box.first_heading, len(self.headings)):
                        tag, title, pos = self.headings[i]
                        self.headings[i] = tag, title, max(clip_top, min(pos, bottom))
                else:
                    height = max(height, natural)
                y = start + height + box.inset[2]
                has_bg = bool(frame.background
                              and (frame.position not in ("absolute", "fixed")
                                   or any(v is not None for v in frame.heights)))
                if (first == len(cur_out) and y > top + box.margin[0] + box.margin[2]
                        and (has_bg or box.lines) and any(v is not None for v in frame.heights)):
                    cur_out.append(dict(tag="div", text="", x=x, y=top, size=unit, color="#000000"))
                if (abs_row_ids and first < len(cur_out)
                        and (has_bg or box.lines) and id(cur_out[first]) in abs_row_ids):
                    cur_out.insert(first, dict(tag="div", text="", x=x, y=top, size=unit, color="#000000"))
                if has_bg and first < len(cur_out):
                    t, r, b, l = box.margin
                    cur_out[first].setdefault("fills", []).insert(
                        0, (x + l, top + t, x + width - r, y - b, frame.background))
                if first < len(cur_out):
                    box.paint(cur_out[first], x, top, width, y - top)
                if box.pending_absolutes:
                    pad_l = x + box.margin[3] + box.border[3]
                    pad_t = top + box.margin[0] + box.border[0]
                    pad_w = max(0, width - box.margin[1] - box.margin[3] - box.border[1] - box.border[3])
                    pad_h = max(0, (y - top) - box.margin[0] - box.margin[2] - box.border[0] - box.border[2])
                    # 追補7: 絶対配置の子へ渡す下端も padding の外縁。
                    clip_y = (start + height + box.inset[2] - box.margin[2] - box.border[2]) if frame.clip else None
                    resolved_bottom = self.resolve_absolutes(
                        box.pending_absolutes, pad_l, pad_t, pad_w, pad_h, scale, clip_y,
                        pad_t if frame.clip else None)
                    max_abs_bottom = max(max_abs_bottom, resolved_bottom)
                if box.pending_stickies:
                    parent_bottom = start + height
                    for sentry in box.pending_stickies:
                        self.stick_rows(sentry, parent_bottom)
                if (box.sticky and frame.offset and any(v is not None for v in frame.offset)
                        and first < len(cur_out)):
                    # 段6bg: top / bottom は表示領域の高さ、left / right は幅を基準にする。
                    limit = 16384 * scale
                    atop, aright, abottom, aleft = frame.offset

                    def edge_px(value, basis):
                        return max(-limit, min(limit, pixels(value, basis, scale)))

                    top_px = edge_px(atop, self.viewport_height) if atop is not None else None
                    bottom_px = (edge_px(abottom, self.viewport_height)
                                 if atop is None and abottom is not None else None)
                    if active:
                        pent = active[-1]
                        parent_top = pent[3] + pent[1].inset[0]
                        parent_left = pent[2] + pent[1].inset[3]
                        parent_right = pent[2] + pent[4] - pent[1].inset[1]
                    else:
                        parent_top, parent_left, parent_right = initial_y, left, left + available
                    xspec = None
                    if aleft is not None:
                        xspec = ["l", x + box.margin[3], edge_px(aleft, self.viewport_width),
                                 max(0, parent_right - (x + width - box.margin[1]))]
                    elif aright is not None:
                        xspec = ["r", x + width - box.margin[1],
                                 self.viewport_width - edge_px(aright, self.viewport_width),
                                 max(0, x + box.margin[3] - parent_left)]
                    srows = [r for r in cur_out[first:]
                             if not r.get("fixed") and "sticky" not in r
                             and "sticky_b" not in r and "sticky_x" not in r]
                    if srows:
                        sentry = StickyEntry(srows, top, y, top_px, bottom_px, xspec, parent_top)
                        if active:
                            parent_box = active[-1][1]
                            if parent_box.pending_stickies is None:
                                parent_box.pending_stickies = []
                            parent_box.pending_stickies.append(sentry)
                        else:
                            if root_stickies is None:
                                root_stickies = []
                            root_stickies.append(sentry)
                if frame.offset and frame.position == "relative" and first < len(cur_out):
                    self.offset_rows(cur_out, first, frame.offset, box.containing)
                if frame.z_index is not None and first < len(cur_out):
                    for row in cur_out[first:]:
                        row.setdefault("z", frame.z_index)
                if box.floating:
                    # 浮動要素は通常の流れを進めず、置く前の位置から後続を回り込ませる。
                    floats.append((box.floating, x, x + width, top, y))
                    y = box.flow
                    # 同じ高さの本文とつなげず、全文・範囲コピーでは別の行にする。
                    for row in cur_out[first:]:
                        row.setdefault("copy_line", (first, row["y"]))

        skip_to = 0
        for position, (depth, quote, figures, section, block) in enumerate(blocks):
            if position < skip_to:
                continue
            unit = 16 * scale
            reserve = unit
            if isinstance(block, (Rule, Table, Disclosure, BoxStart)):
                if isinstance(block, Disclosure) and block.summary is not None:
                    continue
                style = block.style
            else:
                parts = block[1]
                # ブロック間の空白だけでは枠を開閉しない。
                if not block[4] and all(not pre and isinstance(data, str) and data and data.isspace()
                                        for data, _, _, _, pre, *_ in parts):
                    continue
                style = parts[0][3]
                reserve = (style.size or (24 if block[0] in HEADINGS else 16)) * scale
            common = 0
            for frame, opened in zip(style.boxes, active):
                if frame is not opened[0]:
                    break
                common += 1
            close_boxes(common)
            if floats and not any(entry[1].floating for entry in active):
                # 開いた浮動要素がなければ y は戻らない。通り過ぎた浮動要素を外す。
                floats[:] = [f for f in floats if f[4] > y]
            x, width = left, available
            # 段6bh: 新しく開く枠のうち最も外側の flex コンテナ。その内側は place_flex で並べる。
            flex_index = next((i for i in range(common, len(style.boxes)) if isinstance(style.boxes[i].flex, (FlexBox, GridBox))), None)
            gap = unit // 2 if previous is not None and previous is not section else 0
            # 段6bc: clear だけの空要素は節間の隙間を作らず、前の節として数えない。
            # 祖先の枠も同時に開く場合は、枠の内側に隙間が入らないよう通常どおり扱う。
            marker_only = (isinstance(block, BoxStart) and common >= len(style.boxes) - 1
                           and style.boxes[-1].position not in ("absolute", "fixed")
                           and not any(v is not None for v in style.boxes[-1].heights) and not style.boxes[-1].ratio)
            if marker_only:
                gap = 0
            before = y
            y += gap
            containing = available
            for index, frame in enumerate(style.boxes[:None if flex_index is None else flex_index + 1]):
                if index >= common:
                    if ((frame.position == "fixed" and self.fixed_count < MAX_FIXED)
                            or (frame.position == "absolute" and abs_count < MAX_ABSOLUTES)):
                        is_fixed = frame.position == "fixed"
                        if is_fixed:
                            self.fixed_count += 1
                            cb_box = None
                            cb_width = self.viewport_width
                        else:
                            abs_count += 1
                            cb_entry = None
                            for entry in reversed(active):
                                if entry[0].position in ("relative", "absolute", "fixed", "sticky"):
                                    cb_entry = entry
                                    break
                            if cb_entry is not None:
                                cb_box, cb_w_outer = cb_entry[1], cb_entry[4]
                                cb_width = max(0, cb_w_outer - cb_box.margin[1] - cb_box.margin[3]
                                               - cb_box.border[1] - cb_box.border[3])
                            else:
                                cb_box = None
                                cb_width = available
                        preferred, minimum, maximum = frame.widths
                        box = Box(frame.edges, cb_width or available, reserve, scale)
                        if is_fixed:
                            box.fixed = True
                            box.fixed_id = self.fixed_count
                        else:
                            box.absolute = True
                            box.abs_id = abs_count
                        box.cb_box = cb_box
                        box.saved_out = cur_out
                        box.saved_floats = floats[:]
                        box.saved_previous = previous
                        box.flow = before if index == common else y
                        box.static_x = x
                        box.static_y = (before + gap) if index == common else y
                        box.first_anchor = len(self.anchor_order)
                        box.first_heading = len(self.headings)
                        sides = box.inset[1] + box.inset[3]
                        _, right_val, _, left_val = frame.offset
                        floor = 1
                        if frame.intrinsic:
                            (preferred, minimum, maximum), floor = shrink_widths(
                                frame, box, cb_width, scale,
                                lambda least: self.natural_width(blocks, position, index, frame, least))
                        width_cap = max(cb_width, available)
                        if preferred is None and left_val is not None and right_val is not None:
                            l_px = pixels(left_val, cb_width, scale)
                            r_px = pixels(right_val, cb_width, scale)
                            stretched = max(0, cb_width - l_px - r_px - sides)
                            target = min(stretched, pixels(maximum, cb_width, scale, stretched))
                            content = max(floor, pixels(minimum, cb_width, scale), target)
                            box.width = min(width_cap, content + sides)
                        else:
                            natural = cb_width or available
                            if preferred is None:
                                natural = min(natural, self.natural_width(blocks, position, index, frame))
                            target = min(pixels(preferred, cb_width, scale, natural),
                                         pixels(maximum, cb_width, scale,
                                                natural if preferred is None else width_cap))
                            content = max(floor, pixels(minimum, cb_width, scale), target)
                            box.width = min(width_cap, content + sides)
                        cur_out = []
                        floats.clear()
                        previous = None
                        x, y = 0, 0
                        active.append((frame, box, 0, 0, box.width, 0))
                        y += box.inset[0]
                        self.custom_heights += 1
                        self.box_count += 1
                    else:
                        floating = frame.float if frame.float and len(floats) < MAX_FLOATS else None
                        flow = y
                        if frame.clear and floats:
                            # 浮動要素自身の clear はその要素だけを下げ、後続の流れは変えない。
                            y = cleared(y, frame.clear)
                        if (floats and not floating
                                and (frame.background or any(e.width for e in frame.edges))):
                            # 背景・枠線のある枠は浮動要素の下に描かず、横へ避ける。
                            y, x, width = band(y, x, width, unit)
                        preferred, minimum, maximum = frame.widths
                        box = Box(frame.edges, width, reserve, scale)
                        box.floating, box.flow = floating, flow
                        if frame.position == "sticky" and sticky_count < MAX_STICKY:
                            sticky_count += 1
                            box.sticky = True
                        if frame.clip:
                            box.first_anchor = len(self.anchor_order)
                            box.first_heading = len(self.headings)
                        sides = box.inset[1] + box.inset[3]
                        natural = width
                        shrink = isinstance(frame.flex, BlockBox) and frame.flex.kind == "table"
                        keyword = frame.intrinsic if frame.intrinsic and not (isinstance(frame.flex, BlockBox) and frame.flex.kind not in ("flow-root", "table")) else None
                        if keyword:
                            content_px, trim = intrinsic_resolver(
                                keyword, box, width, scale,
                                lambda least: self.natural_width(blocks, position, index, frame, least))

                        if preferred is None:
                            resolved = content_px(keyword) if keyword and keyword.kind else None
                            if resolved is not None:
                                natural = resolved
                            elif floating or shrink:
                                natural = self.natural_width(blocks, position, index, frame)
                        target = min(pixels(preferred, width, scale, natural),
                                     pixels(maximum, width, scale, width))
                        # 空の内容で上限が枠線・padding 以下なら、外寸にはその合計だけが残る。
                        floor = 0 if keyword and trim and keyword.limit else 1
                        content = max(floor, pixels(minimum, width, scale), target)
                        if keyword:
                            if keyword.hi and (high := content_px(keyword.hi)) is not None:
                                content = max(0 if trim and keyword.hi.limit else 1, min(content, high))
                            if keyword.lo and (low := content_px(keyword.lo)) is not None:
                                content = max(content, low)
                            if (isinstance(blocks[position][4], Table) and own_frame(blocks[position][4].style) is frame
                                    and minimum is not None):
                                # 段6dw: 表自身は、数値の min-width を内在寸法の上限（max-width:fit-content(<長さ>) など）より優先する。
                                content = max(content, pixels(minimum, width, scale))
                            elif keyword.hi and not keyword.lo and getattr(keyword, "cell", False) and minimum is not None:
                                # 段6ea: セル自身も同じく、長さの min-width を内在寸法の上限（max-width:fit-content など）より優先する
                                # （上限が下限より小さいときは、上限を下限と同じ値として扱う）。キーワードの min-width は従来どおり。
                                content = max(content, pixels(minimum, width, scale))
                        box.width = min(width, content + sides)
                        if not floating and (frame.edges[1].auto or frame.edges[3].auto):
                            # 段6bo: 左右の margin:auto が余り（外寸の幅との差）を吸収する。両側は半分ずつ（中央寄せ）、
                            # 左だけなら右寄せ、右だけなら左のまま。余りがない・負のときは 0。
                            spare = width - box.width
                            if spare > 0:
                                x += spare if not frame.edges[1].auto else spare // 2 if frame.edges[3].auto else 0
                        if floating:
                            # 先に置いた浮動要素より上には置かない。重ならない位置に置き、
                            # 収まらなければ下へ回る。
                            y = max([y] + [f[3] for f in floats])
                            y, lo, room = band(y, x, width, box.width)
                            x = lo if floating == "left" else lo + max(0, room - box.width)
                        if isinstance(frame.flex, BlockBox) and frame.flex.kind == "flow-root":
                            box.outer_floats = floats[:]
                        active.append((frame, box, x, y, box.width, len(cur_out)))
                        y += box.inset[0]
                        self.custom_heights += 1
                        self.box_count += 1
                else:
                    box, x = active[index][1:3]
                x += box.inset[3]
                width = max(1, box.width - box.inset[1] - box.inset[3])
                if index < style.container:
                    containing = width
            if flex_index is not None:
                end = position + 1
                while end < len(blocks):
                    inner = self.block_style(blocks[end][4])
                    if inner is not None and (len(inner.boxes) <= flex_index
                                              or inner.boxes[flex_index] is not style.boxes[flex_index]):
                        break
                    end += 1
                skip_to = end
                if floats:
                    y, x, width = band(y, x, width, unit)
                top = y
                budget = [abs_count, sticky_count]
                lay = self.place_grid if isinstance(style.boxes[flex_index].flex, GridBox) else self.place_flex
                y = lay(style.boxes[flex_index], blocks[position:end], flex_index, x, width, y, cur_out, bold,
                        budget)
                abs_count, sticky_count = budget
                previous = blocks[end - 1][3]
                continue
            if isinstance(block, BoxStart):
                if not marker_only:
                    previous = section
                continue
            margin = min((depth + figures) * unit, width // 3, max(0, width - unit))
            quote_left = x
            x, width = x + margin, width - margin
            if floats and isinstance(block, (Rule, Table)):
                # 表と水平線は開始位置で浮動要素を避けた幅にまとめて置く。
                y, x, width = band(y, x, width, unit)
            first_run, top = len(cur_out), y
            if isinstance(block, Rule):
                style = block.style
                for _, identifier in block.identifiers:
                    if identifier not in self.anchors:
                        self.anchor_order.append(identifier)
                        self.anchors[identifier] = y
                size = (style.size or 16) * self.zoom // 100
                if style.visible:
                    cur_out.append(dict(tag="hr", text="", rule=width, x=x, y=y, size=size,
                                        color=style.color, background=style.background))
                y += size * 5 // 4
            elif isinstance(block, Table):
                y = self.place_table(block, x, width, y, cur_out, bold)
                if block.omit and active and not block.implicit and active[-1][0] is own_frame(block.style):
                    # 段6ce: セルの辺が勝つ区間は、表自身の罫線を描かない（枠の描画時に省く）。
                    active[-1][1].omit = block.omit
            else:
                lines = None
                if floats:
                    def lines(line_y, minimum, x=x, width=width):
                        return band(line_y, x, width, minimum)
                if isinstance(block, Disclosure):
                    if block.summary is None:
                        y = self.place_text(("summary", [], True, 0, block), x, width, y, cur_out, bold,
                                            band=lines)
                else:
                    counts = [abs_count, sticky_count]
                    y = self.place_text(block, x, width, y, cur_out, bold, containing, band=lines, budget=counts)
                    abs_count, sticky_count = counts
            if len(cur_out) == first_run:
                if y == top:
                    # 空の表などは今回開いた枠と節間の隙間をまとめて戻す。
                    while len(active) > common:
                        _, rbox, *_ = active.pop()
                        if rbox.absolute or rbox.fixed:
                            cur_out = rbox.saved_out
                            floats[:] = rbox.saved_floats
                            previous = rbox.saved_previous
                            if rbox.fixed:
                                self.fixed_count -= 1
                            else:
                                abs_count -= 1
                        elif rbox.sticky:
                            sticky_count -= 1
                    y = before
                else:
                    # 非表示の行は高さを持つ。節間の隙間だけを取り除く。
                    if not any(active[i][1].absolute or active[i][1].fixed for i in range(common, len(active))):
                        y -= gap
                        for i in range(common, len(active)):
                            edges, box, bx, by, bw, first = active[i]
                            active[i] = edges, box, bx, by - gap, bw, first
                            if box.floating:
                                box.flow -= gap
                continue
            previous = section
            if depth:
                # 内側の文字の透明度ではなく、引用自体の透明度を使う。
                line = (quote_left, top, y, min(margin, unit // 8) or 1)
                if quote.opacity != 1:
                    line += (composite("#657589", quote.paper, quote.background, quote.opacity),)
                cur_out[first_run].setdefault("quotes", []).append(line)
        close_boxes(0)
        if floats:
            # 配置領域（文書・表のセル）は浮動要素の下端までを含む。
            y = max(y, max(f[4] for f in floats))
        if root_absolutes:
            resolved_bottom = self.resolve_absolutes(
                root_absolutes, left, initial_y, available, max(0, y - initial_y), scale)
            max_abs_bottom = max(max_abs_bottom, resolved_bottom)
        if root:
            # 段6bd: 文書全体の高さ・スクロール範囲には絶対配置要素の下端を含める（固定配置は含めない）。
            y = max(y, max_abs_bottom)
        if root_stickies:
            for sentry in root_stickies:
                self.stick_rows(sentry, y)
        if budget is not None:
            budget[:] = [abs_count, sticky_count]
        return y

    @staticmethod
    def rebase_entry(entry, drop, frame, framed):
        # flex アイテムの中身を、アイテム自身の枠（frame）を最初の枠とする独立した配置領域へ移す。
        depth, quote, figures, section, block = entry

        def style_of(style):
            boxes = (frame,) + style.boxes[drop + (1 if framed else 0):]
            return style._replace(boxes=boxes, container=max(0, style.container - drop + (0 if framed else 1)))

        if isinstance(block, BoxStart):
            block = BoxStart(style_of(block.style))
        elif isinstance(block, Rule):
            block = block._replace(style=style_of(block.style))
        elif isinstance(block, (Table, Disclosure)):
            block = copy.copy(block)
            if (isinstance(block, Table) and not framed and block.wrapper_frame is None
                    and drop > 0 and len(block.style.boxes) == drop and isinstance(block.style.boxes[drop - 1].flex, BlockBox)
                    and block.style.boxes[drop - 1].flex.kind == "inline-table"):
                # 段6ek: inline-table の表は、自身の枠を行内の箱として持つ。置き換える前の枠（drop の直前）を表に残す。
                block.wrapper_frame = block.style.boxes[drop - 1]
            block.style = style_of(block.style)
        else:
            parts = [part[:3] + (style_of(part[3]),) + part[4:] if isinstance(part[3], Style) else part
                     for part in block[1]]
            block = block[:1] + (parts,) + block[2:]
        return depth, quote, figures, section, block

    def flex_groups(self, entries, index):
        # flex / grid コンテナの直接の子を、アイテム（同じ枠のブロックの並びと、枠のない直接の文字の並び）と
        # 絶対・固定配置の子（アイテムにしない）に分ける。
        groups, absolute = [], []
        for entry in entries:
            block = entry[4]
            style = self.block_style(block)
            if style is None or (not isinstance(block, (Rule, Table, Disclosure, BoxStart))
                                 and not block[4] and all(not pre and isinstance(data, str) and data and data.isspace()
                                                          for data, _, _, _, pre, *_ in block[1])):
                continue
            frame = style.boxes[index + 1] if len(style.boxes) > index + 1 else None
            if frame is None and isinstance(block, BoxStart):
                continue
            if frame is not None and frame.position in ("absolute", "fixed"):
                if absolute and absolute[-1][0] is frame:
                    absolute[-1][1].append(entry)
                else:
                    absolute.append((frame, [entry]))
                continue
            if groups and groups[-1][0] is frame and (frame is not None or not groups[-1][2]):
                groups[-1][1].append(entry)
            else:
                groups.append((frame, [entry], False))

        return groups, absolute

    def item_min_outer_width(self, item, width):
        # 段6ep: 直接の子が表なら、幅不足時に縦並びにできるため、利用幅で抑えるのは
        # 左右の margin・罫線・padding を含む外寸。表を含むだけの親の下限は変えない。
        blocks = item["blocks"]
        sides = item["sides"]
        least = self.natural_width(blocks, 0, 0, item["neutral"], True)
        block = blocks[0][4]
        if isinstance(block, Table) and own_frame(block.style) is item["neutral"]:
            return max(sides, min(width, least + sides))
        return min(width, least) + sides

    def place_flex(self, container, entries, index, x, width, y, out, bold, budget):
        # 段6bh: display:flex の限定対応。直接の子を flex アイテムとして並べる。アイテムの中身は
        # 表のセルと同様に独立した配置領域として置き、主軸の位置と大きさ（flex-basis・grow・shrink・
        # gap・justify-content・wrap）は先に決める。交差軸の位置揃えは描画位置だけを動かす。
        spec = container.flex
        scale = self.zoom // 100
        unit = 16 * scale
        groups, absolute = self.flex_groups(entries, index)

        def horizontal(frame):
            if frame is None:
                return 0
            box = Box(frame.edges, width, unit, scale)
            return box.inset[1] + box.inset[3]

        def vertical(frame):
            if frame is None:
                return 0
            box = Box(frame.edges, width, unit, scale)
            return box.inset[0] + box.inset[2]

        def vertical_margin(frame):
            # border-box の flex-basis は外寸（枠線・padding を含む）。上下の margin は含まれないので別に足す。
            if frame is None:
                return 0
            box = Box(frame.edges, width, unit, scale)
            return box.margin[0] + box.margin[2]

        def horizontal_margin(frame):
            if frame is None:
                return 0
            box = Box(frame.edges, width, unit, scale)
            return box.margin[1] + box.margin[3]

        row_gap = max(0, pixels(spec.row_gap, width, scale))
        column_gap = max(0, pixels(spec.column_gap, width, scale))
        if isinstance(spec.row_gap, tuple) and spec.row_gap[1] and not isinstance(spec.row_gap, Relative):
            row_gap = 0
        items = []
        for frame, group, _ in groups[:MAX_FLEX_ITEMS]:
            info = frame.item if frame is not None and frame.item else FlexItem(0, 0.0, 1.0, None, None)
            neutral = (frame._replace(widths=(None, None, None), float=None, clear=None, item=None, intrinsic=None)
                       if frame is not None else
                       Frame(EMPTY_EDGES, (None, None, None), (None, None, None), False, None))
            if (frame is not None and frame.ratio and spec.direction.startswith("column") and info.basis is not None
                    and frame.widths[0] is None and not (frame.intrinsic and frame.intrinsic.kind)
                    and (info.align or spec.align) in ("stretch", "normal")
                    and frame.heights[0] is None):
                # 段6cr: 列方向で幅が stretch で確定する比率つきアイテムは、高さを比率ではなく flex-basis から決める
                # （内容が大きければ内容の高さ）。比率の高さを使わないよう、中身の枠の比率を外す。
                neutral = neutral._replace(ratio=None)
            blocks = [self.rebase_entry(e, index + 1, neutral, frame is not None) for e in group]
            # 段6dc: 内在寸法（width / min-width / max-width のキーワード）は、コンテナの内容幅を基準に内容幅へ変換する。
            frame = item_frame(frame, width, scale, unit,
                               lambda least, blocks=blocks, neutral=neutral: self.natural_width(blocks, 0, 0, neutral, least))
            items.append(dict(frame=frame, neutral=neutral, blocks=blocks, info=info,
                              sides=horizontal(frame), vsides=vertical(frame), vmargin=vertical_margin(frame),
                              hmargin=horizontal_margin(frame)))
        rest = []
        for frame, group, _ in groups[MAX_FLEX_ITEMS:]:
            neutral = (frame._replace(widths=(None, None, None), float=None, clear=None, item=None, intrinsic=None)
                       if frame is not None else
                       Frame(EMPTY_EDGES, (None, None, None), (None, None, None), False, None))
            rest.append(dict(frame=frame, neutral=neutral,
                             blocks=[self.rebase_entry(e, index + 1, neutral, frame is not None) for e in group],
                             info=FlexItem(0, 0.0, 1.0, None, None), sides=horizontal(frame)))
        items.sort(key=lambda item: item["info"].order)
        reverse = spec.direction.endswith("reverse")
        column = spec.direction.startswith("column")
        if reverse and column:
            items.reverse()
        justify = spec.justify
        if justify in ("normal", "stretch"):
            justify = "start"
        if justify in ("left", "right", "safe-left", "safe-right"):
            # left / right は物理方向。主軸の始端・終端へ読み替える（列方向では始端）。
            # 段6dn: safe 付きは、主軸終端を指す場合だけ safe-end（はみ出すと始端へ寄る）。
            # 主軸始端を指す場合は収まってもはみ出しても始端で、start と同じ。
            if column:
                justify = "start"
            elif reverse:
                justify = {"left": "end", "right": "start", "safe-left": "safe-end", "safe-right": "start"}[justify]
            else:
                justify = {"left": "start", "right": "end", "safe-left": "start", "safe-right": "safe-end"}[justify]
        if column and reverse:
            justify = {"start": "end", "end": "start"}.get(justify, justify)
        flipped = column and reverse
        start_y = y
        base = len(out)
        number = 0
        # 段6bm: wrap-reverse は交差軸の始端と終端を入れ替える（行の積み順・align-items・align-content）。
        flip = spec.wrap == "wrap-reverse"

        def cross(align):
            # 段6do: wrap-reverse では safe-end の始端寄せ先も反対側になる（safe-start）。
            return {"start": "end", "end": "start", "safe-end": "safe-start",
                    "safe-center": "safe-center-flip"}.get(align, align) if flip else align

        def autos(item):
            # アイテムの margin:auto の有無（上・右・下・左）。
            frame = item["frame"]
            return tuple(e.auto for e in frame.edges) if frame is not None else (False,) * 4

        def put(item, ix, iw, iy):
            nonlocal number
            first = len(out)
            bottom = self.place(item["blocks"], ix, iw, iy, out, bold, budget=budget)
            number += 1
            for row in out[first:]:
                if not row.get("fixed"):
                    row.setdefault("copy_line", (base, number, row["y"]))
            return first, bottom

        def snapshot():
            # 仮置き・やり直しのために、place が書き換える状態を控える（段6cq・6cr）。
            return (len(out), number, list(budget) if budget is not None else None, dict(self.anchors),
                    list(self.anchor_order), list(self.headings), self.fixed_count, self.custom_heights,
                    self.box_count, dict(self.subgrids), set(self.marked), self.stretch_budget)

        def restore(state):
            nonlocal number
            del out[state[0]:]
            number = state[1]
            if state[2] is not None:
                budget[:] = state[2]
            self.anchors, self.anchor_order, self.headings = dict(state[3]), list(state[4]), list(state[5])
            (self.fixed_count, self.custom_heights, self.box_count) = state[6:9]
            self.subgrids, self.marked = dict(state[9]), set(state[10])
            self.stretch_budget = state[11]      # 段6es: 破棄した仮置きが使った区切りの予算を戻す

        def natural(item):
            return self.natural_width(item["blocks"], 0, 0, item["neutral"])

        for item in items:
            item["floor"] = self.item_min_outer_width(item, width)

        def limits(item):
            frame = item["frame"]
            if frame is None:
                return 0, float("inf")
            low = pixels(frame.widths[1], width, scale)
            high = pixels(frame.widths[2], width, scale, float("inf"))
            return max(0, low), high

        def cross_clamp(item, size):
            # 段6dc・6dd: 交差軸（横）で stretch するアイテムは、min-width / max-width（内在寸法・通常の長さとも）で
            # 抑える／広げる（min-width が max-width に勝つ。下限がコンテナ幅を超えるときは CSS と同じくはみ出す）。
            if item["frame"] is None:
                return size
            low, high = limits(item)
            # 解決後に負になる calc の max-width は 0 として扱う（max-width:0 と同じく、枠線・padding の外寸が残る）。
            return max(min(size, max(0, high) + item["sides"]), low + item["sides"] if low > 0 else 0)

        def content_size(item, main=True):
            frame, info = item["frame"], item["info"]
            if main and info.basis is not None:
                size = pixels(info.basis, width, scale)
                if info.border_box and not column:
                    # 段6cu: border-box の行方向 flex-basis は外寸（枠線・padding を含む幅。margin は含まない）。
                    size = max(0, size - (item["sides"] - item.get("hmargin", 0)))
            elif (not main and column and info.basis is not None and frame is not None and frame.ratio
                    and frame.widths[0] is None and (container.heights[0] is not None or not (
                        info.basis[1] if isinstance(info.basis, tuple) else True))):
                # 段6cp: 列方向で flex-basis（高さ）と比率があり幅が auto のとき、幅は flex-basis × 比率から決まる
                # （border-box では外寸の比率）。段6do 追補3: 百分率 basis の基準は高さ側（配置）と同じく
                # min-height / max-height を適用した使用高さ。生の height で計算すると、上下限で広がった／
                # 縮んだ高さに幅が追随せず比率が崩れる（flex-grow 0 では幅の再計算経路にも入らない）。
                definite = used_container_height(container, scale) or 0
                size = round(pixels(info.basis, definite, scale) * frame.ratio[0])
                if frame.ratio[1]:
                    size = max(0, size - item["sides"])
            elif frame is not None and frame.widths[0] is not None:
                size = pixels(frame.widths[0], width, scale)
            else:
                size = natural(item)
            low, high = limits(item)
            return max(1, low, min(size, high))

        if column and spec.wrap != "nowrap" and (container.heights[0] is not None
                                                 or container.heights[2] is not None):
            # 段6co: 列方向の折り返し（height が確定しているときだけ）。アイテムを上から積み、列の高さ（height）を
            # 超える手前で次の列（右隣）へ送る。段6cq: 列の幅は列ごと（その列のアイテムの幅の最大値）で、次の列は
            # 前の列の実幅の直後から始まる。余りの横幅は align-content で列へ配り（start/end/center/space-*）、
            # wrap-reverse は列を右から左へ並べる。列ごとの justify-content・flex-grow の配分は行わない。
            # 段6do 追補: 列の高さは上下限（内容依存を含む）を適用した使用高さ。flex-basis の % の
            # 基準は数値の上下限だけを適用した確定高さのままにする。
            definite_h = used_container_height(container, scale)
            sizes = [min(width, content_size(item, False) + item["sides"]) for item in items]

            def column_height(item, ix, iw, iy):
                # アイテムを置いたときの高さ（flex-basis の下限を含む）。仮置きは呼び出し側で取り消す。
                first, bottom = put(item, ix, iw, iy)
                h = bottom - iy
                basis = item["info"].basis
                frame = item["frame"]
                if basis is not None:
                    h = max(h, pixels(basis, definite_h or 0, scale) + (item["vmargin"] if (frame is not None and frame.ratio and frame.ratio[1]) or item["info"].border_box else item["vsides"]))
                return first, bottom, h

            # 1 回目: 仮置きで高さを測る（置いた行・件数・予算は取り消す）。内容の高さ
            # （1 列に積んだ合計）から使用高さを求め、それを列の高さとして振り分ける。
            measured = []
            for item, size in zip(items, sizes):
                state = snapshot()
                _, _, h = column_height(item, x, size, y)
                restore(state)
                measured.append(h)
            content_total = sum(measured) + row_gap * max(0, len(measured) - 1)
            fixed_height = used_container_height(container, scale, content_total)
            columns, current, used = [], [], 0
            for item, size, h in zip(items, sizes, measured):
                if current and used + h > fixed_height:
                    columns.append(current)
                    current, used = [], 0
                current.append((item, size, h))
                used += h + row_gap
            if current:
                columns.append(current)
            widths_of = [max(entry[1] for entry in column) for column in columns]
            total = sum(widths_of) + column_gap * max(0, len(columns) - 1)
            free = width - total
            lead, between = 0, 0.0
            mode = resolve_content_mode(spec.align_content, free)
            if free < 0 and columns:
                lead = overflow_content_lead(mode, free)   # 段6dm: はみ出す列を宣言どおりに配る（列の間隔は保つ）
            if free > 0 and columns:
                count = len(columns)
                if mode == "end":
                    lead = free
                elif mode == "center":
                    lead = free // 2
                elif mode == "between" and count > 1:
                    between = free / (count - 1)
                elif mode == "around":
                    between = free / count
                    lead = round(between / 2)
                elif mode == "evenly":
                    between = free / (count + 1)
                    lead = round(between)
                elif mode == "stretch":
                    # 段6cs: align-content: stretch は余りの横幅を列へ等分して列幅を広げる（normal は先頭寄せのまま）。
                    carried = 0
                    for number_ in range(count):
                        share = int(round(free * (number_ + 1) / count)) - carried
                        widths_of[number_] += share
                        carried += share
            offset = lead
            for number_, (column_items, col_w) in enumerate(zip(columns, widths_of)):
                shift = int(round(between * number_))   # 累積の実数から丸める（誤差を蓄積しない）
                left = x + (width - offset - shift - col_w if flip else offset + shift)
                iy = y
                placed_column = []
                for item, size, _ in column_items:
                    frame = item["frame"]
                    align = cross(item["info"].align or spec.align)
                    a = autos(item)
                    if (align == "stretch" and (frame is None or frame.widths[0] is None)
                            and not (a[1] or a[3])):
                        iw = cross_clamp(item, col_w)
                    else:
                        iw = min(col_w, content_size(item, False) + item["sides"])
                    if a[1] or a[3]:
                        # 段6cq: 列の中の横方向の margin:auto は列の余りを吸収する（stretch より優先）。
                        ix = left + ((col_w - iw) // 2 if a[1] and a[3] else col_w - iw if a[3] else 0)
                    else:
                        ix = left + cross_align_offset(align, col_w - iw)
                    first, bottom, h = column_height(item, ix, iw, iy)
                    placed_column.append([first, len(out), h, bottom - iy, ix, iw, iy])
                    iy = bottom + row_gap
                # 段6cs: 列ごとに flex-grow の余りを配り、justify-content・縦方向の margin:auto で列の中に並べる。
                heights = [p[2] for p in placed_column]
                free_v = fixed_height - sum(heights) - row_gap * max(0, len(heights) - 1)
                grows = [item["info"].grow for item, _, _ in column_items]
                if free_v > 0 and sum(grows) > 0:
                    share = free_v * min(1.0, sum(grows))
                    for p, g in zip(placed_column, grows):
                        p[2] += int(round(share * g / sum(grows)))
                    heights = [p[2] for p in placed_column]
                for (item, _, _), p in zip(column_items, placed_column):
                    if p[2] > p[3] and item["frame"] is not None and item["frame"].heights[0] is None:
                        self.stretch_paint(out, p[0], p[1], item["frame"], p[4], p[5], p[6], p[3], p[2] - p[3], scale, unit)
                positions = (self.auto_positions(heights, max(fixed_height, 0), row_gap,
                                                 [autos(item)[0] for item, _, _ in column_items],
                                                 [autos(item)[2] for item, _, _ in column_items])
                             or self.justify_positions(justify, heights, max(fixed_height, 0), row_gap, True, flipped))
                natural_top = 0
                for p, pos in zip(placed_column, positions):
                    if pos - natural_top:
                        self.move_rows(out, p[0], 0, pos - natural_top, p[1])
                    natural_top += p[3] + row_gap
                offset += col_w + column_gap
            y = y + fixed_height
        elif column:
            # 列方向: 主軸は縦。flex-basis は高さの下限として、flex-grow は height が確定しているときの
            # 余りの配分として扱う。flex-wrap の折り返しと flex-shrink は列方向では行わない。
            overrides = {}
            snap = snapshot()
            for attempt in (0, 1):
                if attempt:
                    restore(snap)
                iy = y
                placed = []
                # flex-basis の % の基準は数値の上下限を適用した確定高さ。justify / grow の
                # 余りは、内容が分かった後で使用高さ（内容依存の上下限を含む）から求める。
                fixed_height = used_container_height(container, scale)
                for item in items:
                    frame = item["frame"]
                    align = cross(item["info"].align or spec.align)
                    a = autos(item)
                    if a[1] or a[3]:
                        # 交差軸（横）の margin:auto は余りを吸収する（stretch・align より優先）。
                        iw = min(width, content_size(item, False) + item["sides"])
                        ix = x + ((width - iw) // 2 if a[1] and a[3] else width - iw if a[3] else 0)
                    elif align == "stretch" and (frame is None or frame.widths[0] is None):
                        iw, ix = cross_clamp(item, width), x
                    else:
                        iw = min(width, overrides.get(id(item), content_size(item, False) + item["sides"]))
                        ix = x + cross_align_offset(align, width - iw)
                    first, bottom = put(item, ix, iw, iy)
                    h = bottom - iy
                    basis = item["info"].basis
                    if basis is not None:
                        h = max(h, pixels(basis, fixed_height or 0, scale) + (item["vmargin"] if (frame is not None and frame.ratio and frame.ratio[1]) or item["info"].border_box else item["vsides"]))
                    placed.append([first, len(out), h, bottom - iy, ix, iw, iy])
                    iy = bottom + row_gap
                natural_total = sum(p[3] for p in placed) + row_gap * max(0, len(placed) - 1)
                heights = [p[2] for p in placed]
                used_h = used_container_height(
                    container, scale, sum(heights) + row_gap * max(0, len(heights) - 1))
                free = used_h - sum(heights) - row_gap * max(0, len(heights) - 1)
                grows = [item["info"].grow for item in items]
                if free > 0 and sum(grows) > 0:
                    share = free * min(1.0, sum(grows))
                    extra = [share * g / sum(grows) for g in grows]
                    for p, e in zip(placed, extra):
                        p[2] += int(round(e))
                    heights = [p[2] for p in placed]
                if attempt:
                    break
                # 段6cr: 列方向で flex-grow により伸びた高さに、幅 auto（stretch でない）の aspect-ratio アイテムの幅が
                # 比率で追随する。伸びた高さが分かった後で、その幅を使ってもう一度置く。
                for item, p in zip(items, placed):
                    frame = item["frame"]
                    if (frame is not None and frame.ratio and frame.widths[0] is None and p[2] > p[3]
                            and item["info"].grow > 0 and item["info"].basis is not None
                            and cross(item["info"].align or spec.align) != "stretch"
                            and not (autos(item)[1] or autos(item)[3])):
                        inner_h = p[2] - item["vmargin"] if frame.ratio[1] else p[2] - item["vsides"]
                        content = round(inner_h * frame.ratio[0])
                        if frame.ratio[1]:
                            content = max(0, content - item["sides"])
                        low, high = limits(item)
                        overrides[id(item)] = max(1, low, min(content, high)) + item["sides"]
                if not overrides:
                    break
            for item, p in zip(items, placed):
                if p[2] > p[3] and item["frame"] is not None and item["frame"].heights[0] is None:
                    self.stretch_paint(out, p[0], p[1], item["frame"], p[4], p[5], p[6], p[3], p[2] - p[3], scale, unit)
            space = used_h
            y = start_y + sum(heights) + row_gap * max(0, len(heights) - 1)
            if placed:
                # 主軸（縦）の margin:auto は、flex-grow で配った後の余りを吸収する（justify-content より優先）。
                positions = (self.auto_positions(heights, max(space, 0), row_gap,
                                                 [autos(item)[0] for item in items],
                                                 [autos(item)[2] for item in items])
                             or self.justify_positions(justify, heights, max(space, 0), row_gap, True, flipped))
                natural_top = 0
                for p, pos in zip(placed, positions):
                    self.move_rows(out, p[0], 0, pos - natural_top, p[1])
                    natural_top += p[3] + row_gap
        else:
            multi = spec.wrap != "nowrap"
            lines = self.flex_lines(items, width, column_gap, multi, unit, content_size, limits)
            if flip:
                lines.reverse()
            records = []
            for line in lines:
                sizes = self.flex_sizes(line, width, column_gap, unit, content_size, limits)
                # 主軸（横）の margin:auto は、flex-grow の後の余りを吸収する（justify-content より優先）。
                starts = [autos(item)[1 if reverse else 3] for item in line]
                ends = [autos(item)[3 if reverse else 1] for item in line]
                positions = (self.auto_positions(sizes, width, column_gap, starts, ends)
                             or self.justify_positions(justify, sizes, width, column_gap, True))
                placed = []
                for item, size, pos in zip(line, sizes, positions):
                    ix = x + (width - pos - size if reverse else pos)
                    first, bottom = put(item, ix, size, y)
                    placed.append((item, first, len(out), bottom - y, ix, size))
                line_h = max([h for *_, h, _, _ in placed] + [0])
                records.append([placed, line_h, y])
                y += line_h + row_gap
            if lines:
                y -= row_gap
            # 段6do 追補: 配置に使う高さは、内容の高さ（行の合計）に上下限（内容依存を
            # 含む）を適用した使用高さ。1 行だけのコンテナ（折り返さない、または
            # align-content が normal / stretch）では行の高さを使用高さまで広げる。
            content_total = sum(r[1] for r in records) + row_gap * max(0, len(records) - 1)
            used_h = used_container_height(container, scale, content_total)
            if len(records) == 1 and (not multi or spec.align_content in ("normal", "stretch")):
                records[0][1] = max(records[0][1], used_h)
                y = start_y + records[0][1]
            # 段6bm: 折り返すコンテナでは、使用高さの余りを align-content で行へ配る。
            extras, lead, between = [0] * len(records), 0, 0.0
            if multi and records:
                total = sum(r[1] for r in records) + row_gap * (len(records) - 1)
                free = used_h - total
                if free < 0:
                    # 段6dm: はみ出す行を宣言どおりに配る（行の間隔は保つ）。
                    lead = overflow_content_lead(cross(resolve_content_mode(spec.align_content, free)), free)
                if free > 0:
                    mode = cross(resolve_content_mode(spec.align_content, free))
                    count = len(records)
                    if mode in ("normal", "stretch"):
                        carried = 0
                        for i in range(count):
                            share = int(round(free * (i + 1) / count)) - carried
                            extras[i] = share
                            carried += share
                    elif mode == "end":
                        lead = free
                    elif mode == "center":
                        lead = free // 2
                    elif mode == "between" and count > 1:
                        between = free / (count - 1)
                    elif mode == "around":
                        between = free / count
                        lead = round(between / 2)
                    elif mode == "evenly":
                        between = free / (count + 1)
                        lead = round(between)
                    y = start_y + used_h
            shift = lead
            for line_number, (placed, line_h, top) in enumerate(records):
                new_h = line_h + extras[line_number]
                for item, first, stop, h, ix, size in placed:
                    align = cross(item["info"].align or spec.align)
                    a = autos(item)
                    delta = new_h - h
                    dy = 0
                    if a[0] or a[2]:
                        # 交差軸（縦）の margin:auto は余りを吸収する（align-items・stretch より優先）。
                        if delta > 0:
                            dy = delta // 2 if a[0] and a[2] else delta if a[0] else 0
                    elif align in ("center", "end", "safe-center", "safe-end", "safe-start", "safe-center-flip"):
                        # 段6do: 折り返さない1行では行の高さがアイテムに合わせて伸びるため、
                        # はみ出しはコンテナの使用高さとの差で見る（後続の流れの高さは変えない）。
                        align_delta = used_h - h if not multi and len(records) == 1 else delta
                        dy = cross_align_offset(align, align_delta)
                    elif (delta > 0 and align == "stretch" and item["frame"] is not None
                          and item["frame"].heights[0] is None):
                        self.stretch_paint(out, first, stop, item["frame"], ix, size, top, h, delta, scale, unit)
                    if dy or shift:
                        self.move_rows(out, first, 0, dy + shift, stop)
                shift += extras[line_number] + int(round(between))
        # 上限を超えたアイテムは通常の流れのように縦に積む。
        for item in rest:
            if y > start_y:
                y += row_gap
            _, y = put(item, x, width, y)
        # 絶対・固定配置の子はアイテムにせず、コンテナの内容領域を包含ブロックとして置く。
        for frame, group in absolute:
            blocks = [self.rebase_entry(e, index + 1, frame, True) for e in group]
            self.place(blocks, x, width, start_y, out, bold, budget=budget)
        return y

    @staticmethod
    def subgrid_context(cell, widths, col_lines, row_lines, column_gap, row_gap):
        # 親 grid がアイテム（subgrid）へ渡す、跨ぐトラックの列幅・本数・各線の名前（領域の暗黙の名前を含む）・間隔。
        row, col, rows, cols = cell

        def names_at(lines, first, count):
            found = [[] for _ in range(count + 1)]
            for name, numbers in sorted(lines.items()):
                for number in numbers:
                    if first + 1 <= number <= first + count + 1:
                        found[number - first - 1].append(name)
            return tuple(tuple(group) for group in found)

        return {"columns": tuple(widths[col:col + cols]), "rows": rows, "column_gap": column_gap, "row_gap": row_gap,
                "column_names": names_at(col_lines, col, cols), "row_names": names_at(row_lines, row, rows)}

    def place_grid(self, container, entries, index, x, width, y, out, bold, budget):
        # 段6bi: display:grid の限定対応。直接の子を grid アイテムとして格子に置く。列の幅は先に決め
        # （長さ・%・fr・auto）、行の高さは中身で決める。アイテム内は place_flex と同じく独立した配置領域。
        # セル内の位置揃え（align / justify）と行の余りの配分は、描画位置だけを動かす。
        spec = container.flex
        scale = self.zoom // 100
        unit = 16 * scale
        groups, absolute = self.flex_groups(entries, index)

        def horizontal(frame):
            if frame is None:
                return 0
            box = Box(frame.edges, width, unit, scale)
            return box.inset[1] + box.inset[3]

        def make(frame, group):
            neutral = (frame._replace(widths=(None, None, None), float=None, clear=None, item=None, intrinsic=None)
                       if frame is not None else
                       Frame(EMPTY_EDGES, (None, None, None), (None, None, None), False, None))
            info = frame.item if frame is not None and isinstance(frame.item, GridItem) else \
                GridItem(0, None, None, None, None, None, None)
            return dict(frame=frame, neutral=neutral, info=info, sides=horizontal(frame),
                        blocks=[self.rebase_entry(e, index + 1, neutral, frame is not None) for e in group])

        items = [make(frame, group) for frame, group, _ in groups[:MAX_GRID_ITEMS]]
        rest = [make(frame, group) for frame, group, _ in groups[MAX_GRID_ITEMS:]]
        items.sort(key=lambda item: item["info"].order)
        row_gap = 0 if (isinstance(spec.row_gap, tuple) and spec.row_gap[1] and not isinstance(spec.row_gap, Relative)) \
            else max(0, pixels(spec.row_gap, width, scale))
        column_gap = max(0, pixels(spec.column_gap, width, scale))
        start_y = y
        base = len(out)
        number = 0

        def put(item, ix, iw, iy):
            nonlocal number
            first = len(out)
            bottom = self.place(item["blocks"], ix, iw, iy, out, bold, budget=budget)
            number += 1
            for row in out[first:]:
                if not row.get("fixed"):
                    row.setdefault("copy_line", (base, number, row["y"]))
            return first, bottom

        # --- 自動配置（grid-auto-flow: row/column + dense、領域名・個別指定・負行番号・暗黙トラック対応）---
        area_rows = spec.areas[0] if spec.areas else 0
        area_cols = spec.areas[1] if spec.areas else 0
        area_map_entries = spec.areas[2] if spec.areas else ()
        area_map = {name: (r0, rn, c0, cn) for name, r0, rn, c0, cn in area_map_entries}
        spec_auto_columns = concrete_tracks(spec.auto_columns, width, scale)
        # 段6bn: subgrid は親 grid が配置の直前に渡した、跨ぐトラックの寸法・行名・間隔を引き継ぐ。
        # 親が grid でないなど引き継げないときは `none` と同じ。
        sub = self.subgrids.pop(id(container), None)
        col_sub = isinstance(spec.columns, Subgrid)
        row_sub = isinstance(spec.rows, Subgrid)
        if col_sub and sub:
            column_gap = sub["column_gap"]
            expanded_cols, col_fit_indices = [("len", w / scale) for w in sub["columns"]], set()
            col_names = tuple(_merge_names(own, inherited) for own, inherited in itertools.zip_longest(
                spec.columns.names, sub["column_names"], fillvalue=()))
        else:
            expanded_cols, col_fit_indices, col_names = expand_grid_tracks(
                concrete_tracks(() if col_sub else spec.columns, width, scale), width, column_gap, scale)
        explicit_col_count = min(MAX_GRID_TRACKS, max(len(expanded_cols), area_cols))
        auto_cols = spec_auto_columns or (("auto",),)
        columns = list(expanded_cols)
        if area_cols > len(columns):
            for idx in range(len(columns), explicit_col_count):
                columns.append(auto_cols[(idx - len(expanded_cols)) % len(auto_cols)] if spec_auto_columns else ("auto",))
        if not columns:
            columns = [auto_cols[0]]

        definite = used_container_height(container, scale)
        if row_sub and sub:
            # 行は親の行の数と行名を引き継ぐ。高さは親の行と共有せず、これまでどおり中身で決める。
            row_gap = sub["row_gap"]
            rows_spec, row_fit_indices = [("auto",)] * sub["rows"], set()
            row_names = tuple(_merge_names(own, inherited) for own, inherited in itertools.zip_longest(
                spec.rows.names, sub["row_names"], fillvalue=()))
        else:
            rows_spec, row_fit_indices, row_names = expand_grid_tracks(
                concrete_tracks(() if row_sub else spec.rows, definite, scale), definite, row_gap, scale)
        explicit_row_count = min(MAX_GRID_TRACKS, max(len(rows_spec), area_rows))
        auto_rows = concrete_tracks(spec.auto_rows, definite, scale) or (("auto",),)

        flow_dir, is_dense = spec.auto_flow
        allow_implicit_cols = (flow_dir == "column") or bool(spec_auto_columns)
        neg_col_base = max(1, explicit_col_count)
        neg_row_base = max(1, explicit_row_count)
        col_limit = MAX_GRID_TRACKS if allow_implicit_cols else len(columns)
        taken = set()

        def free(row, col, rows, cols):
            return all((r, c) not in taken for r in range(row, row + rows) for c in range(col, col + cols))

        def claim(item, row, col, rows, cols):
            row = max(0, min(row, MAX_GRID_TRACKS - 1))
            col = max(0, min(col, MAX_GRID_TRACKS - 1))
            rows = max(1, min(rows, MAX_GRID_TRACKS - row))
            cols = max(1, min(cols, MAX_GRID_TRACKS - col))
            for r in range(row, row + rows):
                for c in range(col, col + cols):
                    taken.add((r, c))
            item["cell"] = (row, col, rows, cols)

        def resolve_line_num(num, neg_base):
            line = neg_base + 2 + num if num < 0 else num
            return max(1, min(MAX_GRID_TRACKS + 1, line))

        def line_map(names, count, is_col):
            # 名前 -> 線番号（1 起点、昇順）。領域は `<名>-start` `<名>-end` を暗黙の名前として足す。
            found = {}
            for idx, group in enumerate(names or ()):
                if idx + 1 <= MAX_GRID_TRACKS + 1:
                    for ident in group:
                        found.setdefault(ident, []).append(idx + 1)
            for aname, r0_, rn_, c0_, cn_ in area_map_entries:
                a0, an = (c0_, cn_) if is_col else (r0_, rn_)
                found.setdefault(aname + "-start", []).append(a0)
                found.setdefault(aname + "-end", []).append(a0 + an)
            return {key: sorted(set(nums)) for key, nums in found.items()}

        col_lines = line_map(col_names, explicit_col_count, True)
        row_lines = line_map(row_names, explicit_row_count, False)

        def named_line(lines, spec_, is_start):
            # 名前の指定を線番号へ。整数なしの名前は先に `<名>-start`（終端側は `<名>-end`）の暗黙の線を探し、
            # なければ同名の線の最初。整数つきは同名の線の n 番目（負は後ろから）。見つからなければ None（auto 扱い）。
            _, ident, n = spec_
            nums = None
            if n == 1:
                nums = lines.get(ident + ("-start" if is_start else "-end"))
            if not nums:
                nums = lines.get(ident)
            if not nums:
                return None
            if n > 0:
                return nums[n - 1] if n <= len(nums) else None
            return nums[n] if -n <= len(nums) else None

        def resolve_axis(start_spec, end_spec, is_col):
            neg_base = neg_col_base if is_col else neg_row_base
            lines = col_lines if is_col else row_lines
            # 領域名が見つからないときは、同名の線として引き直す（領域が先、線は後）。
            if start_spec is not None and start_spec[0] == "area" and start_spec[1] not in area_map:
                start_spec = ("name", start_spec[1], 1)
            if end_spec is not None and end_spec[0] == "area" and end_spec[1] not in area_map:
                end_spec = ("name", end_spec[1], 1)
            # 領域名指定が片側だけ残った場合も対応する線へ展開する。
            if start_spec is not None and start_spec[0] == "area":
                area = area_map.get(start_spec[1])
                if area is None:
                    start_spec = None
                else:
                    a0, an = (area[2], area[3]) if is_col else (area[0], area[1])
                    if end_spec is not None and end_spec[0] == "area" and end_spec[1] == start_spec[1]:
                        return (a0, an)
                    start_spec = ("line", a0)
            if end_spec is not None and end_spec[0] == "area":
                area = area_map.get(end_spec[1])
                if area is None:
                    end_spec = None
                else:
                    a0, an = (area[2], area[3]) if is_col else (area[0], area[1])
                    end_spec = ("line", a0 + an)
            # 名前つきの指定を線番号・span へ直す。
            if start_spec is not None and start_spec[0] == "name":
                num = named_line(lines, start_spec, True)
                start_spec = ("line", num) if num is not None else None
            if end_spec is not None and end_spec[0] == "name":
                num = named_line(lines, end_spec, False)
                end_spec = ("line", num) if num is not None else None
            if start_spec is not None and start_spec[0] == "spanname":
                _, ident, k = start_spec
                start_spec = ("span", k)
                if end_spec is not None and end_spec[0] == "line":
                    e_num = resolve_line_num(end_spec[1], neg_base)
                    before = [n for n in lines.get(ident, ()) if n < e_num]
                    if len(before) >= k:
                        start_spec = ("span", e_num - before[-k])
            if end_spec is not None and end_spec[0] == "spanname":
                _, ident, k = end_spec
                end_spec = ("span", k)
                if start_spec is not None and start_spec[0] == "line":
                    s_num = resolve_line_num(start_spec[1], neg_base)
                    after = [n for n in lines.get(ident, ()) if n > s_num]
                    if len(after) >= k:
                        end_spec = ("span", after[k - 1] - s_num)
            sk = start_spec[0] if start_spec is not None else None
            ek = end_spec[0] if end_spec is not None else None
            if sk == "line" and ek == "line":
                s = resolve_line_num(start_spec[1], neg_base)
                e = resolve_line_num(end_spec[1], neg_base)
                if e < s:
                    s, e = e, s
                span = 1 if e == s else e - s
                return (s, span)
            if sk == "line" and ek == "span":
                return (resolve_line_num(start_spec[1], neg_base), end_spec[1])
            if sk == "line" and ek is None:
                return (resolve_line_num(start_spec[1], neg_base), 1)
            if sk == "span" and ek == "line":
                e = resolve_line_num(end_spec[1], neg_base)
                s = max(1, e - start_spec[1])
                return (s, max(1, e - s))
            if sk is None and ek == "line":
                e = resolve_line_num(end_spec[1], neg_base)
                return (max(1, e - 1), 1)
            if sk == "span":
                return (None, start_spec[1])
            if ek == "span":
                return (None, end_spec[1])
            return (None, 1)

        def spans(item):
            info = item["info"]
            c0, cl = resolve_axis(info.col_start, info.col_end, True)
            r0, rl = resolve_axis(info.row_start, info.row_end, False)
            if not allow_implicit_cols:
                cols = max(1, min(cl, col_limit))
                c0 = None if c0 is None else max(1, min(c0, col_limit - cols + 1))
            else:
                if c0 is not None:
                    c0 = max(1, min(c0, MAX_GRID_TRACKS))
                    cols = max(1, min(cl, MAX_GRID_TRACKS - c0 + 1))
                else:
                    cols = max(1, min(cl, MAX_GRID_TRACKS))
            if r0 is not None:
                r0 = max(1, min(r0, MAX_GRID_TRACKS))
                rows = max(1, min(rl, MAX_GRID_TRACKS - r0 + 1))
            else:
                rows = max(1, min(rl, MAX_GRID_TRACKS))
            return c0, cols, r0, rows

        pending = []
        for item in items:
            c0, cols, r0, rows = spans(item)
            if c0 is not None and r0 is not None:
                claim(item, r0 - 1, c0 - 1, rows, cols)
            else:
                pending.append((item, c0, cols, r0, rows))

        if flow_dir == "row":
            placed_max_c = max([it["cell"][1] + it["cell"][3] for it in items if "cell" in it] + [0])
            row_col_limit = min(MAX_GRID_TRACKS, max(len(columns), placed_max_c))
            rest_pending = []
            for item, c0, cols, r0, rows in pending:
                if r0 is not None:
                    limit_c = max(row_col_limit, cols)
                    col = next((c for c in range(limit_c - cols + 1) if free(r0 - 1, c, rows, cols)), 0)
                    claim(item, r0 - 1, col, rows, cols)
                    row_col_limit = max(row_col_limit, min(MAX_GRID_TRACKS, col + cols))
                else:
                    rest_pending.append((item, c0, cols, rows))
            cursor_row = cursor_col = 0
            for item, c0, cols, rows in rest_pending:
                limit_c = min(MAX_GRID_TRACKS, max(row_col_limit, (c0 - 1 + cols) if c0 is not None else cols))
                if is_dense:
                    cursor_row = 0
                    cursor_col = 0 if c0 is None else c0 - 1
                else:
                    if c0 is not None and c0 - 1 < cursor_col:
                        cursor_row += 1
                    if c0 is not None:
                        cursor_col = c0 - 1
                placed_ok = False
                while cursor_row + rows <= MAX_GRID_TRACKS:
                    if cursor_col + cols > limit_c:
                        cursor_row, cursor_col = cursor_row + 1, 0 if c0 is None else c0 - 1
                        continue
                    if free(cursor_row, cursor_col, rows, cols):
                        placed_ok = True
                        break
                    if c0 is None:
                        cursor_col += 1
                    else:
                        cursor_row += 1
                if not placed_ok:
                    cursor_row = max(0, MAX_GRID_TRACKS - rows)
                    cursor_col = 0 if c0 is None else min(c0 - 1, MAX_GRID_TRACKS - cols)
                claim(item, cursor_row, cursor_col, rows, cols)
                row_col_limit = max(row_col_limit, min(MAX_GRID_TRACKS, cursor_col + cols))
                if not is_dense:
                    cursor_col += cols
        else:
            # column フロー: 1列の行数は明示行数と既配置最大行数の大きい方（最低1行、上限 MAX_GRID_TRACKS）。
            placed_max_r = max([it["cell"][0] + it["cell"][2] for it in items if "cell" in it] + [0])
            flow_rows = max(1, min(MAX_GRID_TRACKS, max(explicit_row_count, placed_max_r)))
            rest_pending = []
            for item, c0, cols, r0, rows in pending:
                if c0 is not None:
                    row = next((r for r in range(MAX_GRID_TRACKS - rows + 1) if free(r, c0 - 1, rows, cols)),
                               max(0, MAX_GRID_TRACKS - rows))
                    claim(item, row, c0 - 1, rows, cols)
                    flow_rows = max(flow_rows, min(MAX_GRID_TRACKS, row + rows))
                else:
                    rest_pending.append((item, cols, r0, rows))
            cursor_col = cursor_row = 0
            for item, cols, r0, rows in rest_pending:
                row_limit = max(flow_rows, (r0 - 1 + rows) if r0 is not None else rows)
                row_limit = min(MAX_GRID_TRACKS, row_limit)
                if is_dense:
                    cursor_col = 0
                    cursor_row = 0 if r0 is None else r0 - 1
                else:
                    if r0 is not None and r0 - 1 < cursor_row:
                        cursor_col += 1
                    if r0 is not None:
                        cursor_row = r0 - 1
                placed_ok = False
                while cursor_col + cols <= MAX_GRID_TRACKS:
                    if cursor_row + rows > row_limit:
                        cursor_col, cursor_row = cursor_col + 1, 0 if r0 is None else r0 - 1
                        continue
                    if free(cursor_row, cursor_col, rows, cols):
                        placed_ok = True
                        break
                    if r0 is None:
                        cursor_row += 1
                    else:
                        cursor_col += 1
                if not placed_ok:
                    cursor_col = max(0, MAX_GRID_TRACKS - cols)
                    cursor_row = 0 if r0 is None else min(r0 - 1, MAX_GRID_TRACKS - rows)
                claim(item, cursor_row, cursor_col, rows, cols)
                if not is_dense:
                    cursor_row += rows

        # 暗黙列を grid-auto-columns で補完（MAX_GRID_TRACKS で切り詰め）。
        needed_cols = max([c + m for _, c, _, m in (item["cell"] for item in items)] + [len(columns)])
        needed_cols = min(MAX_GRID_TRACKS, needed_cols)
        if needed_cols > len(columns):
            base_explicit = len(expanded_cols) if spec_auto_columns else explicit_col_count
            for idx in range(len(columns), needed_cols):
                columns.append(auto_cols[(idx - base_explicit) % len(auto_cols)])
        count = len(columns)
        row_count = min(MAX_GRID_TRACKS, max([r + n for r, c, n, m in (item["cell"] for item in items)] + [0]))

        # --- 列の幅（auto-fit の空列は畳み、minmax・fr・auto・justify-content を解決する）---
        used_cols = set()
        for item in items:
            _, c, _, cols = item["cell"]
            used_cols.update(range(c, c + cols))
        collapsed_cols = col_fit_indices - used_cols
        active_cols = [i for i in range(count) if i not in collapsed_cols]

        def specified(item, size):
            # 段6dp: 列トラックへ寄与する外寸は、アイテムの width・min-width・max-width（通常の長さ。% と内在寸法
            # キーワードはトラック寸法の算出時には基準がないので数えない）で決める。width があれば内容の幅に代わり、
            # min-width が max-width に勝つ。
            frame = item["frame"]
            if frame is None or frame.intrinsic:
                return size

            def length(spec):
                return None if spec is None or percent_spec(spec) else max(0, pixels(spec, 0, scale))

            sides = item["sides"]
            if (fixed := length(frame.widths[0])) is not None:
                size = fixed + sides
            if (high := length(frame.widths[2])) is not None:
                size = min(size, high + sides)
            if (low := length(frame.widths[1])) is not None:
                size = max(size, low + sides)
            return size

        def natural(item):
            return specified(item, self.natural_width(item["blocks"], 0, 0, item["neutral"]) + item["sides"])

        def floor(item):
            return specified(item, self.item_min_outer_width(item, width))

        sizes = [0.0] * count
        mins = [0.0] * count
        maxs = [None] * count
        fr = [0.0] * count
        auto_grow = [False] * count
        for number_, track in enumerate(columns):
            if number_ in collapsed_cols:
                maxs[number_] = 0.0
                continue
            narrow = [item for item in items if item["cell"][1] == number_ and item["cell"][3] == 1]
            if track[0] == "len":
                sizes[number_] = mins[number_] = maxs[number_] = round(track[1] * scale)
            elif track[0] == "pct":
                sizes[number_] = mins[number_] = maxs[number_] = round(width * track[1] / 100)
            elif track[0] == "auto":
                mins[number_] = max([floor(item) for item in narrow] + [0])
                sizes[number_] = max([natural(item) for item in narrow] + [0])
                auto_grow[number_] = True
            elif track[0] == "fr":
                # 段6dq: fr 列の自動最小値は、内容の最小幅に加えてアイテムの指定幅・min-width・max-width も数える。
                mins[number_] = max([floor(item) for item in narrow] + [0])
                fr[number_] = track[1]
                sizes[number_] = mins[number_] if track[1] == 0 else 0.0
            elif track[0] == "min-content":
                # 段6bl: 中身の最小幅（折り返せる限り縮めた幅）。伸びない。
                sizes[number_] = mins[number_] = max([floor(item) for item in narrow] + [0])
            elif track[0] == "max-content":
                # 段6bl: 中身の自然な幅。伸びないが、足りないときは最小幅まで縮む。
                mins[number_] = max([floor(item) for item in narrow] + [0])
                sizes[number_] = max([natural(item) for item in narrow] + [0])
            elif track[0] == "fit-content":
                # 段6bl: min(max-content, max(min-content, 上限))。伸びない。
                limit = track[1]
                limit_v = round(limit[1] * scale) if limit[0] == "len" else round(width * limit[1] / 100)
                mins[number_] = max([floor(item) for item in narrow] + [0])
                nat_v = max([natural(item) for item in narrow] + [0])
                sizes[number_] = min(nat_v, max(mins[number_], limit_v))
            elif track[0] == "minmax" and track[2][0] == "fit-content":
                # 段6cq: minmax(<下限>, fit-content(<上限>)): max(下限, min(max-content, max(min-content, 上限)))。伸びない。
                lo, limit = track[1], track[2][1]
                lo_v = round(lo[1] * scale) if lo[0] == "len" else round(width * lo[1] / 100)
                limit_v = round(limit[1] * scale) if limit[0] == "len" else round(width * limit[1] / 100)
                c_min = max([floor(item) for item in narrow] + [0])
                c_nat = max([natural(item) for item in narrow] + [0])
                mins[number_] = lo_v
                sizes[number_] = max(lo_v, min(c_nat, max(c_min, limit_v)))
            elif track[0] == "minmax":
                lo, hi = track[1], track[2]
                lo_in = lo[0] in ("auto", "min-content", "max-content")
                # 段6dq: 下限が自動（auto・min-content・max-content）の fr 列も指定幅を数える。明示した下限（長さ・%）は数えない。
                c_min = max([floor(item) for item in narrow] + [0]) if (lo_in or hi[0] == "min-content") else 0
                c_nat = max([natural(item) for item in narrow] + [0]) if (
                    lo[0] in ("auto", "max-content") or hi[0] in ("auto", "max-content")) else 0
                lo_v = (round(lo[1] * scale) if lo[0] == "len" else
                        round(width * lo[1] / 100) if lo[0] == "pct" else
                        c_nat if lo[0] == "max-content" else c_min)
                mins[number_] = lo_v
                if hi[0] == "fr":
                    fr[number_] = hi[1]
                    sizes[number_] = lo_v if hi[1] == 0 else 0.0
                elif hi[0] in ("len", "pct", "min-content", "max-content"):
                    hi_v = max(lo_v, round(hi[1] * scale) if hi[0] == "len" else
                               round(width * hi[1] / 100) if hi[0] == "pct" else
                               c_min if hi[0] == "min-content" else c_nat)
                    maxs[number_] = hi_v
                    sizes[number_] = min(hi_v, max(lo_v, c_nat)) if lo_in else lo_v
                else:
                    sizes[number_] = max(lo_v, c_nat)
                    auto_grow[number_] = True
        room = width - column_gap * max(0, len(active_cols) - 1)
        for _ in range(count + 1):
            growable = [i for i in active_cols if maxs[i] is not None and sizes[i] < maxs[i]]
            avail = room - sum(sizes[i] if fr[i] == 0 else mins[i] for i in active_cols)
            if not growable or avail <= 0:
                break
            share = avail / len(growable)
            capped = [i for i in growable if sizes[i] + share >= maxs[i]]
            if not capped:
                for i in growable:
                    sizes[i] += share
                break
            for i in capped:
                sizes[i] = maxs[i]
        if sum(fr) > 0:
            fixed = sum(sizes[i] for i in active_cols if fr[i] == 0)
            frozen = set()
            for _ in range(count + 1):
                active = [i for i in active_cols if fr[i] > 0 and i not in frozen]
                left = room - fixed - sum(mins[i] for i in frozen)
                total = sum(fr[i] for i in active)
                if not active or total <= 0:
                    break
                low = [i for i in active if left * fr[i] / total < mins[i]]
                if not low:
                    for i in active:
                        sizes[i] = max(0.0, left) * fr[i] / total
                    break
                for i in low:
                    frozen.add(i)
                    sizes[i] = mins[i]
        else:
            autos = [i for i in active_cols if auto_grow[i]]
            extra = room - sum(sizes[i] for i in active_cols)
            if autos and extra > 0 and spec.justify_content in ("normal", "stretch"):
                for i in autos:
                    sizes[i] += extra / len(autos)
            elif extra < 0:
                shrinkable = [i for i in active_cols if sizes[i] > mins[i]]
                give = [sizes[i] - mins[i] for i in shrinkable]
                if sum(give) > 0:
                    cut = min(-extra, sum(give))
                    for i, g in zip(shrinkable, give):
                        sizes[i] -= cut * g / sum(give)
        widths_, carried = [], 0.0
        for size in sizes:
            carried += size
            widths_.append(max(0, int(round(carried)) - sum(widths_)))
        # 段6dl: grid の content 分布もはみ出し配置（center・end は両側・終端側、safe は始端、between は始端、around・evenly は中央）
        jc_mode = {"left": "start", "right": "end"}.get(spec.justify_content, spec.justify_content)
        active_widths = [widths_[i] for i in active_cols]
        active_pos = self.justify_positions(jc_mode, active_widths, width, column_gap, True) if active_cols else []
        pos_map = dict(zip(active_cols, active_pos))
        lefts = []
        last_right = x
        for i in range(count):
            if i in pos_map:
                left = x + pos_map[i]
                lefts.append(left)
                last_right = left + widths_[i]
            else:
                lefts.append(last_right)

        # --- 行の配置（高さは中身で決め、確定した height があれば minmax・fr・auto・align-content を配る）---
        used_rows = set()
        for item in items:
            r0, _, n, _ = item["cell"]
            used_rows.update(range(r0, r0 + n))
        collapsed_rows = {r for r in row_fit_indices if r < row_count and r not in used_rows}
        active_rows = [r for r in range(row_count) if r not in collapsed_rows]
        heights = [0] * row_count
        row_maxs = [None] * row_count
        row_frs = [0.0] * row_count
        row_auto = [False] * row_count
        tops = [0] * row_count
        placed = []
        by_row = {}
        for item in items:
            by_row.setdefault(item["cell"][0], []).append(item)
        cursor = start_y
        for r in range(row_count):
            tops[r] = cursor
            track = rows_spec[r] if r < len(rows_spec) else auto_rows[(r - len(rows_spec)) % len(auto_rows)]
            for item in sorted(by_row.get(r, []), key=lambda it: it["cell"][1]):
                _, col, _, cols = item["cell"]
                cell_w = max(0, lefts[col + cols - 1] + widths_[col + cols - 1] - lefts[col])
                frame = item["frame"]
                intrinsic = frame is not None and bool(frame.intrinsic)
                if intrinsic:
                    # 段6dc: 内在寸法はアイテムが占めるセル（トラック／領域）の幅を基準に内容幅へ変換する。
                    frame = item_frame(frame, cell_w, scale, unit,
                                       lambda least, item=item: self.natural_width(item["blocks"], 0, 0, item["neutral"], least))
                low, high = 0, float("inf")
                # grid は margin:auto を解釈しない（従来から 0 と同じ）ので、stretch の上下限はそのまま数える。
                if frame is not None:
                    # 段6dd・6de: 上下限（通常の長さを含む）は、stretch するときはセル幅を抑える／広げ、stretch でない揃え
                    # （start・center・end）では内容幅（または width）を抑える／広げる。揃えの位置は上下限を適用した後の幅で決める。
                    if frame.widths[1] is not None:
                        low = max(0, pixels(frame.widths[1], cell_w, scale)) + item["sides"]
                    if frame.widths[2] is not None:
                        high = max(0, pixels(frame.widths[2], cell_w, scale)) + item["sides"]
                align = item["info"].justify or spec.justify
                if align == "stretch" and (frame is None or frame.widths[0] is None):
                    iw, ix = cell_w, lefts[col]
                    iw = max(min(iw, high), low)   # min-width が max-width に勝ち、cell_w を超えるときははみ出す
                else:
                    if frame is not None and frame.widths[0] is not None:
                        size = pixels(frame.widths[0], cell_w - item["sides"], scale) + item["sides"]
                    else:
                        size = natural(item)
                    size = max(min(size, high), low)
                    word = frame.intrinsic if frame is not None else None
                    if word and word.kind == "fit-content" and word.limit is None and frame.widths[0] is not None:
                        # 段6dg: 引数なしの fit-content は利用できる幅（セル幅）で抑えるが、min-content より狭くはならない。
                        # セルが min-content より狭いときは min-content 幅ではみ出す。min-width / max-width は先に適用済み。
                        least = self.natural_width(item["blocks"], 0, 0, item["neutral"], True) + item["sides"]
                        iw = max(1, min(size, max(cell_w, 0)), low)
                        if size > cell_w:
                            iw = max(iw, min(size, least))
                    elif frame is not None and frame.widths[0] is not None and not (
                            word and word.kind == "fit-content" and word.limit is None):
                        # 段6df: 指定幅（max-content・fit-content(<長さ>) を含む）は、セル幅を超えても上下限適用後の幅のまま
                        # CSS と同じくはみ出す。引数なしの fit-content だけは利用できる幅（セル幅）で抑える（段6dc）。
                        iw = max(1, size)
                    else:
                        iw = max(1, min(cell_w, size), low)   # 内容幅はセル幅で抑える。min-width が超えるときははみ出す
                    ix = lefts[col] + {"start": 0, "center": (cell_w - iw) // 2, "end": cell_w - iw, "stretch": 0,
                                       # 段6dj: safe は収まるときだけ中央・終端へ寄せ、はみ出すときは始端に置く。
                                       "safe-center": max(0, (cell_w - iw) // 2), "safe-end": max(0, cell_w - iw)}[align]
                if isinstance(getattr(frame, "flex", None), GridBox) and (
                        isinstance(frame.flex.columns, Subgrid) or isinstance(frame.flex.rows, Subgrid)):
                    self.subgrids[id(item["neutral"])] = self.subgrid_context(
                        item["cell"], widths_, col_lines, row_lines, column_gap, row_gap)
                first, bottom = put(item, ix, iw, cursor)
                self.subgrids.pop(id(item["neutral"]), None)
                placed.append((item, first, len(out), bottom - cursor, ix, iw, cursor))
                item["h"] = bottom - cursor
            if r in collapsed_rows:
                heights[r] = 0
                continue
            # この行で終わるアイテムの高さ（開始行から数えた不足分）で行の高さを決める。
            need = 0
            for item in items:
                r0, _, n, _ = item["cell"]
                if r0 + n - 1 == r and "h" in item:
                    need = max(need, item["h"] - sum(heights[r0:r]) - row_gap * (r - r0))
            if track[0] == "len":
                heights[r] = round(track[1] * scale)
            elif track[0] == "pct" and definite is not None:
                heights[r] = round(definite * track[1] / 100)
            elif track[0] in ("min-content", "max-content"):
                # 段6bl: 行では中身の高さ（折り返し後）。伸びない。
                heights[r] = max(0, need)
            elif track[0] == "fit-content":
                # 段6bl: min(中身の高さ, 上限)。上限の % は高さが確定しているときだけ、確定しなければ中身の高さ。
                limit = track[1]
                if limit[0] == "len":
                    heights[r] = min(max(0, need), round(limit[1] * scale))
                elif definite is not None:
                    heights[r] = min(max(0, need), round(definite * limit[1] / 100))
                else:
                    heights[r] = max(0, need)
            elif track[0] == "fr":
                heights[r] = max(0, need)
                if definite is not None:
                    row_frs[r] = track[1]
                else:
                    row_auto[r] = True
            elif track[0] == "minmax" and track[2][0] == "fit-content":
                # 段6cq: 下限を保ち、中身の高さが fit-content の上限までなら中身の高さ。伸びない。
                lo, limit = track[1], track[2][1]
                lo_v = (round(lo[1] * scale) if lo[0] == "len" else
                        round(definite * lo[1] / 100) if definite is not None else 0)
                limit_v = (round(limit[1] * scale) if limit[0] == "len" else
                           round(definite * limit[1] / 100) if definite is not None else max(0, need))
                heights[r] = max(lo_v, min(max(0, need), limit_v))
            elif track[0] == "minmax":
                lo, hi = track[1], track[2]
                lo_v = (round(lo[1] * scale) if lo[0] == "len" else
                        round(definite * lo[1] / 100) if lo[0] == "pct" and definite is not None else max(0, need))
                if hi[0] in ("min-content", "max-content"):
                    heights[r] = max(lo_v, need)
                elif hi[0] == "len":
                    hi_v = max(lo_v, round(hi[1] * scale))
                    heights[r] = min(hi_v, max(lo_v, need))
                    row_maxs[r] = hi_v
                elif hi[0] == "pct" and definite is not None:
                    hi_v = max(lo_v, round(definite * hi[1] / 100))
                    heights[r] = min(hi_v, max(lo_v, need))
                    row_maxs[r] = hi_v
                elif hi[0] == "fr" and definite is not None:
                    heights[r] = max(lo_v, 0) if lo[0] in ("len", "pct") else max(lo_v, need)
                    row_frs[r] = hi[1]
                else:
                    heights[r] = max(lo_v, need)
                    row_auto[r] = True
            else:
                heights[r] = max(0, need)
                row_auto[r] = True
            cursor += heights[r] + row_gap
        # 段6do 追補: トラックの余りの配分と align-content は、内容の高さ（トラックの
        # 合計）に上下限（内容依存を含む）を適用した使用高さを基準にする。トラック自体の
        # % / fr の基準は数値の上下限を適用した確定高さ（definite）のまま。
        active_row_gap = row_gap * max(0, len(active_rows) - 1)
        used_h = used_container_height(
            container, scale, sum(heights[r] for r in active_rows) + active_row_gap)
        if active_rows:
            for _ in range(len(active_rows) + 1):
                growable = [r for r in active_rows if row_maxs[r] is not None and heights[r] < row_maxs[r]]
                slack = used_h - sum(heights[r] for r in active_rows) - active_row_gap
                if not growable or slack <= 0:
                    break
                share = slack / len(growable)
                capped = [r for r in growable if heights[r] + share >= row_maxs[r]]
                if not capped:
                    for r in growable:
                        heights[r] += int(round(share))
                    break
                for r in capped:
                    heights[r] = row_maxs[r]
            slack = used_h - sum(heights[r] for r in active_rows) - active_row_gap
            autos = [r for r in active_rows if row_auto[r]]
            if slack > 0 and sum(row_frs) > 0:
                total_fr = sum(row_frs)
                for r in active_rows:
                    if row_frs[r] > 0:
                        heights[r] += int(round(slack * row_frs[r] / total_fr))
            elif slack > 0 and autos and spec.align_content in ("normal", "stretch"):
                for r in autos:
                    heights[r] += int(round(slack / len(autos)))
        if active_rows:
            active_h = [heights[r] for r in active_rows]
            active_top = self.justify_positions(spec.align_content, active_h, used_h, row_gap, True)
            top_map = dict(zip(active_rows, active_top))
        else:
            top_map = {}
            cur = 0
            for r in active_rows:
                top_map[r] = cur
                cur += heights[r] + row_gap
        final = []
        last_bottom = start_y
        for r in range(row_count):
            if r in top_map:
                top = start_y + top_map[r]
                final.append(top)
                last_bottom = top + heights[r]
            else:
                final.append(last_bottom)
        for item, first, stop, h, ix, iw, top in placed:
            r0, _, n, _ = item["cell"]
            cell_h = max(0, final[r0 + n - 1] + heights[r0 + n - 1] - final[r0])
            align = item["info"].align or spec.align
            delta = cell_h - h
            shift = final[r0] - tops[r0]
            if delta > 0 and align == "stretch" and item["frame"] is not None and item["frame"].heights[0] is None:
                self.stretch_paint(out, first, stop, item["frame"], ix, iw, top, h, delta, scale, unit)
            elif align in ("center", "end", "safe-center", "safe-end"):
                # 段6do: セル高さを超えるアイテムも宣言どおり（safe は始端寄せ）。
                shift += cross_align_offset(align, delta)
            if shift:
                self.move_rows(out, first, 0, shift, stop)
        y = max(start_y, last_bottom)
        # 上限を超えたアイテムは通常の流れのように縦に積む。
        for item in rest:
            if y > start_y:
                y += row_gap
            _, y = put(item, x, width, y)
        # 絶対・固定配置の子はアイテムにせず、コンテナの内容領域を包含ブロックとして置く。
        for frame, group in absolute:
            blocks = [self.rebase_entry(e, index + 1, frame, True) for e in group]
            self.place(blocks, x, width, start_y, out, bold, budget=budget)
        return y

    def flex_lines(self, items, width, gap, wrap, unit, content_size, limits):
        # 折り返すとき、または最小幅でも 1 行に収まらないときは、収まる分ずつ行に分ける。
        sizes = [content_size(item) + item["sides"] for item in items]
        floors = [item["floor"] for item in items]
        if not wrap and sum(floors) + gap * max(0, len(items) - 1) <= width:
            return [items] if items else []
        lines, line, used = [], [], 0
        for item, size in zip(items, sizes):
            size = min(size, width)
            need = size + (gap if line else 0)
            if line and used + need > width:
                lines.append(line)
                line, used, need = [], 0, size
            line.append(item)
            used += need
        if line:
            lines.append(line)
        return lines

    def flex_sizes(self, line, width, gap, unit, content_size, limits):
        # 行の各アイテムの外寸（余白・枠線を含む幅）。空きは flex-grow、不足は flex-shrink で配分する。
        # 段6dh: 上下限を適用した基準の外寸から不足分を求め、flex-shrink で縮める。
        sizes = [float(content_size(item) + item["sides"]) for item in line]
        free = width - sum(sizes) - gap * (len(line) - 1)
        grows = [item["info"].grow for item in line]
        if free > 0 and sum(grows) > 0:
            # 配分は flex-grow の比。合計が 1 未満なら余りのその割合だけ使う。
            # 上限（max-width）に達したアイテムは固定し、残りを再配分する。
            highs = []
            for item in line:
                low, high = limits(item)
                highs.append(max(sizes[len(highs)], high + item["sides"]))
            remaining = free * min(1.0, sum(grows))
            active = {i for i in range(len(line)) if grows[i] > 0 and sizes[i] < highs[i]}
            while active and remaining > 0.01:
                total = sum(grows[i] for i in active)
                over = [i for i in active if sizes[i] + remaining * grows[i] / total > highs[i]]
                if not over:
                    for i in active:
                        sizes[i] += remaining * grows[i] / total
                    break
                for i in over:
                    remaining -= highs[i] - sizes[i]
                    sizes[i] = highs[i]
                    active.discard(i)
        elif free < 0:
            floors = []
            for size, item in zip(sizes, line):
                low = limits(item)[0]
                floors.append(min(size, low + item["sides"] if low > 0 else item["floor"]))
            shrinks = [item["info"].shrink for item in line]
            goal = -free * min(1.0, sum(shrinks))
            start_sum = sum(sizes)
            frozen = [False] * len(line)
            for _ in range(len(line) + 1):
                need = goal - (start_sum - sum(sizes))
                weights = [0 if frozen[i] else line[i]["info"].shrink * (sizes[i] - line[i]["sides"])
                           for i in range(len(line))]
                if need <= 0.5 or sum(weights) <= 0:
                    break
                total = sum(weights)
                clamped = False
                for i in range(len(line)):
                    if weights[i]:
                        new = sizes[i] - need * weights[i] / total
                        if new < floors[i]:
                            new, frozen[i], clamped = floors[i], True, True
                        sizes[i] = new
                if not clamped:
                    break
        result = []
        carried = 0.0
        for size in sizes:
            carried += size
            result.append(max(1, int(round(carried)) - sum(result)))
        return result

    @staticmethod
    def auto_positions(sizes, space, gap, starts, ends):
        # 段6bm: margin:auto が余りを等分して吸収する主軸の開始位置。吸収する辺がない・余りがないときは None。
        slots = sum(1 for v in starts if v) + sum(1 for v in ends if v)
        free = space - sum(sizes) - gap * max(0, len(sizes) - 1)
        if not slots or free <= 0:
            return None
        share = free / slots
        positions, cursor = [], 0.0
        for size, before, after in zip(sizes, starts, ends):
            if before:
                cursor += share
            positions.append(int(round(cursor)))
            cursor += size + gap
            if after:
                cursor += share
        return positions

    @staticmethod
    def justify_positions(mode, sizes, space, gap, overflow=False, flipped=False):
        # 主軸の各アイテムの開始位置（先頭から）。空きがない・負のときは詰めて並べる。
        # 段6dk: overflow（flex）では、はみ出すとき center・end は両側・終端側へ出し、safe は主軸始端へ寄せる
        # （flipped は主軸始端が先頭の反対側にある column-reverse）。between は始端詰め、around・evenly は中央。
        count = len(sizes)
        free = space - sum(sizes) - gap * max(0, count - 1)
        extra = lead = 0.0
        if mode in ("safe-center", "safe-end"):
            if free < 0:
                mode = "end" if flipped else "start"
            else:
                mode = "center" if mode == "safe-center" else ("start" if flipped else "end")
        if free < 0 and overflow:
            if mode == "end":
                lead = free
            elif mode in ("center", "around", "evenly"):
                lead = free / 2
            elif mode == "between" and flipped:
                lead = free   # 始端詰め（column-reverse では始端が下）
        elif free > 0:
            if mode == "end":
                lead = free
            elif mode == "center":
                lead = free / 2
            elif mode == "between" and count > 1:
                extra = free / (count - 1)
            elif mode == "around":
                extra = free / count
                lead = extra / 2
            elif mode == "evenly":
                extra = free / (count + 1)
                lead = extra
        positions, cursor = [], lead
        for size in sizes:
            positions.append(int(round(cursor)))
            cursor += size + gap + extra
        return positions

    def stretch_paint(self, out, first, stop, frame, x, width, top, height, delta, scale, unit):
        # align-items:stretch: アイテム自身の背景・枠線を行の高さまで伸ばす（枠自身と同じ範囲のものだけ）。
        box = Box(frame.edges, width, unit, scale)
        t, r, b, l = box.margin
        bottom = top + height - b
        if frame.clip:
            # 追補8（再レビュー）: 切り直し（子の装飾の復元）を先に行い、そのあとで枠自身と同じ範囲の装飾を伸ばす
            # （伸ばした後の装飾を、復元した写しと二重に数えない）。
            # 段6do 追補8: overflow:hidden のアイテムは、伸びた後の使用高さで文字・装飾を切り直す。
            clip_bottom = bottom + delta - box.border[2]
            if frame.heights[2] is not None:
                # 追補8（再レビュー）: 伸ばす前と同じく max-height（min-height が大きければそちら）を超える内容は切る。
                limit = round(max(frame.heights[2], frame.heights[1] or 0) * scale)
                clip_bottom = min(clip_bottom, top + box.inset[0] + limit + box.inset[2] - box.margin[2] - box.border[2])
            reclip_rows(out, first, stop, clip_token(frame), clip_bottom, top + box.margin[0] + box.border[0])
        for row in out[first:stop]:
            if "fills" in row:
                row["fills"] = [(fl, ft, fr, fb + delta if fb == bottom and fl == x + l and fr == x + width - r
                                 else fb, c) for fl, ft, fr, fb, c in row["fills"]]
            if "borders" in row:
                row["borders"] = [(fl, ft, fr, fb + delta if fb == bottom and fl == x + l and fr == x + width - r
                                   else fb, lines) for fl, ft, fr, fb, lines in row["borders"]]

    def offset_rows(self, out, first, offset, containing):
        # 段6bc: position:relative は描画位置だけをずらす。y（コピー・検索・一覧の行頭）と
        # 後続の配置は変えない。上下の % は包含ブロックの高さが定まらないため auto とする。
        top, right, bottom, left = offset
        scale = self.zoom // 100
        limit = 16384 * scale
        dx = dy = 0
        if left is not None:
            dx = pixels(left, containing, scale)
        elif right is not None:
            dx = -pixels(right, containing, scale)
        for value, sign in ((top, 1), (bottom, -1)):
            if value is None:
                continue
            # Relative も tuple の派生型のため、2要素の長さ（数値, %）と分けて判定する。
            if "%" in value.source if isinstance(value, Relative) else value[1]:
                continue
            dy = sign * pixels(value, 0, scale)
            break
        self.move_rows(out, first, max(-limit, min(limit, dx)), max(-limit, min(limit, dy)))

    def move_rows(self, out, first, dx, dy, stop=None):
        # 描画位置だけを動かす（行の y・コピー・検索の順序は変えない）。
        if not dx and not dy:
            return
        for row in out[first:stop]:
            if row.get("fixed"):
                continue
            row["x"] += dx
            if dx:
                self.shift_sticky(row, dx, 0)
            if dy:
                row["dy"] = row.get("dy", 0) + dy
                if not row["dy"]:
                    del row["dy"]
                self.shift_sticky(row, 0, dy)
            if "fills" in row:
                row["fills"] = [(l + dx, t + dy, r + dx, b + dy, c) for l, t, r, b, c in row["fills"]]
            if "borders" in row:
                row["borders"] = [(l + dx, t + dy, r + dx, b + dy, lines)
                                  for l, t, r, b, lines in row["borders"]]
            if "quotes" in row:
                row["quotes"] = [(l + dx, t + dy, b + dy, *rest) for l, t, b, *rest in row["quotes"]]

    @staticmethod
    def block_style(block):
        if isinstance(block, (Rule, Table, Disclosure, BoxStart)):
            if isinstance(block, Disclosure) and block.summary is not None:
                return None
            return block.style
        parts = block[1]
        if not parts or (not block[4] and all(not pre and isinstance(data, str) and data and data.isspace()
                                              for data, _, _, _, pre, *_ in parts)):
            return None
        return parts[0][3]

    def empty_block(self, block):
        # 段6bc: 配置で読み飛ばすか巻き戻す（高さを持たない）ブロック。空の表を含む。
        if isinstance(block, Table):
            return not block.rows and all(self.empty_block(entry[4]) for entry in block.caption)
        return self.block_style(block) is None

    def natural_width(self, blocks, start, level, frame, minimum=False):
        # 段6bc: 幅指定のない浮動要素の内容幅（折り返さない最長行の px）。
        # 浮動要素に属する連続したブロックだけを調べる。段6bh: 内側の flex コンテナは
        # 直接の子の自然幅の合計（行方向）または最大（列方向）として数える。
        scale = self.zoom // 100
        unit = 16 * scale

        def sides(edges):
            return sum(box_px(e.margin, 0) + box_px(e.padding, 0) + e.width
                       for e in (edges[1], edges[3])) * scale

        def plain(depth, figures, block):
            if isinstance(block, Table):
                return self.measure([(depth, None, figures, None, block)], False, minimum) * unit
            if isinstance(block, (Rule, BoxStart)):
                return 0
            if isinstance(block, Disclosure):
                return 3 * unit
            used = width = unit if block[4] else 0
            default = 24 * scale if block[0] in HEADINGS else unit
            inline = None
            for cell in self.cells(block[1], default):
                if cell[0] == "\n":
                    used, inline = 0, None
                    continue
                if isinstance(cell[0], InlineGrid):
                    gw = self.inline_grid_width(cell[0], self.viewport_width, minimum)
                    width = max(width, used + gw)
                    used += gw
                    if minimum:
                        used = 0
                    continue
                edges = cell[4].inline
                if edges and edges is not inline:
                    used += sides(edges)
                inline = edges
                width = max(width, used + cell[-1])
                used += advance(cell, scale)
                if minimum and (cell[0].isspace() or ord(cell[0][-1]) > 0x2E80):
                    # 最小幅（flex アイテムの縮小の下限）: 空白と全角文字で折り返せる。
                    used = 0
            return width + (depth + figures) * unit

        def span(position, index, container):
            end = position
            while end < len(blocks):
                inner = self.block_style(blocks[end][4])
                if inner is not None and (len(inner.boxes) <= index or inner.boxes[index] is not container):
                    break
                end += 1
            return end

        def flex_width(position, end, index, depth, figures):
            container = self.block_style(blocks[position][4]).boxes[index]
            spec = container.flex
            widths, cursor = [], position
            while cursor < end:
                style = self.block_style(blocks[cursor][4])
                if style is None:
                    cursor += 1
                    continue
                child = style.boxes[index + 1] if len(style.boxes) > index + 1 else None
                stop = cursor + 1
                while stop < end:
                    inner = self.block_style(blocks[stop][4])
                    if inner is not None and (inner.boxes[index + 1] if len(inner.boxes) > index + 1 else None) is not child:
                        break
                    stop += 1
                if child is None:
                    widths.append(max(plain(blocks[k][0], blocks[k][2], blocks[k][4])
                                      for k in range(cursor, stop)
                                      if self.block_style(blocks[k][4]) is not None))
                elif child.position not in ("absolute", "fixed"):
                    info = child.item
                    size = None
                    trim = 0
                    column_h = container.heights[0]
                    # 段6dc: 内在寸法を持つアイテムは、表示幅を利用できる幅として内容幅へ変換して数える。
                    sized = item_frame(child, self.viewport_width, scale, unit,
                                       lambda least, at=cursor, child=child, level=index + 1:
                                       self.natural_width(blocks, at, level, child, least))
                    if (isinstance(info, FlexItem) and info.basis is not None and isinstance(spec, FlexBox)
                            and spec.direction.startswith("column") and child.ratio and sized.widths[0] is None
                            and (column_h is not None or not (info.basis[1] if isinstance(info.basis, tuple) else True))):
                        # 段6cp: 列方向の flex-basis（高さ）× 比率が幅。段6do 追補3: 百分率 basis の基準は
                        # min-height / max-height を適用した使用高さ（place_flex の content_size と同じ）。
                        outer = round(pixels(info.basis, used_container_height(container, scale) or 0, scale)
                                      * child.ratio[0])
                        widths.append(clamp_shrink_width(child, outer, sides(child.edges), scale))
                        cursor = stop
                        continue
                    if (isinstance(info, FlexItem) and info.basis is not None and isinstance(spec, FlexBox)
                            and not spec.direction.startswith("column")):
                        size = info.basis
                        trim = border_padding(child.edges, scale) if info.border_box else 0
                    elif sized.widths[0] is not None:
                        size = sized.widths[0]
                    if size is not None and not percent_spec(size):
                        widths.append(item_bounds(sized, max(1, pixels(size, 0, scale) - trim), scale) + sides(child.edges))
                    else:
                        widths.append(item_bounds(sized, self.natural_width(blocks, cursor, index + 1, child, minimum), scale)
                                      + sides(child.edges))
                cursor = stop
            if not widths:
                total = 0
            elif isinstance(spec, GridBox):
                count = max(1, len(spec.columns))
                columns = []
                for number in range(count):
                    track = spec.columns[number] if spec.columns else ("auto",)
                    fixed = round(track[1] * scale) if track[0] == "len" else None
                    columns.append(fixed if fixed is not None else max(widths[number::count] or [0]))
                total = sum(columns) + max(0, pixels(spec.column_gap, 0, scale)) * (count - 1)
            elif spec.direction.startswith("column") or (minimum and spec.wrap != "nowrap"):
                total = max(widths)
            else:
                total = sum(widths) + max(0, pixels(spec.column_gap, 0, scale)) * (len(widths) - 1)
            return total + (depth + figures) * unit

        best = 0
        position = start
        while position < len(blocks):
            depth, _, figures, _, block = blocks[position]
            style = self.block_style(block)
            if style is None:
                position += 1
                continue
            if len(style.boxes) <= level or style.boxes[level] is not frame:
                break
            index = next((k for k in range(level, len(style.boxes)) if isinstance(style.boxes[k].flex, (FlexBox, GridBox))), None)
            if index is None:
                width = plain(depth, figures, block)
                if not isinstance(block, Table):
                    width += sum(sides(inner.edges) for inner in style.boxes[level + 1:])
                position += 1
            else:
                end = span(position, index, style.boxes[index])
                width = flex_width(position, end, index, depth, figures)
                width += sum(sides(inner.edges) for inner in style.boxes[level + 1:index + 1])
                position = max(end, position + 1)
            best = max(best, width)
        return best

    def line_height(self, cell):
        size = cell[-1]
        leading = cell[4].leading
        if leading is None:
            return size * 5 // 4
        self.custom_heights += 1
        if isinstance(leading, Relative):
            scale = self.zoom / 100
            return round(max(size, min(4 * size, relative_px(leading, size / scale) * scale)))
        amount, pixels = leading
        height = round(amount * (self.zoom / 100 if pixels else size))
        return max(size, min(height, 4 * size))

    def inline_grid_width(self, ig, max_width, minimum=False):
        # 段6bk: display:inline-grid の外寸幅（幅指定があればその幅、未指定なら内容幅で収縮し max_width を上限）。
        frame = ig.frame
        spec = frame.flex
        scale = self.zoom // 100
        unit = 16 * scale
        max_width = max(1, max_width)
        box = Box(frame.edges, max_width, unit, scale)
        sides = box.inset[1] + box.inset[3]
        preferred, lo_w, hi_w = frame.widths
        avail = max(1, max_width - sides)
        floor = 1
        if isinstance(spec, BlockBox) and spec.kind in ("inline", "inline-table") and frame.intrinsic:
            # 入れ子の fit-content でも同じ箱の最小・最大内容幅を繰り返し測らない。
            def measure(least):
                key = (id(ig), least)
                if key not in self.inline_measures:
                    neutral, rebased = self.inline_block_blocks(ig)
                    self.inline_measures[key] = self.natural_width(rebased, 0, 0, neutral, least)
                return self.inline_measures[key]

            (preferred, lo_w, hi_w), floor = shrink_widths(frame, box, max_width, scale, measure, minimum)
        if preferred is not None:
            content = pixels(preferred, max_width, scale)
        elif isinstance(spec, BlockBox):
            # 段6bo: 収縮幅（shrink-to-fit）。中身の自然な幅（min-content なら最小幅）で、利用できる幅を上限にする。
            content = self.inline_block_content(ig, avail, minimum)
        elif isinstance(spec, FlexBox):
            content = self.inline_flex_content(ig, avail, minimum)
        else:
            groups, _ = self.flex_groups(ig.blocks, ig.index)
            col_gap = max(0, pixels(spec.column_gap, avail, scale))
            item_ws = []
            item_mins = []   # 各アイテムの最小幅（min-content。fit-content()・min-content・minmax() の下限に使う）
            for child, group, _ in groups[:MAX_GRID_ITEMS]:
                neutral = (child._replace(widths=(None, None, None), float=None, clear=None, item=None, intrinsic=None)
                           if child is not None else
                           Frame(EMPTY_EDGES, (None, None, None), (None, None, None), False, None))
                rebased = [self.rebase_entry(e, ig.index + 1, neutral, child is not None) for e in group]
                child = item_frame(child, avail, scale, unit,
                                   lambda least, rebased=rebased, neutral=neutral: self.natural_width(rebased, 0, 0, neutral, least))
                c_sides = (Box(child.edges, avail, unit, scale).inset[1] + Box(child.edges, avail, unit, scale).inset[3]
                           if child is not None else 0)
                if child is not None and child.widths[0] is not None and not percent_spec(child.widths[0]):
                    iw = item_bounds(child, max(1, pixels(child.widths[0], avail, scale)), scale) + c_sides
                else:
                    iw = item_bounds(child, self.natural_width(rebased, 0, 0, neutral, minimum), scale) + c_sides
                if child is not None and child.widths[0] is not None and not percent_spec(child.widths[0]):
                    mn = iw
                else:
                    mn = min(iw, item_bounds(child, self.natural_width(rebased, 0, 0, neutral, True), scale) + c_sides)
                item_ws.append(iw)
                item_mins.append(mn)
            expanded, fit_indices, _ = expand_grid_tracks(
                concrete_tracks(() if isinstance(spec.columns, Subgrid) else spec.columns, avail, scale),
                avail, col_gap, scale)
            area_rows = spec.areas[0] if spec.areas else 0
            area_cols = spec.areas[1] if spec.areas else 0
            auto_cols = concrete_tracks(spec.auto_columns, avail, scale) or (("auto",),)
            cols = list(expanded)
            if area_cols > len(cols):
                for idx in range(len(cols), min(MAX_GRID_TRACKS, area_cols)):
                    cols.append(auto_cols[(idx - len(expanded)) % len(auto_cols)] if spec.auto_columns else ("auto",))
            if spec.auto_flow[0] == "column":
                rows_n = max(1, len(spec.rows), area_rows)
                need_cols = min(MAX_GRID_TRACKS, max(len(cols), (len(item_ws) + rows_n - 1) // rows_n if item_ws else 1))
                while len(cols) < need_cols:
                    idx = len(cols)
                    cols.append(auto_cols[(idx - len(expanded)) % len(auto_cols)])
            if not cols:
                cols = [auto_cols[0]]
            count = len(cols)
            col_ws = []
            for idx, track in enumerate(cols):
                if idx in fit_indices and idx >= len(item_ws):
                    continue
                if spec.auto_flow[0] == "column":
                    rows_n = max(1, len(spec.rows), area_rows)
                    group_ws = item_ws[idx * rows_n:(idx + 1) * rows_n]
                    group_mins = item_mins[idx * rows_n:(idx + 1) * rows_n]
                else:
                    group_ws = item_ws[idx::count]
                    group_mins = item_mins[idx::count]
                nat = max(group_ws) if group_ws else 0
                low = max(group_mins) if group_mins else 0
                if track[0] == "len":
                    col_ws.append(round(track[1] * scale))
                elif track[0] == "pct":
                    col_ws.append(round(avail * track[1] / 100))
                elif track[0] == "fit-content":
                    # min(max-content, max(min-content, 上限))（ブロックの格子と同じ。下限は中身の最小幅）。
                    lim = track[1]
                    col_ws.append(min(nat, max(low, round(lim[1] * scale) if lim[0] == "len"
                                               else round(avail * lim[1] / 100))))
                elif track[0] == "min-content":
                    col_ws.append(low)
                elif track[0] == "minmax" and track[2][0] == "fit-content":
                    lo_px = round(track[1][1] * scale) if track[1][0] == "len" else round(avail * track[1][1] / 100)
                    lim = track[2][1]
                    limit_px = round(lim[1] * scale) if lim[0] == "len" else round(avail * lim[1] / 100)
                    col_ws.append(max(lo_px, min(nat, max(low, limit_px))))
                elif track[0] == "minmax":
                    lo_t, hi_t = track[1], track[2]
                    lo_px = (round(lo_t[1] * scale) if lo_t[0] == "len" else
                             round(avail * lo_t[1] / 100) if lo_t[0] == "pct" else
                             nat if lo_t[0] == "max-content" else low)
                    if hi_t[0] == "min-content":
                        col_ws.append(max(lo_px, low))
                    elif hi_t[0] == "len":
                        hi_px = max(lo_px, round(hi_t[1] * scale))
                        col_ws.append(hi_px)
                    elif hi_t[0] == "pct":
                        hi_px = max(lo_px, round(avail * hi_t[1] / 100))
                        col_ws.append(hi_px)
                    else:
                        col_ws.append(max(lo_px, nat))
                else:
                    col_ws.append(nat)
            content = sum(col_ws) + col_gap * max(0, len(col_ws) - 1)
        target = min(content, pixels(hi_w, max_width, scale, max_width))
        content = max(floor, pixels(lo_w, max_width, scale), target)
        return min(max_width, content + sides)

    def inline_block_blocks(self, ig):
        # inline-block の中身を、箱自身を最初の枠とする独立した配置領域へ移す（flex アイテムの中身と同じ仕組み）。
        neutral = Frame(EMPTY_EDGES, (None, None, None), (None, None, None), False, None)
        return neutral, [self.rebase_entry(e, ig.index + 1, neutral, False) for e in ig.blocks]

    def inline_block_content(self, ig, avail, minimum=False):
        neutral, rebased = self.inline_block_blocks(ig)
        return min(avail, max(1, self.natural_width(rebased, 0, 0, neutral, minimum)))

    def inline_flex_content(self, ig, avail, minimum=False):
        # 段6bm: display:inline-flex の内容幅。行方向は直接の子の幅（flex-basis・width・内容幅）の合計と gap、
        # 折り返す（wrap / wrap-reverse）ときの最小幅と列方向は最大の子の幅。収縮した結果は avail 以下に収める。
        spec = ig.frame.flex
        scale = self.zoom // 100
        unit = 16 * scale
        groups, _ = self.flex_groups(ig.blocks, ig.index)
        gap = max(0, pixels(spec.column_gap, avail, scale))
        widths = []
        for child, group, _ in groups[:MAX_FLEX_ITEMS]:
            neutral = (child._replace(widths=(None, None, None), float=None, clear=None, item=None, intrinsic=None)
                       if child is not None else
                       Frame(EMPTY_EDGES, (None, None, None), (None, None, None), False, None))
            rebased = [self.rebase_entry(e, ig.index + 1, neutral, child is not None) for e in group]
            child = item_frame(child, avail, scale, unit,
                               lambda least, rebased=rebased, neutral=neutral: self.natural_width(rebased, 0, 0, neutral, least))
            box = Box(child.edges, avail, unit, scale) if child is not None else None
            sides = box.inset[1] + box.inset[3] if box is not None else 0
            info = child.item if child is not None and isinstance(child.item, FlexItem) else None
            size = None
            column_h = ig.frame.heights[0]
            if (info is not None and info.basis is not None and spec.direction.startswith("column") and child.ratio
                    and child.widths[0] is None
                    and (column_h is not None or not (info.basis[1] if isinstance(info.basis, tuple) else True))):
                # 段6cp: 列方向の flex-basis（高さ）× 比率が幅（place_flex の content_size と同じ規則）。
                # 段6do 追補3: 百分率 basis の基準は min-height / max-height を適用した使用高さ。
                outer = round(pixels(info.basis, used_container_height(ig.frame, scale) or 0, scale)
                              * child.ratio[0])
                widths.append(clamp_shrink_width(child, outer, sides, scale))
                continue
            trim = 0
            if info is not None and info.basis is not None and not spec.direction.startswith("column"):
                size = info.basis
                if info.border_box:
                    trim = border_padding(child.edges, scale)
            elif child is not None and child.widths[0] is not None:
                size = child.widths[0]
            if size is not None and not percent_spec(size):
                widths.append(item_bounds(child, max(1, pixels(size, avail, scale) - trim), scale) + sides)
            else:
                widths.append(item_bounds(child, self.natural_width(rebased, 0, 0, neutral, minimum), scale) + sides)
        if not widths:
            return 0
        if spec.direction.startswith("column") or (minimum and spec.wrap != "nowrap"):
            return max(widths)
        return sum(widths) + gap * (len(widths) - 1)

    def place_inline_grid(self, ig, gx, max_width, gy, bold, budget=None):
        # 段6bk: 行内格子を独立した小領域として配置し、外寸 (gw, gh) と出力行を返す。
        frame = ig.frame
        scale = self.zoom // 100
        unit = 16 * scale
        gw = self.inline_grid_width(ig, max_width)
        box = Box(frame.edges, max_width, unit, scale)
        inner_x = gx + box.inset[3]
        inner_w = max(1, gw - box.inset[1] - box.inset[3])
        inner_y = gy + box.inset[0]
        tmp_out = []
        # 絶対配置・sticky の個数と abs_id は、呼び出し元の配置領域と共有する（上限の迂回と番号の重複を防ぐ）。
        if isinstance(frame.flex, BlockBox):
            neutral, rebased = self.inline_block_blocks(ig)
            bottom = self.place(rebased, inner_x, inner_w, inner_y, tmp_out, bold,
                                budget=budget if budget is not None else [0, 0])
            if ig.is_table:
                # 段6ek・6el: inline-table の表自身の罫線は、この箱（包み）が描く。列・セルの辺が勝つ区間（表の内容の原点からの相対位置）は
                # 表自身の罫線から省く（display: table では place が枠に渡す）。
                for entry in rebased:
                    if isinstance(entry[4], Table) and entry[4].omit and entry[4].wrapper_frame is frame:
                        box.omit = entry[4].omit
                        break
        else:
            lay = self.place_flex if isinstance(frame.flex, FlexBox) else self.place_grid
            bottom = lay(frame, ig.blocks, ig.index, inner_x, inner_w, inner_y, tmp_out, bold,
                         budget if budget is not None else [0, 0])
        content_h = max(0, bottom - inner_y)
        definite, low_h, high_h = frame.heights
        if ig.is_table:
            # 段6eq: 表の height / min-height は下限で、内容が高いときは内容に合わせる。max-height は表では効かない（display: table と同じ）。
            # 従来の inline-table は指定の高さで枠を打ち切り、内容が枠の外にはみ出して後続の要素と重なっていた。
            # 段6er: max-height は、指定の高さ（下限として使う目標）を抑える（段6bx の display: table と同じ。min-height が優先）。
            # CSS 2.1 §17.5.3 は表の min/max-height の効果を未定義とする。内容の高さは max-height でも切らない。
            target = round(definite * scale) if definite is not None else None
            if target is None and frame.ratio:
                target = ratio_height(frame.ratio, box, inner_w)
            if target is None and low_h is not None:
                target = round(low_h * scale)
            if target is not None:
                if high_h is not None:
                    target = min(target, round(high_h * scale))
                if low_h is not None:
                    target = max(target, round(low_h * scale))
                content_h = max(content_h, target)
        elif definite is not None:
            content_h = max(0, round(definite * scale))
            # 段6cm: 指定の高さにも max-height で切り、min-height を掛ける（min 優先）。
            if high_h is not None:
                content_h = min(content_h, round(high_h * scale))
            if low_h is not None:
                content_h = max(content_h, round(low_h * scale))
        else:
            if frame.ratio:
                content_h = max(content_h, ratio_height(frame.ratio, box, inner_w))
            # 段6cl: 上限で切ってから下限を掛ける（min-height が max-height に優先する。CSS と同じ）。
            if high_h is not None:
                content_h = min(content_h, round(high_h * scale))
            if low_h is not None:
                content_h = max(content_h, round(low_h * scale))
        gh = max(1, box.inset[0] + content_h + box.inset[2])
        if frame.clip:
            # 段6do 追補4: 行内の箱でも負の配置の上端側・下端側を切り取る（自身の装飾は後で描く）。
            # 追補6: 上端クリップ境界は padding の外縁（inner_y はコンテンツ上端）。
            # 追補7: 下端も padding の外縁（コンテンツ下端 + padding-bottom）。
            clip_rows(tmp_out, 0,
                      inner_y + content_h + box.inset[2] - box.margin[2] - box.border[2],
                      top=gy + box.margin[0] + box.border[0])
        has_bg = frame.background is not None
        if (has_bg or box.lines) and not tmp_out:
            tmp_out.append(dict(tag="div", text="", x=gx, y=gy, size=unit, color="#000000"))
        if has_bg and tmp_out:
            t, r, b, l = box.margin
            tmp_out[0].setdefault("fills", []).insert(
                0, (gx + l, gy + t, gx + gw - r, gy + gh - b, frame.background))
        if tmp_out:
            box.paint(tmp_out[0], gx, gy, gw, gh)
        self.box_count += 1
        return tmp_out, gw, gh

    def valign_px(self, va, lh, scale):
        # 段6br: 長さ・%・calc() の vertical-align をベースラインからの上方向オフセット(px)へ変換する。
        limit = 16384 * scale
        if isinstance(va, Relative):
            px = round(relative_px(va, lh / scale) * scale)
        else:
            num, is_pct = va
            px = round(lh * num / 100) if is_pct else round(num * scale)
        return max(-limit, min(limit, px))

    @staticmethod
    def box_baseline(tmp_out, placed_y, gh, ig):
        # 段6br: inline-block / inline-flex / inline-grid は最後の行のベースライン、inline-table は最初の行のベースライン。
        # overflow:hidden|clip またはテキスト行がない箱はマージン下端 (gh)。
        if ig.frame.clip:
            return gh
        text_rows = [r for r in tmp_out if r.get("text") and not r.get("fixed")]
        if not text_rows:
            return gh
        row = text_rows[0] if ig.is_table else text_rows[-1]
        bl = (row["y"] + row.get("dy", 0) + row["size"]) - placed_y
        return max(0, min(gh, bl))

    def place_text(self, block, x, width, y, out, bold, containing=0, band=None, budget=None):
        tag, parts, label, indent, summary = block
        first_run = len(out)
        size = (24 if tag in HEADINGS else 16) * self.zoom // 100
        offset = min(indent, max(0, width // size - 1)) * size
        # 通常文字の上端を基準に、上下それぞれに必要な高さを確保する。
        used = below = above = 0
        indent_x = offset
        marker = None
        if summary and summary.index not in self.marked:
            style = summary.summary or summary.style
            marker = ("▼" if summary.opened else "▶") + ("" if summary.summary else "詳細")
            marker_size = (style.size or 16) * self.zoom // 100
        # 段6bc: 浮動要素の高さの範囲では行ごとに利用可能な範囲を縮める。字下げと
        # summary の印に続けて一字置けない行は、浮動要素の下端まで下げる。
        line_x, line_width = x, width
        if band:
            lead = offset + (len(marker) * marker_size if marker else 0)
            y, line_x, line_width = band(y, lead + size)
        if marker:
            self.marked.add(summary.index)
            out.append(dict(tag="summary", text="", decoration=marker, x=line_x + offset,
                            preceding_links=summary.preceding_links, y=y, size=marker_size,
                            color=style.color, background=style.background))
            offset += len(marker) * marker_size
            below = marker_size * 5 // 4
        line = []
        segments = []
        seg_start = 0
        pending = []

        scale = self.zoom // 100
        if parts:
            first = parts[0][3]
            delta = pixels(first.indent, containing, scale)
            reserve = first.size * scale if first.size else size
            # 段6di: 負の text-indent で行頭が左端（0）より左へ出ないようにする。箱自体が負の位置にあるときは（行頭が元から
            # 左端より左）、その分を字下げとして足さない（足すと最初の行だけ狭まり、折り返しと高さが正の位置とずれる）。
            offset += max(-max(line_x, 0) - offset, min(delta, max(0, line_width - offset - reserve)))
        fragments = []
        cached = None

        def emit(wrapped):
            has_valign = any(c[4].valign is not None for c in line)
            if not has_valign and segments:
                for seg in segments:
                    if seg[0] == "text":
                        if any(c[4].valign is not None for c in seg[2]):
                            has_valign = True
                            break
                    elif seg[8][4].valign is not None:
                        has_valign = True
                        break
            if not has_valign:
                if not segments:
                    # 末尾には次の文字への送りを加えない。
                    tail = advance(line[-1], scale) - line[-1][-1] if line else 0
                    spare = max(0, line_width - offset - used + tail)
                    align = line[0][4].align if line else "left"
                    dx = spare if align == "right" else spare // 2 if align == "center" else 0
                    if offset != indent_x and summary:
                        out[first_run]["x"] += dx
                    stretch = spare if wrapped and align == "justify" else 0
                    origin = line_x + offset + dx
                    out.extend(runs(tag, line, origin, y, above, bold or label, stretch,
                                    fragments, above + below, scale))
                    fragments.clear()
                    return above + below
                all_segs = list(segments)
                if line:
                    all_segs.append(("text", seg_start, line, list(fragments)))
                tail = 0
                if all_segs and all_segs[-1][0] == "text" and all_segs[-1][2]:
                    last_cell = all_segs[-1][2][-1]
                    tail = advance(last_cell, scale) - last_cell[-1]
                spare = max(0, line_width - offset - used + tail)
                align = "left"
                for seg in all_segs:
                    if seg[0] == "text" and seg[2]:
                        align = seg[2][0][4].align
                        break
                    if seg[0] == "grid":
                        align = seg[5]
                        break
                dx = spare if align == "right" else spare // 2 if align == "center" else 0
                if offset != indent_x and summary:
                    out[first_run]["x"] += dx
                origin = line_x + offset + dx
                for seg in all_segs:
                    if seg[0] == "text":
                        _, sx, sline, sfrags = seg
                        out.extend(runs(tag, sline, origin + sx, y, above, bold or label, 0,
                                        sfrags, above + below, scale))
                    else:
                        _, sx, tmp_out, placed_x, placed_y, _, _, _, _ = seg
                        shift_x = (origin + sx) - placed_x
                        shift_y = (y + above) - placed_y
                        if shift_x or shift_y:
                            self.move_rows(tmp_out, 0, shift_x, shift_y)
                        out.extend(tmp_out)
                segments.clear()
                fragments.clear()
                return above + below

            # 段6br: 行内に vertical-align 指定があるときは、ベースライン揃えと 2 パス（top/bottom）で行高と上下位置を決める。
            all_segs = list(segments)
            if line:
                all_segs.append(("text", seg_start, line, list(fragments)))
            tail = 0
            if all_segs and all_segs[-1][0] == "text" and all_segs[-1][2]:
                last_cell = all_segs[-1][2][-1]
                tail = advance(last_cell, scale) - last_cell[-1]
            spare = max(0, line_width - offset - used + tail)
            align = "left"
            for seg in all_segs:
                if seg[0] == "text" and seg[2]:
                    align = seg[2][0][4].align
                    break
                if seg[0] == "grid":
                    align = seg[5]
                    break
            dx = spare if align == "right" else spare // 2 if align == "center" else 0
            if offset != indent_x and summary:
                out[first_run]["x"] += dx
            origin = line_x + offset + dx
            text_only = len(all_segs) == 1 and all_segs[0][0] == "text"
            stretch = spare if text_only and wrapped and align == "justify" else 0

            strut_size, strut_lh = size, size * 5 // 4
            for seg in all_segs:
                if seg[0] == "text":
                    for c in seg[2]:
                        if c[4].valign in (None, "baseline") and c[-2] == 0:
                            strut_size, strut_lh = c[-1], self.line_height(c)
                            break
                    else:
                        continue
                    break

            va_above = va_below = max_tb = 0
            has_base = False
            if offset != indent_x and summary:
                max_tb = max(max_tb, marker_size * 5 // 4)
            seg_meta = []
            for seg in all_segs:
                if seg[0] == "text":
                    cell_meta = []
                    for c in seg[2]:
                        s, lh, va, orig_shift = c[-1], self.line_height(c), c[4].valign, c[-2]
                        if va in ("top", "bottom"):
                            max_tb = max(max_tb, lh)
                            cell_meta.append((va, lh))
                        else:
                            has_base = True
                            if va is None:
                                top_rel = -s + orig_shift
                                bot_rel = lh - s + orig_shift
                            elif va == "baseline":
                                top_rel, bot_rel = -s, lh - s
                            elif va == "sub":
                                top_rel = -s + s // 3
                                bot_rel = lh - s + s // 3
                            elif va == "super":
                                top_rel = -s - s // 3
                                bot_rel = lh - s - s // 3
                            elif va == "text-top":
                                top_rel = -strut_size
                                bot_rel = top_rel + lh
                            elif va == "text-bottom":
                                bot_rel = strut_lh - strut_size
                                top_rel = bot_rel - lh
                            elif va == "middle":
                                top_rel = -strut_size // 2 - s // 2
                                bot_rel = top_rel + lh
                            else:
                                off = self.valign_px(va, lh, scale)
                                top_rel = -s - off
                                bot_rel = lh - s - off
                            va_above = max(va_above, -top_rel)
                            va_below = max(va_below, bot_rel)
                            cell_meta.append(("rel", top_rel))
                    seg_meta.append(cell_meta)
                else:
                    _, _, tmp_out, _, placed_y, _, gh, ig, gcell = seg
                    va = gcell[4].valign
                    if va in ("top", "bottom"):
                        max_tb = max(max_tb, gh)
                        seg_meta.append((va, gh))
                    else:
                        has_base = True
                        bl = self.box_baseline(tmp_out, placed_y, gh, ig)
                        if va in (None, "baseline"):
                            top_rel, bot_rel = -bl, gh - bl
                        elif va == "sub":
                            top_rel = -bl + strut_size // 3
                            bot_rel = top_rel + gh
                        elif va == "super":
                            top_rel = -bl - strut_size // 3
                            bot_rel = top_rel + gh
                        elif va == "text-top":
                            top_rel = -strut_size
                            bot_rel = top_rel + gh
                        elif va == "text-bottom":
                            bot_rel = strut_lh - strut_size
                            top_rel = bot_rel - gh
                        elif va == "middle":
                            top_rel = -strut_size // 2 - gh // 2
                            bot_rel = top_rel + gh
                        else:
                            glh = self.line_height(gcell)
                            off = self.valign_px(va, glh, scale)
                            top_rel = -bl - off
                            bot_rel = top_rel + gh
                        va_above = max(va_above, -top_rel)
                        va_below = max(va_below, bot_rel)
                        seg_meta.append(("rel", top_rel))

            line_h = max((va_above + va_below) if has_base else 0, max_tb)
            for seg, meta in zip(all_segs, seg_meta):
                if seg[0] == "text":
                    _, sx, sline, sfrags = seg
                    new_sline = []
                    for c, (kind, val) in zip(sline, meta):
                        dy = 0 if kind == "top" else (line_h - val) if kind == "bottom" else (va_above + val)
                        new_sline.append(c[:-2] + (dy, c[-1]))
                    out.extend(runs(tag, new_sline, origin + sx, y, 0, bold or label, stretch,
                                    sfrags, line_h, scale))
                else:
                    _, sx, tmp_out, placed_x, placed_y, _, _, _, _ = seg
                    kind, val = meta
                    dy = 0 if kind == "top" else (line_h - val) if kind == "bottom" else (va_above + val)
                    shift_x = (origin + sx) - placed_x
                    shift_y = (y + dy) - placed_y
                    if shift_x or shift_y:
                        self.move_rows(tmp_out, 0, shift_x, shift_y)
                    out.extend(tmp_out)
            segments.clear()
            fragments.clear()
            return line_h

        source = self.cells(parts, size, pending)
        back = []

        def feed():
            # 段6cc: 空白の後で折り返すとき、行の末尾を次の行へ戻すために、取り出したセルを差し戻せるようにする。
            while True:
                if back:
                    yield back.pop()
                    continue
                try:
                    yield next(source)
                except StopIteration:
                    return

        clipping = False
        redo = None
        hanging = 0
        hung = False

        def break_ok(line, i, after, cjk, strict):
            # 段6cd: line[i - 1] と after の間で折り返せるか。空白の後・ハイフンの後（英数字に挟まれたもの）・
            # 日本語の文字の間（cjk のとき。strict なら禁則を守る）。
            before = line[i - 1][0]
            if before == " ":
                return True
            if before == "-" and i >= 2 and line[i - 2][0].isalnum() and after.isalnum():
                return True
            if cjk and (ord(before) >= 0x2E80 or ord(after) >= 0x2E80):
                return not strict or (after not in NO_LINE_START and before not in NO_LINE_END)
            return False

        for cell in feed():
            if clipping:
                # 段6cc: text-overflow: ellipsis で省略した行の残りの文字（インライン grid なども）は、改行まで描かない。
                if cell[0] != "\n":
                    continue
                clipping = False
            if not hung:
                # 段6cd: list-style-position: outside のマーカーは本文の左に置き、折り返した行は本文の左端（マーカーの幅だけ右）に揃える。
                if cell[4].hang:
                    hanging += advance(cell, scale)
                elif hanging:
                    indent_x += hanging
                    hung = True
            if isinstance(cell[0], InlineGrid):
                ig = cell[0]
                if line:
                    segments.append(("text", seg_start, line, list(fragments)))
                    line = []
                    fragments.clear()
                gw = self.inline_grid_width(ig, line_width - offset)
                if (segments or below) and used + gw > line_width - offset:
                    y += emit(True)
                    if band:
                        y, line_x, line_width = band(y, indent_x + size)
                    offset = indent_x
                    used = below = above = seg_start = 0
                for identifier in pending:
                    if identifier not in self.anchors:
                        self.anchor_order.append(identifier)
                        self.anchors[identifier] = y
                pending.clear()
                gx = line_x + offset + used
                tmp_out, gw, gh = self.place_inline_grid(ig, gx, line_width - offset, y, bold, budget)
                segments.append(("grid", used, tmp_out, gx, y, cell[4].align, gh, ig, cell))
                used += gw
                seg_start = used
                below = max(below, gh)
                continue
            edges = cell[4].inline
            new = not line or edges is not line[-1][4].inline
            box = None
            if edges and new:
                box = Box(edges, line_width - offset, cell[-1], scale)
            extra = box.inset[1] + box.inset[3] if box else 0
            overflow = bool(below and used + cell[-1] + extra > line_width - offset)
            if overflow and cell[0] != "\n":
                effects = cell[4]
                if effects.nowrap:
                    # 段6cc: white-space: nowrap / pre は折り返さない。ellipsis は、はみ出す文字から省略記号にする。
                    overflow = False
                    if effects.tover == "ellipsis" and line:
                        # 段6cd: <span> の枠・インライン grid を含む行でも省く。省いた文字から始まる枠は取り除き、
                        # 残った枠は省略記号まで続く。
                        room = line_width - offset
                        while len(line) > 1 and used + line[-1][-1] > room:
                            used -= advance(line.pop(), scale)
                            while fragments and fragments[-1][0] >= len(line):
                                _, dropped = fragments.pop()
                                if dropped:
                                    used -= dropped.inset[1] + dropped.inset[3]
                        last = line[-1]
                        line.append(("…", last[1], *last[2:]))
                        used += advance(line[-1], scale)
                        clipping = True
                        continue
                elif effects.wrap in ("word", "keep"):
                    # 段6cc: 空白の後（word は日本語の文字の間も）だけで折り返す。見つからなければ長い語ははみ出す。
                    # 段6cd: ハイフンの後でも折り返し、日本語の文字の間では禁則（行頭禁則・行末禁則）を守る。
                    cjk = effects.wrap == "word"
                    if cell[0] == " " and not effects.keepsp:
                        # 空白は行末にぶら下がる。break-spaces は空白も幅を取り、その後ろで折り返す。
                        overflow = False
                    elif line and break_ok(line, len(line), cell[0], cjk, True):
                        pass
                    else:
                        cut = forced = None
                        # 段6cd: インライン grid などの後の文字だけの範囲（line）で切る。枠のある <span> の途中でも切れる。
                        for strict in (True, False):
                            for i in range(len(line) - 1, 0, -1):
                                if break_ok(line, i, line[i][0], cjk, strict):
                                    cut = i
                                    break
                            if cut is not None:
                                break
                        # 禁則を外せば折り返せる行に限り、この文字の手前で強制的に折り返す（行頭禁則の文字が先頭に来ることがある）。
                        if cut is None and line and break_ok(line, len(line), cell[0], cjk, False):
                            forced = True
                        if forced:
                            pass
                        elif cut is None:
                            overflow = False
                        else:
                            tail = line[cut:]
                            del line[cut:]
                            for index, b in fragments:
                                if index >= cut and b:
                                    used -= b.inset[1] + b.inset[3]
                            fragments[:] = [(index, b) for index, b in fragments if index < cut]
                            used -= sum(advance(c, scale) for c in tail)
                            above = max((-c[-2] for c in line), default=0)
                            below = max((c[-2] + self.line_height(c) for c in line), default=0)
                            for seg in segments:
                                if seg[0] == "grid":
                                    below = max(below, seg[6])
                                else:
                                    above = max([above, *(-c[-2] for c in seg[2])])
                                    below = max([below, *(c[-2] + self.line_height(c) for c in seg[2])])
                            redo = [*tail, cell]
            if cell[0] == "\n" or overflow or redo is not None:
                emitted_h = emit(cell[0] != "\n")
                y += emitted_h or self.line_height(cell)
                if band:
                    y, line_x, line_width = band(y, indent_x + size)
                line = []
                offset = indent_x
                new = True
                if edges:
                    if cached is None or cached[0] is not edges or cached[1] != cell[-1]:
                        cached = edges, cell[-1], Box(edges, line_width - offset, cell[-1], scale)
                    box = cached[2]
                used = below = above = seg_start = 0
                if redo is not None:
                    back.extend(reversed(redo))
                    redo = None
                    continue
            if cell[0] != "\n":
                # 空白の圧縮と折り返しが済んだ最初の文字の行を記録する。
                for identifier in pending:
                    if identifier not in self.anchors:
                        self.anchor_order.append(identifier)
                        self.anchors[identifier] = y
                pending.clear()
                if new:
                    fragments.append((len(line), box))
                    if box:
                        used += box.inset[1] + box.inset[3]
                        self.custom_heights += 1
                line.append(cell)
                used += advance(cell, scale)
                shift = cell[-2]
                above = max(above, -shift)
                below = max(below, shift + self.line_height(cell))
        if line or segments:
            y += emit(False)
        else:
            y += above + below
        if summary:
            for row in out[first_run:]:
                row["detail"] = summary.index
        if tag in HEADINGS and len(out) > first_run:
            rows = out[first_run:]
            self.headings.append((tag, "".join(row["text"] for row in rows), rows[0]["y"]))
        return y

    def measure(self, blocks, nested=False, least=False):
        # セルの内容の自然な幅（折り返さない最長行の幅を標準セル単位に切り上げる）。
        # 段6du: least のときは最小内容幅（空白と全角文字で折り返せる最長の語の幅。表は列ごとの最小内容幅の合計）。
        best = 0
        for depth, _, figures, _, block in blocks:
            if isinstance(block, (Rule, BoxStart)):
                width = 1
            elif isinstance(block, Table):
                gap = self.table_gaps(block)[0]
                ordered = sorted(block.rows, key=lambda row: {"thead": -1, "tfoot": 1}.get(row[0], 0))
                # place_table と同じ列の割り当て（colspan の上限・rowspan の占有）で列ごとの幅を求める。
                grid = table_grid(ordered, 1 << 30)
                rows, count = grid if grid else ([], 0)
                view = block
                if block.collapsed and grid:
                    rows, count, view = collapse_columns(block, rows, count)
                natural = [1] * count
                spanning = []
                for cells in rows:
                    for cell, column, span in cells:
                        need = self.measure(cell.blocks, True, least)
                        if span == 1:
                            natural[column] = max(natural[column], need)
                        else:
                            spanning.append((column, span, need))
                self.resolve_cell_borders(view, rows)   # 段6ee: collapse の競合解決後の枠線幅
                for column in range(count):
                    natural[column] = max(natural[column], self.column_chars(view, column, rows[0] if rows else ()))
                if not view.fixed:
                    # 段6dr: 収縮幅でも自動配置のセルの指定幅 width を数える（min-width と同じ列幅になる）。
                    for cells in rows:
                        for cell, column, span in cells:
                            if span == 1 and (w := self.cell_width_chars(
                                    cell, 0, 16 * (self.zoom // 100), self.zoom // 100)) is not None:
                                natural[column] = max(natural[column], w)
                for column, span, need in spanning:
                    have = sum(natural[column:column + span]) + (span - 1) * gap
                    natural[column + span - 1] += max(0, need - have)
                if not view.fixed:
                    # 段6ds: 収縮幅でも、またがるセルの指定幅を、またがる列へ均等に配る（足りない分だけ）。
                    self.spread_span_widths(natural, [
                        (column, span, w) for cells in rows for cell, column, span in cells
                        if span > 1 and (w := self.span_width_chars(
                            cell, 0, 16 * (self.zoom // 100), self.zoom // 100)) is not None], gap,
                        self.column_limits(view, rows, 0, 16 * (self.zoom // 100), self.zoom // 100)[1])
                # 段6bx: 収縮幅でも列・セルの min-width / max-width を数える（% は基準がないため除く）。
                if count:
                    self.apply_column_limits(view, rows, natural, 0, 16 * (self.zoom // 100), self.zoom // 100)
                width = sum(natural) + (count - 1) * gap if count else 0
                if block.caption:
                    # 段6bv: キャプションの幅も収縮幅（自然な幅）に数える。
                    width = max(width, self.measure(block.caption, True, least))
                # 段6cg: 入れ子の表の自身の枠（左右の罫線・余白）も収縮幅に数える（数えないと、狭いセルの中で左右の罫線が潰れる）。
                if nested:
                    unit = 16 * (self.zoom // 100)
                    sideways = sum(box_px(e.margin, 0) + box_px(e.padding, 0) + e.width
                                   for frame in block.style.boxes for e in (frame.edges[1], frame.edges[3])) * (self.zoom // 100)
                    width += (sideways + unit - 1) // unit
            elif isinstance(block, Disclosure):
                width = 0 if block.summary else 3
            else:
                unit = 16 * self.zoom // 100
                count = unit if block[4] else 0
                width = count // unit
                default = 24 * self.zoom // 100 if block[0] in HEADINGS else unit
                for cell in self.cells(block[1], default):
                    if isinstance(cell[0], InlineGrid):
                        count += self.inline_grid_width(cell[0], self.viewport_width, least)
                    else:
                        count = 0 if cell[0] == "\n" else count + advance(cell, self.zoom // 100)
                    width = max(width, (count + unit - 1) // unit)
                    if least and (cell[0] == "\n" or isinstance(cell[0], InlineGrid)
                                  or (not cell[4].nowrap
                                      and ((least == "hard" and cell[4].wrap in (None, "break"))
                                           or cell[0].isspace()
                                           or (cell[4].wrap != "keep" and ord(cell[0][-1]) > 0x2E80)))):
                        # least == "hard": 文字の途中でも折り返せる（既定・break-all）文字は数えず、折り返せない内容だけを残す。
                        count = 0   # 段6du: 空白と全角文字で折り返せる（natural_width の最小幅と同じ規則）
            if not isinstance(block, (Rule, Table, Disclosure, BoxStart)):
                boxes = block[1][0][3].boxes
                padding = sum(box_px(e.margin, 0) + box_px(e.padding, 0) + e.width for frame in boxes
                              for e in (frame.edges[1], frame.edges[3]))
                width += (padding + 15) // 16
            best = max(best, width + depth + figures)
        return best

    def place_table(self, table, x, width, y, out, bold):
        # 段6bu: caption-side: bottom のキャプションは行の後ろに置く。
        start = y
        first_run = len(out)
        caption_start = None
        if table.caption_bottom and table.caption:
            y, info = self.place_table_rows(table, x, width, y, out, bold, False)
            caption_start = len(out)
            y = self.place(table.caption, x, width, y, out, True)
        else:
            y, info = self.place_table_rows(table, x, width, y, out, bold, True)
        if info is not None and info[0]:
            row_tops, row_ys, row_bottoms, spanned, paints, boxes, seps, backgrounds, finish_grid = info
            scale = self.zoom // 100
            height, low, high = table.own_heights
            # 段6bx: height がなければ min-height を目標にし、max-height で抑え、min-height を優先する。
            # キャプション（上下とも）の高さも数え、全体が目標に収まるようにする。
            # border・padding は表の外側の箱が数えるため、ここでは内寸（内容の高さ）で配る。
            target = height if height is not None else low
            extra = 0
            if target is not None:
                if high is not None:
                    target = min(target, high)
                if low is not None:
                    target = max(target, low)
                extra = round(target * scale) - (y - start)
            if finish_grid is not None and not table.collapse:
                finish_grid(row_ys, row_bottoms)
            share = extra // len(row_tops) if extra > 0 else 0
            if extra > 0:
                # 段6bw: 余りを行の高さへ等しく配る（端数は最後の行。下のキャプションは全体分ずらす）。
                for position in range(1, len(row_tops)):
                    self.move_rows(out, row_tops[position], 0, share)
                if caption_start is not None:
                    self.move_rows(out, caption_start, 0, extra - share * (len(row_tops) - 1))
                y += extra
            last_row = len(row_tops) - 1
            if extra > 0:
                # 段6es: 余りを配った行の高さまで、区切りの縦線を伸ばす（セル自身の枠は rowspan の縦位置揃えのあとで伸ばす）。
                # 行の高さ・配分・文字の位置は変えない。区切りは検索・コピーの対象外の装飾として足す。
                size = 16 * self.zoom // 100
                step = size * 5 // 4
                for index, edges, top, bottom, own in seps:
                    if not edges:
                        continue
                    # 行にすでにある区切り（place_table_rows がこの行に足したもの。下のキャプションや入れ子の表の区切りは数えない）
                    # の続きから、行の高さの下端まで、同じ間隔で足す。
                    drawn = [r["y"] + r.get("dy", 0) for r in own if not r.get("fixed")]
                    at = (max(drawn) if drawn else top + share * index - step) + step
                    limit = row_bottoms[index] + (extra if index == last_row else share * (index + 1))
                    # 背の高い表を並べても実行数が膨らまないよう、足す区切りの総数に文書全体の上限を設ける。
                    # 上限を超える行は足さず、元の行にある区切りだけを描く（現行どおり）。
                    wanted = len(edges) * max(0, (limit - size - at) // step + 1)
                    if wanted > self.stretch_budget:
                        continue
                    self.stretch_budget -= wanted
                    while at + size <= limit:      # 文字の全体が行の下端に収まる区切りだけを足す（はみ出して下の内容に重ならない）
                        for edge in edges:
                            out.append(dict(tag="table", text="", decoration=SEPARATOR, x=edge,
                                            y=at, size=size, color=table.style.color))
                        at += step
            # 段6bx: rowspan を跨ぐセルの vertical-align（middle / bottom）は、跨ぐ行全体の高さで揃える。
            # 段6eu: 枠は跨ぐ行全体のセル箱に固定し、内容だけを揃える（separate）。
            # 段6ew: collapse でも、余りを配った行（セル箱）の中で揃える。collapse の枠は、あとで競合解決とともに最終のセル箱へ置く。
            for cell, first, last, content, index, ref, applied in spanned:
                end_row = min(len(row_tops) - 1, index + cell.rowspan - 1)
                top = row_ys[index] + share * index
                bottom = row_bottoms[end_row] + (
                    extra if end_row == len(row_tops) - 1 else share * (end_row + 1)) if extra > 0 else row_bottoms[end_row]
                area = bottom - top
                dy = max(0, (area - content) // 2 if cell.valign == "middle" else area - content) - applied
                if dy:
                    self.move_rows(out, first, 0, dy, stop=last)
                if ref is not None and not table.collapse:
                    run, at = ref
                    left, _, right, _, lines = run["borders"][at]
                    run["borders"][at] = (left, top, right, bottom, lines)
            # 段6ew: collapse の罫線の競合解決は、余りを配った最終の行の位置で行う（表の罫線の省く区間・行の罫線も最終の位置）。
            merged = table.collapse and finish_grid is not None
            if merged:
                finish_grid([row_ys[i] + share * i for i in range(len(row_ys))],
                            [row_bottoms[i] + ((extra if i == last_row else share * (i + 1)) if extra > 0 else 0)
                             for i in range(len(row_bottoms))])
            # 段6ce: 表自身の罫線から省く区間を、表の内容の原点（x, 表の先頭の y）からの相対位置にする。
            # 余りの高さを行へ配った分（share）は、行の境界の位置へ反映する。

            def shifted(value):
                if merged:
                    return value
                for i, (top, bottom) in enumerate(zip(row_ys, row_bottoms)):
                    if value == top and extra > 0:
                        return value + share * i
                    if value == bottom and extra > 0:
                        return value + (extra if i == last_row else share * (i + 1))
                return value

            if extra > 0 and table.row_borders and not merged:
                offsets = {top: share * i for i, top in enumerate(row_ys)}
                offsets[row_bottoms[-1]] = extra
                table.row_borders = [(l, t + offsets.get(t, 0), r, b + offsets.get(b, 0), lines)
                                     for l, t, r, b, lines in table.row_borders]
            table.omit = [(side, (shifted(low) - start) if side in (1, 3) else low - x,
                           (shifted(high) - start) if side in (1, 3) else high - x)
                          for side, low, high in table.omit]
            if extra > 0:
                # 段6es: セル自身の枠を、そのセルが載る行（rowspan なら跨ぐ最後の行）の下端まで伸ばす。rowspan の縦位置揃え
                # （上の spanned）が枠も一緒に動かした後で伸ばし、動いた分で行の下端を超えないようにする。
                for _, end_row, (run, at) in boxes:
                    left, top, right, bottom, lines = run["borders"][at]
                    # 縦位置揃えで下へ動いた枠は、行の下端を超えないよう下端に収める。
                    full = row_bottoms[end_row] + (extra if end_row == last_row else share * (end_row + 1))
                    if full != bottom and top < full:
                        run["borders"][at] = (left, top, right, full, lines)
            self.paint_columns(table, out, first_run, start, x, size_scale=scale, rows=(row_ys, row_bottoms),
                               paints=paints, share=share, extra=extra, backgrounds=backgrounds)
        return y

    def paint_columns(self, table, out, at, y, x, size_scale, rows, paints, share, extra, backgrounds):
        # 段6bz: 列要素の背景・罫線を、列と行が重なるセルの範囲へ描く。セル自身の背景はセルの指定を優先し（列の背景は載せない）、
        # セル自身に罫線のある辺には列の罫線を足さない。非表示・詰めた列・行・セル、empty-cells: hide の空セルには載せない
        # （これらは paints に入らない）。罫線は左右を各セルに、上を最初の行、下を最後の行に描く。
        row_ys, row_bottoms = rows
        last = len(row_ys) - 1
        fills, borders = [], list(table.row_borders)

        def span_of(first, stop):
            return (row_ys[first] + (share * first if extra > 0 else 0),
                    row_bottoms[stop] + ((extra if stop == last else share * (stop + 1)) if extra > 0 else 0))

        # 段6et: colspan の内側の間隔も含めて一枚で塗る。縦位置揃えで動く文字・枠とは独立。
        for index, end, left, right, color in backgrounds:
            top, bottom = span_of(index, end)
            fills.append((left, top, right, bottom, color))
        for index, cell, left, right, (background, lines, *_), column, links, own, ends in paints:
            end = min(last, index + cell.rowspan - 1)
            top, bottom = span_of(index, end)
            if background and (not cell.own_bg or cell.overlay):
                # 不透明な紙面なので、半透明セルと列が重なる部分は合成色で置き換える。
                if cell.overlay:
                    ink, alpha = cell.overlay
                    background = composite(ink, background, background, alpha)
                fills.append((left, top, right, bottom, background))
            stacked = links is not None and links[0] == "stack"
            first_row, last_row = (links[1], links[2]) if stacked else (index == 0, end == last)
            hidden = cell.hidden if links is not None and not stacked else ()
            if stacked:
                # 段6cf: 縦並びの 1 列だけのセルは、列の hidden の辺の列の罫線も描かない。
                hidden = table.derived.get(id(cell), ())
            if links is not None and not stacked:
                # 段6ce: 列要素・列グループ・行・行グループの hidden でそのセルの辺が隠れるときは、列の罫線も描かない。
                hidden = set(hidden) | table.derived.get(id(cell), set())
            weight0 = {"solid": 3, "dashed": 2, "dotted": 1}

            def stronger(line, side):
                # 段6ce: 上下の辺は、列の罫線がセル自身の罫線より強い（太い、または同じ太さで線種が上）ときだけ列の罫線を描く。
                mine = own[side]
                return (line[1], weight0.get(line[2], 0)) > (mine[0], weight0.get(mine[1], 0))

            # 段6eg: 行・行グループがセルに勝った辺は、列もその勝者と比べる。
            if id(cell) in table.row_winners:
                own = {**own, **table.row_winners[id(cell)]}
            kept = [(side, w * size_scale, st, col) for side, w, st, col in lines
                    if (side not in own or (links is not None and not stacked
                                            and (side in (0, 2) or (side == 3 and column == ends[0])
                                                 or (side == 1 and column == ends[1]))
                                            and stronger((side, w, st, col), side)))
                    and side not in hidden and (side in (1, 3) or (side == 0 and first_row)
                                                       or (side == 2 and last_row))]
            if links is not None and not stacked:
                # collapse では、境界の同種の線が実際に描かれる行だけ、左辺（左の列の右辺があればそれ）を省く。
                # 左辺は左の列の右辺かセル自身の右辺、右辺は右のセル自身の左辺と重なる。行ごとに判定する。
                boundary, leftown, hidden_at = links
                moving = [line for line in kept if line[0] in (1, 3)]
                kept = [line for line in kept if line[0] not in (1, 3)]
                # 段6ca: 隣のセル自身の罫線が列の罫線より太い（同じ太さなら実線が優先）か、同じ（幅・線種・色）ときは、列の罫線を省く。
                weight = {"solid": 3, "dashed": 2, "dotted": 1}

                def weaker(line, others):
                    # 段6ce: 同順位（同じ太さ・線種）なら色が違っても、CSS の優先（セル > 列）で列の罫線を省く。
                    mine = (line[1] // size_scale, weight.get(line[2], 0))
                    return any((o[0], weight.get(o[1], 0)) >= mine for o in others)

                per_row = [[line for line in moving
                            if not (line[0] == 3 and (row, column - 1, 1) in hidden_at
                                    or line[0] == 1 and (row, column + 1, 3) in hidden_at
                                    or (column, line[0]) in table.col_hide)
                            and not weaker(line, boundary.get((row, column - 1), ()) if line[0] == 3 and column
                                          else leftown.get((row, column + 1), ()) if line[0] == 1 else ())]
                           for row in range(index, end + 1)]
                if all(shown == per_row[0] for shown in per_row):
                    kept += per_row[0]
                else:
                    for row, shown in zip(range(index, end + 1), per_row):
                        if shown:
                            row_top, row_bottom = span_of(row, row)
                            borders.append((left, row_top, right, row_bottom, shown))
            if kept:
                borders.append((left, top, right, bottom, kept))
        if fills or borders:
            carrier = dict(tag="td", text="", x=x, y=y, size=16 * self.zoom // 100, color=table.style.color)
            if fills:
                carrier["fills"] = fills
            if borders:
                carrier["borders"] = borders
            out.insert(at, carrier)

    def blocks_empty(self, blocks):
        # 段6bu: empty-cells: hide の「内容のないセル」。空白だけ・子要素だけで文字のないものは空。
        # &nbsp; は本ビューアでは他の空白と同じく畳まれるため空として扱う。画像・罫線・入れ子の表・開閉部分・行内の箱は内容。
        unit = 16 * self.zoom // 100
        for _, _, _, _, block in blocks:
            if isinstance(block, BoxStart):
                continue
            if isinstance(block, (Rule, Table, Disclosure)):
                return False
            for cell in self.cells(block[1] or (), unit):
                if isinstance(cell[0], InlineGrid) or (cell[0] and cell[0].strip(" \t\n\r\f")):
                    return False
        return True

    def place_table_rows(self, table, x, width, y, out, bold, top_caption):
        # thead・本体・tfoot の順に行を並べる。列は表示幅に収まる文字数で決め、
        # セルの境に区切りを置く。列が収まらなければセルを縦に並べる。
        size = 16 * self.zoom // 100
        step = size * 5 // 4
        available = max(1, width // size)
        real = table
        backgrounds = []
        frame = table_frame(real)
        paper = real.style.obg if not real.implicit and not (frame and frame.background) else None
        real.row_borders = []
        real.row_winners = {}
        if top_caption:
            y = self.place(table.caption, x, width, y, out, True)
        ordered = sorted(table.rows, key=lambda row: {"thead": -1, "tfoot": 1}.get(row[0], 0))
        # 詰めた列（visibility: collapse）は幅を取らないので、収まる列数の判定には残る列だけを数える。
        limit = (available + 1) // 2
        grid = table_grid(ordered, limit + len(table.collapsed))
        if grid is not None and table.collapsed:
            rows, count, view = collapse_columns(table, *grid)
            grid = (rows, count, view) if count <= limit else None
        if grid is None:
            # 段6bz: 縦並びに切り替えたセルも、1 つずつを行として数え、表の height / min-height の配分に使う。
            # rowspan を跨ぐセルの vertical-align は、縦並びでは跨ぐ先の行が重ならないよう揃えない（未対応）。
            tops, ys, bottoms, paints, stack_cells = [], [], [], [], []
            boxes = []
            # 段6ca: 縦並びでも列要素の背景・罫線を描く。列の位置は幅の上限なしに求め直し、1 つの列だけを占めるセルに載せる。
            full = table_grid(ordered, 1 << 30)
            where = {id(cell): (column, span) for cells in (full[0] if full else ()) for cell, column, span in cells}
            pending = {}
            for _, _, cells in ordered:
                for cell in cells:
                    begin, before = len(out), y
                    y = self.place(cell.blocks, x, width, y, out, bold or cell.header)
                    if y > before:
                        stack_column, stack_span = where.get(id(cell), (None, 0))
                        if table.collapse and stack_span >= 1 and stack_column is not None:
                            # 段6cf・6cg: 縦並びの表の列要素・列グループの hidden。複数の列を跨ぐセルは、跨ぐ範囲の左端の列の左・
                            # 右端の列の右の境界と、覆う列のうち上（下）が hidden の列の最初（最後）のセルとして扱う。
                            entry = [cell, self.cell_border(out, begin, x, x + width, cell), set(), stack_column, stack_span, len(tops)]
                            for covered in range(stack_column, stack_column + stack_span):
                                pending.setdefault(covered, []).append(entry)
                        tops.append(begin)
                        ys.append(before)
                        stack_cells.append(cell)
                        bottoms.append(y)
                        if cell.visible and not (cell.hide_empty and not table.collapse and self.blocks_empty(cell.blocks)):
                            if cell.own_bg or paper:
                                backgrounds.append((len(tops) - 1, len(tops) - 1, x, x + width, cell.own_bg or paper))
                            # 段6es: 表の height の余りを配ったあと、枠を行の高さまで伸ばす。
                            box = self.cell_border(out, begin, x, x + width, cell)
                            if box is not None:
                                boxes.append((len(tops) - 1, len(tops) - 1, box))
                        column, span = where.get(id(cell), (None, 0))
                        column, paint = spanned_paint(table, column, span)
                        if paint and cell.visible and not (
                                cell.hide_empty and not table.collapse and self.blocks_empty(cell.blocks)):
                            ref = self.cell_border(out, begin, x, x + width, cell)
                            paints.append([len(tops) - 1, StackedCell(1, cell.own_bg, cell.overlay), x, x + width, paint, column,
                                           ["stack", False, False], cell.own_sides if ref is not None else {}, None])
            # 上の罫線は列の最初のセル、下の罫線は列の最後のセルに描く（縦に並ぶ各セルの左右は常に描く）。
            seen = {}
            for entry in paints:
                seen.setdefault(entry[5], []).append(entry)
            for entries in seen.values():
                entries[0][6][1] = True
                entries[-1][6][2] = True
            done = set()
            for column, items in pending.items():
                for entry in items:
                    if id(entry) in done:
                        continue
                    done.add(id(entry))
                    first, last = entry[3], entry[3] + entry[4] - 1
                    # 左右の辺は、左端の列の左（または左隣の列の右）・右端の列の右（または右隣の列の左）の hidden。
                    if column_hidden(table, first, 3) or column_hidden(table, first - 1, 1):
                        entry[2].add(3)
                    if column_hidden(table, last, 1) or column_hidden(table, last + 1, 3):
                        entry[2].add(1)
                if column_hidden(table, column, 0):
                    items[0][2].add(0)
                if column_hidden(table, column, 2):
                    items[-1][2].add(2)
            applied = set()
            stacked_omit = []
            for column, items in pending.items():
                for cell, ref, shut_sides, _, _, at in items:
                    if id(cell) not in applied and shut_sides:
                        applied.add(id(cell))
                        # 段6ch: 隠した辺と重なる区間だけ、表自身の罫線も描かない。縦並びのセルは表の幅いっぱいなので、
                        # 左右の辺はそのセルの高さの範囲、上は表の最初のセル、下は最後のセルのときだけ表の端に当たる。
                        for side in shut_sides:
                            if side in (1, 3):
                                stacked_omit.append((side, ys[at], bottoms[at]))
                            elif (side == 0 and at == 0) or (side == 2 and at == len(tops) - 1):
                                stacked_omit.append((side, -(1 << 30), 1 << 30))
                        table.derived[id(cell)] = set(shut_sides)
                        if ref is not None:
                            run, at = ref
                            left, top, right, bottom, kept = run["borders"][at]
                            run["borders"][at] = (left, top, right, bottom,
                                                  [line for line in kept if tuple(line)[0] not in shut_sides])
            # 段6ci: hidden でない強い列の罫線も、表自身の罫線より勝つ（太い、同じ太さで線種が上、同順位で色だけが違う）とき、
            # 列の罫線が実際に描かれる区間（セル自身にその辺の罫線がなく、hidden でないセル）だけ表自身の罫線を描かない。
            # 上は表の最初のセルの列の最初のセル、下は表の最後のセルの列の最後のセルのときだけ表の端に当たる。
            frame = table_frame(table) if not table.implicit else None
            if frame is not None and table.collapse:
                zoom = self.zoom // 100
                order = {"solid": 3, "dashed": 2, "dotted": 1}
                edges = {side: (e.width * zoom, order.get(e.style, 0), e.color) for side, e in enumerate(frame.edges)
                         if e.width and e.style not in ("none", "hidden")}
                # 段6ej: 通常グリッド（段6eh）と同じく、表自身の罫線のほうが強い（太い、同じ太さで線種が上）外縁の辺と、表自身の hidden の辺には
                # 列・列グループの罫線を描かない（同順位なら列が勝つ）。縦並びのセルは表の幅いっぱいなので、左右は全てのセル、上は表の
                # 最初のセルの列の最初のセル、下は最後のセルの列の最後のセルが表の端に当たる。
                closed = {side for side, e in enumerate(frame.edges) if e.style == "hidden"}
                if edges or closed:
                    for entry in paints:
                        if not entry[4] or not entry[4][1]:
                            continue
                        kept = tuple(
                            line for line in entry[4][1]
                            if not ((line[0] in (1, 3) or (line[0] == 0 and entry[6][1] and entry[0] == 0)
                                     or (line[0] == 2 and entry[6][2] and entry[0] == len(tops) - 1))
                                    and (line[0] in closed
                                         or (line[0] in edges and (line[1] * zoom, order.get(line[2], 0)) < edges[line[0]][:2]))))
                        if kept != entry[4][1]:
                            entry[4] = (entry[4][0], kept, entry[4][2])
                for entry in paints:
                    shut = table.derived.get(id(stack_cells[entry[0]]), ())
                    for side, w, st, col in entry[4][1]:
                        mine, theirs = (w * zoom, order.get(st, 0)), edges.get(side)
                        if theirs is None or side in shut or side in entry[7]:
                            continue
                        if not (mine > theirs[:2] or (mine == theirs[:2] and col != theirs[2])):
                            continue
                        if side in (1, 3):
                            stacked_omit.append((side, ys[entry[0]], bottoms[entry[0]]))
                        elif (side == 0 and entry[6][1] and entry[0] == 0) or (
                                side == 2 and entry[6][2] and entry[0] == len(tops) - 1):
                            stacked_omit.append((side, -(1 << 30), 1 << 30))
            paints = [tuple(entry) for entry in paints]
            real.omit = stacked_omit
            return y, ((tops, ys, bottoms, [], paints, boxes, [], backgrounds, None) if tops else None)
        if table.collapsed:
            rows, count, table = grid
        else:
            rows, count = grid
        scale = self.zoom // 100
        gap, row_gap = self.table_gaps(table)
        if count > 1:
            # 間隔が大きくても、各列に最低 1 字は残す。
            gap = max(1, min(gap, (available - count) // (count - 1)))
        room = available - (count - 1) * gap
        # 列の幅の指定を先に反映し、固定配置で幅が決まった表以外は、複数列にまたがるセルが収まるよう最後の列を広げる。
        # 段6dt: 表の幅が確定している自動配置では、セルの width の % を表の内寸から換算する（表の幅 auto は基準が循環するため従来どおり）。
        basis = width if not table.fixed and own_table_width(table) else None

        def arrange():
            natural = [1] * count
            spanning = []
            for cells in rows:
                for cell, column, span in cells:
                    need = min(self.measure(cell.blocks, True), available)
                    if span == 1:
                        natural[column] = max(natural[column], need)
                    else:
                        spanning.append((column, span, need))
            if not self.column_widths(table, rows, natural, room, size, scale, basis):
                for column, span, need in spanning:
                    have = sum(natural[column:column + span]) + (span - 1) * gap
                    natural[column + span - 1] += max(0, need - have)
                if not table.fixed:
                    # 段6ds: またがるセルの指定幅 width / min-width を、またがる列へ均等に配る（足りない分だけ）。
                    self.spread_span_widths(natural, [
                        (column, span, w) for cells in rows for cell, column, span in cells
                        if span > 1 and (w := self.span_width_chars(cell, room, size, scale, basis)) is not None], gap,
                        self.column_limits(table, rows, room, size, scale)[1])
                # 段6bx: またがるセルの拡張後も min-width / max-width を守る。
                self.apply_column_limits(table, rows, natural, room, size, scale)
                if not table.fixed and own_table_width(table):
                    # 段6ca: table-layout: auto で表自身の width が決まっていて列幅の合計が余るときは、合計が表の幅に一致するよう配る。
                    self.grow_columns(table, rows, natural, room, size, scale)
            return natural

        natural = arrange()
        def settle(natural):
            # 段6bx: 収まらないときも min-width は下げず、他の列から引く（合計が room を超えることはある）。
            # min-width: 0 のような実効値のない指定だけのときは apply_column_limits が False を返すので、
            # その場合は従来の縮小へ落とす（レビュー指摘 P2）。
            if sum(natural) > room and not (
                    (any(limit[0] is not None for limit in table.col_limits) or
                     any(self.cell_bound(cell, "lo", room, size, scale) is not None
                         for cells in rows for cell, _, span in cells if span == 1)) and
                    self.apply_column_limits(table, rows, natural, room, size, scale, room)):
                floors = None
                own = own_frame(table.style) if not table.implicit and not table.fixed else None
                if own is not None and own.intrinsic:
                    # 段6du: 表自身の width が min-content / max-content / fit-content のときは、縮める下限に列ごとの最小内容幅を使う
                    # （均等に縮めると、折り返せない内容が隣の列と重なる）。合計が room に収まらないときだけ従来の縮小へ落とす。
                    floors = [1] * count
                    for cells in rows:
                        for cell, column, span in cells:
                            if span == 1:
                                floors[column] = max(floors[column], min(self.measure(cell.blocks, True, "hard"), natural[column]))
                    # またがるセルは、またがる列の幅と間隔の合計がそのセルの最小内容幅を下回らないよう、最後の列の下限を広げる。
                    # 列を共有する交差した colspan でも合計が過大にならないよう、右端の列が小さい順に（区間の被覆と同じ貪欲法で）広げる。
                    spans = sorted(((column + span, column, span, cell) for cells in rows for cell, column, span in cells if span > 1),
                                   key=lambda item: item[:3])
                    for end, column, span, cell in spans:
                        need = min(self.measure(cell.blocks, True, "hard"), available)
                        have = sum(floors[column:end]) + (span - 1) * gap
                        if need > have:
                            floors[end - 1] += need - have
                    if sum(floors) > room:
                        floors = None
                if floors is not None:
                    natural_before = list(natural)
                    cap = max(natural)
                    while cap > 1 and sum(max(f, min(w, cap)) for f, w in zip(floors, natural)) > room:
                        cap -= 1
                    wide = [column for column, w in enumerate(natural) if w > cap and floors[column] <= cap]
                    for column, w in enumerate(natural):
                        natural[column] = max(floors[column], min(w, cap))
                    extra = room - sum(natural)
                    for column in wide:   # 余りは、縮めた列へ 1 字ずつ（従来の縮小と同じ）
                        if extra > 0 and natural[column] < natural_before[column]:
                            natural[column] += 1
                            extra -= 1
                else:
                    # 狭い列は自然な幅のまま残し、残りの幅を広い列で等しく分ける。
                    rest, left = room, count
                    for w in sorted(natural):
                        if w * left > rest:
                            break
                        rest, left = rest - w, left - 1
                    cap, extra = divmod(rest, left)
                    for column, w in enumerate(natural):
                        if w > cap:
                            natural[column] = cap + (extra > 0)
                            extra -= 1
            return natural

        # 段6dz: セルの width / min-width / max-width の fit-content（引数なし）の「利用できる幅」は、表の幅（room）から対象列以外の列の
        # 優先幅（上で求めた各列の幅。指定幅・上下限・col を反映済み）を引いた残り。列間隔は room から除いてあり、列ごとに 1 回だけ数える。
        # 基準が循環する配置（複数の列に fit-content のセル・colspan のセル・表自身の内在寸法）は従来どおり表の幅（上下限）・列幅（配置）を使う。
        # 対象かどうかは、新しい解決の前の配置時の列幅（settle 後）で calc() を評価した、実際に有効な指定で判定する（候補があるときだけ求める）。
        fit_cells = self.fit_cells(table, rows, lambda: settle(list(natural)), gap, size, scale)
        # 段6eh: 表自身の罫線（外縁の辺の (太さ, 線種の順位)、hidden の辺、線種の順位表）。列の罫線との競合解決に使う。
        outer_edges = None
        if table.collapse and not table.implicit:
            frame = table_frame(table)
            if frame is not None and frame.edges is not EMPTY_EDGES:
                order = {"solid": 3, "dashed": 2, "dotted": 1}
                widths = {side: (e.width, order.get(e.style, 0)) for side, e in enumerate(frame.edges)
                          if e.width and e.style not in ("none", "hidden")}
                shut = {side for side, e in enumerate(frame.edges) if e.style == "hidden"}
                outer_edges = (widths, shut, order) if widths or shut else None
        fit_ids = {id(cell) for cell, _ in fit_cells}
        if fit_cells:
            if table.fixed:
                # 段6ec: 固定配置では、対象の列が広がると他の列が押し縮められる。対象のセル自身の上下限（内在寸法・長さ）を外した列幅
                # （固定配置の規則どおりの幅）から他の列の幅を求める。
                saved = [(cell, cell.intrinsic, cell.min_width, cell.max_width) for cell, _ in fit_cells]
                for cell, *_ in saved:
                    cell.intrinsic = cell.min_width = cell.max_width = None
                base = arrange()
                for cell, keyword, low, high in saved:
                    cell.intrinsic, cell.min_width, cell.max_width = keyword, low, high
                others = sum(base) - base[fit_cells[0][1]]
            else:
                others = sum(natural) - natural[fit_cells[0][1]]
            for cell, column in fit_cells:
                cell.fit = room - others
            natural = arrange()
        settle(natural)
        fit_px = (fit_cells[0][0].fit if fit_cells else 0) * size if fit_cells else None
        for cell, _ in fit_cells:
            cell.fit = None
        starts = []
        for column, w in enumerate(natural):
            starts.append(starts[-1] + natural[column - 1] + gap if starts else 0)
        color = table.style.color
        row_tops = []
        row_ys = []
        row_bottoms = []
        spanned = []
        paints = []
        boundary = {}
        leftown = {}
        hidden_at = set()
        # 段6ce: 列要素・列グループ自身の hidden の境界（列の番号, 辺）。その境界に向き合う隣の列の罫線も描かない。
        col_hide = set()
        for c, paint in enumerate(table.col_paint):
            for side in (paint[2] if paint else ()):
                if side == 3:
                    col_hide.update(((c, 3), (c - 1, 1)))
                elif side == 1:
                    col_hide.update(((c, 1), (c + 1, 3)))
        real.col_hide = col_hide
        placed = []
        boxes = []
        refs = {}
        seps = []
        geo = {}
        for index, cells in enumerate(rows):
            bottom = y
            first_run = len(out)
            row_tops.append(first_run)
            row_ys.append(y)
            heights = self.custom_heights
            edges = []
            cell_starts = []
            cell_info = []
            for cell, column, span in cells:
                cell_starts.append(len(out))
                left = starts[column]
                right = starts[column + span - 1] + natural[column + span - 1]
                if column and cell.visible and not (
                        cell.hide_empty and not table.collapse and self.blocks_empty(cell.blocks)):
                    edges.append(x + (left - (gap + 1) // 2) * size)
                start = len(out)
                before = self.box_count
                if fit_px is not None and id(cell) in fit_ids:
                    cell.intrinsic.fit = fit_px
                cell_bottom = self.place(cell.blocks, x + left * size,
                                         (right - left) * size, y, out,
                                         bold or cell.header)
                if cell.intrinsic is not None:
                    cell.intrinsic.fit = None
                if cell.attr_height:
                    # 段6bw: height 属性。中身が超えるときは伸ばし、切り詰めない。
                    cell_bottom = max(cell_bottom, y + round(cell.attr_height * scale))
                bottom = max(bottom, cell_bottom)
                # セル上部の余白は描画位置に残し、先頭行のコピー位置を揃える。
                if start < len(out) and before != self.box_count:
                    first_normal = next((r for r in out[start:] if not r.get("fixed")), None)
                    if first_normal is not None and first_normal["y"] > y:
                        first = first_normal["y"]
                        for run in out[start:]:
                            if not run.get("fixed") and run["y"] == first:
                                run["dy"] = run.get("dy", 0) + first - y
                                run["y"] = y
                content = cell_bottom - y
                if cell.fixed_height:
                    # 段6bv: height を指定したセルの vertical-align は、指定した高さではなく中身の高さで揃える。
                    texts = [r for r in out[start:] if r.get("text") and not r.get("fixed")]
                    if texts:
                        content = min(content, max(r["y"] + r.get("dy", 0) + r["size"] * 5 // 4 for r in texts) - y)
                cell_info.append((cell, start, len(out), content))
                if cell.visible and not (cell.hide_empty and not table.collapse and self.blocks_empty(cell.blocks)):
                    ref = self.cell_border(out, start, x + left * size, x + right * size, cell)
                    refs[id(cell)] = ref
                    geo[id(cell)] = (x + left * size, x + right * size)
                    # セル自身の罫線は、実際に描かれる（枠の参照が取れる）ときだけ境界の判定と列の罫線の抑制に使う。
                    own = cell.own_sides if ref is not None else {}
                    if table.collapse and cell.hidden:
                        # 段6cb: hidden の辺（左は最初の列の左、右は最後の列の右）。列の罫線もその辺には描かない。
                        for r in range(index, index + cell.rowspan):
                            if 3 in cell.hidden:
                                hidden_at.add((r, column, 3))
                            if 1 in cell.hidden:
                                hidden_at.add((r, column + span - 1, 1))
                    for c in range(column, column + span):
                        paint = table.col_paint[c] if c < len(table.col_paint) else None
                        # 境界（列 c の右）に実際に描かれる同種の線を行ごとに記録する。左の列の右辺（その列に指定があるとき）、
                        # またはセル自身の右端の右辺。列の指定の有無にかかわらず記録する。
                        edge = next((line[1:] for line in paint[1] if line[0] == 1), None) if paint else None
                        if 1 not in own:
                            if edge:
                                for r in range(index, index + cell.rowspan):
                                    boundary.setdefault((r, c), set()).add(edge)
                        elif c == column + span - 1:
                            boundary.setdefault((index, c), set()).add(own[1])
                        if c == column and 3 in own:
                            leftown.setdefault((index, c), set()).add(own[3])
                        if paint and table.collapse and outer_edges:
                            # 段6eh: 表自身の罫線のほうが強い（太い、同じ太さで線種が上）外縁の辺には、列・列グループの罫線を描かない。
                            # 同順位なら列が勝つ（表自身の罫線を省く側は従来どおり）。表の hidden の辺は列の罫線も描かない。
                            kept_lines = tuple(
                                line for line in paint[1]
                                if not ((line[0] == 0 and index == 0 or line[0] == 2 and index + cell.rowspan >= len(rows)
                                         or line[0] == 3 and c == 0 or line[0] == 1 and c == count - 1)
                                        and (line[0] in outer_edges[1]
                                             or (line[0] in outer_edges[0]
                                                 and (line[1], outer_edges[2].get(line[2], 0)) < outer_edges[0][line[0]]))))
                            if kept_lines != paint[1]:
                                paint = (paint[0], kept_lines, paint[2]) if paint[0] or kept_lines or paint[2] else None
                        if paint:
                            paints.append((index, cell, x + starts[c] * size, x + (starts[c] + natural[c]) * size, paint,
                                           c, (boundary, leftown, hidden_at) if table.collapse else None, own,
                                           (column, column + span - 1)))
                    if cell.own_bg or paper:
                        backgrounds.append((index, min(len(rows) - 1, index + cell.rowspan - 1), *geo[id(cell)], cell.own_bg or paper))
                    placed.append((index, cell, column, span, ref))
                    if ref is not None:
                        boxes.append((index, min(len(rows) - 1, index + cell.rowspan - 1), ref))
            applied = {}
            # 段6br: 表セル（td/th）の vertical-align（top / middle / bottom / baseline）。
            if any(c.valign is not None for c, _, _, _ in cell_info):
                has_baseline = any(c.valign is not None and c.valign not in ("top", "middle", "bottom")
                                   for c, _, _, _ in cell_info)
                bl_cells = []
                max_bl = 0
                if has_baseline:
                    for c, s_idx, e_idx, ch in cell_info:
                        if c.valign not in ("top", "middle", "bottom"):
                            first_txt = next((r for r in out[s_idx:e_idx] if r.get("text") and not r.get("fixed")), None)
                            if first_txt is not None:
                                bl = (first_txt["y"] + first_txt.get("dy", 0) + first_txt["size"]) - y
                                bl_cells.append((s_idx, e_idx, ch, bl))
                                max_bl = max(max_bl, bl)
                for s_idx, e_idx, ch, bl in bl_cells:
                    dy = max(0, max_bl - bl)
                    if dy:
                        self.move_rows(out, s_idx, 0, dy, stop=e_idx)
                        bottom = max(bottom, y + ch + dy)
                row_h = bottom - y
                for c, s_idx, e_idx, ch in cell_info:
                    if c.rowspan > 1 and c.valign in ("middle", "bottom"):
                        # 段6bx: 跨ぐ行全体で揃えるため、最初の行ではずらさない（place_table で処理）。
                        continue
                    if c.valign == "middle":
                        dy = max(0, (row_h - ch) // 2)
                    elif c.valign == "bottom":
                        dy = max(0, row_h - ch)
                    else:
                        dy = 0
                    if dy:
                        self.move_rows(out, s_idx, 0, dy, stop=e_idx)
                    applied[id(c)] = dy
                    if c.valign in ("middle", "bottom") and refs.get(id(c)) is not None:
                        # 段6eu: 枠はセル箱（その行の高さ全体）に固定し、揃えるのは内容だけ。内容と一緒に動いた枠を行の上端から下端へ戻す。
                        run, at = refs[id(c)]
                        left, top, right, _, lines = run["borders"][at]
                        run["borders"][at] = (left, top - dy, right, bottom, lines)
            row_bottoms.append(bottom)
            # 段6eu: 行を跨がないセルも、余りで行が高くなったときに、伸びた行（セル箱）の中で揃え直せるよう控える（適用済みのずれを添える）。
            spanned.extend((c, s_idx, e_idx, ch, index, refs.get(id(c)), applied.get(id(c), 0)) for c, s_idx, e_idx, ch in cell_info
                           if c.valign in ("middle", "bottom"))
            own_seps = []
            seps.append((index, list(edges), y, bottom, own_seps))
            # 行間に罫線だけの行を作ると、その分まで本文に混ざる。
            if any("copy_line" in run and not run.get("fixed") for run in out[first_run:]):
                # 同じ高さに重なる行をセルごとに数え、他のセルと罫線にも同じ行番号を使う。
                lines = {}
                cell_starts.append(len(out))
                for start, stop in zip(cell_starts, cell_starts[1:]):
                    numbers = {}
                    for run in out[start:stop]:
                        if run.get("fixed") or run.get("decoration"):
                            continue
                        pos = run["y"]
                        at_y = numbers.setdefault(pos, {})
                        key = tuple(run.get("copy_line", ()))
                        number = at_y.setdefault(key, len(at_y))
                        run["copy_line"] = (first_run, pos, number)
                        lines[run["copy_line"]] = (lines.get(run["copy_line"], True)
                                                   and run.get("clipped", False))
                for key, clipped in lines.items():
                    if y <= key[1] < bottom or (clipped and key[1] == bottom):
                        for edge in edges:
                            out.append(dict(tag="table", text=SEPARATOR, x=edge, y=key[1],
                                            size=size, color=color, copy_line=key, clipped=clipped))
                            own_seps.append(out[-1])
                y = bottom + row_gap
                continue
            if heights != self.custom_heights:
                tops = sorted({row["y"] for row in out[first_run:] if not row.get("fixed") and not row.get("decoration")})
            else:
                tops = range(y, bottom, step)
            for line in tops:
                for edge in edges:
                    out.append(dict(tag="table", text=SEPARATOR, x=edge, y=line,
                                    size=size, color=color))
                    own_seps.append(out[-1])
            y = bottom + row_gap
        y = y - row_gap if rows else y

        def finish_grid(ys, bottoms):
            # 段6ex: 未指定も含め、内容の位置にかかわらず枠を跨ぐ行全体に置く。
            # separate の middle / bottom は内容の移動時に枠を戻す。余りの伸長は段6esで行う。
            # collapse は余り配分後のセル箱に全ての枠を置いてから、隠す区間・競合を解決する。
            for index, cell, _, _, ref in placed:
                if ref is None or (not table.collapse and cell.valign not in (None, "top", "baseline")):
                    continue
                end = min(len(rows) - 1, index + cell.rowspan - 1)
                run, at = ref
                left, _, right, _, lines = run["borders"][at]
                run["borders"][at] = (left, ys[index], right, bottoms[end], lines)
            if not table.collapse:
                return
            col_x = {c: (x + starts[c] * size, x + (starts[c] + natural[c]) * size) for c in range(len(natural))}
            real.omit, real.derived, real.row_borders, real.row_winners = self.merge_borders(
                table, placed, rows, geo, ys, bottoms, col_x)

        if table.collapse:
            # 段6es・6ew: collapse の枠は、place_table が余りを配って内容を揃えたあとに、最終のセル箱で競合解決して置く
            # （finish_grid）。ここでの個別の伸長（boxes）は使わない。
            boxes = []
        return y, (row_tops, row_ys, row_bottoms, spanned, paints, boxes, seps, backgrounds, finish_grid)

    @staticmethod
    def cell_border(out, start, left, right, cell):
        # 段6bz: 置いた直後のセルの罫線（セルの枠は先頭の行に載る）。位置がセルの幅と合わなければ None。
        if start >= len(out) or not cell.own_sides:
            return None
        entries = out[start].get("borders")
        if entries and entries[-1][0] == left and entries[-1][2] == right:
            return out[start], len(entries) - 1
        return None

    def merge_borders(self, table, placed, rows, geo, row_ys, row_bottoms, col_x=None):
        # 段6bz・6ca: border-collapse: collapse の罫線の統合。隣り合うセルの辺（左のセルの右罫線と右のセルの左罫線、
        # 上のセルの下罫線と下のセルの上罫線）が重なるときは、CSS の競合解決の規則で 1 本にする。
        #   1. 太い罫線が勝つ。 2. 同じ太さなら線種（solid > dashed > dotted）。
        #   3. なお同じなら色が違っても左・上のセルが勝つ（CSS 2.1 の同種の要素どうしの規則。色だけが違う場合も含む）。
        # 負けた側は、重なる区間だけを省く（辺の一部だけが重なるときは、重ならない区間を別の線に分けて残す）。
        # 表自身の罫線に外縁の辺が勝つ区間は omit で表の描画から除く。
        order = {"solid": 3, "dashed": 2, "dotted": 1}

        def rank(line):
            return line[1], order.get(line[2], 0)

        frame = table_frame(table) if not table.implicit else None
        zoom = self.zoom // 100
        outer = {side: (side, e.width * zoom, e.style, e.color) for side, e in enumerate(frame.edges)
                 if e.width and e.style != "none"} if frame is not None else {}
        # 段6cb: 表自身の hidden の辺は、外縁のセルの辺を描かない（hidden が最優先）。
        outer_hidden = {side for side, e in enumerate(frame.edges) if e.style == "hidden"} if frame is not None else set()
        last_row = len(rows) - 1
        count = max((column + span for _, _, column, span, _ in placed), default=0)
        items = []
        grid = {}
        for index, cell, column, span, ref in placed:
            if ref is not None:
                run, at = ref
                left, top, right, bottom, kept = run["borders"][at]
            else:
                # 罫線のない（または hidden の辺だけの）セル。位置は行と列の範囲から求める。
                (left, right), kept = geo[id(cell)], []
                top, bottom = row_ys[index], row_bottoms[min(last_row, index + cell.rowspan - 1)]
            lines = {line[0]: tuple(line) for line in kept}
            # 辺ごとの残る区間（縦の辺は y、横の辺は x の範囲）。
            segments = {side: [(top, bottom) if side in (1, 3) else (left, right)] for side in lines}
            item = dict(cell=cell, ref=ref, rows=(index, min(last_row, index + cell.rowspan - 1)),
                        cols=(column, column + span - 1), lines=lines, segments=segments, box=(left, top, right, bottom),
                        extent={})
            span_y = (row_ys[item["rows"][0]], row_bottoms[item["rows"][1]])
            item["extent"].update({0: (left, right), 2: (left, right), 1: span_y, 3: span_y})
            items.append(item)
            for r in range(item["rows"][0], item["rows"][1] + 1):
                for c in range(column, column + span):
                    grid.setdefault((r, c), item)

        # 段6ce: 列要素・列グループ・HTML の行・行グループの hidden の辺を、そのセルの辺に写す。
        # 列は境界の左右・表の上下端、行・行グループは行（行グループ）の左端・右端のセルの左右と、上下の端の行のセルの上下。
        def col_hidden(column, side):
            paint = table.col_paint[column] if 0 <= column < len(table.col_paint) else None
            return paint is not None and side in paint[2]

        starts_at = {}
        group_rows = {}
        for item in items:
            starts_at.setdefault(item["rows"][0], []).append(item)
            gid = item["cell"].group_id
            if gid:
                low, high = group_rows.get(gid, (item["rows"][0], item["rows"][1]))
                group_rows[gid] = min(low, item["rows"][0]), max(high, item["rows"][1])
        for item in items:
            cell = item["cell"]
            row0, row1 = item["rows"]
            col0, col1 = item["cols"]
            # 段6eg: 同幅・同線種ではセル > 行 > 行グループ。別のセルとの競合にも出所を残す。
            item["priority"] = {}
            first, last = group_rows.get(cell.group_id, (row0, row1))
            for priority, candidates in ((0, cell.group_lines), (1, cell.row_lines)):
                for side, width, style, color in candidates:
                    if (side == 3 and col0 != 0) or (side == 1 and col1 + 1 != count):
                        continue
                    if priority == 0 and ((side == 0 and row0 != first) or (side == 2 and row1 != last)):
                        continue
                    line = (side, width * zoom, style, color)
                    current = item["lines"].get(side)
                    if current and (rank(current), item["priority"].get(side, 2)) >= (rank(line), priority):
                        continue
                    item["lines"][side] = line
                    item["priority"][side] = priority
                    item["segments"][side] = [item["extent"][side]]
            derived = set()
            if col_hidden(col0, 3) or col_hidden(col0 - 1, 1):
                derived.add(3)
            if col_hidden(col1, 1) or col_hidden(col1 + 1, 3):
                derived.add(1)
            if row0 == 0 and any(col_hidden(c, 0) for c in range(col0, col1 + 1)):
                derived.add(0)
            if row1 == last_row and any(col_hidden(c, 2) for c in range(col0, col1 + 1)):
                derived.add(2)
            peers = starts_at[row0]
            for hidden_set, first, last in ((cell.row_hidden, row0, row1),
                                            (cell.group_hidden, group_rows.get(cell.group_id, (row0, row1))[0],
                                             group_rows.get(cell.group_id, (row0, row1))[1])):
                if not hidden_set:
                    continue
                if 0 in hidden_set and row0 == first:
                    derived.add(0)
                if 2 in hidden_set and row1 == last:
                    derived.add(2)
                if 3 in hidden_set and col0 == min(p["cols"][0] for p in peers):
                    derived.add(3)
                if 1 in hidden_set and col1 == max(p["cols"][1] for p in peers):
                    derived.add(1)
            item["hidden"] = frozenset(cell.hidden) | derived
            # 隠した辺そのもの（セル自身の罫線）も描かない。
            for side in derived:
                if side in item["segments"]:
                    item["segments"][side] = []

        omit = []

        def hide(hider, side, other, other_side):
            # 段6cb: hidden の辺と向き合う隣の辺は、重なる区間を描かない。
            if side in hider["hidden"] and other_side in other["segments"]:
                low, high = hider["extent"][side]
                other["segments"][other_side] = subtract(other["segments"][other_side], low, high)

        def column_line(column, side):
            paint = table.col_paint[column] if 0 <= column < len(table.col_paint) else None
            return next(((side, w * zoom, st, col) for s, w, st, col in paint[1] if s == side), None) if paint else None

        def cell_sides(item):
            return item["cell"].own_sides or ()

        def column_self(item, side):
            # 段6cg: セル自身の左右の辺（左辺はその列の左、右辺はその列の右）より列の罫線が強い（太い、または同じ太さで線種が上）とき、
            # セルの辺を列の罫線に置き換える（セルの辺を省き、列の罫線を paint_columns が描く）。同順位ではセルが勝つ。
            line = item["lines"].get(side)
            if line is None:
                return
            column = item["cols"][1] if side == 1 else item["cols"][0]
            mine = column_line(column, side)
            if mine is not None and rank(mine) > rank(line) and side not in item["hidden"]:
                item["segments"][side] = []

        def column_over(item, side):
            # 段6cb: 隣の列（列要素・列グループ）の罫線が、このセルの辺より強い（太い、または同じ太さで線種が上）とき、
            # 列の罫線が実際に描かれる行（隣のセルがあり、そのセル自身にその辺の罫線がない）の区間だけを省く。
            line = item["lines"].get(side)
            if line is None:
                return
            column = item["cols"][0] - 1 if side == 3 else item["cols"][1] + 1
            mine = column_line(column, 1 if side == 3 else 3)
            if mine is None or not rank(mine) > rank(line):
                return
            for r in range(item["rows"][0], item["rows"][1] + 1):
                other = grid.get((r, column))
                if other is None or other is item or not (
                        other["cols"][1] == column if side == 3 else other["cols"][0] == column):
                    continue
                theirs = other["lines"].get(1 if side == 3 else 3)
                if other["ref"] is not None and (1 if side == 3 else 3) in other["cell"].own_sides and not (
                        theirs is not None and rank(mine) > rank(theirs)):
                    # 段6cg: 隣のセル自身の辺があっても、列の罫線のほうが強ければ、列の罫線に置き換わる（隣の辺も省かれる）。
                    continue
                item["segments"][side] = subtract(item["segments"][side], row_ys[r], row_bottoms[r])

        subtract = subtract_ranges

        def contest(first, side_first, second, side_second):
            # first は左・上、second は右・下のセル。重なる区間の勝ち負けを決め、負けた側から省く。
            a, b = first["lines"].get(side_first), second["lines"].get(side_second)
            if a is None or b is None:
                return
            if (rank(b), second["priority"].get(side_second, 2)) > (rank(a), first["priority"].get(side_first, 2)):
                loser, side = first, side_first
            else:
                loser, side = second, side_second
            for low_a, high_a in list(first["segments"][side_first]):
                for low_b, high_b in list(second["segments"][side_second]):
                    low, high = max(low_a, low_b), min(high_a, high_b)
                    if high > low:
                        loser["segments"][side] = subtract(loser["segments"][side], low, high)

        for item in items:
            row0, row1 = item["rows"]
            col0, col1 = item["cols"]
            # 左隣（この行の範囲で、この辺の左にあるセル）と、上隣（この列の範囲で、この辺の上にあるセル）。
            for left in {id(n): n for r in range(row0, row1 + 1) if (n := grid.get((r, col0 - 1))) is not None}.values():
                if left is not item and left["cols"][1] == col0 - 1:
                    contest(left, 1, item, 3)
                    hide(left, 1, item, 3)
                    hide(item, 3, left, 1)
            for above in {id(n): n for c in range(col0, col1 + 1) if (n := grid.get((row0 - 1, c))) is not None}.values():
                if above is not item and above["rows"][1] == row0 - 1:
                    contest(above, 2, item, 0)
                    hide(above, 2, item, 0)
                    hide(item, 0, above, 2)
            column_over(item, 3)
            column_over(item, 1)
            column_self(item, 3)
            column_self(item, 1)
            # 段6ce: 上下の辺は、列要素・列グループの罫線がセル自身の罫線より強い（太い、または同じ太さで線種が上）とき、
            # 列の罫線が描かれる区間だけセルの辺を描かない（描くのは place_table_rows）。
            for side, edge in ((0, row0 == 0), (2, row1 == last_row)):
                line = item["lines"].get(side)
                if edge and line is not None and side not in item["hidden"] and col_x:
                    for c in range(col0, col1 + 1):
                        mine = column_line(c, side)
                        if mine is not None and c in col_x and rank(mine) > rank(line):
                            item["segments"][side] = subtract(item["segments"][side], *col_x[c])
            for side, edge in ((0, row0 == 0), (2, row1 == last_row), (3, col0 == 0), (1, col1 + 1 == count)):
                line, table_line = item["lines"].get(side), outer.get(side)
                if edge and side in outer_hidden and side in item["segments"]:
                    item["segments"][side] = []
                def widen(low, high, item=item, side=side):
                    # 表の端のセルの辺は、表の枠の角まで（表の罫線の端まで）を覆う。
                    first, final = (item["cols"][0] == 0, item["cols"][1] + 1 == count) if side in (0, 2) else (
                        item["rows"][0] == 0, item["rows"][1] == last_row)
                    return side, -(1 << 30) if first else low, (1 << 30) if final else high

                if edge and side in item["hidden"]:
                    # 段6ce: hidden のセルの辺と重なる区間は、表自身の罫線も描かない。
                    omit.append(widen(*item["extent"][side]))
                elif edge and line is not None and table_line is not None and side in item["segments"]:
                    if rank(table_line) > rank(line) or table_line[1:] == line[1:]:
                        item["segments"][side] = []
                    else:
                        # 段6ce: セルの辺のほうが強い（太い、同じ太さで線種が上、または同順位で色だけが違う）ときは、
                        # CSS の優先（セル > 表）に従い、セルの辺が残る区間だけ表の罫線を描かない。
                        omit.extend(widen(low, high) for low, high in item["segments"][side])
                if edge and table_line is not None and side not in outer_hidden and side not in item["hidden"]:
                    # 段6cf: 列要素・列グループの罫線が表自身の罫線より強い（太い、同じ太さで線種が上、または同順位で色だけが違う。
                    # CSS 2.1 の優先は列 > 列グループ > 表）ときは、列の罫線が描かれる区間だけ表の罫線を描かない。
                    # 列の罫線が描かれるのは、セル自身がその辺に罫線を持たない（上下はセルより強い）区間。
                    for c in (range(col0, col1 + 1) if side in (0, 2) else [col0 if side == 3 else col1]):
                        mine = column_line(c, side)
                        if mine is None or not (rank(mine) > rank(table_line)
                                                or (rank(mine) == rank(table_line) and mine[3] != table_line[3])):
                            continue
                        if side in (0, 2):
                            if line is not None and not rank(mine) > rank(line):
                                continue
                            if c in col_x:
                                low, high = col_x[c]
                                omit.append((side, -(1 << 30) if c == 0 else low, (1 << 30) if c + 1 == count else high))
                        elif line is None or rank(mine) > rank(line):
                            omit.append(widen(*item["extent"][side]))
        row_borders = []
        row_winners = {}
        for item in items:
            # 行の辺は短いセルの枠ではなく行全体の高さに合わせる。セルに枠がなくても描く。
            left, right = geo[id(item["cell"])]
            top, bottom = item["extent"][3]
            for side in item["priority"]:
                line = item["lines"][side]
                row_winners.setdefault(id(item["cell"]), {})[side] = (line[1] // zoom, line[2], line[3])
                for a, b in item["segments"][side]:
                    row_borders.append((left, a, right, b, [line]) if side in (1, 3)
                                       else (a, top, b, bottom, [line]))
                item["segments"][side] = []
            if item["ref"] is None:
                continue
            run, at = item["ref"]
            left, top, right, bottom, kept = run["borders"][at]
            keep, extra = [], []
            for line in kept:
                side = tuple(line)[0]
                parts = item["segments"][side]
                full = (top, bottom) if side in (1, 3) else (left, right)
                if parts == [full]:
                    keep.append(line)
                elif side in (1, 3):
                    extra.extend((left, a, right, b, [line]) for a, b in parts)
                else:
                    extra.extend((a, top, b, bottom, [line]) for a, b in parts)
            run["borders"][at] = (left, top, right, bottom, keep)
            run["borders"].extend(extra)
        # 列の間（1 字分の区切り）を挟んで隣り合う区間は、続けて省く（セルの辺が勝つ辺に区切りの分の表の罫線を残さない）。
        merged = []
        for entry in sorted(omit):
            if merged and merged[-1][0] == entry[0] and entry[1] - merged[-1][2] <= 16 * zoom:
                merged[-1] = (entry[0], merged[-1][1], max(merged[-1][2], entry[2]))
            else:
                merged.append(entry)
        derived = {id(item["cell"]): set(item["hidden"] - item["cell"].hidden) for item in items}
        return merged, derived, row_borders, row_winners

    def table_gaps(self, table):
        # 段6bt: border-spacing（separate のときだけ）。横は列の間隔（字数。最小 1）、縦は行の間の高さ。
        scale = self.zoom // 100
        size = 16 * scale
        if table.spacing is None or table.collapse:
            return 1, 0
        step = size * 5 // 4
        return max(1, round(table.spacing[0] * scale / size)), round(table.spacing[1] * scale / step) * step

    def column_chars(self, table, index, first=()):
        # 列要素の width（固定配置では先頭行のセルの width）を字数へ。割合は表の幅が定まる前なので 0 として扱う。
        # first は table_grid が決めた見た目の先頭行の (セル, 列, span)。column_widths と同じ列位置で引く。
        spec = table.cols[index] if index < len(table.cols) else None
        if spec is None and table.fixed:
            for cell, column, span in first:
                if column == index and span == 1:
                    spec = cell.width
                    break
        if spec is None:
            return 0
        scale = self.zoom // 100
        px = pixels(spec, 0, scale, None)
        return max(1, round(px / (16 * scale))) if px else 0

    def column_limits(self, table, rows, room, size, scale):
        self.resolve_cell_borders(table, rows)   # 段6ee: collapse の競合解決後の枠線幅
        # 段6bx: 列ごとの min-width / max-width（字数）。列要素とセルから集める。
        # 固定配置では先頭行のセルだけ、自動配置では全行の単一列セルを見る。colspan のセルは見ない。
        def chars(spec):
            px = pixels(spec, max(0, room) * size, scale, None)
            return None if not px else max(1, round(px / size))

        mins, maxs = [], []

        def ensure(column):
            while len(mins) <= column:
                mins.append(None)
                maxs.append(None)

        def merge(column, low, high):
            ensure(column)
            low, high = chars(low) if low is not None else None, chars(high) if high is not None else None
            if low is not None:
                mins[column] = low if mins[column] is None else max(mins[column], low)
            if high is not None:
                maxs[column] = high if maxs[column] is None else min(maxs[column], high)

        for column, limits in enumerate(table.col_limits):
            merge(column, limits[0], limits[1])
        for cells in (rows[:1] if table.fixed else rows):
            for cell, column, span in cells:
                if span == 1:
                    merge(column, self.cell_bound(cell, "lo", room, size, scale), self.cell_bound(cell, "hi", room, size, scale))
        return mins, maxs

    def apply_column_limits(self, table, rows, natural, room, size, scale, target=None, fill=False):
        # 段6bx: 列幅を min-width / max-width の範囲へ寄せる（min-width が優先）。
        # target があるときは、寄せた分を上限・下限に達していない列で均して合計を target に近づける。
        mins, maxs = self.column_limits(table, rows, room, size, scale)
        mins += [None] * (len(natural) - len(mins))
        maxs += [None] * (len(natural) - len(maxs))
        if not any(v is not None for v in mins + maxs):
            return False
        for column in range(len(natural)):
            if maxs[column] is not None:
                natural[column] = min(natural[column], maxs[column])
            if mins[column] is not None:
                natural[column] = max(natural[column], mins[column])
            natural[column] = max(1, natural[column])
        if target is None:
            return True
        diff = target - sum(natural)
        while diff > 0:
            cand = [c for c in range(len(natural)) if maxs[c] is None or natural[c] < maxs[c]]
            if not cand:
                break
            share, extra = divmod(diff, len(cand))
            moved = 0
            for position, column in enumerate(cand):
                give = share + (position < extra)
                if maxs[column] is not None:
                    give = min(give, maxs[column] - natural[column])
                natural[column] += give
                moved += give
            if not moved:
                break
            diff -= moved
        if diff > 0 and fill:
            # 段6bz: 全ての列が max-width に達して余りが残るときは、max-width を超えても表の幅へ満たす
            # （表の幅が決まる配置では、表の幅が列の上限より優先）。余りは左の列から 1 字ずつ多く配る。
            share, extra = divmod(diff, len(natural))
            for column in range(len(natural)):
                natural[column] += share + (column < extra)
            diff = 0
        while diff < 0:
            cand = [c for c in range(len(natural)) if natural[c] > max(1, mins[c] or 1)]
            if not cand:
                break
            share, extra = divmod(-diff, len(cand))
            moved = 0
            for position, column in enumerate(cand):
                take = min(share + (position < extra), natural[column] - max(1, mins[column] or 1))
                natural[column] -= take
                moved += take
            if not moved:
                break
            diff += moved
        return True

    def grow_columns(self, table, rows, natural, room, size, scale):
        # 段6ca: 自動配置の余りを、各列の幅に比例して配る（max-width に達した列には配らない）。
        # 全ての列が上限に達して余りが残るときは、表の幅を優先して上限を超えて左の列から 1 字ずつ配る（段6bz の固定配置と同じ）。
        diff = room - sum(natural)
        if diff <= 0 or not natural:
            return
        maxs = self.column_limits(table, rows, room, size, scale)[1]
        maxs += [None] * (len(natural) - len(maxs))
        while diff > 0:
            cand = [c for c in range(len(natural)) if maxs[c] is None or natural[c] < maxs[c]]
            if not cand:
                break
            total = sum(natural[c] for c in cand)
            moved = 0
            for column in cand:
                give = diff * natural[column] // total
                if maxs[column] is not None:
                    give = min(give, maxs[column] - natural[column])
                natural[column] += give
                moved += give
            for column in cand:
                if moved >= diff:
                    break
                if maxs[column] is None or natural[column] < maxs[column]:
                    natural[column] += 1
                    moved += 1
            diff -= moved
        if diff > 0:
            share, extra = divmod(diff, len(natural))
            for column in range(len(natural)):
                natural[column] += share + (column < extra)

    def fit_cells(self, table, rows, settled, gap, size, scale):
        # 段6dz: 利用できる幅を表の幅と他の列から決める fit-content（引数なし）のセル（セル, 列）。循環する配置では空。
        # 対象は単一の列だけ（複数の列に同時にあると互いの優先幅が循環する）。colspan のセルがあるとき、表自身の width が内在寸法のとき、
        # 実際に有効な指定は、配置時にセルが受け取る幅（settled() が返す、新しい解決の前の列幅）で
        # calc() を評価して判定する（calc(100% - 200px) など、基準幅で符号が変わる指定も配置と同じ結果にする）。
        own = own_frame(table.style) if not table.implicit else None
        if own is not None and own.intrinsic:
            return []
        found, widths = [], None
        # 段6ec: 固定配置では、列幅を決める先頭行のセルだけを数える（2 行目以降のセルは配置時の列幅を基準にする。従来どおり）。
        for cells in (rows[:1] if table.fixed else rows):
            for cell, column, span in cells:
                if not has_fit(cell.intrinsic):
                    continue
                if widths is None:
                    widths = settled()
                width = (sum(widths[column:column + span]) + (span - 1) * gap) * size
                if fits_available(cell.intrinsic, width, scale):
                    if span != 1:
                        return []
                    found.append((cell, column))
        return found if len({column for _, column in found}) == 1 else []

    def resolve_cell_borders(self, table, rows):
        # 段6ee: border-collapse: collapse で、単一列セルの左右の競合解決後の枠線幅（px）を求めてセルへ残す。
        # 競合相手は隣のセル・列要素・表自身（端の列）。hidden の辺があればその境界は 0。線種・色の優先は
        # 幅が同じなら結果の幅に影響しないため、幅の最大値だけを見る。段6eg: 外縁では行・行グループも含む。
        # colspan セルは対象外（従来どおり）。
        if not table.collapse:
            return
        count = max((column + span for cells in rows for _, column, span in cells), default=0)
        frame = own_frame(table.style) if not table.implicit else None
        outer = {side: e.width for side, e in enumerate(frame.edges)
                 if e.width and e.style not in ("none", "hidden")} if frame is not None else {}
        outer_hidden = {side for side, e in enumerate(frame.edges) if e.style == "hidden"} if frame is not None else set()

        def col_line(column, side):
            paint = table.col_paint[column] if 0 <= column < len(table.col_paint) else None
            return next((w for s, w, _, _ in paint[1] if s == side), 0) if paint else 0

        # table_grid と同じく、rowspan は所属グループの実在行までに限る。
        # 列を詰めると行も減るため、罫線解決に使う rows から各グループの終端を求める。
        # 空の行（セルのない tr）もグループの実在行として数える。rows は table_grid の行（thead / tfoot を並べ替えた順）で、
        # 列を詰めた結果セルが全部消えた行だけが除かれているので、table.rows の行と順に突き合わせて所属グループを求める。
        group_end = {}
        position = 0
        for _, gid, cells in sorted(table.rows, key=lambda row: {"thead": -1, "tfoot": 1}.get(row[0], 0)):
            if position >= len(rows):
                break
            if cells and not (rows[position] and any(rows[position][0][0] is cell for cell in cells)):
                continue     # 詰めた列のセルだけの行（rows から除かれている）
            group_end[gid] = position + 1
            position += 1
        for r, cells in enumerate(rows):
            for cell, _, _ in cells:
                group_end[cell.group_id] = max(group_end.get(cell.group_id, 0), r + 1)

        def spanned_rows(r, cell):
            return range(r, min(group_end[cell.group_id], r + cell.rowspan))

        grid = {}
        for r, cells in enumerate(rows):
            for cell, column, span in cells:
                for rr in spanned_rows(r, cell):
                    for cc in range(column, column + span):
                        grid.setdefault((rr, cc), (cell, column, span))
        for r, cells in enumerate(rows):
            for cell, column, span in cells:
                if span != 1:
                    continue
                resolved = []
                for side, near, far in ((3, column - 1, 1), (1, column + 1, 3)):
                    edge = column == 0 if side == 3 else column + 1 == count
                    hidden = (side in cell.hidden or column_hidden(table, column, side)
                              or column_hidden(table, near, far)
                              or (edge and (side in outer_hidden or side in cell.row_hidden
                                            or side in cell.group_hidden)))
                    widths = [cell.own_sides.get(side, (0,))[0], col_line(column, side), col_line(near, far)]
                    if edge:
                        widths.append(outer.get(side, 0))
                        widths.extend(w for s, w, _, _ in cell.row_lines + cell.group_lines if s == side)
                    # rowspan でまたがる各行の競合相手を調べ、行ごとの解決幅の最大値を
                    # その辺の換算用罫線幅とする（途中の行の太い罫線・hidden も行ごとに効く）。
                    best = 0
                    for rr in spanned_rows(r, cell):
                        other = grid.get((rr, near))
                        neighbour = other[0] if other and other[0] is not cell and (
                            other[1] + other[2] - 1 == near if side == 3 else other[1] == near) else None
                        if hidden or (neighbour is not None and far in neighbour.hidden):
                            continue
                        width = max(widths)
                        if neighbour is not None:
                            width = max(width, neighbour.own_sides.get(far, (0,))[0])
                        best = max(best, width)
                    resolved.append(best)
                cell.resolved = tuple(resolved)

    def cell_extra(self, cell, room, size, scale):
        # 段6ee: content-box の内容寸法へ加える左右の余白・枠線（px、拡大率を掛ける前）。
        # border-box では指定が外寸なので加えない。collapse では競合解決後の枠線幅の半分ずつ
        # （解決前は自身の枠線の半分）。余白・枠線の比例縮小は配置（Box）と同じ扱いにそろえる。
        # セルの margin は仕様では無視されるが、既存の配置が inset として数えるため、長さ指定と
        # fit-content(<長さ>) の対照がずれないよう同じく数える（従来の近似のまま）。
        if cell.border_box:
            return 0
        padding = border = 0
        if cell.edges is not None:
            box = Box(cell.edges, max(0, room) * size, size, scale)
            border = (box.border[1] + box.border[3]) / scale
            padding = (box.inset[1] + box.inset[3]) / scale - border
        if cell.collapse:
            border = sum(cell.resolved) / 2 if cell.resolved is not None else border / 2
        return padding + border

    def cell_bound(self, cell, which, room, size, scale, outer=True):
        # 段6dy: セルの min-width（which="lo"）/ max-width（"hi"）。長さ・% の指定があればそれ、なければ内在寸法キーワード
        # （min-content / max-content / fit-content / fit-content(<長さ>)）を、セルの内容の最小・最大内容幅から長さへ換算して返す。
        # 段6ee: 長さ・%・calc() の指定は content-box の内容寸法として、余白・枠線を加えた列幅（外寸）へ換算する
        # （CSS Tables 3 §3.8.2 の offsets-adjusted。border-box は外寸のまま）。colspan セル（outer=False）は従来どおり。
        spec = cell.min_width if which == "lo" else cell.max_width
        if spec is not None:
            extra = self.cell_extra(cell, room, size, scale) if outer else 0
            if not extra:
                return spec
            if isinstance(spec, Relative):
                return Relative(f"calc(max(0px, {spec.source}) + {extra}px)", spec.cq)
            if spec[1]:
                return Relative(f"calc(max(0px, {spec[0]}%) + {extra}px)")
            return max(0, spec[0]) + extra, False
        keyword = cell.intrinsic
        item = getattr(keyword, which, None) if keyword else None
        if not item:
            return None

        def measured(least):
            if least not in cell.measured:
                cell.measured[least] = self.measure(cell.blocks, True, least)
            return cell.measured[least]

        def resolve(item):
            # 負になる calc() は配置時と同じく直前の内在寸法の指定へ戻る（ループで解く。連なる宣言の数で再帰しない）。
            while True:
                if item == "min-content":
                    return measured(True)
                if item == "max-content":
                    return measured(False)
                most, least = measured(False), measured(True)
                limit = item.limit
                if limit is None:
                    available = (room if cell.fit is None else cell.fit) if room > 0 else most
                else:
                    if isinstance(limit, Relative):
                        limit = limit._replace(cq=keyword.cq)
                    if percent_spec(limit) and room <= 0:
                        return None
                    px = pixels(limit, max(0, room) * size, scale, None)
                    if px is None or px < 0:
                        previous = item.previous if isinstance(item.limit, Relative) else None
                        if not isinstance(previous, (IntrinsicWidth, IntrinsicLimit)):
                            return None
                        item = previous
                        continue
                    if not keyword.border_box and outer:
                        # 測定値は枠線・余白を含む外寸。content-box の引数（内容幅）は、左右の余白・枠線を加えて外寸にそろえる（Codex 指摘）。
                        # 段6ee: 長さ指定と同じ換算（collapse は競合解決後の枠線幅の半分）。
                        px += self.cell_extra(cell, room, size, scale) * scale
                    elif not keyword.border_box and cell.edges is not None:
                        # colspan セルは従来どおり（対象外）。
                        box = Box(cell.edges, max(0, room) * size, size, scale)
                        px += box.inset[1] + box.inset[3]
                    available = px / size
                return min(most, max(least, round(available)))

        chars = resolve(item)
        return None if chars is None else (chars * size / scale, False)

    def cell_width_chars(self, cell, room, size, scale, basis=None, outer=True):
        # 段6dr: 自動配置で列へ寄与するセルの指定幅（字数）。% を含む指定は基準が循環するため数えず、
        # 内在寸法キーワードも数えない（どちらも従来どおり）。max-width で抑え、min-width が max-width に勝つ。
        # 段6dt: 表の幅が確定している（basis = 表の内寸 px）ときは、width の % を表の幅から換算して数える。
        spec = cell.width
        if isinstance(spec, Relative):
            if "%" in spec.source and basis is None:
                return None
        elif not isinstance(spec, tuple) or (spec[1] and basis is None):
            return None

        def chars(value, base=None):
            px = pixels(value, max(0, room) * size if base is None else base, scale, None)
            return None if not px else max(1, round(px / size))

        width = chars(spec, basis)
        if width is None:
            return None
        high = chars(self.cell_bound(cell, "hi", room, size, scale, outer)) if self.cell_bound(cell, "hi", room, size, scale, outer) is not None else None
        low = chars(self.cell_bound(cell, "lo", room, size, scale, outer)) if self.cell_bound(cell, "lo", room, size, scale, outer) is not None else None
        if high is not None:
            width = min(width, high)
        if low is not None:
            width = max(width, low)
        return width

    def span_width_chars(self, cell, room, size, scale, basis=None):
        # 段6ds: またがるセル（colspan）の指定幅（字数）。段6dr の cell_width_chars と同じ規則（% ・内在寸法キーワードは数えず、
        # max-width で抑え、min-width が max-width に勝つ）。width を数えられない（なし・0・%・キーワード）ときも、
        # 絶対値の min-width だけは数える（レビュー指摘 P2）。
        if (w := self.cell_width_chars(cell, room, size, scale, basis, outer=False)) is not None:
            return w
        low = self.cell_bound(cell, "lo", room, size, scale, outer=False)
        if low is None or (isinstance(low, Relative) and "%" in low.source) or (isinstance(low, tuple) and low[1]):
            return None
        px = pixels(low, max(0, room) * size, scale, None)
        return None if not px else max(1, round(px / size))

    def spread_span_widths(self, natural, widths, gap, maxs=()):
        # 段6ds: またがるセルの指定幅に足りない分を、またがる列へ均等に配る（余りは左の列から 1 字ずつ多く）。
        # またがる列の合計（間隔を含む）がすでに指定幅以上なら動かさない（内容・単一列セルの幅が勝つ）。
        # 同じ区間（同じ列・同じ span）の要求は最大値に集約し、小さい要求や行順で端数の配り方が変わらないようにする。
        # 列の max-width に達した列には配らず、不足分は余地のある他の列へ回す（レビュー指摘 P2）。
        wanted = {}
        for column, span, w in widths:
            wanted[column, span] = max(w, wanted.get((column, span), 0))
        for (column, span), target in sorted(wanted.items(), key=lambda item: (item[0][1], item[0][0])):
            deficit = target - (sum(natural[column:column + span]) + (span - 1) * gap)
            while deficit > 0:
                room = [c for c in range(column, column + span)
                        if c >= len(maxs) or maxs[c] is None or natural[c] < maxs[c]]
                if not room:
                    break
                share, extra = divmod(deficit, len(room))
                moved = 0
                for position, c in enumerate(room):
                    give = share + (position < extra)
                    if c < len(maxs) and maxs[c] is not None:
                        give = min(give, maxs[c] - natural[c])
                    natural[c] += give
                    moved += give
                if not moved:
                    break
                deficit -= moved

    def column_widths(self, table, rows, natural, room, size, scale, basis=None):
        self.resolve_cell_borders(table, rows)   # 段6ee: collapse の競合解決後の枠線幅
        # 段6bt: 列要素・セルの width と table-layout。幅は字数（1 字 = size px）へ丸める。
        def chars(spec):
            px = pixels(spec, max(0, room) * size, scale, None)
            return None if px is None else max(1, round(px / size))

        wanted = [chars(spec) if spec is not None else None for spec in table.cols[:len(natural)]]
        wanted += [None] * (len(natural) - len(wanted))
        if table.fixed:
            # 固定配置: 列要素の指定がない列は、先頭行のセルの width から決める。
            for cell, column, span in rows[0] if rows else ():
                if cell.width is not None and span == 1 and wanted[column] is None:
                    wanted[column] = chars(cell.width)
            own = own_table_width(table)
            if all(w is None for w in wanted) and not own:
                # 段6bx: 表の幅がなくても列・セルの min-width / max-width は効かせる。
                self.apply_column_limits(table, rows, natural, room, size, scale)
                return
            fixed = sum(w for w in wanted if w is not None)
            blank = [c for c, w in enumerate(wanted) if w is None]
            if own and not blank and 0 < fixed < room:
                # 段6bw: 全列の幅が指定されていて、表の幅に余りがあるときは、余りを各列の幅に比例して配る。
                left = room - fixed
                for column in range(len(wanted)):
                    wanted[column] += left * wanted[column] // fixed
                left = room - sum(wanted)
                for column in range(left):
                    wanted[column % len(wanted)] += 1
            share, extra = divmod(max(len(blank), room - fixed), len(blank)) if blank else (0, 0)
            for column in range(len(natural)):
                if wanted[column] is not None:
                    natural[column] = wanted[column]
                else:
                    natural[column] = max(1, share + (extra > 0))
                    extra -= 1
            # 段6bx: 表の幅（または指定のない列の等分）で合計が決まる場合は、寄せた分を他の列で均す。
            # 段6bz: 全列が max-width に達した余りの再配分は、表自身の width で合計が決まる場合だけ。
            self.apply_column_limits(table, rows, natural, room, size, scale,
                                     room if own or blank else None, fill=bool(own))
            return True
        else:
            for column, w in enumerate(wanted):
                if w is not None:
                    natural[column] = max(natural[column], w)
            # 段6dr: 自動配置でもセルの指定幅 width が列の優先幅になる（全行の単一列セル。最大の指定幅で決まる。
            # 内容が広ければ内容が勝ち、colspan セルの配分は従来どおり）。
            for cells in rows:
                for cell, column, span in cells:
                    if span == 1 and (w := self.cell_width_chars(cell, room, size, scale, basis)) is not None:
                        natural[column] = max(natural[column], w)
            # 段6bx: 自動配置でも列・セルの min-width / max-width で寄せる（合計は均さない）。
            self.apply_column_limits(table, rows, natural, room, size, scale)


def advance(cell, scale):
    effects = cell[4]
    spacing = effects.letter + (effects.word if cell[0] == " " else 0)
    return max(1, min(16384, cell[-1] + round(spacing * scale))) if spacing else cell[-1]


def runs(tag, line, x, y, above, bold=False, stretch=0, fragments=(), height=0, scale=1):
    # 折り返し位置を決めてから、同じ行を書式ごとの描画単位に分ける。
    # 両端揃えは折り返し行の字間だけを広げ、本文には空白を追加しない。
    gaps = max(1, len(line) - 1)
    start = 0
    boundaries = dict(fragments)
    box = first = None
    while start < len(line):
        if start in boundaries:
            box = boundaries[start]
            if box:
                first = None
                left = x + start * stretch // gaps
                x += box.inset[3]
        color, effects, background, shift, size = line[start][3:]
        step = advance(line[start], scale)
        end = start + 1
        while (end < len(line) and end not in boundaries and line[end][3:] == line[start][3:]
               and advance(line[end], scale) == step
               and end * stretch // gaps == start * stretch // gaps):
            end += 1
        text, links, codes, *_ = zip(*line[start:end])
        row = dict(tag=tag, text="".join(text), x=x + start * stretch // gaps, y=y,
                   size=size, color=color)
        # y はコピー・選択用の行頭。描画位置だけを上下にずらす。
        if above + shift:
            row["dy"] = above + shift
        if start and line[start - 1][3] is not None:
            row["continued"] = True
        if step != size:
            row["advance"] = step
        x += len(text) * step
        if end == len(line):
            x += size - step
        # 書体だけの境目では検索対象の文字列を分割しない。
        if any(codes):
            row["code"] = codes
            if effects.code_background:
                row["code_background"] = effects.code_background
        if background:
            row["background"] = background
        if effects.note:
            row["decoration"], row["text"] = row["text"], ""
        if effects.family:
            row["family"] = effects.family
        if effects.italic:
            row["italic"] = True
        if effects.strike:
            row["strike"] = True
        if effects.underline:
            row["underline"] = True
        if effects.decoration and any(link is not None for link in links):
            row["link_decoration"] = False
        if effects.bold is not None:
            row["bold"] = effects.bold
        elif bold:
            row["bold"] = True
        if any(link is not None for link in links):
            row["links"] = links
        if box:
            if color is not None and first is None:
                first = row
            if end == len(line) or end in boundaries:
                x += box.inset[1]
                if first is not None:
                    # 行内の上下の枠・内余白は行の外へ描き、行高には含めない。
                    box.paint(first, left, y - box.inset[0],
                              x + (end - 1) * stretch // gaps - left,
                              height + box.inset[0] + box.inset[2])
        if color is not None:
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
    width, zoom, check_https = map(int, sys.argv[1:4])
    viewport_height = int(sys.argv[6]) if len(sys.argv) > 6 else None
    scripting = len(sys.argv) > 7 and sys.argv[7] == "1"
    for codec in set(CHARSETS.values()):
        codecs.lookup(codec)
    try:
        isolate()
    except (ImportError, OSError, ValueError, AttributeError):
        return 4
    try:
        data = sys.stdin.buffer.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            return 5
        codec = document_codec(data, sys.argv[4])
        if codec is None:
            return 7
        if codec == "iso2022_jp" and re.search(rb"\x1b(?!\$[B@]|\([BJ])", data):
            return 3
        source = data.decode(codec)
        size = len(source.encode())
        if size > MAX_BYTES:
            return 8
        legacy = codec != "utf-8"
        roots = None
        if not check_https and re.search(r"<(?:html|body)\b", source, re.I):
            parser = RootAttributes()
            parser.feed(source)
            parser.close()
            roots = parser.values
        doc = Document(check_https, roots=roots, width=width * 100 / zoom, zoom=zoom,
                       scripting=scripting)
        # 後置規則も表・段落を組み立てる前に確定。参照先検査やスクリプト収集とは独立。
        if not check_https and "<style" in source.lower():
            doc.feed(source)
            doc.close()
            css = doc.collected
            css.compile()
            doc = Document(css=css, roots=roots)
            if css.structural:
                # 後続の兄弟と子の有無を、暗黙要素・表移動を含む同じ解析経路で確定。
                tree = Structure()
                doc.selector_states[0].node = tree
                doc.toggled = set(json.loads(sys.argv[5]))
                doc.feed(source)
                doc.close()
                if css.relative:
                    css.resolve_relative()
                doc = Document(css=css, roots=roots)
                doc.selector_states[0].node = tree
                doc.selector_states[0].seen = Counter()
        doc.toggled = set(json.loads(sys.argv[5]))
        doc.feed(source)
        doc.close()
        controls = ["counter"] if doc.counter and doc.button else []
        if doc.wasm:
            controls.append("wasm")
        if legacy:
            controls = ["legacy"]
        output = (codec, source) if check_https else (
            clean_rows(doc.lines(width, zoom, viewport_height)), doc.targets, controls, doc.anchors, doc.headings,
            "".join(doc.title_parts), codec, size, doc.height)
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
