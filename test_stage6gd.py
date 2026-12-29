"""段6gd　color-mix(in a98-rgb, …) と、既存の合成経路への接続の回帰。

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


class ColorMixA98RGBTests(unittest.TestCase):
    def check(self, cases):
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(f"color-mix(in a98-rgb, {value})"), expected)

    def test_percentages(self):
        self.check([
            ("red, blue", "#810081"),
            ("red 30%, blue", "#4b00b4"),
            ("30% red, blue", "#4b00b4"),
            ("red, 70% blue", "#4b00b4"),
            ("red 30%, blue 70%", "#4b00b4"),
            ("red 60%, blue 100%", "#5f00a1"),
            ("red 30%, blue 30%", ("#810081", 0.6)),
            ("#f00 25%, #00f 25%", ("#810081", 0.5)),
            ("red 0%, blue 0%", ("#810081", 0.0)),
            ("white, black", "#818181"),
            ("red, red", "#ff0000"),
        ])
        self.assertEqual(css_color("COLOR-MIX(IN A98-RGB, RED 30%, BLUE)"), "#4b00b4")

    def test_wide_gamut_clipping(self):
        # A98 RGB の原色は sRGB の外なので、最終成分を 0〜1 に切り詰める。
        self.check([
            ("color(a98-rgb 1 0 0), color(a98-rgb 1 0 0)", "#ff0000"),
            ("color(a98-rgb 0 1 0) 100%, red 0%", "#00ff00"),
            ("color(a98-rgb 1 0 0), color(a98-rgb 0 0 1)", "#960083"),
        ])

    def test_alpha_and_missing_components(self):
        self.check([
            ("rgb(255 0 0 / 0.5), rgb(0 0 255 / 0.5)", ("#810081", 0.5)),
            ("rgb(255 0 0 / .25), blue", ("#3000cd", 0.625)),
            ("transparent, red", ("#ff0000", 0.5)),
            ("rgb(255 0 0 / none), rgb(0 0 255 / none)", ("#810081", 0.0)),
            # R/G/B の欠落は相手の A98 RGB 成分を引き継ぐ。
            ("color(a98-rgb none 0.5 0), rgb(255 0 0)", "#fd3e00"),
            ("color(a98-rgb none none none), red", "#ff0000"),
            ("color(xyz none 0 0), color(a98-rgb 1 0 0)", "#ff0000"),
            ("rgb(0 none 0), color(a98-rgb 0 1 0)", "#00ff00"),
            ("lab(none none none), blue", "#0000ff"),
        ])

    def test_minimal_repro_table_cell(self):
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:color-mix(in a98-rgb, red 30%, blue);'
            'color:color-mix(in a98-rgb, rgb(255 0 0 / 0.5), rgb(0 0 255 / 0.5));'
            'border:1px solid color-mix(in a98-rgb, #f00 25%, #00f 25%)">A</td><td>B</td></tr></table>'
        )
        ref = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:#4b00b4;color:rgba(129,0,129,0.5);'
            'border:1px solid rgba(129,0,129,0.5)">A</td><td>B</td></tr></table>'
        )
        runs, ref_runs = layout(html.encode(), 320, 100), layout(ref.encode(), 320, 100)
        self.assertEqual(fills(runs), [[0, 0, 32, 22, "#4b00b4"]])
        self.assertEqual(borders(runs), borders(ref_runs))
        self.assertEqual(text_run(runs, "A")["color"], text_run(ref_runs, "A")["color"])
        self.assertEqual(text_run(runs, "B")["color"], "#000000")

    def test_opacity_and_column_background(self):
        template = (
            '<table style="background-color:yellow"><col style="background-color:blue">'
            '<tr><td style="background-color:{cell};color:{cell};opacity:.5">A</td></tr></table>'
        )
        runs = layout(template.format(cell="color-mix(in a98-rgb, red 30%, blue 30%)").encode(), 320, 100)
        ref = layout(template.format(cell="rgba(129,0,129,0.6)").encode(), 320, 100)
        self.assertEqual(runs, ref)

    def test_invalid_declarations_ignored(self):
        invalid = [
            "color-mix(, red, blue)", "color-mix(in display-p4, red, blue)",
            "color-mix(in lch longer, red, blue)", "color-mix(in a98-rgb longer hue, red, blue)",
            "color-mix(in a98-rgb, )", "color-mix(in a98-rgb, color(--foo 1 0 0), blue)",
            "color-mix(in a98-rgb, red 10% 20%, blue)", "color-mix(in a98-rgb, red -1%, blue)",
            "color-mix(in a98-rgb, red 101%, blue)", "color-mix(in a98-rgb, red 1px, blue)",
            "color-mix(in a98-rgb, color-mix(in a98-rgb), blue)",
            "color-mix(in a98-rgb, unsupported-color(red, blue), blue)",
            "color-mix(in a98-rgb, color(from red --custom r g b), blue)", "color-mix(in a98-rgb, color(display-p3-unknown 1 0 0), blue)",
            "color-mix(in a98-rgb, color(a98-rgb 1e999 0 0), blue)",
            "color-mix(in a98-rgb, hwb(0 -1e200% 0%), blue)", "color-mix(in a98-rgb, red, blue",
        ]
        for bad in invalid:
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))
        html = '<p style="color:#112233;color:color-mix(in a98-rgb, red, unsupported-color(red, blue));background-color:red">A</p>'
        self.assertEqual(layout(html.encode(), 320, 100),
                         layout(b'<p style="color:#112233;background-color:red">A</p>', 320, 100))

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
            ("color(a98-rgb .5 .5 .5)", "#818181"),
            ("red", "#ff0000"), ("#00f", "#0000ff"),
            ("rgb(255 none 0)", "#ff0000"), ("hsl(0 100% 50%)", "#ff0000"),
            ("hwb(0 none none)", "#ff0000"),
            ("lab(50% none none)", "#777777"), ("lch(50% none none)", "#777777"),
            ("oklab(50% none none)", "#636363"), ("oklch(50% none none)", "#636363"),
        ]:
            with self.subTest(value=value):
                self.assertEqual(css_color(value), expected)


if __name__ == "__main__":
    unittest.main()
