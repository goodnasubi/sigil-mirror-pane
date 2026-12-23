"""段6cf　表残り補完11（CSS 行・行グループの hidden・列要素と表罫線の優先・縦並びの列要素 hidden・同順位の色違い）。"""

import unittest

from kagami import supports_matches
from test_stage6ca import borders, sides
from test_stage6ce import SOLID, CELLS, table, red

RED = "border:2px solid #f00"
TR = "<tr><td>a</td><td>b</td></tr>"


def css_table(first_row="", group="", mode="collapse"):
    # display: table / table-row / table-row-group / table-cell だけで組んだ 2 行 2 列の表。
    row = lambda style, a, b: (f'<div style="display:table-row;{style}"><div style="display:table-cell;{SOLID}">{a}</div>'
                               f'<div style="display:table-cell;{SOLID}">{b}</div></div>')
    rows = row(first_row, "a", "b") + row("", "c", "d")
    if group:
        rows = f'<div style="display:table-row-group;{group}">{rows}</div>'
    return f'<div style="display:table;border-collapse:{mode}">{rows}</div>'


class CssRowHiddenTests(unittest.TestCase):
    def test_row_bottom_hidden_removes_the_row_below_top(self):
        self.assertEqual(sides(css_table("border-bottom:2px hidden #f00")), [[0, 1, 3], [0, 1], [1, 2, 3], [1, 2]])

    def test_row_top_hidden(self):
        self.assertEqual(sides(css_table("border-top:2px hidden #f00")), [[1, 2, 3], [1, 2], [1, 2, 3], [1, 2]])

    def test_row_left_and_right_hidden_apply_to_the_end_cells(self):
        self.assertEqual(sides(css_table("border-left:2px hidden #f00")), [[0, 1, 2], [0, 1, 2], [1, 2, 3], [1, 2]])
        self.assertEqual(sides(css_table("border-right:2px hidden #f00")), [[0, 1, 2, 3], [0, 2], [1, 2, 3], [1, 2]])

    def test_border_style_shorthand_hidden(self):
        self.assertEqual(sides(css_table("border-style:hidden")), [[1], [], [1, 2, 3], [1, 2]])

    def test_row_group_hidden(self):
        self.assertEqual(sides(css_table(group="border-bottom:2px hidden #f00")), [[0, 1, 2, 3], [0, 1, 2], [1, 3], [1]])
        self.assertEqual(sides(css_table(group="border-left:2px hidden #f00")), [[0, 1, 2], [0, 1, 2], [1, 2], [1, 2]])

    def test_header_and_footer_groups(self):
        for role in ("table-header-group", "table-footer-group"):
            html = (f'<div style="display:table;border-collapse:collapse"><div style="display:{role};border-bottom:2px hidden #f00">'
                    f'<div style="display:table-row"><div style="display:table-cell;{SOLID}">a</div></div></div></div>')
            self.assertEqual(sides(html), [[0, 1, 3]], role)

    def test_same_result_as_html_rows(self):
        html = table(f'<tr style="border-bottom:2px hidden #f00">{CELLS}</tr><tr>{CELLS}</tr>')
        self.assertEqual(sides(html), sides(css_table("border-bottom:2px hidden #f00")))

    def test_separate_and_unspecified_keep_the_neighbours(self):
        for mode in ("separate", ""):
            self.assertEqual(sides(css_table("border-style:hidden", mode=mode)), [[0, 1, 2, 3]] * 4, mode)
            self.assertEqual(sides(css_table(group="border-style:hidden", mode=mode)), [[0, 1, 2, 3]] * 4, mode)

    def test_non_hidden_row_borders_win_since_6eg(self):
        # 段6eg: 3px の行（先頭の 2 セル）・行グループ（2 行全体）の外周が 2px のセルに勝つ。
        for html, expected in ((css_table("border:3px solid #f00"), [0, 0, 1, 2, 2, 3]),
                               (css_table(group="border:3px solid #f00"), [0, 0, 1, 1, 2, 2, 3, 3])):
            self.assertCountEqual([side for *_, lines in borders(html) for side, _, _, color in lines
                                   if color == "#ff0000"], expected)

    def test_weaker_hidden_still_wins(self):
        self.assertEqual(sides(css_table("border-bottom:1px hidden #f00")), [[0, 1, 3], [0, 1], [1, 2, 3], [1, 2]])

    def test_zoom_200(self):
        self.assertEqual(sides(css_table("border-bottom:2px hidden #f00"), zoom=200), [[0, 1, 3], [0, 1], [1, 2, 3], [1, 2]])

    def test_invalid_hidden_is_ignored(self):
        self.assertEqual(sides(css_table("border-bottom:2px bogus #f00")), [[0, 1, 2, 3], [0, 1, 2], [1, 2, 3], [1, 2]])

    def test_hidden_removes_only_the_overlapping_cells(self):
        # 行の一部（右端のセルの右辺）だけが隠れる。左のセルは変わらない。
        self.assertEqual(sides(css_table("border-right:2px hidden #f00"))[0], [0, 1, 2, 3])


class AnonymousCellAndBoundaryTests(unittest.TestCase):
    CELL = f'<div style="display:table-cell;{SOLID}">c</div>'

    def rows(self, style, first, group=False):
        body = (f'<div style="display:table-row;{style}">{first}</div><div style="display:table-row">{self.CELL}</div>')
        if group:
            body = f'<div style="display:table-row-group;{style}">{first}</div><div style="display:table-row-group">{self.CELL}</div>'
        return f'<div style="display:table;border-collapse:collapse">{body}</div>'

    def test_anonymous_cells_in_a_row_follow_the_row_hidden(self):
        # 行の中の匿名セル（文字・ブロックだけ）にも、行・行グループの hidden が効く（次の行の上辺が省かれる）。
        for first in ("a", "<div>a</div>"):
            self.assertEqual(sides(self.rows("border-bottom:2px hidden #f00", first)), [[1, 2, 3]], first)
            self.assertEqual(sides(self.rows("", first)), [[0, 1, 2, 3]], first)

    def test_anonymous_cells_in_a_row_group(self):
        self.assertEqual(sides(self.rows("border-bottom:2px hidden #f00", "a", group=True)), [[1, 2, 3]])

    def test_an_outer_row_group_does_not_leak_into_an_implicit_inner_table(self):
        inner = f'<div style="display:table-row"><div style="display:table-cell;{SOLID}">x</div></div>' * 2
        make = lambda style: (f'<table style="border-collapse:collapse"><tbody style="{style}"><tr><td>{inner}</td></tr>'
                              '</tbody></table>')
        self.assertEqual(sides(make("border-bottom:2px hidden #f00")), sides(make("")))


class ColumnBeatsTableTests(unittest.TestCase):
    def table(self, cols, mode="collapse", rows=TR, **kw):
        return red(table(cols + rows, mode, RED), **kw)

    def test_a_thicker_column_top_removes_the_table_top_over_that_column_only(self):
        self.assertEqual(self.table('<col style="border-top:4px solid #00f"><col>'),
                         [(0, 0, 320, 24, [1, 2, 3]), (18, 0, 320, 24, [0])])

    def test_bottom(self):
        self.assertEqual(self.table('<col><col style="border-bottom:4px solid #00f">'),
                         [(0, 0, 320, 24, [0, 1, 3]), (0, 0, 34, 24, [2])])

    def test_left_and_right_edges(self):
        self.assertEqual(self.table('<col style="border-left:4px solid #00f"><col>', rows=TR + TR),
                         [(0, 0, 320, 44, [0, 1, 2])])
        self.assertEqual(self.table('<col><col style="border-right:4px solid #00f">', rows=TR + TR),
                         [(0, 0, 320, 44, [0, 2, 3])])

    def test_column_group_applies_to_all_its_columns(self):
        self.assertEqual(self.table('<colgroup style="border-top:4px solid #00f"><col><col></colgroup>'),
                         [(0, 0, 320, 24, [1, 2, 3])])

    def test_a_better_line_style_wins_at_the_same_width(self):
        # 表が dashed、列が solid（同じ太さで線種が上）。
        html = table('<col style="border-top:2px solid #00f"><col>' + TR, "collapse", "border:2px dashed #f00")
        self.assertEqual(red(html), [(0, 0, 320, 24, [1, 2, 3]), (18, 0, 320, 24, [0])])

    def test_colour_only_difference_goes_to_the_column(self):
        # CSS 2.1 の優先は列 > 列グループ > 表。
        self.assertEqual(self.table('<col style="border-top:2px solid #00f"><col>'),
                         [(0, 0, 320, 24, [1, 2, 3]), (18, 0, 320, 24, [0])])

    def test_same_colour_leaves_the_table_line(self):
        got = self.table('<col style="border-top:2px solid #f00"><col>')
        self.assertIn((0, 0, 320, 24, [0, 1, 2, 3]), got)

    def test_a_weaker_column_leaves_the_table_line(self):
        for line in ("1px solid #00f", "2px dotted #00f"):
            self.assertEqual(self.table(f'<col style="border-top:{line}"><col>'), [(0, 0, 320, 24, [0, 1, 2, 3])], line)

    def test_hidden_column_top_removes_the_table_top_over_it(self):
        self.assertEqual(self.table('<col style="border-top:2px hidden #00f"><col>'),
                         [(0, 0, 320, 24, [1, 2, 3]), (18, 0, 320, 24, [0])])

    def test_a_thicker_cell_edge_still_wins_over_the_column(self):
        html = table('<col style="border-top:4px solid #00f"><col><tr><td style="border-top:6px solid #000">a</td><td>b</td></tr>',
                     "collapse", RED)
        self.assertEqual(red(html), [(0, 0, 320, 30, [1, 2, 3]), (18, 0, 320, 30, [0])])

    def test_separate_and_unspecified_keep_the_table_line(self):
        for mode in ("separate", ""):
            self.assertEqual(self.table('<col style="border-top:4px solid #00f"><col>', mode), [(0, 0, 320, 24, [0, 1, 2, 3])], mode)

    def test_css_table_column(self):
        html = ('<div style="display:table;border-collapse:collapse;' + RED + '">'
                '<div style="display:table-column;border-top:4px solid #00f"></div>'
                '<div style="display:table-row"><div style="display:table-cell">a</div>'
                '<div style="display:table-cell">b</div></div></div>')
        self.assertEqual(red(html), [(0, 0, 52, 24, [1, 2, 3]), (18, 0, 52, 24, [0])])

    def test_zoom_200(self):
        self.assertEqual(self.table('<col style="border-top:4px solid #00f"><col>', zoom=200),
                         [(0, 0, 320, 48, [1, 2, 3]), (36, 0, 320, 48, [0])])

    def test_a_strong_column_replaces_the_thin_cell_edge_since_6cg(self):
        # 段6cg: 列の太い右罫線は、左のセル自身の右辺も置き換える（セルの辺を省き、列の罫線を別に描く）。
        html = table(f'<col style="border-right:4px solid #f00"><col><tr>{CELLS}</tr>')
        self.assertEqual(sides(html), [[1], [0, 2, 3], [0, 1, 2]])


def stacked(col, mode="collapse", rows=2):
    cells = "".join(f'<td style="{SOLID}">c{i}</td>' for i in range(12))
    return f'<table style="border-collapse:{mode}">{col}' + f"<tr>{cells}</tr>" * rows + "</table>"


class StackedColumnHiddenTests(unittest.TestCase):
    PLAIN = [[0, 1, 2, 3]] * 24

    def test_the_plain_table_is_unchanged(self):
        self.assertEqual(sides(stacked("<col>" * 12)), self.PLAIN)

    def test_right_hidden_closes_the_right_side_of_that_columns_cells(self):
        got = sides(stacked('<col style="border-right:2px hidden #f00">' + "<col>" * 11))
        expected = list(self.PLAIN)
        expected[0] = [0, 2, 3]
        expected[12] = [0, 2, 3]
        expected[1] = [0, 1, 2]    # 右隣の列の左辺も同じ境界なので隠れる
        expected[13] = [0, 1, 2]
        self.assertEqual(got, expected)

    def test_left_hidden_of_the_next_column_is_the_same_boundary(self):
        got = sides(stacked("<col>" + '<col style="border-left:2px hidden #f00">' + "<col>" * 10))
        expected = list(self.PLAIN)
        for index in (0, 12):
            expected[index] = [0, 2, 3]
        for index in (1, 13):
            expected[index] = [0, 1, 2]
        self.assertEqual(got, expected)

    def test_top_and_bottom_apply_to_the_first_and_last_cell_of_the_column(self):
        got = sides(stacked('<col style="border-top:2px hidden #f00;border-bottom:2px hidden #f00">' + "<col>" * 11))
        expected = list(self.PLAIN)
        expected[0] = [1, 2, 3]
        expected[12] = [0, 1, 3]
        self.assertEqual(got, expected)

    def test_separate_and_unspecified_are_unchanged(self):
        for mode in ("separate", ""):
            self.assertEqual(sides(stacked('<col style="border-right:2px hidden #f00">' + "<col>" * 11, mode)),
                             self.PLAIN, mode)

    def test_column_group_hidden(self):
        got = sides(stacked('<colgroup style="border-left:2px hidden #f00"><col><col></colgroup>' + "<col>" * 10))
        expected = list(self.PLAIN)
        for index in (0, 12):
            expected[index] = [0, 1, 2]
        self.assertEqual(got, expected)

    def test_a_spanning_cell_is_not_interpreted(self):
        cells = "".join(f'<td style="{SOLID}">c{i}</td>' for i in range(11))
        html = ('<table style="border-collapse:collapse"><col style="border-right:2px hidden #f00">' + "<col>" * 10 +
                f'<tr><td colspan="2" style="{SOLID}">s</td>{cells}</tr></table>')
        self.assertEqual(sides(html), [[0, 1, 2, 3]] * 12)

    def test_a_spanning_first_cell_is_the_first_of_its_columns(self):
        # 先頭が複数列を跨ぐセルのとき、列の上 hidden は跨ぐセル自身に当たり、次のセルには及ばない（下 hidden は列の最後のセルに当たる）。
        cells = "".join(f'<td style="{SOLID}">c{i}</td>' for i in range(10))
        html = ('<table style="border-collapse:collapse"><col style="border-top:2px hidden #f00;border-bottom:2px hidden #f00">'
                + "<col>" * 11 + f'<tr><td colspan="2" style="{SOLID}">s</td>{cells}</tr><tr><td style="{SOLID}">n</td></tr></table>')
        got = sides(html)
        # 段6cg: 跨ぐセル自身も、その列の最初のセルなら上 hidden が当たる（次の行のセルの上辺は残る）。
        self.assertEqual(got[0], [1, 2, 3])
        self.assertEqual(got[-1], [0, 1, 3])

    def test_no_hidden_columns_leave_the_page_unchanged(self):
        self.assertEqual(sides(stacked("")), self.PLAIN)


class ColourTieTests(unittest.TestCase):
    def cols(self, html):
        return sorted((b[0], b[1], b[2], b[3], sorted((line[0], line[3]) for line in b[4])) for b in borders(html))

    def test_column_beats_column_group_on_the_same_boundary(self):
        html = table('<colgroup style="border-right:2px solid #00f"><col><col style="border-right:2px solid #f00"></colgroup>' + TR)
        got = [line for b in borders(html) for line in b[4] if line[0] == 1 and line[3] in ("#ff0000", "#0000ff")]
        self.assertEqual([line[3] for line in got], ["#ff0000"])

    def test_column_group_beats_the_table(self):
        html = table('<colgroup style="border-top:2px solid #00f"><col><col></colgroup>' + TR, "collapse", "border:2px solid #0f0")
        tops = [line for b in borders(html) for line in b[4] if line[0] == 0 and line[3] == "#00ff00"]
        self.assertEqual(tops, [])

    def test_cell_beats_the_column_and_the_table(self):
        html = table('<col style="border-top:2px solid #00f"><col><tr><td style="border-top:2px solid #f00">a</td><td>b</td></tr>',
                     "collapse", "border:2px solid #0f0")
        colour = [line[3] for b in borders(html) for line in b[4] if line[0] == 0]
        self.assertIn("#ff0000", colour)
        self.assertNotIn("#0000ff", colour)

    def test_left_cell_beats_the_right_cell(self):
        html = table('<tr><td style="border:2px solid #f00">a</td><td style="border:2px solid #00f">b</td></tr>')
        self.assertEqual(sides(html), [[0, 1, 2, 3], [0, 1, 2]])


class UnchangedTests(unittest.TestCase):
    def test_pages_without_these_specs_are_unchanged(self):
        html = table(f"<tr>{CELLS}</tr><tr>{CELLS}</tr>")
        self.assertEqual(sides(html), [[0, 1, 2, 3], [0, 1, 2], [1, 2, 3], [1, 2]])
        self.assertEqual(red(table(f"<tr>{TR[4:-5]}</tr>", "collapse", RED)), [(0, 0, 320, 24, [0, 1, 2, 3])])

    def test_a_table_with_a_hidden_free_column_is_unchanged(self):
        html = table('<col style="border-top:1px solid #00f"><col>' + TR, "collapse", RED)
        self.assertEqual(red(html), [(0, 0, 320, 24, [0, 1, 2, 3])])

    def test_separate_css_rows_without_hidden_are_unchanged(self):
        self.assertEqual(sides(css_table(mode="separate")), [[0, 1, 2, 3]] * 4)


class SupportsTests(unittest.TestCase):
    def test_hidden_declarations_for_rows_and_groups(self):
        for decl in ("border-bottom:2px hidden red", "border-style:hidden", "border:2px hidden"):
            self.assertTrue(supports_matches(f"({decl})"), decl)
        for decl in ("border-bottom:2px bogus red", "border-style:bogus"):
            self.assertFalse(supports_matches(f"({decl})"), decl)
        for decl in ("display:table-row", "display:table-row-group", "display:table-column"):
            self.assertTrue(supports_matches(f"({decl})"), decl)

    def test_supports_selects_the_row_rule(self):
        css = ("@supports (border-bottom:2px hidden red){.r{border-bottom:2px hidden #f00}} "
               "@supports (border-style:bogus){.r{border-bottom:2px solid #f00}}")
        row = lambda cls: (f'<div style="display:table-row" class="{cls}"><div style="display:table-cell;{SOLID}">a</div></div>')
        html = (f'<style>{css}</style><div style="display:table;border-collapse:collapse">{row("r")}{row("")}</div>')
        self.assertEqual(sides(html), [[0, 1, 3], [1, 2, 3]])

    def test_container_style_query(self):
        css = ("div.o{container-type:inline-size;border-style:hidden} "
               "@container style(border-style:hidden){.r{border-bottom:2px hidden #f00}}")
        row = lambda cls: (f'<div style="display:table-row" class="{cls}"><div style="display:table-cell;{SOLID}">a</div></div>')
        html = (f'<style>{css}</style><div class="o"><div style="display:table;border-collapse:collapse">'
                f'{row("r")}{row("")}</div></div>')
        self.assertEqual(sides(html), [[0, 1, 3], [1, 2, 3]])


if __name__ == "__main__":
    unittest.main()
