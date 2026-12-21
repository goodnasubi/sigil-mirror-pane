"""段6da　ブロックの fit-content() の計算・外寸・高さ。"""

import unittest

from kagami import layout, supports_matches
from test_stage6ck import outer
from test_stage6cv import block


class FitContentTests(unittest.TestCase):
    widths = ("width:", "width:20px;min-width:", "max-width:")

    def test_calc_width(self):
        for prefix in self.widths:
            for expr, px in (("50px + 50px", 100), ("50% - 1em - 1rem", 128),
                             ("2px + 3px", 96), ("100% + 1px", 240)):
                with self.subTest(prefix=prefix, expr=expr):
                    rect = outer(block(prefix + f"fit-content(calc({expr}))"))
                    self.assertEqual(rect, outer(block(prefix + f"fit-content({px}px)")))
                    self.assertEqual(rect[2], px + 4)

    def test_border_box(self):
        for prefix in self.widths:
            for arg in ("140px", "calc(50% - 20px)"):
                css = "box-sizing:border-box;padding:8px;margin-left:5px;" + prefix
                rect = outer(block(css + f"fit-content({arg})"))
                self.assertEqual(rect[2] - rect[0], 140)
        # 小さい上限でも最小内容幅と左右の padding・枠線が残る。
        self.assertEqual(outer(block("box-sizing:border-box;padding:8px;width:fit-content(2px)", "x"))[2], 36)

        html = block("box-sizing:border-box;padding:8px;width:fit-content(2px);height:40px", "<br>")
        self.assertEqual(layout(html.encode(), 320)[0]["borders"][0][:4], [0, 0, 20, 40])

    def test_height_and_bounds(self):
        for prefix in ("width:100px;aspect-ratio:2;height:", "height:4px;overflow:hidden;min-height:",
                       "height:100px;max-height:"):
            for arg in ("1px", "80px", "calc(3rem + 12px)"):
                with self.subTest(prefix=prefix, arg=arg):
                    self.assertEqual(outer(block(prefix + f"fit-content({arg})", "x"))[3], 24)

    def test_height_percentage(self):
        for arg in ("50%", "calc(50% - 1px)"):
            html = block(f"width:100px;aspect-ratio:2;height:fit-content({arg})", "x")
            self.assertEqual(outer(html)[3], 54)
            self.assertEqual(outer('<div style="height:200px">' + html + '</div>')[3], 24)

    def test_height_percentage_with_previous(self):
        for key, previous in (("height", 90), ("min-height", 90), ("max-height", 30)):
            with self.subTest(key=key):
                html = block(f"width:100px;aspect-ratio:2;{key}:{previous}px;"
                             f"{key}:fit-content(calc(50% - 10px))", "x")
                self.assertEqual(outer(html)[3], 54)
                # 包含高さが確定し、計算結果が負なら直前の指定が残る。
                self.assertEqual(outer('<div style="height:10px">' + html + '</div>')[3], previous + 4)

    def test_invalid_declaration(self):
        for expr in ("1px - 2px", "10% - 100px", "1px + "):
            html = block(f"width:127px;width:fit-content(calc({expr}));height:90px")
            self.assertEqual(outer(html), [0, 0, 131, 94])

    def test_supports(self):
        for axis in ("width", "height"):
            for prefix in ("", "min-", "max-"):
                for arg in ("10px", "calc(50% + 1rem)", "calc(2em + 5px)"):
                    self.assertTrue(supports_matches(f"({prefix}{axis}:fit-content({arg}))"))
                for arg in ("", "auto", "-1px", "calc(1px - 2px)", "calc(1px + )", "calc(2)"):
                    self.assertFalse(supports_matches(f"({prefix}{axis}:fit-content({arg}))"))


if __name__ == "__main__":
    unittest.main()
