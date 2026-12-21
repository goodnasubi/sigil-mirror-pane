"""段6ci　表残り補完14（縦並びでの強い列の罫線による表罫線の省略）。"""

import unittest

from kagami import supports_matches
from test_stage6ce import red
from test_stage6cf import RED
from test_stage6ch import FULL, HIDE, first_col, last_col, stacked

BLUE = "border-%s:4px solid #00f"
LEFT_CUT = [(0, 0, 320, 484, [0, 1, 2]), (0, 0, 320, 2, [3]), (0, 22, 320, 242, [3]), (0, 262, 320, 484, [3])]
RIGHT_CUT = [(0, 0, 320, 484, [0, 2, 3]), (0, 0, 320, 222, [1]), (0, 242, 320, 462, [1]), (0, 482, 320, 484, [1])]


class StrongColumnTests(unittest.TestCase):
    def test_top_of_the_first_cell_removes_the_table_top(self):
        self.assertEqual(red(stacked(first_col(BLUE % "top"))), [(0, 0, 320, 484, [1, 2, 3])])

    def test_bottom_of_the_last_cell_removes_the_table_bottom(self):
        self.assertEqual(red(stacked(last_col(BLUE % "bottom"))), [(0, 0, 320, 484, [0, 1, 3])])

    def test_left_removes_the_table_left_over_that_columns_cells_only(self):
        self.assertEqual(red(stacked(first_col(BLUE % "left"))), LEFT_CUT)

    def test_right_removes_the_table_right_over_that_columns_cells_only(self):
        self.assertEqual(red(stacked(last_col(BLUE % "right"))), RIGHT_CUT)

    def test_a_later_columns_top_is_not_a_table_edge(self):
        cols = "<col>" + f'<col style="{BLUE % "top"}">' + "<col>" * 10
        self.assertEqual(red(stacked(cols)), FULL)

    def test_a_non_last_cells_bottom_keeps_the_table_bottom(self):
        self.assertEqual(red(stacked(first_col(BLUE % "bottom"))), FULL)

    def test_a_dashed_table_line_loses_to_a_solid_column_of_the_same_width(self):
        html = stacked(first_col("border-left:2px solid #00f"), "border:2px dashed #f00")
        self.assertEqual(red(html), LEFT_CUT)

    def test_same_width_and_style_with_another_colour_wins_too(self):
        self.assertEqual(red(stacked(first_col("border-left:2px solid #00f"))), LEFT_CUT)

    def test_zoom_200(self):
        got = red(stacked(first_col(BLUE % "top")), zoom=200, width=640)
        self.assertEqual([r[4] for r in got], [[1, 2, 3]])


class KeptTests(unittest.TestCase):
    def test_a_weaker_column_keeps_the_table_line(self):
        self.assertEqual(red(stacked(first_col("border-left:1px solid #00f"))), FULL)

    def test_the_same_line_keeps_the_table_line(self):
        self.assertEqual(red(stacked(first_col("border-left:2px solid #f00"))), [
            (2, 2, 318, 22, [3]), (2, 242, 318, 262, [3]), (0, 0, 320, 484, [0, 1, 2, 3])])

    def test_a_cell_with_its_own_side_keeps_the_table_line(self):
        html = stacked(first_col(BLUE % "left"), cellst="border-left:1px solid #000")
        self.assertEqual(red(html), FULL)

    def test_separate_and_unspecified_keep_the_table_frame(self):
        for mode in ("separate", ""):
            self.assertEqual(red(stacked(first_col(BLUE % "left"), mode=mode)), FULL, mode)

    def test_a_hidden_table_side_stays_hidden(self):
        html = stacked(first_col(BLUE % "top"), "border:2px solid #f00;border-top:2px hidden #0f0")
        self.assertEqual([r[4] for r in red(html)], [[1, 2, 3]])

    def test_a_normal_table_is_as_before(self):
        html = ('<table style="border-collapse:collapse;%s"><col style="border-top:4px solid #00f"><col>'
                "<tr><td>a</td><td>b</td></tr></table>") % RED
        self.assertEqual([r[4] for r in red(html)], [[1, 2, 3], [0]])


class HiddenAndUnchangedTests(unittest.TestCase):
    def test_hidden_columns_still_work(self):
        self.assertEqual(red(stacked(first_col(HIDE % "top"))), [(0, 0, 320, 484, [1, 2, 3])])
        self.assertEqual(red(stacked(first_col(HIDE % "left"))), LEFT_CUT)

    def test_pages_without_column_lines_are_unchanged(self):
        self.assertEqual(red(stacked("<col>" * 12)), FULL)
        self.assertEqual(red(stacked("<col>" * 12, mode="separate")), FULL)

    def test_a_table_without_a_frame_is_unchanged(self):
        self.assertEqual(red(stacked(first_col(BLUE % "left"), "")), [])


class SupportsTests(unittest.TestCase):
    def test_no_new_declarations(self):
        for decl in ("border-left:4px solid blue", "border-top:2px hidden red"):
            self.assertTrue(supports_matches(f"({decl})"), decl)
        for decl in ("border-left:4px bogus blue", "border-collapse:bogus"):
            self.assertFalse(supports_matches(f"({decl})"), decl)

    def test_supports_selects_the_column_rule(self):
        css = ("@supports (border-left:4px solid blue){col.x{border-left:4px solid #00f}} "
               "@supports (border-style:bogus){col.x{border-left:1px solid #00f}}")
        cells = "".join(f"<td>c{i}</td>" for i in range(12))
        html = (f"<style>{css}</style>"
                f'<table style="border-collapse:collapse;{RED}"><col class="x">' + "<col>" * 11
                + f"<tr>{cells}</tr></table>")
        self.assertEqual([r[4] for r in red(html)][0], [0, 1, 2])

    def test_container_style_query(self):
        css = ("div.o{container-type:inline-size;border-style:hidden} "
               "@container style(border-style:hidden){col.x{border-top:4px solid #00f}}")
        cells = "".join(f"<td>c{i}</td>" for i in range(12))
        html = (f'<style>{css}</style><div class="o"><table style="border-collapse:collapse;{RED}"><col class="x">'
                + "<col>" * 11 + f"<tr>{cells}</tr></table></div>")
        self.assertEqual([r[4] for r in red(html)], [[1, 2, 3]])


if __name__ == "__main__":
    unittest.main()
