"""段6cg　表残り補完12（入れ子表の左右罫線・列の太い罫線による置き換え・縦並びで跨ぐセルの列 hidden・色違い）。"""

import unittest

from kagami import supports_matches
from test_stage6ca import borders, sides, spots
from test_stage6ce import SOLID, CELLS, table, red
from test_stage6cf import RED, TR, css_table

INNER = f'<table style="border-collapse:collapse;border:2px solid #f00"><tr><td>x</td></tr></table>'


def nested(inner=INNER, mode="collapse", outer=""):
    return f'<table style="border-collapse:{mode};{outer}"><tr><td>{inner}</td></tr></table>'


class NestedTableTests(unittest.TestCase):
    def test_the_inner_table_keeps_its_left_and_right_borders(self):
        for mode in ("collapse", "separate", ""):
            got = [b for b in borders(nested(mode=mode)) if any(line[3] == "#ff0000" for line in b[4])]
            self.assertEqual([sorted(line[0] for line in b[4]) for b in got], [[0, 1, 2, 3]], mode)

    def test_the_inner_table_is_drawn_like_the_same_table_on_its_own(self):
        alone = INNER
        self.assertEqual(sides(nested()), sides(alone))
        cells = f'<tr><td style="{SOLID}">a</td></tr>'
        inner = f'<table style="border-collapse:collapse;border:2px solid #f00">{cells}</table>'
        self.assertEqual(sides(nested(inner)), sides(inner))
        self.assertEqual(red(nested(inner)), red(inner))

    def test_an_outer_row_group_hidden_does_not_leak_into_the_inner_table(self):
        outer = lambda style: (f'<table style="border-collapse:collapse"><tbody style="{style}"><tr><td>{INNER}</td></tr>'
                               '</tbody></table>')
        self.assertEqual(sides(outer("border-bottom:2px hidden #f00")), sides(outer("")))
        self.assertEqual(red(outer("border-style:hidden")), red(outer("")))

    def test_an_outer_cell_hidden_does_not_remove_the_inner_frame(self):
        html = (f'<table style="border-collapse:collapse"><tr><td style="border:2px hidden #00f">{INNER}</td></tr></table>')
        self.assertEqual(red(html), red(nested()))

    def test_css_table_cell_holds_a_nested_table(self):
        html = ('<div style="display:table;border-collapse:collapse"><div style="display:table-row">'
                f'<div style="display:table-cell">{INNER}</div></div></div>')
        self.assertEqual([sorted(line[0] for line in b[4]) for b in borders(html) if any(l[3] == "#ff0000" for l in b[4])],
                         [[0, 1, 2, 3]])

    def test_zoom_200(self):
        got = [b for b in borders(nested(), zoom=200) if any(line[3] == "#ff0000" for line in b[4])]
        self.assertEqual([sorted(line[0] for line in b[4]) for b in got], [[0, 1, 2, 3]])

    def test_text_positions_of_plain_nested_tables_are_unchanged(self):
        inner = '<table style="border-collapse:collapse"><tr><td>xyz</td></tr></table>'
        self.assertEqual(spots(f"<table><tr><td>{inner}</td><td>b</td></tr></table>"),
                         [("xyz", 0, 0), ("b", 64, 0), ("│", 48, 0)])

    def test_padding_of_the_inner_table_is_also_counted(self):
        inner = '<table style="border:2px solid #f00;padding:8px"><tr><td>x</td></tr></table>'
        got = [b for b in borders(nested(inner)) if any(line[3] == "#ff0000" for line in b[4])]
        self.assertEqual([sorted(line[0] for line in b[4]) for b in got], [[0, 1, 2, 3]])


class ColumnReplacesCellTests(unittest.TestCase):
    def test_a_thicker_column_right_replaces_both_neighbours(self):
        html = table(f'<col style="border-right:4px solid #00f"><col><tr>{CELLS}</tr>')
        self.assertEqual(sides(html), [[1], [0, 2, 3], [0, 1, 2]])
        lines = [line for b in borders(html) for line in b[4] if line[3] == "#0000ff"]
        self.assertEqual([(line[0], line[1]) for line in lines], [(1, 4)])

    def test_a_thicker_column_left_of_the_right_column(self):
        html = table(f'<col><col style="border-left:4px solid #00f"><tr>{CELLS}</tr>')
        self.assertEqual(sides(html), [[3], [0, 2, 3], [0, 1, 2]])

    def test_the_last_column_replaces_the_cell_right_edge_and_the_table_line(self):
        html = table(f'<col><col style="border-right:4px solid #00f"><tr>{CELLS}</tr>')
        self.assertEqual(sides(html), [[1], [0, 1, 2, 3], [0, 2]])
        html = table('<col><col style="border-right:4px solid #00f"><tr><td>a</td><td>b</td></tr>', "collapse", RED)
        self.assertEqual([r[4] for r in red(html)], [[0, 2, 3]])

    def test_equal_or_weaker_columns_leave_the_cell_edges(self):
        for line in ("2px solid #00f", "1px solid #00f"):
            html = table(f'<col style="border-right:{line}"><col><tr>{CELLS}</tr>')
            self.assertEqual(sides(html), [[0, 1, 2, 3], [0, 1, 2]], line)

    def test_a_better_line_style_wins_at_the_same_width(self):
        cells = '<td style="border:2px dashed #000">a</td><td style="border:2px dashed #000">b</td>'
        html = table(f'<col style="border-right:2px solid #00f"><col><tr>{cells}</tr>')
        self.assertEqual(sides(html), [[1], [0, 2, 3], [0, 1, 2]])

    def test_a_thicker_cell_edge_still_wins(self):
        cells = '<td style="border:6px solid #000">a</td><td style="border:2px solid #000">b</td>'
        html = table(f'<col style="border-right:4px solid #00f"><col><tr>{cells}</tr>')
        self.assertEqual(sides(html), [[0, 1, 2, 3], [0, 1, 2]])

    def test_every_row_is_replaced(self):
        html = table(f'<col style="border-right:4px solid #00f"><col><tr>{CELLS}</tr><tr>{CELLS}</tr>')
        self.assertEqual(sides(html), [[1], [1], [0, 2, 3], [0, 1, 2], [2, 3], [1, 2]])

    def test_separate_and_unspecified_keep_everything(self):
        for mode in ("separate", ""):
            html = table(f'<col style="border-right:4px solid #00f"><col><tr>{CELLS}</tr>', mode)
            self.assertEqual(sides(html), [[0, 1, 2, 3], [0, 1, 2, 3]], mode)

    def test_colour_only_difference_keeps_the_cell(self):
        html = table(f'<col style="border-right:2px solid #00f"><col><tr>{CELLS}</tr>')
        self.assertEqual(sides(html), [[0, 1, 2, 3], [0, 1, 2]])

    def test_zoom_200(self):
        html = table(f'<col style="border-right:4px solid #00f"><col><tr>{CELLS}</tr>')
        self.assertEqual(sides(html, zoom=200), [[1], [0, 2, 3], [0, 1, 2]])


def stacked(col, first=2, rows="", mode="collapse"):
    cells = "".join(f'<td style="{SOLID}">c{i}</td>' for i in range(12 - first))
    return (f'<table style="border-collapse:{mode}">{col}<tr><td colspan="{first}" style="{SOLID}">s</td>{cells}</tr>'
            f'<tr><td style="{SOLID}">n</td></tr></table>')


COLS = lambda *specs: "".join(f'<col style="{s}">' if s else "<col>" for s in specs) + "<col>" * (12 - len(specs))


class StackedSpanningTests(unittest.TestCase):
    def test_the_left_edge_of_the_first_column_closes_the_spanning_cell_and_the_cell_below(self):
        got = sides(stacked(COLS("border-left:2px hidden #f00")))
        self.assertEqual(got[0], [0, 1, 2])
        self.assertEqual(got[1], [0, 1, 2, 3])
        self.assertEqual(got[-1], [0, 1, 2])

    def test_the_right_edge_of_the_last_covered_column(self):
        got = sides(stacked(COLS("", "border-right:2px hidden #f00")))
        self.assertEqual(got[0], [0, 2, 3])
        self.assertEqual(got[1], [0, 1, 2])
        self.assertEqual(got[-1], [0, 1, 2, 3])

    def test_a_boundary_inside_the_span_does_not_close_the_spanning_cell(self):
        got = sides(stacked(COLS("", "border-left:2px hidden #f00")))
        self.assertEqual(got[0], [0, 1, 2, 3])
        self.assertEqual(got[-1], [0, 2, 3])

    def test_top_and_bottom(self):
        got = sides(stacked(COLS("border-top:2px hidden #f00;border-bottom:2px hidden #f00")))
        self.assertEqual(got[0], [1, 2, 3])
        self.assertEqual(got[-1], [0, 1, 3])
        got = sides(stacked(COLS("", "border-top:2px hidden #f00")))
        self.assertEqual(got[0], [1, 2, 3])
        self.assertEqual(got[-1], [0, 1, 2, 3])

    def test_separate_and_unspecified_are_unchanged(self):
        for mode in ("separate", ""):
            self.assertEqual(sides(stacked(COLS("border-left:2px hidden #f00"), mode=mode))[0], [0, 1, 2, 3], mode)

    def test_single_column_cells_are_as_in_6cf(self):
        got = sides(stacked(COLS("border-right:2px hidden #f00")))
        self.assertEqual(got[1], [0, 1, 2, 3])


class SpanningCellColumnTests(unittest.TestCase):
    # 複数の列を跨ぐセルについて、列の太い左右罫線で置き換えるのは外側の境界（左端の列の左・右端の列の右）だけ。
    def html(self, cols):
        return table(cols + f'<tr><td colspan="2" style="{SOLID}">s</td></tr><tr>{CELLS}</tr>')

    @staticmethod
    def blue(html):
        return [(b[0], b[2], sorted(line[0] for line in b[4] if line[3] == "#0000ff"))
                for b in borders(html) if any(line[3] == "#0000ff" for line in b[4])]

    def test_an_inner_right_border_is_not_drawn_inside_the_spanning_cell(self):
        html = self.html('<col style="border-right:4px solid #00f"><col>')
        # 青い線は 2 行目の左のセル（x = 0..32）だけ。跨ぐセル（x = 0..80）の内側には描かない。
        self.assertEqual(self.blue(html), [(0, 32, [1])])
        self.assertEqual(sides(html), [[1], [0, 1, 2, 3], [2, 3], [1, 2]])

    def test_an_inner_left_border_is_not_drawn_inside_the_spanning_cell(self):
        html = self.html('<col><col style="border-left:4px solid #00f">')
        self.assertEqual(self.blue(html), [(48, 80, [3])])
        self.assertEqual(sides(html), [[3], [0, 1, 2, 3], [2, 3], [1, 2]])

    def test_the_outer_boundaries_still_replace_the_spanning_cell_edges(self):
        html = self.html('<col style="border-left:4px solid #00f"><col>')
        self.assertEqual(self.blue(html), [(0, 32, [3]), (0, 32, [3])])
        self.assertEqual(sides(html)[2], [0, 1, 2])
        html = self.html('<col><col style="border-right:4px solid #00f">')
        self.assertEqual(self.blue(html), [(48, 80, [1]), (48, 80, [1])])
        self.assertEqual(sides(html)[2], [0, 2, 3])

    def test_separate_and_unspecified_keep_everything(self):
        for mode in ("separate", ""):
            html = table('<col style="border-right:4px solid #00f"><col>'
                         f'<tr><td colspan="2" style="{SOLID}">s</td></tr><tr>{CELLS}</tr>', mode)
            self.assertEqual(self.blue(html), [])
            self.assertEqual(sides(html), [[0, 1, 2, 3]] * 3, mode)


class ColourTieTests(unittest.TestCase):
    def test_column_group_edge_is_beaten_by_the_column(self):
        html = table('<colgroup style="border-right:2px solid #00f"><col><col style="border-right:2px solid #f00"></colgroup>' + TR)
        colours = [line[3] for b in borders(html) for line in b[4] if line[0] == 1 and line[3] in ("#ff0000", "#0000ff")]
        self.assertEqual(colours, ["#ff0000"])

    def test_cell_beats_the_column_on_a_tie_of_width(self):
        cells = '<td style="border:2px solid #f00">a</td><td style="border:2px solid #f00">b</td>'
        html = table(f'<col style="border-right:2px solid #00f"><col><tr>{cells}</tr>')
        colours = {line[3] for b in borders(html) for line in b[4]}
        self.assertEqual(colours, {"#ff0000"})

    def test_column_beats_the_table_and_the_cell_beats_both(self):
        html = table('<col style="border-top:2px solid #00f"><col><tr><td>a</td><td>b</td></tr>', "collapse", RED)
        self.assertEqual(red(html), [(0, 0, 320, 24, [1, 2, 3]), (18, 0, 320, 24, [0])])


class UnchangedAndUnsupportedTests(unittest.TestCase):
    def test_pages_without_these_specs_are_unchanged(self):
        html = table(f"<tr>{CELLS}</tr><tr>{CELLS}</tr>")
        self.assertEqual(sides(html), [[0, 1, 2, 3], [0, 1, 2], [1, 2, 3], [1, 2]])
        self.assertEqual(red(table("<tr><td>a</td></tr>", "collapse", RED)), [(0, 0, 320, 24, [0, 1, 2, 3])])

    def test_non_hidden_css_row_borders_win_since_6eg(self):
        html = css_table("border:3px solid #f00")
        self.assertCountEqual([side for *_, lines in borders(html) for side, _, _, color in lines
                               if color == "#ff0000"], [0, 0, 1, 2, 2, 3])

    def test_border_spacing_separate_is_not_merged(self):
        html = table(f"<tr>{CELLS}</tr><tr>{CELLS}</tr>", "separate", "border-spacing:0")
        self.assertEqual(sides(html), [[0, 1, 2, 3]] * 4)


class SupportsTests(unittest.TestCase):
    def test_no_new_declarations_and_invalid_values_are_false(self):
        for decl in ("border-right:4px solid red", "border-style:hidden", "display:table-column"):
            self.assertTrue(supports_matches(f"({decl})"), decl)
        for decl in ("border-right:4px bogus red", "border-style:bogus"):
            self.assertFalse(supports_matches(f"({decl})"), decl)

    def test_supports_selects_the_column_rule(self):
        css = ("@supports (border-right:4px solid red){col.x{border-right:4px solid #00f}} "
               "@supports (border-style:bogus){col.x{border-right:4px solid #0f0}}")
        html = f"<style>{css}</style>" + table(f'<col class="x"><col><tr>{CELLS}</tr>')
        self.assertEqual(sides(html), [[1], [0, 2, 3], [0, 1, 2]])

    def test_container_style_query(self):
        css = ("div.o{container-type:inline-size;border-style:hidden} "
               "@container style(border-style:hidden){col.x{border-right:4px solid #00f}}")
        html = f'<style>{css}</style><div class="o">' + table(f'<col class="x"><col><tr>{CELLS}</tr>') + "</div>"
        self.assertEqual(sides(html), [[1], [0, 2, 3], [0, 1, 2]])


if __name__ == "__main__":
    unittest.main()
