"""段6hd　絶対 hwb() の色相・白み・黒み・アルファの calc() の回帰。期待値は colorsys.hsv_to_rgb による独立検算。"""

import colorsys
import math
import unittest

from kagami import css_color, layout


def expected_hwb(hue, white, black, alpha=1.0):
    w, b = white / 100.0, black / 100.0
    if w + b >= 1.0:
        gray = w / (w + b)
        rgb = (gray, gray, gray)
    else:
        base = colorsys.hsv_to_rgb((hue % 360.0) / 360.0, 1.0, 1.0)
        scale = 1.0 - w - b
        rgb = tuple(c * scale + w for c in base)
    text = "#" + "".join(f"{max(0, min(255, int(round(max(0.0, min(1.0, v)) * 255, 9) + 0.5))):02x}" for v in rgb)
    return text if alpha == 1.0 else (text, alpha)


class AbsoluteHwbCalcTests(unittest.TestCase):
    def check(self, cases):
        for value, want in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(value), want)

    def test_stage6hk_calc(self):
        # 段6hk: 旧無効例を、百分率換算・最外層の処理を手計算した式と比較。
        for expr, reference in (
            ("hwb(120 calc(10 + 10%) 0%)", "hwb(120 20 0%)"),
            ("hwb(120 0% 0% / calc(1 + 1%))", "hwb(120 0% 0% / 1)"),
            ("hwb(calc(1e999) 0% 0%)", "hwb(0 0% 0%)"),
            ("hwb(calc(1e308 * 10) 0% 0%)", "hwb(0 0% 0%)"),
            ("hwb(calc(1 / 0) 0% 0%)", "hwb(0 0% 0%)"),
            ("hwb(calc(NaN) 0% 0%)", "hwb(0 0% 0%)"),
        ):
            with self.subTest(expr=expr):
                expected = css_color(reference, "#ff0000")
                self.assertIsNotNone(expected)
                self.assertEqual(css_color(expr, "#ff0000"), expected)

    def test_hue(self):
        self.check([
            ("hwb(calc(360 / 3) 0% 0%)", expected_hwb(120, 0, 0)),
            ("HWB(CALC(120DEG) 0% 0%)", expected_hwb(120, 0, 0)),
            ("hwb(calc(0.5turn) 0% 0%)", expected_hwb(180, 0, 0)),
            ("hwb(calc(100grad + 30deg) 0% 0%)", expected_hwb(120, 0, 0)),
            (f"hwb(calc({math.pi}rad) 0% 0%)", expected_hwb(180, 0, 0)),
            ("hwb(calc(-240) 0% 0%)", expected_hwb(120, 0, 0)),
            ("hwb(calc(360 * 3 + 240) 0% 0%)", expected_hwb(240, 0, 0)),
            ("hwb(calc(-1e-17) 0% 0%)", expected_hwb(0, 0, 0)),
            ("hwb(calc(calc(60) * 2) 0% 0%)", expected_hwb(120, 0, 0)),
        ])

    def test_whiteness_and_blackness(self):
        self.check([
            ("hwb(120 calc(0% + 10%) calc(10% * 2))", expected_hwb(120, 10, 20)),
            # 数値の calc() は 100 = 100%。百分率と数値の位置をまたぐ混在も可。
            ("hwb(120 calc(20 / 2) 20%)", expected_hwb(120, 10, 20)),
            ("hwb(120 calc(10%) calc(20))", expected_hwb(120, 10, 20)),
            ("hwb(calc(120) 10% none)", expected_hwb(120, 10, 0)),
            ("hwb(none calc(20%) calc(30%))", expected_hwb(0, 20, 30)),
            # W + B >= 100% の無彩色化（W / (W + B)）。
            ("hwb(120 calc(50%) calc(50%))", expected_hwb(120, 50, 50)),
            ("hwb(120 calc(60%) calc(60%))", expected_hwb(120, 60, 60)),
            ("hwb(120 calc(75) calc(25))", expected_hwb(120, 75, 25)),
            # 範囲外（負値・100 超）は変換前に切り詰めず、最終 sRGB で [0, 1] に切り詰める。
            ("hwb(120 calc(-10%) calc(0%))", expected_hwb(120, -10, 0)),
            ("hwb(120 calc(120%) calc(0%))", expected_hwb(120, 120, 0)),
            ("hwb(120 calc(-50%) calc(150%))", expected_hwb(120, -50, 150)),
            ("hwb(120 calc(150%) calc(-50%))", expected_hwb(120, 150, -50)),
        ])

    def test_alpha(self):
        self.check([
            ("hwb(120 calc(0% + 10%) calc(10% * 2) / calc(1 / 2))", expected_hwb(120, 10, 20, 0.5)),
            ("hwb(calc(240) 0% 0% / calc(100%))", expected_hwb(240, 0, 0)),
            ("hwb(240 0% 0% / calc(25% * 2))", expected_hwb(240, 0, 0, 0.5)),
            ("hwb(240 0% 0% / calc(3))", expected_hwb(240, 0, 0)),
            ("hwb(240 0% 0% / calc(-1))", expected_hwb(240, 0, 0, 0.0)),
            ("hwb(240 0% 0% / calc(150%))", expected_hwb(240, 0, 0)),
            ("hwb(240 0% 0% / calc(-50%))", expected_hwb(240, 0, 0, 0.0)),
            ("hwb(240 0% calc(0%)/calc(0.5))", expected_hwb(240, 0, 0, 0.5)),
            ("hwb(240 0% 0% / none)", expected_hwb(240, 0, 0, 0.0)),
        ])

    def test_as_input_of_other_syntax(self):
        calc = "hwb(calc(120) calc(10%) calc(20%))"
        self.check([
            (f"color-mix(in srgb, {calc}, blue)", css_color("color-mix(in srgb, hwb(120 10% 20%), blue)")),
            (f"color-mix(in hwb, {calc}, hwb(calc(240) 0% 0%) 25%)",
             css_color("color-mix(in hwb, hwb(120 10% 20%), hwb(240 0% 0%) 25%)")),
            (f"color-mix(in oklch, color-mix(in srgb, {calc}, white), red)",
             css_color("color-mix(in oklch, color-mix(in srgb, hwb(120 10% 20%), white), red)")),
            (f"color-mix(in srgb, {calc}, red, blue)",
             css_color("color-mix(in srgb, hwb(120 10% 20%), red, blue)")),
            (f"rgb(from {calc} r g b)", css_color("rgb(from hwb(120 10% 20%) r g b)")),
            (f"hwb(from {calc} h calc(w + 10) b)", expected_hwb(120, 20, 20)),
            # 範囲外の白み・黒みは計算値で切り詰めず、相対色・color-mix() へ渡る。
            ("hwb(from hwb(120 calc(-10%) 0%) h calc(w + 20) b)", expected_hwb(120, 10, 0)),
            ("hwb(from hwb(120 calc(120%) 0%) h calc(w - 50) b)", expected_hwb(120, 70, 0)),
            ("color-mix(in hwb, hwb(120 calc(-20%) 0%), hwb(120 calc(40%) 0%))", expected_hwb(120, 10, 0)),
            # W+B>=100% は同一空間 hwb では明示色相を保持し、異空間変換では無彩色化する。
            ("color-mix(in hwb, hwb(120 calc(60%) calc(60%)), hwb(240 0% 0%))",
             css_color("color-mix(in hwb, hwb(120 60% 60%), hwb(240 0% 0%))")),
            ("color-mix(in srgb, hwb(120 calc(60%) calc(60%)), red)",
             css_color("color-mix(in srgb, hwb(120 60% 60%), red)")),
            # 欠落は欠落のまま、color-mix() で相手の成分を引き継ぐ。
            ("color-mix(in hwb, hwb(none calc(20%) 0%), red)",
             css_color("color-mix(in hwb, hwb(none 20% 0%), red)")),
        ])

    def test_compositing_and_minimal_repro(self):
        repro = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:hwb(calc(360 / 3) 0% 0%)">A</td>'
            '<td style="background-color:hwb(120 calc(0% + 10%) calc(10% * 2) / calc(1 / 2))">B</td>'
            '<td style="color:hwb(calc(240) 0% 0% / calc(100%));'
            'border:1px solid hwb(calc(0.5turn) 0% 0%)">C</td></tr></table>'
        )
        ref = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:#00ff00">A</td>'
            '<td style="background-color:rgba(26,204,26,0.5)">B</td>'
            '<td style="color:#0000ff;border:1px solid #00ffff">C</td></tr></table>'
        )
        self.assertEqual(layout(repro.encode(), 320, 100), layout(ref.encode(), 320, 100))

        composite = (
            '<table style="background-color:yellow"><col style="background-color:{}">'
            '<tr><td style="background-color:{};opacity:.5">A</td></tr></table>'
        )
        self.assertEqual(
            layout(composite.format("hwb(calc(240) 0% 0%)", "hwb(0 0% 0% / calc(40%))").encode(), 320, 100),
            layout(composite.format("blue", "rgba(255,0,0,0.4)").encode(), 320, 100),
        )

    def test_limits(self):
        # MAX_CALC_DEPTH = 8（外側の calc( の内側に8段まで）、MAX_CALC_TOKENS = 64。
        self.assertIsNotNone(css_color(f"hwb({'calc(' * 9}1{')' * 9} 0% 0%)"))
        self.assertIsNone(css_color(f"hwb({'calc(' * 10}1{')' * 10} 0% 0%)"))
        self.assertIsNotNone(css_color(f"hwb(calc({'1 + ' * 31}1) 0% 0%)"))
        self.assertIsNone(css_color(f"hwb(calc({'1 + ' * 32}1) 0% 0%)"))
        value = "hwb(calc(120) 0% 0%)"
        for _ in range(8):
            value = f"hwb(from {value} h w b)"
        self.assertEqual(css_color(value), "#00ff00")
        value = f"hwb(from {value} h w b)"
        self.assertIsNone(css_color(value))

    def test_invalid_declarations_ignored(self):
        for bad in (
            # 成分キーワード
            "hwb(h w b)", "hwb(calc(h) 0% 0%)", "hwb(120 calc(w) 0%)",
            "hwb(120 0% calc(b))", "hwb(120 0% 0% / calc(alpha))",
            # hwba()・カンマ区切り
            "hwba(120 0% 0%)", "hwba(calc(120) 0% 0% / calc(0.5))",
            "hwb(calc(120), 0%, 0%)", "hwb(120, calc(0%), 0%)", "hwb(calc(120), 0%, 0%, calc(0.5))",
            # calc() 内の型の混在・不正な型
            "hwb(calc(120 + 30deg) 0% 0%)",
            "hwb(calc(50%) 0% 0%)",
            "hwb(120 calc(90deg) 0%)", "hwb(120 0% calc(1turn))", "hwb(120 0% 0% / calc(1deg))",
            # 未知の単位・括弧不整合・成分不足/過剰
            "hwb(calc(1px) 0% 0%)",
            "hwb(calc(1 0% 0%)", "hwb(calc(1)) 0% 0%)", "hwb(calc() 0% 0%)",
            "hwb(calc(1) 0%)", "hwb(calc(1) 0% 0% 1)", "hwb(calc(1) 0% 0% / )",
            "hwb(calc(1) 0% 0% / calc(1) calc(1))", "hwb(progress(1, 0, 1) 0% 0%)",
            # 未対応の他色関数の絶対形 calc()・unsupported-color()・カスタム色空間
            "lab(calc(50deg) 0 0)", "lch(calc(l) 0 0)", "oklab(calc(l) 0 0)",
            "oklch(calc(l) 0 0)", "color(srgb calc(r) 0 0)",
            "unsupported-color(hwb(calc(120) 0% 0%), red)", "color(--custom calc(1) 0 0)",
        ):
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))
        html = '<p style="background-color:red;background-color:hwb(calc(1px) 0% 0%)">A</p>'
        self.assertEqual(
            layout(html.encode(), 320, 100),
            layout(b'<p style="background-color:red">A</p>', 320, 100),
        )

    def test_existing_syntaxes_unchanged(self):
        self.check([
            ("red", "#ff0000"),
            ("#00ff00", "#00ff00"),
            ("#00ff0080", ("#00ff00", 128 / 255)),
            ("rgb(255 0 0)", "#ff0000"),
            ("hsl(120 100% 50%)", "#00ff00"),
            ("hwb(120 0% 0%)", "#00ff00"),
            ("hwb(120 10 20 / 50%)", ("#1acc1a", 0.5)),
            ("hwb(none 0% 0%)", "#ff0000"),
            ("lab(100% 0 0)", "#ffffff"),
            ("lch(100% 0 0)", "#ffffff"),
            ("oklab(100% 0 0)", "#ffffff"),
            ("oklch(100% 0 0)", "#ffffff"),
            ("color(srgb 1 0 0)", "#ff0000"),
            ("color(display-p3 1 1 1)", "#ffffff"),
            ("color-mix(in srgb, red, blue)", "#800080"),
            ("color-mix(red, blue)", css_color("color-mix(in oklab, red, blue)")),
            ("color-mix(in hsl longer hue, red, red)", "#00ffff"),
            ("color-mix(in srgb, red, green, blue)", "#552b55"),
            ("rgb(from red r g b)", "#ff0000"),
            ("hsl(from red calc(h + 120) s l)", "#00ff00"),
            ("hwb(from red calc(h + 120) w b)", "#00ff00"),
            ("color(from red srgb r g b)", "#ff0000"),
            ("rgb(calc(255) 0 0)", "#ff0000"),
            ("hsl(calc(120) 100% 50%)", "#00ff00"),
            ("transparent", None),
            ("currentcolor", None),
        ])


if __name__ == "__main__":
    unittest.main()
