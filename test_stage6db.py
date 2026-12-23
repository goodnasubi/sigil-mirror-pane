"""段6db　行内・絶対配置の内在幅と fit-content の cq 引数。"""

import unittest

from kagami import supports_matches
from test_stage6ck import outer, rows
from test_stage6cv import block


class IntrinsicTests(unittest.TestCase):
    contexts = ("display:inline-block;", "position:absolute;", "position:fixed;")
    prefixes = ("width:", "width:20px;min-width:", "width:280px;max-width:")

    def test_keywords_and_bounds(self):
        for ctx in self.contexts:
            for prefix in self.prefixes:
                for keyword, px in (("min-content", 96), ("max-content", 240), ("fit-content", 240)):
                    with self.subTest(ctx=ctx, prefix=prefix, keyword=keyword):
                        self.assertEqual(outer(block(ctx + prefix + keyword)), outer(block(ctx + f"width:{px}px")))
            self.assertEqual(outer(block(ctx + "min-width:max-content;max-width:min-content"))[2], 244)
            self.assertEqual(outer(block(ctx + "width:min-content", "a longest"))[2],
                             outer(block(ctx, "longest"))[2])
            self.assertEqual(outer(block(ctx + "width:fit-content"), width=160)[2], 160)

    def test_nested_inline_fit_content(self):
        for parent, expected in (("min-content", 104), ("fit-content(140px)", 144)):
            def parent_width(css):
                child = f'<span style="display:inline-block;border:2px solid;{css}">hello world foo</span>'
                return rows(block("width:" + parent, child))[0]["borders"][-1][2]

            auto = parent_width("width:auto")
            self.assertEqual(auto, expected)
            for css in ("width:fit-content", "min-width:fit-content", "width:280px;max-width:fit-content",
                        "width:fit-content(50%)", "width:fit-content(calc(50% + 10px))"):
                with self.subTest(parent=parent, css=css):
                    self.assertEqual(parent_width(css), auto)

    def test_limits_and_invalid_declarations(self):
        for ctx in self.contexts:
            for prefix in self.prefixes:
                for arg in ("140px", "calc(50% - 20px)"):
                    css = ctx + "box-sizing:border-box;padding:8px;margin-left:5px;"
                    rect = outer(block(css + prefix + f"fit-content({arg})"))
                    self.assertEqual(rect[2] - rect[0], 140)
                for arg in ("-1px", "calc(10% - 40px)", "10cqz"):
                    css = ctx + prefix + "120px;" + prefix + f"fit-content({arg});padding:3px"
                    self.assertEqual(outer(block(css))[2], 130)

    def test_positioned_insets(self):
        for ctx in self.contexts[1:]:
            css = ctx + "left:10px;right:10px;width:min-content"
            self.assertEqual(outer(block(css)), [10, 0, 110, 64])

    def test_container_units(self):
        container = '<div style="container-type:size;width:300px;height:220px">'
        for ctx in ("", *self.contexts):
            for prefix in self.prefixes:
                for unit in ("cqw", "cqi", "cqh", "cqb", "cqmin", "cqmax"):
                    wide = unit in ("cqw", "cqi", "cqmax")
                    css = ctx + prefix + f"fit-content(50{unit})"
                    with self.subTest(css=css):
                        rect = outer(container + block(css) + "</div>")
                        self.assertEqual(rect, outer(block(ctx + ("width:150px" if wide else "width:110px"))))
                        self.assertEqual(outer(block(css))[2], 164 if wide else 100)

    def test_supports(self):
        for key in ("width", "min-width", "max-width"):
            for arg in ("10cqw", "20cqh", "5cqi", "1cqb", "25cqmin", "50cqmax", "calc(50% - 2px)"):
                self.assertTrue(supports_matches(f"({key}:fit-content({arg}))"))
            for arg in ("-1cqw", "cqmin", "2cq", "5cqh 2px", "calc(1px + )"):
                self.assertFalse(supports_matches(f"({key}:fit-content({arg}))"))

    def test_excluded_boxes(self):
        # 段6dc: flex・grid アイテムの内在幅は対応した（test_stage6dc.py）。表の min-width / max-width の内在寸法は従来どおり auto と同じ。
        # 段6du: 表要素自体の width の内在寸法は対応した（期待値の差し替え。min-content は縮む。test_stage6du.py で固定）。
        for html in ('<table style="{}"><tr><td style="border:2px solid">hello world foo</td></tr></table>',):
            self.assertNotEqual(outer(html.format("width:min-content")), outer(html.format("")))
            # 段6dw: 表自身の max-width:fit-content(<長さ>) も対応した（期待値の差し替え。test_stage6dw.py で固定）。
            self.assertNotEqual(outer(html.format("max-width:fit-content(40cqw)")), outer(html.format("")))
