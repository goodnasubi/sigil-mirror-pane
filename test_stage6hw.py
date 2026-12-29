"""段6hw　百分率どうしの除算と色相の percent hint。"""

import unittest

from kagami import css_color, layout


class PercentDivisionTests(unittest.TestCase):
    def test_number_and_percentage_results(self):
        for color, expected in (
            # 商は 2。RGB の 2% には換算しない。
            ("rgb(calc(50% / 25%) 0 0)", "#020000"),
            ("rgb(from red calc(r * (25% / 75%)) g b)", "#550000"),
            ("rgb(255 0 0 / calc(20% / 80%))", ("#ff0000", .25)),
            # 20% × 2 = 40%。赤 102、青 153。
            ("color-mix(in srgb, red calc(20% * (50% / 25%)), blue)", "#660099"),
            ("rgb(calc(60% / 2 / 10% * 20) 0 0)", "#3c0000"),
            ("rgb(calc(100 * clamp(0, min(calc(50% / 25%), max(1, 1.5)), 3)) 0 0)", "#960000"),
            ("rgb(calc(200 * sin(60deg * (25% / 50%))) 0 0)", "#640000"),
            ("rgb(calc(100 * sin(atan2(50%, 0%))) 0 0)", "#640000"),
        ):
            with self.subTest(color=color):
                self.assertEqual(css_color(color), expected)

    def test_non_finite(self):
        for expr, expected in (
            ("1% / 0%", "#ff0000"),
            ("1% / -0%", "#ff0000"),  # リテラルは正のゼロ
            ("1% / (-1 * 0%)", "#000000"),
            ("0% / 0% + 80", "#000000"),
            ("min(80, 1% / 0%)", "#500000"),
            ("1% / 0% - 1% / 0% + 80", "#000000"),
            ("(infinity * 1%) / (infinity * 1%) + 80", "#000000"),
        ):
            with self.subTest(expr=expr):
                self.assertEqual(css_color(f"rgb(calc({expr}) 0 0)"), expected)

    def test_cascade(self):
        for color, expected in (
            ("rgb(calc(127.5 * (50% / 25%)) 0 0)", "#ff0000"),
            ("color-mix(in srgb, red calc(50% / 25%), blue)", "#0000ff"),
            ("rgb(calc(1 / 25%) 0 0)", "#0000ff"),
            ("rgb(calc(50% / 25deg) 0 0)", "#0000ff"),
            ("rgb(calc(50% / 25px) 0 0)", "#0000ff"),
            ("hsl(calc(50% / 25%) 100% 50%)", "#0000ff"),
            ("hsl(calc(atan2(50%, 50%)) 100% 50%)", "#0000ff"),
        ):
            with self.subTest(color=color):
                html = f'<style>#a {{ background-color: blue; background-color: {color} }}</style><p id="a">A</p>'
                self.assertEqual(layout(html.encode(), 320, 100)[0]["background"], expected)
