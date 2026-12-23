"""段6dy　自動レイアウトの表のセルの min-width / max-width: min-content / max-content / fit-content / fit-content(<長さ>)。"""

import unittest

from kagami import supports_matches
from test_stage6dx import TEMPLATES, render
from test_stage6du import rows

# 内容 `aaaa bbbb` のセルの、最小内容幅・最大内容幅に等価な長さ（列幅の字数に丸めた外寸）。
PAIRS = (("min-content", "88px"), ("max-content", "160px"), ("fit-content(100px)", "100px"),
         ("fit-content(30px)", "88px"), ("fit-content(900px)", "160px"))


class BoundTests(unittest.TestCase):
    def test_max_width_equals_the_equivalent_length(self):
        for name in TEMPLATES:
            for keyword, length in PAIRS:
                with self.subTest(template=name, keyword=keyword):
                    self.assertEqual(render(name, "max-width:" + keyword), render(name, "max-width:" + length))

    def test_min_width_equals_the_equivalent_length(self):
        for name in TEMPLATES:
            for keyword, length in PAIRS:
                with self.subTest(template=name, keyword=keyword):
                    self.assertEqual(render(name, "width:20px;min-width:" + keyword),
                                     render(name, "width:20px;min-width:" + length))

    def test_the_keywords_change_the_layout(self):
        self.assertNotEqual(render("plain", "max-width:min-content"), render("plain", ""))
        self.assertEqual(render("plain", "max-width:min-content")[0][0], "aaaa ")
        self.assertNotEqual(render("plain", "width:20px;min-width:max-content"), render("plain", "width:20px"))
        self.assertEqual(render("plain", "max-width:max-content"), render("plain", ""))

    def test_fit_content_without_argument(self):
        for name in ("plain", "table300", "margin-auto", "th", "css-table", "nested"):
            with self.subTest(template=name):
                self.assertEqual(render(name, "max-width:fit-content"), render(name, "max-width:160px"))
                self.assertEqual(render(name, "width:20px;min-width:fit-content"), render(name, "width:20px;min-width:160px"))

    def test_min_width_wins_over_max_width(self):
        for name in ("plain", "table300"):
            with self.subTest(template=name):
                self.assertEqual(render(name, "min-width:max-content;max-width:min-content"),
                                 render(name, "min-width:160px;max-width:88px"))
                self.assertEqual(render(name, "min-width:max-content;max-width:fit-content(100px)"),
                                 render(name, "min-width:160px;max-width:100px"))

    def test_with_width_and_length_bounds(self):
        # width（長さ・キーワード）と、長さの上下限との組み合わせ。
        for width in ("width:300px", "width:max-content", "width:min-content"):
            with self.subTest(width=width):
                self.assertEqual(render("plain", f"{width};max-width:min-content"),
                                 render("plain", f"{width};max-width:88px"))
                self.assertEqual(render("plain", f"{width};min-width:50px;max-width:fit-content(100px)"),
                                 render("plain", f"{width};min-width:50px;max-width:100px"))

    def test_colspan(self):
        html = ('<table><tr><td colspan="2" style="border:2px solid;{w}">aaaa bbbb</td></tr>'
                '<tr><td style="border:2px solid">x</td><td style="border:2px solid">yy</td></tr></table>')

        def render_span(style):
            return rows(html.replace("{w}", style))

        for keyword, length in PAIRS:
            with self.subTest(keyword=keyword):
                self.assertEqual(render_span("max-width:" + keyword), render_span("max-width:" + length))
                self.assertEqual(render_span("width:20px;min-width:" + keyword), render_span("width:20px;min-width:" + length))


class InvalidAndSupportsTests(unittest.TestCase):
    def test_invalid_arguments_are_ignored(self):
        for prop in ("min-width", "max-width"):
            self.assertTrue(supports_matches(f"({prop}:fit-content(100px))"))
            for arg in ("auto", "1fr", "-1px", "", "10", "2px 3px"):
                style = f"{prop}:fit-content({arg})"
                with self.subTest(style=style):
                    self.assertFalse(supports_matches(f"({style})"))
                    self.assertEqual(render("plain", f"{prop}:100px;{style}"), render("plain", f"{prop}:100px"))


class UnchangedTests(unittest.TestCase):
    def test_fixed_layout_ignores_the_keywords(self):
        fixed = TEMPLATES["plain"].replace("<table>", '<table style="table-layout:fixed;width:300px">')
        base = rows(fixed.replace("{w}", ""))
        # 段6ec: 期待値の差し替え。固定配置でもセルの min-width / max-width のキーワードは反映される（test_stage6ec）。
        # fit-content の下限は固定配置の列幅と一致するので配置は変わらず、他のキーワードは列幅を動かす。
        self.assertEqual(rows(fixed.replace("{w}", "min-width:fit-content")), base)
        for style in ("min-width:max-content", "max-width:min-content", "max-width:fit-content(100px)"):
            with self.subTest(style=style):
                self.assertNotEqual(rows(fixed.replace("{w}", style)), base)

    def test_width_keywords_and_lengths_are_unchanged(self):
        # セルの width（段6dx）は従来どおり。長さの min-width は段6ee で内容寸法として枠線を加える。
        self.assertEqual(render("plain", "width:min-content"), render("plain", "width:80px"))
        self.assertEqual(render("plain", "max-width:80px")[0][0], "aaaa")
        self.assertEqual(render("plain", "min-width:200px")[1][1], 226)
        self.assertEqual(render("plain", "max-width:none;min-width:auto"), render("plain", ""))

    def test_table_itself_and_caption(self):
        html = '<table style="{t}"><caption style="{c}">aaaa bbbb cccc</caption><tr>%s%s</tr></table>' % (
            TEMPLATES["plain"].split("<tr>")[1].split("</tr>")[0].replace("{w}", ""), "")

        def render_caption(table="", caption=""):
            return rows(html.replace("{t}", table).replace("{c}", caption))

        for caption in ("max-width:min-content", "min-width:max-content"):
            self.assertEqual(render_caption(caption=caption), render_caption())
        self.assertEqual(render_caption("max-width:min-content"), render_caption("width:min-content"))


class BoxSizingTests(unittest.TestCase):
    def test_cell_matches_the_block_with_padding_and_border(self):
        # Codex P2: content-box の fit-content(<長さ>) の引数（内容幅）は、列の外寸（測定値）へ左右の padding・border を加えて比べる。
        # box-sizing:border-box では引数が外幅。どちらも、1 つだけのセルは同じ指定のブロックと折り返しが一致する。
        text = "aaaa bbbb cccc"
        for sizing in ("", ";box-sizing:border-box"):
            style = "padding:30px;border:2px solid" + sizing
            cell = '<table><tr><td style="%s;{w}">%s</td></tr></table>' % (style, text)
            block = '<div style="%s;{w}">%s</div>' % (style, text)
            for width in ("max-width:fit-content(160px)", "max-width:fit-content(100px)", "max-width:min-content",
                          "max-width:max-content", "width:20px;min-width:fit-content(160px)",
                          "width:20px;min-width:fit-content(300px)", "width:20px;min-width:max-content"):
                with self.subTest(sizing=sizing, width=width):
                    cell_lines = [t for t, x, y in rows(cell.replace("{w}", width))]
                    block_lines = [t for t, x, y in rows(block.replace("{w}", width))]
                    self.assertEqual(cell_lines, block_lines)


if __name__ == "__main__":
    unittest.main()
