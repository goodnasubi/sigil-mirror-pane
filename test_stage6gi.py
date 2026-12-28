"""段6gi　color-mix(in xyz-d65, …) と、既存の合成経路への接続の回帰。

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


class ColorMixXyzD65Tests(unittest.TestCase):
    def check(self, cases):
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(f"color-mix(in xyz-d65, {value})"), expected)

    def test_percentages(self):
        self.check([
            ("red, blue", "#bc00bc"),
            ("red 30%, blue", "#9500da"),
            ("30% red, blue", "#9500da"),
            ("red, 70% blue", "#9500da"),
            ("red 30%, blue 70%", "#9500da"),
            ("red 60%, blue 100%", "#a500cf"),
            ("red 30%, blue 30%", ("#bc00bc", 0.6)),
            ("#f00 25%, #00f 25%", ("#bc00bc", 0.5)),
            ("red 0%, blue 0%", ("#bc00bc", 0.0)),
            ("white, black", "#bcbcbc"),
        ])
        self.assertEqual(css_color("COLOR-MIX(IN XYZ-D65, RED 30%, BLUE)"), "#9500da")

    def test_xyz_input_round_trip_and_clipping(self):
        self.assertEqual(css_color("color(xyz-d65 0.2 0.3 0.4)"), "#00a7a4")
        self.check([
            ("color(xyz-d65 0.2 0.3 0.4), color(xyz-d65 0.2 0.3 0.4)", "#00a7a4"),
            ("color(xyz 0.2 0.3 0.4), color(xyz-d65 0.2 0.3 0.4)", "#00a7a4"),
            # sRGB の外の色は 0〜1 に切り詰める。
            ("color(xyz-d65 1 0 0), color(xyz 0 0 1)", "#ff00c5"),
            ("color(display-p3 0 1 0), color(display-p3 0 1 0)", "#00ff00"),
        ])

    def test_alpha_and_missing_components(self):
        self.check([
            ("rgb(255 0 0 / 0.5), rgb(0 0 255 / 0.5)", ("#bc00bc", 0.5)),
            ("rgb(255 0 0 / .25), blue", ("#7c00e7", 0.625)),
            ("transparent, red", ("#ff0000", 0.5)),
            ("rgb(255 0 0 / none), rgb(0 0 255 / none)", ("#bc00bc", 0.0)),
            # R/G/B の欠落は類似する X/Y/Z として相手の成分を引き継ぐ。
            ("rgb(none 0 0), blue", "#9300bc"),
            ("color(xyz-d65 none 0.5 0.2), rgb(255 0 0)", "#de8f49"),
            ("lab(50% none none), red", "#ca5656"),
        ])

    def test_same_as_xyz(self):
        # xyz は xyz-d65 の別名なので、欠落の有無にかかわらず同じ結果になる。
        for value in (
            "red 30%, blue", "hsl(120 50% 40% / .3), lab(60% 40 -20) 20%",
            "oklch(0.7 0.2 40), color(rec2020 0.1 0.9 0.3 / 40%)",
            "rgb(none 0 0), blue", "color(xyz-d50 0.2 none 0.4), color(a98-rgb none 0.5 0.5)",
        ):
            with self.subTest(value=value):
                self.assertEqual(css_color(f"color-mix(in xyz-d65, {value})"),
                                 css_color(f"color-mix(in xyz, {value})"))

    def test_minimal_repro_table_cell(self):
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:color-mix(in xyz-d65, red 30%, blue);'
            'color:color-mix(in xyz-d65, rgb(255 0 0 / 0.5), rgb(0 0 255 / 0.5));'
            'border:1px solid color-mix(in xyz-d65, #f00 25%, #00f 25%)">A</td><td>B</td></tr></table>'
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
        runs = layout(template.format(cell="color-mix(in xyz-d65, red 30%, blue 30%)").encode(), 320, 100)
        ref = layout(template.format(cell="rgba(188,0,188,0.6)").encode(), 320, 100)
        self.assertEqual(runs, ref)

    def test_invalid_declarations_ignored(self):
        space = "xyz-d65"
        invalid = [
            f"color-mix({space}, red, blue)", "color-mix(, red, blue)",
            "color-mix(in xyz_d65, red, blue)", "color-mix(in xyz-d60, red, blue)",
            "color-mix(in lch longer, red, blue)", f"color-mix(in {space} longer hue, red, blue)",
            f"color-mix(in {space}, )", f"color-mix(in {space}, color(--foo 1 0 0), blue)",
            f"color-mix(in {space}, red 10% 20%, blue)", f"color-mix(in {space}, red -1%, blue)",
            f"color-mix(in {space}, red 101%, blue)", f"color-mix(in {space}, red 1px, blue)",
            f"color-mix(in {space}, red 1e999%, blue)",
            f"color-mix(in {space}, color-mix(in {space}), blue)",
            f"color-mix(in {space}, unsupported-color(red, blue), blue)",
            f"color-mix(in {space}, color(from red --custom r g b), blue)",
            f"color-mix(in {space}, red, blue,)",
            f"color-mix(in {space}, color(display-p3-unknown 1 0 0), blue)",
            "color(display-p3-unknown 1 0 0)",
            f"color-mix(in {space}, color(xyz-d65 1e999 0 0), blue)",
            f"color-mix(in {space}, color(display-p3 1e200 0 0), blue)",
            f"color-mix(in {space}, hwb(0 -1e200% 0%), blue)",
            f"color-mix(in {space}, red, blue",
        ]
        for bad in invalid:
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))
        html = f'<p style="color:#112233;color:color-mix(in {space} longer hue, red, blue);background-color:red">A</p>'
        self.assertEqual(layout(html.encode(), 320, 100),
                         layout(b'<p style="color:#112233;background-color:red">A</p>', 320, 100))

    def test_existing_syntaxes_unchanged(self):
        for value, expected in [
            ("color-mix(in srgb, red 30%, blue)", "#4c00b2"),
            ("color-mix(in srgb-linear, red 30%, blue)", "#9500da"),
            ("color-mix(in oklab, red 30%, blue)", "#5d4bc8"),
            ("color-mix(in lab, red 30%, blue)", "#9c00b7"),
            ("color-mix(in xyz, red 30%, blue)", "#9500da"),
            ("color-mix(in xyz-d50, rgb(none 0 0), blue)", "#8200bc"),
            ("color-mix(in display-p3, red 30%, blue)", "#4d08bd"),
            ("color-mix(in display-p3-linear, red 30%, blue)", "#9500da"),
            ("color-mix(in rec2020, red 30%, blue)", "#7610bd"),
            ("color(xyz-d65 0 0.5 0)", "#00f800"),
            ("transparent", None),
        ]:
            with self.subTest(value=value):
                self.assertEqual(css_color(value), expected)
        for space in ("a98-rgb", "prophoto-rgb"):
            with self.subTest(space=space):
                self.assertEqual(css_color(f"color-mix(in {space}, red, red)"), "#ff0000")


if __name__ == "__main__":
    unittest.main()
