"""段6he　絶対 lab() の calc()。D50 からの直接行列で独立検算する。"""

import unittest

from kagami import css_color, layout


def expected_lab(light, a, b):
    def inverse(t):
        return t ** 3 if t > 6 / 29 else 3 * (6 / 29) ** 2 * (t - 4 / 29)

    def byte(v):
        v = min(1, max(0, v))
        return round(255 * (12.92 * v if v <= .0031308 else 1.055 * v ** (1 / 2.4) - .055))

    y = (light + 16) / 116
    x, y, z = .96422 * inverse(y + a / 500), inverse(y), .82521 * inverse(y - b / 200)
    rgb = (3.1338561*x - 1.6168667*y - .4906146*z,
           -.9787684*x + 1.9161415*y + .033454*z,
           .0719453*x - .2289914*y + 1.4052427*z)
    return "#" + "".join(f"{byte(v):02x}" for v in rgb)


class AbsoluteLabCalcTests(unittest.TestCase):
    def check(self, cases):
        for value, want in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(value), want)

    def test_stage6hk_calc(self):
        # 段6hk: 旧無効例を、百分率換算・最外層の処理を手計算した式と比較。
        for expr, reference in (
            ("lab(calc(50 + 10%) 0 0)", "lab(60 0 0)"),
            ("lab(calc(1 / 0) 0 0)", "lab(100 0 0)"),
            ("lab(50 calc(1e999) 0)", "lab(50 3.4028234663852886e38 0)"),
        ):
            with self.subTest(expr=expr):
                expected = css_color(reference, "#ff0000")
                self.assertIsNotNone(expected)
                self.assertEqual(css_color(expr, "#ff0000"), expected)

    def test_components(self):
        color = expected_lab(50, 40, -30)
        self.check([
            ("lab(calc(100% / 2) calc(20 + 20) -30)", color),
            ("LAB(CALC(calc(150) - 100) CALC(32%) calc(-24%))", color),
            ("lab(50% 40 calc(-30) / calc(1 / 2))", (color, .5)),
            ("lab(50 40 -30 / calc(20% * 2))", (color, .4)),
            ("lab(50 40 -30 / calc(150%))", color),
            ("lab(50 40 -30 / calc(-1))", (color, 0)),
            ("lab(calc(50%) 40 none)", expected_lab(50, 40, 0)),
            ("lab(none calc(0) none / none)", ("#000000", 0)),
            ("lab(calc(-20) 0 0)", "#000000"),
            ("lab(calc(120%) 0 0)", "#ffffff"),
            ("lab(50 calc(120%) calc(-150))", expected_lab(50, 150, -150)),
        ])

    def test_inputs(self):
        gray = expected_lab(50, 0, 0)
        high = "lab(calc(120) calc(150) calc(-120%))"
        low = "lab(calc(-20%) -150 150)"
        mix = f"color-mix(in lab, {high}, {low})"
        self.check([
            (mix, gray),
            (f"color-mix(in lab, {mix}, {high}, {low})", gray),
            (f"color-mix(in lab, {high}, lab(0 -70 90))", expected_lab(50, 40, -30)),
            (f"lab(from {high} calc(l / 2) calc(a - 110) calc(b + 120))", expected_lab(50, 40, -30)),
            (f"lab(from {low} calc(l + 50) 0 0)", gray),
            ("color-mix(in lab, lab(calc(50) none -30 / none), lab(50 40 -30 / .5))",
             (expected_lab(50, 40, -30), .5)),
        ])

    def test_invalid(self):
        for bad in (
            "lab(l a b)", "lab(calc(l) 0 0)", "lab(50 calc(a) 0)", "lab(50 0 calc(b))",
            "lab(50 0 0 / calc(alpha))", "laba(calc(50) 0 0)", "lab(calc(50),0,0)",
            "lab(calc(50) 0)", "lab(calc(50) 0 0 0)", "lab(calc(50) 0 0 / 1 / 2)",
            "lab(calc(50 + 1deg) 0 0)", "lab(50 calc(1deg) 0)",
            "lab(50 0 calc(1px))", "lab(50 0 0 / calc(1turn))",
            "lab(calc(50 0 0)", "lab(calc(50)) 0 0)",
            "lch(calc(l) 0 0)", "oklab(calc(l) 0 0)", "oklch(calc(l) 0 0)",
            "color(srgb calc(r) 0 0)", "unsupported-color(red, blue)", "color(--x 1 0 0)",
        ):
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))
        html = '<p style="background-color:red;{}color:blue">A</p>'
        self.assertEqual(layout(html.format("background-color:lab(calc(l) 0 0);").encode(), 320, 100),
                         layout(html.format("").encode(), 320, 100))

    def test_compositing_and_minimal_repro(self):
        repro = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:lab(calc(100% / 2) calc(20 + 20) -30)">A</td>'
            '<td style="background-color:lab(50% 40 calc(-30) / calc(1 / 2))">B</td>'
            '<td style="color:lab(calc(50) 0 0 / calc(100%));'
            'border:1px solid lab(calc(75%) calc(0%) calc(0%))">C</td></tr></table>'
        )
        ref = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:#a55bab">A</td>'
            '<td style="background-color:rgba(165,91,171,0.5)">B</td>'
            '<td style="color:#777777;border:1px solid #b9b9b9">C</td></tr></table>'
        )
        self.assertEqual(layout(repro.encode(), 320, 100), layout(ref.encode(), 320, 100))

        composite = (
            '<table style="background-color:yellow"><col style="background-color:{}">'
            '<tr><td style="background-color:{};opacity:.5">A</td></tr></table>'
        )
        self.assertEqual(
            layout(composite.format("lab(calc(50) 0 0)", "lab(50 40 -30 / calc(40%))").encode(), 320, 100),
            layout(composite.format("#777777", "rgba(165,91,171,0.4)").encode(), 320, 100),
        )

    def test_limits(self):
        # MAX_CALC_DEPTH = 8（外側の calc( の内側に8段まで）、MAX_CALC_TOKENS = 64。
        self.assertIsNotNone(css_color(f"lab({'calc(' * 9}1{')' * 9} 0% 0%)"))
        self.assertIsNone(css_color(f"lab({'calc(' * 10}1{')' * 10} 0% 0%)"))
        self.assertIsNotNone(css_color(f"lab(calc({'1 + ' * 31}1) 0% 0%)"))
        self.assertIsNone(css_color(f"lab(calc({'1 + ' * 32}1) 0% 0%)"))
        value = "lab(calc(50) 40 -30)"
        for _ in range(8):
            value = f"lab(from {value} l a b)"
        self.assertEqual(css_color(value), "#a55bab")
        value = f"lab(from {value} l a b)"
        self.assertIsNone(css_color(value))

        value = "lab(calc(50) 0 0)"
        for _ in range(8):
            value = f"color-mix(in lab, {value}, lab(50 0 0))"
        self.assertEqual(css_color(value), "#777777")
        self.assertIsNone(css_color(f"color-mix(in lab, {value}, white)"))

    def test_existing_colors(self):
        spaces = "srgb srgb-linear display-p3 a98-rgb prophoto-rgb rec2020 xyz xyz-d50 xyz-d65".split()
        for space in spaces:
            self.check([(f"color({space} none 0 0)", "#000000")])
        for space in spaces + "lab lch oklab oklch hsl hwb".split():
            self.check([(f"color-mix(in {space}, red, red)", "#ff0000")])
        for method in ("shorter", "increasing", "decreasing", "longer"):
            want = "#00ffff" if method == "longer" else "#ff0000"
            self.check([(f"color-mix(in hsl {method} hue, red, red)", want)])
        for fn, channels in (("rgb", "r g b"), ("hsl", "h s l"), ("hwb", "h w b"),
                             ("lab", "l a b"), ("lch", "l c h"), ("oklab", "l a b"),
                             ("oklch", "l c h"), ("color", "srgb r g b")):
            self.check([(f"{fn}(from red {channels})", "#ff0000")])
            if fn != "color":
                self.check([(f"{fn}(none none none)", "#ff0000" if fn == "hwb" else "#000000")])
        self.check([
            ("red", "#ff0000"), ("#0f0", "#00ff00"), ("transparent", None), ("currentcolor", None),
            ("rgb(calc(255) 0 0)", "#ff0000"), ("hsl(calc(120) 100% 50%)", "#00ff00"),
            ("hwb(calc(240) 0% 0%)", "#0000ff"), ("lab(50% 32% -24%)", "#a55bab"),
            ("color-mix(red, red)", "#ff0000"),
            ("color-mix(in srgb, red, green, blue)", "#552b55"),
            ("color-mix(in srgb, color-mix(in srgb, red, red), blue)", "#800080"),
        ])
        self.assertEqual(css_color("color-mix(in srgb, currentcolor, blue)", current_color="#ff0000"),
                         "#800080")
