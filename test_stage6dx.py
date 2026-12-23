"""段6dx　自動レイアウトの表のセルの width: min-content / max-content / fit-content / fit-content(<長さ>)。"""

import unittest

from kagami import supports_matches
from test_stage6du import rows

TEXT = "aaaa bbbb"       # 最小内容幅 5 字（80px。最長語と区切りの空白）、最大内容幅 9 字（144px）。枠線 2px ずつで外寸は +4px。
MIN, MAX = "80px", "148px"

CELL = '<td style="border:2px solid;{w}">%s</td>' % TEXT
OTHER = '<td style="border:2px solid">dd ee</td>'
TEMPLATES = {
    "plain": '<table><tr>%s%s</tr></table>' % (CELL, OTHER),
    "table300": '<table style="width:300px"><tr>%s%s</tr></table>' % (CELL, OTHER),
    "table150": '<table style="width:150px"><tr>%s%s</tr></table>' % (CELL, OTHER),
    "margin-auto": '<table style="margin:0 auto"><tr>%s%s</tr></table>' % (CELL, OTHER),
    "inline-table": '<table style="display:inline-table"><tr>%s%s</tr></table>' % (CELL, OTHER),
    "th": '<table><tr>%s%s</tr></table>' % (CELL.replace("td", "th"), OTHER),
    "css-table": ('<div style="display:table"><div style="display:table-row">'
                  '<div style="display:table-cell;border:2px solid;{w}">%s</div>'
                  '<div style="display:table-cell;border:2px solid">dd ee</div></div></div>' % TEXT),
    "col": '<table><col style="width:100px"><tr>%s%s</tr></table>' % (CELL, OTHER),
    "other-width": '<table><tr>%s%s</tr></table>' % (CELL, OTHER.replace("border", "width:120px;border")),
    "min-max": '<table><tr>%s%s</tr></table>' % (CELL.replace("{w}", "{w};min-width:40px;max-width:200px"), OTHER),
    "second-row": ('<table><tr>%s%s</tr><tr><td style="border:2px solid">x</td>'
                   '<td style="border:2px solid">yy zz yy</td></tr></table>' % (CELL, OTHER)),
    "nested": '<table><tr><td>' + '<table><tr>%s%s</tr></table>' % (CELL, OTHER) + '</td><td>q</td></tr></table>',
}


def render(template, style):
    return rows(TEMPLATES[template].replace("{w}", style))


class KeywordTests(unittest.TestCase):
    def test_keywords_equal_the_equivalent_lengths(self):
        for name in TEMPLATES:
            with self.subTest(template=name):
                self.assertEqual(render(name, "width:min-content"), render(name, "width:" + MIN))
                self.assertEqual(render(name, "width:max-content"), render(name, "width:" + MAX))
                # fit-content(<長さ>) は min(max-content, max(min-content, 引数))。引数は内容幅（外寸は枠線の分だけ広い）。
                for arg, width in (("100px", "104px"), ("20px", MIN), ("900px", MAX)):
                    self.assertEqual(render(name, f"width:fit-content({arg})"), render(name, "width:" + width))

    def test_fit_content_without_argument(self):
        for name in ("plain", "table300", "margin-auto", "th", "css-table", "nested"):
            with self.subTest(template=name):
                self.assertEqual(render(name, "width:fit-content"), render(name, "width:" + MAX))

    def test_the_keywords_change_the_layout(self):
        self.assertNotEqual(render("plain", "width:min-content"), render("plain", ""))
        self.assertNotEqual(render("plain", "width:fit-content(100px)"), render("plain", ""))
        self.assertEqual(render("plain", "width:max-content"), render("plain", ""))
        self.assertEqual(render("plain", "width:min-content")[0][0], "aaaa ")

    def test_colspan(self):
        html = ('<table><tr><td colspan="2" style="border:2px solid;{w}">aaaa bbbb</td></tr>'
                '<tr><td style="border:2px solid">x</td><td style="border:2px solid">yy</td></tr></table>')

        def render_span(style):
            return rows(html.replace("{w}", style))

        self.assertEqual(render_span("width:min-content"), render_span("width:" + MIN))
        self.assertEqual(render_span("width:max-content"), render_span("width:" + MAX))
        self.assertEqual(render_span("width:fit-content(100px)"), render_span("width:104px"))


class BoxSizingTests(unittest.TestCase):
    def test_border_box_cell_matches_the_block(self):
        # Codex P2: box-sizing:border-box のセルでも、fit-content(<長さ>) の引数は padding・border を含む外幅（ブロックと同じ）。
        style = "box-sizing:border-box;padding:10px;border:2px solid"
        text = "aaaa bbbb cccc"
        cell = '<table><tr><td style="%s;{w}">%s</td><td>dd</td></tr></table>' % (style, text)
        block = '<div style="%s;{w}">%s</div>' % (style, text)

        for width in ("fit-content(120px)", "min-content", "max-content"):
            with self.subTest(width=width):
                # セルの文章の折り返しは、同じ指定のブロックと一致する（先頭の文字列の並び）。
                cell_lines = [t for t, x, y in rows(cell.replace("{w}", "width:" + width)) if t.strip() and t != "dd"]
                block_lines = [t for t, x, y in rows(block.replace("{w}", "width:" + width))]
                self.assertEqual(cell_lines, block_lines)


class InvalidAndSupportsTests(unittest.TestCase):
    def test_invalid_arguments_are_ignored(self):
        for arg in ("auto", "1fr", "-1px", "", "10", "2px 3px"):
            style = f"width:fit-content({arg})"
            with self.subTest(arg=arg):
                self.assertFalse(supports_matches(f"({style})"))
                self.assertEqual(render("plain", f"width:104px;{style}"), render("plain", "width:104px"))
        for arg in ("100px", "50%"):
            self.assertTrue(supports_matches(f"(width:fit-content({arg}))"))


class UnchangedTests(unittest.TestCase):
    def test_fixed_layout_ignores_the_keywords(self):
        fixed = TEMPLATES["plain"].replace("<table>", '<table style="table-layout:fixed;width:300px">')
        base = rows(fixed.replace("{w}", ""))
        for style in ("width:min-content", "width:max-content", "width:fit-content", "width:fit-content(100px)"):
            with self.subTest(style=style):
                self.assertEqual(rows(fixed.replace("{w}", style)), base)

    def test_other_widths_and_bounds(self):
        # 長さの width、width:auto・無指定は従来どおり。セルの min-width / max-width の内在寸法キーワードは段6dy で対応した
        # （期待値の差し替え。test_stage6dy.py で固定）。広げるだけで効かない min-width は無指定と同じ。
        self.assertEqual(render("plain", "width:auto"), render("plain", ""))
        for style in ("min-width:max-content", "min-width:fit-content(20px)"):
            with self.subTest(style=style):
                self.assertEqual(render("plain", style), render("plain", ""))
        self.assertNotEqual(render("plain", "max-width:min-content"), render("plain", ""))

    def test_table_itself_and_caption(self):
        html = '<table style="{t}"><caption style="{c}">aaaa bbbb cccc</caption><tr>%s%s</tr></table>' % (CELL.replace("{w}", ""), OTHER)

        def render_caption(table="", caption=""):
            return rows(html.replace("{t}", table).replace("{c}", caption))

        # caption の width の内在寸法キーワードは従来どおり（無指定と同じ）。表自身のキーワードは段6du〜6dw のまま。
        for caption in ("width:min-content", "width:fit-content(20px)"):
            self.assertEqual(render_caption(caption=caption), render_caption())
        self.assertEqual(render_caption("width:min-content"), render_caption("width:176px"))


if __name__ == "__main__":
    unittest.main()
