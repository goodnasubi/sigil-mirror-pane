"""段6ic　色の指数関数。期待値は整数の平方和・対数の恒等式から手計算。"""

import unittest

from kagami import MAX_CALC_DEPTH, MAX_CALC_TOKENS, css_color


class Stage6icTests(unittest.TestCase):
    def test_channels_and_nesting(self):
        for value, expected in (
            ("rgb(calc(hypot(96, 128)) 0 0)", "#a00000"),
            ("rgb(calc(exp(0) * 128) 0 0)", "#800000"),
            ("rgb(calc(log(1) + 128) 0 0)", "#800000"),
            ("rgb(hypot(-3) hypot(2, 3, 6) log(256, 2))", "#030708"),
            ("rgb(log(e) log(0.25, 0.5) exp(1))", "#010203"),
            ("rgb(from red hypot(r, g) log(e) b / exp(0) )", "#ff0100"),
            ("rgb(clamp(0, hypot(abs(-3), sqrt(pow(4, 2))), 9) "
             "min(2, exp(sin(pi))) max(0, log(e) * sign(2)))", "#050101"),
            ("hsl(hypot(72deg, 96deg) 100% 50%)", "#00ff00"),
            ("hsl(hypot(0.5turn, 0grad) 100% 50%)", "#00ffff"),
            # 60% × 255 = 153、153:204:255 = 3:4:5
            ("rgb(hypot(60%, 204) 0 0 / hypot(30%, 40%))", ("#ff0000", 0.5)),
            ("rgb(0 0 0 / calc(log(4, 2) / 4))", ("#000000", 0.5)),
            ("color-mix(in srgb, red hypot(30%, 40%), blue)", "#800080"),
            ("color-mix(in srgb, red calc(25% * log(4, 2) * exp(0)), blue)", "#800080"),
        ):
            with self.subTest(value=value):
                self.assertEqual(css_color(value), expected)

    def test_special_values(self):
        for expr, expected in (
            ("hypot(infinity, NaN)", "#000000"),
            ("hypot(-infinity, 2)", "#ff0000"),
            ("1 / hypot(-0)", "#ff0000"),
            ("exp(1000)", "#ff0000"),
            ("exp(-infinity) + 1", "#010000"),
            ("exp(log(0)) + 1", "#010000"),
            ("-1 * log(-0, 0.5)", "#ff0000"),
            ("1 / log(1, 0.5)", "#ff0000"),
            ("log(infinity, 0.5)", "#ff0000"),
            ("-1 / log(2, 0)", "#ff0000"),
            ("log(-1) + 20", "#000000"),
            ("log(2, 1) + 20", "#000000"),
            ("log(2, -1) + 20", "#000000"),
            ("exp(NaN) + 20", "#000000"),
        ):
            with self.subTest(expr=expr):
                self.assertEqual(css_color(f"rgb(calc({expr}) 0 0)"), expected)

    def test_invalid(self):
        for expr in (
            "hypot()", "hypot(3,)", "hypot(1deg, 2)", "hypot(1deg, 2%)",
            "log()", "log(1,)", "log(1, 2, 3)", "log(50%)", "log(2, 1deg)",
            "exp()", "exp(1, 2)", "exp(10%)", "exp(0deg)",
        ):
            with self.subTest(expr=expr):
                self.assertIsNone(css_color(f"rgb({expr} 0 0)"))
        for weight in ("hypot(30%, 40)", "hypot(3, 4)", "log(e)", "exp(0)"):
            self.assertIsNone(css_color(f"color-mix(in srgb, red {weight}, blue)"))

    def test_limits(self):
        nested = "hypot(" * MAX_CALC_DEPTH + "1" + ")" * MAX_CALC_DEPTH
        self.assertEqual(css_color(f"rgb(calc({nested}) 0 0)"), "#010000")
        self.assertIsNone(css_color(f"rgb(calc(exp({nested})) 0 0)"))
        args = ", ".join(["0"] * (MAX_CALC_TOKENS // 2))
        self.assertEqual(css_color(f"rgb(hypot({args}) 0 0)"), "#000000")
        self.assertIsNone(css_color(f"rgb(hypot({args}, 1) 0 0)"))
