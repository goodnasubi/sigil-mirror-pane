"""段6id　色成分・アルファ・color-mix() 割合への round()・mod()・rem() の接続の回帰。

期待値は CSS Values 4 §10.3・§10.3.1・§10.8・§10.9・§10.9.1 から手計算する。
"""

import unittest

from kagami import MAX_CALC_DEPTH, MAX_CALC_TOKENS, css_color, layout


def red(byte):
    return f"#{byte:02x}0000"


class ColorRoundModRemTests(unittest.TestCase):
    def reds(self, cases):
        for expr, byte in cases:
            with self.subTest(expr=expr):
                self.assertEqual(css_color(f"rgb({expr} 0 0)"), red(byte))

    def invalid(self, values):
        for value in values:
            with self.subTest(value=value):
                self.assertIsNone(css_color(value))

    def test_minimal_repro(self):
        html = (b"<style>#a{background-color:rgb(calc(round(127.6, 1)) 0 0)}"
                b"#b{background-color:rgb(calc(mod(-128, 256)) 0 0)}"
                b"#c{background-color:rgb(calc(rem(200, 72)) 0 0)}</style>"
                b"<p id=a>A</p><p id=b>B</p><p id=c>C</p>")
        rows = {r["text"].strip(): r.get("background") for r in layout(html, 320, 100)}
        self.assertEqual((rows["A"], rows["B"], rows["C"]), ("#800000", "#800000", "#380000"))

    def test_round_strategies(self):
        self.reds([
            ("round(127.6, 1)", 128), ("round(127.6)", 128), ("round(100.5)", 101),
            ("round(nearest, 125, 10)", 130), ("round(125, -10)", 130),
            ("round(up, 101, 10)", 110), ("round(DOWN, 109, 10)", 100), ("round(to-zero, 109, 10)", 100),
            # 負の値: nearest の中間は +∞ 側、up・down・to-zero の向き。
            ("calc(200 + round(-25, 10))", 180), ("calc(200 + round(up, -25, 10))", 180),
            ("calc(200 + round(down, -25, 10))", 170), ("calc(200 + round(to-zero, -29, 10))", 180),
            # 整数倍はそのまま。10進小数の二進誤差も整数倍・中間として扱う。
            ("calc(round(up, 100, 10))", 100),
            ("calc(round(down, 0.3, 0.1) * 100)", 30), ("calc(round(up, 0.3, 0.1) * 100)", 30),
            ("calc(round(0.25, 0.1) * 100)", 30),
        ])

    def test_mod_rem_signs(self):
        self.reds([
            ("mod(18, 5)", 3), ("rem(18, 5)", 3),
            ("calc(100 + mod(-18, 5))", 102), ("calc(100 + rem(-18, 5))", 97),
            ("calc(100 + mod(18, -5))", 98), ("calc(100 + rem(18, -5))", 103),
            ("calc(100 + mod(-18, -5))", 97), ("calc(100 + rem(-18, -5))", 97),
            ("mod(-128, 256)", 128), ("rem(200, 72)", 56), ("calc(mod(1, 0.1) * 100 + 7)", 7),
        ])

    def test_signed_zero_and_non_finite(self):
        # 1 / ±0 は ±∞ になり、色成分の上限 255 か下限 0 に解決される。
        self.reds([
            ("calc(1 / mod(10, 5))", 255), ("calc(1 / mod(10, -5))", 0),
            ("calc(1 / rem(10, -5))", 255), ("calc(1 / rem(-10, 5))", 0),
            ("calc(1 / round(down, 5, 10))", 255), ("calc(1 / round(up, -5, 10))", 0),
            # 除数 0・無限大の被除数は NaN（最外層で 0）。
            ("calc(100 + mod(1, 0))", 0), ("calc(100 + rem(1, 0))", 0), ("calc(100 + round(1, 0))", 0),
            ("calc(100 + mod(infinity, 1))", 0), ("calc(100 + rem(-infinity, 1))", 0),
            ("calc(100 + round(infinity, infinity))", 0), ("calc(100 + round(nan, 1))", 0),
            ("round(infinity, 1)", 255),
            # 有限の値と無限大の間隔。
            ("calc(100 + round(5, infinity))", 100), ("calc(100 + round(to-zero, -5, infinity))", 100),
            ("round(up, 5, infinity)", 255), ("calc(100 + round(down, -5, infinity))", 0),
            ("calc(100 + round(up, -5, infinity))", 100), ("calc(100 + round(down, 5, infinity))", 100),
            ("calc(1 / round(up, -5, infinity))", 0), ("calc(1 / round(down, 5, infinity))", 255),
            # 無限大の除数: rem() は A、mod() は符号が逆なら NaN。
            ("rem(5, infinity)", 5), ("mod(5, infinity)", 5), ("calc(100 + rem(-5, infinity))", 95),
            ("calc(100 + mod(5, -infinity))", 0), ("calc(100 + mod(-5, infinity))", 0),
        ])

    def test_types_and_nesting(self):
        self.reds([
            ("round(50%, 25%)", 128), ("mod(150%, 100%)", 128), ("calc(round(33%, 25%) * 2)", 128),
            ("round(50% + 1, 1)", 129), ("calc(round(2.4) * 50)", 100),
            ("calc(min(mod(300, 256), 100))", 44), ("max(rem(7, 4), round(2.6))", 3),
            ("clamp(0, round(300, 7), mod(511, 256))", 255),
            ("round(pow(2, 7), sqrt(4))", 128), ("round(hypot(3, 4) * e, pi)", 13),
            ("mod(abs(-10) * sign(2), 4)", 2), ("round(mod(round(127.6), 100), 5)", 30),
        ])
        # 角度: mod(480deg, 360deg) = 120deg（緑）、round(100deg, 60deg) = 120deg。
        for value in ("hsl(mod(480deg, 360deg) 100% 50%)", "hsl(round(100deg, 60deg) 100% 50%)",
                      "hsl(rem(0.5turn + 2turn, 1turn) 100% 50%)"):
            with self.subTest(value=value):
                want = "#00ffff" if "turn" in value else "#00ff00"
                self.assertEqual(css_color(value), want)
        self.assertEqual(css_color("hsl(round(100) 100% 50%)"), "#55ff00")

    def test_alpha_and_mix_positions(self):
        self.assertEqual(css_color("rgb(255 0 0 / round(0.26, 0.25))"), ("#ff0000", 0.25))
        self.assertEqual(css_color("rgb(255 0 0 / mod(1.5, 1))"), ("#ff0000", 0.5))
        self.assertEqual(css_color("color-mix(in srgb, red round(24%, 25%), blue)"), "#4000bf")
        self.assertEqual(css_color("color-mix(in srgb, red calc(mod(175%, 100%)), blue)"), "#bf0040")
        self.assertEqual(css_color("color-mix(in srgb, red calc(round(2.6) * 10%), blue)"), "#4d00b3")

    def test_invalid(self):
        self.invalid(f"rgb({expr} 0 0)" for expr in (
            "round()", "round(up)", "round(up, )", "round(1, 2, 3)", "round(1,)", "round(floor, 1, 1)",
            "round(1, up, 1)", "round(up 1, 1)", "round(line-width, 1, 1)", "mod(1)", "mod(1, 2, 3)",
            "rem(1)", "rem(up, 1, 2)", "mod(up, 1)", "calc(up)",
            # 型: 百分率の B 省略、mod()/rem() の数値と百分率の混在、角度と数値。
            "round(50%)", "round(calc(50% / 25%))", "mod(50%, 10)", "rem(10, 50%)",
            "mod(1deg, 1)", "round(1deg, 1deg)", "round(1px, 1px)",
        ))
        self.invalid((
            "hsl(round(100deg) 100% 50%)",
            "color-mix(in srgb, red round(33%), blue)",
            "color-mix(in srgb, red round(33, 25), blue)",
            "color-mix(in srgb, red mod(33%, 25), blue)",
        ))

    def test_limits_unchanged(self):
        self.assertEqual((MAX_CALC_DEPTH, MAX_CALC_TOKENS), (8, 64))
        ok = "round(" * MAX_CALC_DEPTH + "1" + ")" * MAX_CALC_DEPTH
        deep = "round(" * (MAX_CALC_DEPTH + 1) + "1" + ")" * (MAX_CALC_DEPTH + 1)
        self.assertEqual(css_color(f"rgb(calc({ok}) 0 0)"), "#010000")
        self.assertIsNone(css_color(f"rgb(calc({deep}) 0 0)"))
        long = "mod(" + " + ".join(["1"] * 40) + ", 256)"
        self.assertIsNone(css_color(f"rgb({long} 0 0)"))


if __name__ == "__main__":
    unittest.main()
