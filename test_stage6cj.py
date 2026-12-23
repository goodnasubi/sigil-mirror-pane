"""段6cj　表残り補完15（キャプション内の暗黙の CSS 表・縦並びで跨ぐセルの内側の列罫線）。"""

import unittest

from kagami import supports_matches
from test_stage6ca import borders
from test_stage6ce import red
from test_stage6cf import RED
from test_stage6ch import HIDE, stacked, first_col

BLUE = "border-%s:4px solid #00f"
CAPTION = "border:3px solid #00f"
INNER_ROW = '<div style="display:table-row"><div style="display:table-cell;border:1px solid #000">a</div></div>'
INNER_TABLE = '<table><tr><td style="border:1px solid #000">a</td></tr></table>'
OUTER_ROW = '<div style="display:table-row"><div style="display:table-cell;border:1px solid #000">x</div></div>'


def by_colour(html, colour, **kw):
    return [(b[0], b[1], b[2], b[3], sorted(line[0] for line in b[4] if line[3] == colour))
            for b in borders(html, **kw) if any(line[3] == colour for line in b[4])]


def css_caption(inner, mode="collapse", caption=CAPTION):
    return (f'<div style="display:table;border-collapse:{mode}"><div style="display:table-caption;{caption}">{inner}</div>'
            f"{OUTER_ROW}</div>")


def html_caption(inner, mode="collapse", caption=CAPTION):
    return (f'<table style="border-collapse:{mode}"><caption style="{caption}">{inner}</caption>'
            '<tr><td style="border:1px solid #000">x</td></tr></table>')


ALL = [0, 1, 2, 3]


class CaptionTests(unittest.TestCase):
    def test_caption_and_inner_cell_borders_are_both_drawn_in_every_mode(self):
        for mode in ("collapse", "separate", ""):
            for make in (css_caption, html_caption):
                html = make(INNER_ROW, mode)
                self.assertIn((0, 0, 48 if make is css_caption else 320, 28, ALL), by_colour(html, "#0000ff"), (mode, make))
                self.assertIn((3, 3, 35, 25, ALL), by_colour(html, "#000000"), (mode, make))

    def test_same_as_an_explicit_table_in_the_caption(self):
        for mode in ("collapse", "separate", ""):
            self.assertEqual(by_colour(css_caption(INNER_ROW, mode), "#000000"),
                             by_colour(css_caption(INNER_TABLE, mode), "#000000"), mode)
            self.assertEqual(by_colour(css_caption(INNER_ROW, mode), "#0000ff"),
                             by_colour(css_caption(INNER_TABLE, mode), "#0000ff"), mode)

    def test_a_caption_without_borders_keeps_the_inner_cell_borders(self):
        self.assertIn((0, 0, 32, 22, ALL), by_colour(css_caption(INNER_ROW, caption=""), "#000000"))

    def test_an_outer_hidden_table_edge_does_not_leak_into_the_caption(self):
        html = css_caption(INNER_ROW).replace("border-collapse:collapse", "border-collapse:collapse;border-top:2px hidden #0f0")
        self.assertEqual(len(by_colour(html, "#000000")[0][4]), 4)


class SpanningCellTests(unittest.TestCase):
    @staticmethod
    def spanning(columns, extra=RED, mode="collapse"):
        cells = "".join(f"<td>c{i}</td>" for i in range(10))
        return (f'<table style="border-collapse:{mode};{extra}">{columns}'
                f'<tr><td colspan="3">s</td>{cells}</tr><tr><td>n</td></tr></table>')

    @staticmethod
    def column(index, style, count=12):
        return "".join(f'<col style="{style}">' if k == index else "<col>" for k in range(count))

    def test_a_strong_top_or_hidden_top_of_a_covered_column_removes_the_table_top(self):
        for index in (0, 1, 2):
            for style in (BLUE % "top", HIDE % "top"):
                self.assertEqual([r[4] for r in red(self.spanning(self.column(index, style)))], [[1, 2, 3]], (index, style))

    def test_a_strong_left_of_the_first_covered_column_removes_the_table_left_over_the_cell(self):
        got = red(self.spanning(self.column(0, BLUE % "left")))
        self.assertEqual(got, [(0, 0, 320, 244, [0, 1, 2]), (0, 0, 320, 2, [3]), (0, 22, 320, 222, [3]),
                               (0, 242, 320, 244, [3])])

    def test_a_strong_right_of_the_last_covered_column_removes_the_table_right_over_the_cell(self):
        got = red(self.spanning(self.column(2, BLUE % "right")))
        self.assertEqual(got, [(0, 0, 320, 244, [0, 2, 3]), (0, 0, 320, 2, [1]), (0, 22, 320, 244, [1])])

    def test_inner_boundaries_have_no_place_in_the_stacked_layout_and_keep_the_table_frame(self):
        # 跨ぐセルの内側の境界（最初の列の右・最後の列の左・内側の列の左右）は縦並びでは位置がないため、
        # 従来どおり何も描かず、表罫線も残す（未対応）。
        full = [(0, 0, 320, 244, [0, 1, 2, 3])]
        self.assertEqual(red(self.spanning(self.column(1, BLUE % "left"))), full)
        self.assertEqual(red(self.spanning(self.column(1, BLUE % "right"))), full)
        self.assertEqual(red(self.spanning(self.column(2, BLUE % "left"))), full)

    def test_separate_and_unspecified_keep_the_table_frame(self):
        for mode in ("separate", ""):
            self.assertEqual(red(self.spanning(self.column(0, BLUE % "left"), mode=mode)), [(0, 0, 320, 244, [0, 1, 2, 3])], mode)

    def test_a_stacked_table_without_spanning_cells_is_as_before(self):
        self.assertEqual(red(stacked(first_col(BLUE % "top"))), [(0, 0, 320, 484, [1, 2, 3])])


class UnchangedTests(unittest.TestCase):
    def test_an_implicit_table_in_a_cell_is_as_before(self):
        html = ('<div style="display:table;border-collapse:collapse"><div style="display:table-row">'
                '<div style="display:table-cell;border:3px solid #00f">'
                f"{INNER_ROW}</div></div></div>")
        self.assertEqual(len(by_colour(html, "#000000")[0][4]), 4)
        self.assertEqual(len(by_colour(html, "#0000ff")[0][4]), 4)

    def test_non_hidden_css_row_borders_win_since_6eg(self):
        html = ('<div style="display:table;border-collapse:collapse"><div style="display:table-row;border:3px solid #f00">'
                '<div style="display:table-cell;border:1px solid #000">a</div></div></div>')
        self.assertCountEqual([side for *_, sides in by_colour(html, "#ff0000") for side in sides], ALL)
        self.assertEqual(by_colour(html, "#000000"), [])

    def test_border_spacing_separate_is_not_merged(self):
        cell = '<td style="border:1px solid #000">a</td>'
        html = f'<table style="border-collapse:separate;border-spacing:0"><tr>{cell}{cell}</tr></table>'
        self.assertEqual([b[4] for b in by_colour(html, "#000000")], [ALL, ALL])


class SupportsTests(unittest.TestCase):
    def test_no_new_declarations(self):
        for decl in ("display:table-caption", "border-top:2px hidden red"):
            self.assertTrue(supports_matches(f"({decl})"), decl)
        for decl in ("display:bogus-caption", "border-left:4px bogus blue"):
            self.assertFalse(supports_matches(f"({decl})"), decl)

    def test_supports_selects_the_caption_rule(self):
        css = ("@supports (display:table-caption){.c{display:table-caption;border:3px solid #00f}} "
               "@supports (display:bogus){.c{border:1px solid #f00}}")
        html = (f'<style>{css}</style><div style="display:table;border-collapse:collapse"><div class="c">{INNER_ROW}</div>'
                f"{OUTER_ROW}</div>")
        self.assertEqual(by_colour(html, "#ff0000"), [])
        self.assertEqual(len(by_colour(html, "#000000")[0][4]), 4)

    def test_container_style_query(self):
        css = ("div.o{container-type:inline-size;border-style:hidden} "
               "@container style(border-style:hidden){.c{display:table-caption;border:3px solid #00f}}")
        html = (f'<style>{css}</style><div class="o"><div style="display:table;border-collapse:collapse">'
                f'<div class="c">{INNER_ROW}</div>{OUTER_ROW}</div></div>')
        self.assertEqual(len(by_colour(html, "#000000")[0][4]), 4)


if __name__ == "__main__":
    unittest.main()
