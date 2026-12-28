"""段6gm　CSS Color 4/5 の color-mix(in hsl, ...) 独立検算と回帰試験。"""

import unittest

from kagami import css_color, layout


def text_run(runs, text):
    return next(r for r in runs if r.get("text") == text)


def fills(runs):
    return [f for r in runs for f in r.get("fills", ())]


def borders(runs):
    return [b for r in runs for b in r.get("borders", ())]


class ColorMixHslTests(unittest.TestCase):
    def check(self, cases):
        for value, expected in cases:
            with self.subTest(value=value):
                got = css_color(f"color-mix(in hsl, {value})")
                if isinstance(expected, tuple):
                    self.assertIsInstance(got, tuple)
                    self.assertEqual(got[0], expected[0])
                    self.assertAlmostEqual(got[1], expected[1], places=9)
                else:
                    self.assertEqual(got, expected)

    def test_weights_shorter_hue_achromatic_and_gamut(self):
        # 割合省略・片方指定・両方指定・前後指定・合計100%超正規化・合計100%未満アルファ調整・合計0%・360°跨ぎ・無彩色・ガマット外
        self.check([
            ("red, blue", "#ff00ff"),
            ("red 30%, blue", "#9900ff"),
            ("30% red, blue", "#9900ff"),
            ("red, 70% blue", "#9900ff"),
            ("red, blue 70%", "#9900ff"),
            ("90% red, blue 30%", "#ff0080"),
            ("#f00 25%, #00f 25%", ("#ff00ff", 0.5)),
            ("red 0%, blue 0%", ("#ff00ff", 0.0)),
            ("hsl(120deg 10% 20%), hsl(30deg 30% 40%)", "#545c3d"),
            ("hsl(120deg 10% 20%) 25%, hsl(30deg 30% 40%)", "#706a43"),
            ("hsl(120deg 10% 20%) 12.5%, hsl(30deg 30% 40%) 37.5%", ("#706a43", 0.5)),
            ("hsl(120deg 10% 20%) 0%, hsl(30deg 30% 40%)", "#856647"),
            # shorter hue の 360° 境界回り込み（順逆で同一）
            ("hsl(50deg 50% 50%), hsl(330deg 50% 50%)", "#bf5540"),
            ("hsl(330deg 50% 50%), hsl(50deg 50% 50%)", "#bf5540"),
            ("hsl(20deg 50% 50%), hsl(320deg 50% 50%)", "#bf4055"),
            ("hsl(320deg 50% 50%), hsl(20deg 50% 50%)", "#bf4055"),
            # 無彩色（他色空間からの変換は色相 powerless → 相手の色相を引き継ぐ）
            ("white, blue", "#9f9fdf"),
            ("white 10%, blue", "#2525f4"),
            ("black, blue", "#202060"),
            ("rgb(128 128 128), blue", "#4040bf"),
            ("hwb(0 50% 50%), blue", "#4040bf"),
            ("lch(100% 0 0), blue", "#9f9fdf"),
            ("oklch(100% 0 0), blue", "#9f9fdf"),
            ("lch(0.1 0 0), hsl(11 33 44)", "#42322f"),
            # 変換前の source 空間で chroma が powerless 閾値以下なら 0 に正規化され、source 色相に依存しない（CSS Color 4 §13）
            ("oklch(0.5 0.000003 0), blue", "#3939aa"),
            ("oklch(0.5 0.000003 180), blue", "#3939aa"),
            ("lch(50 0.0015 0), blue", "#3e3eb9"),
            ("lch(50 0.0015 180), blue", "#3e3eb9"),
            ("transparent, red", ("#ff0000", 0.5)),
            ("transparent, hsl(30deg 30% 40%)", ("#856647", 0.5)),
            # hsl() 入力は同色空間のため S=0・L=100% でも明示色相を保持する（CSS Color 4 §4.4.1 / WPT）
            ("hsl(60 0% 50%), hsl(180 100% 50%)", "#40bf40"),
            ("hsl(0 100% 100%), blue", "#ff80ff"),
            # ガマット外の入力と切り詰め（S > 100% および L > 100% による負彩度の 180° 反転を含む）
            ("color(display-p3 1 0 0), blue", "#ff00ff"),
            ("color(display-p3 1 0 0) 30%, hsl(120 100% 50%)", "#9cff00"),
            ("color(srgb 1.2 0.2 0.2), color(srgb 0.2 0.2 1.2)", "#ff33ff"),
            ("color(srgb 1.5 1 1), color(srgb 0 0.5 0.5)", "#80ffff"),
        ])
        self.assertEqual(css_color("CoLoR-MiX(In HsL, 30% red, blue)"), "#9900ff")

    def test_alpha_premultiplication_and_missing_components(self):
        # S・L のみアルファ事前乗算し、H は事前乗算しない（WPT と一致）
        self.check([
            ("hsl(120deg 10% 20% / .4), hsl(30deg 30% 40% / .8)", ("#5f6941", 0.6)),
            ("hsl(120deg 10% 20% / 0), hsl(30deg 30% 40%)", ("#758547", 0.5)),
            ("hsl(none none none), hsl(30deg 40% 80%)", "#e0ccb8"),
            ("hsl(120deg 20% none), hsl(30deg 40% 60%)", "#a8b87a"),
            ("hsl(none 20% 40%), hsl(30deg none 80%)", "#ad9985"),
            ("hsl(120deg 40% 40% / none), hsl(0deg 40% 40% / 0.5)", ("#8f8f3d", 0.5)),
            ("hsl(none none none / none), hsl(60 80% 50% / .5)", ("#e6e61a", 0.5)),
            # 類似成分・類似成分集合の引き継ぎ
            ("lab(50 none none), hsl(60 80% 50%)", "#dede19"),
            ("oklab(0.5 none none), hsl(60 80% 50%)", "#cccc17"),
            ("hwb(120 none none), hsl(60 80% 50%)", "#80e61a"),
            ("oklch(none 0 none), hsl(60 80% 50%)", "#b2b24c"),
            ("lch(none 0 none), hsl(60 80% 50%)", "#b2b24c"),
            ("color(display-p3 none none none), hsl(60 80% 50%)", "#e6e61a"),
        ])

    def test_minimal_repro_table_cell(self):
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:color-mix(in hsl, red 30%, blue);'
            'color:color-mix(in hsl, rgb(255 0 0 / 0.5), rgb(0 0 255 / 0.5));'
            'border:1px solid color-mix(in hsl, #f00 25%, #00f 25%)">A</td><td>B</td></tr></table>'
        )
        runs = layout(html.encode(), 320, 100)
        self.assertEqual(fills(runs), [[0, 0, 32, 22, "#9900ff"]])
        self.assertEqual(text_run(runs, "A")["color"], "#ff80ff")
        self.assertEqual([side[3] for side in borders(runs)[0][4]], ["#ff80ff"] * 4)
        self.assertEqual(text_run(runs, "B")["color"], "#000000")

    def test_opacity_and_column_background(self):
        template = (
            '<table style="background-color:yellow"><col style="background-color:blue">'
            '<tr><td style="background-color:{cell};color:{cell};opacity:.5">A</td></tr></table>'
        )
        runs = layout(template.format(cell="color-mix(in hsl, red 25%, blue 25%)").encode(), 320, 100)
        ref = layout(template.format(cell="rgb(255 0 255 / 0.5)").encode(), 320, 100)
        self.assertEqual(runs, ref)
        self.assertEqual(fills(runs)[-1][4], "#4000ff")

    def test_invalid_declarations_ignored(self):
        invalid = [
            "color-mix()",
            "color-mix(in, red, blue)",
            "color-mix(, red, blue)",
            "color-mix(hsl, red, blue)",
            "color-mix(in hsl, )",
            "color-mix(in hsl, red, )",
            "color-mix(in hsl, , blue)",
            "color-mix(in hsl, red, blue,)",
            "color-mix(in hsl, color(--foo 1 0 0), blue)",
            "color-mix(in hsl, red 30%, , blue)",
            "color-mix(in hsl shorter, red, blue)",
            "color-mix(in hsl longer, red, blue)",
            "color-mix(in hsl increasing, red, blue)",
            "color-mix(in hsl decreasing, red, blue)",
            "color-mix(in foo, red, blue)",
            "color-mix(in hwb shorter, red, blue)",
            "color-mix(in hsl, red 10% 20%, blue)",
            "color-mix(in hsl, 30% red 40%, blue)",
            "color-mix(in hsl, red -1%, blue)",
            "color-mix(in hsl, red 101%, blue)",
            "color-mix(in hsl, red 1px, blue)",
            "color-mix(in hsl, red 1e999%, blue)",
            "color-mix(in hsl, red NaN%, blue)",
            "color-mix(in hsl, red inf%, blue)",
            "color-mix(in hsl, color-mix(in hsl), blue)",
            "color-mix(in hsl, color-mix(), blue)",
            "color-mix(in hsl, unsupported-color(red, blue), green)",
            "color-mix(in hsl, color(from red --custom r g b), blue)",
            "color-mix(in hsl, color(from red --custom r g b), blue)",
            "color-mix(in hsl, color(from red --custom r g b), blue)",
            "color-mix(in hsl, color(display-p3-unknown 1 0 0), blue)",
            "color(display-p3-unknown 1 0 0)",
            "color-mix(in hsl, hsl(1e999 50% 50%), blue)",
            "color-mix(in hsl, hsl(0 1e999% 50%), blue)",
            "color-mix(in hsl, color(display-p3 1e200 0 0), blue)",
            "color-mix(in hsl, color(srgb 1e308 -1e308 0), blue)",
            "color-mix(in hsl, red, blue",
        ]
        for bad in invalid:
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))
        html = b'<p style="color:#112233;color:color-mix(in hsl shorter, red, blue);background-color:red">A</p>'
        self.assertEqual(
            layout(html, 320, 100),
            layout(b'<p style="color:#112233;background-color:red">A</p>', 320, 100),
        )

    def test_existing_color_syntaxes_preserved(self):
        self.assertEqual(css_color("red"), "#ff0000")
        self.assertEqual(css_color("#0f8a"), ("#00ff88", 0xaa / 255))
        self.assertEqual(css_color("rgb(255 0 none / 0.5)"), ("#ff0000", 0.5))
        self.assertEqual(css_color("hsl(240 100% 50%)"), "#0000ff")
        self.assertEqual(css_color("hwb(0 0% 0%)"), "#ff0000")
        self.assertEqual(css_color("lab(53.585% 0 0)"), "#808080")
        self.assertEqual(css_color("lch(53.585% 0 0)"), "#808080")
        self.assertEqual(css_color("oklab(62.7955% 0.224863 0.125846)"), "#ff0000")
        self.assertEqual(css_color("oklch(62.7955% 0.257683 29.2339)"), "#ff0000")
        self.assertEqual(css_color("color(display-p3 0.5 0.25 0.25)"), "#893b3e")
        self.assertIsNone(css_color("transparent"))
        self.assertIsNone(css_color("currentcolor"))
        self.assertEqual(css_color("color-mix(in srgb, red 30%, blue)"), "#4c00b2")
        self.assertEqual(css_color("color-mix(in srgb-linear, red 30%, blue)"), "#9500da")
        self.assertEqual(css_color("color-mix(red 30%, blue)"), "#5d4bc8")
        self.assertEqual(css_color("color-mix(in oklab, red 30%, blue)"), "#5d4bc8")
        self.assertEqual(css_color("color-mix(in oklch, red 30%, blue)"), "#8800ec")
        self.assertEqual(css_color("color-mix(in lab, red 30%, blue)"), "#9c00b7")
        self.assertEqual(css_color("color-mix(in lch, red 30%, blue)"), "#cb00bb")
        self.assertEqual(css_color("color-mix(in hsl, red 30%, blue)"), "#9900ff")
        self.assertEqual(css_color("color-mix(in xyz, red 30%, blue)"), "#9500da")
        self.assertEqual(css_color("color-mix(in xyz-d50, red 30%, blue)"), "#9500da")
        self.assertEqual(css_color("color-mix(in xyz-d65, red 30%, blue)"), "#9500da")
        self.assertEqual(css_color("color-mix(in display-p3, red 30%, blue)"), "#4d08bd")
        self.assertEqual(css_color("color-mix(in display-p3-linear, red 30%, blue)"), "#9500da")
        self.assertEqual(css_color("color-mix(in a98-rgb, red 30%, blue)"), "#4b00b4")
        self.assertEqual(css_color("color-mix(in prophoto-rgb, red 30%, blue)"), "#9303c6")
        self.assertEqual(css_color("color-mix(in rec2020, red 30%, blue)"), "#7610bd")
        html = b'<div style="color:#112233;background-color:transparent;border:1px solid currentcolor">A</div>'
        runs = layout(html, 320, 100)
        self.assertEqual(fills(runs), [])
        self.assertEqual(text_run(runs, "A")["color"], "#112233")
        self.assertEqual([side[3] for side in borders(runs)[0][4]], ["#112233"] * 4)


if __name__ == "__main__":
    unittest.main()
