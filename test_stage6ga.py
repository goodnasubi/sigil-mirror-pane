"""段6ga　color-mix(in lab, …) と、段6ey〜6fzの合成経路への接続の回帰。

期待値は kagami.py の定数を使わず、原色座標と Bradford 錐体行列から Lab 変換を組み立てた独立検算と一致する値。
"""

import unittest

from kagami import css_color, layout


def text_run(runs, text):
    return next(r for r in runs if r.get("text") == text)


def fills(runs):
    return [f for r in runs for f in r.get("fills", ())]


def borders(runs):
    return [b for r in runs for b in r.get("borders", ())]


class ColorMixLabTests(unittest.TestCase):
    def check(self, cases):
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(value), expected)

    def test_percentages(self):
        self.check([
            ("color-mix(in lab, red, blue)", "#c10088"),
            ("color-mix(in lab, red 30%, blue)", "#9c00b7"),
            ("color-mix(in lab, 30% red, blue)", "#9c00b7"),
            ("color-mix(in lab, red, blue 70%)", "#9c00b7"),
            ("color-mix(in lab, red 30%, blue 70%)", "#9c00b7"),
            ("color-mix(in lab, red 60%, blue 140%)", None),
            ("color-mix(in lab, red 60%, blue 100%)", "#ac00a5"),
            ("color-mix(in lab, red 25%, blue 25%)", ("#c10088", 0.5)),
            ("color-mix(in lab, red 100%, blue 0%)", "#ff0000"),
            ("color-mix(in lab, red 0%, blue 0%)", ("#c10088", 0.0)),
            ("color-mix(in lab, white, black)", "#777777"),
            ("color-mix(in lab, red, red)", "#ff0000"),
            ("COLOR-MIX(IN LAB, RED, BLUE)", "#c10088"),
        ])

    def test_inputs_in_other_spaces(self):
        # Lab 上の中点は lab(60% 5 5)。
        self.check([
            ("color-mix(in lab, lab(50% 20 20), lab(70% -10 -10))", css_color("lab(60% 5 5)")),
            ("color-mix(in lab, lch(50% 0 0), lch(70% 0 0))", css_color("lab(60% 0 0)")),
            ("color-mix(in lab, #f00, #00f)", "#c10088"),
            ("color-mix(in lab, hsl(0 100% 50%), hwb(240 0% 0%))", "#c10088"),
            ("color-mix(in lab, color(srgb 1 0 0), rgb(0 0 255))", "#c10088"),
            ("color-mix(in lab, oklab(62.795536% 0.224863 0.125846), blue)", "#c10088"),
            ("color-mix(in lab, oklch(62.795536% 0.257683 29.233885), blue)", "#c10088"),
        ])

    def test_alpha_and_missing_components(self):
        self.check([
            ("color-mix(in lab, rgb(255 0 0 / 0.5), rgb(0 0 255 / 0.5))", ("#c10088", 0.5)),
            # 異なるアルファの事前乗算（赤 0.25・青 1）。
            ("color-mix(in lab, rgb(255 0 0 / 0.25), blue)", ("#8400ce", 0.625)),
            ("color-mix(in lab, transparent, red)", ("#ff0000", 0.5)),
            # 欠落成分は相手の値を引き継ぐ。
            ("color-mix(in lab, lab(none 20 20), lab(60% -10 -10))", css_color("lab(60% 5 5)")),
            ("color-mix(in lab, lab(50% none none), lab(70% 10 10))", css_color("lab(60% 10 10)")),
            ("color-mix(in lab, lch(50% none none), lab(70% 10 10))", css_color("lab(60% 10 10)")),
            ("color-mix(in lab, hsl(none none 50%), lab(70% 10 10))", css_color("color-mix(in lab, lab(53.388967% 10 10), lab(70% 10 10))")),
            ("color-mix(in lab, rgb(none none none), lab(50% 20 30))", css_color("lab(50% 20 30)")),
            ("color-mix(in lab, rgb(255 0 0 / none), blue)", "#c10088"),
        ])
        value, alpha = css_color("color-mix(in lab, rgb(255 0 0 / none), rgb(0 0 255 / none))")
        self.assertEqual((value, alpha), ("#c10088", 0.0))

    def test_extreme_hwb_does_not_raise(self):
        # hwb() の極端な負値は sRGB 値が巨大になる。例外を出さず、宣言を無効にする。
        for space in ("oklab", "lab"):
            for bad in ("hwb(0 -1e200% 0%)", "hwb(0 0% -1e200%)"):
                with self.subTest(space=space, bad=bad):
                    self.assertIsNone(css_color(f"color-mix(in {space}, {bad}, blue)"))
                    self.assertIsNone(css_color(f"color-mix(in {space}, blue, {bad})"))
        html = '<p style="color:#112233;color:color-mix(in lab, hwb(0 -1e200% 0%), blue)">A</p>'
        self.assertEqual(layout(html.encode(), 320, 100), layout(b'<p style="color:#112233">A</p>', 320, 100))

    def test_minimal_repro_table_cell(self):
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:color-mix(in lab, red 30%, blue);'
            'color:color-mix(in lab, rgb(255 0 0 / 0.5), rgb(0 0 255 / 0.5));'
            'border:1px solid color-mix(in lab, #f00 25%, #00f 25%)">A</td><td>B</td></tr></table>'
        )
        ref = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:#9c00b7;color:rgba(193,0,136,0.5);'
            'border:1px solid rgba(193,0,136,0.5)">A</td><td>B</td></tr></table>'
        )
        runs, ref_runs = layout(html.encode(), 320, 100), layout(ref.encode(), 320, 100)
        self.assertEqual(fills(runs), [[0, 0, 32, 22, "#9c00b7"]])
        self.assertEqual(borders(runs), borders(ref_runs))
        self.assertEqual(text_run(runs, "A")["color"], text_run(ref_runs, "A")["color"])
        self.assertEqual(text_run(runs, "B")["color"], "#000000")

    def test_opacity_and_column_background(self):
        template = (
            '<table style="background-color:yellow"><col style="background-color:blue">'
            '<tr><td style="background-color:{cell};color:{cell};opacity:.5">A</td></tr></table>'
        )
        runs = layout(template.format(cell="color-mix(in lab, red 30%, blue 30%)").encode(), 320, 100)
        ref = layout(template.format(cell="rgba(193,0,136,0.6)").encode(), 320, 100)
        self.assertEqual(runs, ref)

    def test_invalid_declarations_ignored(self):
        invalid = [
            "color-mix(, red, blue)", "color-mix(in, red, blue)", "color-mix(in lab red, blue)",
            "color-mix(in foo, red, blue)", "color-mix(in lch longer, red, blue)", "color-mix(in lab longer hue, red, blue)",
            "color-mix(in lab, )", "color-mix(in lab, color(--foo 1 0 0), blue)", "color-mix(in lab, red 10% 20%, blue)",
            "color-mix(in lab, red -1%, blue)", "color-mix(in lab, red 101%, blue)", "color-mix(in lab, red 1px, blue)",
            "color-mix(in lab, color-mix(in lab), blue)", "color-mix(in lab, unsupported-color(red, blue), blue)",
            "color-mix(in lab, color(from red --custom r g b), blue)", "color-mix(in lab, color(display-p3-unknown 1 0 0), blue)",
            "color-mix(in lab, lab(1e999 0 0), blue)", "color-mix(in lab, red, blue",
        ]
        for bad in invalid:
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))
        html = '<p style="color:#112233;color:color-mix(in lch longer, red, blue);background-color:red">A</p>'
        self.assertEqual(layout(html.encode(), 320, 100),
                         layout(b'<p style="color:#112233;background-color:red">A</p>', 320, 100))

    def test_existing_syntaxes_unchanged(self):
        self.check([
            ("color-mix(in srgb, red 30%, blue)", "#4d00b3"),
            ("color-mix(in srgb-linear, red 30%, blue)", "#9500da"),
            ("color-mix(in oklab, red 30%, blue)", "#5d4bc8"),
            ("oklab(50% none none)", "#636363"),
            ("lab(50% none none)", "#777777"),
            ("color(srgb 0 0.5 0)", "#008000"),
        ])


if __name__ == "__main__":
    unittest.main()
