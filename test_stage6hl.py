"""段6hl　color-mix() の割合の calc() の回帰。

期待値は混合の定義（sRGB は線形補間、Oklab は CSS Color 4 の OKLab 行列）から独立に計算する。
"""

import math
import unittest

from kagami import css_color, layout


def mix_srgb(a, b, p):
    """a を割合 p、b を 1 - p で sRGB 混合した 8 ビット値（.5 の丸めは直値と同じ現行の偶数丸め）。"""
    return "#" + "".join(f"{round(round(255 * (x * p + y * (1 - p)), 9)):02x}" for x, y in zip(a, b))


def _oklab(rgb):
    lin = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in rgb]
    lms = [sum(m * v for m, v in zip(row, lin)) for row in (
        (0.4122214708, 0.5363325363, 0.0514459929),
        (0.2119034982, 0.6806995451, 0.1073969566),
        (0.0883024619, 0.2817188376, 0.6299787005))]
    l, m, s = (v ** (1 / 3) for v in lms)
    return (0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
            1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
            0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s)


def mix_oklab(a, b, p):
    L, A, B = (x * p + y * (1 - p) for x, y in zip(_oklab(a), _oklab(b)))
    l = (L + 0.3963377774 * A + 0.2158037573 * B) ** 3
    m = (L - 0.1055613458 * A - 0.0638541728 * B) ** 3
    s = (L - 0.0894841775 * A - 1.2914855480 * B) ** 3
    lin = [4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
           -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
           -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s]
    out = [12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055 for v in lin]
    return "#" + "".join(f"{round(255 * max(0.0, min(1.0, v))):02x}" for v in out)


RED, BLUE = (1, 0, 0), (0, 0, 1)


class ColorMixCalcPercentTests(unittest.TestCase):
    def check(self, cases, current=None):
        for value, want in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(value, current), want)

    def test_minimal_repro(self):
        self.check([
            ("color-mix(in srgb, red calc(50%), blue)", mix_srgb(RED, BLUE, .5)),
            ("color-mix(in oklab, red calc(25% + 25%), blue)", mix_oklab(RED, BLUE, .5)),
            ("color-mix(in srgb, calc(30%) red, blue)", mix_srgb(RED, BLUE, .3)),
            ("COLOR-MIX(in srgb, red CALC(2 * calc(20% + 5%)), blue)", mix_srgb(RED, BLUE, .5)),
            ("color-mix(red calc(100% / 4), blue)", mix_oklab(RED, BLUE, .25)),
        ])

    def test_clamped_and_non_finite(self):
        red, blue = "#ff0000", "#0000ff"
        for expr, want in (
            ("calc(-10%)", blue), ("calc(150%)", red), ("calc(1% / 0)", red), ("calc(-1% / 0)", blue),
            ("calc(infinity * 1%)", red), ("calc(-infinity * 1%)", blue), ("calc(NaN * 1%)", blue),
            ("calc(1e999%)", red), ("calc(0%)", blue),
        ):
            with self.subTest(expr=expr):
                self.assertEqual(css_color(f"color-mix(in srgb, red {expr}, blue)"), want)

    def test_normalization(self):
        # 合計 100% 未満はアルファ乗数、超過は比で正規化。省略側は残り。
        half = mix_oklab(RED, BLUE, .5)
        self.check([
            ("color-mix(red calc(30%), blue calc(30%))", (half, 0.6)),
            ("color-mix(red calc(150%), blue calc(150%))", half),
            ("color-mix(red calc(80%), blue)", mix_oklab(RED, BLUE, .8)),
            ("color-mix(red, blue calc(80%))", mix_oklab(RED, BLUE, .2)),
            ("color-mix(red calc(0%), blue calc(0%))", (half, 0.0)),
        ])

    def test_every_space_matches_literal(self):
        for space in (
            "srgb", "srgb-linear", "oklab", "oklch", "lab", "lch", "hsl", "hwb", "xyz", "xyz-d50", "xyz-d65",
            "display-p3", "display-p3-linear", "a98-rgb", "prophoto-rgb", "rec2020",
        ):
            for calc, plain in (
                ("red calc(25%), blue", "red 25%, blue"),
                ("red calc(10%), lime calc(10% * 2), blue", "red 10%, lime 20%, blue"),
            ):
                with self.subTest(space=space, calc=calc):
                    want = css_color(f"color-mix(in {space}, {plain})")
                    self.assertIsNotNone(want)
                    self.assertEqual(css_color(f"color-mix(in {space}, {calc})"), want)

    def test_nested_and_currentcolor(self):
        inner = "color-mix(in srgb, red calc(50%), blue)"
        self.check([
            (f"color-mix(in srgb, {inner} calc(50%), white)", mix_srgb((.5, 0, .5), (1, 1, 1), .5)),
            (f"rgb(from {inner} r g b)", "#800080"),
            ("color-mix(in srgb, currentcolor calc(25%), blue)", mix_srgb(RED, BLUE, .25)),
        ], "#ff0000")

    def test_document_paths(self):
        def render(mix):
            return layout((
                "<style>.q{--x:1} @container style(background-color:%(m)s){span{color:green}}"
                " @supports (color:%(m)s){i{color:%(m)s}}</style>"
                '<table style="border-collapse:separate"><col style="background-color:%(m)s">'
                '<tr><td>A</td><td style="background-color:%(m)s">B</td>'
                '<td style="color:%(m)s;border:1px solid %(m)s">C<i>D</i></td></tr></table>'
                '<div style="background-color:%(m)s"><span>E</span></div>' % {"m": mix}).encode(), 320, 200)

        self.assertEqual(render("color-mix(in srgb, red calc(30%), blue)"), render("color-mix(in srgb, red 30%, blue)"))
        self.assertNotEqual(render("color-mix(in srgb, red calc(30%), blue)"), render("color-mix(in srgb, red x, blue)"))

    def test_limits(self):
        mix = "color-mix(in srgb, red {}, blue)"
        self.assertIsNotNone(css_color(mix.format("calc(" * 9 + "1%" + ")" * 9)))
        self.assertIsNone(css_color(mix.format("calc(" * 10 + "1%" + ")" * 10)))
        self.assertIsNotNone(css_color(mix.format(f"calc({'1% + ' * 31}1%)")))
        self.assertIsNone(css_color(mix.format(f"calc({'1% + ' * 32}1%)")))
        value = "red"
        for _ in range(8):
            value = f"color-mix(in srgb, {value} calc(50%), blue)"
        self.assertIsNotNone(css_color(value))
        self.assertIsNone(css_color(f"color-mix(in srgb, {value} calc(50%), blue)"))

    def test_invalid_declarations_ignored(self):
        for expr in (
            "calc(50)", "calc(0)", "calc(infinity)", "calc(50% + 10)", "calc(10 - 5%)", "calc(1deg)", "calc(1px)",
            "calc(50% * 1%)", "calc(1 / 1%)", "calc(r)", "calc()", "calc(50%", "calc(50%+1%)", "min(50%, 1%)",
            "calc(50%) 10%", "-10%", "150%",
        ):
            with self.subTest(expr=expr):
                self.assertIsNone(css_color(f"color-mix(in srgb, red {expr}, blue)"))
        self.assertIsNone(css_color("color-mix(in srgb, calc(1%) calc(2%), blue)"))
        html = ('<table><tr><td style="background-color:lime;background-color:'
                'color-mix(in srgb, red calc(50), blue)">A</td></tr></table>')
        ref = '<table><tr><td style="background-color:lime">A</td></tr></table>'
        self.assertEqual(layout(html.encode(), 320, 100), layout(ref.encode(), 320, 100))


if __name__ == "__main__":
    unittest.main()
