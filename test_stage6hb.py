"""段6hb 絶対 rgb()/rgba() の calc()。"""

import unittest

from kagami import MAX_CALC_DEPTH, MAX_CALC_TOKENS, MAX_COLOR_MIX_DEPTH, css_color, layout


class AbsoluteRgbCalc(unittest.TestCase):
    def test_stage6hk_calc(self):
        # 段6hk: 旧無効例を、百分率換算・最外層の処理を手計算した式と比較。
        for expr, reference in (
            ("rgb(calc(100 + 50%) 0 0)", "rgb(227.5 0 0)"),
            ("rgb(calc(1e400) 0 0)", "rgb(255 0 0)"),
            ("rgb(calc(1 / 0) 0 0)", "rgb(255 0 0)"),
            ("rgb(calc(1e300 * 1e300) 0 0)", "rgb(255 0 0)"),
        ):
            with self.subTest(expr=expr):
                expected = css_color(reference, "#ff0000")
                self.assertIsNotNone(expected)
                self.assertEqual(css_color(expr, "#ff0000"), expected)

    def test_components(self):
        for color, expected in (
            ("RgBa(CaLc(255 / 2) 50% none / calc(1 / 2))", ("#808000", .5)),
            ("rgb(calc(2 * calc(30% - 5%)) calc(2.5) 0 / calc(25% * 2))", ("#800300", .5)),
            ("rgb(calc(300) calc(-1) calc(120%) / calc(2))", "#ff00ff"),
            ("rgb(0 0 0 / calc(-10%))", ("#000000", 0)),
            ("rgb(calc(255), 0, 0)", "#ff0000"),
            ("rgba(255, 0, 0, calc(0.5))", ("#ff0000", .5)),
            ("rgb(calc(100% / 2), 0%, 100%, calc(1 / 4))", ("#8000ff", .25)),
            ("rgba(calc(128 / 2), 0, 0, calc(120%))", "#400000"),
        ):
            with self.subTest(color=color):
                self.assertEqual(css_color(color), expected)

    def test_nested(self):
        # 先に 255,0,255 へ制限。黒との等分は 127.5,0,127.5。
        color = "rgb(calc(400) calc(-100) calc(150%))"
        mix = f"color-mix(in srgb, {color}, black)"
        self.assertEqual(css_color(mix), "#800080")
        self.assertEqual(css_color(f"color-mix(in srgb, {mix}, {color}, black)"), "#800080")
        self.assertEqual(css_color(f"rgb(from {color} calc(r - 100) calc(g + 100) calc(b / 3))"), "#9b6455")
        self.assertEqual(css_color("rgb(from rgb(calc(2.5) 0 0) calc(r * 10) g b)"), "#190000")
        self.assertEqual(css_color("color-mix(in srgb, rgb(calc(255) none 0), lime)"), "#80ff00")
        self.assertEqual(css_color("color-mix(in srgb, rgba(calc(300),0,0,calc(2)), blue)"), "#800080")

    def test_existing_color_paths(self):
        red = "rgb(calc(255) 0 0)"
        for space in ("srgb", "srgb-linear", "display-p3", "display-p3-linear", "a98-rgb",
                      "prophoto-rgb", "rec2020", "xyz", "xyz-d50", "xyz-d65",
                      "lab", "oklab", "lch", "oklch", "hsl", "hwb"):
            with self.subTest(space=space):
                self.assertEqual(css_color(f"color-mix(in {space}, {red}, #f00)"), "#ff0000")
        for method in ("shorter", "longer", "increasing", "decreasing"):
            prefix = f"color-mix(in hsl {method} hue, "
            self.assertEqual(css_color(prefix + red + ", blue)"), css_color(prefix + "red, blue)"))
        self.assertEqual(css_color(f"color-mix({red}, red)"), "#ff0000")
        self.assertEqual(css_color(f"color-mix(in srgb, {red}, currentcolor, lime)", "#0000ff"), "#555555")
        for func, channels in (("rgb", "r g b"), ("hsl", "h s l"), ("hwb", "h w b"),
                               ("lab", "l a b"), ("lch", "l c h"), ("oklab", "l a b"),
                               ("oklch", "l c h"), ("color", "srgb r g b")):
            with self.subTest(func=func):
                self.assertEqual(css_color(f"{func}(from {red} {channels})"), "#ff0000")
        self.assertIsNone(css_color("transparent"))
        self.assertIsNone(css_color("currentcolor"))

    def test_layout(self):
        html = ('<table style="border-collapse:separate;border-spacing:0"><tr>'
                '<td style="background-color:rgb(calc(255 / 2) 0 0)">A</td>'
                '<td style="background-color:rgb(255 calc(100% - 50%) 0 / calc(1 / 2))">B</td>'
                '<td style="background-color:rgb(calc(255), 0, 0);color:rgba(0, 0, 255, calc(50%));'
                'border:1px solid rgb(0 0 calc(255))">C</td></tr></table>')
        rows = layout(html.encode(), 320, 100)
        self.assertEqual([fill[-1] for fill in rows[0]["fills"]], ["#800000", "#ffc080", "#ff0000"])
        cell = next(row for row in rows if row["text"] == "C")
        self.assertEqual(cell["color"], "#8080ff")
        self.assertEqual([edge[-1] for edge in cell["borders"][0][-1]], ["#0000ff"] * 4)
        html = ('<table style="background-color:yellow"><col style="background-color:rgb(0 0 calc(255))">'
                '<tr><td style="background-color:rgb(calc(255) 0 0 / calc(40%));opacity:.5">A</td></tr></table>')
        # 実効アルファ .2 の赤を黄・青の各下地へ合成。
        self.assertEqual([f[-1] for f in layout(html.encode(), 320, 100)[0]["fills"]], ["#ffcc00", "#3300cc"])

    def test_limits(self):
        self.assertEqual((MAX_CALC_DEPTH, MAX_CALC_TOKENS, MAX_COLOR_MIX_DEPTH), (8, 64, 8))
        for n, expected in ((8, "#010000"), (9, None)):
            expr = "calc(" * n + "1" + ")" * n
            self.assertEqual(css_color(f"rgb(calc({expr}) 0 0)"), expected)
            nested = "rgb(from " * n + "rgb(calc(1) 0 0)" + " r g b)" * n
            self.assertEqual(css_color(nested), expected)
        for count, expected in ((32, "#200000"), (33, None)):
            expr = " + ".join(["1"] * count)
            self.assertEqual(css_color(f"rgb(calc({expr}) 0 0)"), expected)

    def test_invalid(self):
        for color in (
            "rgb(r g b)", "rgb(calc(r) 0 0)", "rgb(0 0 0 / calc(alpha))",
            "rgb(calc(1), 0%, 0%)", "rgba(calc(10%),0,0,1)", "rgb(calc(1),none,0)",
            "rgb(calc(1) 0)", "rgb(calc(1) 0 0 0)",
            "rgb(calc(1px) 0 0)", "rgb(calc(1deg) 0 0)",
            "rgb(calc(1 0 0)",
            "rgb(1 2 3 / calc(1) calc(2))", "hsl(calc(h) 100% 50%)", "hwb(0 0% 0% / calc(alpha))",
            "lab(calc(50deg) 0 0)", "color(srgb calc(r) 0 0)", "unsupported-color(red, blue)", "color(--x 1 0 0)",
        ):
            with self.subTest(color=color):
                self.assertIsNone(css_color(color))
        self.assertEqual(layout(b'<p style="color:red;color:rgb(calc(r) 0 0);background-color:blue">X</p>', 320, 100),
                         layout(b'<p style="color:red;background-color:blue">X</p>', 320, 100))


if __name__ == "__main__":
    unittest.main()
