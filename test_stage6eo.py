"""段6eo　position:absolute / fixed の flex・grid の子の inline-table の罫線競合を display:table と揃える（実測と固定）。

flex / grid コンテナ直下で表自身に position:absolute / fixed を指定した display:inline-table は、絶対・固定配置としてブロック化され
（段6bo の is_inline_block 判定は絶対・固定配置を除外する）、行内の箱（包み）を持たず display:table と同じ経路で描かれる（段6em と同じ。
flex・grid の配置からは外れ、包含ブロック基準で置かれる）。実測では、表自身が強い辺・hidden の辺での列・列グループの罫線の抑止、
列・列グループ・セルが勝つ辺での表自身の罫線の区間省略、separate の扱いのいずれも、同じコンテナ・同じ配置指定の display:table と
表の原点を基準とした相対座標で一致していた（実装の変更は要らない）。この一致を通常グリッドと縦並びの両方で固定する。
比べる相手は「同じコンテナ・同じ配置指定の display:table」とする（flex / grid のコンテナ内の表は、ブロック配置の表と幅が数 px 異なる。
罫線の差ではなく、本段の範囲外）。
"""

import unittest

from test_stage6ca import borders

RED, BLUE = "#ff0000", "#0000ff"
SIDE = {"top": 0, "right": 1, "bottom": 2, "left": 3}
# (名前, コンテナ, 表自身の配置指定)
PLACEMENTS = (
    ("flex-absolute", '<div style="display:flex">%s</div>', "position:absolute"),
    ("flex-fixed", '<div style="display:flex">%s</div>', "position:fixed"),
    ("grid-absolute", '<div style="display:grid">%s</div>', "position:absolute"),
    ("grid-fixed", '<div style="display:grid">%s</div>', "position:fixed"),
)


def lines(html, color):
    return [(line[0], l, t, r, b) for l, t, r, b, kept in borders(html) for line in kept if line[3] == color]


def relative(items):
    if not items:
        return []
    ox, oy = min(i[1] for i in items), min(i[2] for i in items)
    return sorted((s, l - ox, t - oy, r - ox, b - oy) for s, l, t, r, b in items)


def table(disp, deco, mode, layout, style, cols, count, group=False, rows=2, cell="", caption=""):
    cells = "".join(f'<td style="{cell}">c{i}</td>' for i in range(count))
    pad = (cols + [None] * count)[:count]
    if group:
        specs = "".join(f'<colgroup style="{c}"><col></colgroup>' if c else "<colgroup><col></colgroup>" for c in pad)
    else:
        specs = "".join(f'<col style="{c}">' if c else "<col>" for c in pad)
    inner = f"{caption}{specs}" + f"<tr>{cells}</tr>" * rows
    return (f'<table style="display:{disp};{deco};border-collapse:{mode};table-layout:{layout};{style}">'
            f'{inner}</table>')


def parity(testcase, placement, style, cols, group=False, layout="auto", mode="collapse", counts=(2, 12),
           coarse=False, **kw):
    """同じコンテナ・同じ配置指定の display:table と inline-table で、表自身（赤）と列（青）の罫線が一致するか。
    通常グリッド（2列）は幅を 300px に揃え、縦並び（12列）は幅不足で縦並びになる。"""
    name, container, deco = placement
    out = {}
    for count in counts:
        extra = "width:300px;" if count == 2 else ""
        got = {}
        for color in (RED, BLUE):
            pair = [relative(lines(container % table(disp, deco, mode, layout, extra + style, cols, count, group, **kw), color))
                    for disp in ("table", "inline-table")]
            if coarse:
                pair = [[s for s, *_ in p] for p in pair]
            testcase.assertEqual(pair[0], pair[1], (name, count, color, pair))
            got[color] = pair[1]
        out[count] = got
    return out


def sides(items, side):
    return [i for i in items if i[0] == SIDE[side]]


class ColumnWinsTests(unittest.TestCase):
    def test_every_edge_every_placement(self):
        # 列が太く表自身に勝つ。4 辺 × 5 つの配置 × 通常グリッド・縦並び。表自身の罫線の該当区間は 0 本。
        for placement in PLACEMENTS:
            for side in ("top", "right", "bottom", "left"):
                with self.subTest(placement=placement[0], side=side):
                    first = side in ("top", "left")
                    for count in (2, 12):
                        spec = ([f"border-{side}:4px solid #00f"] if first
                                else [None] * (count - 1) + [f"border-{side}:4px solid #00f"])
                        got = parity(self, placement, "border:2px solid #f00", spec, counts=(count,))[count]
                        if count == 2 and side in ("left", "right"):
                            self.assertEqual(sides(got[RED], side), [])
                        if count == 2 and side in ("top", "bottom"):
                            kept = sides(got[RED], side)
                            self.assertEqual(len(kept), 1)
                            self.assertLess(kept[0][3] - kept[0][1], 300)
                        # 列の罫線は実際に描かれている（空振りしない）。
                        self.assertTrue(sides(got[BLUE], side))

    def test_a_winning_and_a_losing_stretch_next_to_each_other(self):
        cols = ["border-top:6px solid #00f", "border-top:2px solid #00f"]
        for placement in PLACEMENTS:
            for group in (False, True):
                with self.subTest(placement=placement[0], group=group):
                    got = parity(self, placement, "border:4px solid #f00", cols, group=group)
                    top = sides(got[2][RED], "top")
                    self.assertEqual(len(top), 1)
                    self.assertGreater(top[0][1], 0)
                    self.assertEqual({i[0] for i in got[2][RED]}, {0, 1, 2, 3})

    def test_stacked_left_edge_has_adjacent_stretches(self):
        for placement in PLACEMENTS:
            with self.subTest(placement=placement[0]):
                got = parity(self, placement, "border:2px solid #f00", ["border-left:4px solid #00f"])
                self.assertGreaterEqual(len(sides(got[12][RED], "left")), 2)
                self.assertTrue(sides(got[12][BLUE], "left"))

    def test_weights_styles_layouts_and_groups(self):
        for placement in (PLACEMENTS[0], PLACEMENTS[3]):
            for layout in ("auto", "fixed"):
                for group in (False, True):
                    with self.subTest(placement=placement[0], layout=layout, group=group):
                        parity(self, placement, "border:2px solid #f00", ["border-left:2px solid #00f"], group, layout)
                        parity(self, placement, "border:2px dashed #f00", ["border-top:2px solid #00f"], group, layout)
                        parity(self, placement, "border:4px solid #f00", ["border-right:2px solid #00f"], group, layout)

    def test_margin_padding_caption_and_cell_borders(self):
        for placement in (PLACEMENTS[0], PLACEMENTS[1], PLACEMENTS[3]):
            with self.subTest(placement=placement[0]):
                parity(self, placement, "border:2px solid #f00;margin:6px;padding:8px", ["border-left:4px solid #00f"])
                parity(self, placement, "border:2px solid #f00", ["border-left:4px solid #00f"], caption="<caption>cap</caption>")
                parity(self, placement, "border:2px solid #f00", ["border-top:4px solid #00f"],
                       cell="border-bottom:1px solid #000;padding:2px")
                parity(self, placement, "border:2px solid #f00", [None], cell="border-top:6px solid #0f0")

    def test_nested_table(self):
        # 外側の配置で幅が異なるため、辺ごとの線の本数で比べる。
        for name, container, deco in PLACEMENTS:
            with self.subTest(placement=name):
                for cols in (["border-left:4px solid #00f"], ["border-top:2px solid #00f"]):
                    for count in (2, 12):
                        pair = [[s for s, *_ in relative(lines(
                            container % f"<table><tr><td>{table(disp, deco, 'collapse', 'auto', 'border:2px solid #f00', cols, count)}</td></tr></table>",
                            color))] for disp in ("table", "inline-table") for color in (RED, BLUE)]
                        self.assertEqual(pair[0], pair[2])
                        self.assertEqual(pair[1], pair[3])


class TableWinsTests(unittest.TestCase):
    def test_a_stronger_table_suppresses_the_column_line(self):
        for placement in PLACEMENTS:
            for side in ("left", "top"):
                with self.subTest(placement=placement[0], side=side):
                    got = parity(self, placement, "border:6px solid #f00", [f"border-{side}:2px solid #00f"])
                    for count in (2, 12):
                        self.assertEqual({s for s, *_ in got[count][RED]}, {0, 1, 2, 3})
                        # 表自身が強い外周の辺には、列の罫線は 0 本（実際の描画結果を検査する）。
                        self.assertEqual(sides(got[count][BLUE], side), [], (placement[0], side, count))
                    # 対照: 列が表より強いと、同じ辺に列の罫線が描かれる。
                    strong = parity(self, placement, "border:2px solid #f00", [f"border-{side}:8px solid #00f"])
                    self.assertTrue(sides(strong[2][BLUE], side))

    def test_hidden_table_side_suppresses_both(self):
        for placement in PLACEMENTS:
            for side in ("left", "top"):
                with self.subTest(placement=placement[0], side=side):
                    got = parity(self, placement, f"border:2px solid #f00;border-{side}:2px hidden #0f0",
                                 [f"border-{side}:4px solid #00f"])
                    for count in (2, 12):
                        self.assertEqual(sides(got[count][RED], side), [])
                        self.assertEqual(sides(got[count][BLUE], side), [])

    def test_none_and_equal_rank(self):
        for placement in (PLACEMENTS[1], PLACEMENTS[2]):
            with self.subTest(placement=placement[0]):
                parity(self, placement, "border:none", ["border-left:4px solid #00f"])
                parity(self, placement, "border:2px solid #f00", ["border-left:2px solid #00f"])
                parity(self, placement, "border:2px solid #f00", ["border:none"])


class KeptTests(unittest.TestCase):
    def test_separate_keeps_the_whole_table_frame_and_draws_no_column_lines(self):
        for placement in PLACEMENTS:
            with self.subTest(placement=placement[0]):
                got = parity(self, placement, "border:2px solid #f00", ["border-left:4px solid #00f"], mode="separate")
                for count in (2, 12):
                    self.assertEqual({s for s, *_ in got[count][RED]}, {0, 1, 2, 3})
                    self.assertEqual(got[count][BLUE], [])

    def test_display_table_normal_grid_is_unchanged(self):
        # 絶対・固定配置の表は包みを持たない。display:table の通常グリッドは従来どおり、4 辺のうち列が勝つ左辺を除く 3 辺。
        for name, container, deco in PLACEMENTS:
            for disp in ("table", "inline-table"):
                got = relative(lines(container % table(disp, deco, "collapse", "auto", "width:300px;border:2px solid #f00",
                                                       ["border-left:4px solid #00f"], 2), RED))
                self.assertEqual({s for s, *_ in got}, {0, 1, 2}, (name, disp))


if __name__ == "__main__":
    unittest.main()
