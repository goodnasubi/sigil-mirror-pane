"""段6gw　lab() に相対色構文（from …）を追加する回帰試験。

CSS Color Module Level 5 §4.4・§4.5、CSS Color Module Level 4 §4.4・§9.3・§12.2・§19、
CSS Values and Units Module Level 4 §10.2 に従い、lab() の相対色構文、
成分キーワード l / a / b / alpha、百分率・数値の calc() 型検査、
欠落成分・範囲外 L や大きな a / b の扱い、
入れ子・color-mix() 連携・既存合成経路への接続を検証する。
"""

import unittest

from kagami import MAX_CALC_DEPTH, MAX_CALC_TOKENS, MAX_COLOR_MIX_DEPTH, CurrentColorMix, css_color, layout


class RelativeLabTests(unittest.TestCase):
    def assertColorAlmostEqual(self, actual, expected, places=9):
        if isinstance(expected, tuple):
            self.assertIsInstance(actual, tuple)
            self.assertEqual(actual[0], expected[0])
            self.assertAlmostEqual(actual[1], expected[1], places=places)
        else:
            self.assertEqual(actual, expected)

    def test_stage6hk_calc(self):
        # 段6hk: 旧無効例を、百分率換算・最外層の処理を手計算した式と比較。
        for expr, reference in (
            ("lab(from red calc(10 + 20%) a b)", "lab(from red 30 a b)"),
            ("lab(from red l calc(a + 10%) b)", "lab(from red l calc(a + 12.5) b)"),
            ("lab(from red calc(l / 0) a b)", "lab(from red 100 a b)"),
            ("lab(from red calc(1e400) a b)", "lab(from red 100 a b)"),
        ):
            with self.subTest(expr=expr):
                expected = css_color(reference, "#ff0000")
                self.assertIsNotNone(expected)
                self.assertEqual(css_color(expr, "#ff0000"), expected)

    def test_minimal_repro(self):
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:lab(from red l a b)">A</td>'
            '<td style="background-color:lab(from rgb(255 0 0) calc(l / 2) a b)">B</td>'
            '<td style="background-color:lab(from lab(50% 40 20 / 0.5) l 0 b);'
            'color:lab(from blue l a b / 50%);'
            'border:1px solid lab(from currentcolor l a b)">C</td>'
            '</tr></table>'
        )
        ref = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:#ff0000">A</td>'
            '<td style="background-color:#a60000">B</td>'
            '<td style="background-color:rgba(128,118,85,0.5);color:rgba(0,0,255,0.5);'
            'border:1px solid rgba(0,0,255,0.5)">C</td>'
            '</tr></table>'
        )
        self.assertEqual(layout(html.encode(), 400, 100), layout(ref.encode(), 400, 100))

    def test_channel_keywords_percentages_and_calc(self):
        cases = [
            ("lab(from red l a b)", "#ff0000"),
            ("LAB(FROM RED L A B)", "#ff0000"),
            ("lab(from rgb(255 0 0) calc(l / 2) a b)", "#a60000"),
            ("lab(from lab(50% 40 20 / 0.5) l 0 b)", ("#807655", 0.5)),
            ("lab(from lab(50% 40 20 / 0.5) l a b / alpha)", ("#b95857", 0.5)),
            ("lab(from lab(50% 40 20 / 0.5) l a b / 1)", "#b95857"),
            ("lab(from lab(50% 40 20 / 0.5) l a b / 20%)", ("#b95857", 0.2)),
            ("lab(from lab(50% 40 20 / 0.5) l a b / calc(alpha * 0.5))", ("#b95857", 0.25)),
            ("lab(from lab(50% 40 20 / 0.5) l a b / calc(alpha * 50%))", ("#b95857", 0.25)),
            ("lab(from blue l a b / none)", ("#0000ff", 0.0)),
            # 百分率換算（L: 100% = 100, a/b: ±100% = ±125）
            ("lab(from red 50% 40% -40%)", "#a753ce"),
            ("lab(from red 50% 100% -100%)", "#d600ff"),
            ("lab(from red calc(25% + 25%) calc(20% + 20%) calc(-20% * 2))", "#a753ce"),
            # 対応しない位置での成分キーワード使用
            ("lab(from lab(50% 40 20) a l b)", "#a83141"),
            ("lab(from lab(0.5 40 20) 50% 0 0 / l)", ("#777777", 0.5)),
            ("lab(from lab(50% 0 0 / 0.5) 50% 0 0 / alpha)", ("#777777", 0.5)),
            # 単項符号と入れ子 calc()
            ("lab(from lab(50% 40 20) calc(calc(l - 10) * 2) +40 -0)", "#ffa9c8"),
            # アルファの [0, 1] 切り詰め
            ("lab(from red l a b / 1.5)", "#ff0000"),
            ("lab(from red l a b / -0.5)", ("#ff0000", 0.0)),
        ]
        for expr, expected in cases:
            with self.subTest(expr=expr):
                self.assertColorAlmostEqual(css_color(expr), expected)

    def test_origin_color_formats_and_cross_nesting(self):
        cases = [
            ("lab(from #0f0 l a b)", "#00ff00"),
            ("lab(from #00ff0080 l a b)", ("#00ff00", 128 / 255.0)),
            ("lab(from rgb(0, 255, 0) l a b)", "#00ff00"),
            ("lab(from rgba(0, 0, 255, 0.5) l a b)", ("#0000ff", 0.5)),
            ("lab(from hsl(240 100% 50%) l a b)", "#0000ff"),
            ("lab(from hwb(240 0% 0%) l a b)", "#0000ff"),
            ("lab(from lab(53.585% 0 0) l a b)", "#808080"),
            ("lab(from lch(53.585% 0 0) l a b)", "#808080"),
            ("lab(from oklab(62.7955% 0.224863 0.125846) l a b)", "#ff0000"),
            ("lab(from oklch(62.7955% 0.257683 29.2339) l a b)", "#ff0000"),
            ("lab(from color(srgb 0 1 0) l a b)", "#00ff00"),
            ("lab(from color(display-p3 0 1 0) l a b)", "#00ff00"),
            ("lab(from color(xyz-d50 0.96430 1 0.82510) l a b)", "#ffffff"),
            ("lab(from transparent l a b)", ("#000000", 0.0)),
            ("lab(from color-mix(in lab, lab(100 0 0), lab(0 0 0)) l a b)", "#777777"),
            ("lab(from color-mix(in srgb, red, lime, blue) l a b)", "#555555"),
            ("lab(from rgb(from red 0 g 255 / 0.5) l a b)", ("#0000ff", 0.5)),
            ("lab(from hsl(from red calc(h + 120) s l / 0.5) l a b)", ("#00ff00", 0.5)),
            ("lab(from hwb(from red calc(h + 240) w b / 0.5) l a b)", ("#0000ff", 0.5)),
            ("rgb(from lab(from red l a b) r g b)", "#ff0000"),
            ("hsl(from lab(from lime l a b) h s l)", "#00ff00"),
            ("hwb(from lab(from blue l a b) h w b)", "#0000ff"),
            ("lab(from lab(from lab(50 40 20) calc(l + 30) a b) calc(l - 30) a b)", "#b95857"),
            ("color-mix(in srgb, lab(from red l a b), blue)", "#800080"),
            ("color-mix(in lab, lab(from white l a b), lab(0 0 0))", "#777777"),
        ]
        for expr, expected in cases:
            with self.subTest(expr=expr):
                self.assertColorAlmostEqual(css_color(expr), expected)

    def test_missing_components_and_out_of_range(self):
        # 起源色の欠落成分・欠落アルファは単独参照で none を引き継ぎ、calc() 内では 0 として扱う。
        self.assertEqual(css_color("lab(from lab(none 40 20) l a b)"), "#360000")
        self.assertEqual(css_color("lab(from lab(none 40 20) calc(l + 50) a b)"), "#b95857")
        self.assertEqual(css_color("lab(from lab(50 none 20 / none) l a b)"), ("#807655", 0.0))
        self.assertEqual(css_color("lab(from lab(50 none 20 / none) l a b / calc(alpha + 0.5))"), ("#807655", 0.5))
        # color-mix(in lab, ...) では欠落成分が相手から補完される。
        self.assertEqual(
            css_color("color-mix(in lab, lab(from lab(none 0 0) l a b), lab(100 0 0))"),
            "#ffffff",
        )
        self.assertEqual(
            css_color("color-mix(in lab, lab(from lab(50 40 20 / none) l a b), lab(50 40 20 / 0.5))"),
            ("#b95857", 0.5),
        )
        # 出力の L 範囲外（>100 / <0）や大きな a・b は、直接描画時は L を [0, 100] に切り詰め最終 sRGB を [0, 1] に切り詰める。
        self.assertEqual(css_color("lab(from red 120 40 20)"), "#ffe0da")
        self.assertEqual(css_color("lab(from red -20 40 20)"), "#360000")
        self.assertEqual(css_color("lab(from red 50 200 -200)"), "#f200ff")
        # 入れ子・color-mix() へ渡す計算値では L を切り詰めず保持する。
        self.assertEqual(css_color("lab(from lab(from red 120 40 20) calc(l - 40) a b)"), "#ffa8a3")
        self.assertEqual(css_color("lab(from lab(from red -20 40 20) calc(l + 70) a b)"), "#b95857")
        self.assertEqual(css_color("color-mix(in lab, lab(from red 120 0 0), lab(0 0 0))"), "#919191")

    def test_currentcolor_and_compositing(self):
        self.assertEqual(css_color("lab(from currentcolor l a b)"), CurrentColorMix("lab(from currentcolor l a b)"))
        self.assertEqual(css_color("lab(from currentcolor l a b)", "#00ff00"), "#00ff00")
        deferred_div = "lab(from currentcolor calc(l / l * 50) 0 0)"
        self.assertEqual(css_color(deferred_div), CurrentColorMix(deferred_div))
        self.assertEqual(css_color(deferred_div, "#00ff00"), "#777777")

        # 解決時ゼロ除算のクランプ（opacity 併用・border 含む）
        fail_html = (
            '<div style="color:black;opacity:0.5;border:1px solid lab(from currentcolor calc(1 / l) a b)">'
            '<span style="color:lab(from currentcolor calc(1 / l) a b)">X</span></div>'
        )
        fail_ref = '<div style="color:black;opacity:0.5;border:1px solid white"><span style="color:white">X</span></div>'
        self.assertEqual(layout(fail_html.encode(), 400, 100), layout(fail_ref.encode(), 400, 100))

        # color 自身への指定・opacity 併用・表列 <col> とセル背景・アルファ 0 背景なし扱い
        html = (
            '<div style="color:rgb(255 0 0)">'
            '<div style="color:lab(from currentcolor calc(l / 2) a b);'
            'background-color:lab(from currentcolor l a b / 0.5);opacity:0.5">X</div></div>'
        )
        ref = (
            '<div style="color:rgb(255 0 0)">'
            '<div style="color:#a60000;background-color:rgba(166,0,0,0.5);opacity:0.5">X</div></div>'
        )
        self.assertEqual(layout(html.encode(), 400, 100), layout(ref.encode(), 400, 100))

        table_html = (
            '<table style="border-collapse:separate;border-spacing:0">'
            '<col style="background-color:lab(from red l a b)">'
            '<tr><td style="background-color:lab(from blue l a b / 0.5)">A</td>'
            '<td style="background-color:lab(from red l a b / 0)">B</td></tr></table>'
        )
        table_ref = (
            '<table style="border-collapse:separate;border-spacing:0">'
            '<col style="background-color:#ff0000">'
            '<tr><td style="background-color:rgba(0,0,255,0.5)">A</td>'
            '<td>B</td></tr></table>'
        )
        self.assertEqual(layout(table_html.encode(), 400, 100), layout(table_ref.encode(), 400, 100))

    def test_invalid_declarations_ignored(self):
        invalid_cases = [
            "lab(from)",
            "lab(from red)",
            "lab(from red l a)",
            "lab(from red l a b 0)",
            "lab(from red l a b /)",
            "lab(from red l a b / 0.5 0.5)",
            "lab(from red l a b / 0.5 / 0.5)",
            "lab(from red, l, a, b)",
            "laba(from red l a b)",
            "lab(l a b)",
            "lab(from red r a b)",
            "lab(from red l h b)",
            "lab(from red l a s)",
            "lab(from red 120deg a b)",
            "lab(from red l 10deg b)",
            "lab(from red l a 10deg)",
            "lab(from red l a b / 90deg)",
            "lab(from red calc(l + 120deg) a b)",
            "lab(from red l calc(50% * 50%) b)",
            "lab(from red l calc(100 / 50%) b)",
            "lab(from red calc(l + 10px) a b)",
            "lab(from red calc(l+10) a b)",
            "lab(from red calc(l a b)",
            "color(from red --custom r g b)",
            "color(from red --custom r g b)",
            "color(from red --custom r g b)",
            "unsupported-color(red, blue)",
            "color(--custom 1 0 0)",
        ]
        for expr in invalid_cases:
            with self.subTest(expr=expr):
                self.assertIsNone(css_color(expr))

        html = '<div style="color:rgb(10 20 30);color:lab(from red r a b)">A</div>'
        ref = '<div style="color:rgb(10 20 30)">A</div>'
        self.assertEqual(layout(html.encode(), 400, 100), layout(ref.encode(), 400, 100))

        # 入れ子深さ上限 MAX_COLOR_MIX_DEPTH = 8・MAX_CALC_DEPTH = 8・MAX_CALC_TOKENS = 64
        self.assertEqual(MAX_COLOR_MIX_DEPTH, 8)
        self.assertEqual(MAX_CALC_DEPTH, 8)
        self.assertEqual(MAX_CALC_TOKENS, 64)
        ok_nested = "lab(from " * MAX_COLOR_MIX_DEPTH + "red" + " l a b)" * MAX_COLOR_MIX_DEPTH
        too_deep = "lab(from " * (MAX_COLOR_MIX_DEPTH + 1) + "red" + " l a b)" * (MAX_COLOR_MIX_DEPTH + 1)
        self.assertEqual(css_color(ok_nested), "#ff0000")
        self.assertIsNone(css_color(too_deep))

        mix7 = "color-mix(in srgb, " * 7 + "red" + ")" * 7
        mix8 = "color-mix(in srgb, " * 8 + "red" + ")" * 8
        self.assertEqual(css_color(f"lab(from {mix7} l a b)"), "#ff0000")
        self.assertIsNone(css_color(f"lab(from {mix8} l a b)"))

        ok_calc = "lab(from red calc(" + "(" * MAX_CALC_DEPTH + "l" + ")" * MAX_CALC_DEPTH + ") a b)"
        too_deep_calc = "lab(from red calc(" + "(" * (MAX_CALC_DEPTH + 1) + "l" + ")" * (MAX_CALC_DEPTH + 1) + ") a b)"
        self.assertEqual(css_color(ok_calc), "#ff0000")
        self.assertIsNone(css_color(too_deep_calc))

        too_many_tokens = "lab(from red calc(" + " + ".join(["1"] * 35) + ") a b)"
        self.assertIsNone(css_color(too_many_tokens))

    def test_existing_syntaxes_preserved(self):
        cases = [
            ("red", "#ff0000"),
            ("#123", "#112233"),
            ("rgb(300 -10 127.5 / 1.5)", "#ff0080"),
            ("rgb(from red calc(r - 55) 100 0)", "#c86400"),
            ("hsl(120 100% 50%)", "#00ff00"),
            ("hsl(from red calc(h + 120) s l)", "#00ff00"),
            ("hwb(0 0% 0%)", "#ff0000"),
            ("hwb(from red calc(h + 120) w b)", "#00ff00"),
            ("lab(100% 0 0)", "#ffffff"),
            ("lch(0% 0 0)", "#000000"),
            ("oklab(100% 0 0)", "#ffffff"),
            ("oklch(0% 0 0)", "#000000"),
            ("color(display-p3 1 0 0)", "#ff0000"),
            ("color-mix(in srgb, red, blue)", "#800080"),
            ("color-mix(in hsl longer hue, red, blue)", "#00ff00"),
            ("color-mix(in srgb, red, lime, blue)", "#555555"),
            ("transparent", None),
        ]
        for expr, expected in cases:
            with self.subTest(expr=expr):
                self.assertColorAlmostEqual(css_color(expr), expected)


if __name__ == "__main__":
    unittest.main()
