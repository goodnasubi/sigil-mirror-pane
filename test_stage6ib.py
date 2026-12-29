"""段6ib　色成分・アルファ・color-mix() 割合への pow()・sqrt() の接続の回帰。

期待値は CSS Values 4 §10.5・§10.5.1・§10.8・§10.9・§10.9.1・§10.12 および各色空間の定義から独立に計算する。
"""

import math
import unittest

from kagami import MAX_CALC_DEPTH, MAX_CALC_TOKENS, css_color, layout


def round_byte_half_up(v):
    return max(0, min(255, math.floor(round(v, 9) + 0.5)))


def srgb_byte_hex(channels):
    return "#" + "".join(f"{round_byte_half_up(v * 255.0):02x}" for v in channels)


def mix_srgb(a, b, p):
    return srgb_byte_hex(x * p + y * (1.0 - p) for x, y in zip(a, b))


def hsl_to_srgb_hex(h_deg, s_pct, l_pct):
    h = (h_deg % 360.0) / 60.0
    s = max(0.0, min(1.0, s_pct / 100.0))
    l = max(0.0, min(1.0, l_pct / 100.0))
    c = (1.0 - abs(2.0 * l - 1.0)) * s
    x = c * (1.0 - abs(h % 2.0 - 1.0))
    m = l - c / 2.0
    if h < 1.0:
        rgb = (c, x, 0.0)
    elif h < 2.0:
        rgb = (x, c, 0.0)
    elif h < 3.0:
        rgb = (0.0, c, x)
    elif h < 4.0:
        rgb = (0.0, x, c)
    elif h < 5.0:
        rgb = (x, 0.0, c)
    else:
        rgb = (c, 0.0, x)
    return srgb_byte_hex(v + m for v in rgb)


RED, BLUE = (1.0, 0.0, 0.0), (0.0, 0.0, 1.0)


class ColorPowSqrtMathTests(unittest.TestCase):
    def check(self, cases, current=None):
        for value, want in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(value, current), want)

    def test_minimal_repro(self):
        self.assertEqual(css_color("rgb(calc(pow(2, 7)) 0 0)"), "#800000")
        self.assertEqual(css_color("rgb(calc(sqrt(16384)) 0 0)"), "#800000")
        self.assertEqual(css_color("rgb(pow(2, 7) 0 0)"), "#800000")
        self.assertEqual(css_color("rgb(sqrt(16384) 0 0)"), "#800000")
        html = (
            "<style>"
            "#a { background-color: rgb(calc(pow(2, 7)) 0 0) }"
            "#b { background-color: rgb(calc(sqrt(16384)) 0 0) }"
            "</style>"
            '<p id="a">A</p>'
            '<p id="b">B</p>'
        ).encode()
        ref = (
            "<style>"
            "#a { background-color: #800000 }"
            "#b { background-color: #800000 }"
            "</style>"
            '<p id="a">A</p>'
            '<p id="b">B</p>'
        ).encode()
        self.assertEqual(layout(html, 320, 100), layout(ref, 320, 100))

    def test_pow_and_sqrt_basic_values(self):
        # pow()・sqrt() は数値のみを受け付け数値を返す。
        self.check([
            ("rgb(pow(2, 7) pow(3, 4) pow(255, 0))", "#805101"),
            ("rgb(pow(4, 0.5) pow(16, 0.75) pow(2, -1))", "#020801"),
            ("rgb(pow(-2, 6) calc(255 + pow(-2, 7)) 0)", "#407f00"),
            ("rgb(sqrt(0) sqrt(1) sqrt(16384))", "#000180"),
            ("rgb(calc(100 * sqrt(2)) 0 0)", f"#{round_byte_half_up(100.0 * math.sqrt(2.0)):02x}0000"),
            # allow_pct=True の位置では百分率どうしの除算（数値化）を引数に渡せる
            ("rgb(pow(100% / 50%, 7) sqrt(100% / 25%) 0)", "#800200"),
            # 大文字小文字を区別しない
            ("RGB(POW(2, 7) SQRT(16384) 0)", "#808000"),
            ("HSL(POW(2, 7) 100% 50%)", hsl_to_srgb_hex(128.0, 100.0, 50.0)),
        ])

    def test_domain_signed_zero_and_non_finite(self):
        # CSS Values 4 §10.5・§10.5.1・§10.9.1・§10.12:
        # 負数の平方根・負底の非整数冪・NaN 引数は NaN（最外層でのみ 0）。
        # 0 の負冪は ±∞、sqrt(-0) = -0、オーバーフローは ±∞。
        self.check([
            # 0 の 0 乗（符号付きゼロ含む）は 1
            ("rgb(pow(0, 0) pow(-0, 0) pow(-1 * 0, -1 * 0))", "#010101"),
            # 負数の平方根・負底の非整数冪は NaN（途中で 0 に潰さず最外層で 0）
            ("rgb(sqrt(-1) calc(100 + sqrt(-1)) calc(100 + sqrt(-infinity)))", "#000000"),
            ("rgb(pow(-2, 0.5) calc(100 + pow(-2, 0.5)) calc(100 + pow(-8, 1 / 3)))", "#000000"),
            # §10.9.1: いずれかの引数が NaN なら結果は NaN（pow(NaN, 0) や pow(1, NaN) も NaN）
            ("rgb(calc(100 + pow(NaN, 0)) calc(100 + pow(1, NaN)) calc(100 + sqrt(NaN)))", "#000000"),
            # 0 の負冪: +0 は +∞、-0 の負の奇整数冪は -∞、負の偶整数・非整数冪は +∞
            ("rgb(pow(0, -1) pow(0, -2) pow(-1 * 0, -2))", "#ffffff"),
            ("rgb(pow(-1 * 0, -3) calc(0 - pow(-1 * 0, -3)) pow(-1 * 0, -0.5))", "#00ffff"),
            # 符号付きゼロの保持: pow(-0, 3) = -0, pow(-0, 2) = +0, sqrt(-0) = -0
            ("rgb(calc(1 / pow(-1 * 0, 3)) calc(1 / pow(-1 * 0, 2)) 0)", "#00ff00"),
            ("rgb(calc(1 / sqrt(0)) calc(1 / sqrt(-0)) calc(1 / sqrt(-1 * 0)))", "#ffff00"),
            ("hsl(atan2(sqrt(-1 * 0), -1) 100% 50%)", "#00ffff"),
            # ±∞ と 1 / -1 の無限冪
            ("rgb(sqrt(infinity) pow(2, infinity) calc(1 / pow(2, -infinity)))", "#ffffff"),
            ("rgb(pow(0.5, infinity) pow(0.5, -infinity) calc(128 * pow(-1, infinity)))", "#00ff80"),
            ("rgb(calc(128 * pow(1, infinity)) calc(128 * pow(-1, -infinity)) 0)", "#808000"),
            # オーバーフローとアンダーフロー
            ("rgb(pow(10, 1000) pow(-10, 1001) calc(0 - pow(-10, 1001)))", "#ff00ff"),
            ("rgb(calc(1 / pow(10, -1000)) calc(1 / pow(-10, -1001)) 0)", "#ff0000"),
            # 色相位置の +∞ は最外層で 0
            ("hsl(pow(2, infinity) 100% 50%)", "#ff0000"),
        ])

    def test_all_color_positions_and_color_mix(self):
        self.check([
            # 旧カンマ構文 rgb() / rgba() / hsla()
            ("rgb(pow(2, 7), 0, 0)", "#800000"),
            ("rgba(128, 0, 0, pow(2, -1))", ("#800000", 0.5)),
            ("hsla(pow(2, 7), 100%, 50%, sqrt(0.25))", (hsl_to_srgb_hex(128.0, 100.0, 50.0), 0.5)),
            # hwb / lab / lch / oklab / oklch / color()
            ("hwb(sqrt(32400) 0% 0%)", "#00ffff"),
            ("lab(pow(5, 2) 0 0 / sqrt(0.25))", css_color("lab(25 0 0 / 0.5)")),
            ("lch(50 sqrt(1600) pow(3, 4))", css_color("lch(50 40 81)")),
            ("oklab(sqrt(0.25) 0 0)", css_color("oklab(0.5 0 0)")),
            ("oklch(0.6 0.1 sqrt(8100))", css_color("oklch(0.6 0.1 90)")),
            ("color(srgb pow(2, -1) sqrt(0.25) 0 / pow(2, -1))", ("#808000", 0.5)),
            ("color(display-p3 pow(2, -1) sqrt(0.25) 0)", css_color("color(display-p3 0.5 0.5 0)")),
            # 相対色（成分キーワードを pow() / sqrt() へ渡す）
            ("rgb(from rgb(144 0 0 / 0.25) sqrt(r) g b / sqrt(alpha))", ("#0c0000", 0.5)),
            ("rgb(from rgb(16 0 0) pow(r, 2) g b)", "#ff0000"),
            ("hsl(from hsl(16 100% 50%) pow(h, 2) s l)", hsl_to_srgb_hex(256.0, 100.0, 50.0)),
            # color-mix() 割合位置（結果が百分率型になる式のみ有効）
            ("color-mix(in srgb, red calc(50% * pow(2, -1)), blue)", mix_srgb(RED, BLUE, 0.25)),
            ("color-mix(in srgb, red calc(25% * sqrt(4)), blue)", mix_srgb(RED, BLUE, 0.5)),
            ("color-mix(in srgb, red calc(100% * sqrt(0.25)), blue)", mix_srgb(RED, BLUE, 0.5)),
        ])

    def test_nesting_and_existing_features(self):
        self.check([
            # calc / min / max / clamp / 三角関数 / abs・sign / 定数 pi・e / pow・sqrt 相互入れ子
            (
                "rgb(calc(pow(sqrt(16), 3)) calc(255 * sqrt(abs(sin(-90deg)))) calc(10 * pow(e, 2)))",
                f"#40ff{round_byte_half_up(10.0 * (math.e ** 2)):02x}",
            ),
            ("rgb(clamp(0, pow(2, 7), 200) min(sqrt(10000), 120) max(pow(2, 5), 10))", "#806420"),
            ("hsl(calc(60 * sqrt(pow(2, 2))) 100% 50%)", "#00ff00"),
            # 段6hk の数値と百分率の加減算との併用（127.5 + 64 = 191.5 → +∞丸めで 192 = 0xc0）
            ("rgb(calc(50% + pow(2, 6)) 0 0)", "#c00000"),
        ])
        # light-dark() / color-scheme / @media (scripting: none) との併用
        html = (
            "<style>"
            "@media (scripting: none) and (prefers-color-scheme: light) {"
            "  #t { color-scheme: dark; background-color: light-dark(rgb(0 0 0), rgb(pow(2, 7) sqrt(16384) 0)) }"
            "}"
            "</style>"
            '<p id="t">T</p>'
        ).encode()
        self.assertEqual(layout(html, 320, 100)[0]["background"], "#808000")

    def test_invalid_declarations_and_safety_limits(self):
        for bad in (
            # 型・単位違反（pow/sqrt は数値のみ受理）
            "rgb(pow(50%, 2) 0 0)",
            "rgb(pow(2, 50%) 0 0)",
            "rgb(pow(90deg, 2) 0 0)",
            "rgb(pow(2, 90deg) 0 0)",
            "rgb(sqrt(50%) 0 0)",
            "rgb(sqrt(90deg) 0 0)",
            "hsl(sqrt(180deg) 100% 50%)",
            # 色相位置では percent hint が残るため百分率除算を含む式は無効
            "hsl(pow(100% / 50%, 2) 100% 50%)",
            "hsl(sqrt(100% / 25%) 100% 50%)",
            "lch(50 40 pow(100% / 50%, 2))",
            # 結果型（数値）と位置型の不一致
            "color-mix(in srgb, red pow(2, 5), blue)",
            "color-mix(in srgb, red sqrt(2500), blue)",
            "rgb(pow(2, 7), 50%, 0%)",
            "hsl(120, sqrt(10000), 50%)",
            # 引数個数違い・空・none・構文不正
            "rgb(pow() 0 0)",
            "rgb(pow(2) 0 0)",
            "rgb(pow(2,) 0 0)",
            "rgb(pow(, 2) 0 0)",
            "rgb(pow(2, 3, 4) 0 0)",
            "rgb(pow(none, 2) 0 0)",
            "rgb(pow(2, none) 0 0)",
            "rgb(pow (2, 3) 0 0)",
            "rgb(calc(pow(2)) 0 0)",
            "rgb(sqrt() 0 0)",
            "rgb(sqrt(4, 2) 0 0)",
            "rgb(sqrt(none) 0 0)",
            "rgb(sqrt (4) 0 0)",
            "rgb(calc(sqrt(4, 2)) 0 0)",
            # 対象外のその他数学関数は引き続き無効
            "rgb(hypot(3, 4) 0 0)",
            "rgb(log(10) 0 0)",
            "rgb(exp(1) 0 0)",
            "rgb(round(1.5, 1) 0 0)",
            "rgb(mod(5, 2) 0 0)",
            "rgb(rem(5, 2) 0 0)",
        ):
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))

        # MAX_CALC_DEPTH = 8 の境界（上限以内は有効、超過は無効）。
        sqrt_ok = "sqrt(" * MAX_CALC_DEPTH + "1" + ")" * MAX_CALC_DEPTH
        sqrt_deep = "sqrt(" * (MAX_CALC_DEPTH + 1) + "1" + ")" * (MAX_CALC_DEPTH + 1)
        self.assertEqual(css_color(f"rgb(calc({sqrt_ok}) 0 0)"), "#010000")
        self.assertIsNone(css_color(f"rgb(calc({sqrt_deep}) 0 0)"))

        pow_ok = "pow(1, " * MAX_CALC_DEPTH + "1" + ")" * MAX_CALC_DEPTH
        pow_deep = "pow(1, " * (MAX_CALC_DEPTH + 1) + "1" + ")" * (MAX_CALC_DEPTH + 1)
        self.assertEqual(css_color(f"rgb(calc({pow_ok}) 0 0)"), "#010000")
        self.assertIsNone(css_color(f"rgb(calc({pow_deep}) 0 0)"))

        # MAX_CALC_TOKENS = 64 の境界超過は無効。
        too_many_sqrt = " + ".join(["sqrt(1)"] * (MAX_CALC_TOKENS // 3 + 2))
        too_many_pow = " + ".join(["pow(1, 1)"] * (MAX_CALC_TOKENS // 5 + 2))
        self.assertIsNone(css_color(f"rgb(calc({too_many_sqrt}) 0 0)"))
        self.assertIsNone(css_color(f"rgb(calc({too_many_pow}) 0 0)"))


if __name__ == "__main__":
    unittest.main()
