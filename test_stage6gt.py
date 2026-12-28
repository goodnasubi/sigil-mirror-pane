"""段6gt　rgb() / rgba() に相対色構文（from …）を追加する回帰試験。

CSS Color Module Level 5 §4.1・§4.4、CSS Color Module Level 4 §4.4・§12.2、
CSS Values and Units Module Level 4 §10.2 に従い、rgb() / rgba() の相対色構文、
成分キーワード r / g / b / alpha、calc() 内の型検査、欠落成分・ガマット外の扱い、
入れ子・color-mix() 連携・既存合成経路への接続を検証する。
"""

import unittest

from kagami import MAX_CALC_DEPTH, MAX_CALC_TOKENS, MAX_COLOR_MIX_DEPTH, CurrentColorMix, css_color, layout


class RelativeRgbTests(unittest.TestCase):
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
            ("rgb(from red calc(r + 10%) g b)", "rgb(from red 280.5 g b)"),
            ("rgb(from red calc(100 + 50%) g b)", "rgb(from red 227.5 g b)"),
            ("rgb(from red calc(r / 0) g b)", "rgb(from red 255 g b)"),
            ("rgb(from red calc(1e400) g b)", "rgb(from red 255 g b)"),
        ):
            with self.subTest(expr=expr):
                expected = css_color(reference, "#ff0000")
                self.assertIsNotNone(expected)
                self.assertEqual(css_color(expr, "#ff0000"), expected)

    def test_minimal_repro(self):
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:rgb(from red r g b)">A</td>'
            '<td style="background-color:rgb(from hsl(0 100% 50%) calc(r / 2) calc(g + 25) calc(b + 175) / calc(alpha - 0.1))">B</td>'
            '<td style="background-color:rgb(from rgb(10 20 30 / 0.5) b g r);'
            'color:rgba(from blue r g b / 50%);'
            'border:1px solid rgb(from currentcolor r g b)">C</td>'
            '</tr></table>'
        )
        ref = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:#ff0000">A</td>'
            '<td style="background-color:rgba(128,25,175,0.9)">B</td>'
            '<td style="background-color:rgba(30,20,10,0.5);color:rgba(0,0,255,0.5);'
            'border:1px solid rgba(0,0,255,0.5)">C</td>'
            '</tr></table>'
        )
        self.assertEqual(layout(html.encode(), 400, 100), layout(ref.encode(), 400, 100))

    def test_channel_keywords_and_calc(self):
        # r・g・b は 0〜255 基準、alpha は 0〜1 基準。対応しない位置・大小文字混在・calc() 内でも使える。
        cases = [
            ("rgb(from red r g b)", "#ff0000"),
            ("RGBA(FROM RED R G B)", "#ff0000"),
            ("rgb(from rgb(10 20 30) b g r)", "#1e140a"),
            ("rgb(from rgb(10 20 30 / 0.5) r g b)", ("#0a141e", 0.5)),
            ("rgb(from rgb(10 20 30 / 0.5) r g b / 1)", "#0a141e"),
            ("rgb(from rgb(10 20 30 / 0.5) r g b / alpha)", ("#0a141e", 0.5)),
            ("rgb(from rgb(10 20 30 / 0.5) r g b / 20%)", ("#0a141e", 0.2)),
            ("rgb(from rgb(10 20 30 / 0.5) r g b / calc(alpha * 0.5))", ("#0a141e", 0.25)),
            ("rgb(from rgb(10 20 30 / 0.5) r g b / calc(alpha * 50%))", ("#0a141e", 0.25)),
            ("rgb(from hsl(0 100% 50%) calc(r / 2) calc(g + 25) calc(b + 175) / calc(alpha - 0.1))", ("#8019af", 0.9)),
            # 対応しない位置での alpha / r 使用
            ("rgb(from rgb(10 20 30 / 0.5) calc(alpha * 200) g b / 1)", "#64141e"),
            ("rgb(from rgb(0.5 0 0) 255 0 0 / r)", ("#ff0000", 0.5)),
            # 数値と百分率の併用（チャネル間）と単項符号・入れ子 calc()
            ("rgb(from red r 50% 0)", "#ff8000"),
            ("rgb(from red calc(50% + 25%) 0 0)", "#bf0000"),
            ("rgb(from red calc(2 * 50%) 0 0)", "#ff0000"),
            ("rgb(from rgb(100 100 100) calc(calc(r + 20) * 2) calc(-1 * g + 200) calc(+50 + b))", "#f06496"),
            # アルファの [0, 1] 切り詰め
            ("rgb(from red r g b / 1.5)", "#ff0000"),
            ("rgb(from red r g b / -0.5)", ("#ff0000", 0.0)),
        ]
        for expr, expected in cases:
            with self.subTest(expr=expr):
                self.assertColorAlmostEqual(css_color(expr), expected)

    def test_origin_color_formats(self):
        cases = [
            ("rgb(from #0f0 r g b)", "#00ff00"),
            ("rgb(from #00ff0080 r g b)", ("#00ff00", 128 / 255.0)),
            ("rgb(from rgb(10, 20, 30) r g b)", "#0a141e"),
            ("rgb(from rgba(10, 20, 30, 0.5) r g b)", ("#0a141e", 0.5)),
            ("rgb(from hsl(120 100% 50%) r g b)", "#00ff00"),
            ("rgb(from hwb(240 0% 0%) r g b)", "#0000ff"),
            ("rgb(from lab(53.585% 0 0) r g b)", "#808080"),
            ("rgb(from lch(53.585% 0 0) r g b)", "#808080"),
            ("rgb(from oklab(62.7955% 0.224863 0.125846) r g b)", "#ff0000"),
            ("rgb(from oklch(62.7955% 0.257683 29.2339) r g b)", "#ff0000"),
            ("rgb(from color(srgb 0.5 0.25 0.25) r g b)", "#804040"),
            ("rgb(from color(srgb-linear 0.5 0.5 0.5) r g b)", "#bcbcbc"),
            ("rgb(from color(display-p3 0.5 0.25 0.25) r g b)", "#893b3e"),
            ("rgb(from color(display-p3-linear 0.5 0.5 0.5) r g b)", "#bcbcbc"),
            ("rgb(from color(a98-rgb 0.5 0.25 0.25) r g b)", "#923e3e"),
            ("rgb(from color(prophoto-rgb 0.5 0.25 0.25) r g b)", "#bb3550"),
            ("rgb(from color(rec2020 0.5 0.25 0.25) r g b)", "#932333"),
            ("rgb(from color(xyz 0.472 0.372 0.131) r g b)", "#f38854"),
            ("rgb(from color(xyz-d50 0.482 0.385 0.105) r g b)", "#ec8e56"),
            ("rgb(from transparent r g b)", ("#000000", 0.0)),
            ("rgb(from color-mix(in srgb, red, blue) r g b)", "#800080"),
            ("rgb(from color-mix(in srgb, red, lime, blue) r g b)", "#555555"),
            ("rgb(from rgb(from red calc(r - 55) 100 0 / 0.5) r g calc(b + 50))", ("#c86432", 0.5)),
        ]
        for expr, expected in cases:
            with self.subTest(expr=expr):
                self.assertColorAlmostEqual(css_color(expr), expected)

    def test_out_of_gamut_and_missing_components(self):
        # ガマット外: color(display-p3 1 0 0) の sRGB 換算値は R≈278.73, G≈-57.82, B≈-38.28。
        # 中間計算では切り詰めず、最終描画時のみ [0, 255] に切り詰める。
        self.assertEqual(css_color("rgb(from color(display-p3 1 0 0) r g b)"), "#ff0000")
        self.assertEqual(css_color("rgb(from color(display-p3 1 0 0) calc(r - 50) calc(g + 100) b)"), "#e52a00")
        self.assertEqual(
            css_color("rgb(from rgb(from color(display-p3 1 0 0) r g b) calc(r - 50) calc(g + 100) b)"),
            "#e52a00",
        )
        # 欠落成分 none: 単独参照は none を引き継ぎ（描画時は 0）、calc() 内では 0 として扱う。
        self.assertEqual(css_color("rgb(from rgb(none 20 30 / none) r g b)"), ("#00141e", 0.0))
        self.assertEqual(
            css_color("rgb(from rgb(none 20 30 / none) calc(r + 10) g b / calc(alpha + 0.5))"),
            ("#0a141e", 0.5),
        )
        self.assertEqual(css_color("rgb(from rgb(10 20 30) none g b / none)"), ("#00141e", 0.0))
        # color-mix() へ渡すと欠落成分・欠落アルファが補完される。
        self.assertEqual(
            css_color("color-mix(in srgb, rgb(from rgb(none 0 0 / none) r g b), rgb(200 0 100 / 0.5))"),
            ("#c80032", 0.5),
        )
        self.assertEqual(
            css_color("color-mix(in oklch, rgb(from red r g b), blue)"),
            css_color("color-mix(in oklch, red, blue)"),
        )
        self.assertEqual(
            css_color("color-mix(in srgb, rgb(from red calc(r - 55) 0 0), rgb(from blue 0 0 calc(b - 55)))"),
            "#640064",
        )

    def test_currentcolor_and_compositing(self):
        self.assertEqual(css_color("rgb(from currentcolor r g b)"), CurrentColorMix("rgb(from currentcolor r g b)"))
        self.assertEqual(css_color("rgb(from currentcolor r g b)", "#4080c0"), "#4080c0")
        self.assertEqual(
            css_color("color-mix(in srgb, rgb(from currentcolor r g b), white)"),
            CurrentColorMix("color-mix(in srgb, rgb(from currentcolor r g b), white)"),
        )
        # color 自身に書いた場合は親の継承値で解決し、子・background-color・border はその結果を参照する。
        html = (
            '<div style="color:rgb(200 100 50)">'
            '<div style="color:rgb(from currentcolor calc(r - 100) g b);'
            'background-color:rgb(from currentcolor r g b / 0.5);opacity:0.5">'
            '<span>X</span></div></div>'
        )
        ref = (
            '<div style="color:rgb(200 100 50)">'
            '<div style="color:rgb(100 100 50);background-color:rgba(100,100,50,0.5);opacity:0.5">'
            '<span>X</span></div></div>'
        )
        self.assertEqual(layout(html.encode(), 400, 100), layout(ref.encode(), 400, 100))

        # 表列 <col> とセル背景との合成、およびアルファ 0 の背景なし扱い
        table_html = (
            '<table style="border-collapse:separate;border-spacing:0">'
            '<col style="background-color:rgb(from red r g b)">'
            '<tr><td style="background-color:rgb(from blue r g b / 0.5)">A</td>'
            '<td style="background-color:rgb(from red r g b / 0)">B</td></tr></table>'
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
            "rgb(from)",
            "rgb(from red)",
            "rgb(from red r g)",
            "rgb(from red r g b 0)",
            "rgb(from red r g b /)",
            "rgb(from red r g b / 0.5 0.5)",
            "rgb(from red r g b / 0.5 / 0.5)",
            "rgb(from red, r, g, b)",
            "rgb(r g b)",
            "rgb(from red r g h)",
            "rgb(from red calc(50% * 50%) g b)",
            "rgb(from red calc(100 / 50%) g b)",
            "rgb(from red calc(r + 10px) g b)",
            "rgb(from red calc(r+10) g b)",
            "rgb(from red calc(r g b)",
            "color(from red --custom r g b)",
            "color(from red --custom r g b)",
            "color(from red --custom r g b)",
            "unsupported-color(red, blue)",
            "color(--custom 1 0 0)",
        ]
        for expr in invalid_cases:
            with self.subTest(expr=expr):
                self.assertIsNone(css_color(expr))

        # 無効な宣言だけが無視され、先行の有効な規則が維持されること。
        html = '<div style="color:rgb(10 20 30);color:rgb(from red r g h)">A</div>'
        ref = '<div style="color:rgb(10 20 30)">A</div>'
        self.assertEqual(layout(html.encode(), 400, 100), layout(ref.encode(), 400, 100))

        # 深さ上限 MAX_COLOR_MIX_DEPTH = 8・MAX_CALC_DEPTH = 8・MAX_CALC_TOKENS = 64 を超えると無効。
        self.assertEqual(MAX_COLOR_MIX_DEPTH, 8)
        self.assertEqual(MAX_CALC_DEPTH, 8)
        self.assertEqual(MAX_CALC_TOKENS, 64)
        ok_nested = "rgb(from " * MAX_COLOR_MIX_DEPTH + "red" + " r g b)" * MAX_COLOR_MIX_DEPTH
        too_deep = "rgb(from " * (MAX_COLOR_MIX_DEPTH + 1) + "red" + " r g b)" * (MAX_COLOR_MIX_DEPTH + 1)
        self.assertEqual(css_color(ok_nested), "#ff0000")
        self.assertIsNone(css_color(too_deep))

        ok_calc = "rgb(from red calc(" + "(" * MAX_CALC_DEPTH + "r" + ")" * MAX_CALC_DEPTH + ") g b)"
        too_deep_calc = "rgb(from red calc(" + "(" * (MAX_CALC_DEPTH + 1) + "r" + ")" * (MAX_CALC_DEPTH + 1) + ") g b)"
        self.assertEqual(css_color(ok_calc), "#ff0000")
        self.assertIsNone(css_color(too_deep_calc))

        too_many_tokens = "rgb(from red calc(" + " + ".join(["1"] * 35) + ") g b)"
        self.assertIsNone(css_color(too_many_tokens))

    def test_existing_syntaxes_preserved(self):
        cases = [
            ("red", "#ff0000"),
            ("#123", "#112233"),
            ("#1234", ("#112233", 0x44 / 255.0)),
            ("rgb(300 -10 127.5 / 1.5)", "#ff0080"),
            ("rgb(none 128 0 / none)", ("#008000", 0.0)),
            ("hsl(120 100% 50%)", "#00ff00"),
            ("hwb(0 0% 0%)", "#ff0000"),
            ("lab(100% 0 0)", "#ffffff"),
            ("lch(0% 0 0)", "#000000"),
            ("oklab(100% 0 0)", "#ffffff"),
            ("oklch(0% 0 0)", "#000000"),
            ("color(display-p3 1 0 0)", "#ff0000"),
            ("color(display-p3-linear .5 .5 .5)", "#bcbcbc"),
            ("color-mix(in srgb, red, blue)", "#800080"),
            ("color-mix(red, blue)", "#8c53a2"),
            ("color-mix(in hsl longer hue, red, blue)", "#00ff00"),
            ("color-mix(in srgb, currentcolor, blue)", CurrentColorMix("color-mix(in srgb, currentcolor, blue)")),
            ("color-mix(in srgb, red, lime, blue)", "#555555"),
            ("transparent", None),
        ]
        for expr, expected in cases:
            with self.subTest(expr=expr):
                self.assertColorAlmostEqual(css_color(expr), expected)

    def test_review_findings_regression(self):
        # P2 (5067768136): currentcolor を分母に使う遅延計算を構文解析時に拒否しない。
        expr = "rgb(from currentcolor calc(r / r * 128) g b)"
        self.assertEqual(css_color(expr), CurrentColorMix(expr))
        self.assertEqual(css_color(expr, "#ff0000"), "#800000")
        mix_expr = f"color-mix(in srgb, {expr}, white)"
        self.assertEqual(css_color(mix_expr), CurrentColorMix(mix_expr))
        self.assertEqual(css_color(mix_expr, "#ff0000"), "#c08080")
        # 段6hk: 定数ゼロ除算も currentcolor 解決後にクランプする。
        for expr in ("rgb(from currentcolor calc(r / 0) g b)",
                     "color-mix(in srgb, currentcolor, rgb(from red calc(1 / 0) 0 0))"):
            self.assertEqual(css_color(expr), CurrentColorMix(expr))
            self.assertEqual(css_color(expr, "#ff0000"), "#ff0000")

        # 1 / (255 - 255) は正の無限大なので赤成分は 255。
        fail_html = (
            '<div style="color:red;opacity:0.5">Before'
            '<span style="color:rgb(from currentcolor calc(1 / (r - 255)) 0 0)">X</span>'
            'After</div>'
        )
        fail_ref = '<div style="color:red;opacity:0.5">Before<span>X</span>After</div>'
        self.assertEqual(layout(fail_html.encode(), 400, 100), layout(fail_ref.encode(), 400, 100))

        border_fail_html = (
            '<div style="color:red;border:1px solid rgb(from currentcolor calc(1 / (r - 255)) 0 0)">B</div>'
        )
        border_fail_ref = '<div style="color:red;border:1px solid red">B</div>'
        self.assertEqual(layout(border_fail_html.encode(), 400, 100), layout(border_fail_ref.encode(), 400, 100))

        # P2 (5067850391): opacity < 1 のとき枠色フォールバックで opacity を二重適用しない。
        border_opacity_html = (
            '<div style="color:red;opacity:0.5;border:1px solid rgb(from currentcolor calc(1 / (r - 255)) 0 0)">B</div>'
        )
        border_opacity_ref = '<div style="color:red;opacity:0.5;border:1px solid currentcolor">B</div>'
        self.assertEqual(layout(border_opacity_html.encode(), 400, 100), layout(border_opacity_ref.encode(), 400, 100))

        # P2 (5067768143): 相対色と color-mix() の入れ子深さ上限 MAX_COLOR_MIX_DEPTH = 8 を向きに依らず統一。
        mix7 = "color-mix(in srgb, " * 7 + "red" + ")" * 7
        mix8 = "color-mix(in srgb, " * 8 + "red" + ")" * 8
        rel7 = "rgb(from " * 7 + "red" + " r g b)" * 7
        rel8 = "rgb(from " * 8 + "red" + " r g b)" * 8
        self.assertEqual(css_color(f"rgb(from {mix7} r g b)"), "#ff0000")
        self.assertIsNone(css_color(f"rgb(from {mix8} r g b)"))
        self.assertEqual(css_color(f"color-mix(in srgb, {rel7}, red)"), "#ff0000")
        self.assertIsNone(css_color(f"color-mix(in srgb, {rel8}, red)"))

        # P3 (5067768146): 百分率変換時の中間オーバーフローを防ぎ、変換後の有限性を検証する。
        self.assertEqual(css_color("rgb(from rgb(from red calc(1e306%) 0 0) calc(r / 1e306) 0 0)"), "#030000")
        self.assertEqual(css_color("rgb(from red calc(1e308%) 0 0)"), "#ff0000")


if __name__ == "__main__":
    unittest.main()
