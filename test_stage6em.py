"""段6em　float・position で包みを持たない inline-table の罫線競合を display:table と揃える（固定）。

float:left / right と position:absolute / fixed を指定した display:inline-table は、CSS と同じくブロック化され、
行内の箱（包み）を持たない。表自身の罫線は display:table と同じ経路（表自身の枠）で描かれる。実測では、表自身が強い辺・hidden の辺での
列・列グループの罫線の抑止、列・列グループ・セルが勝つ辺での表自身の罫線の区間省略、separate の扱いのいずれも display:table と
表の原点を基準とした相対座標で一致していた（実装の変更は要らない）。この一致を、通常グリッドと縦並びの両方で試験に固定する。
position:relative は包みを持つ対照例（段6ek・6el の経路）として含める。
"""

import unittest

from test_stage6ca import borders

RED, BLUE = "#ff0000", "#0000ff"
PLAIN = ("float:left", "float:right", "position:absolute", "position:fixed")
DECOS = PLAIN + ("position:relative",)
SIDE = {"top": 0, "right": 1, "bottom": 2, "left": 3}


def lines(html, color):
    return [(line[0], l, t, r, b) for l, t, r, b, kept in borders(html) for line in kept if line[3] == color]


def relative(items):
    if not items:
        return []
    ox, oy = min(i[1] for i in items), min(i[2] for i in items)
    return sorted((s, l - ox, t - oy, r - ox, b - oy) for s, l, t, r, b in items)


def table(deco, mode, layout, style, cols, count, group=False, rows=2, cell="", caption=""):
    cells = "".join(f'<td style="{cell}">c{i}</td>' for i in range(count))
    pad = (cols + [None] * count)[:count]
    if group:
        specs = "".join(f'<colgroup style="{c}"><col></colgroup>' if c else "<colgroup><col></colgroup>" for c in pad)
    else:
        specs = "".join(f'<col style="{c}">' if c else "<col>" for c in pad)
    inner = f"{caption}{specs}" + f"<tr>{cells}</tr>" * rows
    disp = f"display:inline-table;{deco};" if deco else ""
    return f'<table style="{disp}border-collapse:{mode};table-layout:{layout};{style}">{inner}</table>'


def nested(deco, mode, layout, style, cols, count, group=False, **kw):
    inner = table(deco, mode, layout, style, cols, count, group, **kw)
    return f"<table><tr><td>{inner}</td></tr></table>"


def parity(testcase, deco, style, cols, group=False, layout="auto", mode="collapse", counts=(2, 12), coarse=False,
           build=table, **kw):
    """display:table と、同じ指定の deco 付き inline-table で、表自身（赤）と列（青）の罫線が一致するか。
    通常グリッド（2列）は幅を 300px に揃え、縦並び（12列）は幅不足で縦並びになる。"""
    out = {}
    for count in counts:
        extra = "width:300px;" if count == 2 else ""
        got = {}
        for color in (RED, BLUE):
            pair = [relative(lines(build(d, mode, layout, extra + style, cols, count, group, **kw), color))
                    for d in ("", deco)]
            if coarse:
                pair = [[s for s, *_ in p] for p in pair]
            testcase.assertEqual(pair[0], pair[1], (deco, count, color, pair))
            got[color] = pair[0]
        out[count] = got
    return out


class ColumnWinsTests(unittest.TestCase):
    def test_every_edge_every_deco(self):
        # 列が太く、表自身に勝つ。4 辺 × 5 つの指定 × 通常グリッド・縦並び。表自身の罫線の該当区間は 0 本。
        for deco in DECOS:
            for side in ("top", "right", "bottom", "left"):
                with self.subTest(deco=deco, side=side):
                    first = side in ("top", "left")
                    spec = {n: ([f"border-{side}:4px solid #00f"] if first
                                else [None] * (n - 1) + [f"border-{side}:4px solid #00f"]) for n in (2, 12)}
                    for count, extra in ((2, "width:300px;"), (12, "")):
                        pair = [relative(lines(table(d, "collapse", "auto", extra + "border:2px solid #f00", spec[count], count), RED))
                                for d in ("", deco)]
                        self.assertEqual(pair[0], pair[1], (deco, side, count))
                        sides = {s for s, *_ in pair[1]}
                        if side in ("left", "right") and count == 2:
                            self.assertNotIn(SIDE[side], sides)
                        elif side in ("top", "bottom") and count == 2:
                            kept = [i for i in pair[1] if i[0] == SIDE[side]]
                            self.assertEqual(len(kept), 1)
                            self.assertLess(kept[0][3] - kept[0][1], 300)

    def test_a_winning_and_a_losing_stretch_next_to_each_other(self):
        # 同じ上辺で、最初の列は列が勝ち、次の列は表自身が勝つ（隣接する区間）。
        cols = ["border-top:6px solid #00f", "border-top:2px solid #00f"]
        for deco in PLAIN:
            for group in (False, True):
                with self.subTest(deco=deco, group=group):
                    got = parity(self, deco, "border:4px solid #f00", cols, group=group)
                    top = [i for i in got[2][RED] if i[0] == 0]
                    self.assertEqual(len(top), 1)
                    self.assertGreater(top[0][1], 0)
                    self.assertEqual({i[0] for i in got[2][RED]}, {0, 1, 2, 3})

    def test_stacked_left_edge_has_adjacent_stretches(self):
        for deco in PLAIN:
            with self.subTest(deco=deco):
                got = parity(self, deco, "border:2px solid #f00", ["border-left:4px solid #00f"])
                self.assertGreaterEqual(len([i for i in got[12][RED] if i[0] == 3]), 2)

    def test_weights_styles_colors_and_layouts(self):
        for deco in ("float:left", "position:absolute"):
            for layout in ("auto", "fixed"):
                for group in (False, True):
                    with self.subTest(deco=deco, layout=layout, group=group):
                        parity(self, deco, "border:2px solid #f00", ["border-left:2px solid #00f"], group, layout)
                        parity(self, deco, "border:2px dashed #f00", ["border-top:2px solid #00f"], group, layout)
                        parity(self, deco, "border:4px solid #f00", ["border-right:2px solid #00f"], group, layout)

    def test_margin_padding_caption_and_cell_borders(self):
        for deco in ("float:right", "position:fixed"):
            with self.subTest(deco=deco):
                parity(self, deco, "border:2px solid #f00;margin:6px;padding:8px", ["border-left:4px solid #00f"])
                parity(self, deco, "border:2px solid #f00", ["border-left:4px solid #00f"], caption="<caption>cap</caption>")
                parity(self, deco, "border:2px solid #f00", ["border-top:4px solid #00f"], cell="border-bottom:1px solid #000;padding:2px")
                parity(self, deco, "border:2px solid #f00", [None], cell="border-top:6px solid #0f0")

    def test_nested_table(self):
        # 外側の配置で幅が異なるため、辺ごとの線の本数で比べる。
        for deco in PLAIN:
            with self.subTest(deco=deco):
                parity(self, deco, "border:2px solid #f00", ["border-left:4px solid #00f"], build=nested, coarse=True)
                parity(self, deco, "border:2px solid #f00", ["border-top:2px solid #00f"], build=nested, coarse=True)


class TableWinsTests(unittest.TestCase):
    def test_a_stronger_table_suppresses_the_column_line(self):
        for deco in DECOS:
            for side in ("left", "top"):
                with self.subTest(deco=deco, side=side):
                    got = parity(self, deco, "border:6px solid #f00", [f"border-{side}:2px solid #00f"])
                    for count in (2, 12):
                        self.assertEqual({s for s, *_ in got[count][RED]}, {0, 1, 2, 3})
                        # 列の罫線は、表自身が強い外周の辺には 0 本（左・上の両方で、実際の描画結果を検査する）。
                        self.assertEqual([i for i in got[count][BLUE] if i[0] == SIDE[side]], [], (deco, side, count))

    def test_hidden_table_side_suppresses_the_column_line(self):
        for deco in DECOS:
            for side in ("left", "top"):
                with self.subTest(deco=deco, side=side):
                    got = parity(self, deco, f"border:2px solid #f00;border-{side}:2px hidden #0f0",
                                 [f"border-{side}:4px solid #00f"])
                    for count in (2, 12):
                        # hidden の辺には、表自身も列の罫線も描かれない。
                        self.assertNotIn(SIDE[side], {s for s, *_ in got[count][RED]})
                        self.assertEqual([i for i in got[count][BLUE] if i[0] == SIDE[side]], [])

    def test_none_and_equal_rank(self):
        for deco in ("float:left", "position:absolute"):
            with self.subTest(deco=deco):
                parity(self, deco, "border:none", ["border-left:4px solid #00f"])
                parity(self, deco, "border:2px solid #f00", ["border-left:2px solid #00f"])
                parity(self, deco, "border:2px solid #f00", ["border:none"])


class KeptTests(unittest.TestCase):
    def test_separate_keeps_the_whole_table_frame_and_draws_no_column_lines(self):
        for deco in DECOS:
            with self.subTest(deco=deco):
                got = parity(self, deco, "border:2px solid #f00", ["border-left:4px solid #00f"], mode="separate")
                for count in (2, 12):
                    self.assertEqual({s for s, *_ in got[count][RED]}, {0, 1, 2, 3})
                    self.assertEqual(got[count][BLUE], [])

    def test_the_wrapped_control_and_display_table_are_unchanged(self):
        # 包みを持つ position:relative と display:table は従来どおり（段6ek・6el）。
        for deco in ("", "position:relative"):
            got = relative(lines(table(deco, "collapse", "auto", "width:300px;border:2px solid #f00",
                                       ["border-left:4px solid #00f"], 2), RED))
            self.assertEqual({s for s, *_ in got}, {0, 1, 2})


if __name__ == "__main__":
    unittest.main()
