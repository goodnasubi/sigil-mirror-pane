"""段6fz　color-mix() の Oklab 補間と合成。"""

import unittest

from kagami import css_color, layout
from test_stage6fx import borders, fills, text_run


class ColorMixOklabTests(unittest.TestCase):
    def test_oklab_weights_and_diff_from_srgb(self):
        # 独立検算（CSS Color 4 §19 の lin_sRGB_to_XYZ -> XYZ_to_OKLab -> OKLab_to_XYZ -> XYZ_to_lin_sRGB）:
        # red  Oklab = (0.627955,  0.224863,  0.125846)
        # blue Oklab = (0.452014, -0.032457, -0.311528)
        # 50/50 -> (0.539985,  0.096203, -0.092841) -> #8c53a2
        # 30/70 -> (0.504796,  0.044739, -0.180316) -> #5d4bc8
        # 60/100 (正規化 37.5/62.5) -> (0.517992, 0.064038, -0.147513) -> #6f50ba
        # 20/60  (正規化 25/75, alpha_mult=0.8) -> (0.495999, 0.031873, -0.202185) -> (#5147d2, 0.8)
        # white + black (50/50) -> Oklab(0.5, 0, 0) -> #636363
        cases = [
            ("red, blue", "#8c53a2"),
            ("red 30%, blue", "#5d4bc8"),
            ("30% red, blue 70%", "#5d4bc8"),
            ("red, 70% blue", "#5d4bc8"),
            ("red 60%, blue 100%", "#6f50ba"),
            ("red 20%, blue 60%", ("#5147d2", 0.8)),
            ("red 0%, blue 0%", ("#8c53a2", 0.0)),
            ("red 0%, blue", "#0000ff"),
            ("red 100%, blue", "#ff0000"),
            ("white, black", "#636363"),
            ("oklab(100% 0 0), oklab(0% 0 0)", "#636363"),
            ("oklch(100% 0 0), oklch(0% 0 0)", "#636363"),
            ("color(srgb 1 0 0), color(srgb 0 0 1)", "#8c53a2"),
            ("color(srgb-linear 1 0 0), color(srgb-linear 0 0 1)", "#8c53a2"),
            ("color(xyz 0.95047 1 1.08883), color(xyz 0 0 0)", "#636363"),
            ("color(xyz-d50 0.96430 1 0.82510), color(xyz-d50 0 0 0)", "#636363"),
        ]
        for pair, expected in cases:
            with self.subTest(pair=pair):
                self.assertEqual(css_color(f"COLOR-MIX(IN OkLab, {pair})"), expected)

        # 段6fx（srgb）・段6fy（srgb-linear）との違いと現行維持を確認。
        self.assertEqual(css_color("color-mix(in srgb, red 30%, blue)"), "#4c00b2")
        self.assertEqual(css_color("color-mix(in srgb-linear, red 30%, blue)"), "#9500da")
        self.assertEqual(css_color("color-mix(in oklab, red 30%, blue)"), "#5d4bc8")
        self.assertEqual(css_color("color-mix(in srgb, red, blue)"), "#800080")
        self.assertEqual(css_color("color-mix(in srgb-linear, red, blue)"), "#bc00bc")
        self.assertEqual(css_color("color-mix(in oklab, red, blue)"), "#8c53a2")

    def test_alpha_and_missing_components(self):
        cases = [
            # アルファ事前乗算補間: a_interp = 0.5, 実効重み 25% / 75% -> (#5147d2, 0.5)
            ("rgb(255 0 0 / 0.25), rgb(0 0 255 / 0.75)", ("#5147d2", 0.5)),
            ("red, transparent", ("#ff0000", 0.5)),
            ("oklab(0.5 0.1 -0.1 / none), oklab(0.5 0.1 -0.1 / 0.5)", (css_color("oklab(0.5 0.1 -0.1)"), 0.5)),
            ("oklab(0.5 0 0 / none), oklab(0.5 0 0 / none)", ("#636363", 0.0)),
            # Oklab の欠落成分補完（片側欠落は他方から補う）
            ("oklab(none 0.1 -0.1), oklab(0.5 none none)", css_color("oklab(0.5 0.1 -0.1)")),
            # 類似成分引き継ぎ: lab(L/a/b) -> oklab(L/a/b)
            ("lab(none 0 0), oklab(0.5 0 0)", "#636363"),
            # 類似成分引き継ぎ + 残り集合引き継ぎ: oklch(L, none, none) -> oklab(L, none, none)
            ("oklch(50% none none), oklab(0.5 0.1 -0.1)", css_color("oklab(0.5 0.1 -0.1)")),
            ("oklch(none 0 0), oklab(0.5 0 0)", "#636363"),
            # lch(L, none, none) -> oklab(L, none, none)
            ("lch(53.585% none none), oklab(59.987% 0.1 -0.1)", css_color("oklab(59.987% 0.1 -0.1)")),
            # hsl(none none 50%) -> Lightness は変換値、残り集合 {h, s} 全欠落なので {a, b} が欠落引き継ぎ
            ("hsl(none none 50%), oklab(0.5 0.1 -0.1)", "#9054a9"),
            # hsl(120 100% none) -> l が欠落なので Oklab の L が欠落引き継ぎ
            ("hsl(120 100% none), oklab(0.5 0 0)", "#636363"),
            # RGB の単独欠落は Oklab に類似成分が無いため 0 として変換（rgb(0 0 255) = blue）
            ("rgb(none 0 255), red", "#8c53a2"),
            # 全色成分欠落（残り集合すべて欠落）は Oklab 全成分欠落として他方を引き継ぐ
            ("rgb(none none none), red", "#ff0000"),
            ("hwb(none none none), blue", "#0000ff"),
            ("color(display-p3 none none none), red", "#ff0000"),
        ]
        for pair, expected in cases:
            with self.subTest(pair=pair):
                self.assertEqual(css_color(f"color-mix(in oklab, {pair})"), expected)

    def test_minimal_repro_cell(self):
        html = (
            b'<table style="border-collapse:separate;border-spacing:0"><tr>'
            b'<td style="background-color:color-mix(in oklab, red 30%, blue);'
            b'color:color-mix(in oklab, rgb(255 0 0 / 0.5), rgb(0 0 255 / 0.5));'
            b'border:1px solid color-mix(in oklab, #f00 25%, #00f 25%)">A</td><td>B</td></tr></table>'
        )
        runs = layout(html, 320, 100)
        # 背景: #5d4bc8、文字・枠: (#8c53a2, 0.5) を既存合成経路（下地 #ffffff）で合成 -> #c6a9d0
        self.assertEqual(fills(runs), [[0, 0, 32, 22, "#5d4bc8"]])
        self.assertEqual(text_run(runs, "A")["color"], "#c6a9d0")
        self.assertEqual([side[3] for side in borders(runs)[0][4]], ["#c6a9d0"] * 4)

    def test_column_background_and_opacity(self):
        html = (
            b'<table><col style="background-color:blue"><tr><td style="opacity:0.5;'
            b'background-color:color-mix(in oklab, red 25%, blue 25%)">A</td></tr></table>'
        )
        # (#8c53a2, 0.5) に opacity 0.5 を掛けて実効アルファ 0.25 で青 #0000ff に合成:
        # R=round(140*0.25)=35 (0x23), G=round(83*0.25)=21 (0x15), B=round(162*0.25 + 255*0.75)=232 (0xe8)
        self.assertEqual(fills(layout(html, 320, 100))[-1][4], "#2315e8")

    def test_invalid_declarations_ignored(self):
        invalid = [
            "color-mix(, red, blue)",
            "color-mix(in, red, blue)",
            "color-mix(in hwb shorter, red, blue)",
            "color-mix(in lch longer, red, blue)",
            "color-mix(in oklab shorter hue, red, blue)",
            "color-mix(in oklab longer hue, red, blue)",
            "color-mix(in oklab, )",
            "color-mix(in oklab, color(--foo 1 0 0), blue)",
            "color-mix(in oklab, 30% red 40%, blue)",
            "color-mix(in oklab, red -1%, blue)",
            "color-mix(in oklab, red 101%, blue)",
            "color-mix(in oklab, red 30px, blue)",
            "color-mix(in oklab, red NaN%, blue)",
            "color-mix(in oklab, red inf%, blue)",
            "color-mix(in oklab, color-mix(in oklab), blue)",
            "color-mix(in oklab, unsupported-color(red, blue), green)",
            "color-mix(in oklab, color(from red --custom r g b), blue)",
            "color-mix(in oklab, color(display-p3-unknown 1 0 0), blue)",
        ]
        for bad in invalid:
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))

        html = b'<p style="color:red;color:color-mix(in oklab, red 101%, blue);background-color:blue">A</p>'
        self.assertEqual(
            layout(html, 320, 100),
            layout(b'<p style="color:red;background-color:blue">A</p>', 320, 100),
        )

    def test_existing_syntaxes_preserved(self):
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
            ("color(srgb 0.5 0.5 0.5)", "#808080"),
            ("color(display-p3 0.5 0.25 0.25)", "#893b3e"),
            ("color(xyz 0.95047 1 1.08883)", "#ffffff"),
            ("color-mix(in srgb, red 30%, blue)", "#4c00b2"),
            ("color-mix(in srgb-linear, red 30%, blue)", "#9500da"),
        ]
        for raw, expected in cases:
            with self.subTest(raw=raw):
                self.assertEqual(css_color(raw), expected)
        html = b'<div style="color:#112233;background-color:transparent;border:1px solid currentcolor">A</div>'
        runs = layout(html, 320, 100)
        self.assertEqual(fills(runs), [])
        self.assertEqual(text_run(runs, "A")["color"], "#112233")
        self.assertEqual([side[3] for side in borders(runs)[0][4]], ["#112233"] * 4)


if __name__ == "__main__":
    unittest.main()
