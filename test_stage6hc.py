"""段6hc　絶対 hsl() / hsla() の calc() の回帰。期待値は標準ライブラリの colorsys による独立検算。"""

import colorsys
import unittest

from kagami import css_color, layout


def expected(hue, sat, light, alpha=1.0):
    rgb = colorsys.hls_to_rgb((hue % 360) / 360, light / 100, sat / 100)
    text = "#" + "".join(f"{max(0, min(255, round(round(v * 255, 9)))):02x}" for v in rgb)
    return text if alpha == 1.0 else (text, alpha)


class AbsoluteHslCalcTests(unittest.TestCase):
    def check(self, cases):
        for value, want in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(value), want)

    def test_stage6hk_calc(self):
        # 段6hk: 旧無効例を、百分率換算・最外層の処理を手計算した式と比較。
        for expr, reference in (
            ("hsl(120 calc(50 + 50%) 50%)", "hsl(120 100 50%)"),
            ("hsl(120 100% 50% / calc(1 + 1%))", "hsl(120 100% 50% / 1)"),
            ("hsl(calc(1e999) 100% 50%)", "hsl(0 100% 50%)"),
            ("hsl(calc(1e308 * 10) 100% 50%)", "hsl(0 100% 50%)"),
            ("hsl(calc(1 / 0) 100% 50%)", "hsl(0 100% 50%)"),
            ("hsl(calc(NaN) 100% 50%)", "hsl(0 100% 50%)"),
        ):
            with self.subTest(expr=expr):
                expected = css_color(reference, "#ff0000")
                self.assertIsNotNone(expected)
                self.assertEqual(css_color(expr, "#ff0000"), expected)

    def test_hue(self):
        self.check([
            ("hsl(calc(360 / 3) 100% 50%)", expected(120, 100, 50)),
            ("HSL(CALC(120DEG) 100% 50%)", expected(120, 100, 50)),
            ("hsl(calc(0.5turn) 100% 50%)", expected(180, 100, 50)),
            ("hsl(calc(100grad + 30deg) 100% 50%)", expected(120, 100, 50)),
            ("hsl(calc(-240) 100% 50%)", expected(120, 100, 50)),
            ("hsl(calc(360 * 3 + 240) 100% 50%)", expected(240, 100, 50)),
            ("hsl(calc(calc(60) * 2) 100% 50%)", expected(120, 100, 50)),
        ])

    def test_saturation_and_lightness(self):
        self.check([
            ("hsl(240 calc(100% - 25%) calc(22% * 2))", expected(240, 75, 44)),
            # 数値の calc() は 100 = 100%。百分率と数値の位置をまたぐ混在も可。
            ("hsl(240 calc(150 / 2) 44%)", expected(240, 75, 44)),
            ("hsl(240 calc(75%) calc(44))", expected(240, 75, 44)),
            ("hsl(calc(240) 50% none)", expected(240, 50, 0)),
            ("hsl(none calc(50%) calc(50%))", expected(0, 50, 50)),
            # 範囲外は直値と同じく [0, 100] に切り詰める。
            ("hsl(240 calc(150%) 50%)", css_color("hsl(240 150% 50%)")),
            ("hsl(240 calc(-10) 50%)", expected(240, 0, 50)),
            ("hsl(240 50% calc(200%))", expected(240, 50, 100)),
            ("hsl(240 50% calc(0% - 5%))", expected(240, 50, 0)),
        ])

    def test_alpha(self):
        self.check([
            ("hsl(240 100% 50% / calc(1 / 2))", expected(240, 100, 50, 0.5)),
            ("hsl(240 100% 50% / calc(25% * 2))", expected(240, 100, 50, 0.5)),
            ("hsl(240 100% 50% / calc(3))", expected(240, 100, 50)),
            ("hsl(240 100% 50% / calc(-1))", expected(240, 100, 50, 0.0)),
            ("hsla(240, 100%, 50%, calc(50%))", expected(240, 100, 50, 0.5)),
            ("hsl(240 100% calc(50%)/calc(0.5))", expected(240, 100, 50, 0.5)),
        ])

    def test_legacy_syntax(self):
        self.check([
            ("hsl(calc(120), 100%, 50%)", expected(120, 100, 50)),
            ("hsl(calc(0.25turn), calc(100%), calc(100% / 2))", expected(90, 100, 50)),
            ("hsla(120, calc(100%), 50%, calc(0.5))", expected(120, 100, 50, 0.5)),
            # 旧文法の彩度・明度は百分率だけ。none も使えない。
            ("hsl(120, calc(100), 50%)", None),
            ("hsl(120, 100%, calc(50))", None),
            ("hsl(calc(120), none, 50%)", None),
            ("hsl(calc(120), 100%, 50% / calc(0.5))", None),
        ])

    def test_as_input_of_other_syntax(self):
        calc = "hsl(calc(120) calc(100%) calc(25%))"
        self.check([
            (f"color-mix(in srgb, {calc}, blue)", css_color("color-mix(in srgb, hsl(120 100% 25%), blue)")),
            (f"color-mix(in hsl, {calc}, hsl(calc(240) 100% 50%) 25%)",
             css_color("color-mix(in hsl, hsl(120 100% 25%), hsl(240 100% 50%) 25%)")),
            (f"color-mix(in oklch, color-mix(in srgb, {calc}, white), red)",
             css_color("color-mix(in oklch, color-mix(in srgb, hsl(120 100% 25%), white), red)")),
            (f"color-mix(in srgb, {calc}, red, blue)",
             css_color("color-mix(in srgb, hsl(120 100% 25%), red, blue)")),
            (f"rgb(from {calc} r g b)", css_color("rgb(from hsl(120 100% 25%) r g b)")),
            (f"hsl(from {calc} h s calc(l * 2))", expected(120, 100, 50)),
            # 起源色・混合入力へ渡る前に直値と同じ範囲へそろえる。
            ("hsl(from hsl(120 calc(150%) calc(50%)) h calc(s - 50) l)", expected(120, 50, 50)),
            ("color-mix(in srgb, hsl(120 calc(150%) 50%), red)",
             css_color("color-mix(in srgb, hsl(120 100% 50%), red)")),
            # 欠落は欠落のまま、color-mix() で相手の成分を引き継ぐ。
            ("color-mix(in hsl, hsl(none calc(50%) 50%), red)",
             css_color("color-mix(in hsl, hsl(none 50% 50%), red)")),
        ])

    def test_compositing(self):
        table = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:{}">A</td><td style="background-color:{}">B</td>'
            '<td style="background-color:{};color:{};border:1px solid {}">C</td></tr></table>'
        )
        repro = table.format(
            "hsl(calc(360 / 3) 100% 50%)", "hsl(120 calc(100% - 20%) calc(25% * 2) / calc(1 / 2))",
            "hsl(calc(120), 100%, 50%)", "hsla(240, 100%, 50%, calc(50%))", "hsl(calc(0.5turn) 100% 50%)")
        ref = table.format("#00ff00", "rgba(26,230,26,0.5)", "#00ff00", "rgba(0,0,255,0.5)", "#00ffff")
        self.assertEqual(layout(repro.encode(), 320, 100), layout(ref.encode(), 320, 100))
        composite = (
            '<table style="background-color:yellow"><col style="background-color:{}">'
            '<tr><td style="background-color:{};opacity:.5">A</td></tr></table>'
        )
        self.assertEqual(
            layout(composite.format("hsl(calc(240) 100% 50%)", "hsl(0 100% 50% / calc(40%))").encode(), 320, 100),
            layout(composite.format("blue", "rgba(255,0,0,0.4)").encode(), 320, 100))

    def test_limits(self):
        # MAX_CALC_DEPTH = 8（外側の calc( の内側に8段まで）、MAX_CALC_TOKENS = 64。
        self.assertIsNotNone(css_color(f"hsl({'calc(' * 9}1{')' * 9} 50% 50%)"))
        self.assertIsNone(css_color(f"hsl({'calc(' * 10}1{')' * 10} 50% 50%)"))
        self.assertIsNotNone(css_color(f"hsl(calc({'1 + ' * 31}1) 50% 50%)"))
        self.assertIsNone(css_color(f"hsl(calc({'1 + ' * 32}1) 50% 50%)"))
        value = "hsl(calc(120) 100% 50%)"
        for _ in range(8):
            value = f"hsl(from {value} h s l)"
        self.assertEqual(css_color(value), "#00ff00")
        for _ in range(3000):
            value = f"hsl(from {value} h s l)"
        self.assertIsNone(css_color(value))

    def test_invalid_declarations_ignored(self):
        for bad in (
            "hsl(h s l)", "hsl(calc(h) 100% 50%)", "hsl(120 calc(s) 50%)", "hsl(120 100% 50% / calc(alpha))",
            "hsl(calc(120 + 30deg) 100% 50%)",
            "hsl(calc(50%) 100% 50%)", "hsl(120 calc(90deg) 50%)", "hsl(120 100% 50% / calc(1deg))",
            "hsl(calc(1px) 100% 50%)",
            "hsl(calc(1 100% 50%)", "hsl(calc(1)) 100% 50%)",
            "hsl(calc() 100% 50%)", "hsl(calc(1) 100%)", "hsl(calc(1) 100% 50% 1)", "hsl(calc(1), 100%)",
            "hsl(calc(1) 100% 50% / calc(1) calc(1))", "hsl(calc(1),, 100%, 50%)", "hsl(progress(1, 0, 1) 100% 50%)",
            "hwba(calc(120) 0% 0%)", "lab(calc(50deg) 0 0)", "lch(calc(l) 0 0)", "oklab(calc(l) 0 0)",
            "oklch(calc(l) 0 0)", "color(srgb calc(r) 0 0)", "unsupported-color(hsl(calc(1) 1% 1%), red)",
            "color(--custom calc(1) 0 0)",
        ):
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))
        html = '<p style="background-color:red;background-color:hsl(calc(1px) 1% 1%)">A</p>'
        self.assertEqual(layout(html.encode(), 320, 100),
                         layout(b'<p style="background-color:red">A</p>', 320, 100))

    def test_existing_syntaxes_unchanged(self):
        self.check([
            ("hsl(480 150% 50%)", "#00ff00"),
            ("hsl(120 -10% 50%)", "#808080"),
            ("hsl(120 50 50)", "#40bf40"),
            ("hsl(120, 50, 50)", None),
            ("hsl(120deg, 100%, 25%, 150%)", "#008000"),
            ("rgb(calc(255) 0 0)", "#ff0000"),
            ("hsl(from red calc(h) s l)", "#ff0000"),
            ("currentcolor", None),
        ])


if __name__ == "__main__":
    unittest.main()
