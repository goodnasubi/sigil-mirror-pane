"""段6gx　lch() に相対色構文（from …）を追加する回帰試験。

CSS Color Module Level 5 §4.2・§4.8・§10.2、CSS Color Module Level 4 §4.4・§4.4.1・§9.1・§12.2・§19、
CSS Values and Units Module Level 4 §10.2 に従い、lch() の相対色構文、
成分キーワード l / c / h / alpha、百分率・角度単位・数値の calc() 型検査、
欠落成分・無彩色 powerless 色相・範囲外 L や負/大きな C・範囲外 H の扱い、
入れ子・color-mix() 連携・既存合成経路への接続を検証する。
"""

import unittest

from kagami import MAX_CALC_DEPTH, MAX_CALC_TOKENS, MAX_COLOR_MIX_DEPTH, CurrentColorMix, css_color, layout


class RelativeLchTests(unittest.TestCase):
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
            ("lch(from red calc(l + 10%) c h)", "lch(from red calc(l + 10) c h)"),
            ("lch(from red l calc(c + 10%) h)", "lch(from red l calc(c + 15) h)"),
            ("lch(from red calc(l / 0) c h)", "lch(from red 100 c h)"),
            ("lch(from red calc(1e400) c h)", "lch(from red 100 c h)"),
        ):
            with self.subTest(expr=expr):
                expected = css_color(reference, "#ff0000")
                self.assertIsNotNone(expected)
                self.assertEqual(css_color(expr, "#ff0000"), expected)

    def test_minimal_repro(self):
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:lch(from red l c h)">A</td>'
            '<td style="background-color:lch(from rgb(255 0 0) calc(l / 2) c h)">B</td>'
            '<td style="background-color:lch(from lch(50% 40 120 / 0.5) l 0 h);'
            'color:lch(from blue l c h / 50%);'
            'border:1px solid lch(from currentcolor l c h)">C</td>'
            '</tr></table>'
        )
        ref = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:#ff0000">A</td>'
            '<td style="background-color:#a60000">B</td>'
            '<td style="background-color:rgba(119,119,119,0.5);color:rgba(0,0,255,0.5);'
            'border:1px solid rgba(0,0,255,0.5)">C</td>'
            '</tr></table>'
        )
        self.assertEqual(layout(html.encode(), 400, 100), layout(ref.encode(), 400, 100))

    def test_channel_keywords_percentages_angles_and_calc(self):
        cases = [
            ("lch(from red l c h)", "#ff0000"),
            ("LCH(FROM RED L C H)", "#ff0000"),
            ("lch(from rgb(255 0 0) calc(l / 2) c h)", "#a60000"),
            ("lch(from lch(50% 40 120 / 0.5) l 0 h)", ("#777777", 0.5)),
            ("lch(from lch(50% 40 120 / 0.5) l c h / alpha)", ("#638038", 0.5)),
            ("lch(from lch(50% 40 120 / 0.5) l c h / 1)", "#638038"),
            ("lch(from lch(50% 40 120 / 0.5) l c h / 20%)", ("#638038", 0.2)),
            ("lch(from lch(50% 40 120 / 0.5) l c h / calc(alpha * 0.5))", ("#638038", 0.25)),
            ("lch(from lch(50% 40 120 / 0.5) l c h / calc(alpha * 50%))", ("#638038", 0.25)),
            ("lch(from blue l c h / none)", ("#0000ff", 0.0)),
            # 百分率換算（L: 100% = 100, C: 100% = 150）と角度単位（deg / grad / rad / turn）
            ("lch(from red 50% 100% 180deg)", "#009e73"),
            ("lch(from red 50% 100% 200grad)", "#009e73"),
            ("lch(from red 50% 100% 0.5turn)", "#009e73"),
            ("lch(from red 50% 100% 3.141592653589793rad)", "#009e73"),
            ("lch(from red calc(25% + 25%) calc(50% + 50%) calc(90deg + 0.25turn))", "#009e73"),
            # 対応しない位置での成分キーワード使用
            ("lch(from lch(50% 40 120) c l h)", "#436806"),
            ("lch(from lch(0.5 40 120) 50% 0 0 / l)", ("#777777", 0.5)),
            ("lch(from lch(50% 0 0 / 0.5) 50% 0 0 / alpha)", ("#777777", 0.5)),
            # 単項符号と入れ子 calc()・色相ラップ
            ("lch(from lch(50% 40 120) calc(calc(l + 10) * 1) +40 calc(h + 360))", "#7d9a51"),
            ("lch(from lch(50% 40 120) l c calc(h - 360))", "#638038"),
            ("lch(from lch(50% 40 120) l c -240deg)", "#638038"),
            ("lch(from lch(50% 40 120) l c 480deg)", "#638038"),
            # アルファの [0, 1] 切り詰め
            ("lch(from red l c h / 1.5)", "#ff0000"),
            ("lch(from red l c h / -0.5)", ("#ff0000", 0.0)),
        ]
        for expr, expected in cases:
            with self.subTest(expr=expr):
                self.assertColorAlmostEqual(css_color(expr), expected)

    def test_origin_color_formats_and_cross_nesting(self):
        cases = [
            ("lch(from #0f0 l c h)", "#00ff00"),
            ("lch(from #00ff0080 l c h)", ("#00ff00", 128 / 255.0)),
            ("lch(from rgb(0, 255, 0) l c h)", "#00ff00"),
            ("lch(from rgba(0, 0, 255, 0.5) l c h)", ("#0000ff", 0.5)),
            ("lch(from hsl(240 100% 50%) l c h)", "#0000ff"),
            ("lch(from hwb(240 0% 0%) l c h)", "#0000ff"),
            ("lch(from lab(53.585% 0 0) l c h)", "#808080"),
            ("lch(from lch(53.585% 0 0) l c h)", "#808080"),
            ("lch(from oklab(62.7955% 0.224863 0.125846) l c h)", "#ff0000"),
            ("lch(from oklch(62.7955% 0.257683 29.2339) l c h)", "#ff0000"),
            ("lch(from color(srgb 0 1 0) l c h)", "#00ff00"),
            ("lch(from color(display-p3 0 1 0) l c h)", "#00ff00"),
            ("lch(from color(xyz-d50 0.96430 1 0.82510) l c h)", "#ffffff"),
            ("lch(from transparent l c h)", ("#000000", 0.0)),
            ("lch(from color-mix(in lch, lch(100 0 0), lch(0 0 0)) l c h)", "#777777"),
            ("lch(from color-mix(in srgb, red, lime, blue) l c h)", "#555555"),
            ("lch(from rgb(from red 0 g 255 / 0.5) l c h)", ("#0000ff", 0.5)),
            ("lch(from hsl(from red calc(h + 120) s l / 0.5) l c h)", ("#00ff00", 0.5)),
            ("lch(from hwb(from red calc(h + 240) w b / 0.5) l c h)", ("#0000ff", 0.5)),
            ("lch(from lab(from red l a b / 0.5) l c h)", ("#ff0000", 0.5)),
            ("rgb(from lch(from red l c h) r g b)", "#ff0000"),
            ("hsl(from lch(from lime l c h) h s l)", "#00ff00"),
            ("hwb(from lch(from blue l c h) h w b)", "#0000ff"),
            ("lab(from lch(from red l c h) l a b)", "#ff0000"),
            ("lch(from lch(from lch(50 40 120) calc(l + 30) c h) calc(l - 30) c h)", "#638038"),
            ("color-mix(in srgb, lch(from red l c h), blue)", "#800080"),
            ("color-mix(in lch, lch(from white l c h), lch(0 0 0))", "#777777"),
            ("color-mix(in lab, lch(from white l c h), lab(0 0 0))", "#777777"),
            ("color-mix(in oklch, lch(from red l c h), lch(from red l c h))", "#ff0000"),
            ("color-mix(in hsl, lch(from red l c h), lch(from red l c h))", "#ff0000"),
            ("color-mix(in hwb, lch(from red l c h), lch(from red l c h))", "#ff0000"),
        ]
        for expr, expected in cases:
            with self.subTest(expr=expr):
                self.assertColorAlmostEqual(css_color(expr), expected)

    def test_missing_components_powerless_hue_and_out_of_range(self):
        # 起源色の欠落成分・欠落アルファは単独参照で none を引き継ぎ、calc() 内では 0 として扱う。
        self.assertEqual(css_color("lch(from lch(none 40 120) l c h)"), "#000e00")
        self.assertEqual(css_color("lch(from lch(none 40 120) calc(l + 50) c h)"), "#638038")
        self.assertEqual(css_color("lch(from lch(50 40 none) l c h)"), "#b35979")
        self.assertEqual(css_color("lch(from lch(50 40 none) l c calc(h + 120))"), "#638038")
        self.assertEqual(css_color("lch(from lch(50 40 120 / none) l c h)"), ("#638038", 0.0))
        self.assertEqual(css_color("lch(from lch(50 40 120 / none) l c h / calc(alpha + 0.5))"), ("#638038", 0.5))

        # 無彩色の powerless 色相: 他空間起源では h が欠落（none）になり、lch() 起源では明示色相を保持する。
        self.assertEqual(css_color("lch(from white 50% 40 h)"), "#b35979")
        self.assertEqual(css_color("lch(from white 50% 40 calc(h + 120))"), "#638038")
        self.assertEqual(css_color("lch(from lch(50% 0 120) 50% 40 h)"), "#638038")
        self.assertEqual(
            css_color("color-mix(in lch, lch(from white 50 40 h), lch(50 40 120))"),
            "#638038",
        )
        # color-mix(in lch, ...) では欠落 L・欠落アルファも相手から補完される。
        self.assertEqual(
            css_color("color-mix(in lch, lch(from lch(none 40 120) l c h), lch(100 40 120))"),
            "#ebffb9",
        )
        self.assertEqual(
            css_color("color-mix(in lch, lch(from lch(50 40 120 / none) l c h), lch(50 40 120 / 0.5))"),
            ("#638038", 0.5),
        )

        # 出力の L 範囲外（>100 / <0）・負の C・大きな C:
        # 直接描画時は L を [0, 100]、C を >= 0 に切り詰め、最終 sRGB を [0, 1] に切り詰める。
        self.assertEqual(css_color("lch(from red 120 40 120)"), "#ebffb9")
        self.assertEqual(css_color("lch(from red -20 40 120)"), "#000e00")
        self.assertEqual(css_color("lch(from red 50 -20 120)"), "#777777")
        self.assertEqual(css_color("lch(from lch(50 20 120) l calc(c - 40) h)"), "#777777")
        self.assertEqual(css_color("lch(from red 50 200 120)"), "#009600")
        # 入れ子・color-mix() へ渡す計算値では L を切り詰めず保持し、負の C は 0 に切り詰め、同空間では明示色相を保持する。
        self.assertEqual(css_color("lch(from lch(from red 120 40 120) calc(l - 40) c h)"), "#b2d084")
        self.assertEqual(css_color("lch(from lch(from red -20 40 120) calc(l + 70) c h)"), "#638038")
        self.assertEqual(css_color("lch(from lch(from lch(50 20 120) l calc(c - 40) h) l calc(c + 40) h)"), "#638038")
        self.assertEqual(css_color("color-mix(in lch, lch(from red 120 0 0), lch(0 0 0))"), "#919191")

    def test_currentcolor_and_compositing(self):
        self.assertEqual(css_color("lch(from currentcolor l c h)"), CurrentColorMix("lch(from currentcolor l c h)"))
        self.assertEqual(css_color("lch(from currentcolor l c h)", "#00ff00"), "#00ff00")
        deferred_div = "lch(from currentcolor calc(l / l * 50) 0 0)"
        self.assertEqual(css_color(deferred_div), CurrentColorMix(deferred_div))
        self.assertEqual(css_color(deferred_div, "#00ff00"), "#777777")

        # 解決時ゼロ除算のクランプ（opacity 併用・border 含む）
        fail_html = (
            '<div style="color:black;opacity:0.5;border:1px solid lch(from currentcolor calc(1 / l) c h)">'
            '<span style="color:lch(from currentcolor calc(1 / l) c h)">X</span></div>'
        )
        fail_ref = '<div style="color:black;opacity:0.5;border:1px solid white"><span style="color:white">X</span></div>'
        self.assertEqual(layout(fail_html.encode(), 400, 100), layout(fail_ref.encode(), 400, 100))

        # color 自身への指定・opacity 併用・表列 <col> とセル背景・アルファ 0 背景なし扱い
        html = (
            '<div style="color:rgb(255 0 0)">'
            '<div style="color:lch(from currentcolor calc(l / 2) c h);'
            'background-color:lch(from currentcolor l c h / 0.5);opacity:0.5">X</div></div>'
        )
        ref = (
            '<div style="color:rgb(255 0 0)">'
            '<div style="color:#a60000;background-color:rgba(166,0,0,0.5);opacity:0.5">X</div></div>'
        )
        self.assertEqual(layout(html.encode(), 400, 100), layout(ref.encode(), 400, 100))

        table_html = (
            '<table style="border-collapse:separate;border-spacing:0">'
            '<col style="background-color:lch(from red l c h)">'
            '<tr><td style="background-color:lch(from blue l c h / 0.5)">A</td>'
            '<td style="background-color:lch(from red l c h / 0)">B</td></tr></table>'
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
            "lch(from)",
            "lch(from red)",
            "lch(from red l c)",
            "lch(from red l c h 0)",
            "lch(from red l c h /)",
            "lch(from red l c h / 0.5 0.5)",
            "lch(from red l c h / 0.5 / 0.5)",
            "lch(from red, l, c, h)",
            "lcha(from red l c h)",
            "lch(l c h)",
            "lch(from red r c h)",
            "lch(from red l a h)",
            "lch(from red l b h)",
            "lch(from red l w h)",
            "lch(from red l c s)",
            "lch(from red 120deg c h)",
            "lch(from red l 10deg h)",
            "lch(from red l c 50%)",
            "lch(from red l c calc(50%))",
            "lch(from red l c h / 90deg)",
            "lch(from red calc(l + 120deg) c h)",
            "lch(from red l c calc(h + 120deg))",
            "lch(from red l calc(50% * 50%) h)",
            "lch(from red l calc(100 / 50%) h)",
            "lch(from red l c calc(10deg * 2deg))",
            "lch(from red l c calc(10deg / 2deg))",
            "lch(from red calc(l + 10px) c h)",
            "lch(from red calc(l+10) c h)",
            "lch(from red calc(l c h)",
            "color(from red --custom r g b)",
            "color(from red --custom r g b)",
            "color(from red --custom r g b)",
            "unsupported-color(red, blue)",
            "color(--custom 1 0 0)",
        ]
        for expr in invalid_cases:
            with self.subTest(expr=expr):
                self.assertIsNone(css_color(expr))

        html = '<div style="color:rgb(10 20 30);color:lch(from red r c h)">A</div>'
        ref = '<div style="color:rgb(10 20 30)">A</div>'
        self.assertEqual(layout(html.encode(), 400, 100), layout(ref.encode(), 400, 100))

        # 入れ子深さ上限 MAX_COLOR_MIX_DEPTH = 8・MAX_CALC_DEPTH = 8・MAX_CALC_TOKENS = 64
        self.assertEqual(MAX_COLOR_MIX_DEPTH, 8)
        self.assertEqual(MAX_CALC_DEPTH, 8)
        self.assertEqual(MAX_CALC_TOKENS, 64)
        ok_nested = "lch(from " * MAX_COLOR_MIX_DEPTH + "red" + " l c h)" * MAX_COLOR_MIX_DEPTH
        too_deep = "lch(from " * (MAX_COLOR_MIX_DEPTH + 1) + "red" + " l c h)" * (MAX_COLOR_MIX_DEPTH + 1)
        self.assertEqual(css_color(ok_nested), "#ff0000")
        self.assertIsNone(css_color(too_deep))

        mix7 = "color-mix(in srgb, " * 7 + "red" + ")" * 7
        mix8 = "color-mix(in srgb, " * 8 + "red" + ")" * 8
        self.assertEqual(css_color(f"lch(from {mix7} l c h)"), "#ff0000")
        self.assertIsNone(css_color(f"lch(from {mix8} l c h)"))

        ok_calc = "lch(from red calc(" + "(" * MAX_CALC_DEPTH + "l" + ")" * MAX_CALC_DEPTH + ") c h)"
        too_deep_calc = "lch(from red calc(" + "(" * (MAX_CALC_DEPTH + 1) + "l" + ")" * (MAX_CALC_DEPTH + 1) + ") c h)"
        self.assertEqual(css_color(ok_calc), "#ff0000")
        self.assertIsNone(css_color(too_deep_calc))

        too_many_tokens = "lch(from red calc(" + " + ".join(["1"] * 35) + ") c h)"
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
            ("lab(from red calc(l / 2) a b)", "#a60000"),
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
