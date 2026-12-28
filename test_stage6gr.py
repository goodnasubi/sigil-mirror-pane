"""段6gr　線形 Display P3 入力。色値は CSS Color 4 conversions.js で別計算。"""

import unittest

from kagami import _parse_color_to_srgb, css_color, layout


RED = "color(display-p3-linear 1 0 0)"


class LinearP3InputTests(unittest.TestCase):
    def test_channels(self):
        for channels, expected in [
            (".5 .5 .5", "#bcbcbc"),
            ("25% .5 75% / 40%", ("#7abde4", .4)),
            ("1 0 0", "#ff0000"),
            ("0 1 0", "#00ff00"),
            ("0 0 1 / none", ("#0000ff", 0)),
            ("none .5 0", "#00bf00"),
            ("1.2 .2 -.1", "#ff6f00"),
        ]:
            with self.subTest(channels=channels):
                self.assertEqual(css_color(f"COLOR(DISPLAY-P3-LINEAR {channels})"), expected)

    def test_coordinates_and_missing(self):
        # 同一空間では浮動小数点の往復誤差も許さない。
        self.assertEqual(_parse_color_to_srgb("color(display-p3-linear .13 none 1.2 / none)",
                                              "display-p3-linear"), (.13, None, 1.2, None))
        for i in range(3):
            channels = ["0"] * 3
            channels[i] = "none"
            color = f"color(display-p3-linear {' '.join(channels)})"
            for target in ("srgb", "display-p3", "xyz"):
                with self.subTest(i=i, target=target):
                    coords = _parse_color_to_srgb(color, target)
                    self.assertEqual([c is None for c in coords[:3]], [j == i for j in range(3)])
            expected = ["80"] * 3
            expected[i] = "ff"
            self.assertEqual(css_color(f"color-mix(in srgb, {color}, white)"), "#" + "".join(expected))

    def test_mix(self):
        half = "color(display-p3-linear 1 0 0 / .5)"
        missing = "color(display-p3-linear 1 0 0 / none)"
        inner = f"color-mix(in display-p3-linear, {RED}, blue)"
        for value, expected in [
            (inner, "#cd00ba"),
            (f"color-mix(in display-p3-linear, {half}, blue)", ("#ab00d4", .75)),
            (f"color-mix(in display-p3-linear, {missing}, rgb(0 0 255 / .4))", ("#cd00ba", .4)),
            (f"color-mix(in hsl longer hue, {half}, blue)", ("#00ff00", .75)),
            (f"color-mix({RED}, blue)", "#9951a0"),
            (f"color-mix(in display-p3-linear, {inner}, blue)", "#9600e0"),
            (f"color-mix(in display-p3-linear, {RED}, color-mix(in srgb, blue, blue))", "#cd00ba"),
            (f"color-mix(in display-p3-linear, {RED}, currentcolor)", "#cd00ba"),
        ]:
            with self.subTest(value=value):
                self.assertEqual(css_color(value, current_color="#0000ff"), expected)

    def test_equivalent_encoded_p3_in_each_space(self):
        # CSS Color 4 の gam_P3([.25, .5, .75]) と同じ色。
        linear = "color(display-p3-linear .25 .5 .75)"
        encoded = "color(display-p3 .5370987304831942 .7353569830524495 .8808250210902997)"
        for space in ("srgb", "srgb-linear", "xyz", "xyz-d65", "xyz-d50", "display-p3",
                      "display-p3-linear", "a98-rgb", "prophoto-rgb", "rec2020", "lab",
                      "oklab", "lch", "oklch", "hsl", "hwb"):
            with self.subTest(space=space):
                expected = css_color(f"color-mix(in {space}, {encoded}, blue)")
                self.assertIsNotNone(expected)
                self.assertEqual(css_color(f"color-mix(in {space}, {linear}, blue)"), expected)

    def test_table(self):
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:color(display-p3-linear .5 .5 .5);'
            'color:color(display-p3-linear 0 0 1 / .5);border:1px solid color(display-p3-linear none .5 0)">A</td>'
            f'<td style="background-color:color-mix(in display-p3-linear, {RED}, blue)">B</td></tr></table>'
        )
        ref = (html.replace("color(display-p3-linear .5 .5 .5)", "#bcbcbc")
               .replace("color(display-p3-linear 0 0 1 / .5)", "rgba(0,0,255,.5)")
               .replace("color(display-p3-linear none .5 0)", "#00bf00")
               .replace(f"color-mix(in display-p3-linear, {RED}, blue)", "#cd00ba"))
        self.assertEqual(layout(html.encode(), 320, 100), layout(ref.encode(), 320, 100))
        mix = "color-mix(in display-p3-linear, color(display-p3-linear 1 0 0 / .5), blue)"
        html = ('<table><col style="background-color:lime"><tr>'
                f'<td style="opacity:.5;background-color:{mix}">A</td></tr></table>')
        ref = html.replace(mix, "rgba(171,0,212,.75)")
        self.assertEqual(layout(html.encode(), 320, 100), layout(ref.encode(), 320, 100))

    def test_invalid(self):
        invalid = [f"color(display-p3-linear {v})" for v in
                   ("1 0", "1 0 0 0", "1px 0 0", "1e999 0 0", "1 0 0 / 1e999", "1 0 0 /")]
        invalid += [RED[:-1], RED + ")", "color(unknown 1 0 0)", "color(--p3 1 0 0)",
                    "color(from red --custom r g b)", "color(from red --custom r g b)",
                    f"unsupported-color({RED}, blue)", f"color-mix({RED}, )", f"color-mix({RED}, color(--p3 1 0 0))"]
        for value in invalid:
            with self.subTest(value=value):
                self.assertIsNone(css_color(value))
        html = '<p style="color:red;color:color(display-p3-linear 1 0);background-color:blue">A</p>'
        self.assertEqual(layout(html.encode(), 320, 100), layout(b'<p style="color:red;background-color:blue">A</p>', 320, 100))
