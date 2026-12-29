"""段6hg　絶対 oklab() の calc() の回帰。期待値は LMS→線形 sRGB 直接行列（kagami.py の XYZ 経由とは別の式）による独立検算。"""

import unittest

from kagami import css_color, layout


def expected(light, a_axis, b_axis, alpha=1.0):
    def byte(v):
        v = min(1.0, max(0.0, v))
        return round(255 * (12.92 * v if v <= 0.0031308 else 1.055 * v ** (1.0 / 2.4) - 0.055))

    light = min(1.0, max(0.0, light))
    l_nl = light + 0.3963377774 * a_axis + 0.2158037573 * b_axis
    m_nl = light - 0.1055613458 * a_axis - 0.0638541728 * b_axis
    s_nl = light - 0.0894841775 * a_axis - 1.2914855480 * b_axis
    l_c, m_c, s_c = l_nl ** 3, m_nl ** 3, s_nl ** 3
    rgb = (
        +4.0767416621 * l_c - 3.3077115913 * m_c + 0.2309699292 * s_c,
        -1.2684380046 * l_c + 2.6097574011 * m_c - 0.3413193965 * s_c,
        -0.0041960863 * l_c - 0.7034186147 * m_c + 1.7076147010 * s_c,
    )
    text = "#" + "".join(f"{byte(v):02x}" for v in rgb)
    return text if alpha == 1.0 else (text, alpha)


class AbsoluteOklabCalcTests(unittest.TestCase):
    def check(self, cases):
        for value, want in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(value), want)

    def test_stage6hk_calc(self):
        # 段6hk: 旧無効例を、百分率換算・最外層の処理を手計算した式と比較。
        for expr, reference in (
            ("oklab(calc(0.5 + 10%) 0 0)", "oklab(.6 0 0)"),
            ("oklab(0.5 calc(0.1 + 10%) 0)", "oklab(0.5 .14 0)"),
            ("oklab(0.5 0 0 / calc(0.5 + 10%))", "oklab(0.5 0 0 / .6)"),
            ("oklab(calc(1e999) 0 0)", "oklab(1 0 0)"),
            ("oklab(calc(1 / 0) 0 0)", "oklab(1 0 0)"),
            ("oklab(calc(NaN) 0 0)", "oklab(0 0 0)"),
            ("oklab(calc(1e308 * 10) 0 0)", "oklab(1 0 0)"),
            ("oklab(0.5 calc(1e308 * 10) 0)", "oklab(0.5 3.4028234663852886e38 0)"),
        ):
            with self.subTest(expr=expr):
                expected = css_color(reference, "#ff0000")
                self.assertIsNotNone(expected)
                self.assertEqual(css_color(expr, "#ff0000"), expected)

    def test_lightness_and_ab(self):
        base = expected(0.5, 0.2, -0.1)
        self.check([
            ("oklab(calc(100% / 2) calc(0.1 + 0.1) calc(-0.1))", base),
            ("OKLAB(CALC(calc(1.5) - 1) CALC(50%) CALC(-25%))", base),
            # a・b の ±100% は ±0.4。
            ("oklab(calc(50%) calc(20% + 30%) calc(-50% / 2))", base),
            ("oklab(calc(0.5) 0 0 / calc(100%))", expected(0.5, 0.0, 0.0)),
            ("oklab(calc(75%) calc(0%) calc(0%))", expected(0.75, 0.0, 0.0)),
            # none との混在（直接描画では 0 扱い）。
            ("oklab(calc(50%) 0.2 none)", expected(0.5, 0.2, 0.0)),
            ("oklab(none calc(0.2) -0.1)", expected(0.0, 0.2, -0.1)),
            ("oklab(calc(50%) none calc(-25%))", expected(0.5, 0.0, -0.1)),
            # 明度の範囲外は [0, 1] に切り詰める。
            ("oklab(calc(-0.2) 0 0)", "#000000"),
            ("oklab(calc(-20%) 0 0)", "#000000"),
            ("oklab(calc(1.2) 0 0)", "#ffffff"),
            ("oklab(calc(120%) 0 0)", "#ffffff"),
            ("oklab(calc(-10%) calc(0.1) calc(-0.05))", expected(0.0, 0.1, -0.05)),
            ("oklab(calc(150%) calc(0.1) calc(-0.05))", expected(1.0, 0.1, -0.05)),
            # a・b に上下限はなく、大きな値・負値も最終 sRGB で切り詰める。
            ("oklab(0.5 calc(200%) calc(-200%))", expected(0.5, 0.8, -0.8)),
            ("oklab(0.5 calc(1.0) calc(-1.0))", expected(0.5, 1.0, -1.0)),
        ])
        # 極端な有限値でもオーバーフローせず直値と同じ結果になる。
        self.assertEqual(css_color("oklab(0.5 calc(1e200) 0)"), css_color("oklab(0.5 1e200 0)"))
        self.assertEqual(css_color("oklab(0.5 0 calc(-1e200))"), css_color("oklab(0.5 0 -1e200)"))

    def test_alpha(self):
        self.check([
            ("oklab(50% 0.2 -0.1 / calc(1 / 2))", expected(0.5, 0.2, -0.1, 0.5)),
            ("oklab(0.5 0.2 -0.1 / calc(20% * 2))", expected(0.5, 0.2, -0.1, 0.4)),
            ("oklab(0.5 0.2 -0.1/calc(150%))", expected(0.5, 0.2, -0.1)),
            ("oklab(0.5 0.2 -0.1 / calc(-0.5))", expected(0.5, 0.2, -0.1, 0.0)),
            ("oklab(calc(50%) calc(0.2) calc(-0.1) / none)", expected(0.5, 0.2, -0.1, 0.0)),
        ])

    def test_as_input_of_other_syntax(self):
        calc, plain = "oklab(calc(100% / 2) calc(50%) calc(-25%))", "oklab(0.5 0.2 -0.1)"
        for wrap in (
            "color-mix(in oklab, {}, red)",
            "color-mix(in srgb, {}, blue 25%)",
            "color-mix(in lch, {}, red, blue)",
            "color-mix(in srgb, color-mix(in oklab, {}, white), red)",
            "color-mix({}, white)",
            "rgb(from {} r g b)",
            "lab(from {} l a b)",
            "oklab(from {} calc(l / 2) a b)",
            "oklch(from {} l c h)",
        ):
            with self.subTest(wrap=wrap):
                self.assertEqual(css_color(wrap.format(calc)), css_color(wrap.format(plain)))
        # 明度は起源色・混合入力へ渡る前に [0, 1] へ切り詰め、a・b は範囲外も切り詰めず保持する。
        self.check([
            ("oklab(from oklab(calc(1.5) 0.2 -0.1) calc(l / 2) a b)", expected(0.5, 0.2, -0.1)),
            ("oklab(from oklab(calc(-0.5) 0.2 -0.1) calc(l + 0.5) a b)", expected(0.5, 0.2, -0.1)),
            ("oklab(from oklab(0.5 calc(0.8) calc(-0.8)) l calc(a / 4) calc(b / 4))", expected(0.5, 0.2, -0.2)),
            ("color-mix(in oklab, oklab(calc(2) 0 0), oklab(0 0 0))", css_color("color-mix(in oklab, oklab(1 0 0), oklab(0 0 0))")),
            ("color-mix(in oklab, oklab(0.5 calc(0.8) 0), oklab(0.5 calc(-0.4) 0))", expected(0.5, 0.2, 0.0)),
            # 欠落は欠落のまま、color-mix() で相手の成分を引き継ぐ。
            ("color-mix(in oklab, oklab(calc(50%) calc(0.2) none), oklab(0.5 0.2 -0.1))", expected(0.5, 0.2, -0.1)),
        ])

    def test_compositing(self):
        table = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:{}">A</td><td style="background-color:{}">B</td>'
            '<td style="color:{};border:1px solid {}">C</td></tr></table>'
        )
        repro = table.format(
            "oklab(calc(100% / 2) calc(0.1 + 0.1) calc(-0.1))",
            "oklab(50% 0.2 -0.1 / calc(1 / 2))",
            "oklab(calc(0.5) 0 0 / calc(100%))",
            "oklab(calc(75%) calc(0%) calc(0%))",
        )
        ref = table.format("oklab(50% 0.2 -0.1)", "oklab(50% 0.2 -0.1 / 0.5)", "oklab(0.5 0 0)", "oklab(75% 0 0)")
        self.assertEqual(layout(repro.encode(), 320, 100), layout(ref.encode(), 320, 100))

        composite = (
            '<table style="background-color:yellow"><col style="background-color:{}">'
            '<tr><td style="background-color:{};opacity:0.5">A</td></tr></table>'
        )
        self.assertEqual(
            layout(composite.format("oklab(calc(50%) 0.2 -0.1)", "oklab(0.5 0.2 -0.1 / calc(40%))").encode(), 320, 100),
            layout(composite.format("oklab(50% 0.2 -0.1)", "oklab(0.5 0.2 -0.1 / 0.4)").encode(), 320, 100),
        )

    def test_limits(self):
        self.assertIsNotNone(css_color(f"oklab({'calc(' * 9}0.5{')' * 9} 0 0)"))
        self.assertIsNone(css_color(f"oklab({'calc(' * 10}0.5{')' * 10} 0 0)"))
        self.assertIsNotNone(css_color(f"oklab(calc({'0.01 + ' * 31}0.01) 0 0)"))
        self.assertIsNone(css_color(f"oklab(calc({'0.01 + ' * 32}0.01) 0 0)"))
        value = "oklab(calc(0.5) 0.2 -0.1)"
        for _ in range(8):
            value = f"oklab(from {value} l a b)"
        self.assertEqual(css_color(value), expected(0.5, 0.2, -0.1))
        for _ in range(3000):
            value = f"oklab(from {value} l a b)"
        self.assertIsNone(css_color(value))

    def test_invalid_declarations_ignored(self):
        for bad in (
            "oklab(l a b)", "oklab(calc(l) 0 0)", "oklab(0.5 calc(a) 0)", "oklab(0.5 0 calc(b))",
            "oklab(0.5 0 0 / calc(alpha))",
            "oklaba(0.5 0.2 -0.1)", "oklaba(calc(0.5) 0 0)",
            "oklab(0.5, 0.2, -0.1)", "oklab(calc(0.5), 0.2, -0.1)",
            "oklab(calc(0.5) 0.2)", "oklab(calc(0.5) 0.2 -0.1 1)",
            "oklab(calc(0.5) 0.2 -0.1 /)", "oklab(calc(0.5) 0.2 -0.1 / calc(1) calc(1))",
            "oklab(calc(0.5) 0.2 -0.1 / 1 / 1)",
            # 角度・未知の単位は無効。
            "oklab(calc(1deg) 0 0)", "oklab(0.5 calc(1deg) 0)", "oklab(0.5 0 calc(0.5turn))",
            "oklab(0.5 0 0 / calc(1rad))", "oklab(calc(1px) 0 0)", "oklab(0.5 calc(1em) 0)",
            # 括弧不整合・空・未対応関数。
            "oklab(calc(0.5 0 0)", "oklab(calc(0.5)) 0 0)", "oklab(calc() 0 0)", "oklab(progress(1, 0, 1) 0 0)",
            # 他色関数の未対応絶対形 calc()・unsupported-color()・カスタム色空間。
            "oklch(calc(l) 0 0)", "color(srgb calc(r) 0 0)",
            "unsupported-color(oklab(calc(0.5) 0 0), red)", "color(--custom calc(1) 0 0)",
        ):
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))
        html = '<p style="background-color:red;background-color:oklab(calc(1px) 0 0)">A</p>'
        self.assertEqual(
            layout(html.encode(), 320, 100),
            layout(b'<p style="background-color:red">A</p>', 320, 100),
        )

    def test_existing_syntaxes_unchanged(self):
        self.check([
            ("red", "#ff0000"),
            ("#123456", "#123456"),
            ("rgb(calc(255) 0 0)", "#ff0000"),
            ("hsl(calc(120) 100% 50%)", "#00ff00"),
            ("hwb(calc(240) 0% 0%)", "#0000ff"),
            ("lab(calc(50) 0 0)", css_color("lab(50 0 0)")),
            ("lch(calc(50) 40 180)", css_color("lch(50 40 180)")),
            ("oklab(50% 0.2 -0.1)", expected(0.5, 0.2, -0.1)),
            ("oklab(150% 0.2 -0.1)", expected(1.0, 0.2, -0.1)),
            ("oklch(50% 0.1 180)", css_color("oklch(0.5 0.1 180)")),
            ("color(srgb 1 0 0)", "#ff0000"),
            ("oklab(50% none none)", "#636363"),
            ("color-mix(in oklab, red, blue)", css_color("color-mix(red, blue)")),
            ("oklab(from red calc(l) a b)", "#ff0000"),
            ("transparent", None),
            ("currentcolor", None),
        ])


if __name__ == "__main__":
    unittest.main()
