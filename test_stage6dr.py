"""段6dr　自動レイアウトの表セルの指定幅 width が列幅を決める。"""

import unittest

from kagami import supports_matches
from test_stage6ck import spots

LONG = "a" * 20   # 折り返せない 1 語（内容が指定幅より広い）


def table(first="", text="a", tag="td", extra=""):
    return (f'<table{extra}><tr><{tag} style="border:2px solid;{first}">{text}</{tag}>'
            f'<td>b</td></tr></table>')


def xs(html, **kw):
    return {text: x for text, x, _ in spots(html, **kw) if text != "│"}


class CellWidthTests(unittest.TestCase):
    def test_specified_width_makes_the_column(self):
        self.assertEqual(xs(table("width:200px")), {"a": 2, "b": 208})
        self.assertEqual(xs(table("width:100px"))["b"], 112)
        self.assertEqual(xs(table("width:200px", tag="th"))["b"], 208)

    def test_css_table_cell_width_makes_the_column(self):
        html = ('<div style="display:table"><div style="display:table-row">'
                '<div style="display:table-cell;border:2px solid;width:200px">a</div>'
                '<div style="display:table-cell">b</div></div></div>')
        self.assertEqual(xs(html), {"a": 2, "b": 208})

    def test_px_equivalence_of_ways_to_give_the_same_size(self):
        base = xs(table("width:200px"))
        # 段6ee: min-width / max-width は内容寸法として枠線 4px を加えるため、等価な長さは 196px。
        for css in ("min-width:196px", "width:12.5em", "width:calc(100px + 100px)",
                    "width:200px;min-width:10px", "width:300px;max-width:196px"):
            with self.subTest(css=css):
                self.assertEqual(xs(table(css)), base)
        self.assertEqual(xs(table("width:100px"))["b"], xs(table("min-width:100px"))["b"])

    def test_max_width_and_min_width_precedence(self):
        self.assertEqual(xs(table("width:200px;max-width:100px"))["b"], 112)
        self.assertEqual(xs(table("width:100px;min-width:200px;max-width:20px"))["b"], 224)   # 段6ee: 内容幅 200px + 枠線 4px
        self.assertEqual(xs(table("min-width:200px;max-width:20px"))["b"], 224)

    def test_wider_content_wins_and_column_never_shrinks_below_it(self):
        self.assertEqual(xs(table("width:50px", text=LONG))["b"], 304)
        self.assertEqual(xs(table("", text=LONG))["b"], 304)
        self.assertEqual(xs(table("width:10px", text="aaaa"))["b"], 96)
        self.assertEqual(xs(table("", text="aaaa"))["b"], 96)

    def test_largest_specified_width_among_rows_decides(self):
        html = ('<table><tr><td style="width:100px">a</td><td>b</td></tr>'
                '<tr><td style="width:200px">c</td><td>d</td></tr></table>')
        got = xs(html)
        self.assertEqual((got["b"], got["d"]), (208, 208))

    def test_width_attribute_counts_like_the_specified_width(self):
        self.assertEqual(xs('<table><tr><td width="200">a</td><td>b</td></tr></table>')["b"], 208)

    def test_shrink_to_fit_table_counts_the_specified_width(self):
        html = ('<div style="display:inline-table"><div style="display:table-row">'
                '<div style="display:table-cell;width:200px">a</div>'
                '<div style="display:table-cell">b</div></div></div> c')
        got = xs(html)
        self.assertEqual((got["b"], got[" c"]), (208, 224))

    def test_container_query_units_count_like_min_width(self):
        for css in ("width:50cqw", "min-width:50cqw"):
            with self.subTest(css=css):
                html = (f'<div style="container-type:inline-size;width:400px"><table><tr>'
                        f'<td style="{css}">a</td><td>b</td></tr></table></div>')
                self.assertEqual(xs(html)["b"], 176)

    def test_zoom_200(self):
        self.assertEqual(xs(table("width:200px"), width=640, zoom=200)["b"], 416)


class UnchangedTests(unittest.TestCase):
    def test_fixed_layout_and_col_widths_are_unchanged(self):
        html = '<table style="table-layout:fixed"><tr><td style="width:64px">a</td><td>b</td><td>c</td></tr></table>'
        got = xs(html)
        self.assertEqual([got[t] for t in "abc"], [0, 80, 208])
        rows = "<tr><td>a</td><td>b</td><td>c</td></tr><tr><td>aa</td><td>bb</td><td>cc</td></tr>"
        got = xs(f"<table><col width=\"100\"><col><col>{rows}</table>")
        self.assertEqual([got[t] for t in "abc"], [0, 112, 160])

    def test_percent_and_keyword_widths_are_not_counted(self):
        # 段6dt: 表の幅が確定していれば % は表の幅から換算される（期待値の差し替え。208 → 272）。表の幅 auto は従来どおり。
        self.assertEqual(xs(table("width:50%", extra=' style="width:300px"'))["b"], 272)
        self.assertEqual(xs(table("width:50%"))["b"], 48)
        self.assertEqual(xs(table("width:max-content"))["b"], 48)

    def test_colspan_and_caption_are_unchanged(self):
        html = ('<table><tr><td colspan="2" style="width:200px">a</td><td>b</td></tr>'
                '<tr><td>c</td><td>d</td><td>e</td></tr></table>')
        got = xs(html)
        # 段6ds: colspan セルの指定幅はまたがる列へ配分される（期待値の差し替え。(64, 32, 64) → (208, 112, 208)）。
        self.assertEqual((got["b"], got["d"], got["e"]), (208, 112, 208))
        got = xs('<table><caption>cap</caption><tr><td style="width:200px">a</td><td>b</td></tr></table>')
        self.assertEqual((got["cap"], got["b"]), (0, 208))

    def test_invalid_declaration_keeps_the_previous_one(self):
        self.assertEqual(xs(table("width:200px;width:bogus"))["b"], 208)
        self.assertEqual(xs(table("width:bogus;width:200px"))["b"], 208)
        self.assertEqual(xs(table("width:bogus"))["b"], 48)

    def test_supports_is_unchanged(self):
        self.assertTrue(supports_matches("(table-layout: auto)"))
        self.assertTrue(supports_matches("(width: 200px)"))


if __name__ == "__main__":
    unittest.main()
