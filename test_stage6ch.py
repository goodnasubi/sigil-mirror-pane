"""段6ch　表残り補完13（縦並びでの表自身の罫線の省略・暗黙の CSS 表の内側罫線）。"""

import unittest

from kagami import supports_matches
from test_stage6ca import borders, sides, spots
from test_stage6ce import SOLID, table, red
from test_stage6cf import RED, css_table

HIDE = "border-%s:2px hidden #0f0"


def stacked(cols, extra="border:2px solid #f00", mode="collapse", cellst=""):
    cells = "".join(f'<td style="{cellst}">c{i}</td>' for i in range(12))
    return f'<table style="border-collapse:{mode};{extra}">{cols}<tr>{cells}</tr><tr>{cells}</tr></table>'


def first_col(style):
    return f'<col style="{style}">' + "<col>" * 11


def last_col(style):
    return "<col>" * 11 + f'<col style="{style}">'


FULL = [(0, 0, 320, 484, [0, 1, 2, 3])]


class StackedTableFrameTests(unittest.TestCase):
    def test_the_plain_stacked_table_keeps_its_frame(self):
        self.assertEqual(red(stacked("<col>" * 12)), FULL)

    def test_top_hidden_of_the_first_cell_removes_the_table_top(self):
        self.assertEqual(red(stacked(first_col(HIDE % "top"))), [(0, 0, 320, 484, [1, 2, 3])])

    def test_bottom_hidden_of_the_last_cell_removes_the_table_bottom(self):
        self.assertEqual(red(stacked(last_col(HIDE % "bottom"))), [(0, 0, 320, 484, [0, 1, 3])])

    def test_top_hidden_of_a_later_column_is_not_a_table_edge(self):
        cols = "<col>" + '<col style="border-top:2px hidden #0f0">' + "<col>" * 10
        self.assertEqual(red(stacked(cols)), FULL)

    def test_bottom_hidden_of_a_non_last_cell_keeps_the_table_bottom(self):
        self.assertEqual(red(stacked(first_col(HIDE % "bottom"))), FULL)

    def test_left_hidden_removes_the_table_left_over_that_columns_cells_only(self):
        got = red(stacked(first_col(HIDE % "left")))
        self.assertEqual(got, [(0, 0, 320, 484, [0, 1, 2]), (0, 0, 320, 2, [3]), (0, 22, 320, 242, [3]),
                               (0, 262, 320, 484, [3])])

    def test_a_table_height_share_moves_the_omitted_range(self):
        got = red(stacked(first_col(HIDE % "left"), "border:2px solid #f00;height:600px"))
        self.assertEqual(got, [(0, 0, 320, 604, [0, 1, 2]), (0, 0, 320, 2, [3]), (0, 27, 320, 302, [3]),
                               (0, 327, 320, 604, [3])])

    def test_a_spanning_first_cell_also_removes_the_table_top(self):
        cells = "".join(f"<td>c{i}</td>" for i in range(10))
        html = (f'<table style="border-collapse:collapse;{RED}">{first_col(HIDE % "top")}'
                f'<tr><td colspan="2">s</td>{cells}</tr><tr><td>n</td></tr></table>')
        self.assertEqual([r[4] for r in red(html)], [[1, 2, 3]])

    def test_separate_and_unspecified_keep_the_table_frame(self):
        for mode in ("separate", ""):
            self.assertEqual(red(stacked(first_col(HIDE % "top"), mode=mode)), FULL, mode)

    def test_a_strong_non_hidden_column_removes_the_table_line_when_stacked(self):
        # 段6ci で対応（段6ch までは未対応で、表の枠は全辺残っていた）。詳細は test_stage6ci.py。
        self.assertEqual(red(stacked(first_col("border-top:4px solid #00f"))), [(0, 0, 320, 484, [1, 2, 3])])

    def test_zoom_200(self):
        self.assertEqual([r[4] for r in red(stacked(first_col(HIDE % "top")), zoom=200, width=640)], [[1, 2, 3]])

    def test_a_normal_table_is_as_before(self):
        html = table('<col style="border-top:2px hidden #00f"><col><tr><td>a</td><td>b</td></tr>', "collapse", RED)
        self.assertEqual(red(html), [(0, 0, 320, 24, [1, 2, 3]), (18, 0, 320, 24, [0])])


def cell(text, style=SOLID):
    return f'<div style="display:table-cell;{style}">{text}</div>'


def row(*cells, style=""):
    return f'<div style="display:table-row;{style}">' + "".join(cells) + "</div>"


BLUE = "border:2px solid #00f"


def blue(html):
    return [(b[0], b[2], sorted(line[0] for line in b[4] if line[3] == "#0000ff"))
            for b in borders(html) if any(line[3] == "#0000ff" for line in b[4])]


def black(html):
    return [sorted(line[0] for line in b[4] if line[3] == "#000000") for b in borders(html)
            if any(line[3] == "#000000" for line in b[4])]


class ImplicitTableInCellTests(unittest.TestCase):
    INNER = row(cell("x"), cell("y"))

    def test_the_inner_cells_and_the_outer_cell_are_all_drawn_in_collapse(self):
        html = f'<table style="border-collapse:collapse"><tr><td style="{BLUE}">{self.INNER}</td><td>b</td></tr></table>'
        self.assertEqual(blue(html), [(0, 96, [0, 1, 2, 3])])
        self.assertEqual(black(html), [[0, 1, 2, 3], [0, 1, 2]])

    def test_separate_and_unspecified_draw_everything_too(self):
        for mode in ("separate", ""):
            html = (f'<table style="border-collapse:{mode}"><tr><td style="{BLUE}">{self.INNER}</td><td>b</td></tr></table>')
            self.assertEqual([b[2] for b in blue(html)], [[0, 1, 2, 3]], mode)
            self.assertEqual(black(html), [[0, 1, 2, 3], [0, 1, 2, 3]], mode)

    def test_the_same_as_an_explicit_nested_table(self):
        inner = (f'<table style="border-collapse:collapse"><tr><td style="{SOLID}">x</td><td style="{SOLID}">y</td></tr></table>')
        html = lambda body: f'<table style="border-collapse:collapse"><tr><td style="{BLUE}">{body}</td><td>b</td></tr></table>'
        self.assertEqual(sides(html(self.INNER)), sides(html(inner)))
        self.assertEqual(blue(html(self.INNER)), blue(html(inner)))

    def test_an_outer_row_group_hidden_does_not_leak_into_the_implicit_table(self):
        outer = lambda style: (f'<table style="border-collapse:collapse"><tbody style="{style}"><tr><td>'
                               f'{row(cell("x"))}{row(cell("y"))}</td></tr></tbody></table>')
        self.assertEqual(sides(outer("border-bottom:2px hidden #f00")), sides(outer("")))
        self.assertEqual(sides(outer("border-style:hidden")), sides(outer("")))

    def test_an_outer_cell_hidden_does_not_remove_the_inner_cells(self):
        html = f'<table style="border-collapse:collapse"><tr><td style="border:2px hidden #00f">{self.INNER}</td></tr></table>'
        self.assertEqual(black(html), [[0, 1, 2, 3], [0, 1, 2]])

    def test_an_implicit_table_inside_a_table_cell(self):
        html = ('<div style="display:table;border-collapse:collapse"><div style="display:table-row">'
                f'<div style="display:table-cell;{BLUE}">{self.INNER}</div></div></div>')
        self.assertEqual([b[2] for b in blue(html)], [[0, 1, 2, 3]])
        self.assertEqual(black(html), [[0, 1, 2, 3], [0, 1, 2]])

    def test_a_bordered_div_around_an_implicit_table(self):
        html = f'<div style="{BLUE}">{self.INNER}</div>'
        self.assertEqual([b[2] for b in blue(html)], [[0, 1, 2, 3]])
        self.assertEqual(black(html), [[0, 1, 2, 3], [0, 1, 2, 3]])

    def test_outside_a_cell_the_implicit_table_is_as_before(self):
        self.assertEqual(sides(self.INNER), [[0, 1, 2, 3], [0, 1, 2, 3]])
        # 親が border-collapse: collapse なら暗黙の表も collapse を継承し、隣り合う辺は 1 本になる（従来どおり）。
        self.assertEqual(sides(f'<div style="border-collapse:collapse">{self.INNER}</div>'), [[0, 1, 2, 3], [0, 1, 2]])

    def test_zoom_200(self):
        html = f'<table style="border-collapse:collapse"><tr><td style="{BLUE}">{self.INNER}</td></tr></table>'
        got = [sorted(line[0] for line in b[4] if line[3] == "#0000ff") for b in borders(html, zoom=200)
               if any(line[3] == "#0000ff" for line in b[4])]
        self.assertEqual(got, [[0, 1, 2, 3]])

    def test_a_bordered_outer_cell_widens_a_nested_table_column(self):
        # 入れ子の表を入れた罫線付きのセルは、そのセルの枠の分も数えて列が決まる（内側の右端のセルの左右が潰れない）。
        inner = (f'<table style="border-collapse:collapse"><tr><td style="{SOLID}">x</td><td style="{SOLID}">y</td></tr></table>')
        html = f'<table style="border-collapse:collapse"><tr><td style="{BLUE}">{inner}</td><td>b</td></tr></table>'
        self.assertEqual(black(html), [[0, 1, 2, 3], [0, 1, 2]])


class UnchangedTests(unittest.TestCase):
    def test_a_borderless_nested_table_keeps_the_text_positions(self):
        inner = '<table style="border-collapse:collapse"><tr><td>xyz</td></tr></table>'
        self.assertEqual(spots(f"<table><tr><td>{inner}</td><td>b</td></tr></table>"),
                         [("xyz", 0, 0), ("b", 64, 0), ("│", 48, 0)])

    def test_non_hidden_css_row_borders_win_since_6eg(self):
        html = css_table("border:3px solid #f00")
        self.assertCountEqual([side for *_, lines in borders(html) for side, _, _, color in lines
                               if color == "#ff0000"], [0, 0, 1, 2, 2, 3])

    def test_border_spacing_separate_is_not_merged(self):
        cells = f'<td style="{SOLID}">a</td><td style="{SOLID}">b</td>'
        html = table(f"<tr>{cells}</tr><tr>{cells}</tr>", "separate", "border-spacing:0")
        self.assertEqual(sides(html), [[0, 1, 2, 3]] * 4)

    def test_pages_without_hidden_are_unchanged(self):
        cells = f'<td style="{SOLID}">a</td><td style="{SOLID}">b</td>'
        self.assertEqual(sides(table(f"<tr>{cells}</tr><tr>{cells}</tr>")), [[0, 1, 2, 3], [0, 1, 2], [1, 2, 3], [1, 2]])
        self.assertEqual(red(stacked("<col>" * 12, mode="separate")), FULL)


class SupportsTests(unittest.TestCase):
    def test_no_new_declarations(self):
        for decl in ("border-top:2px hidden red", "border-style:hidden", "display:table-row"):
            self.assertTrue(supports_matches(f"({decl})"), decl)
        for decl in ("border-top:2px bogus red", "display:bogus-cell"):
            self.assertFalse(supports_matches(f"({decl})"), decl)

    def test_supports_selects_the_column_rule(self):
        css = ("@supports (border-top:2px hidden red){col.x{border-top:2px hidden #0f0}} "
               "@supports (border-style:bogus){col.x{border-top:2px solid #00f}}")
        cells = "".join(f"<td>c{i}</td>" for i in range(12))
        html = (f"<style>{css}</style>"
                f'<table style="border-collapse:collapse;{RED}"><col class="x">' + "<col>" * 11
                + f"<tr>{cells}</tr></table>")
        self.assertEqual([r[4] for r in red(html)], [[1, 2, 3]])

    def test_container_style_query(self):
        css = ("div.o{container-type:inline-size;border-style:hidden} "
               "@container style(border-style:hidden){col.x{border-top:2px hidden #0f0}}")
        cells = "".join(f"<td>c{i}</td>" for i in range(12))
        html = (f'<style>{css}</style><div class="o"><table style="border-collapse:collapse;{RED}"><col class="x">'
                + "<col>" * 11 + f"<tr>{cells}</tr></table></div>")
        self.assertEqual([r[4] for r in red(html)], [[1, 2, 3]])


if __name__ == "__main__":
    unittest.main()
