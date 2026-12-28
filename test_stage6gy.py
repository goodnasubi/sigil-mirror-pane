"""段6gy　oklab() の相対色構文（from …）の回帰。

期待値は Oklab と線形 sRGB の直接の行列（kagami の XYZ 経由の変換とは別の式）による独立検算と一致する。
"""

import math
import unittest

from kagami import css_color, layout


def _lin(c):
    return c / 12.92 if abs(c) <= 0.04045 else math.copysign(((abs(c) + 0.055) / 1.055) ** 2.4, c)


def _gam(c):
    return 12.92 * c if abs(c) <= 0.0031308 else math.copysign(1.055 * abs(c) ** (1 / 2.4) - 0.055, c)


def _cbrt(v):
    return math.copysign(abs(v) ** (1 / 3), v)


def to_oklab(red, green, blue):
    r, g, b = (_lin(c / 255) for c in (red, green, blue))
    l = _cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b)
    m = _cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b)
    s = _cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)
    return (0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
            1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
            0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s)


def from_oklab(lightness, a, b):
    lightness = max(0.0, min(1.0, lightness))
    l = (lightness + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m = (lightness - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s = (lightness - 0.0894841775 * a - 1.2914855480 * b) ** 3
    linear = (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
              -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
              -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)
    return "#" + "".join(f"{max(0, min(255, round(_gam(v) * 255))):02x}" for v in linear)


def mix(space, first, second):
    return f"color-mix(in {space}, {first}, {second})"


class RelativeOklabTests(unittest.TestCase):
    def check(self, cases):
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(value), expected)

    def test_stage6hk_calc(self):
        # 段6hk: 旧無効例を、百分率換算・最外層の処理を手計算した式と比較。
        for expr, reference in (
            ("oklab(from red calc(l + 10%) a b)", "oklab(from red calc(l + .1) a b)"),
            ("oklab(from red calc(a + 10%) a b)", "oklab(from red calc(a + .1) a b)"),
            ("oklab(from red calc(l / 0) a b)", "oklab(from red 1 a b)"),
            ("oklab(from red calc(1e400) a b)", "oklab(from red 1 a b)"),
        ):
            with self.subTest(expr=expr):
                expected = css_color(reference, "#ff0000")
                self.assertIsNotNone(expected)
                self.assertEqual(css_color(expr, "#ff0000"), expected)

    def test_keywords_match_independent_values(self):
        l, a, b = to_oklab(255, 0, 0)
        self.check([
            ("oklab(from red l a b)", "#ff0000"),
            ("OKLAB(FROM RED L A B)", "#ff0000"),
            ("oklab(from rgb(255 0 0) calc(l / 2) a b)", from_oklab(l / 2, a, b)),
            # 成分キーワードは対応しない位置にも書ける。
            ("oklab(from red b a l)", from_oklab(b, a, l)),
            ("oklab(from red l a calc(b * 0.5))", from_oklab(l, a, b * 0.5)),
            ("oklab(from red calc((l + alpha) / 4) calc(a - 0.1) 0.05)", from_oklab((l + 1) / 4, a - 0.1, 0.05)),
            # 百分率は L が 100% = 1、a・b が 100% = 0.4。
            ("oklab(from red 50% 25% -50%)", from_oklab(0.5, 0.1, -0.2)),
            ("oklab(from red calc(50%) calc(25%) calc(-50%))", from_oklab(0.5, 0.1, -0.2)),
            ("oklab(from red 0.5 0.1 -0.2)", from_oklab(0.5, 0.1, -0.2)),
        ])

    def test_alpha(self):
        self.check([
            # 省略時は起源色のアルファ（絶対 oklab() の既定 1 とは異なる）。
            ("oklab(from rgb(255 0 0 / .5) l a b)", ("#ff0000", 0.5)),
            ("oklab(from rgb(255 0 0 / .5) l a b / alpha)", ("#ff0000", 0.5)),
            ("oklab(from rgb(255 0 0 / .5) l a b / calc(alpha * 0.5))", ("#ff0000", 0.25)),
            ("oklab(from red l a b / 50%)", ("#ff0000", 0.5)),
            ("oklab(from red l a b / 0.25)", ("#ff0000", 0.25)),
            ("oklab(from red l a b / calc(alpha * 3))", "#ff0000"),
            ("oklab(from red l a b / none)", ("#ff0000", 0.0)),
            ("oklab(from transparent l a b)", ("#000000", 0.0)),
        ])

    def test_origin_colors(self):
        for origin, rgb in (
            ("blue", (0, 0, 255)), ("#3a7f21", (58, 127, 33)), ("hsl(120 100% 25%)", (0, 127.5, 0)),
            ("hwb(0 0% 0%)", (255, 0, 0)), ("color(srgb 0 0 1)", (0, 0, 255)),
            ("color-mix(in srgb, red, blue)", (128, 0, 128)), ("rgb(from red r g b)", (255, 0, 0)),
            ("hsl(from blue h s l)", (0, 0, 255)), ("hwb(from blue h w b)", (0, 0, 255)),
            ("lab(from blue l a b)", (0, 0, 255)), ("lch(from blue l c h)", (0, 0, 255)),
            ("oklab(from oklab(from blue l a b) l a b)", (0, 0, 255)),
        ):
            with self.subTest(origin=origin):
                l, a, b = to_oklab(*rgb) if "color-mix" not in origin else to_oklab(127.5, 0, 127.5)
                self.assertEqual(css_color(f"oklab(from {origin} calc(l * 0.8) a b)"), from_oklab(l * 0.8, a, b))

    def test_as_input_of_other_syntax(self):
        inner = "oklab(from red l a b)"
        self.check([
            (mix("srgb", inner, "blue"), "#800080"),
            (mix("oklab", inner, "blue"), css_color(mix("oklab", "red", "blue"))),
            (mix("srgb", mix("srgb", inner, "blue"), "white"), "#bf80bf"),
            (f"color-mix(in srgb, {inner}, lime, blue)", css_color("color-mix(in srgb, red, lime, blue)")),
            (f"rgb(from {inner} r g b)", "#ff0000"),
            (f"lch(from {inner} l c h)", "#ff0000"),
        ])

    def test_missing_components(self):
        self.check([
            # 単独参照は欠落のまま、calc() 内は 0。直接描画は 0。
            ("oklab(from oklab(none 0.1 0.1) l a b)", from_oklab(0, 0.1, 0.1)),
            ("oklab(from oklab(none 0.1 0.1) calc(l + 0.5) a b)", from_oklab(0.5, 0.1, 0.1)),
            ("oklab(from oklab(0.5 none none) l calc(a + 0.1) b)", from_oklab(0.5, 0.1, 0)),
            ("oklab(from rgb(255 0 0 / none) l a b)", ("#ff0000", 0.0)),
            ("oklab(from rgb(255 0 0 / none) l a b / calc(alpha + 0.5))", ("#ff0000", 0.5)),
            # 欠落のまま color-mix() へ渡ると、相手の値を引き継ぐ。
            (mix("oklab", "oklab(from red none a b)", "oklab(0.5 0 0)"),
             css_color(mix("oklab", "oklab(none 0.22486 0.12585)", "oklab(0.5 0 0)"))),
            (mix("srgb", "oklab(from red l a b / none)", "rgb(0 0 255 / .5)"), ("#800080", 0.5)),
        ])

    def test_out_of_range(self):
        l, a, b = to_oklab(255, 0, 0)
        self.check([
            # 直接描画では L を [0, 1]、最終 sRGB を [0, 1] に切り詰める。
            ("oklab(from red 2 0 0)", "#ffffff"),
            ("oklab(from red -1 0 0)", "#000000"),
            ("oklab(from red l 1 b)", from_oklab(l, 1, b)),
            ("oklab(from red l a -1)", from_oklab(l, a, -1)),
            # 起源色にする場合は計算値の L を切り詰めない。
            ("oklab(from oklab(from red 2 0 0) calc(l / 4) a b)", from_oklab(0.5, 0, 0)),
        ])

    def test_currentcolor_and_compositing(self):
        table = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:{}">A</td><td style="background-color:{}">B</td>'
            '<td style="background-color:{};color:{};border:1px solid {}">C</td></tr></table>'
        )
        repro = table.format(
            "oklab(from red l a b)", "oklab(from rgb(255 0 0) calc(l / 2) a b)",
            "oklab(from oklab(50% 0.1 -0.1 / 0.5) l 0 0)", "oklab(from blue l a b / 50%)",
            "oklab(from currentcolor l a b)",
        )
        ref = table.format("red", "#890000", "rgba(99,99,99,0.5)", "rgba(0,0,255,0.5)", "rgba(0,0,255,0.5)")
        self.assertEqual(layout(repro.encode(), 320, 100), layout(ref.encode(), 320, 100))
        inherited = '<div style="color:#336699"><p style="color:{}">A</p></div>'
        self.assertEqual(layout(inherited.format("oklab(from currentcolor l a b / 50%)").encode(), 320, 100),
                         layout(inherited.format("rgba(51,102,153,0.5)").encode(), 320, 100))
        composite = (
            '<table style="background-color:yellow"><col style="background-color:{}">'
            '<tr><td style="background-color:{};opacity:.5">A</td></tr></table>'
        )
        self.assertEqual(
            layout(composite.format("oklab(from blue l a b)", "oklab(from red l a b / 40%)").encode(), 320, 100),
            layout(composite.format("blue", "rgba(255,0,0,0.4)").encode(), 320, 100))

    def test_depth_limit(self):
        value = "red"
        for _ in range(8):
            value = f"oklab(from {value} l a b)"
        self.assertEqual(css_color(value), "#ff0000")
        for _ in range(3000):
            value = f"oklab(from {value} l a b)"
        self.assertIsNone(css_color(value))
        # calc() は MAX_CALC_DEPTH = 8（外側の calc( の内側に8段まで）。
        self.assertIsNotNone(css_color(f"oklab(from red {'calc(' * 9}l{')' * 9} a b)"))
        self.assertIsNone(css_color(f"oklab(from red {'calc(' * 10}l{')' * 10} a b)"))

    def test_invalid_declarations_ignored(self):
        for bad in (
            "oklab(from)", "oklab(from red)", "oklab(from red l a)", "oklab(from red l a b b)",
            "oklab(from red, l, a, b)", "oklab(l a b)", "oklab(from red r a b)", "oklab(from red l c h)",
            "oklab(from red l a w)", "oklab(from red l a b /)", "oklab(from red l a b / 1 1)",
            "oklab(from red l a b / 1 / 1)",
            "oklab(from red 1e999 a b)", "oklab(from red NaN a b)",
            "oklab(from red l 1px b)", "oklab(from red l a 10deg)", "oklab(from red calc(l a b)",
            "oklab(from notacolor l a b)", "oklab(from unsupported-color(red, blue) l a b)",
            "oklab(from color(--custom 1 0 0) l a b)", "oklab(from color(srgb 1e200 0 0) l a b)",
            "color(from red --custom r g b)", "color(from red --custom r g b)", "unsupported-color(red, blue)",
        ):
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))
        html = '<p style="background-color:red;background-color:oklab(from red l a)">A</p>'
        self.assertEqual(layout(html.encode(), 320, 100),
                         layout(b'<p style="background-color:red">A</p>', 320, 100))

    def test_existing_syntaxes_unchanged(self):
        self.check([
            ("oklab(2 0 0)", "#ffffff"),
            ("oklab(50% 0.1 -0.1)", from_oklab(0.5, 0.1, -0.1)),
            ("oklab(62.7955% 0.224863 0.125846)", "#ff0000"),
            ("rgb(from red r g b)", "#ff0000"),
            ("lab(from red l a b)", "#ff0000"),
            ("lch(from red l c h)", "#ff0000"),
            ("color-mix(in srgb, red, blue)", "#800080"),
            ("currentcolor", None),
        ])


if __name__ == "__main__":
    unittest.main()
