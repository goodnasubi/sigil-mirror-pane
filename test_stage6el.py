"""段6el　inline-table で列・列グループが勝つ辺の表自身の罫線の区間省略。

display:table は、列・列グループが表自身に勝つ（太い、同じ太さで線種が上、同順位で色だけが違う）辺では、表自身の罫線のその区間を
描かない。inline-table は表自身の罫線を行内の箱（包み）が一続きで描くため、列・列グループの罫線と重ねて描いていた。
ここでは、同じ指定の display:table と inline-table で、表自身の罫線（赤）の描画が、表の原点を基準とした相対座標で一致することを、
通常グリッド（幅を揃えて比べる）と縦並びの両方で固定する。
"""

import unittest

from test_stage6ca import borders

RED = "#ff0000"


def reds(html):
    return [(line[0], l, t, r, b) for l, t, r, b, lines in borders(html) for line in lines if line[3] == RED]


def relative(items):
    if not items:
        return []
    ox, oy = min(i[1] for i in items), min(i[2] for i in items)
    return sorted((s, l - ox, t - oy, r - ox, b - oy) for s, l, t, r, b in items)


def table(kind, mode, layout, style, cols, count, group=False, rows=2, cell="", caption=""):
    cells = "".join(f'<td style="{cell}">c{i}</td>' for i in range(count))
    pad = (cols + [None] * count)[:count]
    if group:
        specs = "".join(f'<colgroup style="{c}"><col></colgroup>' if c else "<colgroup><col></colgroup>" for c in pad)
    else:
        specs = "".join(f'<col style="{c}">' if c else "<col>" for c in pad)
    body = f"<tr>{cells}</tr>" * rows
    inner = f"{caption}{specs}{body}"
    base = f"border-collapse:{mode};table-layout:{layout};{style}"
    if kind == "table":
        return f'<table style="{base}">{inner}</table>'
    if kind == "inline":
        return f'<table style="display:inline-table;{base}">{inner}</table>'
    if kind == "nested-inline":
        return f'<table><tr><td><table style="display:inline-table;{base}">{inner}</table></td></tr></table>'
    return f'<table><tr><td><table style="{base}">{inner}</table></td></tr></table>'


def same(testcase, style, cols, group=False, layout="auto", mode="collapse", kinds=("table", "inline"), coarse=False,
         counts=(2, 12), **kw):
    # 通常グリッド（2列）と縦並び（12列）で、display:table と inline-table の表自身の罫線が相対座標で一致するか。
    # 通常グリッドは inline-table が収縮幅になるため、幅を 300px に揃えて比べる。coarse は入れ子の表のように外側の配置が
    # 幅に影響するときの比較で、辺ごとの線の本数だけを比べる。
    out = {}
    for count in counts:
        extra = "width:300px;" if count == 2 else ""
        got = [relative(reds(table(kind, mode, layout, extra + style, cols, count, group, **kw))) for kind in kinds]
        if coarse:
            got = [[s for s, *_ in g] for g in got]
        testcase.assertEqual(got[0], got[1], (count, got))
        out[count] = got[0]
    return out


class ColumnWinsTests(unittest.TestCase):
    def test_every_edge_matches_display_table(self):
        # (表自身, 左・上・右・下のどの辺か, 列, 列は最初か最後か)
        for side, first in (("left", True), ("top", True), ("right", False), ("bottom", False)):
            for table_style, col_style in (("border:2px solid #f00", f"border-{side}:4px solid #00f"),
                                           ("border:2px solid #f00", f"border-{side}:2px solid #00f"),
                                           ("border:2px dashed #f00", f"border-{side}:2px solid #00f")):
                for layout in ("auto", "fixed"):
                    for group in (False, True):
                        cols = [col_style] if first else [None] * 11 + [col_style]
                        with self.subTest(side=side, table=table_style, col=col_style, layout=layout, group=group):
                            # 通常グリッドは 2 列。最後の列の指定は 2 列目に置く。
                            for count, extra in ((2, "width:300px;"), (12, "")):
                                spec = ([col_style] if first else [None] * (count - 1) + [col_style])
                                got = [relative(reds(table(kind, "collapse", layout, extra + table_style, spec, count, group)))
                                       for kind in ("table", "inline")]
                                self.assertEqual(got[0], got[1])
                                side_no = {"top": 0, "right": 1, "bottom": 2, "left": 3}[side]
                                # 左右の辺は列がその辺の全体を覆うので、表自身のその辺の罫線が描かれない。上下の辺は 1 列分だけ省かれる。
                                if count == 2 and side in ("left", "right"):
                                    self.assertNotIn(side_no, {s for s, *_ in got[1]})
                                if count == 2 and side in ("top", "bottom"):
                                    kept = [i for i in got[1] if i[0] == side_no]
                                    self.assertEqual(len(kept), 1)
                                    self.assertLess(kept[0][3] - kept[0][1], 300)

    def test_a_winning_and_a_losing_stretch_next_to_each_other(self):
        # 同じ上辺で、最初の列は列が勝ち、次の列は表自身が勝つ（隣接する区間）。表自身の上罫線は 2 列目の区間だけ残る。
        cols = ["border-top:6px solid #00f", "border-top:2px solid #00f"]
        for group in (False, True):
            with self.subTest(group=group):
                got = same(self, "border:4px solid #f00", cols, group=group)
                top = [i for i in got[2] if i[0] == 0]
                self.assertEqual(len(top), 1)
                self.assertGreater(top[0][1], 0)         # 左端からは始まらない（1 列目の区間は省かれる）
                self.assertGreater(top[0][3], top[0][1])  # 2 列目の区間は残る
                all_sides = {i[0] for i in got[2]}
                self.assertEqual(all_sides, {0, 1, 2, 3})

    def test_stacked_left_edge_has_adjacent_stretches(self):
        # 縦並びでは、最初の列のセルだけ列が勝ち、ほかの列のセルは表自身が勝つ（左辺の縦の区間が隣接する）。
        got = same(self, "border:2px solid #f00", ["border-left:4px solid #00f"])
        left = [i for i in got[12] if i[0] == 3]
        self.assertTrue(left)
        self.assertGreaterEqual(len(left), 2)  # 列が勝つセルの区間を除いた、表自身が勝つ区間が分かれて残る

    def test_color_only_difference_and_other_kinds(self):
        for kinds in (("table", "inline"), ("nested", "nested-inline")):
            with self.subTest(kinds=kinds):
                same(self, "border:2px solid #f00", ["border-left:2px solid #00f"], kinds=kinds, coarse=True)
                same(self, "border:2px solid #f00", ["border-top:2px solid #00f"], kinds=kinds, coarse=True)

    def test_with_margin_padding_caption_and_cell_borders(self):
        same(self, "border:2px solid #f00;margin:6px;padding:8px", ["border-left:4px solid #00f"])
        same(self, "border:2px solid #f00", ["border-left:4px solid #00f"], caption="<caption>cap</caption>")
        same(self, "border:2px solid #f00", ["border-top:4px solid #00f"], cell="border-bottom:1px solid #000")

    def test_box_sizing_and_height(self):
        # 縦並びの表の height は display:table と inline-table で扱いが異なる（本段の範囲外）ため、通常グリッドで比べる。
        same(self, "box-sizing:border-box;height:200px;border:2px solid #f00", ["border-left:4px solid #00f"], counts=(2,))


class KeptTests(unittest.TestCase):
    def test_a_table_inside_an_inline_table_element_does_not_omit_the_wrapper_line(self):
        # Codex 指摘: display:inline-table の div の中の別の表の省く区間を、外側の包みの罫線に使わない。
        html = ('<div style="display:inline-table;border:2px solid #ff0000">'
                '<table style="border-collapse:collapse;border:3px solid #00ff00"><tr>'
                '<td style="border:5px solid #0000ff">x</td></tr></table></div>')
        self.assertEqual({s for s, *_ in reds(html)}, {0, 1, 2, 3})

    def test_a_weaker_column_keeps_the_table_line(self):
        got = same(self, "border:6px solid #f00", ["border-left:2px solid #00f"])
        self.assertEqual({s for s, *_ in got[2]}, {0, 1, 2, 3})

    def test_separate_keeps_the_whole_table_frame(self):
        got = same(self, "border:2px solid #f00", ["border-left:4px solid #00f"], mode="separate")
        self.assertEqual({s for s, *_ in got[2]}, {0, 1, 2, 3})

    def test_a_hidden_table_side_stays_hidden(self):
        same(self, "border:2px solid #f00;border-top:2px hidden #0f0", ["border-top:4px solid #00f"])

    def test_a_cell_that_wins_over_the_table_matches_display_table(self):
        # 付随: セルの辺が表自身に勝つ区間も、display:table と同じく表自身の罫線から省く。
        same(self, "border:2px solid #f00", [None], cell="border-top:6px solid #0f0")

    def test_display_table_is_unchanged(self):
        got = relative(reds(table("table", "collapse", "auto", "width:300px;border:2px solid #f00",
                                  ["border-left:4px solid #00f"], 2)))
        self.assertEqual({s for s, *_ in got}, {0, 1, 2})


if __name__ == "__main__":
    unittest.main()
