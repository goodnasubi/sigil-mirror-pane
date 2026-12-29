"""段6hz　CSS Values 4 §10.7.1 の数値定数を色の計算で使う。"""

import unittest

from kagami import MAX_CALC_DEPTH, MAX_CALC_TOKENS, css_color, layout


class ColorConstantsTest(unittest.TestCase):
    def test_backgrounds(self):
        html = b"""<style>
        #a { background-color: rgb(calc(pi * 40) 0 0) }
        #b { background-color: rgb(calc(e * 40) 0 0) }
        </style><p id="a">A</p><p id="b">B</p>"""
        # 40π ≈ 125.664、40e ≈ 108.731
        self.assertEqual([box["background"] for box in layout(html, 320, 100)],
                         ["#7e0000", "#6d0000"])

    def test_types_and_functions(self):
        for value, expected in (
            ("rgb(calc(Pi) calc(E) calc(1e2))", "#030364"),
            ("rgb(calc(PI * 10%) 0 0)", "#500000"),  # 25.5π ≈ 80.11
            ("hsl(calc(pi * 1rad) 100% 50%)", "#00ffff"),  # 180°
            ("rgb(from red calc(r / e) g b)", "#5e0000"),  # 255/e ≈ 93.81
            ("rgb(calc(255 * sin(calc(pi / 2))) 0 0)", "#ff0000"),
            ("rgb(clamp(0, max(e, min(pi, 4)), 5) abs(e - pi) sign(pi - e))", "#030001"),
            # 赤 25.5e ≈ 69.32、青 255 − 69.32 ≈ 185.68
            ("color-mix(in srgb, red calc(e * 10%), blue)", "#4500ba"),
        ):
            with self.subTest(value=value):
                self.assertEqual(css_color(value), expected)
        color, alpha = css_color("rgb(255 0 0 / calc(e / 4))")
        self.assertEqual(color, "#ff0000")
        self.assertAlmostEqual(alpha, 0.6795704571147613, places=14)

    def test_invalid_contexts(self):
        for expr in ("pie", "pi2", "e-x", "e_1", "--pi", "--e", "pi()", "2pi",
                     "pi%", "pi + 1deg"):
            with self.subTest(expr=expr):
                self.assertIsNone(css_color(f"rgb(calc({expr}) 0 0)"))
        self.assertIsNone(css_color("rgb(pi 0 0)"))
        self.assertIsNone(css_color("color-mix(in srgb, red calc(pi), blue)"))

    def test_limits(self):
        nested = "calc(" * MAX_CALC_DEPTH + "pi" + ")" * MAX_CALC_DEPTH
        self.assertEqual(css_color(f"rgb(calc({nested}) 0 0)"), "#030000")
        self.assertIsNone(css_color(f"rgb(calc(calc({nested})) 0 0)"))
        # 32 個の e と 31 個の + で 63 トークン。32e ≈ 86.99。
        total = " + ".join(["e"] * (MAX_CALC_TOKENS // 2))
        self.assertEqual(css_color(f"rgb(calc({total}) 0 0)"), "#570000")
        self.assertIsNone(css_color(f"rgb(calc({total} + e) 0 0)"))


if __name__ == "__main__":
    unittest.main()
