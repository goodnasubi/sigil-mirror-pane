"""段6dv　自動レイアウトの表自身の上下限と width:fit-content(<長さ>)。"""

import unittest

from kagami import supports_matches
from test_stage6du import rows, table


class TableBoundsTests(unittest.TestCase):
    def test_bounds_and_conflict(self):
        for keyword in ("min-content", "max-content", "fit-content"):
            with self.subTest(keyword=keyword):
                expected = rows(table("width:" + keyword))
                self.assertEqual(rows(table("width:20px;min-width:" + keyword)), expected)
                self.assertEqual(rows(table("width:400px;max-width:" + keyword)), expected)
        self.assertEqual(rows(table("width:20px;min-width:max-content;max-width:min-content")),
                         rows(table("width:max-content")))

    def test_available_width(self):
        for available, expected in ((160, 176), (220, 220), (400, 272)):
            def render(style):
                return rows(f'<div style="width:{available}px">{table(style)}</div>')

            with self.subTest(available=available):
                self.assertEqual(render("width:20px;min-width:fit-content"), render(f"width:{expected}px"))
                self.assertEqual(render("width:400px;max-width:fit-content"), render(f"width:{expected}px"))

    def test_function_and_supports(self):
        for arg, expected in (("10px", "min-content"), ("220px", "220px"),
                              ("60%", "192px"), ("900px", "max-content")):
            with self.subTest(arg=arg):
                style = f"width:fit-content({arg})"
                self.assertTrue(supports_matches(f"({style})"))
                self.assertEqual(rows(table(style)), rows(table("width:" + expected)))
        for arg in ("auto", "1fr", "-1px", "", "10", "2px 3px"):
            with self.subTest(arg=arg):
                style = f"width:fit-content({arg})"
                self.assertFalse(supports_matches(f"({style})"))
                self.assertEqual(rows(table(f"width:220px;{style};max-width:176px")),
                                 rows(table("width:176px")))

    def test_structures(self):
        for template in (
            table("{};margin:0 auto"),
            table("{};display:inline-table"),
            ('<div style="display:table;{}"><div style="display:table-row">'
             '<div style="display:table-cell;border:2px solid">aaaa bbbb</div>'
             '<div style="display:table-cell;border:2px solid">dd ee</div></div></div>'),
            table("{}").replace("<tr>", '<col style="width:80px"><tr>'),
            table("{}").replace("border:", "width:100px;border:", 1),
            table("{}").replace("<tr>", '<tr><td colspan="2">aa bb cc</td></tr><tr>'),
        ):
            with self.subTest(template=template):
                def render(style):
                    return rows(template.format(style))

                self.assertEqual(render("width:20px;min-width:min-content"), render("width:min-content"))
                self.assertEqual(render("width:fit-content(220px)"), render("width:220px"))

    def test_nested_table(self):
        # 内側の表を含めた最小内容幅は 220px を超える。
        expected = rows(table("width:min-content", first=table()))
        for style in ("width:20px;min-width:min-content", "width:fit-content(220px)"):
            self.assertEqual(rows(table(style, first=table())), expected)

    def test_unchanged(self):
        for style in ("width:fit-content(220px)", "max-width:min-content", "min-width:max-content"):
            with self.subTest(style=style):
                self.assertEqual(rows(table("table-layout:fixed;" + style)), rows(table("table-layout:fixed")))
                cell = table().replace("border:", style + ";border:")
                caption = table().replace("<tr>", f'<caption style="{style}">aa bb</caption><tr>')
                if style == "max-width:min-content":
                    # 段6dy: セルの上下限の内在寸法キーワードは対応した（期待値の差し替え。test_stage6dy.py で固定）。
                    self.assertNotEqual(rows(cell), rows(cell.replace(style, "")))
                else:
                    self.assertEqual(rows(cell), rows(cell.replace(style, "")))
                self.assertEqual(rows(caption), rows(caption.replace(style, "")))
        self.assertEqual(rows(table("width:100%;max-width:68.75%")), rows(table("width:220px")))
        self.assertEqual(rows(table("width:20px;min-width:220px")), rows(table("width:220px")))
        # 段6dw: 表の上下限の fit-content(<長さ>) は対応した（期待値の差し替え。test_stage6dw.py で固定）。
        self.assertEqual(rows(table("width:400px;max-width:fit-content(220px)")), rows(table("width:220px")))
