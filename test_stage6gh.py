"""段6gh　color-mix(in xyz-d50, …) と、既存の合成経路への接続の回帰。

期待値は kagami.py の定数を使わず、sRGB 原色・D65/D50 白色点・Bradford 色順応行列から
有理数で組み立てた独立検算と一致する値。
"""

import unittest

from kagami import _parse_color_to_srgb, css_color, layout


def text_run(runs, text):
    return next(r for r in runs if r.get("text") == text)


def fills(runs):
    return [f for r in runs for f in r.get("fills", ())]


def borders(runs):
    return [b for r in runs for b in r.get("borders", ())]


class ColorMixXYZD50Tests(unittest.TestCase):
    def check(self, cases):
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(f"color-mix(in xyz-d50, {value})"), expected)

    def test_percentages(self):
        self.check([
            ("red, blue", "#bc00bc"),
            ("red 30%, blue", "#9500da"),
            ("30% red, blue", "#9500da"),
            ("red, 70% blue", "#9500da"),
            ("red 30%, blue 70%", "#9500da"),
            ("red 60%, blue 100%", "#a500cf"),
            ("red 90%, blue 30%", "#e10089"),
            ("red 30%, blue 30%", ("#bc00bc", 0.6)),
            ("#f00 25%, #00f 25%", ("#bc00bc", 0.5)),
            ("red 0%, blue 0%", ("#bc00bc", 0.0)),
            ("white, black", "#bcbcbc"),
            ("red, red", "#ff0000"),
        ])
        self.assertEqual(css_color("COLOR-MIX(IN XYZ-D50, RED 30%, BLUE)"), "#9500da")

    def test_xyz_d50_input_roundtrip_and_clipping(self):
        # color(xyz-d50 …) は順応の往復をせず成分をそのまま使う。
        self.assertEqual(_parse_color_to_srgb("color(xyz-d50 0.482 0.385 0.105)", target="xyz-d50"), (0.482, 0.385, 0.105, 1.0))
        self.assertEqual(_parse_color_to_srgb("color(xyz-d50 1 1 1)", target="xyz-d50"), (1.0, 1.0, 1.0, 1.0))
        self.check([
            ("color(xyz-d50 0.482 0.385 0.105), color(xyz-d50 0.482 0.385 0.105)", "#ec8e56"),
            # ガマット外の成分は sRGB 変換後に 0〜1 に切り詰めて丸める。
            ("color(xyz-d50 1 0 0), color(xyz-d50 0 0 1)", "#ff00df"),
            ("color(xyz-d50 1 1 1) 100%, black 0%", "#fffcff"),
        ])
        self.assertEqual(css_color("color(xyz-d50 0.482 0.385 0.105)"), "#ec8e56")

    def test_alpha_and_missing_components(self):
        self.check([
            ("rgb(255 0 0 / 0.5), rgb(0 0 255 / 0.5)", ("#bc00bc", 0.5)),
            ("rgb(255 0 0 / .25), blue", ("#7c00e7", 0.625)),
            ("rgb(255 0 0 / .25), rgb(0 0 255 / .75)", ("#8900e1", 0.5)),
            ("transparent, red", ("#ff0000", 0.5)),
            ("rgb(255 0 0 / none), rgb(0 0 255 / .5)", ("#bc00bc", 0.5)),
            ("rgb(255 0 0 / none), rgb(0 0 255 / none)", ("#bc00bc", 0.0)),
            # R/G/B と X/Y/Z の欠落は相手の XYZ（D50）成分を引き継ぐ。
            ("black, color(xyz-d50 .2 .2 .2)", "#5a5863"),
            ("rgb(none 0 0), color(xyz-d50 .2 .2 .2)", "#ad0066"),
            ("rgb(0 none 0), color(xyz-d50 .2 .2 .2)", "#00925a"),
            ("rgb(0 0 none), color(xyz-d50 .2 .2 .2)", "#41598d"),
            ("color(xyz-d50 none 0 0), color(xyz-d50 .2 .2 .2)", "#ad0066"),
            ("color(xyz 0 none 0), color(xyz-d50 .2 .2 .2)", "#00925a"),
            ("color(display-p3 0 0 none), color(xyz-d50 .2 .2 .2)", "#41598d"),
            ("color(xyz-d50 none 0 0), rgb(none 0 0)", "#000000"),
            # 欠落成分を含む場合は xyz（D65）・display-p3-linear と結果が異なる。
            ("rgb(none 0 0), blue", "#8200bc"),
            # Lab/LCH 等は類似成分を持たないので、全欠落でない限り 0 として変換する。
            ("lab(50% none none), red", "#ca5656"),
            ("lch(50% none none), red", "#ca5656"),
            ("lab(none none none), red", "#ff0000"),
        ])
        for src in ("lab(0 none none)", "lch(0 none none)", "oklab(0 none none)",
                    "oklch(0 none none)", "hsl(0 0% none)", "hwb(none 0% 100%)"):
            with self.subTest(src=src):
                self.assertEqual(css_color(f"color-mix(in xyz-d50, {src}, white)"), "#bcbcbc")
        self.assertEqual(css_color("color-mix(in xyz, rgb(none 0 0), blue)"), "#9300bc")
        self.assertEqual(css_color("color-mix(in display-p3-linear, rgb(none 0 0), blue)"), "#0000bc")

    def test_minimal_repro_table_cell(self):
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:color-mix(in xyz-d50, red 30%, blue);'
            'color:color-mix(in xyz-d50, rgb(255 0 0 / 0.5), rgb(0 0 255 / 0.5));'
            'border:1px solid color-mix(in xyz-d50, #f00 25%, #00f 25%)">A</td><td>B</td></tr></table>'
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
        runs = layout(template.format(cell="color-mix(in xyz-d50, red 30%, blue 30%)").encode(), 320, 100)
        ref = layout(template.format(cell="rgba(188,0,188,0.6)").encode(), 320, 100)
        self.assertEqual(runs, ref)

    def test_invalid_declarations_ignored(self):
        space = "xyz-d50"
        invalid = [
            f"color-mix({space}, red, blue)", "color-mix(in lch longer, red, blue)",
            "color-mix(in xyz_d50, red, blue)", "color-mix(in hwb shorter, red, blue)",
            f"color-mix(in {space} longer hue, red, blue)", f"color-mix(in {space}, )",
            f"color-mix(in {space}, color(--foo 1 0 0), blue)", f"color-mix(in {space}, red 10% 20%, blue)",
            f"color-mix(in {space}, red -1%, blue)", f"color-mix(in {space}, red 101%, blue)",
            f"color-mix(in {space}, red 1px, blue)", f"color-mix(in {space}, red 1e999%, blue)",
            f"color-mix(in {space}, color-mix(in {space}), blue)",
            f"color-mix(in {space}, unsupported-color(red, blue), blue)",
            f"color-mix(in {space}, color(from red --custom r g b), blue)",
            f"color-mix(in {space}, red, blue,)",
            f"color-mix(in {space}, color(display-p3-unknown 1 0 0), blue)",
            "color(display-p3-unknown 1 0 0)",
            f"color-mix(in {space}, color(xyz-d50 1e999 0 0), blue)",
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
            ("red", "#ff0000"),
            ("#0f8", "#00ff88"),
            ("rgb(255 0 0 / 0.5)", ("#ff0000", 0.5)),
            ("hsl(120 100% 50%)", "#00ff00"),
            ("hwb(0 0% 0%)", "#ff0000"),
            ("lab(50% none none)", "#777777"),
            ("oklab(50% none none)", "#636363"),
            ("color(xyz-d50 0.482 0.385 0.105)", "#ec8e56"),
            ("color-mix(in srgb, red 30%, blue)", "#4c00b2"),
            ("color-mix(in srgb-linear, red 30%, blue)", "#9500da"),
            ("color-mix(in oklab, red 30%, blue)", "#5d4bc8"),
            ("color-mix(in lab, red 30%, blue)", "#9c00b7"),
            ("color-mix(in xyz, red 30%, blue)", "#9500da"),
            ("color-mix(in display-p3, red 30%, blue)", "#4d08bd"),
            ("color-mix(in a98-rgb, red 30%, blue)", "#4b00b4"),
            ("color-mix(in prophoto-rgb, red 30%, blue)", "#9303c6"),
            ("color-mix(in rec2020, red 30%, blue)", "#7610bd"),
            ("color-mix(in display-p3-linear, red 30%, blue)", "#9500da"),
        ]:
            with self.subTest(value=value):
                self.assertEqual(css_color(value), expected)
        html = b'<div style="color:#123456"><p style="background-color:transparent;border:1px solid currentcolor">A</p></div>'
        ref = b'<div style="color:#123456"><p style="border:1px solid #123456">A</p></div>'
        runs = layout(html, 320, 100)
        self.assertEqual(fills(runs), [])
        self.assertEqual(runs, layout(ref, 320, 100))


if __name__ == "__main__":
    unittest.main()
