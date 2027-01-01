"""段6gs　color-mix() に1色・3色以上の多色混合を追加する回帰試験。

CSS Color Module Level 5 §3.2〜3.3・CSS Values and Units Module Level 5 §6.1・
CSS Color Module Level 4 §13 に従い、1色・3色以上の color-mix() について
割合正規化・逐次混合の順序・欠落／powerless 成分の伝播・アルファ事前乗算補間・
既存合成経路への接続を検証する。
"""

import unittest

from kagami import MAX_COLOR_MIX_DEPTH, CurrentColorMix, css_color, layout


class ColorMixMultiTests(unittest.TestCase):
    def assertColorAlmostEqual(self, actual, expected, places=9):
        if isinstance(expected, tuple):
            self.assertIsInstance(actual, tuple)
            self.assertEqual(actual[0], expected[0])
            self.assertAlmostEqual(actual[1], expected[1], places=places)
        else:
            self.assertEqual(actual, expected)

    def test_minimal_repro(self):
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:color-mix(in srgb, red, lime, blue)">A</td>'
            '<td style="background-color:color-mix(in srgb, red 50%)">B</td>'
            '<td style="background-color:color-mix(in oklch, red 50%, lime 25%, blue 25%);'
            'color:color-mix(red, white, black);'
            'border:1px solid color-mix(in hsl longer hue, red, lime, blue)">C</td>'
            '</tr></table>'
        )
        ref = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:#555555">A</td>'
            '<td style="background-color:rgba(255,0,0,0.5)">B</td>'
            '<td style="background-color:#ff0012;color:#9b5b52;border:1px solid #ff0000">C</td>'
            '</tr></table>'
        )
        self.assertEqual(layout(html.encode(), 400, 100), layout(ref.encode(), 400, 100))

    def test_single_color_mix(self):
        # 1色の color-mix(): 割合省略・100%・100%未満でのアルファ調整・0%・入力アルファ・none 成分・none アルファ。
        cases = [
            ("color-mix(in srgb, red)", "#ff0000"),
            ("color-mix(red)", "#ff0000"),
            ("COLOR-MIX(IN SRGB, red 100%)", "#ff0000"),
            ("color-mix(in srgb, 100% red)", "#ff0000"),
            ("color-mix(in srgb, red 50%)", ("#ff0000", 0.5)),
            ("color-mix(in srgb, 25% blue)", ("#0000ff", 0.25)),
            ("color-mix(red 50%)", ("#ff0000", 0.5)),
            ("color-mix(in srgb, red 0%)", ("#ff0000", 0.0)),
            ("color-mix(in srgb, rgb(255 0 0 / 0.6) 50%)", ("#ff0000", 0.3)),
            ("color-mix(in srgb-linear, red 50%)", ("#ff0000", 0.5)),
            ("color-mix(in oklch, red 50%)", ("#ff0000", 0.5)),
            ("color-mix(in hsl, red 50%)", ("#ff0000", 0.5)),
            ("color-mix(in srgb, rgb(none 128 0) 50%)", ("#008000", 0.5)),
            ("color-mix(in srgb, rgb(255 0 0 / none) 50%)", ("#ff0000", 0.0)),
            # 1色 color-mix() が入れ子の内側にあるとき、欠落成分・powerless 色相・none アルファを外側へ引き継ぐ。
            ("color-mix(in srgb, color-mix(in srgb, rgb(none 0 0)), rgb(255 0 0))", "#ff0000"),
            ("color-mix(in oklch, color-mix(in oklch, white), blue)", "#74a3ff"),
            ("color-mix(in srgb, color-mix(in srgb, rgb(255 0 0 / none)), rgb(0 0 255 / 0.5))", ("#800080", 0.5)),
            ("color-mix(in srgb, color-mix(in srgb, red 50%), blue)", ("#5500aa", 0.75)),
        ]
        for expr, expected in cases:
            with self.subTest(expr=expr):
                self.assertColorAlmostEqual(css_color(expr), expected)

    def test_percentage_normalization_multi(self):
        # CSS Values 5 §6.1 / CSS Color 5 §3.2〜3.3 の割合正規化（全省略・一部省略・100%超・100%未満・合計0%）。
        cases = [
            # 全省略（等分配）
            ("color-mix(in srgb, red, lime, blue)", "#555555"),
            ("color-mix(in srgb, red, lime, blue, white)", "#808080"),
            # 一部省略・指定合計 < 100%: 40%, 30%, 30%
            ("color-mix(in srgb, red 40%, lime, blue)", "#664d4d"),
            ("color-mix(in srgb, 40% red, lime, blue)", "#664d4d"),
            # 一部省略・指定合計 == 100%: 60%, 40%, 0%
            ("color-mix(in srgb, red 60%, lime 40%, blue)", "#996600"),
            # 一部省略・指定合計 > 100%: specified_sum は 100% で頭打ちのため省略は 0%、60/110 と 50/110 に正規化
            ("color-mix(in srgb, red 60%, lime, blue 50%)", "#8b0074"),
            ("color-mix(in srgb, red 60%, lime, white, blue 50%)", "#8b0074"),
            # 合計 100% 超: 80%, 60%, 60% -> 40%, 30%, 30%
            ("color-mix(in srgb, red 80%, lime 60%, blue 60%)", "#664d4d"),
            # 合計 100% 未満: 20%, 20%, 20% -> 各 1/3、alpha_mult = 0.6
            ("color-mix(in srgb, red 20%, 20% lime, blue 20%)", ("#555555", 0.6)),
            # 合計 0%: 逐次 0.5 補間 -> ((0.5, 0.5, 0) と (0, 0, 1) の中点 = (0.25, 0.25, 0.5)) / 0
            ("color-mix(in srgb, red 0%, lime 0%, blue 0%)", ("#404080", 0.0)),
            # 一部 0% と非 0%
            ("color-mix(in srgb, red 0%, lime 0%, blue 50%)", ("#0000ff", 0.5)),
            ("color-mix(in srgb, red 0%, lime 0%, blue 100%)", "#0000ff"),
            ("color-mix(in srgb, red 0%, lime, blue)", "#008080"),
        ]
        for expr, expected in cases:
            with self.subTest(expr=expr):
                self.assertColorAlmostEqual(css_color(expr), expected)

        # 極小の正の割合合計で正規化係数がオーバーフローせず、有効宣言として解決されること。
        tiny_cases = [
            ("color-mix(in srgb, red 1e-307%)", ("#ff0000", 1e-309)),
            ("color-mix(in srgb, red 1e-307%, blue 1e-307%)", ("#800080", 2e-309)),
            ("color-mix(in srgb, red 1e-307%, lime 1e-307%, blue 1e-307%)", ("#555555", 3e-309)),
        ]
        for expr, expected in tiny_cases:
            with self.subTest(expr=expr):
                self.assertEqual(css_color(expr), expected)
        # 極小割合の背景宣言が無効扱いにならず先行背景を上書きすること。
        tiny_html = '<p style="background-color:red;background-color:color-mix(in srgb, red 1e-307%, blue 1e-307%)">A</p>'
        tiny_ref = '<p style="background-color:rgba(128,0,128,2e-309)">A</p>'
        self.assertEqual(layout(tiny_html.encode(), 320, 100), layout(tiny_ref.encode(), 320, 100))

        # 累積割合が次色割合より極端に小さくても、w1 = acc_pct / combined により寄与が消えないこと。
        self.assertEqual(css_color("color-mix(in srgb, color(srgb 1e17 0 0) 1e-15%, blue 100%)"), "#ff00ff")
        self.assertEqual(css_color("color-mix(in srgb, blue 100%, color(srgb 1e17 0 0) 1e-15%)"), "#ff00ff")
        self.assertEqual(
            css_color("color-mix(in srgb, color(srgb 1e17 0 0) 1e-15%, color(srgb 0 1e17 0) 1e-15%, blue 100%)"),
            "#ffffff",
        )

        # 先頭2色が微小割合で後続が大きい場合でも、全体正規化でゼロへ丸めず 1:2 の比を保持すること。
        subnormal_expr = "color-mix(in srgb, red 1e-322%, blue 2e-322%, rgb(none 0 0) 100%)"
        self.assertEqual(css_color(subnormal_expr), "#550000")
        self.assertEqual(
            layout(f'<p style="background-color:{subnormal_expr}">A</p>'.encode(), 320, 100),
            layout(b'<p style="background-color:#550000">A</p>', 320, 100),
        )

    def test_sequential_order_and_hue_methods(self):
        # 直交空間では順序に依らず重み付き平均と一致する（W3C CSS Color 5 §3.3 の例も含む）。
        self.assertEqual(css_color("color-mix(in oklab, teal, olive, blue)"),
                         css_color("color-mix(in oklab, blue, teal, olive)"))
        self.assertEqual(css_color("color-mix(in oklab, teal, olive, blue)"),
                         css_color("oklab(52.53% -0.0550 -0.0720)"))
        for space in ("srgb", "srgb-linear", "oklab", "lab", "xyz", "xyz-d50", "xyz-d65",
                      "display-p3", "display-p3-linear", "a98-rgb", "prophoto-rgb", "rec2020"):
            with self.subTest(space=space):
                c_abc = css_color(f"color-mix(in {space}, red 50%, lime 30%, blue 20%)")
                c_cba = css_color(f"color-mix(in {space}, blue 20%, lime 30%, red 50%)")
                self.assertIsNotNone(c_abc)
                self.assertEqual(c_abc, c_cba)

        # 極座標空間では逐次混合の順序が色相補間の結果に影響する。
        # hsl shorter: (0,120)->60, (60,240 @ 2/3:1/3)->120 (#00ff00) vs (0,240)->300, (300,120 @ 2/3:1/3)->240 (#0000ff)
        self.assertEqual(css_color("color-mix(in hsl, red, lime, blue)"), "#00ff00")
        self.assertEqual(css_color("color-mix(in hsl, red, blue, lime)"), "#0000ff")
        self.assertEqual(css_color("color-mix(in hsl shorter hue, red, lime, blue)"), "#00ff00")
        # hsl longer: (0,120)->240, (240,240 @ 2/3:1/3 with +360 on b)->0 (#ff0000)
        self.assertEqual(css_color("color-mix(in hsl longer hue, red, lime, blue)"), "#ff0000")
        # hsl increasing: (0,240)->120, (120,120)->120 (#00ff00)
        self.assertEqual(css_color("color-mix(in hsl increasing hue, red, blue, lime)"), "#00ff00")
        # hsl decreasing: (0,120)->(360,120)->240, (240,240)->240 (#0000ff)
        self.assertEqual(css_color("color-mix(in hsl decreasing hue, red, lime, blue)"), "#0000ff")
        # oklch でも順序依存。
        self.assertEqual(css_color("color-mix(in oklch, red, lime, blue)"), "#00b600")
        self.assertEqual(css_color("color-mix(in oklch, red, blue, lime)"), "#ff0018")
        # hwb・lch でも順序依存。
        self.assertNotEqual(
            css_color("color-mix(in hwb, red, lime, blue)"),
            css_color("color-mix(in hwb, red, blue, lime)"),
        )
        self.assertNotEqual(
            css_color("color-mix(in lch, lch(60 50 0), lch(60 50 120), lch(60 50 240))"),
            css_color("color-mix(in lch, lch(60 50 0), lch(60 50 240), lch(60 50 120))"),
        )

    def test_all_spaces_nested_currentcolor_and_missing_propagation(self):
        # 直交12空間・極座標4空間・省略形すべてで1色・3色が同じ色のまま返る。
        spaces = (
            "srgb", "srgb-linear", "oklab", "oklch", "lab", "lch", "hsl", "hwb",
            "xyz", "xyz-d50", "xyz-d65", "display-p3", "display-p3-linear",
            "a98-rgb", "prophoto-rgb", "rec2020",
        )
        for space in spaces:
            with self.subTest(space=space):
                self.assertEqual(css_color(f"color-mix(in {space}, #3a7f21)"), "#3a7f21")
                self.assertEqual(css_color(f"color-mix(in {space}, #3a7f21, #3a7f21, #3a7f21)"), "#3a7f21")
        self.assertEqual(css_color("color-mix(#3a7f21)"), "#3a7f21")
        self.assertEqual(css_color("color-mix(#3a7f21, #3a7f21, #3a7f21)"), "#3a7f21")

        # 欠落成分・powerless 成分の逐次伝播。
        # white・black の powerless 色相は 1 段目で none のまま残り、2 段目で blue の色相を引き継ぐ。
        self.assertEqual(css_color("color-mix(in oklch, white, black, blue)"), "#405c9a")
        # red と white の 1 段目で white の色相が red から補われ、2 段目で blue と補間される。
        self.assertEqual(css_color("color-mix(in oklch, red, white, blue)"), "#ec62b2")
        # sRGB での欠落成分の逐次伝播（1段目で両方 none -> none 維持 -> 2段目で補完 vs 1段目で補完 -> 2段目で補間）。
        self.assertEqual(css_color("color-mix(in srgb, rgb(none 0 0), rgb(none 255 0), rgb(255 0 0))"), "#ff5500")
        self.assertEqual(css_color("color-mix(in srgb, rgb(255 0 0), rgb(none 255 0), rgb(0 0 255))"), "#aa5555")
        # 全色欠落は入れ子の外側へ引き継がれる。
        self.assertEqual(
            css_color("color-mix(in srgb, color-mix(in srgb, rgb(none 0 0), rgb(none 0 0), rgb(none 0 0)), red)"),
            "#ff0000",
        )

        # 入れ子の組み合わせ（WPT color-mix-variadic-computed-integration と同値）。
        self.assertEqual(css_color("color-mix(in srgb, color-mix(in srgb, red, lime, blue), white)"), "#aaaaaa")
        self.assertEqual(css_color("color-mix(in srgb, color-mix(in srgb, black, white), black, white)"), "#808080")
        self.assertEqual(css_color("color-mix(in srgb, color-mix(in srgb, white), black, black)"), "#555555")

        # 入れ子深さ上限 MAX_COLOR_MIX_DEPTH = 8 を維持。
        self.assertEqual(MAX_COLOR_MIX_DEPTH, 8)
        ok_nested = "color-mix(in srgb, " * MAX_COLOR_MIX_DEPTH + "red" + ")" * MAX_COLOR_MIX_DEPTH
        too_deep = "color-mix(in srgb, " * (MAX_COLOR_MIX_DEPTH + 1) + "red" + ")" * (MAX_COLOR_MIX_DEPTH + 1)
        self.assertEqual(css_color(ok_nested), "#ff0000")
        self.assertIsNone(css_color(too_deep))

        # currentcolor を含む 1色・3色混合（直接・入れ子・レイアウト）。
        self.assertIsInstance(css_color("color-mix(in srgb, currentcolor 50%)"), CurrentColorMix)
        self.assertIsInstance(css_color("color-mix(in srgb, currentcolor, lime, blue)"), CurrentColorMix)
        self.assertColorAlmostEqual(css_color("color-mix(in srgb, currentcolor 50%)", "#ff0000"), ("#ff0000", 0.5))
        self.assertEqual(css_color("color-mix(in srgb, currentcolor, lime, blue)", "#ff0000"), "#555555")
        cc_html = (
            '<div style="color:red">'
            '<p style="background-color:color-mix(in srgb, currentcolor, lime, blue);'
            'border:1px solid color-mix(in srgb, currentcolor 50%)">A</p>'
            '</div>'
        )
        cc_ref = (
            '<div style="color:red">'
            '<p style="background-color:#555555;border:1px solid rgba(255,0,0,0.5)">A</p>'
            '</div>'
        )
        self.assertEqual(layout(cc_html.encode(), 320, 100), layout(cc_ref.encode(), 320, 100))

    def test_alpha_premultiplication_opacity_and_table_column(self):
        # 3色半透明の事前乗算補間（合計100%・合計100%未満・極座標の色相非事前乗算）。
        self.assertColorAlmostEqual(
            css_color("color-mix(in srgb, rgb(255 0 0 / 0.8) 50%, rgb(0 255 0 / 0.4) 25%, rgb(0 0 255 / 0.2) 25%)"),
            ("#b92e17", 0.55),
        )
        self.assertColorAlmostEqual(
            css_color("color-mix(in srgb, rgb(255 0 0 / 0.8) 20%, rgb(0 255 0 / 0.4) 20%, rgb(0 0 255 / 0.2) 20%)"),
            ("#924924", 0.28),
        )
        # 極座標 HSL では色相は事前乗算されないため、H=(0,120)->60, (60,240)->120、S=100%, L=50% のまま alpha=(0.8+0.4+0.2)/3。
        self.assertColorAlmostEqual(
            css_color("color-mix(in hsl, hsl(0 100% 50% / 0.8), hsl(120 100% 50% / 0.4), hsl(240 100% 50% / 0.2))"),
            ("#00ff00", 1.4 / 3.0),
        )

        # opacity 併用・表列 <col>・セル背景との合成。
        html = (
            '<table style="background-color:yellow">'
            '<col style="background-color:blue">'
            '<tr><td style="background-color:color-mix(in srgb, red 20%, lime 20%, blue 20%);'
            'color:color-mix(in srgb, red 50%);opacity:.5">A</td>'
            '<td style="background-color:color-mix(in srgb, red 0%, lime 0%, blue 0%)">B</td></tr></table>'
        )
        ref = (
            '<table style="background-color:yellow">'
            '<col style="background-color:blue">'
            '<tr><td style="background-color:rgba(85,85,85,0.6);'
            'color:rgba(255,0,0,0.5);opacity:.5">A</td>'
            '<td>B</td></tr></table>'
        )
        self.assertEqual(layout(html.encode(), 320, 100), layout(ref.encode(), 320, 100))

        # 不透明な多色混合でアルファに丸め誤差が蓄積せず、@container style() の完全一致が成立すること。
        six_red = "color-mix(in srgb, red, red, red, red, red, red)"
        self.assertEqual(css_color(six_red), "#ff0000")
        self.assertEqual(css_color("color-mix(in srgb, red 10%, red, red, red, red, red, red, red)"), "#ff0000")
        style_html = (
            '<style>'
            f'.c {{ container-type: inline-size; color: {six_red}; }}'
            '@container style(color: red) { .child { color: blue; } }'
            '</style>'
            '<div class="c"><p class="child">A</p></div>'
        )
        style_ref = '<div style="color:red"><p style="color:blue">A</p></div>'
        self.assertEqual(layout(style_html.encode(), 320, 100), layout(style_ref.encode(), 320, 100))

    def test_invalid_declarations_and_existing_syntaxes(self):
        invalid = (
            "color-mix()",
            "color-mix(in srgb)",
            "color-mix(in srgb, )",
            "color-mix(, red, blue)",
            "color-mix(in, red, blue)",
            "color-mix(in unknown, red, lime, blue)",
            "color-mix(in srgb longer hue, red, lime, blue)",
            "color-mix(in hsl longer, red, lime, blue)",
            "color-mix(in hsl sideways hue, red, lime, blue)",
            "color-mix(in srgb, red, lime, blue,)",
            "color-mix(in srgb, red, , blue)",
            "color-mix(in srgb, red 10% 20%, lime, blue)",
            "color-mix(in srgb, 10% red 20%, lime, blue)",
            "color-mix(in srgb, red -1%, lime, blue)",
            "color-mix(in srgb, red 101%, lime, blue)",
            "color-mix(in srgb, red 10px, lime, blue)",
            "color-mix(in srgb, red NaN%, lime, blue)",
            "color-mix(in srgb, red inf%, lime, blue)",
            "color-mix(in srgb, red 1e999%, lime, blue)",
            "color-mix(in srgb, red, lime, blue",
            "color-mix(in srgb, red, lime, blue))",
            "color-mix(in srgb, unsupported-color(red, blue), lime, blue)",
            "color-mix(in srgb, color(from red --custom r g b), lime, blue)",
            "color-mix(in srgb, color(from red --custom r g b), lime, blue)",
            "color-mix(in srgb, color(--custom 1 0 0), lime, blue)",
            "color-mix(in srgb, color(--custom 1 0 0))",
        )
        for bad in invalid:
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))

        # 不正な宣言だけを無視し、後続の有効な宣言が効く。
        html = (
            '<p style="color:#112233;color:color-mix(in srgb, color(--custom 1 0 junk), lime, blue);'
            'background-color:color-mix(in srgb, red 50%)">A</p>'
        )
        ref = '<p style="color:#112233;background-color:rgba(255,0,0,0.5)">A</p>'
        self.assertEqual(layout(html.encode(), 320, 100), layout(ref.encode(), 320, 100))

        # @supports での判定。
        sup_html = (
            '<style>'
            '@supports (color: color-mix(in srgb, red, lime, blue)) { .a { color: green; } }'
            '@supports (color: color-mix(in srgb, red 50%)) { .b { color: blue; } }'
            '@supports (color: color-mix(in srgb)) { .c { color: red; } }'
            '</style>'
            '<p class="a">A</p><p class="b">B</p><p class="c">C</p>'
        )
        sup_ref = '<p style="color:green">A</p><p style="color:blue">B</p><p>C</p>'
        self.assertEqual(layout(sup_html.encode(), 320, 100), layout(sup_ref.encode(), 320, 100))

        # 既存色構文の現行維持。
        self.assertEqual(css_color("purple"), "#800080")
        self.assertEqual(css_color("#123456"), "#123456")
        self.assertEqual(css_color("rgb(255 0 128 / 0.5)"), ("#ff0080", 0.5))
        self.assertEqual(css_color("oklch(0.627955 0.257683 29.2339)"), "#ff0000")
        self.assertEqual(css_color("hwb(0 0% 0%)"), "#ff0000")
        self.assertEqual(css_color("color(display-p3-linear .5 .5 .5)"), "#bcbcbc")
        self.assertEqual(css_color("rgb(none 255 0)"), "#00ff00")
        self.assertEqual(css_color("color-mix(in srgb, red, blue)"), "#800080")
        self.assertEqual(css_color("color-mix(red, blue)"), "#8c53a2")
        self.assertEqual(css_color("color-mix(red, blue)"), css_color("color-mix(in oklab, red, blue)"))
        self.assertEqual(css_color("color-mix(in hsl longer hue, red, blue)"), "#00ff00")
        self.assertEqual(css_color("color-mix(in srgb, currentcolor, white)", "#0000ff"), "#8080ff")
        self.assertIsNone(css_color("transparent"))
        self.assertIsNone(css_color("currentcolor"))


if __name__ == "__main__":
    unittest.main()
