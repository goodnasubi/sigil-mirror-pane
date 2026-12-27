"""段6gk　color-mix(in oklch, …) の補間と既存合成経路への接続の回帰。

期待値は kagami.py の定数を使わず、CSS Color 4 の Oklab/Oklch 変換式と
shorter hue・powerless 成分・事前乗算規則から組み立てた独立検算値。
"""

import unittest

from kagami import css_color, layout


def text_run(runs, text):
    return next(r for r in runs if r.get("text") == text)


def fills(runs):
    return [f for r in runs for f in r.get("fills", ())]


def borders(runs):
    return [b for r in runs for b in r.get("borders", ())]


class ColorMixOklchTests(unittest.TestCase):
    def check(self, cases):
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(f"color-mix(in oklch, {value})"), expected)

    def test_percentages_and_shorter_hue(self):
        # 独立検算（CSS Color 4 sRGB -> XYZ(D65) -> Oklab -> Oklch、shorter hue）:
        # red  Oklch = (0.627955, 0.257683,  29.2339°)
        # blue Oklch = (0.452014, 0.313214, 264.0520°)
        # diff = 234.8181° > 180° のため red 側を +360°（389.2339°）して 360°境界を回り込む。
        # 50/50 -> (0.539985, 0.285449, 326.6430°) -> #ba00c2
        # 30/70 -> (0.504796, 0.296555, 301.6066°) -> #8800ec
        # 60/100 (正規化 37.5/62.5) -> (0.517992, 0.292390, 310.9952°) -> #9c00de
        # 20/60  (正規化 25/75, alpha_mult=0.8) -> (0.495999, 0.299332, 295.3475°) -> (#7a00f4, 0.8)
        # oklch(0.6 0.2 350) + oklch(0.6 0.2 10) -> H=0° -> #d7397b
        self.check([
            ("red, blue", "#ba00c2"),
            ("red 30%, blue", "#8800ec"),
            ("30% red, blue", "#8800ec"),
            ("red, 70% blue", "#8800ec"),
            ("red 30%, blue 70%", "#8800ec"),
            ("30% red, 70% blue", "#8800ec"),
            ("red 60%, blue 100%", "#9c00de"),
            ("red 20%, blue 60%", ("#7a00f4", 0.8)),
            ("red 30%, blue 30%", ("#ba00c2", 0.6)),
            ("#f00 25%, #00f 25%", ("#ba00c2", 0.5)),
            ("red 0%, blue 0%", ("#ba00c2", 0.0)),
            ("red 0%, blue", "#0000ff"),
            ("red 100%, blue", "#ff0000"),
            ("oklch(0.6 0.2 350), oklch(0.6 0.2 10)", "#d7397b"),
            ("oklch(0.6 0.2 10), oklch(0.6 0.2 350)", "#d7397b"),
            ("oklch(0.6 0.2 350deg), oklch(0.6 0.2 0.0277777778turn)", "#d7397b"),
            ("color(srgb 1 0 0), color(srgb 0 0 1)", "#ba00c2"),
            ("color(xyz 0.95047 1 1.08883), color(xyz 0 0 0)", "#636363"),
        ])
        self.assertEqual(css_color("COLOR-MIX(IN OKLCH, RED 30%, BLUE)"), "#8800ec")

    def test_powerless_before_conversion(self):
        # LCH の中性灰は Oklab (66/116, 0, 0)。blue の色相を引き継ぐので
        # blue の a,b を半分にし、L を平均。sRGB × 255 ≈ (54.341, 95.493, 190.617)。
        self.check([
            (f"lch(50 {c} {h}), blue", "#365fbf")
            for c in ("0", "0.001", "0.0015", "0.001%")
            for h in (0, 120, 240)
        ] + [
            ("lch(50 0.00151 0), blue", "#8345a6"),
            ("lch(50 0.00151 120), blue", "#007f7f"),
            ("lch(50 none 0), blue", "#0034ff"),
        ])

    def test_powerless_input_across_mix_spaces(self):
        spaces = ("srgb srgb-linear oklab oklch lab lch hsl xyz xyz-d50 "
                  "display-p3 display-p3-linear a98-rgb prophoto-rgb rec2020").split()
        for source, boundary, neutral in (
            ("lch", "50 0.0015 {}", "50 0 0"),
            ("oklch", "0.5 0.000004 {}", "0.5 0 0"),
            ("hsl", "{} 0.001% 50%", "0 0% 50%"),
            ("hwb", "{} 50% 49.999%", "0 50% 50%"),
            ("hwb", "{} none 99.999%", "0 0% 100%"),
            ("hwb", "{} 99.999% none", "0 100% 0%"),
        ):
            for space in spaces:
                if source == space:
                    continue
                mix = f"color-mix(in {space}, {source}({{}}), blue)"
                expected = css_color(mix.format(neutral))
                self.assertIsNotNone(expected)
                for hue in (0, 120, 240):
                    value = mix.format(boundary.format(hue))
                    with self.subTest(value=value):
                        self.assertEqual(css_color(value), expected)

    def test_achromatic_and_powerless_hue(self):
        # 他色空間から変換された無彩色（C <= 0.000004）は hue が powerless -> missing になり相手の hue を引き継ぐ。
        # white (1.0, 0, none) + blue (0.452014, 0.313214, 264.0520°) -> (0.726007, 0.156607, 264.0520°) -> #74a3ff
        # gray  (0.599871, 0, none) + red (0.627955, 0.257683, 29.2339°) -> (0.613913, 0.128842, 29.2339°) -> #c66356
        # 一方、元々 oklch() で明示された hue（変換不要）は C=0 でも保持される:
        # oklch(0.5 0 120) + oklch(0.5 0.2 240) -> (0.5, 0.1, 180°) -> #007565
        self.check([
            ("white, blue", "#74a3ff"),
            ("gray, red", "#c66356"),
            ("white, black", "#636363"),
            ("oklab(100% 0 0), oklab(0% 0 0)", "#636363"),
            ("oklch(100% 0 0), oklch(0% 0 0)", "#636363"),
            ("oklch(0.5 0 120), oklch(0.5 0.2 240)", "#007565"),
            ("oklch(0.5 0 none), oklch(0.5 0.2 240)", css_color("oklch(0.5 0.1 240)")),
        ])

    def test_out_of_gamut_clipping(self):
        # 補間結果が sRGB ガマット外の場合、sRGB 変換後に 0〜1 に切り詰めて 8 ビットに丸める。
        # oklch(0.7 0.35 150) -> raw sRGB (-0.5364, 0.8185, -0.2467) -> #00d100
        # white + blue -> raw sRGB (0.4530, 0.6381, 1.0360) -> #74a3ff
        self.check([
            ("oklch(0.7 0.35 140), oklch(0.7 0.35 160)", "#00d100"),
            ("color(display-p3 0 1 0), color(display-p3 0 1 0)", "#00ff00"),
        ])

    def test_alpha_premultiplication_and_missing_components(self):
        # CSS Color 4 §13.5: 極座標の hue は事前乗算しない（L と C のみ事前乗算）。
        # oklch(0.6 0.2 30 / 0.25) + oklch(0.6 0.2 90 / 0.75) -> L=0.6, C=0.2, H=60° (75°ではない), a=0.5 -> (#d15700, 0.5)
        # rgb(255 0 0 / 0.25) + rgb(0 0 255 / 0.75) -> L=0.4960, C=0.2993, H=326.64° (shorter hue), a=0.5 -> (#ae00b7, 0.5)
        self.check([
            ("rgb(255 0 0 / 0.5), rgb(0 0 255 / 0.5)", ("#ba00c2", 0.5)),
            ("rgb(255 0 0 / 0.25), rgb(0 0 255 / 0.75)", ("#ae00b7", 0.5)),
            ("oklch(0.6 0.2 30 / 0.25), oklch(0.6 0.2 90 / 0.75)", ("#d15700", 0.5)),
            ("red, transparent", ("#ff0000", 0.5)),
            ("blue, transparent", ("#0000ff", 0.5)),
            ("oklch(0.6 0.2 350 / none), oklch(0.6 0.2 10 / none)", ("#d7397b", 0.0)),
            ("oklch(0.6 0.2 350 / none), oklch(0.6 0.2 10 / 0.5)", ("#d7397b", 0.5)),
            ("oklch(none 0.2 60), oklch(0.6 none none)", css_color("oklch(0.6 0.2 60)")),
            ("oklab(none 0 0), oklch(0.6 0.2 60)", css_color("oklch(0.6 0.1 60)")),
            ("lab(none 0 0), oklch(0.6 0.2 60)", css_color("oklch(0.6 0.1 60)")),
            ("lch(none 50 120), oklch(0.6 0.2 60)", "#a47a00"),
            ("lch(50 none none), oklch(0.6 0.2 60)", "#cb5200"),
            ("hsl(none 100% 50%), oklch(0.6 0.2 60)", "#e05000"),
            ("hsl(120 none 50%), oklch(0.6 0.2 60)", "#d15600"),
            ("hsl(120 100% none), oklch(0.6 0.2 60)", css_color("oklch(0.6 0.1 60)")),
            ("hwb(none 20% 20%), oklch(0.6 0.2 60)", "#c85200"),
            ("rgb(none 0 255), red", "#ba00c2"),
            ("rgb(none none none), red", "#ff0000"),
            ("hwb(none none none), blue", "#0000ff"),
            ("color(display-p3 none none none), red", "#ff0000"),
        ])

    def test_minimal_repro_table_cell(self):
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:color-mix(in oklch, red 30%, blue);'
            'color:color-mix(in oklch, rgb(255 0 0 / 0.5), rgb(0 0 255 / 0.5));'
            'border:1px solid color-mix(in oklch, #f00 25%, #00f 25%)">A</td><td>B</td></tr></table>'
        )
        runs = layout(html.encode(), 320, 100)
        self.assertEqual(fills(runs), [[0, 0, 32, 22, "#8800ec"]])
        self.assertEqual(text_run(runs, "A")["color"], "#dc80e0")
        self.assertEqual([side[3] for side in borders(runs)[0][4]], ["#dc80e0"] * 4)
        self.assertEqual(text_run(runs, "B")["color"], "#000000")

    def test_opacity_and_column_background(self):
        template = (
            '<table style="background-color:yellow"><col style="background-color:blue">'
            '<tr><td style="background-color:{cell};color:{cell};opacity:.5">A</td></tr></table>'
        )
        runs = layout(template.format(cell="color-mix(in oklch, red 25%, blue 25%)").encode(), 320, 100)
        ref = layout(template.format(cell="rgb(186 0 194 / 0.5)").encode(), 320, 100)
        self.assertEqual(runs, ref)
        self.assertEqual(fills(runs)[-1][4], "#2e00f0")

    def test_invalid_declarations_ignored(self):
        invalid = [
            "color-mix()",
            "color-mix(in, red, blue)",
            "color-mix(, red, blue)",
            "color-mix(oklch, red, blue)",
            "color-mix(in oklch, red)",
            "color-mix(in oklch, red, )",
            "color-mix(in oklch, , blue)",
            "color-mix(in oklch, red, blue,)",
            "color-mix(in oklch, red, green, blue)",
            "color-mix(in oklch, red 30%, blue, green)",
            "color-mix(in oklch shorter hue, red, blue)",
            "color-mix(in oklch longer hue, red, blue)",
            "color-mix(in oklch increasing hue, red, blue)",
            "color-mix(in oklch decreasing hue, red, blue)",
            "color-mix(in foo, red, blue)",
            "color-mix(in lch longer hue, red, blue)",
            "color-mix(in hsl shorter hue, red, blue)",
            "color-mix(in hwb shorter hue, red, blue)",
            "color-mix(in oklch, red 10% 20%, blue)",
            "color-mix(in oklch, 30% red 40%, blue)",
            "color-mix(in oklch, red -1%, blue)",
            "color-mix(in oklch, red 101%, blue)",
            "color-mix(in oklch, red 1px, blue)",
            "color-mix(in oklch, red 1e999%, blue)",
            "color-mix(in oklch, red NaN%, blue)",
            "color-mix(in oklch, red inf%, blue)",
            "color-mix(in oklch, color-mix(in oklch, red, yellow), blue)",
            "color-mix(in oklch, color-mix(red, yellow), blue)",
            "color-mix(in oklch, light-dark(red, blue), green)",
            "color-mix(in oklch, rgb(from red r g b), blue)",
            "color-mix(in oklch, oklch(from red l c h), blue)",
            "color-mix(in oklch, currentcolor, blue)",
            "color-mix(in oklch, color(display-p3-linear 1 0 0), blue)",
            "color(display-p3-linear 1 0 0)",
            "color-mix(in oklch, oklch(1e999 0 0), blue)",
            "color-mix(in oklch, oklch(0.5 1e999 0), blue)",
            "color-mix(in oklch, color(display-p3 1e200 0 0), blue)",
            "color-mix(in oklch, hwb(0 -1e200% 0%), blue)",
            "color-mix(in oklch, red, blue",
        ]
        for bad in invalid:
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))
        html = b'<p style="color:#112233;color:color-mix(in oklch shorter hue, red, blue);background-color:red">A</p>'
        self.assertEqual(
            layout(html, 320, 100),
            layout(b'<p style="color:#112233;background-color:red">A</p>', 320, 100),
        )

    def test_existing_syntaxes_unchanged(self):
        for value, expected in [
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
            ("color(xyz-d65 0 0.5 0)", "#00f800"),
            ("color-mix(in srgb, red 30%, blue)", "#4c00b2"),
            ("color-mix(in srgb-linear, red 30%, blue)", "#9500da"),
            ("color-mix(in oklab, red 30%, blue)", "#5d4bc8"),
            ("color-mix(red 30%, blue)", "#5d4bc8"),
            ("color-mix(in lab, red 30%, blue)", "#9c00b7"),
            ("color-mix(in xyz, red 30%, blue)", "#9500da"),
            ("color-mix(in xyz-d50, rgb(none 0 0), blue)", "#8200bc"),
            ("color-mix(in xyz-d65, red 30%, blue)", "#9500da"),
            ("color-mix(in display-p3, red 30%, blue)", "#4d08bd"),
            ("color-mix(in display-p3-linear, red 30%, blue)", "#9500da"),
            ("color-mix(in rec2020, red 30%, blue)", "#7711bf"),
            ("transparent", None),
        ]:
            with self.subTest(value=value):
                self.assertEqual(css_color(value), expected)
        for space in ("a98-rgb", "prophoto-rgb"):
            with self.subTest(space=space):
                self.assertEqual(css_color(f"color-mix(in {space}, red, red)"), "#ff0000")
        html = b'<div style="color:#112233;background-color:transparent;border:1px solid currentcolor">A</div>'
        runs = layout(html, 320, 100)
        self.assertEqual(fills(runs), [])
        self.assertEqual(text_run(runs, "A")["color"], "#112233")
        self.assertEqual([side[3] for side in borders(runs)[0][4]], ["#112233"] * 4)


if __name__ == "__main__":
    unittest.main()
