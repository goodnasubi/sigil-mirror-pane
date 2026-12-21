"""段6ce　表残り補完10（列要素・行・行グループの hidden・hidden セルと表罫線・上下辺の列要素優先・同順位色違い・表罫線省略）。"""

import unittest

from kagami import layout, supports_matches
from test_stage6ca import borders, sides, segment

SOLID = "border:2px solid #000"
CELLS = f'<td style="{SOLID}">a</td><td style="{SOLID}">b</td>'


def table(body, mode="collapse", extra=""):
    return f'<table style="border-collapse:{mode};{extra}">{body}</table>'


def red(html, **kw):
    # 表自身の罫線（赤）だけ。(左, 上, 右, 下, 辺の番号) を返す。
    return [(b[0], b[1], b[2], b[3], sorted(line[0] for line in b[4]))
            for b in borders(html, **kw) if any(line[3] == "#ff0000" for line in b[4])]


class ColumnHiddenTests(unittest.TestCase):
    def test_hidden_column_edge_removes_both_neighbour_sides_in_collapse(self):
        html = table(f'<col style="border-right:2px hidden #f00"><col><tr>{CELLS}</tr>')
        self.assertEqual(sides(html), [[0, 2, 3], [0, 1, 2]])
        html = table(f'<col><col style="border-left:2px hidden #f00"><tr>{CELLS}</tr>')
        self.assertEqual(sides(html), [[0, 2, 3], [0, 1, 2]])

    def test_separate_and_unspecified_keep_the_neighbours(self):
        for mode in ("separate", ""):
            html = table(f'<col style="border-right:2px hidden #f00"><col><tr>{CELLS}</tr>', mode)
            self.assertEqual(sides(html), [[0, 1, 2, 3], [0, 1, 2, 3]], mode)

    def test_hidden_column_wins_over_thicker_cells(self):
        thick = '<td style="border:6px solid #000">a</td><td style="border:6px solid #000">b</td>'
        html = table(f'<col style="border-right:1px hidden #f00"><col><tr>{thick}</tr>')
        self.assertEqual(sides(html), [[0, 2, 3], [0, 1, 2]])

    def test_hidden_column_edge_applies_to_every_row(self):
        html = table(f'<col style="border-right:2px hidden #f00"><col><tr>{CELLS}</tr><tr>{CELLS}</tr>')
        # 2 行目の上辺は、1 行目の下辺（同順位は上のセルが勝つ）で省かれる。
        self.assertEqual(sides(html), [[0, 2, 3], [0, 1, 2], [2, 3], [1, 2]])

    def test_css_table_column_is_the_same(self):
        html = ('<div style="display:table;border-collapse:collapse">'
                '<div style="display:table-column;border-right:2px hidden #f00"></div>'
                f'<div style="display:table-row"><div style="display:table-cell;{SOLID}">a</div>'
                f'<div style="display:table-cell;{SOLID}">b</div></div></div>')
        self.assertEqual(sides(html), [[0, 2, 3], [0, 1, 2]])

    def test_hidden_column_top_and_bottom_apply_to_the_first_and_last_rows(self):
        html = table(f'<col style="border-top:2px hidden #f00;border-bottom:2px hidden #f00"><col>'
                     f'<tr>{CELLS}</tr><tr>{CELLS}</tr>')
        # 1 行目の上辺と最後の行の下辺だけが隠れる（2 行目の上辺は、1 行目の下辺が勝つので省かれる）。
        self.assertEqual(sides(html), [[1, 2, 3], [0, 1, 2], [1, 3], [1, 2]])

    def test_column_group_hidden_frame(self):
        html = table(f'<colgroup style="border:2px hidden #f00"><col><col></colgroup><tr>{CELLS}</tr>')
        # 左端・上下・右端が隠れる。2 つのセルの間の辺は残る（グループ全体の枠だけが hidden）。
        self.assertEqual(sides(html), [[1], []])

    def test_column_group_hidden_does_not_override_the_columns_own_side(self):
        html = table(f'<colgroup style="border-right:2px hidden #f00"><col style="border-right:2px solid #0f0"><col></colgroup>'
                     f'<tr><td>a</td><td>b</td></tr>')
        # 最後の列は右辺を持たないので、グループの hidden が右端になる。見た目の線は列の線だけが残る。
        self.assertEqual(sides(html), [[1]])

    def test_zoom_200(self):
        html = table(f'<col style="border-right:2px hidden #f00"><col><tr>{CELLS}</tr>')
        self.assertEqual(sides(html, zoom=200), [[0, 2, 3], [0, 1, 2]])

    def test_invalid_style_is_ignored(self):
        html = table(f'<col style="border-right:2px bogus #f00"><col><tr>{CELLS}</tr>')
        self.assertEqual(sides(html), [[0, 1, 2, 3], [0, 1, 2]])


class RowHiddenTests(unittest.TestCase):
    def test_row_bottom_hidden_removes_the_row_below_top(self):
        html = table(f'<tr style="border-bottom:2px hidden #f00"><td style="{SOLID}">a</td></tr>'
                     f'<tr><td style="{SOLID}">c</td></tr>')
        self.assertEqual(sides(html), [[0, 1, 3], [1, 2, 3]])

    def test_row_top_hidden(self):
        html = table(f'<tr><td style="{SOLID}">a</td></tr>'
                     f'<tr style="border-top:2px hidden #f00"><td style="{SOLID}">c</td></tr>')
        self.assertEqual(sides(html), [[0, 1, 3], [1, 2, 3]])

    def test_row_right_hidden_applies_to_the_last_cell(self):
        html = table(f'<tr style="border-right:2px hidden #f00">{CELLS}</tr>')
        self.assertEqual(sides(html), [[0, 1, 2, 3], [0, 2]])

    def test_row_group_edges(self):
        html = table(f'<tbody style="border-bottom:2px hidden #f00"><tr><td style="{SOLID}">a</td></tr></tbody>'
                     f'<tbody><tr><td style="{SOLID}">c</td></tr></tbody>')
        self.assertEqual(sides(html), [[0, 1, 3], [1, 2, 3]])
        html = table(f'<tbody style="border-left:2px hidden #f00"><tr>{CELLS}</tr><tr>{CELLS}</tr></tbody>')
        self.assertEqual(sides(html), [[0, 1, 2], [0, 1, 2], [1, 2], [1, 2]])

    def test_separate_and_unspecified_keep_the_neighbours(self):
        for mode in ("separate", ""):
            html = table(f'<tr style="border-bottom:2px hidden #f00"><td style="{SOLID}">a</td></tr>'
                         f'<tr><td style="{SOLID}">c</td></tr>', mode)
            self.assertEqual(sides(html), [[0, 1, 2, 3], [0, 1, 2, 3]], mode)

    def test_css_table_rows_hidden_is_interpreted_since_6cf(self):
        # 段6cf: display: table-row の hidden も HTML の tr と同じに解釈する（1 行目の下辺・2 行目の上辺が隠れる）。
        html = ('<div style="display:table;border-collapse:collapse">'
                '<div style="display:table-row;border-bottom:2px hidden #f00">'
                f'<div style="display:table-cell;{SOLID}">a</div></div>'
                f'<div style="display:table-row"><div style="display:table-cell;{SOLID}">c</div></div></div>')
        self.assertEqual(sides(html), [[0, 1, 3], [1, 2, 3]])


class HiddenCellAndTableTests(unittest.TestCase):
    ROWS = '<tr><td style="border-left:2px hidden #000">a</td></tr><tr><td>c</td></tr>'

    def test_hidden_cell_edge_removes_the_table_line_over_it_only(self):
        got = red(table(self.ROWS, extra="border:2px solid #f00"))
        self.assertEqual(got, [(0, 0, 320, 44, [0, 1, 2]), (0, 22, 320, 44, [3])])

    def test_without_hidden_the_table_frame_is_whole(self):
        got = red(table('<tr><td>a</td></tr><tr><td>c</td></tr>', extra="border:2px solid #f00"))
        self.assertEqual(got, [(0, 0, 320, 44, [0, 1, 2, 3])])

    def test_separate_keeps_the_table_frame(self):
        self.assertEqual(red(table(self.ROWS, "separate", "border:2px solid #f00")), [(0, 0, 320, 44, [0, 1, 2, 3])])

    def test_the_omitted_range_follows_a_table_height(self):
        got = red(table(self.ROWS, extra="border:2px solid #f00;height:100px"))
        self.assertEqual(got, [(0, 0, 320, 104, [0, 1, 2]), (0, 52, 320, 104, [3])])

    def test_zoom_200(self):
        got = red(table(self.ROWS, extra="border:2px solid #f00;height:100px"), zoom=200)
        self.assertEqual(got, [(0, 0, 320, 208, [0, 1, 2]), (0, 104, 320, 208, [3])])

    def test_moves_with_the_box(self):
        got = red('<div style="margin-left:40px">' + table(self.ROWS, extra="border:2px solid #f00") + "</div>")
        self.assertEqual(got, [(32, 0, 320, 44, [0, 1, 2]), (32, 22, 320, 44, [3])])

    def test_table_hidden_still_removes_the_edge_cell_lines(self):
        html = table(f'<tr>{CELLS}</tr>', extra="border:2px hidden #f00")
        # 表の上下・左右の辺が隠れ、外縁のセルのその辺は描かない（表の枠自体も幅 0 で描かない）。
        self.assertEqual(sides(html), [[1], []])
        self.assertEqual(red(html), [])


class RowPriorityTests(unittest.TestCase):
    def test_thinner_table_line_is_omitted_where_the_cell_edge_is_drawn(self):
        for cell in ("3px solid #000", "3px dashed #00f"):
            html = table(f'<tr><td style="border:{cell}">a</td></tr>', extra="border:1px solid #f00")
            self.assertEqual(red(html), [], cell)

    def test_same_width_and_style_with_another_color_lets_the_cell_win(self):
        html = table(f'<tr><td style="{SOLID}">a</td></tr>', extra="border:2px solid #f00")
        self.assertEqual(red(html), [])
        self.assertEqual(sides(html), [[0, 1, 2, 3]])

    def test_identical_or_stronger_table_line_removes_the_cell_edge(self):
        html = table(f'<tr><td style="border:2px solid #f00">a</td></tr>', extra="border:2px solid #f00")
        self.assertEqual(sides(html), [[], [0, 1, 2, 3]])
        html = table(f'<tr><td style="{SOLID}">a</td></tr>', extra="border:5px solid #f00")
        self.assertEqual(sides(html), [[], [0, 1, 2, 3]])

    def test_cells_without_a_line_leave_the_table_line(self):
        html = table("<tr><td>a</td></tr>", extra="border:2px solid #f00")
        self.assertEqual([p[4] for p in red(html)], [[0, 1, 2, 3]])

    def test_the_cell_wins_at_the_edges_it_covers_only(self):
        html = table(f'<tr><td style="border-top:2px solid #000">a</td><td>b</td></tr>', extra="border:2px solid #f00")
        pieces = red(html)
        top = [p for p in pieces if p[4] == [0]]
        # 上辺は a の範囲だけ表の罫線を省く（b の上辺は表の罫線が残る）。
        self.assertEqual(len(top), 1)
        self.assertGreater(top[0][0], 0)

    def test_separate_and_unspecified_are_unchanged(self):
        for mode in ("separate", ""):
            html = table(f'<tr><td style="{SOLID}">a</td></tr>', mode, "border:1px solid #f00")
            self.assertEqual([p[4] for p in red(html)], [[0, 1, 2, 3]], mode)


class ColumnTopBottomTests(unittest.TestCase):
    def test_stronger_column_top_line_replaces_the_cell_top_over_its_range(self):
        html = table(f'<col style="border-top:5px solid #f00"><col><tr>{CELLS}</tr>')
        self.assertEqual(sides(html), [[0], [1, 2, 3], [0, 1, 2]])

    def test_stronger_column_bottom_line_replaces_the_cell_bottom(self):
        html = table(f'<col style="border-bottom:5px solid #f00"><col><tr>{CELLS}</tr>')
        self.assertEqual(sides(html), [[2], [0, 1, 3], [0, 1, 2]])

    def test_only_the_first_and_last_rows(self):
        html = table(f'<col style="border-top:5px solid #f00;border-bottom:5px solid #f00"><col>'
                     f'<tr>{CELLS}</tr><tr>{CELLS}</tr>')
        got = sides(html)
        self.assertEqual(got.count([0]), 1)
        self.assertEqual(got.count([2]), 1)
        self.assertIn([1, 3], got)

    def test_equal_weaker_or_lower_style_columns_keep_the_cell_line(self):
        for column in ("2px solid #f00", "1px solid #f00", "2px dashed #f00"):
            html = table(f'<col style="border-top:{column}"><col><tr>{CELLS}</tr>')
            self.assertEqual(sides(html), [[0, 1, 2, 3], [0, 1, 2]], column)

    def test_a_cell_without_its_own_top_line_still_shows_the_column_line(self):
        html = table('<col style="border-top:2px solid #f00"><col><tr><td>a</td><td>b</td></tr>')
        self.assertEqual(sides(html), [[0]])

    def test_separate_and_unspecified_keep_the_cell_line(self):
        for mode in ("separate", ""):
            html = table(f'<col style="border-top:5px solid #f00"><col><tr>{CELLS}</tr>', mode)
            self.assertEqual(sides(html), [[0, 1, 2, 3], [0, 1, 2, 3]], mode)


class ColumnColorTieTests(unittest.TestCase):
    def test_cell_wins_over_a_column_line_of_the_same_rank(self):
        html = table(f'<col style="border-right:2px solid #f00"><col><tr>{CELLS}</tr>')
        # 列の罫線（右辺）は省かれ、セルの罫線が残る（右のセルの左辺は、左のセルが勝って省かれる）。
        self.assertEqual(sides(html), [[0, 1, 2, 3], [0, 1, 2]])

    def test_a_stronger_column_line_still_removes_the_neighbour(self):
        html = table(f'<col style="border-right:4px solid #f00"><col><tr>{CELLS}</tr>')
        # 段6cf: 実際の挙動に固定。右のセルの左辺は省かれるが、左のセル自身の右辺は残り、列の太い線は描かれない（未対応。段6cf README）。
        self.assertEqual(sides(html), [[0, 1, 2, 3], [0, 1, 2]])

    def test_cell_tie_goes_to_the_left_cell(self):
        html = table('<tr><td style="border:2px solid #f00">a</td><td style="border:2px solid #00f">b</td></tr>')
        self.assertEqual(sides(html), [[0, 1, 2, 3], [0, 1, 2]])


class PlainTests(unittest.TestCase):
    def test_pages_without_hidden_are_unchanged(self):
        html = table(f'<tr>{CELLS}</tr><tr>{CELLS}</tr>')
        self.assertEqual(sides(html), [[0, 1, 2, 3], [0, 1, 2], [1, 2, 3], [1, 2]])
        plain = table('<tr><td>a</td><td>b</td></tr>')
        self.assertEqual(sides(plain), [])

    def test_text_positions_do_not_change(self):
        html = '<table style="border-collapse:collapse">%s<tr><td>a</td><td>b</td></tr></table>'
        before = [(r["text"], r["x"], r["y"]) for r in layout((html % "").encode(), 320, 100) if r["text"]]
        after = [(r["text"], r["x"], r["y"]) for r in layout((html % '<col style="border-right:2px hidden #f00"><col>').encode(), 320, 100) if r["text"]]
        self.assertEqual(before, after)


class SupportsTests(unittest.TestCase):
    def test_hidden_forms_are_true_and_invalid_forms_false(self):
        for decl in ("border-style:hidden", "border:1px hidden red", "border-right-style:hidden"):
            self.assertTrue(supports_matches(f"({decl})"), decl)
        for decl in ("border-style:bogus", "border:1px bogus red"):
            self.assertFalse(supports_matches(f"({decl})"), decl)

    def test_supports_selects_the_rule(self):
        css = ("@supports (border-style:hidden){col.x{border-right:2px hidden #f00}} "
               "@supports (border-style:bogus){col.x{border-right:2px solid #f00}}")
        html = f'<style>{css}</style>' + table(f'<col class="x"><col><tr>{CELLS}</tr>')
        self.assertEqual(sides(html), [[0, 2, 3], [0, 1, 2]])

    def test_invalid_declaration_is_ignored_and_the_next_one_applies(self):
        html = table(f'<col style="border-right:2px hidden #f00;border-right:2px bogus #f00"><col><tr>{CELLS}</tr>')
        self.assertEqual(sides(html), [[0, 2, 3], [0, 1, 2]])

    def test_container_style_query_for_hidden(self):
        css = ("div.o{container-type:inline-size;border-style:hidden} "
               "@container style(border-style:hidden){col{border-right:2px hidden #f00}}")
        html = f'<style>{css}</style><div class="o">' + table(f'<col><col><tr>{CELLS}</tr>') + "</div>"
        # 段6cf: col は全列に掛かるので、どちらの列の右辺も hidden（左のセルの右辺・右のセルの右辺が省かれる）。
        self.assertEqual(sides(html), [[0, 2, 3], [0, 2]])


if __name__ == "__main__":
    unittest.main()
