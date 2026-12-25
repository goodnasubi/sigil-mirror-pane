"""段6bz　表残り補完7（縦並び切替表の高さ配分・余り再配分・列要素の背景罫線・border-collapse 統合）。"""

import unittest

from kagami import layout, supports_matches


def runs(html, width=320, zoom=100):
    return layout(html.encode(), width, zoom)


def spots(html, width=320, zoom=100):
    return [(r["text"], r["x"], r["y"] + r.get("dy", 0)) for r in runs(html, width, zoom) if r["text"]]


def at(got, text):
    return next((x, y) for t, x, y in got if t == text)


def fills(html, **kw):
    return [f for r in runs(html, **kw) for f in r.get("fills", ())]


def borders(html, **kw):
    return [b for r in runs(html, **kw) for b in r.get("borders", ())]


def row(prefix, count=12):
    return "<tr>" + "".join(f"<td>{prefix}{i}</td>" for i in range(count)) + "</tr>"


class StackedTableHeightTests(unittest.TestCase):
    def test_height_is_distributed_and_total_fits(self):
        # (a) 12 列は 320px に収まらず縦並びに切り替わる。表の height で各セルへ余りを配り、合計が指定に収まる。
        got = spots(f'<table style="height:600px">{row("a")}{row("b")}</table><p>x</p>')
        self.assertEqual(at(got, "x")[1], 600)
        self.assertEqual(at(got, "a0")[1], 0)
        self.assertEqual(at(got, "b11")[1], 575)
        self.assertGreater(at(got, "a1")[1], 20)

    def test_smaller_height_and_plain_stack_are_unchanged(self):
        base = spots(f'<table>{row("a")}</table><p>x</p>')
        self.assertEqual(at(base, "x")[1], 240)
        small = spots(f'<table style="height:100px">{row("a")}</table><p>x</p>')
        self.assertEqual(small, base)

    def test_min_height_and_max_height_priority(self):
        got = spots(f'<table style="min-height:300px">{row("a")}</table><p>x</p>')
        self.assertEqual(at(got, "x")[1], 300)
        got = spots(f'<table style="height:500px;max-height:300px">{row("a")}</table><p>x</p>')
        self.assertEqual(at(got, "x")[1], 300)

    def test_caption_is_counted_and_border_box(self):
        got = spots(f'<table style="height:600px;caption-side:bottom"><caption>cap</caption>{row("a")}</table><p>x</p>')
        self.assertEqual((at(got, "cap")[1], at(got, "x")[1]), (580, 600))
        got = spots(f'<table style="height:600px;box-sizing:border-box;padding:10px">{row("a")}</table><p>x</p>')
        self.assertEqual(at(got, "x")[1], 600)

    def test_rowspan_valign_is_not_applied_when_stacked(self):
        # 縦並びでは跨ぐ先の行が重なって置かれるため、rowspan の vertical-align は揃えず従来どおり（未対応）。
        html = ('<table><tr><td rowspan="2" style="vertical-align:middle">r</td>'
                + "".join(f"<td>c{i}</td>" for i in range(11)) + "</tr><tr>"
                + "".join(f"<td>d{i}</td>" for i in range(11)) + "</tr></table>")
        self.assertEqual(at(spots(html), "r")[1], 0)


class RemainderTests(unittest.TestCase):
    def test_all_max_width_columns_fill_the_table_width(self):
        # (b) 全列が max-width に達して余りが残る表でも、列幅の合計が表の幅（160px = 10 字）に一致する。
        html = ('<table style="table-layout:fixed;width:160px"><tr><td style="max-width:16px">a</td>'
                '<td style="max-width:16px">b</td></tr></table>')
        got = spots(html)
        left = at(got, "b")[0] // 16 - 1  # 1 字の間隔を引く
        self.assertEqual(left + 5, 10)
        self.assertEqual(at(got, "b")[0], 96)

    def test_three_columns_total_matches(self):
        html = ('<table style="table-layout:fixed;width:320px"><tr>'
                + "".join('<td style="max-width:16px">x</td>' for _ in range(3)) + "</tr></table>")
        xs = sorted(x for t, x, y in spots(html) if t == "x")
        # 20 字 - 間隔 2 字 = 18 字を 6・6・6 に配る。
        self.assertEqual(xs, [0, 112, 224])

    def test_min_width_still_wins_and_unclamped_columns_take_the_rest(self):
        html = ('<table style="table-layout:fixed;width:160px"><tr><td style="max-width:16px">a</td>'
                '<td>b</td></tr></table>')
        self.assertEqual(at(spots(html), "b")[0], 32)
        html = ('<table style="table-layout:fixed;width:160px"><tr><td style="min-width:128px;max-width:16px">a</td>'
                '<td>b</td></tr></table>')
        self.assertGreaterEqual(at(spots(html), "b")[0], 144)

    def test_auto_layout_without_width_is_unchanged(self):
        html = '<table><tr><td style="max-width:16px">a</td><td style="max-width:16px">b</td></tr></table>'
        self.assertEqual(at(spots(html), "b")[0], 32)


COL = '<colgroup><col style="background-color:#ff0000"><col></colgroup>'


class ColumnPaintTests(unittest.TestCase):
    def test_column_background_loses_to_cell_background(self):
        # (c) セル自身の背景があるセルには列の背景を載せず、ないセルにだけ及ぼす。
        html = (f'<table>{COL}<tr><td>a</td><td>b</td></tr>'
                '<tr><td style="background-color:#00ff00">c</td><td>d</td></tr></table>')
        got = fills(html)
        self.assertCountEqual(got, [[0, 0, 16, 20, "#ff0000"], [0, 20, 16, 40, "#00ff00"]])
        cell = [r for r in runs(html) if r["text"] == "c"][0]
        self.assertEqual(cell["background"], "#00ff00")

    def test_column_border_loses_on_sides_the_cell_has(self):
        # 段6eh: 列・列グループの罫線は border-collapse: collapse でだけ描く（separate では無視。仕様の差分）。
        html = ('<table style="border-collapse:collapse"><colgroup><col style="border:1px solid #0000ff"></colgroup>'
                '<tr><td style="border-left:2px solid #ff0000">a</td></tr></table>')
        sides = {side for _, _, _, _, lines in borders(html) for side, *_ in lines}
        self.assertIn(1, sides)
        colored = [(side, color) for _, _, _, _, lines in borders(html) for side, _, _, color in lines]
        self.assertIn((3, "#ff0000"), colored)
        self.assertNotIn((3, "#0000ff"), colored)

    def test_column_group_and_css_columns(self):
        html = ('<table><colgroup style="background-color:#ff0000"><col><col></colgroup>'
                '<tr><td>a</td><td>b</td></tr></table>')
        self.assertEqual(len(fills(html)), 2)
        css = ('<div style="display:table"><div style="display:table-column;background-color:#ff0000"></div>'
               '<div style="display:table-row"><div style="display:table-cell">a</div>'
               '<div style="display:table-cell">b</div></div></div>')
        self.assertEqual(fills(css), [[0, 0, 16, 20, "#ff0000"]])

    def test_follows_height_distribution_and_rowspan(self):
        html = (f'<table style="height:100px">{COL}<tr><td>a</td><td>b</td></tr><tr><td>c</td><td>d</td></tr></table>')
        self.assertEqual(fills(html), [[0, 0, 16, 50, "#ff0000"], [0, 50, 16, 100, "#ff0000"]])
        html = (f'<table>{COL}<tr><td rowspan="2">a</td><td>b</td></tr><tr><td>d</td></tr></table>')
        self.assertEqual(fills(html), [[0, 0, 16, 40, "#ff0000"]])

    def test_hidden_things_are_not_painted(self):
        # (e) 非表示・詰めた列・行・セルには描かない。
        hidden = ('<table><colgroup><col style="background-color:#ff0000;visibility:collapse"><col></colgroup>'
                  '<tr><td>a</td><td>b</td></tr></table>')
        self.assertEqual(fills(hidden), [])
        none = ('<table><colgroup><col style="background-color:#ff0000;display:none"><col></colgroup>'
                '<tr><td>a</td><td>b</td></tr></table>')
        self.assertEqual(fills(none), [])
        html = (f'<table>{COL}<tr style="visibility:collapse"><td>a</td><td>b</td></tr>'
                '<tr><td>c</td><td>d</td></tr></table>')
        self.assertEqual(fills(html), [[0, 0, 16, 20, "#ff0000"]])
        html = (f'<table>{COL}<tr><td style="visibility:hidden">a</td><td>b</td></tr></table>')
        self.assertEqual(fills(html), [])
        html = (f'<table style="display:none">{COL}<tr><td>a</td><td>b</td></tr></table>')
        self.assertEqual(fills(html), [])
        html = (f'<table style="empty-cells:hide">{COL}<tr><td></td><td>b</td></tr></table>')
        self.assertEqual(fills(html), [])

    def test_plain_tables_have_no_paint(self):
        self.assertEqual(fills('<table><tr><td>a</td><td>b</td></tr></table>'), [])
        self.assertEqual(borders('<table><tr><td>a</td><td>b</td></tr></table>'), [])


def sides(html, **kw):
    return [sorted(side for side, *_ in lines) for _, _, _, _, lines in borders(html, **kw)]


CELLS = '<td style="border:1px solid #000">%s</td>'


class CollapseTests(unittest.TestCase):
    def table(self, style, extra=""):
        return (f'<table style="{style}">'
                f'<tr>{CELLS % "a"}{CELLS % "b"}</tr><tr>{CELLS % "c"}{CELLS % "d"}</tr></table>')

    def test_adjacent_same_kind_borders_become_one(self):
        # (d) collapse では隣り合う同種の罫線が 1 本になる。
        got = sides(self.table("border-collapse:collapse"))
        self.assertEqual(got, [[0, 1, 2, 3], [0, 1, 2], [1, 2, 3], [1, 2]])

    def test_separate_and_default_are_unchanged(self):
        for style in ("border-collapse:separate", ""):
            self.assertEqual(sides(self.table(style)), [[0, 1, 2, 3]] * 4, style)

    def test_different_kinds_follow_the_priority_rule_since_6ca(self):
        # 段6ca: 異太さは太いほう、異色（同じ太さ・線種）は左のセルが勝ち、重なる辺は 1 本になる（段6bz では両方を残していた）。
        html = ('<table style="border-collapse:collapse"><tr><td style="border:1px solid #000">a</td>'
                '<td style="border:2px solid #000">b</td></tr></table>')
        self.assertEqual(sides(html), [[0, 2, 3], [0, 1, 2, 3]])
        html = ('<table style="border-collapse:collapse"><tr><td style="border:1px solid #000">a</td>'
                '<td style="border:1px solid #f00">b</td></tr></table>')
        self.assertEqual(sides(html), [[0, 1, 2, 3], [0, 1, 2]])

    def test_table_own_border_is_merged_with_edge_cells(self):
        html = ('<table style="border-collapse:collapse;border:1px solid #000"><tr>'
                f'{CELLS % "a"}{CELLS % "b"}</tr></table>')
        got = sides(html)
        # 表自身の罫線は 4 辺のまま。外縁のセルの辺は表に任せ、残るのは 2 つのセルの間の 1 本だけ。
        self.assertEqual(sorted(got, key=len), [[], [1], [0, 1, 2, 3]])

    def test_text_positions_are_unchanged(self):
        base = spots(self.table("border-collapse:separate"))
        self.assertEqual([t for t, *_ in spots(self.table("border-collapse:collapse"))], [t for t, *_ in base])


class SupportsTests(unittest.TestCase):
    def test_supports_truth_matches_the_support(self):
        for decl in ("border-collapse:collapse", "min-height:10px", "max-width:10px", "table-layout:fixed",
                     "background-color:#f00"):
            self.assertTrue(supports_matches(f"({decl})"), decl)
        for decl in ("border-collapse:merge", "table-layout:weird", "min-width:weird"):
            self.assertFalse(supports_matches(f"({decl})"), decl)

    def test_container_style_query_for_collapse(self):
        css = ("div.o{container-type:inline-size;border-collapse:collapse} "
               "@container style(border-collapse:collapse){td{color:#f00}} "
               "@container style(border-collapse:merge){td{color:#00f}}")
        html = f'<style>{css}</style><div class="o"><table><tr><td>a</td></tr></table></div>'
        self.assertEqual([r["color"] for r in runs(html) if r["text"] == "a"], ["#ff0000"])

    def test_invalid_declaration_is_dropped_only(self):
        html = '<style>td{border-collapse:merge;color:#f00}</style><table><tr><td>a</td></tr></table>'
        self.assertEqual([r["color"] for r in runs(html) if r["text"] == "a"], ["#ff0000"])


if __name__ == "__main__":
    unittest.main()


class ReviewFixTests(unittest.TestCase):
    def test_no_redistribution_without_table_width(self):
        # 表の width がない固定配置は、全列が max-width に達しても従来どおり（広げない）。
        html = ('<table style="table-layout:fixed"><colgroup><col style="width:16px"><col></colgroup>'
                '<tr><td style="max-width:16px">a</td><td style="max-width:16px">b</td></tr></table>')
        self.assertEqual(at(spots(html), "b")[0], 32)

    def test_rowspan_left_border_is_merged_in_the_overlap_since_6ca(self):
        # 段6ca: 跨ぐセルの左辺も、重なる区間だけ統合する（段6bz は rowspan のセルを統合の対象外にしていた）。
        # 段6ex: b の左辺は 2 行目の下端まで伸びる。1 行目は a の右辺が勝ち、罫線のない c の隣には b の左辺が残る。
        html = ('<table style="border-collapse:collapse"><tr><td style="border-right:1px solid #000">a</td>'
                '<td rowspan="2" style="border-left:1px solid #000">b</td></tr><tr><td>c</td></tr></table>')
        edges = [(side, top, bottom) for _, top, _, bottom, lines in borders(html)
                 for side, *_ in lines if side in (1, 3)]
        self.assertCountEqual(edges, [(1, 0, 20), (3, 20, 40)])

    def test_child_border_is_not_a_cell_border(self):
        html = ('<table style="border-collapse:collapse"><tr><td style="border-right:1px solid #000">a</td>'
                '<td><div style="border:1px solid #000">b</div></td></tr></table>')
        self.assertTrue(any(3 in side for side in sides(html)))

    def test_table_border_merge_at_200_percent(self):
        html = ('<table style="border-collapse:collapse;border:1px solid #000"><tr>'
                f'{CELLS % "a"}</tr></table>')
        got = sorted(sides(html, zoom=200), key=len)
        self.assertEqual(got, [[], [0, 1, 2, 3]])

    def test_group_and_column_paint_are_combined(self):
        # 段6eh: 列・列グループの罫線は border-collapse: collapse でだけ描く（separate では無視。仕様の差分）。
        html = ('<table style="border-collapse:collapse"><colgroup style="background-color:#ff0000"><col style="border:1px solid #0000ff"></colgroup>'
                '<tr><td>a</td></tr></table>')
        self.assertEqual([f[4] for f in fills(html)], ["#ff0000"])
        self.assertTrue(borders(html))

    def test_col_color_and_opacity(self):
        # 段6eh: 列・列グループの罫線は border-collapse: collapse でだけ描く（separate では無視。仕様の差分）。
        html = '<table style="border-collapse:collapse"><colgroup><col style="color:#0000ff;border:1px solid"></colgroup><tr><td>a</td></tr></table>'
        colors = {c for _, _, _, _, lines in borders(html) for _, _, _, c in lines}
        self.assertEqual(colors, {"#0000ff"})

    def test_adjacent_column_borders_are_merged_in_collapse(self):
        html = ('<table style="border-collapse:collapse"><colgroup><col style="border:1px solid #000">'
                '<col style="border:1px solid #000"></colgroup><tr><td>a</td><td>b</td></tr></table>')
        got = sorted(sides(html), key=len)
        self.assertEqual(got, [[0, 1, 2], [0, 1, 2, 3]])

    def test_hidden_left_cell_keeps_the_column_border(self):
        html = ('<table style="border-collapse:collapse"><colgroup><col style="border:1px solid #000">'
                '<col style="border:1px solid #000"></colgroup>'
                '<tr><td style="visibility:hidden">a</td><td>b</td></tr></table>')
        self.assertEqual(sorted(side for lines in sides(html) for side in lines), [0, 1, 2, 3])

    def test_cell_own_right_border_is_the_boundary(self):
        # セル自身の右辺が境界に描かれるときは、右の列の同種の左辺を省いて 1 本にする。
        col = '<colgroup><col style="border:1px solid #000"><col style="border:1px solid #000"></colgroup>'
        one = f'<table style="border-collapse:collapse">{col}<tr><td style="border-right:1px solid #000">a</td><td>b</td></tr></table>'
        left = sum(1 for s in sides(one) for side in s if side == 3)
        right = sum(1 for s in sides(one) for side in s if side == 1)
        self.assertEqual(left, 1)  # 左列の左辺だけ（右列の左辺は省く）
        self.assertEqual(right, 2)  # 左のセル自身の右辺と右列の右辺

    def test_colspan_cell_inner_boundary_keeps_one_line(self):
        # セル自身の右辺が代替になるのはセルの右端の列の境界だけ。colspan の内側の境界は右列の左辺で 1 本残す。
        col = '<colgroup><col style="border:1px solid #000"><col style="border:1px solid #000"></colgroup>'
        html = (f'<table style="border-collapse:collapse">{col}<tr><td colspan="2" style="border-right:1px solid #000">a</td></tr>'
                '<tr><td>b</td><td>c</td></tr></table>')
        first = [lines for left, top, right, bottom, lines in borders(html) if top == 0]
        lefts = sum(1 for lines in first for side, *_ in lines if side == 3)
        self.assertEqual(lefts, 2)  # 左列の左辺と、内側の境界の右列の左辺

    def test_rowspan_cell_right_border_covers_only_its_first_row(self):
        col = '<colgroup><col style="border:1px solid #000"><col style="border:1px solid #000"></colgroup>'
        html = (f'<table style="border-collapse:collapse">{col}<tr><td rowspan="2" style="border-right:1px solid #000">a</td>'
                '<td>b</td></tr><tr><td>c</td></tr></table>')
        lefts = [(top, [s for s, *_ in lines].count(3)) for left, top, right, bottom, lines in borders(html)
                 if left > 0 and any(s == 3 for s, *_ in lines)]
        self.assertEqual([top for top, _ in lefts], [20])  # 1 行目は右辺と統合、2 行目は右列の左辺が残る

    def boundary_lefts(self, html):
        # 右列の左辺（side 3）の区間を (上, 下) で返す。
        return sorted((top, bottom) for left, top, right, bottom, lines in borders(html)
                      if left > 0 and any(side == 3 for side, *_ in lines))

    def test_rowspan_right_cell_boundary_is_decided_per_row(self):
        col = '<colgroup><col style="border:1px solid #000"><col style="border:1px solid #000"></colgroup>'
        head = f'<table style="border-collapse:collapse">{col}'
        # 表示 → 非表示: 2 行目は左の区間が描かれないので右列の左辺を残す。
        shown_hidden = head + '<tr><td>a</td><td rowspan="2">b</td></tr><tr><td style="visibility:hidden">c</td></tr></table>'
        self.assertEqual(self.boundary_lefts(shown_hidden), [(20, 40)])
        # 非表示 → 表示: 1 行目だけ残す。
        hidden_shown = head + '<tr><td style="visibility:hidden">a</td><td rowspan="2">b</td></tr><tr><td>c</td></tr></table>'
        self.assertEqual(self.boundary_lefts(hidden_shown), [(0, 20)])
        # 左セル自身の右辺がある行も同じ。
        own = head + ('<tr><td style="border-right:1px solid #000">a</td><td rowspan="2">b</td></tr>'
                      '<tr><td style="visibility:hidden">c</td></tr></table>')
        self.assertEqual(self.boundary_lefts(own), [(20, 40)])

    def test_cell_right_border_merges_even_without_left_column_paint(self):
        html = ('<table style="border-collapse:collapse"><colgroup><col><col style="border:1px solid #000"></colgroup>'
                '<tr><td style="border-right:1px solid #000">a</td><td>b</td></tr></table>')
        self.assertFalse(self.boundary_lefts(html))

    def count_boundary_lines(self, html, x=None):
        # 2 列の表の境界に描かれる縦の線の本数: 左列側の右辺（左端 0 の枠）と右列側の左辺（左端が 0 より右の枠）。
        total = 0
        for left, top, right, bottom, lines in borders(html):
            for side, *_ in lines:
                if (side == 1 and left == 0) or (side == 3 and left > 0):
                    total += 1
        return total

    def test_right_cell_own_left_border_merges_with_left_column_right(self):
        col = '<colgroup><col style="border:1px solid #000"><col></colgroup>'
        html = (f'<table style="border-collapse:collapse">{col}<tr><td>a</td>'
                '<td style="border-left:1px solid #000">b</td></tr></table>')
        self.assertEqual(self.count_boundary_lines(html, 48), 1)
        both = ('<table style="border-collapse:collapse"><colgroup><col style="border:1px solid #000">'
                '<col style="border:1px solid #000"></colgroup><tr><td>a</td>'
                '<td style="border-left:1px solid #000">b</td></tr></table>')
        self.assertEqual(self.count_boundary_lines(both, 48), 1)

    def test_right_cell_rowspan_with_mixed_left_cells_keeps_one_line_per_row(self):
        col = '<colgroup><col style="border:1px solid #000"><col></colgroup>'
        html = (f'<table style="border-collapse:collapse">{col}<tr><td>a</td>'
                '<td rowspan="2" style="border-left:1px solid #000">b</td></tr>'
                '<tr><td style="visibility:hidden">c</td></tr></table>')
        # 1 行目は右セルの左辺と統合して左列の右辺を省き、2 行目は左列の区間が描かれない。右辺は 1 本も残らない。
        self.assertEqual(sum(side == 1 for _, _, _, _, lines in borders(html) for side, *_ in lines), 0)

    def test_empty_cell_border_is_not_drawn_so_the_column_line_stays(self):
        # 内容のないセルは自身の罫線が描かれない。その辺を根拠に列の罫線を省くと境界が 0 本になる。
        col = '<colgroup><col style="border:1px solid #000"><col></colgroup>'
        html = (f'<table style="border-collapse:collapse">{col}<tr><td>a</td>'
                '<td style="border-left:1px solid #000"></td></tr></table>')
        self.assertEqual(self.count_boundary_lines(html), 1)
        col2 = '<colgroup><col><col style="border:1px solid #000"></colgroup>'
        html = (f'<table style="border-collapse:collapse">{col2}<tr><td style="border-right:1px solid #000"></td>'
                '<td>b</td></tr></table>')
        self.assertEqual(self.count_boundary_lines(html), 1)
