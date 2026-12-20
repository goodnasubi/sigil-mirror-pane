"""段6bx　表残り補完6（inline-table等の配分・キャプション高さ/min-height・min/max-width配分）。"""

import unittest

from kagami import layout, supports_matches


def spots(html, width=320, zoom=100):
    return [(r["text"], r["x"], r["y"] + r.get("dy", 0)) for r in layout(html.encode(), width, zoom) if r["text"]]


def at(got, text):
    return next((x, y) for t, x, y in got if t == text)


ROW = ('<div style="display:table-row"><div style="display:table-cell">a</div>'
       '<div style="display:table-cell">b</div></div>')
ROWS = ('<div style="display:table-row"><div style="display:table-cell">a</div></div>'
        '<div style="display:table-row"><div style="display:table-cell">b</div></div>')


class OwnWidthContextTests(unittest.TestCase):
    def test_inline_table_and_non_block_table_share_the_width(self):
        for html in (f'<div style="display:inline-table;table-layout:fixed;width:160px">{ROW}</div>',
                     f'<span style="display:table;table-layout:fixed;width:160px">{ROW}</span>',
                     f'<span style="display:inline-table;table-layout:fixed;width:160px">{ROW}</span>'):
            self.assertEqual(at(spots(html), "b")[0], 96, html)

    def test_float_absolute_flex_grid_children_share_the_width(self):
        cases = (
            f'<div style="display:table;table-layout:fixed;width:160px;float:left">{ROW}</div>',
            f'<div style="position:relative"><div style="display:table;table-layout:fixed;'
            f'width:160px;position:absolute">{ROW}</div></div>',
            f'<div style="display:flex"><div style="display:table;table-layout:fixed;width:160px">{ROW}</div></div>',
            f'<div style="display:grid"><div style="display:table;table-layout:fixed;width:160px">{ROW}</div></div>',
            '<table style="table-layout:fixed;width:160px;float:left"><tr><td>a</td><td>b</td></tr></table>',
            '<div style="display:flex"><table style="table-layout:fixed;width:160px">'
            '<tr><td>a</td><td>b</td></tr></table></div>',
            '<div style="display:grid"><table style="table-layout:fixed;width:160px">'
            '<tr><td>a</td><td>b</td></tr></table></div>',
        )
        for html in cases:
            self.assertEqual(at(spots(html), "b")[0], 96, html)

    def test_anonymous_table_does_not_use_the_wrapper_width(self):
        # display: table でない要素の中の行だけの匿名表には、外側の width を及ぼさない。
        got = spots(f'<div style="width:160px;table-layout:fixed">{ROW}</div>')
        self.assertEqual(at(got, "b")[0], 32)


class OwnHeightContextTests(unittest.TestCase):
    def test_inline_float_flex_grid_tables_share_the_height(self):
        cases = (
            f'<div style="display:inline-table;height:100px">{ROWS}</div>',
            f'<div style="display:table;height:100px;float:left">{ROWS}</div>',
            f'<div style="display:flex"><div style="display:table;height:100px">{ROWS}</div></div>',
            '<div style="display:grid"><table style="height:100px">'
            '<tr><td>a</td></tr><tr><td>b</td></tr></table></div>',
        )
        for html in cases:
            self.assertEqual(at(spots(html), "b")[1], 50, html)

    def test_caption_height_is_counted_top_and_bottom(self):
        top = spots('<table style="height:100px"><caption>cap</caption>'
                    '<tr><td>a</td></tr><tr><td>b</td></tr></table><p>x</p>')
        self.assertEqual([at(top, t)[1] for t in ("cap", "a", "b", "x")], [0, 20, 60, 100])
        bottom = spots('<table style="height:100px;caption-side:bottom"><caption>cap</caption>'
                       '<tr><td>a</td></tr><tr><td>b</td></tr></table><p>x</p>')
        self.assertEqual([at(bottom, t)[1] for t in ("a", "b", "cap", "x")], [0, 40, 80, 100])

    def test_min_height_and_priority_with_height_and_max_height(self):
        base = '<table style="%s"><tr><td>a</td></tr><tr><td>b</td></tr></table><p>x</p>'
        for style, want in (("min-height:100px", (50, 100)),
                            ("height:60px;min-height:100px", (50, 100)),
                            ("height:100px;max-height:60px", (30, 60)),
                            ("min-height:100px;max-height:60px", (50, 100))):
            got = spots(base % style)
            self.assertEqual((at(got, "b")[1], at(got, "x")[1]), want, style)

    def test_border_and_padding_use_the_content_height(self):
        # height は内容の高さ。border・padding は外側に付き、配分は内寸で行う。
        got = spots('<table style="height:100px;border:5px solid red;padding:10px">'
                    '<tr><td>a</td></tr><tr><td>b</td></tr></table><p>x</p>')
        self.assertEqual([at(got, t) for t in ("a", "b", "x")], [(15, 15), (15, 65), (0, 130)])

    def test_percent_height_needs_a_definite_parent(self):
        got = spots('<div style="height:200px"><table style="height:50%">'
                    '<tr><td>a</td></tr><tr><td>b</td></tr></table></div>')
        self.assertEqual(at(got, "b")[1], 50)
        got = spots('<table style="height:50%"><tr><td>a</td></tr><tr><td>b</td></tr></table>')
        self.assertEqual(at(got, "b")[1], 20)


class ColumnLimitTests(unittest.TestCase):
    def test_fixed_min_and_max_from_col_and_cell(self):
        cases = (
            '<table style="table-layout:fixed;width:160px"><col style="min-width:128px"><col>'
            '<tr><td>a</td><td>b</td></tr></table>',
            '<table style="table-layout:fixed;width:160px">'
            '<tr><td style="min-width:128px">a</td><td>b</td></tr></table>',
            '<table style="table-layout:fixed;width:160px"><colgroup style="min-width:128px"></colgroup><col>'
            '<tr><td>a</td><td>b</td></tr></table>',
        )
        for html in cases:
            self.assertEqual(at(spots(html), "b")[0], 144, html)
        for html in ('<table style="table-layout:fixed;width:160px"><col style="max-width:32px"><col>'
                     '<tr><td>a</td><td>b</td></tr></table>',
                     '<table style="table-layout:fixed;width:160px">'
                     '<tr><td style="max-width:32px">a</td><td>b</td></tr></table>'):
            self.assertEqual(at(spots(html), "b")[0], 48, html)

    def test_remainder_is_redistributed_to_unclamped_columns(self):
        got = spots('<table style="table-layout:fixed;width:240px">'
                    '<tr><td style="max-width:32px">a</td><td>b</td><td>c</td></tr></table>')
        self.assertEqual((at(got, "b")[0], at(got, "c")[0]), (48, 160))

    def test_auto_layout_and_no_table_width(self):
        got = spots('<table><col style="min-width:128px"><col><tr><td>a</td><td>b</td></tr></table>')
        self.assertEqual(at(got, "b")[0], 144)
        got = spots('<table><tr><td style="max-width:32px">aaaaaa</td><td>b</td></tr></table>')
        self.assertEqual(at(got, "b")[0], 48)
        got = spots('<table style="table-layout:fixed"><tr><td style="min-width:128px">a</td>'
                    '<td>b</td></tr></table>')
        self.assertEqual(at(got, "b")[0], 144)

    def test_min_wins_over_max_and_calc_and_zoom(self):
        html = ('<table style="table-layout:fixed;width:160px">'
                '<tr><td style="min-width:128px;max-width:32px">a</td><td>b</td></tr></table>')
        self.assertEqual(at(spots(html), "b")[0], 144)
        calc = html.replace("min-width:128px;max-width:32px", "min-width:calc(64px + 64px)")
        self.assertEqual(at(spots(calc), "b")[0], 144)
        self.assertEqual(at(spots(calc, width=640, zoom=200), "b")[0], 288)

    def test_fixed_uses_first_row_auto_uses_all_rows(self):
        fixed = spots('<table style="table-layout:fixed;width:160px"><tr><td>a</td><td>b</td></tr>'
                      '<tr><td style="min-width:128px">c</td><td>d</td></tr></table>')
        self.assertEqual(at(fixed, "b")[0], 96)
        auto = spots('<table><tr><td>a</td><td>b</td></tr>'
                     '<tr><td style="min-width:128px">c</td><td>d</td></tr></table>')
        self.assertEqual(at(auto, "b")[0], 144)

    def test_colspan_cell_limits_and_collapsed_column_are_ignored(self):
        got = spots('<table style="table-layout:fixed;width:160px">'
                    '<tr><td colspan="2" style="min-width:300px">a</td></tr>'
                    '<tr><td>b</td><td>c</td></tr></table>')
        self.assertEqual(at(got, "c")[0], 96)
        got = spots('<table style="table-layout:fixed;width:160px">'
                    '<col style="visibility:collapse;min-width:128px"><col><col>'
                    '<tr><td>a</td><td>b</td><td>c</td></tr></table>')
        self.assertEqual((at(got, "b")[0], at(got, "c")[0]), (0, 96))

    def test_zero_min_width_still_shrinks_to_fit(self):
        # min-width: 0 だけの指定は実効値がないので、従来の縮小で幅に収める（レビュー指摘 P2）。
        for html in ('<table><tr><td style="min-width:0">aaaaaaaaaa</td><td>bbbbbbbbbb</td></tr></table>',
                     '<table><col style="min-width:0"><col>'
                     '<tr><td>aaaaaaaaaa</td><td>bbbbbbbbbb</td></tr></table>'):
            got = spots(html, width=160)
            self.assertEqual(at(got, "bbbb")[0], 96, html)
            self.assertTrue(all(x < 160 for _, x, _ in got), html)


class RowspanValignTests(unittest.TestCase):
    HTML = ('<table><tr><td rowspan="2" style="vertical-align:%s">a</td><td>b</td></tr>'
            '<tr><td>c<br>c2<br>c3</td></tr></table>')

    def test_middle_and_bottom_span_the_rows(self):
        self.assertEqual(at(spots(self.HTML % "bottom"), "a")[1], 60)
        self.assertEqual(at(spots(self.HTML % "middle"), "a")[1], 30)
        self.assertEqual(at(spots(self.HTML % "top"), "a")[1], 0)

    def test_table_height_distribution_is_counted(self):
        got = spots('<table style="height:100px"><tr><td rowspan="2" style="vertical-align:bottom">a</td>'
                    '<td>b</td></tr><tr><td>c</td></tr></table><p>x</p>')
        self.assertEqual((at(got, "a")[1], at(got, "c")[1], at(got, "x")[1]), (80, 50, 100))


class SupportsTests(unittest.TestCase):
    def test_supported_and_unsupported_forms(self):
        for decl in ("min-width:128px", "max-width:32px", "min-height:100px", "height:50%",
                     "box-sizing:border-box"):  # 段6by で対応したため真に変わった
            self.assertTrue(supports_matches(f"({decl})"), decl)
        for decl in ("min-width:weird", "max-height:weird", "box-sizing:weird"):
            self.assertFalse(supports_matches(f"({decl})"), decl)

    def test_invalid_limits_are_ignored(self):
        got = spots('<table style="table-layout:fixed;width:160px">'
                    '<tr><td style="min-width:weird;max-width:weird">a</td><td>b</td></tr></table>')
        self.assertEqual(at(got, "b")[0], 96)

    def test_container_style_query_for_min_height(self):
        css = ("div.o{container-type:inline-size;min-height:100px} "
               "@container style(min-height:100px){table{height:100px}}")
        html = f'<style>{css}</style><div class="o"><table><tr><td>a</td></tr><tr><td>b</td></tr></table></div>'
        self.assertEqual(at(spots(html), "b")[1], 50)


class ExistingBehaviourTests(unittest.TestCase):
    def test_plain_tables_are_unchanged(self):
        got = [(t, x, y) for t, x, y in spots(
            "<table><tr><td>a</td><td>b</td></tr><tr><td>c</td><td>d</td></tr></table>") if t != "│"]
        self.assertEqual(got, [("a", 0, 0), ("b", 32, 0), ("c", 0, 20), ("d", 32, 20)])


if __name__ == "__main__":
    unittest.main()
