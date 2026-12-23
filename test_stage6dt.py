"""段6dt　表幅が確定している自動レイアウトの表で、セルの width の % が列幅へ反映される（単一列・colspan）。"""

import unittest

from test_stage6ck import spots


def xs(html):
    return {text: x for text, x, _ in spots(html) if text != "│"}


def one(first="", extra="style='width:300px'", second="c"):
    return f'<table {extra}><tr><td style="border:2px solid;{first}">a</td><td>{second}</td></tr></table>'


def span(first="", extra="style='width:300px'"):
    return (f'<table {extra}><tr><td colspan="2" style="border:2px solid;{first}">a</td><td>e</td></tr>'
            f'<tr><td>c</td><td>d</td><td>f</td></tr></table>')


class SingleColumnTests(unittest.TestCase):
    def test_percent_follows_the_table_width(self):
        self.assertEqual(xs(one("width:50%")), {"a": 2, "c": 272})
        self.assertEqual(xs(one("width:150px")), {"a": 2, "c": 272})
        self.assertEqual(xs(one("width:25%")), xs(one("width:75px")))
        self.assertEqual(xs(one("width:25%"))["c"], 256)

    def test_equivalent_to_other_ways_to_give_the_width(self):
        for percent, length in (("width:50%", "width:150px"), ("min-width:50%", "width:150px"),
                                ("width:30%", "width:90px"), ("width:10%;min-width:120px", "width:120px"),
                                ("width:50%;max-width:60px", "width:60px;max-width:60px")):
            with self.subTest(percent=percent):
                self.assertEqual(xs(one(percent)), xs(one(length)))

    def test_wider_content_wins_and_the_largest_request_decides(self):
        self.assertEqual(xs(one("width:20%", second="cccccccccccc"))["cccccccccccc"], 96)
        rows = ("<table style='width:300px'><tr><td style='border:2px solid;width:20%'>a</td><td>c</td></tr>"
                "<tr><td style='border:2px solid;width:50%'>b</td><td>d</td></tr></table>")
        both = xs(rows)
        self.assertEqual((both["c"], both["d"]), (272, 272))

    def test_percent_table_width_and_nested_table(self):
        # 表の width:80%（256px）の 50% は 128px。
        self.assertEqual(xs(one("width:50%", "style='width:80%'")), xs(one("width:128px", "style='width:80%'")))
        nested = lambda w: ('<div style="width:200px"><table style="width:100%"><tr>'
                            f'<td style="width:{w};border:2px solid">a</td><td>c</td></tr></table></div>')
        self.assertEqual(xs(nested("50%")), xs(nested("100px")))


class ColspanTests(unittest.TestCase):
    def test_colspan_percent_matches_the_length(self):
        self.assertEqual(xs(span("width:50%")), xs(span("width:150px")))
        self.assertEqual(xs(span("width:75%")), xs(span("width:225px")))
        got = xs(span("width:50%"))
        self.assertEqual((got["c"], got["d"], got["e"]), (0, 144, 272))
        self.assertNotEqual(xs(span("width:50%")), xs(span("")))

    def test_colspan_limits(self):
        self.assertEqual(xs(span("width:50%;max-width:60px")), xs(span("width:60px;max-width:60px")))
        self.assertEqual(xs(span("width:20%;min-width:150px")), xs(span("width:150px")))


class UnchangedTests(unittest.TestCase):
    def test_auto_table_width_is_unchanged(self):
        # 表の幅が確定していない（auto・未指定）ときは基準が循環するため、% は数えない。
        self.assertEqual(xs(one("width:50%", "")), xs(one("", "")))
        self.assertEqual(xs(one("width:50%", "style='width:auto'")), xs(one("", "style='width:auto'")))
        self.assertEqual(xs(span("width:50%", "")), xs(span("", "")))

    def test_fixed_layout_col_and_keywords(self):
        self.assertEqual(xs(one("width:50%", "style='table-layout:fixed;width:300px'"))["c"], 144)
        keyword = xs(one("width:max-content"))
        self.assertEqual(keyword, xs(one("")))
        col = ('<table style="width:300px"><colgroup><col style="width:50%"><col></colgroup>'
               '<tr><td>a</td><td>c</td></tr></table>')
        self.assertEqual(xs(col), xs(col.replace("50%", "150px")))

    def test_length_widths_and_min_max_percent_are_unchanged(self):
        self.assertEqual(xs(one("width:150px"))["c"], 272)
        self.assertEqual(xs(one("min-width:50%"))["c"], 272)
        self.assertEqual(xs(one("max-width:50%"))["c"], 160)   # 段6ee: % も内容寸法として枠線を加える

    def test_caption_is_unchanged(self):
        html = '<table style="width:300px"><caption>cap</caption><tr><td style="width:50%">a</td><td>c</td></tr></table>'
        self.assertEqual(xs(html)["cap"], 0)

    def test_invalid_declaration_keeps_the_next_rule(self):
        self.assertEqual(xs(one("width:bogus;width:50%")), xs(one("width:50%")))
        self.assertEqual(xs(one("width:50%;width:bogus")), xs(one("width:50%")))


if __name__ == "__main__":
    unittest.main()
