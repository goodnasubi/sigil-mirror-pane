"""段6hf　絶対 lch() の calc() の回帰。期待値は D50 からの直接行列（kagami.py とは別の式）による独立検算。"""

import math
import unittest

from kagami import css_color, layout


def expected(light, chroma, hue, alpha=1.0):
    def inverse(t):
        return t ** 3 if t > 6 / 29 else 3 * (6 / 29) ** 2 * (t - 4 / 29)

    def byte(v):
        v = min(1, max(0, v))
        return round(255 * (12.92 * v if v <= .0031308 else 1.055 * v ** (1 / 2.4) - .055))

    light = min(100, max(0, light))
    chroma = max(0, chroma)
    a, b = chroma * math.cos(math.radians(hue)), chroma * math.sin(math.radians(hue))
    fy = (light + 16) / 116
    x, y, z = .96422 * inverse(fy + a / 500), inverse(fy), .82521 * inverse(fy - b / 200)
    rgb = (3.1338561*x - 1.6168667*y - .4906146*z,
           -.9787684*x + 1.9161415*y + .033454*z,
           .0719453*x - .2289914*y + 1.4052427*z)
    text = "#" + "".join(f"{byte(v):02x}" for v in rgb)
    return text if alpha == 1.0 else (text, alpha)


class AbsoluteLchCalcTests(unittest.TestCase):
    def check(self, cases):
        for value, want in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(value), want)

    def test_stage6hk_calc(self):
        # 段6hk: 旧無効例を、百分率換算・最外層の処理を手計算した式と比較。
        for expr, reference in (
            ("lch(calc(50 + 10%) 0 0)", "lch(60 0 0)"),
            ("lch(50 calc(10 + 10%) 0)", "lch(50 25 0)"),
            ("lch(calc(1e999) 0 0)", "lch(100 0 0)"),
            ("lch(calc(1 / 0) 0 0)", "lch(100 0 0)"),
            ("lch(calc(NaN) 0 0)", "lch(0 0 0)"),
            ("lch(calc(1e308 * 10) 0 0)", "lch(100 0 0)"),
        ):
            with self.subTest(expr=expr):
                expected = css_color(reference, "#ff0000")
                self.assertIsNotNone(expected)
                self.assertEqual(css_color(expr, "#ff0000"), expected)

    def test_lightness_and_chroma(self):
        base = expected(50, 40, 180)
        self.check([
            ("lch(calc(100% / 2) calc(20 + 20) calc(90deg + 90deg))", base),
            ("LCH(CALC(calc(150) - 100) CALC(20 * 2) 180)", base),
            # 彩度の 100% は 150。
            ("lch(50 calc(20% + 10%) 180)", expected(50, 45, 180)),
            ("lch(calc(50%) 40 none)", expected(50, 40, 0)),
            ("lch(none calc(40) 180)", expected(0, 40, 180)),
            ("lch(50 calc(-10) 180)", expected(50, 0, 180)),
            # 彩度に上限はなく、大きな値は最終 sRGB で切り詰める。
            ("lch(50 calc(400) 40)", expected(50, 400, 40)),
            ("lch(calc(-20) 0 0)", "#000000"),
            ("lch(calc(120%) 0 0)", "#ffffff"),
        ])

    def test_hue(self):
        self.check([
            ("lch(50 40 calc(180))", expected(50, 40, 180)),
            ("lch(50 40 calc(0.5turn))", expected(50, 40, 180)),
            ("lch(50 40 calc(100grad + 0.5turn))", expected(50, 40, 270)),
            ("lch(50 40 calc(-90))", expected(50, 40, 270)),
            ("lch(50 40 calc(360 * 2 + 90deg * 1))", None),
            ("lch(50 40 calc(360 * 2 + 90))", expected(50, 40, 90)),
        ])

    def test_alpha(self):
        self.check([
            ("lch(50% 40 calc(180) / calc(1 / 2))", expected(50, 40, 180, .5)),
            ("lch(50 40 180 / calc(20% * 2))", expected(50, 40, 180, .4)),
            ("lch(50 40 180/calc(150%))", expected(50, 40, 180)),
            ("lch(50 40 180 / calc(-1))", expected(50, 40, 180, 0.0)),
        ])

    def test_as_input_of_other_syntax(self):
        calc, plain = "lch(calc(50%) calc(40) calc(540))", "lch(50 40 180)"
        for wrap in (
            "color-mix(in lch, {}, red)", "color-mix(in srgb, {}, blue 25%)", "color-mix(in oklab, {}, red, blue)",
            "color-mix(in srgb, color-mix(in lch, {}, white), red)", "rgb(from {} r g b)",
            "lab(from {} l a b)", "lch(from {} calc(l / 2) c h)",
        ):
            with self.subTest(wrap=wrap):
                self.assertEqual(css_color(wrap.format(calc)), css_color(wrap.format(plain)))
        # 起源色・混合入力へ渡る前に直値と同じく L は [0, 100]、C は 0 以上へそろえる。
        self.check([
            ("lch(from lch(calc(150) 40 180) calc(l / 2) c h)", expected(50, 40, 180)),
            ("lch(from lch(50 calc(-10) 180) l calc(c + 40) h)", expected(50, 40, 180)),
            ("color-mix(in lch, lch(calc(200) 0 0), lch(0 0 0))", css_color("color-mix(in lch, lch(100 0 0), lch(0 0 0))")),
            # 欠落は欠落のまま、color-mix() で相手の成分を引き継ぐ。
            ("color-mix(in lch, lch(calc(50) calc(40) none), lch(50 40 180))", css_color("lch(50 40 180)")),
        ])

    def test_compositing(self):
        table = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:{}">A</td><td style="background-color:{}">B</td>'
            '<td style="color:{};border:1px solid {}">C</td></tr></table>'
        )
        repro = table.format(
            "lch(calc(100% / 2) calc(20 + 20) calc(90deg + 90deg))", "lch(50% 40 calc(180) / calc(1 / 2))",
            "lch(calc(50) 0 0 / calc(100%))", "lch(calc(75%) calc(0%) calc(0deg))")
        ref = table.format("lch(50 40 180)", "lch(50 40 180 / .5)", "lch(50 0 0)", "lch(75 0 0)")
        self.assertEqual(layout(repro.encode(), 320, 100), layout(ref.encode(), 320, 100))
        composite = (
            '<table style="background-color:yellow"><col style="background-color:{}">'
            '<tr><td style="background-color:{};opacity:.5">A</td></tr></table>'
        )
        self.assertEqual(
            layout(composite.format("lch(calc(50) 40 180)", "lch(50 40 40 / calc(40%))").encode(), 320, 100),
            layout(composite.format("lch(50 40 180)", "lch(50 40 40 / 0.4)").encode(), 320, 100))

    def test_limits(self):
        self.assertIsNotNone(css_color(f"lch({'calc(' * 9}1{')' * 9} 0 0)"))
        self.assertIsNone(css_color(f"lch({'calc(' * 10}1{')' * 10} 0 0)"))
        self.assertIsNotNone(css_color(f"lch(calc({'1 + ' * 31}1) 0 0)"))
        self.assertIsNone(css_color(f"lch(calc({'1 + ' * 32}1) 0 0)"))
        value = "lch(calc(50) 40 180)"
        for _ in range(8):
            value = f"lch(from {value} l c h)"
        self.assertEqual(css_color(value), expected(50, 40, 180))
        for _ in range(3000):
            value = f"lch(from {value} l c h)"
        self.assertIsNone(css_color(value))

    def test_invalid_declarations_ignored(self):
        for bad in (
            "lch(l c h)", "lch(calc(l) 0 0)", "lch(50 calc(c) 0)", "lch(50 0 calc(h))", "lch(50 0 0 / calc(alpha))",
            "lcha(50 40 180)", "lch(50, 40, 180)", "lch(calc(50), 40, 180)", "lch(calc(50) 40)",
            "lch(calc(50) 40 180 1)", "lch(calc(50) 40 180 / calc(1) calc(1))", "lch(calc(50) 40 180 / 1 / 1)",
            "lch(calc(1deg) 0 0)", "lch(50 calc(1deg) 0)",
            "lch(50 0 calc(50%))", "lch(50 0 calc(90 + 90deg))", "lch(50 0 50%)", "lch(calc(1px) 0 0)",
            "lch(calc(1 0 0)", "lch(calc(1)) 0 0)", "lch(calc() 0 0)", "lch(progress(1, 0, 1) 0 0)",
            "oklab(calc(l) 0 0)", "oklch(calc(l) 0 0)", "color(srgb calc(r) 0 0)",
            "unsupported-color(lch(calc(50) 0 0), red)", "color(--custom calc(1) 0 0)",
        ):
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))
        html = '<p style="background-color:red;background-color:lch(calc(1px) 0 0)">A</p>'
        self.assertEqual(layout(html.encode(), 320, 100),
                         layout(b'<p style="background-color:red">A</p>', 320, 100))

    def test_existing_syntaxes_unchanged(self):
        self.check([
            ("lch(50 40 180)", expected(50, 40, 180)),
            ("lch(150 40 540)", expected(100, 40, 180)),
            ("lab(calc(50) 0 0)", css_color("lab(50 0 0)")),
            ("hsl(calc(120) 100% 50%)", "#00ff00"),
            ("rgb(calc(255) 0 0)", "#ff0000"),
            ("lch(from red calc(l) c h)", "#ff0000"),
            ("currentcolor", None),
        ])


if __name__ == "__main__":
    unittest.main()
