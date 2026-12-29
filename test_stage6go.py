"""段6go　color-mix() の色相補間法（shorter・longer・increasing・decreasing hue）の回帰。

hsl・hwb の期待値は CSS Color 4 §12.4 の式と標準ライブラリの colorsys による独立検算と一致する。
oklch・lch は期待する色相の単色と一致することも確かめる。
"""

import unittest

from kagami import css_color, layout

METHODS = ("shorter", "longer", "increasing", "decreasing")


def mix(space, method, colors):
    return css_color(f"color-mix(in {space} {method} hue, {colors})")


def fills(runs):
    return [f for r in runs for f in r.get("fills", ())]


class HueMethodTests(unittest.TestCase):
    def check(self, space, colors, expected):
        for method, value in zip(METHODS, expected):
            with self.subTest(space=space, method=method, colors=colors):
                self.assertEqual(mix(space, method, colors), value)

    def test_difference_below_180_both_orders(self):
        for space in ("hsl", "hwb"):
            self.check(space, "red, blue", ("#ff00ff", "#00ff00", "#00ff00", "#ff00ff"))
            self.check(space, "blue, red", ("#ff00ff", "#00ff00", "#ff00ff", "#00ff00"))
        self.check("oklch", "red, blue", ("#ba00c2", "#009300", "#009300", "#ba00c2"))
        self.check("lch", "red, blue", ("#f50086", "#008240", "#008240", "#f50086"))

    def test_difference_exactly_180(self):
        # shorter・longer は差 ±180 を調整しないので、色の順で回る向きが変わらない。
        self.check("hsl", "red, #0ff", ("#80ff00", "#80ff00", "#80ff00", "#8000ff"))
        self.check("hsl", "#0ff, red", ("#80ff00", "#80ff00", "#8000ff", "#80ff00"))

    def test_difference_above_180_and_wrap_around(self):
        # 350度→10度。shorter・increasing は0度を通り、longer・decreasing は180度側を回る。
        self.check("hsl", "hsl(350 100% 50%), hsl(10 100% 50%)", ("#ff0000", "#00ffff", "#ff0000", "#00ffff"))

    def test_equal_hues(self):
        # 等しい色相は longer だけが1周する。
        self.check("hsl", "red, red", ("#ff0000", "#00ffff", "#ff0000", "#ff0000"))

    def test_shorter_equals_default(self):
        for space in ("oklch", "lch", "hsl", "hwb"):
            for colors in ("red, blue", "red 30%, #0f0", "white, blue", "rgb(255 0 0 / .25), cyan 60%, blue"):
                with self.subTest(space=space, colors=colors):
                    self.assertEqual(mix(space, "shorter", colors),
                                     css_color(f"color-mix(in {space}, {colors})"))
        self.assertEqual(css_color("COLOR-MIX(IN HSL LONGER HUE, RED, BLUE)"), "#00ff00")

    def test_conversion_noise_does_not_turn_full_circle(self):
        # hwb への変換で色相に浮動小数の誤差が出ても、等しい色相として扱う。
        for colors in ("hwb(40 10% 10%), hsl(40 80% 50%)", "hsl(40 80% 50%), hwb(40 10% 10%)"):
            self.check("hwb", colors, ("#e6a21a", "#1a5ee6", "#e6a21a", "#e6a21a"))

    def test_exactly_180_survives_conversion_noise(self):
        # 同じ色軸の正と負は色相差がちょうど180度。変換の誤差で180度超にしない。
        colors = "color(srgb none 0.241 none), color(srgb-linear none -0.322 none / none)"
        self.assertEqual(css_color(f"color-mix(in oklch, {colors})"), "#001204")
        for method in ("shorter", "longer", "increasing"):
            with self.subTest(method=method):
                self.assertEqual(mix("oklch", method, colors), "#001204")

    def test_missing_and_powerless_hue(self):
        # 欠落した色相は相手の値で埋めてから調整する（CSS Color 4 §12 の手順）。
        # そのため2色の色相が等しくなり、longer は1周、他の3方法は相手の色相のままになる。
        self.check("hsl", "hsl(none 100% 50%), #0f0", ("#00ff00", "#ff00ff", "#00ff00", "#00ff00"))
        self.check("hsl", "white, red", ("#df9f9f", "#9fdfdf", "#df9f9f", "#df9f9f"))
        # 両方欠落なら0度のまま、どの方法でも回らない。
        self.check("hsl", "hsl(none 100% 50%), hsl(none 100% 50%)", ("#ff0000",) * 4)

    def test_percentages_and_alpha(self):
        for colors, expected in [
            ("red 25%, blue", ("#8000ff", "#00ffff", "#00ffff", "#8000ff")),
            ("red 80%, blue 70%", ("#ff00ee", "#22ff00", "#22ff00", "#ff00ee")),
            ("red 30%, blue 30%", (("#ff00ff", 0.6), ("#00ff00", 0.6), ("#00ff00", 0.6), ("#ff00ff", 0.6))),
            # 色相は事前乗算しないので、アルファが違っても色相は中間のまま。
            ("rgb(255 0 0 / .25), blue",
             (("#ff00ff", 0.625), ("#00ff00", 0.625), ("#00ff00", 0.625), ("#ff00ff", 0.625))),
            ("red 0%, blue 0%", (("#ff00ff", 0.0), ("#00ff00", 0.0), ("#00ff00", 0.0), ("#ff00ff", 0.0))),
        ]:
            self.check("hsl", colors, expected)

    def test_minimal_repro_and_compositing(self):
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:color-mix(in hsl longer hue, red, blue);'
            'color:color-mix(in oklch increasing hue, rgb(255 0 0 / 0.5), rgb(0 0 255 / 0.5));'
            'border:1px solid color-mix(in hwb decreasing hue, #f00 25%, #00f 25%)">A</td><td>B</td></tr></table>'
        )
        ref = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:#00ff00;color:rgba(0,147,0,0.5);'
            'border:1px solid rgba(255,0,255,0.5)">A</td><td>B</td></tr></table>'
        )
        runs = layout(html.encode(), 320, 100)
        self.assertEqual(runs, layout(ref.encode(), 320, 100))
        self.assertEqual(fills(runs), [[0, 0, 32, 22, "#00ff00"]])
        template = (
            '<table style="background-color:yellow"><col style="background-color:blue">'
            '<tr><td style="background-color:{cell};color:{cell};opacity:.5">A</td></tr></table>'
        )
        self.assertEqual(
            layout(template.format(cell="color-mix(in hsl longer hue, red 30%, blue 30%)").encode(), 320, 100),
            layout(template.format(cell="rgba(0,255,0,0.6)").encode(), 320, 100),
        )

    def test_invalid_declarations_ignored(self):
        invalid = [f"color-mix(in {space} longer hue, red, blue)" for space in (
            "srgb", "srgb-linear", "oklab", "lab", "xyz", "xyz-d65", "xyz-d50", "display-p3",
            "display-p3-linear", "a98-rgb", "prophoto-rgb", "rec2020", "unknown")]
        invalid += [
            "color-mix(in hsl sideways hue, red, blue)", "color-mix(in hsl longer, red, blue)",
            "color-mix(in hsl hue, red, blue)", "color-mix(in hsl hue longer, red, blue)",
            "color-mix(in hsl longer hue hue, red, blue)", "color-mix(in hsl longer longer hue, red, blue)",
            "color-mix(in longer hue hsl, red, blue)", "color-mix(longer hue, red, blue)",
            "color-mix(in hsl, longer hue, red, blue)", "color-mix(in hsl longer hue, )",
            "color-mix(in hsl longer hue, color(--foo 1 0 0), blue)", "color-mix(in hsl longer hue, red 10% 20%, blue)",
            "color-mix(in hsl longer hue, red 101%, blue)", "color-mix(in hsl longer hue, red -1%, blue)",
            "color-mix(in hsl longer hue, red 1px, blue)", "color-mix(in hsl longer hue, red 1e999%, blue)",
            "color-mix(in hsl longer hue, color-mix(in hsl), blue)",
            "color-mix(in hsl longer hue, unsupported-color(red, blue), blue)",
            "color-mix(in hsl longer hue, color(from red --custom r g b), blue)",
            "color-mix(in hsl longer hue, color(from red --custom r g b), blue)",
            "color-mix(in hsl longer hue, color(display-p3-unknown 1 0 0), blue)",
            "color-mix(in hsl longer hue, hsl(1e999 100% 50%), blue)",
            "color-mix(in hsl longer hue, red, blue",
        ]
        for bad in invalid:
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))
        html = '<p style="color:#112233;color:color-mix(in srgb longer hue, red, blue);background-color:red">A</p>'
        self.assertEqual(layout(html.encode(), 320, 100),
                         layout(b'<p style="color:#112233;background-color:red">A</p>', 320, 100))

    def test_existing_syntaxes_unchanged(self):
        for value, expected in [
            ("color-mix(red, red)", "#ff0000"),
            ("color-mix(in hsl, red, blue)", "#ff00ff"),
            ("color-mix(in hwb, red, blue)", "#ff00ff"),
            ("color-mix(in oklch, red, blue)", "#ba00c2"),
            ("color-mix(in lch, red, blue)", "#f50086"),
            ("color-mix(in srgb, red 30%, blue)", "#4d00b3"),
            ("color-mix(in xyz-d65, red 30%, blue)", "#9500da"),
            ("hsl(120 100% 50%)", "#00ff00"),
            ("transparent", None),
        ]:
            with self.subTest(value=value):
                self.assertEqual(css_color(value), expected)


if __name__ == "__main__":
    unittest.main()
