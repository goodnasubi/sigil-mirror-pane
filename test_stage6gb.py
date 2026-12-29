"""段6gb　XYZ（D65）補間と合成の回帰。"""

import unittest

from kagami import css_color, layout


def text_run(runs, text):
    return next(r for r in runs if r.get("text") == text)


def fills(runs):
    return [f for r in runs for f in r.get("fills", ())]


def borders(runs):
    return [b for r in runs for b in r.get("borders", ())]


class ColorMixXYZTests(unittest.TestCase):
    def check(self, cases):
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(value), expected)

    def test_percentages_and_alpha(self):
        # XYZ と線形 sRGB は線形変換で結ばれる。赤の重み w に対し
        # 255*(1.055*w**(1/2.4)-.055) を独立に丸める（青は 1-w）。
        self.check([
            ("COLOR-MIX(IN XYZ, red, blue)", "#bc00bc"),
            ("color-mix(in xyz, red 0%, blue 0%)", ("#bc00bc", 0.0)),
            ("color-mix(in xyz, red 30%, blue)", "#9500da"),
            ("color-mix(in xyz, red, 70% blue)", "#9500da"),
            ("color-mix(in xyz, 30% red, blue 70%)", "#9500da"),
            ("color-mix(in xyz, red 90%, blue 30%)", "#e10089"),
            ("color-mix(in xyz, #f00 25%, #00f 25%)", ("#bc00bc", .5)),
            ("color-mix(in xyz, rgb(255 0 0 / .25), rgb(0 0 255 / .75))", ("#8900e1", .5)),
            ("color-mix(in xyz, red, transparent)", ("#ff0000", .5)),
            ("color-mix(in xyz, rgb(255 0 0 / none), rgb(0 0 255 / .5))", ("#bc00bc", .5)),
        ])

    def test_analogous_components(self):
        # 相手の .2 を引き継いだ軸だけ .2、他は .1。CSS Color 4 の
        # XYZ→線形 sRGB 行列と伝達関数で独立に検算。
        for src, expected in [
            ("black", "#615755"),
            ("rgb(none 0 0)", "#b20057"),
            ("color(display-p3 0 none 0)", "#00914b"),
            ("color(xyz-d50 0 0 none)", "#4b597b"),
            ("color(xyz none 0 0)", "#b20057"),
            ("color(xyz-d65 0 none 0)", "#00914b"),
            ("color(srgb-linear 0 0 none)", "#4b597b"),
        ]:
            with self.subTest(src=src):
                self.assertEqual(css_color(f"color-mix(in xyz, {src}, color(xyz .2 .2 .2))"), expected)
        for src in ("lab(0 none none)", "lch(0 none none)", "oklab(0 none none)",
                    "oklch(0 none none)", "hsl(0 0% none)", "hwb(none 0% 100%)"):
            with self.subTest(src=src):
                self.assertEqual(css_color(f"color-mix(in xyz, {src}, white)"), "#bcbcbc")
        self.check([
            ("color-mix(in xyz, lab(none none none), red)", "#ff0000"),
            ("color-mix(in xyz, color(xyz none 0 0), rgb(none 0 0))", "#000000"),
        ])

    def test_minimal_repro_table_cell(self):
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:color-mix(in xyz, red 30%, blue);'
            'color:color-mix(in xyz, rgb(255 0 0 / 0.5), rgb(0 0 255 / 0.5));'
            'border:1px solid color-mix(in xyz, #f00 25%, #00f 25%)">A</td><td>B</td></tr></table>'
        )
        ref = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:#9500da;color:rgba(188,0,188,0.5);'
            'border:1px solid rgba(188,0,188,0.5)">A</td><td>B</td></tr></table>'
        )
        runs, ref_runs = layout(html.encode(), 320, 100), layout(ref.encode(), 320, 100)
        self.assertEqual(fills(runs), [[0, 0, 32, 22, "#9500da"]])
        self.assertEqual(borders(runs), borders(ref_runs))
        self.assertEqual(text_run(runs, "A")["color"], text_run(ref_runs, "A")["color"])
        self.assertEqual(text_run(runs, "B")["color"], "#000000")

    def test_opacity_and_column_background(self):
        template = (
            '<table style="background-color:yellow"><col style="background-color:blue">'
            '<tr><td style="background-color:{cell};color:{cell};opacity:.5">A</td></tr></table>'
        )
        runs = layout(template.format(cell="color-mix(in xyz, red 30%, blue 30%)").encode(), 320, 100)
        ref = layout(template.format(cell="rgba(188,0,188,0.6)").encode(), 320, 100)
        self.assertEqual(runs, ref)

    def test_invalid_declarations_ignored(self):
        invalid = [
            "color-mix(in hwb shorter, red, blue)", "color-mix(in xyz_d50, red, blue)",
            "color-mix(in xyz, red 1e999%, blue)",
            "color-mix(, red, blue)", "color-mix(in, red, blue)", "color-mix(in xyz red, blue)",
            "color-mix(in foo, red, blue)", "color-mix(in lch longer, red, blue)", "color-mix(in xyz longer hue, red, blue)",
            "color-mix(in xyz, )", "color-mix(in xyz, color(--foo 1 0 0), blue)", "color-mix(in xyz, red 10% 20%, blue)",
            "color-mix(in xyz, red -1%, blue)", "color-mix(in xyz, red 101%, blue)", "color-mix(in xyz, red 1px, blue)",
            "color-mix(in xyz, color-mix(in xyz), blue)", "color-mix(in xyz, unsupported-color(red, blue), blue)",
            "color-mix(in xyz, color(from red --custom r g b), blue)", "color-mix(in xyz, color(display-p3-unknown 1 0 0), blue)",
            "color-mix(in xyz, lab(1e999 0 0), blue)", "color-mix(in xyz, red, blue",
        ]
        for bad in invalid:
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))
        html = '<p style="color:#112233;color:color-mix(in xyz, red, unsupported-color(red, blue));background-color:red">A</p>'
        self.assertEqual(layout(html.encode(), 320, 100),
                         layout(b'<p style="color:#112233;background-color:red">A</p>', 320, 100))

    def test_existing_syntaxes_unchanged(self):
        self.check([
            ("color-mix(in lab, red 30%, blue)", "#9c00b7"),
            ("color-mix(in srgb, red 30%, blue)", "#4d00b3"),
            ("color-mix(in srgb-linear, red 30%, blue)", "#9500da"),
            ("color-mix(in oklab, red 30%, blue)", "#5d4bc8"),
            ("oklab(50% none none)", "#636363"),
            ("lab(50% none none)", "#777777"),
            ("color(srgb 0 0.5 0)", "#008000"),
        ])


if __name__ == "__main__":
    unittest.main()
