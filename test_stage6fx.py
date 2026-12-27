"""段6fx　color-mix(in srgb, ...) と、段6ey〜6fwの合成経路への接続の回帰。"""

import unittest

from kagami import css_color, layout


def text_run(runs, text):
    return next(r for r in runs if r.get("text") == text)


def fills(runs):
    return [f for r in runs for f in r.get("fills", ())]


def borders(runs):
    return [b for r in runs for b in r.get("borders", ())]


class ColorMixSrgbTests(unittest.TestCase):
    def test_percentage_normalization_and_positions(self):
        # CSS Color 5 §3.2 / §3.3 の独立検算値。
        cases = [
            # 両方省略 → 各 50%
            ("color-mix(in srgb, red, blue)", "#800080"),
            ("color-mix(in srgb, white, black)", "#808080"),
            # 片方省略（前後どちらの位置でも可）
            ("color-mix(in srgb, red 30%, blue)", "#4c00b2"),
            ("color-mix(in srgb, 30% red, blue)", "#4c00b2"),
            ("color-mix(in srgb, red, blue 70%)", "#4c00b2"),
            ("color-mix(in srgb, red, 70% blue)", "#4c00b2"),
            ("color-mix(in srgb, red 0%, blue)", "#0000ff"),
            ("color-mix(in srgb, red 100%, blue)", "#ff0000"),
            ("color-mix(in srgb, red, blue 0%)", "#ff0000"),
            ("color-mix(in srgb, red, blue 100%)", "#0000ff"),
            # 両方指定・合計 100%
            ("color-mix(in srgb, red 30%, blue 70%)", "#4c00b2"),
            ("color-mix(in srgb, 30% red, 70% blue)", "#4c00b2"),
            # 合計 100% 超 → 正規化（alpha_mult = 1）
            ("color-mix(in srgb, red 80%, blue 80%)", "#800080"),
            ("color-mix(in srgb, red 60%, blue 100%)", "#60009f"),
            # 合計 100% 未満 → 正規化＋アルファ乗数（total / 100）
            ("color-mix(in srgb, #f00 25%, #00f 25%)", ("#800080", 0.5)),
            ("color-mix(in srgb, red 20%, blue 60%)", ("#4000bf", 0.8)),
            ("color-mix(in srgb, red 0%, blue 50%)", ("#0000ff", 0.5)),
            # 合計 0%（現行 CSS Color 5 §3.3: leftover=100%, alpha_mult=0, progress=0.5）
            ("color-mix(in srgb, red 0%, blue 0%)", ("#800080", 0.0)),
        ]
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(value), expected)

    def test_premultiplied_alpha_interpolation(self):
        # CSS Color 5 §3.5 の仕様例:
        # rgb(100% 0% 0% / 0.7) 25%, rgb(0% 100% 0% / 0.2) 75%
        # -> premultiplied [0.175, 0.150, 0], alpha=0.325 -> un-premultiplied [0.53846, 0.46154, 0] -> #897600
        color_a, alpha_a = css_color("color-mix(in srgb, rgb(100% 0% 0% / 0.7) 25%, rgb(0% 100% 0% / 0.2))")
        self.assertEqual(color_a, "#897600")
        self.assertAlmostEqual(alpha_a, 0.325, places=12)

        # 20% + 60% = 80%（alpha_mult = 0.8 を un-premultiply の後に適用 → alpha = 0.325 * 0.8 = 0.26）
        color_b, alpha_b = css_color("color-mix(in srgb, rgb(100% 0% 0% / 0.7) 20%, rgb(0% 100% 0% / 0.2) 60%)")
        self.assertEqual(color_b, "#897600")
        self.assertAlmostEqual(alpha_b, 0.26, places=12)

        # transparent との事前乗算補間（黒が混ざらず赤のまま半透明）
        self.assertEqual(css_color("color-mix(in srgb, red, transparent)"), ("#ff0000", 0.5))
        c_t, a_t = css_color("color-mix(in srgb, transparent, blue 40%)")
        self.assertEqual(c_t, "#0000ff")
        self.assertAlmostEqual(a_t, 0.4, places=12)

        # 同アルファ半透明同士・両方 alpha=0
        self.assertEqual(
            css_color("color-mix(in srgb, rgb(255 0 0 / 0.5), rgb(0 0 255 / 0.5))"),
            ("#800080", 0.5),
        )
        self.assertEqual(
            css_color("color-mix(in srgb, rgb(255 0 0 / 0), rgb(0 0 255 / 0))"),
            ("#800080", 0.0),
        )

    def test_missing_components_carry_forward_and_interpolation(self):
        # CSS Color 4 §12.2・§13.4・§13.5: 片方だけ欠落（none）の成分は他方の成分値で補われる。
        cases = [
            ("color-mix(in srgb, rgb(none 0 0), rgb(255 0 255))", "#ff0080"),
            ("color-mix(in srgb, rgb(255 0 0), rgb(none 0 255))", "#ff0080"),
            ("color-mix(in srgb, color(srgb none 0 0), color(srgb 1 0 1))", "#ff0080"),
            # RGB 系色空間（display-p3）の欠落 R は sRGB の類似成分 R へ引き継がれる
            ("color-mix(in srgb, color(display-p3 none 0.5 0), rgb(255 0 0))", "#ff4100"),
            # XYZ 系色空間（xyz・xyz-d65・xyz-d50）の欠落 X/Y/Z は類似成分規則（X/R・Y/G・Z/B）で sRGB へ引き継がれる
            ("color-mix(in srgb, color(xyz none 0 0), white)", "#ff8080"),
            ("color-mix(in srgb, color(xyz-d65 0 none 0), white)", "#80ff80"),
            ("color-mix(in srgb, color(xyz-d50 0 0 none), white)", "#8080ff"),
            ("color-mix(in srgb, color(xyz none none 0), white)", "#ffff80"),
            ("color-mix(in srgb, color(xyz none 0.5 0), rgb(255 0 0))", "#ff7c00"),
            # 欠落アルファは他方のアルファ（0.5）で補われる
            ("color-mix(in srgb, rgb(255 0 0 / none), rgb(0 0 255 / 0.5))", ("#800080", 0.5)),
            # 両方欠落した成分は直接描画で 0
            ("color-mix(in srgb, rgb(none 0 0), rgb(none 0 255))", "#000080"),
            # 両方欠落アルファは事前乗算せず補間し、直接描画では透明（0.0）
            ("color-mix(in srgb, rgb(255 0 0 / none), rgb(0 0 255 / none))", ("#800080", 0.0)),
            # 全色成分欠落の引き継ぎ（analogous set）
            ("color-mix(in srgb, lab(none none none), rgb(255 0 0))", "#ff0000"),
            # sRGB に類似成分を持たない個別 none（hsl の hue）は変換時 0（0度 = 赤）
            ("color-mix(in srgb, hsl(none 100% 50%), blue)", "#800080"),
        ]
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(value), expected)

    def test_case_insensitive_whitespace_and_color_syntaxes(self):
        cases = [
            ("COLOR-MIX(IN SRGB, RED 30%, BLUE)", "#4c00b2"),
            ("Color-Mix(  In   SrGb  ,  rgb(255, 0, 0)  30% ,  70%  #00f  )", "#4c00b2"),
            ("color-mix(in srgb, hsl(0 100% 50%), hwb(240 0% 0%))", "#800080"),
            ("color-mix(in srgb, lab(100% 0 0), lab(0% 0 0))", "#808080"),
            ("color-mix(in srgb, oklab(100% 0 0), oklch(0% 0 0))", "#808080"),
            ("color-mix(in srgb, color(srgb-linear 1 0 0), color(srgb 0 0 1))", "#800080"),
            ("color-mix(in srgb, color(xyz-d65 0 0 0), color(srgb 1 1 1))", "#808080"),
        ]
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(value), expected)

    def test_minimal_repro_table_cell(self):
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:color-mix(in srgb, red 30%, blue);'
            'color:color-mix(in srgb, rgb(255 0 0 / 0.5), rgb(0 0 255 / 0.5));'
            'border:1px solid color-mix(in srgb, #f00 25%, #00f 25%)">A</td><td>B</td></tr></table>'
        )
        ref = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:#4c00b2;'
            'color:rgb(128 0 128 / 0.5);'
            'border:1px solid rgb(128 0 128 / 0.5)">A</td><td>B</td></tr></table>'
        )
        runs, ref_runs = layout(html.encode(), 320, 100), layout(ref.encode(), 320, 100)
        self.assertEqual(fills(runs), [[0, 0, 32, 22, "#4c00b2"]])
        self.assertEqual(fills(runs), fills(ref_runs))
        self.assertEqual(borders(runs), borders(ref_runs))
        self.assertEqual(text_run(runs, "A")["color"], "#c080c0")
        self.assertEqual(text_run(runs, "A")["color"], text_run(ref_runs, "A")["color"])
        self.assertEqual(text_run(runs, "B")["color"], "#000000")

    def test_opacity_and_column_background(self):
        template = (
            '<table style="background-color:yellow"><col style="background-color:blue">'
            '<tr><td style="background-color:{cell};color:{cell};opacity:.5">A</td></tr></table>'
        )
        runs = layout(template.format(cell="color-mix(in srgb, red 50%, transparent 50%)").encode(), 320, 100)
        ref = layout(template.format(cell="rgb(255 0 0 / 0.5)").encode(), 320, 100)
        self.assertEqual(runs, ref)
        # 列の青の上に、opacity .5 と color-mix 結果の alpha .5 を掛けた赤（実効 0.25）。
        self.assertEqual(fills(runs)[-1][4], "#4000bf")

        # 合計 0% の透明背景ではセル自身の塗りを作らず下地（列背景）が見える
        runs_zero = layout(
            b'<table style="background-color:yellow"><col style="background-color:blue">'
            b'<tr><td style="background-color:color-mix(in srgb, red 0%, blue 0%)">A</td></tr></table>',
            320,
            100,
        )
        ref_zero = layout(
            b'<table style="background-color:yellow"><col style="background-color:blue">'
            b'<tr><td style="background-color:transparent">A</td></tr></table>',
            320,
            100,
        )
        self.assertEqual(runs_zero, ref_zero)

    def test_invalid_declarations_ignored(self):
        invalid = [
            # 補間色空間の不正・未知・対象外・色相補間法
            "color-mix(, red, blue)",
            "color-mix(srgb, red, blue)",
            "color-mix(in, red, blue)",
            "color-mix(in hwb shorter hue, red, blue)",
            "color-mix(in hsl shorter hue, red, blue)",
            "color-mix(in lch longer hue, red, blue)",
            "color-mix(in oklch shorter hue, red, blue)",
            "color-mix(in unknown, red, blue)",
            "color-mix(in srgb shorter hue, red, blue)",
            "color-mix(in hsl longer hue, red, blue)",
            # 色の数の不足・過剰・空項
            "color-mix()",
            "color-mix(in srgb)",
            "color-mix(in srgb, red)",
            "color-mix(in srgb, red, green, blue)",
            "color-mix(in srgb, red, blue,)",
            "color-mix(in srgb, , blue)",
            # 割合の重複・不正・範囲外・未知の単位・非有限
            "color-mix(in srgb, 30% red 40%, blue)",
            "color-mix(in srgb, red 30% 40%, blue)",
            "color-mix(in srgb, 30%, blue)",
            "color-mix(in srgb, red blue, green)",
            "color-mix(in srgb, red -10%, blue)",
            "color-mix(in srgb, red 101%, blue)",
            "color-mix(in srgb, red 30, blue)",
            "color-mix(in srgb, red 30px, blue)",
            "color-mix(in srgb, red 1e500%, blue)",
            "color-mix(in srgb, red NaN%, blue)",
            "color-mix(in srgb, red inf%, blue)",
            # 入れ子の color-mix()・light-dark()・相対色構文・currentcolor
            "color-mix(in srgb, color-mix(in srgb, red, yellow), blue)",
            "color-mix(in srgb, light-dark(red, blue), green)",
            "color-mix(in srgb, rgb(from red r g b), blue)",
            "color-mix(in srgb, currentcolor, blue)",
            # 括弧・空白の構文不正
            "color-mix (in srgb, red, blue)",
            "color-mix(in srgb, red, blue",
            "color-mix(in srgb, red, blue))",
        ]
        # 段6fy・6fz でも同じ不正引数・色相補間法を拒否する。
        srgb_bad = [v for v in invalid if "in srgb" in v]
        invalid += [v.replace("in srgb", "in srgb-linear", 1) for v in srgb_bad]
        invalid += [v.replace("in srgb", "in oklab", 1) for v in srgb_bad]
        for bad in invalid:
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))

        html = '<p style="color:#112233;color:color-mix(in lch longer hue, red, blue);background-color:red">A</p>'
        self.assertEqual(
            layout(html.encode(), 320, 100),
            layout(b'<p style="color:#112233;background-color:red">A</p>', 320, 100),
        )

    def test_existing_syntaxes_unchanged(self):
        cases = [
            ("red", "#ff0000"),
            ("#0f0", "#00ff00"),
            ("#00ff0080", ("#00ff00", 128 / 255)),
            ("rgb(none 128 0)", "#008000"),
            ("hsl(none 100% 50%)", "#ff0000"),
            ("hwb(none none none)", "#ff0000"),
            ("lab(50% none none)", "#777777"),
            ("lch(50% none none)", "#777777"),
            ("oklab(50% none none)", "#636363"),
            ("oklch(50% none none)", "#636363"),
            ("color(srgb 0 0.5 0)", "#008000"),
            ("color(xyz-d65 none 0.5 none / 50%)", ("#00f800", 0.5)),
        ]
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(value), expected)
        html = '<div style="color:#123456;background-color:transparent;border:1px solid currentcolor">A</div>'
        runs = layout(html.encode(), 320, 100)
        self.assertEqual(fills(runs), [])
        self.assertEqual(text_run(runs, "A")["color"], "#123456")
        self.assertEqual(borders(runs)[0][4][0][3], "#123456")


if __name__ == "__main__":
    unittest.main()
