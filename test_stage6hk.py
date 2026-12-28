"""段6hk　色の calc() の成分基準と最外層の非有限値処理。"""

import unittest

from kagami import _parse_color_to_srgb, css_color, layout


class ColorCalcTests(unittest.TestCase):
    def test_minimal_table(self):
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:rgb(calc(50% + 10) 0 0)">A</td>'
            '<td style="background-color:oklch(calc(0.5 + 10%) 0.1 180)">B</td>'
            '<td style="color:rgb(from red calc(r + 10%) g b);'
            'border:1px solid rgb(calc(infinity) 0 0 / calc(NaN))">C</td></tr></table>'
        )
        runs = layout(html.encode(), 400, 100)
        cells = {r["text"]: r for r in runs if r.get("text")}
        self.assertEqual(cells["A"]["background"], "#8a0000")
        # OKLab (.6, -.1, 0) → sRGB (.13654, .57822, .51141)
        self.assertEqual(cells["B"]["background"], "#239382")
        self.assertEqual(cells["C"]["color"], "#ff0000")
        lines = [line[3] for r in runs for b in r.get("borders", ()) for line in b[4]]
        self.assertEqual(lines, ["#ffffff"] * 4)

    def test_component_bases(self):
        # 変換や8ビット量子化の前に、各出力空間で手計算値と比較する。
        # 内部順は HSL が L,S,H、HWB が W,B,H。
        for space, expr, expected in (
            ("srgb", "RGB(calc(50% + 10) calc(51 - 10%) calc(10% + 51))", (137.5/255, .1, .3)),
            ("hsl", "hsl(120 calc(10 + 20%) calc(60% - 20))", (40, 30, 120)),
            ("hwb", "hwb(120 calc(10 + 20%) calc(60% - 20))", (.3, .4, 120)),
            ("lab", "lab(calc(10 + 40%) calc(20% - 5) calc(5 - 20%))", (50, 20, -20)),
            ("lch", "lch(calc(60 - 10%) calc(5 + 10%) 40)", (50, 20, 40)),
            ("oklab", "oklab(calc(.4 + 10%) calc(50% - .1) calc(.1 - 50%))", (.5, .1, -.1)),
            ("oklch", "oklch(calc(.4 + 10%) calc(.02 + 20%) 40)", (.5, .1, 40)),
            ("srgb", "CoLoR(SrGb calc(.1 + 20%) calc(30% - .1) calc(.4 - 30%))", (.3, .2, .1)),
            ("srgb", "rgb(from red calc(r + 10%) calc(20% - g) b)", (1.1, .2, 0)),
            ("lab", "lab(from lab(50 10 0) calc(l - 10%) calc(a + 20%) b)", (40, 35, 0)),
            ("oklch", "oklch(from oklch(.5 .1 40) calc(l + 10%) calc(c - 10%) h)", (.6, .06, 40)),
        ):
            with self.subTest(expr=expr):
                alpha = "alpha - 40%" if "from " in expr else ".5 + 10%"
                color = expr[:-1] + f" / calc({alpha}))"
                actual = _parse_color_to_srgb(color, target=space)
                for x, y in zip(actual, (*expected, .6), strict=True):
                    self.assertAlmostEqual(x, y)

    def test_outermost_only(self):
        for expr, red in (
            ("InFiNiTy", 255), ("-INFINITY", 0), ("NaN + 25", 0),
            ("1 / 0", 255), ("0 / 0 + 50", 0), ("-1 / 0", 0),
            ("1 / calc(-5 * 0)", 0), ("1 / -0", 255), ("-1 / -0", 0),
            ("calc(infinity) - infinity + 10", 0), ("1 / calc(1 / 0) + 42", 42),
            ("calc(1 / 0) * 0 + 50%", 0), ("50% / 0", 255),
            ("calc(50% + 10) * 2 - 100", 175), ("20 + 10% * 2", 71),
        ):
            with self.subTest(expr=expr):
                self.assertEqual(css_color(f"rgb(calc({expr}) 0 0)"), f"#{red:02x}0000")
        self.assertEqual(css_color("hsl(calc(-infinity * 1deg) 100% 50%)"), "#ff0000")
        self.assertEqual(css_color("rgb(calc(infinity) 0 0 / calc(NaN))"), ("#ff0000", 0))
        self.assertEqual(css_color("rgb(from red r g b / calc(-infinity))"), ("#ff0000", 0))

    def test_preserved_values(self):
        for color, expected in (
            ("red", "#ff0000"), ("#abc", "#aabbcc"), ("transparent", None),
            ("rgb(calc(255 / 2) 0 0)", "#800000"),
            ("hsl(calc(120deg + 1turn) 100% 50%)", "#00ff00"),
            ("hwb(240 0% 0%)", "#0000ff"), ("color(rec2020 .5 0 0)", "#980000"),
            ("color-mix(in srgb, red, blue)", "#800080"),
            ("rgb(from rgb(none 20 30) calc(r + 10) g b)", "#0a141e"),
            ("rgb(300 -1 0 / 2)", "#ff0000"), ("rgb(none 0 0 / none)", ("#000000", 0)),
        ):
            with self.subTest(color=color):
                self.assertEqual(css_color(color, "#123456"), expected)
        html = '<div style="color:#123456;background-color:transparent;border:1px solid currentcolor">A</div>'
        runs = layout(html.encode(), 320, 100)
        self.assertFalse(any(r.get("fills") for r in runs))
        self.assertEqual([line[3] for r in runs for b in r.get("borders", ()) for line in b[4]], ["#123456"] * 4)
        template = '<p style="color:{};opacity:.5">X</p>'
        self.assertEqual(layout(template.format("rgb(calc(50% + 10) 0 0 / calc(.25 + 25%))").encode(), 320, 100),
                         layout(template.format("rgba(138,0,0,.5)").encode(), 320, 100))

    def test_invalid(self):
        invalid = [
            "color-mix(in srgb, red calc(50% + 10), blue)", "color(--x 1 0 0)", "color(x 1 0 0)",
            "rgb(calc(1px) 0 0)", "rgb(1 2)", "rgb(1 2 3 4)", "unsupported-color(red, blue)",
            "hsl(calc(1turn + 10%) 100% 50%)", "lch(50 30 calc(1 + 10%))",
            "rgb(calc(50% * 50%) 0 0)", "rgb(calc(1 / 50%) 0 0)", "rgb(calc(infinityx) 0 0)",
            "rgb(from red, r, g, b)", "color(srgb, 1, 0, 0)",
        ]
        invalid.extend(f"{name}(0, 0, 0)" for name in ("hwb", "lab", "lch", "oklab", "oklch"))
        for color in invalid:
            with self.subTest(color=color):
                self.assertIsNone(css_color(color))
        html = '<p style="color:blue;color:hsl(calc(1turn + 10%) 100% 50%);background-color:red">X</p>'
        self.assertEqual(layout(html.encode(), 320, 100),
                         layout(b'<p style="color:blue;background-color:red">X</p>', 320, 100))
