"""段6hh　絶対 oklch() の calc()。独立検算には段6hgの LMS→線形 sRGB 直接行列を使う。"""

import math
import unittest

from kagami import _parse_color_to_srgb, css_color, layout
from test_stage6hg import expected as expected_oklab


def expected(light, chroma, hue, alpha=1.0):
    angle = math.radians(hue)
    return expected_oklab(light, chroma * math.cos(angle), chroma * math.sin(angle), alpha)


class AbsoluteOklchCalcTests(unittest.TestCase):
    def test_stage6hk_calc(self):
        # 段6hk: 旧無効例を、百分率換算・最外層の処理を手計算した式と比較。
        for expr, reference in (
            ("oklch(calc(.5 + 10%) 0 0)", "oklch(.6 0 0)"),
            ("oklch(50 calc(10 + 10%) 0)", "oklch(50 10.04 0)"),
            ("oklch(calc(1e999) 0 0)", "oklch(1 0 0)"),
            ("oklch(calc(1 / 0) 0 0)", "oklch(1 0 0)"),
            ("oklch(calc(NaN) 0 0)", "oklch(0 0 0)"),
            ("oklch(calc(1e308 * 10) 0 0)", "oklch(1 0 0)"),
        ):
            with self.subTest(expr=expr):
                expected = css_color(reference, "#ff0000")
                self.assertIsNotNone(expected)
                self.assertEqual(css_color(expr, "#ff0000"), expected)

    def test_channels(self):
        base = expected(.5, .1, 180)
        for body, want in [
            ("calc(100% / 2) calc(.05 + .05) calc(90deg + 90deg)", base),
            ("CALC(calc(1) / 2) calc(100% / 4) calc(-.5turn)", base),
            ("50% .1 calc(540)", base),
            (".5 calc(25%) calc(100grad + .5turn)", expected(.5, .1, 270)),
            (".5 .1 calc(3.141592653589793rad)", base),
            ("calc(50%) .1 none", expected(.5, .1, 0)),
            ("none calc(.1) 0", expected(0, .1, 0)),
            ("calc(.5) none 180 / none", ("#636363", 0)),
            (".5 calc(-1) 90", "#636363"),
            (".5 calc(200%) 40", expected(.5, .8, 40)),
            ("calc(-1) 0 0", "#000000"),
            ("calc(150%) 0 0", "#ffffff"),
            ("50% .1 calc(180) / calc(1 / 2)", (base, .5)),
            (".5 .1 180/calc(20% * 2)", (base, .4)),
            (".5 .1 180 / calc(2)", base),
            (".5 .1 180 / calc(-10%)", (base, 0)),
        ]:
            with self.subTest(body=body):
                self.assertEqual(css_color(f"OKLCH({body})"), want)

    def test_mix_and_origin(self):
        for body, want in [
            ("calc(2) calc(200%) calc(-90) / calc(2)", (1, .8, 270, 1)),
            ("calc(-1) calc(-.1) none / none", (0, 0, None, None)),
            ("none none calc(540)", (None, None, 180, 1)),
            (".5 calc(0) calc(90)", (.5, 0, 90, 1)),
        ]:
            self.assertEqual(_parse_color_to_srgb(f"oklch({body})", target="oklch"), want)
        self.assertIsNone(_parse_color_to_srgb("oklch(.5 calc(.000004) 90)", target="lch")[2])
        base = expected(.5, .1, 180)
        for value in (
            "oklch(from oklch(calc(2) calc(.8) calc(540)) calc(l / 2) calc(c / 8) h)",
            "oklch(from oklch(.5 calc(-1) 180) l calc(c + .1) h)",
            "color-mix(in oklch, oklch(calc(2) calc(.2) none), oklch(0 0 180))",
            "color-mix(in oklch, oklch(.5 calc(.8) 180) 12.5%, oklch(.5 0 180))",
            "color-mix(in oklch, oklch(.5 calc(-1) 180), oklch(.5 .2 180))",
        ):
            with self.subTest(value=value):
                self.assertEqual(css_color(value), base)
        for wrap in ("color-mix(in oklab, {}, red, blue)",
                     "color-mix(in srgb, color-mix(in oklch, {}, white), {})",
                     "rgb(from {} r g b)"):
            calc, plain = "oklch(calc(.5) .1 180)", "oklch(.5 .1 180)"
            self.assertEqual(css_color(wrap.format(calc, calc)), css_color(wrap.format(plain, plain)))

    def test_compositing(self):
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:oklch(calc(100% / 2) calc(0.05 + 0.05) calc(90deg + 90deg))">A</td>'
            '<td style="background-color:oklch(50% 0.1 calc(180) / calc(1 / 2))">B</td>'
            '<td style="color:oklch(calc(0.5) 0 0 / calc(100%));'
            'border:1px solid oklch(calc(75%) calc(0%) calc(0deg))">C</td></tr></table>'
        )
        rows = layout(html.encode(), 320, 100)
        self.assertEqual([fill[-1] for fill in rows[0]["fills"]], ["#007565", "#80bab2"])
        cell = next(row for row in rows if row["text"] == "C")
        self.assertEqual(cell["color"], "#636363")
        self.assertEqual([edge[-1] for edge in cell["borders"][0][-1]], ["#aeaeae"] * 4)
        html = (
            '<table style="background-color:yellow"><col style="background-color:oklch(calc(.5) .1 180)">'
            '<tr><td style="background-color:oklch(1 0 0 / calc(40%));opacity:.5">A</td></tr></table>'
        )
        # 白を列背景 #007565 に 0.4 × 0.5 で合成。
        self.assertEqual(layout(html.encode(), 320, 100)[0]["fills"][-1][-1], "#339184")

    def test_limits(self):
        for count in (9, 10):
            value = "oklch(" + "calc(" * count + "1" + ")" * count + " 0 0)"
            self.assertEqual(css_color(value), "#ffffff" if count == 9 else None)
        for count in (31, 32):
            value = "oklch(calc(" + "1 + " * count + "1) 0 0)"
            self.assertEqual(css_color(value), "#ffffff" if count == 31 else None)
        value = "oklch(calc(.5) .1 180)"
        for _ in range(8):
            value = f"color-mix(in oklch, {value}, oklch(.5 .1 180))"
        self.assertEqual(css_color(value), "#007565")
        self.assertIsNone(css_color(f"color-mix(in srgb, {value}, red)"))

    def test_invalid_declarations_ignored(self):
        for bad in (
            "oklch(l c h)", "oklch(calc(l) 0 0)", "oklch(50 calc(c) 0)", "oklch(50 0 calc(h))", "oklch(50 0 0 / calc(alpha))",
            "oklcha(50 40 180)", "oklch(50, 40, 180)", "oklch(calc(50), 40, 180)", "oklch(calc(50) 40)",
            "oklch(calc(50) 40 180 1)", "oklch(calc(50) 40 180 / calc(1) calc(1))", "oklch(calc(50) 40 180 / 1 / 1)",
            "oklch(calc(1deg) 0 0)", "oklch(50 calc(1deg) 0)",
            "oklch(50 0 calc(50%))", "oklch(50 0 calc(90 + 90deg))", "oklch(50 0 50%)", "oklch(calc(1px) 0 0)",
            "oklch(calc(1 0 0)", "oklch(calc(1)) 0 0)", "oklch(calc() 0 0)", "oklch(progress(1, 0, 1) 0 0)",
            "color(display-p3 calc(r) 0 0)", "color(srgb calc(r) 0 0)",
            "unsupported-color(oklch(calc(50) 0 0), red)", "color(--custom calc(1) 0 0)",
        ):
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))
        html = '<p style="background-color:red;background-color:oklch(calc(1px) 0 0)">A</p>'
        self.assertEqual(layout(html.encode(), 320, 100),
                         layout(b'<p style="background-color:red">A</p>', 320, 100))

    def test_existing_syntaxes_unchanged(self):
        for value, want in [
            ("red", "#ff0000"),
            ("#123456", "#123456"),
            ("rgb(calc(255) 0 0)", "#ff0000"),
            ("hsl(calc(120) 100% 50%)", "#00ff00"),
            ("hwb(calc(240) 0% 0%)", "#0000ff"),
            ("lab(calc(50) 0 0)", css_color("lab(50 0 0)")),
            ("lch(calc(50) 40 180)", css_color("lch(50 40 180)")),
            ("oklab(calc(50%) 0.2 -0.1)", expected_oklab(0.5, 0.2, -0.1)),
            ("oklab(150% 0.2 -0.1)", expected_oklab(1.0, 0.2, -0.1)),
            ("oklch(50% 0.1 180)", css_color("oklch(0.5 0.1 180)")),
            ("color(srgb 1 0 0)", "#ff0000"),
            ("oklab(50% none none)", "#636363"),
            ("color-mix(in oklab, red, blue)", css_color("color-mix(red, blue)")),
            ("oklab(from red calc(l) a b)", "#ff0000"),
            ("transparent", None),
            ("currentcolor", None),
        ]:
            with self.subTest(value=value):
                self.assertEqual(css_color(value), want)

    def test_relative_and_currentcolor(self):
        for name, channels in (("rgb", "r g b"), ("hsl", "h s l"), ("hwb", "h w b"),
                               ("lab", "l a b"), ("lch", "l c h"), ("oklab", "l a b"),
                               ("oklch", "l c h"), ("color", "srgb r g b")):
            self.assertEqual(css_color(f"{name}(from red {channels})"), "#ff0000")
            if name != "color":
                self.assertEqual(css_color(f"{name}(none none none)"), "#ff0000" if name == "hwb" else "#000000")
        mix = "color-mix(in srgb, currentcolor, oklch(calc(1) 0 0))"
        self.assertEqual(css_color(mix, current_color="#000000"), "#808080")

    def test_existing_spaces(self):
        spaces = ("srgb", "srgb-linear", "display-p3", "display-p3-linear", "a98-rgb",
                  "prophoto-rgb", "rec2020", "xyz", "xyz-d50", "xyz-d65")
        for space in spaces:
            self.assertEqual(css_color(f"color({space} none 0 0)"), "#000000")
        for space in spaces + ("oklab", "lab", "oklch", "lch", "hsl", "hwb"):
            with self.subTest(space=space):
                self.assertEqual(css_color(f"color-mix(in {space}, red, red)"), "#ff0000")
        for method, hue in (("shorter", 60), ("longer", 240), ("increasing", 60), ("decreasing", 240)):
            value = f"color-mix(in oklch {method} hue, oklch(calc(.5) .1 0), oklch(.5 .1 120))"
            self.assertEqual(css_color(value), expected(.5, .1, hue))


if __name__ == "__main__":
    unittest.main()
