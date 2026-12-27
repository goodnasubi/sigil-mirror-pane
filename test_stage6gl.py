"""段6gl　Color.js 0.7.1 の LCH → sRGB 生座標を成分ごとにクリップして検算。"""

import unittest

from kagami import css_color, layout


def text_run(runs, text):
    return next(r for r in runs if r.get("text") == text)


def fills(runs):
    return [f for r in runs for f in r.get("fills", ())]


def borders(runs):
    return [b for r in runs for b in r.get("borders", ())]


class ColorMixLchTests(unittest.TestCase):
    def check(self, cases):
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(f"color-mix(in lch, {value})"), expected)

    def test_weights_and_shorter_hue(self):
        # 赤青の中点は LCH(41.92942 119.01931 351.11096)、緑は -0.39552。
        self.check([
            ("red, blue", "#f50086"),
            ("red 30%, blue", "#cb00bb"),
            ("red, 70% blue", "#cb00bb"),
            ("90% red, blue 30%", "#ff0048"),
            ("#f00 25%, #00f 25%", ("#f50086", .5)),
            ("red 0%, blue 0%", ("#f50086", 0)),
            ("lch(60 40 350), lch(60 40 10)", "#d07392"),
            ("lch(60 40 10), lch(60 40 350)", "#d07392"),
            ("lch(60 150 350), lch(60 150 10)", "#ff009a"),
            ("white, blue", "#af89ff"),
            ("transparent, red", ("#ff0000", .5)),
            ("color(srgb 1 0 0), rgb(0 0 255)", "#f50086"),
        ])
        self.assertEqual(css_color("CoLoR-MiX(In LcH, 30% red, blue)"), "#cb00bb")

    def test_alpha_and_missing(self):
        # α=.5、L=70、C=50。H は α によらず 330° と 30° の中点。
        self.check([
            ("lch(40 20 330 / .25), lch(80 60 30 / .75)", ("#fc84ad", .5)),
            ("lch(none 40 none / none), lch(60 none 60 / .5)", ("#be8254", .5)),
            ("lab(60 none none), lch(60 40 60)", "#be8254"),
            ("lab(60 0.0015 0), lch(60 40 60)", "#aa8a73"),
            ("lch(60 0 0), lch(60 80 60)", "#cf776f"),
            ("oklab(none 0 0), lch(60 40 60)", "#aa8a73"),
            ("oklch(none 0 none), lch(60 40 60)", "#aa8a73"),
            ("hsl(none 0% none), lch(60 40 60)", "#aa8a73"),
            ("oklab(none none none), lch(60 40 60)", "#be8254"),
            ("oklch(none none none), lch(60 40 60)", "#be8254"),
            ("hsl(none none none), lch(60 40 60)", "#be8254"),
            ("hwb(none none none), lch(60 40 60)", "#be8254"),
            ("color(display-p3 none none none), lch(60 40 60)", "#be8254"),
        ])

    def test_minimal_repro_table_cell(self):
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:color-mix(in lch, red 30%, blue);'
            'color:color-mix(in lch, rgb(255 0 0 / 0.5), rgb(0 0 255 / 0.5));'
            'border:1px solid color-mix(in lch, #f00 25%, #00f 25%)">A</td><td>B</td></tr></table>'
        )
        runs = layout(html.encode(), 320, 100)
        self.assertEqual(fills(runs), [[0, 0, 32, 22, "#cb00bb"]])
        self.assertEqual(text_run(runs, "A")["color"], "#fa80c2")
        self.assertEqual([side[3] for side in borders(runs)[0][4]], ["#fa80c2"] * 4)
        self.assertEqual(text_run(runs, "B")["color"], "#000000")

    def test_opacity_and_column_background(self):
        template = (
            '<table style="background-color:yellow"><col style="background-color:blue">'
            '<tr><td style="background-color:{cell};color:{cell};opacity:.5">A</td></tr></table>'
        )
        runs = layout(template.format(cell="color-mix(in lch, red 25%, blue 25%)").encode(), 320, 100)
        ref = layout(template.format(cell="rgb(245 0 134 / 0.5)").encode(), 320, 100)
        self.assertEqual(runs, ref)
        self.assertEqual(fills(runs)[-1][4], "#3d00e1")

    def test_invalid_declarations_ignored(self):
        invalid = [
            "color-mix()",
            "color-mix(in, red, blue)",
            "color-mix(, red, blue)",
            "color-mix(lch, red, blue)",
            "color-mix(in lch, red)",
            "color-mix(in lch, red, )",
            "color-mix(in lch, , blue)",
            "color-mix(in lch, red, blue,)",
            "color-mix(in lch, red, green, blue)",
            "color-mix(in lch, red 30%, blue, green)",
            "color-mix(in lch shorter, red, blue)",
            "color-mix(in lch longer, red, blue)",
            "color-mix(in lch increasing, red, blue)",
            "color-mix(in lch decreasing, red, blue)",
            "color-mix(in foo, red, blue)",
            "color-mix(in hsl shorter, red, blue)",
            "color-mix(in hwb shorter, red, blue)",
            "color-mix(in lch, red 10% 20%, blue)",
            "color-mix(in lch, 30% red 40%, blue)",
            "color-mix(in lch, red -1%, blue)",
            "color-mix(in lch, red 101%, blue)",
            "color-mix(in lch, red 1px, blue)",
            "color-mix(in lch, red 1e999%, blue)",
            "color-mix(in lch, red NaN%, blue)",
            "color-mix(in lch, red inf%, blue)",
            "color-mix(in lch, color-mix(in lch, red, yellow, red), blue)",
            "color-mix(in lch, color-mix(red, yellow, red), blue)",
            "color-mix(in lch, light-dark(red, blue), green)",
            "color-mix(in lch, rgb(from red r g b), blue)",
            "color-mix(in lch, lch(from red l c h), blue)",
            "color-mix(in lch, color(display-p3-unknown 1 0 0), blue)",
            "color-mix(in lch, color(display-p3-unknown 1 0 0), blue)",
            "color(display-p3-unknown 1 0 0)",
            "color-mix(in lch, lch(1e999 0 0), blue)",
            "color-mix(in lch, lch(0.5 1e999 0), blue)",
            "color-mix(in lch, color(display-p3 1e200 0 0), blue)",
            "color-mix(in lch, hwb(0 -1e200% 0%), blue)",
            "color-mix(in lch, red, blue",
        ]
        for bad in invalid:
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))
        html = b'<p style="color:#112233;color:color-mix(in lch shorter, red, blue);background-color:red">A</p>'
        self.assertEqual(
            layout(html, 320, 100),
            layout(b'<p style="color:#112233;background-color:red">A</p>', 320, 100),
        )
