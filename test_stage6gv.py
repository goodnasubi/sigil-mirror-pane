"""段6gv　hwb() に相対色構文（from …）を追加する回帰試験。

CSS Color Module Level 5 §4.3・§4.4、CSS Color Module Level 4 §4.4・§4.4.1・§8・§12.2、
CSS Values and Units Module Level 4 §10.2 に従い、hwb() の相対色構文、
成分キーワード h / w / b / alpha、角度・百分率・数値の calc() 型検査、
無彩色での powerless 色相・欠落成分・範囲外 W/B や W+B>=100% の扱い、
入れ子・color-mix() 連携・既存合成経路への接続を検証する。
"""

import unittest

from kagami import MAX_CALC_DEPTH, MAX_CALC_TOKENS, MAX_COLOR_MIX_DEPTH, CurrentColorMix, css_color, layout


class RelativeHwbTests(unittest.TestCase):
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
            ("hwb(from red h calc(w + 10%) b)", "hwb(from red h 10 b)"),
            ("hwb(from red h calc(10 + 10%) b)", "hwb(from red h 20 b)"),
            ("hwb(from red calc(h / 0) w b)", "hwb(from red 0 w b)"),
            ("hwb(from red calc(1e400) w b)", "hwb(from red 0 w b)"),
        ):
            with self.subTest(expr=expr):
                expected = css_color(reference, "#ff0000")
                self.assertIsNotNone(expected)
                self.assertEqual(css_color(expr, "#ff0000"), expected)

    def test_minimal_repro(self):
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:hwb(from red h w b)">A</td>'
            '<td style="background-color:hwb(from rgb(255 0 0) calc(h + 120) w b)">B</td>'
            '<td style="background-color:hwb(from hwb(240 20% 0% / 0.5) h calc(w / 2) b);'
            'color:hwb(from blue h w b / 50%);'
            'border:1px solid hwb(from currentcolor h w b)">C</td>'
            '</tr></table>'
        )
        ref = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:#ff0000">A</td>'
            '<td style="background-color:#00ff00">B</td>'
            '<td style="background-color:rgba(26,26,255,0.5);color:rgba(0,0,255,0.5);'
            'border:1px solid rgba(0,0,255,0.5)">C</td>'
            '</tr></table>'
        )
        self.assertEqual(layout(html.encode(), 400, 100), layout(ref.encode(), 400, 100))

    def test_channel_keywords_angles_and_calc(self):
        cases = [
            ("hwb(from red h w b)", "#ff0000"),
            ("HWB(FROM RED H W B)", "#ff0000"),
            ("hwb(from rgb(255 0 0) calc(h + 120) w b)", "#00ff00"),
            ("hwb(from rgb(255 0 0) calc(h - 120) w b)", "#0000ff"),
            ("hwb(from rgb(255 0 0) calc(h + 480) w b)", "#00ff00"),
            ("hwb(from hwb(240 20% 0% / 0.5) h calc(w / 2) b)", ("#1a1aff", 0.5)),
            ("hwb(from hwb(240 20% 0% / 0.5) h w b / alpha)", ("#3333ff", 0.5)),
            ("hwb(from hwb(240 20% 0% / 0.5) h w b / 1)", "#3333ff"),
            ("hwb(from hwb(240 20% 0% / 0.5) h w b / 20%)", ("#3333ff", 0.2)),
            ("hwb(from hwb(240 20% 0% / 0.5) h w b / calc(alpha * 0.5))", ("#3333ff", 0.25)),
            ("hwb(from hwb(240 20% 0% / 0.5) h w b / calc(alpha * 50%))", ("#3333ff", 0.25)),
            ("hwb(from blue h w b / none)", ("#0000ff", 0.0)),
            # 角度指定（単独・calc 内）
            ("hwb(from red 120deg w b)", "#00ff00"),
            ("hwb(from red 0.5turn w b)", "#00ffff"),
            ("hwb(from red 200grad w b)", "#00ffff"),
            ("hwb(from red 3.141592653589793rad w b)", "#00ffff"),
            ("hwb(from red calc(120deg + 0.5turn) w b)", "#ff00ff"),
            # 対応しない位置での成分キーワード使用
            ("hwb(from hwb(120 40% 20%) w 0% 0%)", "#ffaa00"),
            ("hwb(from hwb(120 20% 40%) 0 b w)", "#cc6666"),
            ("hwb(from hwb(0.5 0% 0%) 0 0% 0% / h)", ("#ff0000", 0.5)),
            ("hwb(from hwb(0 0% 0% / 0.5) 0 0% 0% / alpha)", ("#ff0000", 0.5)),
            # 百分率と数値の単項符号・入れ子 calc()
            ("hwb(from red h calc(10% + 10%) calc(20% * 1))", "#cc3333"),
            ("hwb(from hwb(0 40% 20%) h calc(calc(w - 20) * 0.5) calc(+10 + 10))", "#cc1a1a"),
            # アルファの [0, 1] 切り詰め
            ("hwb(from red h w b / 1.5)", "#ff0000"),
            ("hwb(from red h w b / -0.5)", ("#ff0000", 0.0)),
        ]
        for expr, expected in cases:
            with self.subTest(expr=expr):
                self.assertColorAlmostEqual(css_color(expr), expected)

    def test_origin_color_formats_and_cross_nesting(self):
        cases = [
            ("hwb(from #0f0 h w b)", "#00ff00"),
            ("hwb(from #00ff0080 h w b)", ("#00ff00", 128 / 255.0)),
            ("hwb(from rgb(0, 255, 0) h w b)", "#00ff00"),
            ("hwb(from rgba(0, 0, 255, 0.5) h w b)", ("#0000ff", 0.5)),
            ("hwb(from hsl(240 100% 50%) h w b)", "#0000ff"),
            ("hwb(from hwb(240 0% 0%) h w b)", "#0000ff"),
            ("hwb(from lab(53.585% 0 0) h w b)", "#808080"),
            ("hwb(from lch(53.585% 0 0) h w b)", "#808080"),
            ("hwb(from oklab(62.7955% 0.224863 0.125846) h w b)", "#ff0000"),
            ("hwb(from oklch(62.7955% 0.257683 29.2339) h w b)", "#ff0000"),
            ("hwb(from color(srgb 0 1 0) h w b)", "#00ff00"),
            ("hwb(from color(display-p3 0 1 0) h w b)", "#00ff00"),
            ("hwb(from transparent h w b)", ("#000000", 0.0)),
            ("hwb(from color-mix(in hwb, red, blue) h w b)", "#ff00ff"),
            ("hwb(from color-mix(in srgb, red, lime, blue) h w b)", "#555555"),
            ("hwb(from rgb(from red 0 g 255 / 0.5) calc(h - 120) w b)", ("#00ff00", 0.5)),
            ("hwb(from hsl(from red calc(h + 120) s l / 0.5) calc(h + 120) w b)", ("#0000ff", 0.5)),
            ("rgb(from hwb(from red calc(h + 120) w b) r g b)", "#00ff00"),
            ("hsl(from hwb(from red calc(h + 120) w b) h s l)", "#00ff00"),
            ("hwb(from hwb(from red calc(h + 120) w b) calc(h + 120) w b)", "#0000ff"),
            ("color-mix(in srgb, hwb(from red h w b), blue)", "#800080"),
            ("color-mix(in hwb, hwb(from red h w b), blue)", "#ff00ff"),
        ]
        for expr, expected in cases:
            with self.subTest(expr=expr):
                self.assertColorAlmostEqual(css_color(expr), expected)

    def test_powerless_hue_missing_and_out_of_range(self):
        # 無彩色の起源色: 他空間変換では色相が powerless -> none となり、calc() 内では 0 として扱う。
        self.assertEqual(css_color("hwb(from white h 0% 0%)"), "#ff0000")
        self.assertEqual(css_color("hwb(from white calc(h + 120) 0% 0%)"), "#00ff00")
        self.assertEqual(css_color("hwb(from hsl(120 0% 50%) h 0% 0%)"), "#ff0000")
        self.assertEqual(css_color("hwb(from oklch(0.5 0 120) h 0% 0%)"), "#ff0000")
        # 同じ hwb() 空間の起源色では、W+B>=100% でも明示された色相を保持する（CSS Color 4 §4.4.1）。
        self.assertEqual(css_color("hwb(from hwb(120 50% 50%) h 0% 0%)"), "#00ff00")
        self.assertEqual(css_color("hwb(from hwb(from red 120 60% 60%) h 0% 0%)"), "#00ff00")
        # 他空間（hsl）へ渡すときは、相対 hwb() の無彩色 (W+B>=100%) の色相は powerless -> none。
        self.assertEqual(css_color("hsl(from hwb(from red 120 60% 60%) h 100% 50%)"), "#ff0000")
        # color-mix(in hwb, ...) へ渡すと、他空間由来の powerless 色相は none として相手から補われる。
        self.assertEqual(
            css_color("color-mix(in hwb, hwb(from white h 0% 0%), blue)"),
            "#0000ff",
        )
        # 欠落成分・欠落アルファの伝播と calc() 内の 0 扱い
        self.assertEqual(css_color("hwb(from hwb(none 0% 0% / none) h w b)"), ("#ff0000", 0.0))
        self.assertEqual(
            css_color("hwb(from hwb(none 0% 0% / none) calc(h + 120) w b / calc(alpha + 0.5))"),
            ("#00ff00", 0.5),
        )
        self.assertEqual(
            css_color("color-mix(in hwb, hwb(from hwb(none 0% 0% / none) h w b), hwb(240 0% 0% / 0.5))"),
            ("#0000ff", 0.5),
        )
        # 出力の w・b が範囲外（>100% / <0% / W+B>=100%）でも中間計算値では切り詰め・無彩色化せず、
        # 最終描画時のみ HWB->sRGB 無彩色化および sRGB 切り詰めを行う。
        self.assertEqual(css_color("hwb(from red 0 60 60)"), "#808080")
        self.assertEqual(css_color("hwb(from red 0 150 0)"), "#ffffff")
        self.assertEqual(css_color("hwb(from red 0 -20 0)"), "#ff0000")
        self.assertEqual(css_color("hwb(from red 0 20 -20)"), "#ff3333")
        self.assertEqual(css_color("hwb(from hwb(from red 0 150 0) h calc(w - 150) b)"), "#ff0000")
        self.assertEqual(css_color("hwb(from hwb(from red 0 -20 0) h calc(w + 20) b)"), "#ff0000")
        self.assertEqual(
            css_color("hwb(from hwb(from red 120 60 60) h calc(w - 60) calc(b - 60))"),
            "#00ff00",
        )
        # キーワード由来の色相も欠落値 (none) を保持しつつ [0, 360) へ正規化する。
        self.assertEqual(
            css_color("hwb(from hwb(from hwb(from red 0 480 0) w 0 0) calc(h / 4) w b)"),
            "#ff8000",
        )
        self.assertEqual(
            css_color("hwb(from hwb(from hwb(from red 0 -60 0) w 0 0) calc(h / 2) w b)"),
            "#00ff80",
        )
        self.assertEqual(
            css_color("color-mix(in hwb, hwb(from hwb(from red 0 none 0) w 0 0), blue)"),
            "#0000ff",
        )
        norm_html = '<div style="color:hwb(from hwb(from hwb(from red 0 480 0) w 0 0) calc(h / 4) w b)">A</div>'
        norm_ref = '<div style="color:#ff8000">A</div>'
        self.assertEqual(layout(norm_html.encode(), 400, 100), layout(norm_ref.encode(), 400, 100))

    def test_currentcolor_and_compositing(self):
        self.assertEqual(css_color("hwb(from currentcolor h w b)"), CurrentColorMix("hwb(from currentcolor h w b)"))
        self.assertEqual(css_color("hwb(from currentcolor h w b)", "#00ff00"), "#00ff00")
        deferred_div = "hwb(from currentcolor calc(h / h * 120) w b)"
        self.assertEqual(css_color(deferred_div), CurrentColorMix(deferred_div))
        self.assertEqual(css_color(deferred_div, "#00ff00"), "#00ff00")

        # 解決時ゼロ除算のクランプ（opacity 併用・border 含む）
        fail_html = (
            '<div style="color:red;opacity:0.5;border:1px solid hwb(from currentcolor calc(1 / h) w b)">'
            '<span style="color:hwb(from currentcolor calc(1 / h) w b)">X</span></div>'
        )
        fail_ref = '<div style="color:red;opacity:0.5;border:1px solid currentcolor"><span>X</span></div>'
        self.assertEqual(layout(fail_html.encode(), 400, 100), layout(fail_ref.encode(), 400, 100))

        # color 自身への指定・opacity 併用・表列 <col> とセル背景・アルファ 0 背景なし扱い
        html = (
            '<div style="color:red">'
            '<div style="color:hwb(from currentcolor calc(h + 120) w b);'
            'background-color:hwb(from currentcolor h w b / 0.5);opacity:0.5">X</div></div>'
        )
        ref = (
            '<div style="color:red">'
            '<div style="color:#00ff00;background-color:rgba(0,255,0,0.5);opacity:0.5">X</div></div>'
        )
        self.assertEqual(layout(html.encode(), 400, 100), layout(ref.encode(), 400, 100))

        table_html = (
            '<table style="border-collapse:separate;border-spacing:0">'
            '<col style="background-color:hwb(from red h w b)">'
            '<tr><td style="background-color:hwb(from blue h w b / 0.5)">A</td>'
            '<td style="background-color:hwb(from red h w b / 0)">B</td></tr></table>'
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
            "hwb(from)",
            "hwb(from red)",
            "hwb(from red h w)",
            "hwb(from red h w b 0)",
            "hwb(from red h w b /)",
            "hwb(from red h w b / 0.5 0.5)",
            "hwb(from red h w b / 0.5 / 0.5)",
            "hwb(from red, h, w, b)",
            "hwba(from red h w b)",
            "hwb(h w b)",
            "hwb(from red r w b)",
            "hwb(from red h s b)",
            "hwb(from red h w l)",
            "hwb(from red 50% w b)",
            "hwb(from red h 120deg b)",
            "hwb(from red h w 120deg)",
            "hwb(from red h w b / 90deg)",
            "hwb(from red calc(h + 120deg) w b)",
            "hwb(from red calc(10% + 20%) w b)",
            "hwb(from red h calc(50% * 50%) b)",
            "hwb(from red h calc(100 / 50%) b)",
            "hwb(from red calc(h + 10px) w b)",
            "hwb(from red calc(h+10) w b)",
            "hwb(from red calc(h w b)",
            "color(from red --custom r g b)",
            "color(from red --custom r g b)",
            "color(from red --custom r g b)",
            "unsupported-color(red, blue)",
            "color(--custom 1 0 0)",
        ]
        for expr in invalid_cases:
            with self.subTest(expr=expr):
                self.assertIsNone(css_color(expr))

        html = '<div style="color:rgb(10 20 30);color:hwb(from red r w b)">A</div>'
        ref = '<div style="color:rgb(10 20 30)">A</div>'
        self.assertEqual(layout(html.encode(), 400, 100), layout(ref.encode(), 400, 100))

        # 相対 HWB の巨大有限値で color-mix 変換がオーバーフローしても ViewerError で落ちず棄却される。
        overflow_mix = "color-mix(in oklab, hwb(from red 0 -1e200 0), blue)"
        self.assertIsNone(css_color(overflow_mix))
        overflow_html = f'<div style="color:rgb(10 20 30);color:{overflow_mix}">A</div>'
        self.assertEqual(layout(overflow_html.encode(), 400, 100), layout(ref.encode(), 400, 100))

        # 入れ子深さ上限 MAX_COLOR_MIX_DEPTH = 8・MAX_CALC_DEPTH = 8・MAX_CALC_TOKENS = 64
        self.assertEqual(MAX_COLOR_MIX_DEPTH, 8)
        self.assertEqual(MAX_CALC_DEPTH, 8)
        self.assertEqual(MAX_CALC_TOKENS, 64)
        ok_nested = "hwb(from " * MAX_COLOR_MIX_DEPTH + "red" + " h w b)" * MAX_COLOR_MIX_DEPTH
        too_deep = "hwb(from " * (MAX_COLOR_MIX_DEPTH + 1) + "red" + " h w b)" * (MAX_COLOR_MIX_DEPTH + 1)
        self.assertEqual(css_color(ok_nested), "#ff0000")
        self.assertIsNone(css_color(too_deep))

        mix7 = "color-mix(in srgb, " * 7 + "red" + ")" * 7
        mix8 = "color-mix(in srgb, " * 8 + "red" + ")" * 8
        self.assertEqual(css_color(f"hwb(from {mix7} h w b)"), "#ff0000")
        self.assertIsNone(css_color(f"hwb(from {mix8} h w b)"))

        ok_calc = "hwb(from red calc(" + "(" * MAX_CALC_DEPTH + "h" + ")" * MAX_CALC_DEPTH + ") w b)"
        too_deep_calc = "hwb(from red calc(" + "(" * (MAX_CALC_DEPTH + 1) + "h" + ")" * (MAX_CALC_DEPTH + 1) + ") w b)"
        self.assertEqual(css_color(ok_calc), "#ff0000")
        self.assertIsNone(css_color(too_deep_calc))

        too_many_tokens = "hwb(from red calc(" + " + ".join(["1"] * 35) + ") w b)"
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
            ("hwb(0 60% 60%)", "#808080"),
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
