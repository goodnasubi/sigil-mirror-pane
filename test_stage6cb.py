"""段6cb　表残り補完9（hidden の罫線・縦並びで複数列を跨ぐ列要素・列要素が強いときの隣のセルの辺の省略・表罫線の優先）。"""

import unittest

from kagami import layout, supports_matches
from test_stage6ca import borders, fills, segment, sides

C = '<table style="border-collapse:%s">%s</table>'
SOLID = "2px solid #000"
REST = "".join(f"<td>d{i}</td>" for i in range(10))


def pair(left, right, mode="collapse"):
    return C % (mode, f'<tr><td style="border:{SOLID};{left}">a</td><td style="border:{SOLID};{right}">b</td></tr>')


def lines(html, **kw):
    return [line for b in borders(html, **kw) for line in b[4]]


class HiddenTests(unittest.TestCase):
    def test_collapse_drops_both_sides_of_a_hidden_edge(self):
        self.assertEqual(sides(pair("border-right-style:hidden", "")), [[0, 2, 3], [0, 1, 2]])
        self.assertEqual(sides(pair("", "border-left-style:hidden")), [[0, 2, 3], [0, 1, 2]])
        # 左のセルの右辺・右のセルの左辺のどちらが hidden でも、境界には線がない。
        self.assertEqual(segment(pair("", "border-left-style:hidden"), 1), [(80, 0, 24)])
        self.assertEqual(segment(pair("", "border-left-style:hidden"), 3), [(0, 0, 24)])

    def test_separate_only_drops_the_hidden_side_and_keeps_the_neighbour(self):
        self.assertEqual(sides(pair("border-right-style:hidden", "", "separate")), [[0, 2, 3], [0, 1, 2, 3]])
        self.assertEqual(sides(pair("border-right-style:hidden", "", "")), [[0, 2, 3], [0, 1, 2, 3]])
        self.assertEqual(sides(pair("", "border-left-style:hidden", "separate")), [[0, 1, 2, 3], [0, 1, 2]])

    def test_none_does_not_win_but_hidden_does(self):
        self.assertEqual(sides(pair("border-right-style:none", "")), [[0, 2, 3], [0, 1, 2, 3]])
        self.assertEqual(sides(pair("border-right-style:hidden", "")), [[0, 2, 3], [0, 1, 2]])

    def test_a_cell_with_only_a_hidden_side_still_hides_the_neighbour(self):
        html = C % ("collapse", f'<tr><td style="border-right:2px hidden #000">a</td><td style="border:{SOLID}">b</td></tr>')
        self.assertEqual(sides(html), [[0, 1, 2]])
        html = html.replace("collapse", "separate")
        self.assertEqual(sides(html), [[0, 1, 2, 3]])

    def test_hidden_wins_over_a_thicker_neighbour(self):
        html = C % ("collapse", f'<tr><td style="border-right:1px hidden #000">a</td><td style="border:5px solid #000">b</td></tr>')
        self.assertEqual([s for s in sides(html)], [[0, 1, 2]])

    def test_hidden_with_rowspan_hides_only_the_facing_segment(self):
        html = C % ("collapse", f'<tr><td rowspan="2" style="border:{SOLID};border-right-style:hidden">a</td>'
                                f'<td style="border:{SOLID}">b</td></tr><tr><td style="border:{SOLID}">c</td></tr>')
        self.assertEqual(segment(html, 3), [(0, 0, 24)])
        self.assertEqual(segment(html, 1), [(80, 0, 24), (80, 24, 48)])

    def test_vertical_hidden_hides_the_lower_neighbour(self):
        # b の下辺が hidden のとき、より太い d の上辺（5px）も描かれない。hidden でなければ d の上辺が勝って残る。
        html = C % ("collapse", f'<tr><td style="border:{SOLID}">a</td><td style="border:{SOLID};border-bottom-style:hidden">b</td></tr>'
                                f'<tr><td style="border:{SOLID}">c</td><td style="border:{SOLID};border-top:5px solid #000">d</td></tr>')
        plain = html.replace(";border-bottom-style:hidden", "")
        lower = lambda page: [s for s in segment(page, 0) if s[0] > 0 and s[1] >= 48]
        self.assertEqual(len(lower(plain)), 1)
        self.assertEqual(lower(html), [])

    def test_table_hidden_removes_the_edge_cell_lines(self):
        html = f'<table style="border-collapse:collapse;border:2px hidden #000"><tr><td style="border:{SOLID}">a</td></tr></table>'
        self.assertEqual(lines(html), [])
        sep = html.replace("collapse", "separate")
        self.assertEqual(sides(sep), [[0, 1, 2, 3]])

    def test_hidden_cell_side_also_hides_the_column_line(self):
        html = ('<table style="border-collapse:collapse"><col style="border:4px solid #f00"><col>'
                f'<tr><td style="border-right:2px hidden #000">a</td><td style="border:1px solid #000">b</td></tr></table>')
        self.assertEqual(segment(html, 1), [(64, 0, 22)])
        self.assertEqual(segment(html, 3), [(0, 0, 22)])

    def test_zoom_200(self):
        got = borders(pair("border-right-style:hidden", ""), width=640, zoom=200)
        self.assertEqual([sorted(s for s, *_ in b[4]) for b in got], [[0, 2, 3], [0, 1, 2]])

    def test_hidden_on_ordinary_boxes_draws_nothing_and_invalid_styles_are_ignored(self):
        self.assertEqual(borders(f'<div style="border:{SOLID};border-style:hidden">x</div>'), [])
        self.assertEqual(borders('<div style="border:1px hidden #000">x</div>'), [])
        self.assertEqual(len(borders(f'<div style="border:{SOLID};border-style:bogus">x</div>')), 1)

    def test_pages_without_hidden_are_unchanged(self):
        self.assertEqual(sides(pair("", "")), [[0, 1, 2, 3], [0, 1, 2]])
        self.assertEqual(sides(pair("", "", "separate")), [[0, 1, 2, 3], [0, 1, 2, 3]])


class StackedSpanTests(unittest.TestCase):
    TWO = '<col style="background-color:#0f0;border:2px solid #f00"><col style="background-color:#00f;border:2px solid #f00">' + "<col>" * 10

    def table(self, cols, first, count=1):
        rows = "".join(f'<tr><td colspan="2"{first}>r{i}</td>{REST}</tr>' for i in range(count))
        return f'<table style="border-collapse:collapse">{cols}{rows}</table>'   # 段6eh: 列の罫線は collapse でだけ描く

    def test_spanning_cell_gets_the_first_background(self):
        self.assertEqual([f[4] for f in fills(self.table(self.TWO, ""))], ["#00ff00"])
        self.assertEqual(fills(self.table(self.TWO, "", 1))[0][:4], [0, 0, 320, 20])

    def test_second_column_background_is_used_when_the_first_has_none(self):
        cols = '<col><col style="background-color:#00f">' + "<col>" * 10
        self.assertEqual([f[4] for f in fills(self.table(cols, ""))], ["#0000ff"])

    def test_collapsed_columns_are_skipped_and_all_collapsed_draws_nothing(self):
        one = '<col style="background-color:#0f0;visibility:collapse"><col style="background-color:#00f">' + "<col>" * 10
        both = '<col style="background-color:#0f0;visibility:collapse"><col style="background-color:#00f;visibility:collapse">' + "<col>" * 10
        self.assertEqual([f[4] for f in fills(self.table(one, ""))], ["#0000ff"])
        self.assertEqual(fills(self.table(both, "")), [])

    def test_cell_own_background_and_hidden_cell_win(self):
        self.assertEqual(fills(self.table(self.TWO, ' style="background-color:#f00"')), [[0, 0, 320, 20, "#ff0000"]])
        self.assertEqual(fills(self.table(self.TWO, ' style="visibility:hidden"')), [])

    def test_empty_cells_hide_draws_nothing(self):
        html = f'<table style="empty-cells:hide">{self.TWO}<tr><td colspan="2"></td>{REST}</tr></table>'
        self.assertEqual(fills(html), [])

    def test_borders_follow_left_of_first_and_right_of_last_with_top_bottom_on_first_and_last_rows(self):
        self.assertEqual(sides(self.table(self.TWO, "", 3)), [[0, 1, 3], [1, 3], [1, 2, 3]])

    def test_only_the_first_column_has_a_line_so_the_right_side_is_absent(self):
        cols = '<col style="border:2px solid #f00">' + "<col>" * 11
        self.assertEqual(sides(self.table(cols, "")), [[0, 2, 3]])

    def test_group_frame_on_a_spanning_cell(self):
        group = '<colgroup style="border:2px solid #f00"><col><col></colgroup>' + "<col>" * 10
        self.assertEqual(sides(self.table(group, "", 2)), [[0, 1, 3], [1, 2, 3]])

    def test_zoom_200_and_single_column_cells_are_unchanged(self):
        self.assertEqual(len(fills(self.table(self.TWO, ""), width=640, zoom=200)), 1)
        cells = "".join(f"<td>d{i}</td>" for i in range(11))
        cols = '<col style="background-color:#0f0">' + "<col>" * 11
        self.assertEqual(len(fills(f"<table>{cols}<tr><td>c0</td>{cells}</tr></table>")), 1)


def col_table(col, cell, extra=""):
    return (f'<table style="border-collapse:collapse"><col style="border:{col}"><col>'
            f'<tr><td>a</td><td style="border:{cell}">b</td></tr>{extra}</table>')


class ColumnOverCellTests(unittest.TestCase):
    def test_stronger_column_line_removes_the_neighbour_side(self):
        # 太い列の線: 隣の細いセルの左辺は省かれ、列の線（a の右）が残る。
        html = col_table("4px solid #f00", "1px solid #000")
        self.assertEqual(segment(html, 3), [(0, 0, 22)])
        self.assertEqual(sides(html), [[0, 1, 2, 3], [0, 1, 2]])

    def test_same_width_with_a_higher_style_wins_too(self):
        html = col_table("2px solid #f00", "2px dashed #000")
        self.assertEqual(segment(html, 3), [(0, 0, 24)])

    def test_weaker_column_line_is_dropped_as_in_6ca(self):
        html = col_table("1px solid #f00", "2px solid #000")
        self.assertEqual(sides(html), [[0, 2, 3], [0, 1, 2, 3]])
        html = col_table("2px dashed #f00", "2px solid #000")
        self.assertEqual(sides(html), [[0, 2, 3], [0, 1, 2, 3]])

    def test_equal_rank_with_a_different_color_cell_wins_since_6ce(self):
        # 段6ce: 同順位で色だけが違うときは、CSS の優先（セル > 列）でセルの罫線が勝ち、列の罫線を省く（段6cb は両方を残していた）。
        html = col_table("2px solid #f00", "2px solid #000")
        self.assertEqual(sides(html), [[0, 2, 3], [0, 1, 2, 3]])

    def test_only_rows_where_the_column_line_is_drawn_are_removed(self):
        # b は 2 行を跨ぐ。1 行目は a（列の線が描かれる）、2 行目の c は自身の右辺があり列の線が描かれない。
        html = ('<table style="border-collapse:collapse"><col style="border:4px solid #f00"><col>'
                '<tr><td>a</td><td rowspan="2" style="border:1px solid #000">b</td></tr>'
                '<tr><td style="border-right:1px solid #0f0">c</td></tr></table>')
        self.assertEqual(segment(html, 3), [(0, 0, 22), (0, 22, 42)])

    def test_column_group_frame_acts_like_a_column_line(self):
        html = ('<table style="border-collapse:collapse"><colgroup style="border:4px solid #f00"><col></colgroup><col>'
                f'<tr><td>a</td><td style="border:1px solid #000">b</td></tr></table>')
        self.assertEqual(segment(html, 3), [(0, 0, 22)])

    def test_separate_and_plain_tables_are_unchanged(self):
        html = col_table("4px solid #f00", "1px solid #000").replace("collapse", "separate")
        # 段6eh: 期待値の差し替え。separate では列の罫線は描かない（セル自身の罫線だけ）。
        self.assertEqual(sides(html), [[0, 1, 2, 3]])


class TableBorderTests(unittest.TestCase):
    def one(self, table, cell):
        # 先頭はセル自身、2 つ目は表自身の枠。セルの辺だけを返す。
        return sides(f'<table style="border-collapse:collapse;border:{table}"><tr><td style="border:{cell}">a</td></tr></table>')[0]

    def test_table_wins_when_thicker_or_identical(self):
        self.assertEqual(self.one("5px solid #000", "2px solid #000"), [])
        self.assertEqual(self.one("3px solid #f00", "3px solid #f00"), [])
        # 同じ太さで表の線種が上（表が solid・セルが dashed）なら、セルの辺を省く。
        self.assertEqual(self.one("3px solid #f00", "3px dashed #f00"), [])

    def test_thinner_table_or_color_only_difference_drops_the_table_line_since_6ce(self):
        # 段6ce: 表のほうが細い・同順位で色だけが違うときは、CSS の優先（セル > 表）に従い表の罫線を省く（段6cb は両方を残していた）。
        for table, cell in (("1px solid #000", "3px solid #f00"), ("3px solid #00f", "3px solid #f00"),
                            ("3px dashed #f00", "3px solid #f00")):
            html = f'<table style="border-collapse:collapse;border:{table}"><tr><td style="border:{cell}">a</td></tr></table>'
            self.assertEqual(sides(html), [[0, 1, 2, 3]], table)


class SupportsTests(unittest.TestCase):
    def test_hidden_forms_are_true(self):
        for decl in ("border-style:hidden", "border:1px hidden red", "border-right-style:hidden", "border-collapse:collapse"):
            self.assertTrue(supports_matches(f"({decl})"), decl)

    def test_unsupported_forms_are_false(self):
        for decl in ("border-style:bogus", "border:1px bogus red", "border-style:hidden hidden hidden hidden hidden"):
            self.assertFalse(supports_matches(f"({decl})"), decl)

    def test_supports_selects_the_rule(self):
        css = "@supports (border-style:hidden){td.x{border-right-style:hidden}} @supports (border-style:bogus){td.x{border:9px solid #000}}"
        html = (f'<style>td{{border:{SOLID}}} {css}</style><table style="border-collapse:collapse"><tr><td class="x">a</td>'
                '<td>b</td></tr></table>')
        self.assertEqual(sides(html), [[0, 2, 3], [0, 1, 2]])

    def test_invalid_declaration_is_ignored_and_the_next_one_applies(self):
        html = (f'<table style="border-collapse:collapse"><tr><td style="border:{SOLID};border-right-style:bogus;'
                f'border-right-style:hidden">a</td><td style="border:{SOLID}">b</td></tr></table>')
        self.assertEqual(sides(html), [[0, 2, 3], [0, 1, 2]])

    def test_container_style_query_for_hidden(self):
        css = ("div.o{container-type:inline-size;border-style:hidden} "
               "@container style(border-style:hidden){td.x{border-right-style:hidden}}")
        html = (f'<style>td{{border:{SOLID}}} {css}</style><div class="o"><table style="border-collapse:collapse"><tr>'
                '<td class="x">a</td><td>b</td></tr></table></div>')
        self.assertEqual(sides(html)[:2], [[0, 2, 3], [0, 1, 2]])


if __name__ == "__main__":
    unittest.main()
