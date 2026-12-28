"""段6gf　color-mix(in rec2020, …) と、既存の合成経路への接続の回帰。

期待値は kagami.py の定数を使わず、CSS Color 4 §10.8・§19 の BT.2020 伝達関数と
原色・D65 白色点から導出した有理数行列を Node.js で独立検算した値と一致する。
"""

import unittest

from kagami import css_color, layout


def text_run(runs, text):
    return next(r for r in runs if r.get("text") == text)


def fills(runs):
    return [f for r in runs for f in r.get("fills", ())]


def borders(runs):
    return [b for r in runs for b in r.get("borders", ())]


class ColorMixRec2020Tests(unittest.TestCase):
    def check(self, cases):
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(f"color-mix(in rec2020, {value})"), expected)

    def test_percentages(self):
        self.check([
            ("red, blue", "#a21393"),
            ("red 30%, blue", "#7711bf"),
            ("30% red, blue", "#7711bf"),
            ("red, 70% blue", "#7711bf"),
            ("red 30%, blue 70%", "#7711bf"),
            ("red 60%, blue 100%", "#8812af"),
            ("red 30%, blue 30%", ("#a21393", 0.6)),
            ("#f00 25%, #00f 25%", ("#a21393", 0.5)),
            ("red 0%, blue 0%", ("#a21393", 0.0)),
            ("white, black", "#8b8b8b"),
            ("red, red", "#ff0000"),
            # BT.2020 伝達関数の線形区間（|c| <= β）を通る極暗色の補間。
            ("rgb(6 6 6), black", "#030303"),
        ])
        self.assertEqual(css_color("COLOR-MIX(IN REC2020, RED 30%, BLUE)"), "#7711bf")

    def test_wide_gamut_clipping_and_roundtrip(self):
        # Rec.2020 の原色は sRGB の外なので、最終成分を 0〜1 に切り詰める。
        # color(rec2020 …) 入力は往復変換せずそのまま補間する。
        self.check([
            ("color(rec2020 1 0 0), color(rec2020 1 0 0)", "#ff0000"),
            ("color(rec2020 0 1 0) 100%, red 0%", "#00ff00"),
            ("color(rec2020 1 0 0), color(rec2020 0 0 1)", "#ac0092"),
            ("color(rec2020 0.5 0.25 0.25), color(rec2020 0.5 0.25 0.25)", "#a6434d"),
            ("color(rec2020 0.5 0.25 0.25) 100%, blue 0%", "#a6434d"),
            ("color(rec2020 0.5 0.5 0.5), color(rec2020 0.5 0.5 0.5)", "#8b8b8b"),
            ("color(rec2020 0.02 0.02 0.02), color(rec2020 0.02 0.02 0.02)", "#0e0e0e"),
            ("color(rec2020 1.2 0.5 0.5), color(rec2020 0 0.5 0.5)", "#b0888b"),
        ])

    def test_alpha_and_missing_components(self):
        self.check([
            ("rgb(255 0 0 / 0.5), rgb(0 0 255 / 0.5)", ("#a21393", 0.5)),
            ("rgb(255 0 0 / .25), blue", ("#5f0ed5", 0.625)),
            ("transparent, red", ("#ff0000", 0.5)),
            ("rgb(255 0 0 / none), rgb(0 0 255 / none)", ("#a21393", 0.0)),
            # R/G/B の欠落は相手の Rec.2020 成分を引き継ぐ。
            ("color(rec2020 none 0.5 0), rgb(255 0 0)", "#fa5400"),
            ("color(rec2020 none none none), red", "#ff0000"),
            ("color(xyz none 0 0), color(rec2020 1 0 0)", "#ff0000"),
            ("rgb(0 none 0), color(rec2020 0 1 0)", "#00ff00"),
            ("lab(none none none), blue", "#0000ff"),
        ])

    def test_minimal_repro_table_cell(self):
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:color-mix(in rec2020, red 30%, blue);'
            'color:color-mix(in rec2020, rgb(255 0 0 / 0.5), rgb(0 0 255 / 0.5));'
            'border:1px solid color-mix(in rec2020, #f00 25%, #00f 25%)">A</td><td>B</td></tr></table>'
        )
        ref = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:#7711bf;color:rgba(162,19,147,0.5);'
            'border:1px solid rgba(162,19,147,0.5)">A</td><td>B</td></tr></table>'
        )
        runs, ref_runs = layout(html.encode(), 320, 100), layout(ref.encode(), 320, 100)
        self.assertEqual(fills(runs), [[0, 0, 32, 22, "#7711bf"]])
        self.assertEqual(borders(runs), borders(ref_runs))
        self.assertEqual(text_run(runs, "A")["color"], text_run(ref_runs, "A")["color"])
        self.assertEqual(text_run(runs, "B")["color"], "#000000")

    def test_opacity_and_column_background(self):
        template = (
            '<table style="background-color:yellow"><col style="background-color:blue">'
            '<tr><td style="background-color:{cell};color:{cell};opacity:.5">A</td></tr></table>'
        )
        runs = layout(template.format(cell="color-mix(in rec2020, red 30%, blue 30%)").encode(), 320, 100)
        ref = layout(template.format(cell="rgba(162,19,147,0.6)").encode(), 320, 100)
        self.assertEqual(runs, ref)

    def test_invalid_declarations_ignored(self):
        invalid = [
            "color-mix(, red, blue)",
            "color-mix(in display-p4, red, blue)",
            "color-mix(in lch longer, red, blue)",
            "color-mix(in rec2020 longer hue, red, blue)",
            "color-mix(in rec2020, )",
            "color-mix(in rec2020, color(--foo 1 0 0), blue)",
            "color-mix(in rec2020, red 10% 20%, blue)",
            "color-mix(in rec2020, red -1%, blue)",
            "color-mix(in rec2020, red 101%, blue)",
            "color-mix(in rec2020, red 1px, blue)",
            "color-mix(in rec2020, color-mix(in rec2020), blue)",
            "color-mix(in rec2020, light-dark(red, blue), blue)",
            "color-mix(in rec2020, color(from red --custom r g b), blue)",
            "color-mix(in rec2020, color(display-p3-unknown 1 0 0), blue)",
            "color-mix(in rec2020, color(rec2020 1e999 0 0), blue)",
            "color-mix(in rec2020, hwb(0 -1e200% 0%), blue)",
            "color-mix(in rec2020, red, blue",
        ]
        for bad in invalid:
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))
        html = '<p style="color:#112233;color:color-mix(in rec2020, red, light-dark(red, blue));background-color:red">A</p>'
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
            ("color-mix(in srgb, red 30%, blue)", "#4c00b2"),
            ("color-mix(in srgb-linear, red 30%, blue)", "#9500da"),
            ("color-mix(in oklab, red 30%, blue)", "#5d4bc8"),
            ("color-mix(in lab, red 30%, blue)", "#9c00b7"),
            ("color-mix(in xyz, red 30%, blue)", "#9500da"),
            ("color-mix(in display-p3, red 30%, blue)", "#4d08bd"),
            ("color-mix(in a98-rgb, red 30%, blue)", "#4b00b4"),
            ("color-mix(in prophoto-rgb, red 30%, blue)", "#9303c6"),
            ("color(rec2020 .5 .5 .5)", "#8b8b8b"),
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
