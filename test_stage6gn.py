"""段6gn　CSS Color 4/5 の color-mix(in hwb, ...) 独立検算と回帰試験。"""

import unittest

from kagami import css_color, layout


def text_run(runs, text):
    return next(r for r in runs if r.get("text") == text)


def fills(runs):
    return [f for r in runs for f in r.get("fills", ())]


def borders(runs):
    return [b for r in runs for b in r.get("borders", ())]


class ColorMixHwbTests(unittest.TestCase):
    def check(self, cases):
        for value, expected in cases:
            with self.subTest(value=value):
                got = css_color(f"color-mix(in hwb, {value})")
                if isinstance(expected, tuple):
                    self.assertIsInstance(got, tuple)
                    self.assertEqual(got[0], expected[0])
                    self.assertAlmostEqual(got[1], expected[1], places=9)
                else:
                    self.assertEqual(got, expected)

    def test_weights_shorter_hue_achromatic_and_gamut(self):
        # 割合省略・片方指定・両方指定・前後指定・合計100%超正規化・合計100%未満アルファ調整・合計0%・360°跨ぎ・無彩色・ガマット外
        self.check([
            ("red, blue", "#ff00ff"),
            ("red 30%, blue", "#9900ff"),
            ("30% red, blue", "#9900ff"),
            ("red, 70% blue", "#9900ff"),
            ("red, blue 70%", "#9900ff"),
            ("90% red, blue 30%", "#ff0080"),
            ("#f00 25%, #00f 25%", ("#ff00ff", 0.5)),
            ("red 0%, blue 0%", ("#ff00ff", 0.0)),
            ("hwb(330 20% 10%), hwb(30 20% 10%)", "#e63333"),
            ("hwb(30 20% 10%), hwb(330 20% 10%)", "#e63333"),
            ("white, blue", "#8080ff"),
            ("black, blue", "#000080"),
            ("rgb(128 128 128), blue", "#4040c0"),
            ("color(srgb 0.500009 .5 .5), blue", "#4040bf"),
            ("color(srgb-linear 1 0 0), blue", "#ff00ff"),
            ("color(srgb 1.4 -.4 -.4), blue", "#ff00ff"),
            ("hwb(0 -20% -20%), blue 75%", "#8000ff"),
            ("hwb(0 -20% 0%), hwb(300 0% 0%)", "#ff0073"),
        ])
        self.assertEqual(css_color("CoLoR-MiX(IN HwB, red, blue)"), "#ff00ff")

    def test_alpha_and_missing_components(self):
        self.check([
            # H=300°, W=10%, B=30%, α=.5
            ("hwb(0 40% 0% / .25), hwb(240 0% 40% / .75)", ("#b31ab3", .5)),
            ("transparent, blue", ("#0000ff", .5)),
            ("hwb(none none 0 / none), hwb(240 20 40 / .4)", ("#3333cc", .4)),
            ("hwb(0 20 none), hwb(240 0 40)", "#991a99"),
            ("hwb(0 50% 50%), blue", "#bf40bf"),
            ("hwb(none 50% 50%), blue", "#4040bf"),
            ("hwb(120 none none), red", "#ffff00"),
            ("hsl(0 0% 50%), blue", "#4040bf"),
            ("hsl(none 100% 50%), blue", "#0000ff"),
            ("hsl(120 none none), blue", "#0000ff"),
            ("lch(100 0 30), blue", "#8080ff"),
            ("oklch(0 0 30), blue", "#000080"),
            ("lab(0 none none), blue", "#000080"),
            ("oklab(0 0 0), blue", "#000080"),
            ("rgb(none none none), blue", "#0000ff"),
        ])

    def test_minimal_repro_table_cell(self):
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:color-mix(in hwb, red 30%, blue);'
            'color:color-mix(in hwb, rgb(255 0 0 / 0.5), rgb(0 0 255 / 0.5));'
            'border:1px solid color-mix(in hwb, #f00 25%, #00f 25%)">A</td><td>B</td></tr></table>'
        )
        runs = layout(html.encode(), 320, 100)
        self.assertEqual(fills(runs), [[0, 0, 32, 22, "#9900ff"]])
        self.assertEqual(text_run(runs, "A")["color"], "#ff80ff")
        self.assertEqual([side[3] for side in borders(runs)[0][4]], ["#ff80ff"] * 4)
        self.assertEqual(text_run(runs, "B")["color"], "#000000")

    def test_opacity_and_column_background(self):
        template = (
            '<table style="background-color:yellow"><col style="background-color:blue">'
            '<tr><td style="background-color:{cell};color:{cell};opacity:.5">A</td></tr></table>'
        )
        runs = layout(template.format(cell="color-mix(in hwb, red 25%, blue 25%)").encode(), 320, 100)
        ref = layout(template.format(cell="rgb(255 0 255 / 0.5)").encode(), 320, 100)
        self.assertEqual(runs, ref)
        self.assertEqual(fills(runs)[-1][4], "#4000ff")

    def test_invalid_declarations_ignored(self):
        invalid = [
            "color-mix()",
            "color-mix(in, red, blue)",
            "color-mix(, red, blue)",
            "color-mix(hwb, red, blue)",
            "color-mix(in hwb, )",
            "color-mix(in hwb, red, )",
            "color-mix(in hwb, , blue)",
            "color-mix(in hwb, red, blue,)",
            "color-mix(in hwb, color(--foo 1 0 0), blue)",
            "color-mix(in hwb, red 30%, , blue)",
            "color-mix(in hwb shorter, red, blue)",
            "color-mix(in hwb longer, red, blue)",
            "color-mix(in hwb increasing, red, blue)",
            "color-mix(in hwb decreasing, red, blue)",
            "color-mix(in foo, red, blue)",
            "color-mix(in hwb, color(from red --custom r g b), blue)",
            "color-mix(in hwb, red 10% 20%, blue)",
            "color-mix(in hwb, 30% red 40%, blue)",
            "color-mix(in hwb, red -1%, blue)",
            "color-mix(in hwb, red 101%, blue)",
            "color-mix(in hwb, red 1px, blue)",
            "color-mix(in hwb, red 1e999%, blue)",
            "color-mix(in hwb, red NaN%, blue)",
            "color-mix(in hwb, red inf%, blue)",
            "color-mix(in hwb, color-mix(in hwb), blue)",
            "color-mix(in hwb, color-mix(), blue)",
            "color-mix(in hwb, unsupported-color(red, blue), green)",
            "color-mix(in hwb, color(from red --custom r g b), blue)",
            "color-mix(in hwb, color(from red --custom r g b), blue)",
            "color-mix(in hwb, color(from red --custom r g b), blue)",
            "color-mix(in hwb, color(display-p3-unknown 1 0 0), blue)",
            "color(display-p3-unknown 1 0 0)",
            "color-mix(in hwb, hwb(1e999 50% 50%), blue)",
            "color-mix(in hwb, hwb(0 1e999% 50%), blue)",
            "color-mix(in hwb, color(display-p3 1e200 0 0), blue)",
            "color-mix(in hwb, color(srgb 1e308 -1e308 0), blue)",
            "color-mix(in hwb, hwb(2px 0 0), blue)",
            "color-mix(in hwb, red, blue",
        ]
        for bad in invalid:
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))
        html = b'<p style="color:#112233;color:color-mix(in hwb shorter, red, blue);background-color:red">A</p>'
        self.assertEqual(
            layout(html, 320, 100),
            layout(b'<p style="color:#112233;background-color:red">A</p>', 320, 100),
        )
