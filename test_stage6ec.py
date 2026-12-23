"""段6ec　table-layout:fixed の表の先頭行のセルの内在寸法キーワード（min-width / max-width）を、等価な長さ指定と一致させる試験。

固定配置では、列幅は先頭行のセルの width と col 要素で決まる。長さの min-width / max-width は段6bx で先頭行のセルから列幅へ
反映していたが、min-width / max-width の内在寸法キーワードは無視していた（段6dx・6dy）。ここでは、キーワードも長さと同じく列幅と
中身の折り返しへ反映し、等価な長さ指定（キーワードの解決値）の対照例と一致することを確かめる。
width の内在寸法キーワード・2 行目以降の列幅・表自身の上下限は従来どおり。
"""

import unittest

from test_stage6du import rows

LONG = "aa bb cc dd ee ff gg hh ii jj kk ll mm nn"    # 最小内容幅 3 字、最大内容幅 41 字
SHORT = "iiii jjjj kk"
CELL = '<td style="border:2px solid;{w}">%s</td>' % LONG
OTHER = '<td style="border:2px solid">%s</td>' % SHORT
FIXED = '<table style="table-layout:fixed;width:300px"><tr>%s%s</tr></table>'

TEMPLATES = {
    "plain": FIXED % (CELL, OTHER),
    "th": FIXED % (CELL.replace("td", "th"), OTHER),
    "css-table": ('<div style="display:table;table-layout:fixed;width:300px"><div style="display:table-row">'
                  '<div style="display:table-cell;border:2px solid;{w}">%s</div>'
                  '<div style="display:table-cell;border:2px solid">%s</div></div></div>' % (LONG, SHORT)),
    "border-box": FIXED % (CELL.replace("{w}", "box-sizing:border-box;padding:6px;{w}"), OTHER),
    "padding": FIXED % (CELL.replace("{w}", "padding:6px;{w}"), OTHER),
    "nested": '<table><tr><td>' + FIXED % (CELL, OTHER) + '</td><td>q</td></tr></table>',
    "inline-table": ('<table style="table-layout:fixed;width:300px;display:inline-table"><tr>%s%s</tr></table>' % (CELL, OTHER)),
}
# 各雛形で、max-width:<キーワード> と同じ配置になる長さ（px）。着手時に実測（fit-content は固定配置の列幅）。
# 段6ee: 長さ指定は内容寸法として換算するため、等価な長さは列幅から余白・枠線を引いた値になる
# （plain 等は枠線 4px、padding は余白・枠線 16px、border-box は外寸のまま）。
RESOLVED = {
    "min-content": {"border-box": 64, "padding": 48, "default": 60},
    "fit-content": {"border-box": 144, "padding": 128, "default": 140},
}


def resolved(name, keyword):
    table = RESOLVED[keyword]
    return "%dpx" % table.get(name, table["default"])


def render(name, style):
    return rows(TEMPLATES[name].replace("{w}", style))


def fingerprint(result):
    return len(result), tuple(sorted({x for _, x, _ in result}))


class KeywordBoundsTests(unittest.TestCase):
    def test_keyword_minimum_matches_the_equivalent_length(self):
        # キーワードの下限（上限より大きい）が、等価な長さの min-width と一致する（min-width が勝つ）。
        for name in TEMPLATES:
            for keyword in ("min-content", "fit-content"):
                for upper in ("20px", "calc(10px + 10px)"):
                    with self.subTest(template=name, keyword=keyword, upper=upper):
                        self.assertEqual(render(name, "min-width:%s;max-width:%s" % (keyword, upper)),
                                         render(name, "min-width:%s;max-width:%s" % (resolved(name, keyword), upper)))

    def test_keyword_maximum_matches_the_equivalent_length(self):
        for name in TEMPLATES:
            for keyword in ("min-content", "fit-content"):
                with self.subTest(template=name, keyword=keyword):
                    self.assertEqual(render(name, "max-width:" + keyword), render(name, "max-width:" + resolved(name, keyword)))

    def test_keywords_change_the_layout(self):
        # 対照例の前提: キーワードを外すと配置が変わる（反映されている）。
        for name in TEMPLATES:
            with self.subTest(template=name):
                self.assertNotEqual(render(name, "max-width:min-content"), render(name, ""))

    def test_length_minimum_with_a_keyword_maximum(self):
        # 段6eaの向き（長さの min-width とキーワードの max-width）。
        for name in TEMPLATES:
            for keyword in ("min-content", "fit-content", "fit-content(40px)"):
                with self.subTest(template=name, keyword=keyword):
                    self.assertEqual(render(name, "min-width:160px;max-width:" + keyword),
                                     render(name, "min-width:160px;max-width:160px"))

    def test_fit_content_with_a_length(self):
        for name in TEMPLATES:
            with self.subTest(template=name):
                self.assertEqual(render(name, "min-width:fit-content(120px);max-width:60px"),
                                 render(name, "min-width:120px;max-width:60px"))
                if name != "border-box":
                    # fit-content(<長さ>) の引数も長さ指定も内容幅（段6dy・6ee）なので、余白・枠線のあるセルでも一致する。
                    # border-box では引数 60px が外寸で最小内容幅より小さいため、式どおり最小内容幅で止まり一致しない。
                    self.assertEqual(render(name, "max-width:fit-content(60px)"), render(name, "max-width:60px"))

    def test_max_content(self):
        self.assertEqual(fingerprint(render("plain", "min-width:max-content")), (13, (2, 688)))
        for upper in ("20px", "calc(10px + 10px)"):
            with self.subTest(upper=upper):
                self.assertEqual(render("plain", "min-width:max-content;max-width:" + upper), render("plain", "min-width:max-content"))
        self.assertEqual(render("plain", "max-width:max-content"), render("plain", ""))

    def test_declaration_order(self):
        for name in ("plain", "border-box", "padding"):
            with self.subTest(template=name):
                self.assertEqual(render(name, "max-width:20px;min-width:fit-content"),
                                 render(name, "min-width:%s;max-width:20px" % resolved(name, "fit-content")))

    def test_auto_width_fixed_table_is_the_automatic_layout(self):
        fixed = '<table style="table-layout:fixed"><tr>%s%s</tr></table>' % (CELL, OTHER)
        auto = '<table><tr>%s%s</tr></table>' % (CELL, OTHER)
        for style in ("min-width:fit-content", "max-width:fit-content", "min-width:min-content;max-width:20px"):
            with self.subTest(style=style):
                self.assertEqual(rows(fixed.replace("{w}", style)), rows(auto.replace("{w}", style)))


class UnchangedTests(unittest.TestCase):
    def test_width_keywords_are_ignored(self):
        # width の内在寸法キーワードは、固定配置では従来どおり auto と同じ。
        for style in ("width:min-content", "width:max-content", "width:fit-content", "width:fit-content(60px)"):
            with self.subTest(style=style):
                self.assertEqual(render("plain", style), render("plain", ""))

    def test_second_row_cells_do_not_set_the_column(self):
        # 2 行目以降のセルは、列幅を決めない（キーワードも長さと同じく中身の幅だけに効く）。
        def table(style):
            return ('<table style="table-layout:fixed;width:300px"><tr><td style="border:2px solid">%s</td><td>x</td></tr>'
                    '<tr><td style="border:2px solid;%s">%s</td><td>y</td></tr></table>' % (LONG, style, LONG))
        base = rows(table(""))
        for style in ("min-width:min-content;max-width:40px", "max-width:min-content", "min-width:fit-content"):
            with self.subTest(style=style):
                self.assertEqual({x for _, x, _ in rows(table(style))} - {2}, {x for _, x, _ in base} - {2})

    def test_automatic_layout_and_lengths(self):
        auto = '<table><tr>%s%s</tr></table>' % (CELL, OTHER)
        self.assertEqual(fingerprint(rows(auto.replace("{w}", "max-width:min-content"))), (15, (2, 82)))
        fixed = TEMPLATES["plain"]
        self.assertEqual(fingerprint(rows(fixed.replace("{w}", "max-width:40px"))), (22, (2, 66)))   # 段6ee: 内容幅 40px + 枠線 4px
        self.assertEqual(fingerprint(rows(fixed.replace("{w}", "min-width:96px;max-width:40px"))), (11, (2, 114)))


if __name__ == "__main__":
    unittest.main()
