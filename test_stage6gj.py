"""段6gj　color-mix() の補間色空間省略（既定 oklab）と既存合成経路への接続の回帰。

期待値は kagami.py の定数を使わず、CSS Color 4 の Oklab 変換行列から組み立てた独立検算値。
"""

import unittest

from kagami import css_color, layout


def text_run(runs, text):
    return next(r for r in runs if r.get("text") == text)


def fills(runs):
    return [f for r in runs for f in r.get("fills", ())]


def borders(runs):
    return [b for r in runs for b in r.get("borders", ())]


class ColorMixOmittedSpaceTests(unittest.TestCase):
    def check(self, cases):
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(f"color-mix({value})"), expected)

    def test_percentages_and_default_oklab(self):
        # 独立検算（CSS Color 4 Oklab 変換行列）:
        # red  Oklab = (0.627955,  0.224863,  0.125846)
        # blue Oklab = (0.452014, -0.032457, -0.311528)
        # 50/50 -> (0.539985,  0.096203, -0.092841) -> #8c53a2
        # 30/70 -> (0.504796,  0.044739, -0.180316) -> #5d4bc8
        # 60/100 (正規化 37.5/62.5) -> (0.517992, 0.064038, -0.147513) -> #6f50ba
        # 20/60  (正規化 25/75, alpha_mult=0.8) -> (0.495999, 0.031873, -0.202185) -> (#5147d2, 0.8)
        # white + black (50/50) -> Oklab(0.5, 0, 0) -> #636363
        self.check([
            ("red, blue", "#8c53a2"),
            ("red 30%, blue", "#5d4bc8"),
            ("30% red, blue", "#5d4bc8"),
            ("red, 70% blue", "#5d4bc8"),
            ("red 30%, blue 70%", "#5d4bc8"),
            ("30% red, 70% blue", "#5d4bc8"),
            ("red 60%, blue 100%", "#6f50ba"),
            ("red 20%, blue 60%", ("#5147d2", 0.8)),
            ("red 30%, blue 30%", ("#8c53a2", 0.6)),
            ("#f00 25%, #00f 25%", ("#8c53a2", 0.5)),
            ("red 0%, blue 0%", ("#8c53a2", 0.0)),
            ("red 0%, blue", "#0000ff"),
            ("red 100%, blue", "#ff0000"),
            ("white, black", "#636363"),
            ("oklab(100% 0 0), oklab(0% 0 0)", "#636363"),
            ("oklch(100% 0 0), oklch(0% 0 0)", "#636363"),
            ("color(srgb 1 0 0), color(srgb 0 0 1)", "#8c53a2"),
            ("color(xyz 0.95047 1 1.08883), color(xyz 0 0 0)", "#636363"),
        ])
        self.assertEqual(css_color("COLOR-MIX(RED 30%, BLUE)"), "#5d4bc8")

    def test_out_of_gamut_clipping(self):
        # 補間結果が sRGB ガマット外の場合、sRGB 変換後に 0〜1 に切り詰めて 8 ビットに丸める。
        # oklab(0.7 0.3 0.0) -> raw sRGB [1.130051, -0.158491, 0.591387] -> #ff0097
        # oklab(0.8 -0.3 0.2) -> raw sRGB [-0.511848, 0.949300, -0.301626] -> #00f200
        self.check([
            ("oklab(0.7 0.3 0.2), oklab(0.7 0.3 -0.2)", "#ff0097"),
            ("oklab(0.8 -0.3 0.2), oklab(0.8 -0.3 0.2)", "#00f200"),
            ("color(display-p3 0 1 0), color(display-p3 0 1 0)", "#00ff00"),
        ])

    def test_alpha_and_missing_components(self):
        self.check([
            ("rgb(255 0 0 / 0.5), rgb(0 0 255 / 0.5)", ("#8c53a2", 0.5)),
            ("rgb(255 0 0 / 0.25), rgb(0 0 255 / 0.75)", ("#5147d2", 0.5)),
            ("red, transparent", ("#ff0000", 0.5)),
            ("oklab(0.5 0.1 -0.1 / none), oklab(0.5 0.1 -0.1 / 0.5)", (css_color("oklab(0.5 0.1 -0.1)"), 0.5)),
            ("oklab(0.5 0 0 / none), oklab(0.5 0 0 / none)", ("#636363", 0.0)),
            ("oklab(none 0.1 -0.1), oklab(0.5 none none)", css_color("oklab(0.5 0.1 -0.1)")),
            ("lab(none 0 0), oklab(0.5 0 0)", "#636363"),
            ("oklch(50% none none), oklab(0.5 0.1 -0.1)", css_color("oklab(0.5 0.1 -0.1)")),
            ("hsl(none none 50%), oklab(0.5 0.1 -0.1)", "#9054a9"),
            ("hsl(120 100% none), oklab(0.5 0 0)", "#636363"),
            ("rgb(none 0 255), red", "#8c53a2"),
            ("rgb(none none none), red", "#ff0000"),
            ("hwb(none none none), blue", "#0000ff"),
            ("color(display-p3 none none none), red", "#ff0000"),
        ])

    def test_same_as_explicit_oklab(self):
        for value in (
            "red, blue",
            "red 30%, blue",
            "30% red, blue 70%",
            "red 20%, blue 60%",
            "rgb(255 0 0 / 0.5), rgb(0 0 255 / 0.5)",
            "#f00 25%, #00f 25%",
            "hsl(120 50% 40% / .3), lab(60% 40 -20) 20%",
            "oklch(0.7 0.2 40), color(rec2020 0.1 0.9 0.3 / 40%)",
            "oklab(0.7 0.3 0.2), oklab(0.7 0.3 -0.2)",
            "oklab(none 0.1 -0.1), oklab(0.5 none none)",
            "rgb(none 0 255), red",
        ):
            with self.subTest(value=value):
                self.assertEqual(
                    css_color(f"color-mix({value})"),
                    css_color(f"color-mix(in oklab, {value})"),
                )

    def test_minimal_repro_table_cell(self):
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:color-mix(red 30%, blue);'
            'color:color-mix(rgb(255 0 0 / 0.5), rgb(0 0 255 / 0.5));'
            'border:1px solid color-mix(#f00 25%, #00f 25%)">A</td><td>B</td></tr></table>'
        )
        ref = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:color-mix(in oklab, red 30%, blue);'
            'color:color-mix(in oklab, rgb(255 0 0 / 0.5), rgb(0 0 255 / 0.5));'
            'border:1px solid color-mix(in oklab, #f00 25%, #00f 25%)">A</td><td>B</td></tr></table>'
        )
        runs, ref_runs = layout(html.encode(), 320, 100), layout(ref.encode(), 320, 100)
        self.assertEqual(runs, ref_runs)
        self.assertEqual(fills(runs), [[0, 0, 32, 22, "#5d4bc8"]])
        self.assertEqual(text_run(runs, "A")["color"], "#c6a9d0")
        self.assertEqual([side[3] for side in borders(runs)[0][4]], ["#c6a9d0"] * 4)
        self.assertEqual(text_run(runs, "B")["color"], "#000000")

    def test_opacity_and_column_background(self):
        template = (
            '<table style="background-color:yellow"><col style="background-color:blue">'
            '<tr><td style="background-color:{cell};color:{cell};opacity:.5">A</td></tr></table>'
        )
        runs = layout(template.format(cell="color-mix(red 25%, blue 25%)").encode(), 320, 100)
        ref = layout(template.format(cell="color-mix(in oklab, red 25%, blue 25%)").encode(), 320, 100)
        self.assertEqual(runs, ref)
        self.assertEqual(fills(runs)[-1][4], "#2315e8")

    def test_invalid_declarations_ignored(self):
        invalid = [
            "color-mix()",
            "color-mix(in, red, blue)",
            "color-mix(, red, blue)",
            "color-mix(in oklab, red)",
            "color-mix(in, blue)",
            "color-mix(in foo, red, blue)",
            "color-mix(in oklch shorter hue, red, blue)",
            "color-mix(in lch longer hue, red, blue)",
            "color-mix(in hsl shorter hue, red, blue)",
            "color-mix(in hwb shorter hue, red, blue)",
            "color-mix(in oklab longer hue, red, blue)",
            "color-mix(shorter hue, red, blue)",
            "color-mix(red)",
            "color-mix(red, )",
            "color-mix(, blue)",
            "color-mix(red, blue,)",
            "color-mix(red, green, blue)",
            "color-mix(red 30%, blue, green)",
            "color-mix(red 10% 20%, blue)",
            "color-mix(30% red 40%, blue)",
            "color-mix(red -1%, blue)",
            "color-mix(red 101%, blue)",
            "color-mix(red 1px, blue)",
            "color-mix(red 1e999%, blue)",
            "color-mix(red NaN%, blue)",
            "color-mix(red inf%, blue)",
            "color-mix(color-mix(red, yellow), blue)",
            "color-mix(color-mix(in oklab, red, yellow), blue)",
            "color-mix(light-dark(red, blue), green)",
            "color-mix(rgb(from red r g b), blue)",
            "color-mix(oklab(from red l a b), blue)",
            "color-mix(currentcolor, blue)",
            "color-mix(color(display-p3-linear 1 0 0), blue)",
            "color(display-p3-linear 1 0 0)",
            "color-mix(oklab(1e999 0 0), blue)",
            "color-mix(color(display-p3 1e200 0 0), blue)",
            "color-mix(hwb(0 -1e200% 0%), blue)",
            "color-mix(red, blue",
        ]
        for bad in invalid:
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))
        html = b'<p style="color:#112233;color:color-mix(in, red, blue);background-color:red">A</p>'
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
