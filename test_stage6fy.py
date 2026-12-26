"""段6fy　線形 sRGB での2色補間と合成。"""

import unittest

from kagami import css_color, layout
from test_stage6fx import borders, fills, text_run


class ColorMixLinearTests(unittest.TestCase):
    def test_linear_weights(self):
        # 独立検算: 線形成分 x に 255 * (1.055 * x ** (1/2.4) - .055)。
        # .3/.7 → 149/218、.375/.625 → 165/207、.5 → 188。
        cases = [
            ("red, blue", "#bc00bc"),
            ("red 30%, blue", "#9500da"),
            ("30% red, blue 70%", "#9500da"),
            ("red, 70% blue", "#9500da"),
            ("red 60%, blue 100%", "#a500cf"),
            ("red 20%, blue 60%", ("#8900e1", .8)),
            ("red 0%, blue 0%", ("#bc00bc", 0.0)),
            ("red 0%, blue", "#0000ff"),
            # 128/255 を線形化すると約 .21586。黒との平均 .10793 → 92。
            ("#808080, black", "#5c5c5c"),
            ("color(srgb-linear .25 0 0), black", "#630000"),
            ("color(srgb-linear 1.5 0 0), black", "#e10000"),
        ]
        for pair, expected in cases:
            with self.subTest(pair=pair):
                self.assertEqual(css_color(f"COLOR-MIX(IN sRGB-Linear, {pair})"), expected)
        self.assertEqual(css_color("color-mix(in srgb, red, blue)"), "#800080")

    def test_alpha_and_missing(self):
        cases = [
            # 事前乗算後 (.125, 0, .375) / .5 → (.25, 0, .75)
            ("rgb(255 0 0 / .25), rgb(0 0 255 / .75)", ("#8900e1", .5)),
            ("red, transparent", ("#ff0000", .5)),
            ("rgb(none 0 255 / none), rgb(128 0 0 / .5)", ("#8000bc", .5)),
            ("color(srgb-linear none .5 0), rgb(none 0 0)", "#008900"),
            ("hsl(none none none), blue", "#0000ff"),
        ]
        for pair, expected in cases:
            with self.subTest(pair=pair):
                self.assertEqual(css_color(f"color-mix(in srgb-linear, {pair})"), expected)

    def test_cell(self):
        html = (
            b'<table style="border-collapse:separate;border-spacing:0"><tr>'
            b'<td style="background-color:color-mix(in srgb-linear, red 30%, blue);'
            b'color:color-mix(in srgb-linear, rgb(255 0 0 / 0.5), rgb(0 0 255 / 0.5));'
            b'border:1px solid color-mix(in srgb-linear, #f00 25%, #00f 25%)">A</td><td>B</td></tr></table>'
        )
        runs = layout(html, 320, 100)
        self.assertEqual(fills(runs), [[0, 0, 32, 22, "#9500da"]])
        self.assertEqual(text_run(runs, "A")["color"], "#de80de")
        self.assertEqual([side[3] for side in borders(runs)[0][4]], ["#de80de"] * 4)

    def test_column_and_opacity(self):
        html = (
            b'<table><col style="background-color:blue"><tr><td style="opacity:.5;'
            b'background-color:color-mix(in srgb-linear, red 25%, blue 25%)">A</td></tr></table>'
        )
        # 実効アルファ .25 で (188, 0, 188) を青に重ねる。
        self.assertEqual(fills(layout(html, 320, 100))[-1][4], "#2f00ee")

    def test_invalid_declaration(self):
        html = b'<p style="color:red;color:color-mix(in srgb-linear, red 101%, blue);background-color:blue">A</p>'
        self.assertEqual(layout(html, 320, 100), layout(b'<p style="color:red;background-color:blue">A</p>', 320, 100))
