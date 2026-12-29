"""段6gc　color-mix(in display-p3, …) と、既存の合成経路への接続の回帰。

期待値は kagami.py の定数を使わず、原色座標から行列を組み立てた独立検算と一致する値。
"""

import unittest

from kagami import css_color, layout


def text_run(runs, text):
    return next(r for r in runs if r.get("text") == text)


def fills(runs):
    return [f for r in runs for f in r.get("fills", ())]


def borders(runs):
    return [b for r in runs for b in r.get("borders", ())]


class ColorMixDisplayP3Tests(unittest.TestCase):
    def check(self, cases):
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(f"color-mix(in display-p3, {value})"), expected)

    def test_percentages(self):
        self.check([
            ("red, blue", "#800a91"),
            ("red 30%, blue", "#4d08bd"),
            ("30% red, blue", "#4d08bd"),
            ("red, 70% blue", "#4d08bd"),
            ("red 30%, blue 70%", "#4d08bd"),
            ("red 60%, blue 100%", "#6009ad"),
            ("red 30%, blue 30%", ("#800a91", 0.6)),
            ("#f00 25%, #00f 25%", ("#800a91", 0.5)),
            ("red 0%, blue 0%", ("#800a91", 0.0)),
            ("white, black", "#808080"),
            ("red, red", "#ff0000"),
        ])
        self.assertEqual(css_color("COLOR-MIX(IN DISPLAY-P3, RED 30%, BLUE)"), "#4d08bd")

    def test_wide_gamut_clipping(self):
        # Display P3 の原色は sRGB の外なので、最終成分を 0〜1 に切り詰める。
        self.check([
            ("color(display-p3 1 0 0), color(display-p3 1 0 0)", "#ff0000"),
            ("color(display-p3 0 1 0) 100%, red 0%", "#00ff00"),
            ("color(display-p3 1 0 0), color(display-p3 0 0 1)", "#8c0084"),
        ])

    def test_alpha_and_missing_components(self):
        self.check([
            ("rgb(255 0 0 / 0.5), rgb(0 0 255 / 0.5)", ("#800a91", 0.5)),
            ("rgb(255 0 0 / .25), blue", ("#3407d3", 0.625)),
            ("transparent, red", ("#ff0000", 0.5)),
            ("rgb(255 0 0 / none), rgb(0 0 255 / none)", ("#800a91", 0.0)),
            # R/G/B の欠落は相手の Display P3 成分を引き継ぐ。
            ("color(display-p3 none 0.5 0), rgb(255 0 0)", "#fd4b00"),
            ("color(display-p3 none none none), red", "#ff0000"),
            # Lab は類似成分を持たないので、全欠落でない限り 0 として変換する。
            ("lab(50% none none), red", "#be4e49"),
        ])

    def test_minimal_repro_table_cell(self):
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:color-mix(in display-p3, red 30%, blue);'
            'color:color-mix(in display-p3, rgb(255 0 0 / 0.5), rgb(0 0 255 / 0.5));'
            'border:1px solid color-mix(in display-p3, #f00 25%, #00f 25%)">A</td><td>B</td></tr></table>'
        )
        ref = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:#4d08bd;color:rgba(128,10,145,0.5);'
            'border:1px solid rgba(128,10,145,0.5)">A</td><td>B</td></tr></table>'
        )
        runs, ref_runs = layout(html.encode(), 320, 100), layout(ref.encode(), 320, 100)
        self.assertEqual(fills(runs), [[0, 0, 32, 22, "#4d08bd"]])
        self.assertEqual(borders(runs), borders(ref_runs))
        self.assertEqual(text_run(runs, "A")["color"], text_run(ref_runs, "A")["color"])
        self.assertEqual(text_run(runs, "B")["color"], "#000000")

    def test_opacity_and_column_background(self):
        template = (
            '<table style="background-color:yellow"><col style="background-color:blue">'
            '<tr><td style="background-color:{cell};color:{cell};opacity:.5">A</td></tr></table>'
        )
        runs = layout(template.format(cell="color-mix(in display-p3, red 30%, blue 30%)").encode(), 320, 100)
        ref = layout(template.format(cell="rgba(128,10,145,0.6)").encode(), 320, 100)
        self.assertEqual(runs, ref)

    def test_invalid_declarations_ignored(self):
        invalid = [
            "color-mix(display-p3, red, blue)", "color-mix(in display-p4, red, blue)",
            "color-mix(in lch longer, red, blue)", "color-mix(in display-p3 longer hue, red, blue)",
            "color-mix(in display-p3, )", "color-mix(in display-p3, color(--foo 1 0 0), blue)",
            "color-mix(in display-p3, red 10% 20%, blue)", "color-mix(in display-p3, red -1%, blue)",
            "color-mix(in display-p3, red 101%, blue)", "color-mix(in display-p3, red 1px, blue)",
            "color-mix(in display-p3, color-mix(in display-p3), blue)",
            "color-mix(in display-p3, unsupported-color(red, blue), blue)",
            "color-mix(in display-p3, color(from red --custom r g b), blue)", "color-mix(in display-p3, color(display-p3-unknown 1 0 0), blue)",
            "color-mix(in display-p3, color(display-p3 1e999 0 0), blue)",
            "color-mix(in display-p3, hwb(0 -1e200% 0%), blue)", "color-mix(in display-p3, red, blue",
        ]
        for bad in invalid:
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))
        html = '<p style="color:#112233;color:color-mix(in lch longer, red, blue);background-color:red">A</p>'
        self.assertEqual(layout(html.encode(), 320, 100),
                         layout(b'<p style="color:#112233;background-color:red">A</p>', 320, 100))

    def test_existing_syntaxes_unchanged(self):
        for value, expected in [
            ("color-mix(in srgb, red 30%, blue)", "#4d00b3"),
            ("color-mix(in srgb-linear, red 30%, blue)", "#9500da"),
            ("color-mix(in oklab, red 30%, blue)", "#5d4bc8"),
            ("color-mix(in lab, red 30%, blue)", "#9c00b7"),
            ("color-mix(in xyz, red 30%, blue)", "#9500da"),
            ("color(display-p3 0.5 0.25 0.25)", "#893b3e"),
        ]:
            with self.subTest(value=value):
                self.assertEqual(css_color(value), expected)


if __name__ == "__main__":
    unittest.main()
