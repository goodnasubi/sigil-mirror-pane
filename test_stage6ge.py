"""段6ge　color-mix(in prophoto-rgb, …) と、既存の合成経路への接続の回帰。

期待値は kagami.py の定数を使わず、CSSWG conversions.js を Node.js で実行した独立検算と一致する値。
"""

import unittest

from kagami import css_color, layout


def text_run(runs, text):
    return next(r for r in runs if r.get("text") == text)


def fills(runs):
    return [f for r in runs for f in r.get("fills", ())]


def borders(runs):
    return [b for r in runs for b in r.get("borders", ())]


class ColorMixProPhotoRGBTests(unittest.TestCase):
    def check(self, cases):
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(f"color-mix(in prophoto-rgb, {value})"), expected)

    def test_percentages(self):
        self.check([
            ("red, blue", "#ba039d"),
            ("red 30%, blue", "#9303c6"),
            ("30% red, blue", "#9303c6"),
            ("red, 70% blue", "#9303c6"),
            ("red 30%, blue 70%", "#9303c6"),
            ("red 60%, blue 100%", "#a303b7"),
            ("red 30%, blue 30%", ("#ba039d", 0.6)),
            ("#f00 25%, #00f 25%", ("#ba039d", 0.5)),
            ("red 0%, blue 0%", ("#ba039d", 0.0)),
            ("white, black", "#929292"),
            ("red, red", "#ff0000"),
            # 伝達関数の線形区間（|c| < 1/512）を通る極暗色の補間。
            ("rgb(6 6 6), black", "#030303"),
        ])
        self.assertEqual(css_color("COLOR-MIX(IN PROPHOTO-RGB, RED 30%, BLUE)"), "#9303c6")

    def test_wide_gamut_clipping_and_roundtrip(self):
        # ProPhoto RGB の原色は sRGB の外なので、最終成分を 0〜1 に切り詰める。
        # color(prophoto-rgb …) 入力は往復変換せずそのまま補間する。
        self.check([
            ("color(prophoto-rgb 1 0 0), color(prophoto-rgb 1 0 0)", "#ff0000"),
            ("color(prophoto-rgb 0 1 0) 100%, red 0%", "#00ff00"),
            ("color(prophoto-rgb 1 0 0), color(prophoto-rgb 0 0 1)", "#bb009c"),
            ("color(prophoto-rgb 0.5 0.25 0.25), color(prophoto-rgb 0.5 0.25 0.25)", "#bb3550"),
            ("color(prophoto-rgb 0.5 0.25 0.25) 100%, blue 0%", "#bb3550"),
            ("color(prophoto-rgb 0.5 0.5 0.5), color(prophoto-rgb 0.5 0.5 0.5)", "#929292"),
            ("color(prophoto-rgb 0.02 0.02 0.02), color(prophoto-rgb 0.02 0.02 0.02)", "#040404"),
            ("color(prophoto-rgb 1.2 0.5 0.5), color(prophoto-rgb 0 0.5 0.5)", "#be8c92"),
        ])

    def test_alpha_and_missing_components(self):
        self.check([
            ("rgb(255 0 0 / 0.5), rgb(0 0 255 / 0.5)", ("#ba039d", 0.5)),
            ("rgb(255 0 0 / .25), blue", ("#7902da", 0.625)),
            ("transparent, red", ("#ff0000", 0.5)),
            ("rgb(255 0 0 / none), rgb(0 0 255 / none)", ("#ba039d", 0.0)),
            # R/G/B の欠落は相手の ProPhoto RGB 成分を引き継ぐ。
            ("color(prophoto-rgb none 0.5 0), rgb(255 0 0)", "#f85a00"),
            ("color(prophoto-rgb none none none), red", "#ff0000"),
            ("color(xyz none 0 0), color(prophoto-rgb 1 0 0)", "#ff0000"),
            ("rgb(0 none 0), color(prophoto-rgb 0 1 0)", "#00ff00"),
            ("lab(none none none), blue", "#0000ff"),
        ])

    def test_minimal_repro_table_cell(self):
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:color-mix(in prophoto-rgb, red 30%, blue);'
            'color:color-mix(in prophoto-rgb, rgb(255 0 0 / 0.5), rgb(0 0 255 / 0.5));'
            'border:1px solid color-mix(in prophoto-rgb, #f00 25%, #00f 25%)">A</td><td>B</td></tr></table>'
        )
        ref = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:#9303c6;color:rgba(186,3,157,0.5);'
            'border:1px solid rgba(186,3,157,0.5)">A</td><td>B</td></tr></table>'
        )
        runs, ref_runs = layout(html.encode(), 320, 100), layout(ref.encode(), 320, 100)
        self.assertEqual(fills(runs), [[0, 0, 32, 22, "#9303c6"]])
        self.assertEqual(borders(runs), borders(ref_runs))
        self.assertEqual(text_run(runs, "A")["color"], text_run(ref_runs, "A")["color"])
        self.assertEqual(text_run(runs, "B")["color"], "#000000")

    def test_opacity_and_column_background(self):
        template = (
            '<table style="background-color:yellow"><col style="background-color:blue">'
            '<tr><td style="background-color:{cell};color:{cell};opacity:.5">A</td></tr></table>'
        )
        runs = layout(template.format(cell="color-mix(in prophoto-rgb, red 30%, blue 30%)").encode(), 320, 100)
        ref = layout(template.format(cell="rgba(186,3,157,0.6)").encode(), 320, 100)
        self.assertEqual(runs, ref)

    def test_invalid_declarations_ignored(self):
        invalid = [
            "color-mix(, red, blue)",
            "color-mix(in display-p4, red, blue)",
            "color-mix(in lch longer, red, blue)",
            "color-mix(in prophoto-rgb longer hue, red, blue)",
            "color-mix(in prophoto-rgb, )",
            "color-mix(in prophoto-rgb, color(--foo 1 0 0), blue)",
            "color-mix(in prophoto-rgb, red 10% 20%, blue)",
            "color-mix(in prophoto-rgb, red -1%, blue)",
            "color-mix(in prophoto-rgb, red 101%, blue)",
            "color-mix(in prophoto-rgb, red 1px, blue)",
            "color-mix(in prophoto-rgb, color-mix(in prophoto-rgb), blue)",
            "color-mix(in prophoto-rgb, unsupported-color(red, blue), blue)",
            "color-mix(in prophoto-rgb, color(from red --custom r g b), blue)",
            "color-mix(in prophoto-rgb, color(display-p3-unknown 1 0 0), blue)",
            "color-mix(in prophoto-rgb, color(prophoto-rgb 1e999 0 0), blue)",
            "color-mix(in prophoto-rgb, hwb(0 -1e200% 0%), blue)",
            "color-mix(in prophoto-rgb, red, blue",
        ]
        for bad in invalid:
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))
        html = '<p style="color:#112233;color:color-mix(in prophoto-rgb, red, unsupported-color(red, blue));background-color:red">A</p>'
        self.assertEqual(
            layout(html.encode(), 320, 100),
            layout(b'<p style="color:#112233;background-color:red">A</p>', 320, 100),
        )

    def test_currentcolor_and_transparent(self):
        html = '<div style="color:#123456;background-color:transparent;border:1px solid currentcolor">A</div>'
        runs = layout(html.encode(), 320, 100)
        self.assertEqual(fills(runs), [])
        self.assertEqual(borders(runs)[0][-1][0][-1], "#123456")

    def test_existing_syntaxes_unchanged(self):
        for value, expected in [
            ("color-mix(in srgb, red 30%, blue)", "#4d00b3"),
            ("color-mix(in srgb-linear, red 30%, blue)", "#9500da"),
            ("color-mix(in oklab, red 30%, blue)", "#5d4bc8"),
            ("color-mix(in lab, red 30%, blue)", "#9c00b7"),
            ("color-mix(in xyz, red 30%, blue)", "#9500da"),
            ("color-mix(in display-p3, red 30%, blue)", "#4d08bd"),
            ("color-mix(in a98-rgb, red 30%, blue)", "#4b00b4"),
            ("color(prophoto-rgb .5 .5 .5)", "#929292"),
            ("red", "#ff0000"),
            ("#00f", "#0000ff"),
            ("rgb(255 none 0)", "#ff0000"),
            ("hsl(0 100% 50%)", "#ff0000"),
            ("hwb(0 none none)", "#ff0000"),
            ("lab(50% none none)", "#777777"),
            ("lch(50% none none)", "#777777"),
            ("oklab(50% none none)", "#636363"),
            ("oklch(50% none none)", "#636363"),
        ]:
            with self.subTest(value=value):
                self.assertEqual(css_color(value), expected)


if __name__ == "__main__":
    unittest.main()
