"""段6gz　oklch() の相対色構文（from …）の回帰。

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


def to_oklch(red, green, blue):
    l, a, b = to_oklab(red, green, blue)
    return l, math.hypot(a, b), math.degrees(math.atan2(b, a)) % 360


def from_oklch(lightness, chroma, hue):
    chroma = max(0.0, chroma)
    return from_oklab(lightness, chroma * math.cos(math.radians(hue)), chroma * math.sin(math.radians(hue)))


def mix(space, first, second):
    return f"color-mix(in {space}, {first}, {second})"


class RelativeOklchTests(unittest.TestCase):
    def check(self, cases):
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(value), expected)

    def test_stage6hk_calc(self):
        # 段6hk: 旧無効例を、百分率換算・最外層の処理を手計算した式と比較。
        for expr, reference in (
            ("oklch(from red calc(l + 10%) c h)", "oklch(from red calc(l + .1) c h)"),
            ("oklch(from red l calc(c + 10%) h)", "oklch(from red l calc(c + .04) h)"),
            ("oklch(from red calc(l / 0) c h)", "oklch(from red 1 c h)"),
            ("oklch(from red calc(1e400) c h)", "oklch(from red 1 c h)"),
        ):
            with self.subTest(expr=expr):
                expected = css_color(reference, "#ff0000")
                self.assertIsNotNone(expected)
                self.assertEqual(css_color(expr, "#ff0000"), expected)

    def test_keywords_match_independent_values(self):
        l, c, h = to_oklch(255, 0, 0)
        self.check([
            ("oklch(from red l c h)", "#ff0000"),
            ("OKLCH(FROM RED L C H)", "#ff0000"),
            ("oklch(from rgb(255 0 0) calc(l / 2) c h)", from_oklch(l / 2, c, h)),
            ("oklch(from red l c calc(h + 120))", from_oklch(l, c, h + 120)),
            ("oklch(from red l c calc(h * 0.5))", from_oklch(l, c, h * 0.5)),
            # 成分キーワードは対応しない位置にも書ける。
            ("oklch(from red h c l)", from_oklch(h, c, l)),
            ("oklch(from red calc((l + alpha) / 4) calc(c - 0.1) h)", from_oklch((l + 1) / 4, c - 0.1, h)),
            # 百分率は L が 100% = 1、C が 100% = 0.4。色相は角度の単位を受け付ける。
            ("oklch(from red 50% 25% 90)", from_oklch(0.5, 0.1, 90)),
            ("oklch(from red calc(50%) calc(25%) 0.25turn)", from_oklch(0.5, 0.1, 90)),
            ("oklch(from red 0.5 0.1 100GRAD)", from_oklch(0.5, 0.1, 90)),
            ("oklch(from red l c -270deg)", from_oklch(l, c, 90)),
        ])

    def test_alpha(self):
        self.check([
            # 省略時は起源色のアルファ（絶対 oklch() の既定 1 とは異なる）。
            ("oklch(from rgb(255 0 0 / .5) l c h)", ("#ff0000", 0.5)),
            ("oklch(from rgb(255 0 0 / .5) l c h / alpha)", ("#ff0000", 0.5)),
            ("oklch(from rgb(255 0 0 / .5) l c h / calc(alpha * 0.5))", ("#ff0000", 0.25)),
            ("oklch(from red l c h / 50%)", ("#ff0000", 0.5)),
            ("oklch(from red l c h / 0.25)", ("#ff0000", 0.25)),
            ("oklch(from red l c h / calc(alpha * 3))", "#ff0000"),
            ("oklch(from red l c h / none)", ("#ff0000", 0.0)),
            ("oklch(from transparent l c h)", ("#000000", 0.0)),
        ])

    def test_origin_colors(self):
        for origin, rgb in (
            ("blue", (0, 0, 255)), ("#3a7f21", (58, 127, 33)), ("hsl(120 100% 25%)", (0, 127.5, 0)),
            ("hwb(0 0% 0%)", (255, 0, 0)), ("color(srgb 0 0 1)", (0, 0, 255)),
            ("color-mix(in srgb, red, blue)", (127.5, 0, 127.5)), ("rgb(from red r g b)", (255, 0, 0)),
            ("hsl(from blue h s l)", (0, 0, 255)), ("hwb(from blue h w b)", (0, 0, 255)),
            ("lab(from blue l a b)", (0, 0, 255)), ("lch(from blue l c h)", (0, 0, 255)),
            ("oklab(from blue l a b)", (0, 0, 255)), ("oklch(from oklch(from blue l c h) l c h)", (0, 0, 255)),
        ):
            with self.subTest(origin=origin):
                l, c, h = to_oklch(*rgb)
                self.assertEqual(css_color(f"oklch(from {origin} calc(l * 0.8) c h)"), from_oklch(l * 0.8, c, h))

    def test_as_input_of_other_syntax(self):
        inner = "oklch(from red l c h)"
        self.check([
            (mix("srgb", inner, "blue"), "#800080"),
            (mix("oklch", inner, "blue"), css_color(mix("oklch", "red", "blue"))),
            (mix("srgb", mix("srgb", inner, "blue"), "white"), "#bf80bf"),
            (f"color-mix(in srgb, {inner}, lime, blue)", css_color("color-mix(in srgb, red, lime, blue)")),
            (f"rgb(from {inner} r g b)", "#ff0000"),
            (f"oklab(from {inner} l a b)", "#ff0000"),
        ])

    def test_missing_and_powerless(self):
        self.check([
            # 単独参照は欠落のまま、calc() 内は 0。直接描画は 0。
            ("oklch(from oklch(none 0.1 90) l c h)", from_oklch(0, 0.1, 90)),
            ("oklch(from oklch(none 0.1 90) calc(l + 0.5) c h)", from_oklch(0.5, 0.1, 90)),
            ("oklch(from oklch(0.5 none 90) l calc(c + 0.1) h)", from_oklch(0.5, 0.1, 90)),
            ("oklch(from rgb(255 0 0 / none) l c h)", ("#ff0000", 0.0)),
            ("oklch(from rgb(255 0 0 / none) l c h / calc(alpha + 0.5))", ("#ff0000", 0.5)),
            # 無彩色を他の空間から変換すると色相は欠落し、color-mix() では相手の色相を引き継ぐ。
            (mix("oklch", "oklch(from white l c h)", "blue"), css_color(mix("oklch", "oklch(1 0 none)", "blue"))),
            (mix("oklch", "oklch(from red l c none)", "blue"), css_color(mix("oklch", "oklch(0.62796 0.25768 none)", "blue"))),
            ("oklch(from white l 0.1 h)", from_oklch(1, 0.1, 0)),
            ("oklch(from white l 0.1 calc(h + 90))", from_oklch(1, 0.1, 90)),
            # oklch() の起源色は、明示した色相を彩度 0 でも保つ。
            ("oklch(from oklch(0.5 0 90) l 0.1 h)", from_oklch(0.5, 0.1, 90)),
        ])

    def test_out_of_range(self):
        l, c, h = to_oklch(255, 0, 0)
        self.check([
            # 直接描画では L を [0, 1]、最終 sRGB を [0, 1] に切り詰める。C の負値は 0。
            ("oklch(from red 2 0 h)", "#ffffff"),
            ("oklch(from red -1 0 h)", "#000000"),
            ("oklch(from red l -1 h)", from_oklch(l, 0, h)),
            ("oklch(from red l 1 h)", from_oklch(l, 1, h)),
            ("oklch(from red l c 1080)", from_oklch(l, c, 0)),
            # 起源色にする場合は計算値の L を切り詰めない。C の負値は計算値でも 0。
            ("oklch(from oklch(from red 2 0 h) calc(l / 4) c h)", from_oklch(0.5, 0, 0)),
            ("oklch(from oklch(from red l -1 h) l calc(c + 0.1) h)", from_oklch(l, 0.1, h)),
        ])

    def test_currentcolor_and_compositing(self):
        table = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:{}">A</td><td style="background-color:{}">B</td>'
            '<td style="background-color:{};color:{};border:1px solid {}">C</td></tr></table>'
        )
        repro = table.format(
            "oklch(from red l c h)", "oklch(from rgb(255 0 0) calc(l / 2) c h)",
            "oklch(from oklch(50% 0.1 180 / 0.5) l 0 h)", "oklch(from blue l c h / 50%)",
            "oklch(from currentcolor l c h)",
        )
        ref = table.format("red", "#890000", "rgba(99,99,99,0.5)", "rgba(0,0,255,0.5)", "rgba(0,0,255,0.5)")
        self.assertEqual(layout(repro.encode(), 320, 100), layout(ref.encode(), 320, 100))
        inherited = '<div style="color:#336699"><p style="color:{}">A</p></div>'
        self.assertEqual(layout(inherited.format("oklch(from currentcolor l c h / 50%)").encode(), 320, 100),
                         layout(inherited.format("rgba(51,102,153,0.5)").encode(), 320, 100))
        composite = (
            '<table style="background-color:yellow"><col style="background-color:{}">'
            '<tr><td style="background-color:{};opacity:.5">A</td></tr></table>'
        )
        self.assertEqual(
            layout(composite.format("oklch(from blue l c h)", "oklch(from red l c h / 40%)").encode(), 320, 100),
            layout(composite.format("blue", "rgba(255,0,0,0.4)").encode(), 320, 100))

    def test_depth_limit(self):
        value = "red"
        for _ in range(8):
            value = f"oklch(from {value} l c h)"
        self.assertEqual(css_color(value), "#ff0000")
        for _ in range(3000):
            value = f"oklch(from {value} l c h)"
        self.assertIsNone(css_color(value))
        # calc() は MAX_CALC_DEPTH = 8（外側の calc( の内側に8段まで）。
        self.assertIsNotNone(css_color(f"oklch(from red {'calc(' * 9}l{')' * 9} c h)"))
        self.assertIsNone(css_color(f"oklch(from red {'calc(' * 10}l{')' * 10} c h)"))

    def test_invalid_declarations_ignored(self):
        for bad in (
            "oklch(from)", "oklch(from red)", "oklch(from red l c)", "oklch(from red l c h h)",
            "oklch(from red, l, c, h)", "oklch(l c h)", "oklcha(from red l c h)", "oklch(from red r c h)",
            "oklch(from red l a b)", "oklch(from red l c w)", "oklch(from red l c h /)",
            "oklch(from red l c h / 1 1)", "oklch(from red l c h / 1 / 1)",
            "oklch(from red l c calc(h + 120deg))", "oklch(from red l c 50%)",
            "oklch(from red l 10deg h)",
            "oklch(from red 1e999 c h)", "oklch(from red NaN c h)", "oklch(from red l c 1px)",
            "oklch(from red calc(l c h)", "oklch(from notacolor l c h)", "oklch(from unsupported-color(red, blue) l c h)",
            "oklch(from color(--custom 1 0 0) l c h)", "oklch(from color(srgb 1e200 0 0) l c h)",
            "color(from red --custom r g b)", "unsupported-color(red, blue)",
        ):
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))
        html = '<p style="background-color:red;background-color:oklch(from red l c)">A</p>'
        self.assertEqual(layout(html.encode(), 320, 100),
                         layout(b'<p style="background-color:red">A</p>', 320, 100))

    def test_existing_syntaxes_unchanged(self):
        self.check([
            ("oklch(2 0 0)", "#ffffff"),
            ("oklch(50% 25% 90)", from_oklch(0.5, 0.1, 90)),
            ("oklch(0.5 -1 90)", from_oklch(0.5, 0, 90)),
            ("rgb(from red r g b)", "#ff0000"),
            ("lch(from red l c h)", "#ff0000"),
            ("oklab(from red l a b)", "#ff0000"),
            ("color-mix(in srgb, red, blue)", "#800080"),
            ("currentcolor", None),
        ])


if __name__ == "__main__":
    unittest.main()
