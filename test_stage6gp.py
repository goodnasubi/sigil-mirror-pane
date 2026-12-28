"""段6gp　入れ子の color-mix() の回帰。

内側の結果は CSS Color 5 の計算値（補間色空間の色）のまま、8ビット化や切り詰めをせずに外側へ渡す。
srgb・srgb-linear・xyz・display-p3・display-p3-linear・oklab・hsl の期待値は、
kagami を使わずに組み立てた変換と補間の独立検算と一致する。
"""

import unittest

from kagami import MAX_COLOR_MIX_DEPTH, css_color, layout


def mix(space, first, second):
    return f"color-mix(in {space}, {first}, {second})"


def nested(depth):
    return "color-mix(in srgb, " * depth + "red" + ", blue)" * depth


class NestedColorMixTests(unittest.TestCase):
    def check(self, cases):
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(value), expected)

    def test_one_side_both_sides_and_deeper(self):
        inner = mix("srgb", "red", "blue")
        self.check([
            # 内側を8ビットに丸めると #c080c0 になる。
            (mix("srgb", inner, "white"), "#bf80bf"),
            (mix("srgb", "white", inner), "#bf80bf"),
            (mix("srgb", inner, mix("srgb", "lime", "white")), "#808080"),
            (mix("srgb", mix("srgb", inner, "white"), "black"), "#604060"),
        ])
        self.assertEqual(css_color("COLOR-MIX(IN SRGB, COLOR-MIX(IN SRGB, RED, BLUE), WHITE)"), "#bf80bf")

    def test_spaces_omitted_space_and_hue_methods(self):
        self.check([
            (mix("oklab", mix("srgb", "red", "blue"), "white"), "#c38cc0"),
            (mix("lab", mix("oklch", "red", "blue"), "white"), "#e491e2"),
            (mix("oklch", mix("hsl longer hue", "red", "blue"), "rgb(0 0 255 / 0.5)"), ("#00d3fa", 0.75)),
            ("color-mix(color-mix(red 25%, blue 25%), #00f)", ("#3b3de1", 0.75)),
            (mix("hsl", mix("lab", "red", "blue") + " 30%", "lime"), "#c3f000"),
            (mix("hwb longer hue", mix("xyz", "red", "blue"), "lime 20%"), "#5000c9"),
        ])

    def test_same_two_colors_keep_the_value(self):
        # 同じ色どうしの内側は、空間や色域に関係なく元の色と同じ結果になる（切り詰め・丸めがない）。
        spaces = ("srgb", "srgb-linear", "oklab", "lab", "lch", "oklch", "hsl", "hwb", "xyz", "xyz-d50",
                  "display-p3", "display-p3-linear", "a98-rgb", "prophoto-rgb", "rec2020")
        for outer in spaces:
            for inner in spaces:
                for color in ("#3a7f21", "color(srgb 2 2 2)", "color(display-p3 0 1 0)"):
                    with self.subTest(outer=outer, inner=inner, color=color):
                        self.assertEqual(css_color(mix(outer, mix(inner, color, color), "blue")),
                                         css_color(mix(outer, color, "blue")))

    def test_huge_inner_values_are_not_saturated(self):
        # 内側の線形成分が 1e100 を超えても、描画向けの飽和をせずに外側へ渡す。
        for space in ("srgb-linear", "display-p3-linear"):
            for color in ("color(srgb 1e42 0 0)", "color(srgb 1e50 0 0)"):
                with self.subTest(space=space, color=color):
                    self.assertEqual(css_color(mix(space, mix(space, color, color), "blue")),
                                     css_color(mix(space, color, "blue")))
        self.assertEqual(css_color(mix("srgb-linear", mix("srgb-linear", "color(srgb 1e50 0 0)",
                                                          "color(srgb 1e50 0 0)"), "blue")), "#ff00bc")

    def test_percentages_and_alpha(self):
        self.check([
            (mix("srgb", mix("srgb", "red 20%", "blue 20%"), "white"), ("#dbb6db", 0.7)),
            (mix("srgb", mix("srgb", "red", "blue") + " 40%", mix("srgb", "lime", "white") + " 70%"), "#80a280"),
            (mix("srgb", mix("srgb", "red", "blue") + " 10%", "white 30%"), ("#dfbfdf", 0.4)),
            (mix("srgb", "30% " + mix("srgb", "red", "blue"), "white 10%"), ("#9f409f", 0.4)),
            (mix("srgb", mix("srgb", "rgb(255 0 0 / 0.5)", "blue"), "white"), ("#b692db", 0.875)),
        ])

    def test_missing_and_powerless_components(self):
        # 内側で欠落・powerless になった色相は、外側でも欠落として相手の値を引き継ぐ。
        for space, none_form in (("oklch", "oklch(0.5 0 none)"), ("lch", "lch(50 0 none)"),
                                 ("hsl", "hsl(none 0% 50%)"), ("hwb", "hwb(none 50% 50%)")):
            with self.subTest(space=space):
                self.assertEqual(css_color(mix(space, mix(space, "white", "black"), "red")),
                                 css_color(mix(space, none_form, "red")))
        self.check([
            (mix("oklch", mix("oklch", "oklch(none 0.1 40)", "oklch(none 0.2 80)"), "red"), "#e65000"),
            # 両方欠落のアルファは欠落のまま渡り、相手のアルファを引き継ぐ。
            (mix("srgb", mix("srgb", "rgb(255 0 0 / none)", "rgb(0 0 255 / none)"), "rgb(0 255 0 / .5)"),
             ("#408040", 0.5)),
        ])

    def test_minimal_repro_and_compositing(self):
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:color-mix(in srgb, color-mix(in srgb, red, blue), white);'
            'color:color-mix(in oklch, color-mix(in hsl longer hue, red, blue), rgb(0 0 255 / 0.5));'
            'border:1px solid color-mix(color-mix(red 25%, blue 25%), #00f)">A</td><td>B</td></tr></table>'
        )
        ref = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:#bf80bf;color:rgba(0,211,250,0.75);'
            'border:1px solid rgba(59,61,225,0.75)">A</td><td>B</td></tr></table>'
        )
        self.assertEqual(layout(html.encode(), 320, 100), layout(ref.encode(), 320, 100))
        template = (
            '<table style="background-color:yellow"><col style="background-color:blue">'
            '<tr><td style="background-color:{cell};color:{cell};opacity:.5">A</td></tr></table>'
        )
        cell = mix("srgb", mix("srgb", "red", "blue") + " 10%", "white 30%")
        self.assertEqual(layout(template.format(cell=cell).encode(), 320, 100),
                         layout(template.format(cell="rgba(223,191,223,0.4)").encode(), 320, 100))

    def test_depth_limit(self):
        self.assertEqual(MAX_COLOR_MIX_DEPTH, 8)
        self.assertEqual(css_color(nested(MAX_COLOR_MIX_DEPTH)), "#0100fe")
        for depth in (MAX_COLOR_MIX_DEPTH + 1, 100, 4000):
            with self.subTest(depth=depth):
                self.assertIsNone(css_color(nested(depth)))
        html = f'<p style="color:#112233;color:{nested(9)};background-color:red">A</p>'
        self.assertEqual(layout(html.encode(), 320, 100),
                         layout(b'<p style="color:#112233;background-color:red">A</p>', 320, 100))

    def test_invalid_declarations_ignored(self):
        for inner in (
            "color-mix(in srgb, )", "color-mix(in srgb, color(--foo 1 0 0), blue)", "color-mix()", "color-mix",
            "color-mix(in unknown, red, blue)", "color-mix(in srgb longer hue, red, blue)",
            "color-mix(in hsl sideways hue, red, blue)", "color-mix(in srgb, red 10% 20%, blue)",
            "color-mix(in srgb, red 101%, blue)", "color-mix(in srgb, red 1px, blue)",
            "color-mix(in srgb, color(from red --custom r g b), blue)", "color-mix(in srgb, unsupported-color(red, blue), blue)",
            "color-mix(in srgb, color(from red --custom r g b), blue)",
            "color-mix(in srgb, color(display-p3-unknown 1 0 0), blue)",
            "color-mix(in srgb, color(srgb 1e999 0 0), blue)", "color-mix(in srgb, red, blue",
            "color-mix(in srgb, red, blue))", "unsupported-color(red, blue)", "color(from red --custom r g b)",
        ):
            value = mix("srgb", "red", inner)
            with self.subTest(value=value):
                self.assertIsNone(css_color(value))
        self.assertIsNone(css_color(mix("srgb", mix("srgb", "red", "blue"), "blue, ")))
        # 内側の値が極端で変換できない場合も、例外にせず無効にする。
        self.assertIsNone(css_color(mix("hsl", "red", mix("lab", "color(srgb 1e200 0 0)", "blue"))))

    def test_existing_syntaxes_unchanged(self):
        self.check([
            ("color-mix(in srgb, red, blue)", "#800080"),
            ("color-mix(red, red)", "#ff0000"),
            ("color-mix(in hsl longer hue, red, blue)", "#00ff00"),
            ("color-mix(in oklab, red 30%, blue)", "#5d4bc8"),
            ("color(srgb 0.5 0 0.5)", "#800080"),
            ("oklab(2 0 0)", "#ffffff"),
            ("transparent", None),
        ])


if __name__ == "__main__":
    unittest.main()
