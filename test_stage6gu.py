"""段6gu　hsl() / hsla() に相対色構文（from …）を追加する回帰試験。

CSS Color Module Level 5 §4.2・§4.4、CSS Color Module Level 4 §4.4・§4.4.1・§7・§12.2、
CSS Values and Units Module Level 4 §10.2 に従い、hsl() / hsla() の相対色構文、
成分キーワード h / s / l / alpha、角度・百分率・数値の calc() 型検査、
無彩色での powerless 色相・欠落成分・範囲外 S/L の扱い、入れ子・color-mix() 連携・
既存合成経路への接続を検証する。
"""

import unittest

from kagami import MAX_CALC_DEPTH, MAX_CALC_TOKENS, MAX_COLOR_MIX_DEPTH, CurrentColorMix, css_color, layout


class RelativeHslTests(unittest.TestCase):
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
            ("hsl(from red h calc(s + 10%) l)", "hsl(from red h 110 l)"),
            ("hsl(from red h calc(10 + 10%) l)", "hsl(from red h 20 l)"),
            ("hsl(from red calc(h / 0) s l)", "hsl(from red 0 s l)"),
            ("hsl(from red calc(1e400) s l)", "hsl(from red 0 s l)"),
        ):
            with self.subTest(expr=expr):
                expected = css_color(reference, "#ff0000")
                self.assertIsNotNone(expected)
                self.assertEqual(css_color(expr, "#ff0000"), expected)

    def test_minimal_repro(self):
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:hsl(from red h s l)">A</td>'
            '<td style="background-color:hsl(from rgb(255 0 0) calc(h + 120) s l)">B</td>'
            '<td style="background-color:hsl(from hsl(240 100% 50% / 0.5) h s calc(l / 2));'
            'color:hsla(from blue h s l / 50%);'
            'border:1px solid hsl(from currentcolor h s l)">C</td>'
            '</tr></table>'
        )
        ref = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:#ff0000">A</td>'
            '<td style="background-color:#00ff00">B</td>'
            '<td style="background-color:rgba(0,0,128,0.5);color:rgba(0,0,255,0.5);'
            'border:1px solid rgba(0,0,255,0.5)">C</td>'
            '</tr></table>'
        )
        self.assertEqual(layout(html.encode(), 400, 100), layout(ref.encode(), 400, 100))

    def test_channel_keywords_angles_and_calc(self):
        cases = [
            ("hsl(from red h s l)", "#ff0000"),
            ("HSLA(FROM RED H S L)", "#ff0000"),
            ("hsl(from rgb(255 0 0) calc(h + 120) s l)", "#00ff00"),
            ("hsl(from rgb(255 0 0) calc(h - 120) s l)", "#0000ff"),
            ("hsl(from rgb(255 0 0) calc(h + 480) s l)", "#00ff00"),
            ("hsl(from hsl(240 100% 50% / 0.5) h s calc(l / 2))", ("#000080", 0.5)),
            ("hsl(from hsl(240 100% 50% / 0.5) h s l / alpha)", ("#0000ff", 0.5)),
            ("hsl(from hsl(240 100% 50% / 0.5) h s l / 1)", "#0000ff"),
            ("hsl(from hsl(240 100% 50% / 0.5) h s l / 20%)", ("#0000ff", 0.2)),
            ("hsl(from hsl(240 100% 50% / 0.5) h s l / calc(alpha * 0.5))", ("#0000ff", 0.25)),
            ("hsl(from hsl(240 100% 50% / 0.5) h s l / calc(alpha * 50%))", ("#0000ff", 0.25)),
            # 角度指定（単独・calc 内）
            ("hsl(from red 120deg s l)", "#00ff00"),
            ("hsl(from red 0.5turn s l)", "#00ffff"),
            ("hsl(from red 200grad s l)", "#00ffff"),
            ("hsl(from red 3.141592653589793rad s l)", "#00ffff"),
            ("hsl(from red calc(120deg + 0.5turn) s l)", "#ff00ff"),
            # 対応しない位置での成分キーワード使用
            ("hsl(from hsl(120 50% 50%) s 100% 50%)", "#ffd400"),
            ("hsl(from hsl(0 100% 50% / 0.5) 0 100% 50% / alpha)", ("#ff0000", 0.5)),
            ("hsl(from hsl(0.5 100% 50%) 0 100% 50% / h)", ("#ff0000", 0.5)),
            ("hsl(from hsl(120 100% 50%) 0 s calc(s / 2))", "#ff0000"),
            # 百分率と数値の単項符号・入れ子 calc()
            ("hsl(from red h calc(50% + 25%) calc(50% * 1))", "#df2020"),
            ("hsl(from red h calc(calc(s - 20) * 0.5) calc(+25 + 25))", "#b24c4c"),
            # アルファの [0, 1] 切り詰め
            ("hsl(from red h s l / 1.5)", "#ff0000"),
            ("hsl(from red h s l / -0.5)", ("#ff0000", 0.0)),
        ]
        for expr, expected in cases:
            with self.subTest(expr=expr):
                self.assertColorAlmostEqual(css_color(expr), expected)

    def test_origin_color_formats_and_cross_nesting(self):
        cases = [
            ("hsl(from #0f0 h s l)", "#00ff00"),
            ("hsl(from #00ff0080 h s l)", ("#00ff00", 128 / 255.0)),
            ("hsl(from rgb(0, 255, 0) h s l)", "#00ff00"),
            ("hsl(from rgba(0, 0, 255, 0.5) h s l)", ("#0000ff", 0.5)),
            ("hsl(from hwb(240 0% 0%) h s l)", "#0000ff"),
            ("hsl(from lab(53.585% 0 0) h s l)", "#808080"),
            ("hsl(from lch(53.585% 0 0) h s l)", "#808080"),
            ("hsl(from oklab(62.7955% 0.224863 0.125846) h s l)", "#ff0000"),
            ("hsl(from oklch(62.7955% 0.257683 29.2339) h s l)", "#ff0000"),
            ("hsl(from color(srgb 0 1 0) h s l)", "#00ff00"),
            ("hsl(from color(display-p3 0 1 0) h s l)", "#00ff00"),
            ("hsl(from transparent h s l)", ("#000000", 0.0)),
            ("hsl(from color-mix(in hsl, red, blue) h s l)", "#ff00ff"),
            ("hsl(from color-mix(in srgb, red, lime, blue) h s l)", "#555555"),
            ("hsl(from rgb(from red 0 g 255 / 0.5) calc(h - 120) s l)", ("#00ff00", 0.5)),
            ("rgb(from hsl(from red calc(h + 120) s l) r g b)", "#00ff00"),
            ("hsl(from hsl(from red calc(h + 120) s l) calc(h + 120) s l)", "#0000ff"),
        ]
        for expr, expected in cases:
            with self.subTest(expr=expr):
                self.assertColorAlmostEqual(css_color(expr), expected)

    def test_powerless_hue_missing_and_out_of_range(self):
        # 無彩色の起源色: 他空間変換では色相が powerless -> none となり、calc() 内では 0 として扱う。
        self.assertEqual(css_color("hsl(from white h 100% 50%)"), "#ff0000")
        self.assertEqual(css_color("hsl(from white calc(h + 120) 100% 50%)"), "#00ff00")
        self.assertEqual(css_color("hsl(from hwb(120 50% 50%) h 100% 50%)"), "#ff0000")
        self.assertEqual(css_color("hsl(from oklch(0.5 0 120) h 100% 50%)"), "#ff0000")
        # 同じ hsl() 空間の起源色では、S=0 でも明示された色相を保持する（CSS Color 4 §4.4.1）。
        self.assertEqual(css_color("hsl(from hsl(120 0% 50%) h 100% 50%)"), "#00ff00")
        # color-mix(in hsl, ...) へ渡すと、他空間由来の powerless 色相は none として相手から補われる。
        self.assertEqual(
            css_color("color-mix(in hsl, hsl(from white h 100% 50%), blue)"),
            "#0000ff",
        )
        # 欠落成分・欠落アルファの伝播と calc() 内の 0 扱い
        self.assertEqual(css_color("hsl(from hsl(none 100% 50% / none) h s l)"), ("#ff0000", 0.0))
        self.assertEqual(
            css_color("hsl(from hsl(none 100% 50% / none) calc(h + 120) s l / calc(alpha + 0.5))"),
            ("#00ff00", 0.5),
        )
        self.assertEqual(
            css_color("color-mix(in hsl, hsl(from hsl(none 100% 50% / none) h s l), hsl(240 100% 50% / 0.5))"),
            ("#0000ff", 0.5),
        )
        # 出力の s・l が範囲外（>100% / <0%）でも中間計算値では切り詰めず、最終描画時のみ sRGB を切り詰める。
        self.assertEqual(css_color("hsl(from red 0 150 50)"), "#ff0000")
        self.assertEqual(css_color("hsl(from red 0 -50 50)"), "#40bfbf")
        self.assertEqual(css_color("hsl(from hsl(from red 0 150 50) h calc(s - 50) l)"), "#ff0000")
        self.assertEqual(css_color("hsl(from hsl(from red 0 -50 50) h calc(s + 150) l)"), "#ff0000")
        # キーワード由来の色相も欠落値 (none) を保持しつつ [0, 360) へ正規化する。
        self.assertEqual(
            css_color("hsl(from hsl(from hsl(from red 0 480 50) s 100 50) calc(h / 4) s l)"),
            "#ff8000",
        )
        self.assertEqual(
            css_color("hsl(from hsl(from hsl(from red 0 -60 50) s 100 50) calc(h / 2) s l)"),
            "#00ff80",
        )
        self.assertEqual(
            css_color("color-mix(in hsl, hsl(from hsl(from red 0 none 50) s 100 50), blue)"),
            "#0000ff",
        )
        norm_html = '<div style="color:hsl(from hsl(from hsl(from red 0 480 50) s 100 50) calc(h / 4) s l)">A</div>'
        norm_ref = '<div style="color:#ff8000">A</div>'
        self.assertEqual(layout(norm_html.encode(), 400, 100), layout(norm_ref.encode(), 400, 100))

    def test_currentcolor_and_compositing(self):
        self.assertEqual(css_color("hsl(from currentcolor h s l)"), CurrentColorMix("hsl(from currentcolor h s l)"))
        self.assertEqual(css_color("hsl(from currentcolor h s l)", "#00ff00"), "#00ff00")
        deferred_div = "hsl(from currentcolor calc(h / h * 120) s l)"
        self.assertEqual(css_color(deferred_div), CurrentColorMix(deferred_div))
        self.assertEqual(css_color(deferred_div, "#00ff00"), "#00ff00")

        # 解決時ゼロ除算のクランプ（opacity 併用・border 含む）
        fail_html = (
            '<div style="color:red;opacity:0.5;border:1px solid hsl(from currentcolor calc(1 / h) s l)">'
            '<span style="color:hsl(from currentcolor calc(1 / h) s l)">X</span></div>'
        )
        fail_ref = '<div style="color:red;opacity:0.5;border:1px solid currentcolor"><span>X</span></div>'
        self.assertEqual(layout(fail_html.encode(), 400, 100), layout(fail_ref.encode(), 400, 100))

        # color 自身への指定・opacity 併用・表列 <col> とセル背景・アルファ 0 背景なし扱い
        html = (
            '<div style="color:red">'
            '<div style="color:hsl(from currentcolor calc(h + 120) s l);'
            'background-color:hsl(from currentcolor h s l / 0.5);opacity:0.5">X</div></div>'
        )
        ref = (
            '<div style="color:red">'
            '<div style="color:#00ff00;background-color:rgba(0,255,0,0.5);opacity:0.5">X</div></div>'
        )
        self.assertEqual(layout(html.encode(), 400, 100), layout(ref.encode(), 400, 100))

        table_html = (
            '<table style="border-collapse:separate;border-spacing:0">'
            '<col style="background-color:hsl(from red h s l)">'
            '<tr><td style="background-color:hsl(from blue h s l / 0.5)">A</td>'
            '<td style="background-color:hsl(from red h s l / 0)">B</td></tr></table>'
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
            "hsl(from)",
            "hsl(from red)",
            "hsl(from red h s)",
            "hsl(from red h s l 0)",
            "hsl(from red h s l /)",
            "hsl(from red h s l / 0.5 0.5)",
            "hsl(from red h s l / 0.5 / 0.5)",
            "hsl(from red, h, s, l)",
            "hsl(h s l)",
            "hsl(from red r s l)",
            "hsl(from red 50% s l)",
            "hsl(from red h 120deg l)",
            "hsl(from red h s 120deg)",
            "hsl(from red h s l / 90deg)",
            "hsl(from red calc(h + 120deg) s l)",
            "hsl(from red calc(10% + 20%) s l)",
            "hsl(from red h calc(50% * 50%) l)",
            "hsl(from red h calc(100 / 50%) l)",
            "hsl(from red calc(h + 10px) s l)",
            "hsl(from red calc(h+10) s l)",
            "hsl(from red calc(h s l)",
            "color(from red --custom r g b)",
            "color(from red --custom r g b)",
            "unsupported-color(red, blue)",
            "color(--custom 1 0 0)",
        ]
        for expr in invalid_cases:
            with self.subTest(expr=expr):
                self.assertIsNone(css_color(expr))

        html = '<div style="color:rgb(10 20 30);color:hsl(from red r s l)">A</div>'
        ref = '<div style="color:rgb(10 20 30)">A</div>'
        self.assertEqual(layout(html.encode(), 400, 100), layout(ref.encode(), 400, 100))

        # 相対 HSL の巨大有限 saturation で color-mix 変換がオーバーフローしても ViewerError で落ちず棄却される。
        overflow_mix = "color-mix(in oklab, hsl(from red 0 1e200 50), blue)"
        self.assertIsNone(css_color(overflow_mix))
        overflow_html = f'<div style="color:rgb(10 20 30);color:{overflow_mix}">A</div>'
        self.assertEqual(layout(overflow_html.encode(), 400, 100), layout(ref.encode(), 400, 100))

        # 入れ子深さ上限 MAX_COLOR_MIX_DEPTH = 8・MAX_CALC_DEPTH = 8・MAX_CALC_TOKENS = 64
        self.assertEqual(MAX_COLOR_MIX_DEPTH, 8)
        self.assertEqual(MAX_CALC_DEPTH, 8)
        self.assertEqual(MAX_CALC_TOKENS, 64)
        ok_nested = "hsl(from " * MAX_COLOR_MIX_DEPTH + "red" + " h s l)" * MAX_COLOR_MIX_DEPTH
        too_deep = "hsl(from " * (MAX_COLOR_MIX_DEPTH + 1) + "red" + " h s l)" * (MAX_COLOR_MIX_DEPTH + 1)
        self.assertEqual(css_color(ok_nested), "#ff0000")
        self.assertIsNone(css_color(too_deep))

        mix7 = "color-mix(in srgb, " * 7 + "red" + ")" * 7
        mix8 = "color-mix(in srgb, " * 8 + "red" + ")" * 8
        self.assertEqual(css_color(f"hsl(from {mix7} h s l)"), "#ff0000")
        self.assertIsNone(css_color(f"hsl(from {mix8} h s l)"))

        ok_calc = "hsl(from red calc(" + "(" * MAX_CALC_DEPTH + "h" + ")" * MAX_CALC_DEPTH + ") s l)"
        too_deep_calc = "hsl(from red calc(" + "(" * (MAX_CALC_DEPTH + 1) + "h" + ")" * (MAX_CALC_DEPTH + 1) + ") s l)"
        self.assertEqual(css_color(ok_calc), "#ff0000")
        self.assertIsNone(css_color(too_deep_calc))

        too_many_tokens = "hsl(from red calc(" + " + ".join(["1"] * 35) + ") s l)"
        self.assertIsNone(css_color(too_many_tokens))

    def test_existing_syntaxes_preserved(self):
        cases = [
            ("red", "#ff0000"),
            ("#123", "#112233"),
            ("rgb(300 -10 127.5 / 1.5)", "#ff0080"),
            ("rgb(from red calc(r - 55) 100 0)", "#c86400"),
            ("hsl(120 100% 50%)", "#00ff00"),
            ("hsl(0 150% -10% / 1.5)", "#000000"),
            ("hwb(0 0% 0%)", "#ff0000"),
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
