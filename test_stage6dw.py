"""段6dw　自動レイアウトの表自身の min-width / max-width: fit-content(<長さ>)。"""

import unittest

from kagami import supports_matches
from test_stage6du import rows, table


class BoundTests(unittest.TestCase):
    ARGS = (("10px", "min-content"), ("220px", "220px"), ("60%", "192px"), ("900px", "max-content"))

    def test_min_width_function(self):
        for arg, expected in self.ARGS:
            with self.subTest(arg=arg):
                # 下限: min(max-content, max(min-content, 引数)) まで広がる。段6dv の width:fit-content(<同じ長さ>) とも一致する。
                got = rows(table(f"width:20px;min-width:fit-content({arg})"))
                self.assertEqual(got, rows(table("width:" + expected)))
                self.assertEqual(got, rows(table(f"width:fit-content({arg})")))

    def test_max_width_function(self):
        for arg, expected in self.ARGS:
            with self.subTest(arg=arg):
                got = rows(table(f"width:400px;max-width:fit-content({arg})"))
                self.assertEqual(got, rows(table("width:" + expected)))
                self.assertEqual(got, rows(table(f"width:fit-content({arg})")))

    def test_conflict_and_combinations(self):
        # min-width が勝つ。引数なしキーワード・長さ・% の上下限と組み合わせても等価な長さ指定と同じ。
        self.assertEqual(rows(table("width:20px;min-width:fit-content(220px);max-width:fit-content(100px)")),
                         rows(table("width:220px")))
        self.assertEqual(rows(table("width:20px;min-width:fit-content(220px);max-width:min-content")),
                         rows(table("width:220px")))
        self.assertEqual(rows(table("width:20px;min-width:max-content;max-width:fit-content(220px)")),
                         rows(table("width:max-content")))
        self.assertEqual(rows(table("width:400px;min-width:100px;max-width:fit-content(220px)")),
                         rows(table("width:220px")))
        self.assertEqual(rows(table("width:400px;min-width:fit-content(100px);max-width:220px")),
                         rows(table("width:220px")))

    def test_numeric_min_width_beats_the_keyword_upper_bound(self):
        # Codex P2: 数値の min-width は max-width の内在寸法（fit-content(<長さ>)・引数なしキーワード）より優先する。
        for template in (table("{}"), table("{};margin:0 auto")):
            with self.subTest(template=template):
                def render(style):
                    return rows(template.format(style))

                expected = render("width:400px;min-width:260px;max-width:220px")
                for upper in ("fit-content(220px)", "min-content"):
                    self.assertEqual(render(f"width:400px;min-width:260px;max-width:{upper}"), expected)
                self.assertEqual(render("width:400px;min-width:fit-content(260px);max-width:220px"), expected)

    def test_invalid_and_supports(self):
        for prop in ("min-width", "max-width"):
            self.assertTrue(supports_matches(f"({prop}: fit-content(100px))"))
            self.assertTrue(supports_matches(f"({prop}: fit-content(50%))"))
            for arg in ("auto", "1fr", "-1px", "", "10", "2px 3px"):
                with self.subTest(prop=prop, arg=arg):
                    style = f"{prop}:fit-content({arg})"
                    self.assertFalse(supports_matches(f"({style})"))
                    # その宣言だけを無視し、後続の規則を壊さない。
                    self.assertEqual(rows(table(f"width:220px;{style};{prop}:176px")),
                                     rows(table(f"width:220px;{prop}:176px")))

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

                self.assertEqual(render("width:20px;min-width:fit-content(220px)"), render("width:fit-content(220px)"))
                self.assertEqual(render("width:400px;max-width:fit-content(220px)"), render("width:fit-content(220px)"))

    def test_nested_table(self):
        expected = rows(table("width:fit-content(220px)", first=table()))
        for style in ("width:20px;min-width:fit-content(220px)", "width:400px;max-width:fit-content(220px)"):
            self.assertEqual(rows(table(style, first=table())), expected)


class UnchangedTests(unittest.TestCase):
    def test_fixed_cells_captions(self):
        style = "min-width:fit-content(220px)"
        self.assertEqual(rows(table("table-layout:fixed;" + style)), rows(table("table-layout:fixed")))
        for style in ("min-width:fit-content(220px)", "max-width:fit-content(100px)"):
            cell = table().replace("border:", style + ";border:")
            caption = table().replace("<tr>", f'<caption style="{style}">aa bb</caption><tr>')
            with self.subTest(style=style):
                if style == "max-width:fit-content(100px)":
                    # 段6dy: セルの上下限の fit-content(<長さ>) は対応した（期待値の差し替え。test_stage6dy.py で固定）。
                    self.assertNotEqual(rows(cell), rows(cell.replace(style, "")))
                else:
                    self.assertEqual(rows(cell), rows(cell.replace(style, "")))
                self.assertEqual(rows(caption), rows(caption.replace(style, "")))

    def test_other_widths(self):
        self.assertEqual(rows(table("width:fit-content(220px)")), rows(table("width:220px")))
        self.assertEqual(rows(table("max-width:min-content")), rows(table("width:min-content")))
        self.assertEqual(rows(table("width:20px;min-width:220px")), rows(table("width:220px")))
        self.assertEqual(rows(table("width:400px;max-width:220px")), rows(table("width:220px")))
        self.assertEqual(rows(table("width:auto")), rows(table()))


if __name__ == "__main__":
    unittest.main()
