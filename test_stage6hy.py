"""段6hy　色成分・アルファ・color-mix() 割合への abs()・sign() の接続の回帰。

期待値は CSS Values 4 §10.6・§10.8・§10.9・§10.9.1・§10.12 および各色空間の定義から独立に計算する。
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


class ColorAbsSignMathTests(unittest.TestCase):
    def check(self, cases, current=None):
        for value, want in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(value, current), want)

    def test_minimal_repro(self):
        self.assertEqual(css_color("rgb(calc(abs(-127)) 0 0)"), "#7f0000")
        self.assertEqual(css_color("rgb(calc(sign(-1)) 0 0)"), "#000000")
        self.assertEqual(css_color("rgb(abs(-127) 0 0)"), "#7f0000")
        self.assertEqual(css_color("rgb(sign(-1) 0 0)"), "#000000")
        html = (
            "<style>"
            "#a { background-color: rgb(calc(abs(-127)) 0 0) }"
            "#b { background-color: rgb(calc(sign(-1)) 0 0) }"
            "</style>"
            '<p id="a">A</p>'
            '<p id="b">B</p>'
        ).encode()
        ref = (
            "<style>"
            "#a { background-color: #7f0000 }"
            "#b { background-color: #000000 }"
            "</style>"
            '<p id="a">A</p>'
            '<p id="b">B</p>'
        ).encode()
        self.assertEqual(layout(html, 320, 100), layout(ref, 320, 100))

    def test_abs_and_sign_types_and_units(self):
        # abs() は引数の型（数値・百分率・角度）を保ち、sign() は数値を返す。
        self.check([
            # abs(): 数値（段6hx の .5 → +∞ 丸めを含む）
            ("rgb(abs(-127.5) abs(0) abs(126.5))", "#80007f"),
            # abs(): 百分率
            ("rgb(abs(-50%) abs(25%) abs(-100%))", srgb_byte_hex((0.5, 0.25, 1.0))),
            # abs(): 角度（deg / grad / rad / turn）
            ("hsl(abs(-120deg) 100% 50%)", hsl_to_srgb_hex(120.0, 100.0, 50.0)),
            ("hsl(abs(-200grad) 100% 50%)", hsl_to_srgb_hex(180.0, 100.0, 50.0)),
            ("hsl(abs(-0.5turn) 100% 50%)", hsl_to_srgb_hex(180.0, 100.0, 50.0)),
            ("hsl(abs(-1.5707963267948966rad) 100% 50%)", hsl_to_srgb_hex(90.0, 100.0, 50.0)),
            # sign(): 数値・百分率・角度を数値化
            ("rgb(calc(127 * sign(5)) calc(127 * sign(0)) calc(127 * (1 + sign(-5))))", "#7f0000"),
            ("rgb(calc(127 * sign(50%)) calc(127 * (1 + sign(-50%))) 0)", "#7f0000"),
            ("rgb(calc(255 * sign(90deg)) calc(255 * sign(100grad)) calc(255 * sign(0.25turn)))", "#ffffff"),
            ("rgb(calc(255 * (1 + sign(-1rad))) 0 0)", "#000000"),
            # 色相位置で sign(角度) を数値（度）または乗数として利用
            ("hsl(calc(120 * sign(-10deg)) 100% 50%)", hsl_to_srgb_hex(-120.0, 100.0, 50.0)),
            ("hsl(calc(60deg * sign(10deg)) 100% 50%)", hsl_to_srgb_hex(60.0, 100.0, 50.0)),
            # 大文字小文字を区別しない
            ("RGB(ABS(-127) CALC(255 * SIGN(10DEG)) 0)", "#7fff00"),
            ("HSL(ABS(-120DEG) ABS(-100%) 50%)", "#00ff00"),
        ])

    def test_zero_negative_zero_and_non_finite(self):
        # CSS Values 4 §10.6・§10.9.1・§10.12:
        # abs(-0) = +0, sign(+0) = +0, sign(-0) = -0, abs(±∞) = +∞, sign(±∞) = ±1, NaN は伝播し最外層で 0。
        self.check([
            # abs(-0.0) は +0.0 → 1 / abs(-0.0) は +∞ → 上限 255
            ("rgb(calc(1 / abs(-1 * 0)) 0 0)", "#ff0000"),
            ("rgb(calc(100% / abs(-1 * 0%)) 0 0)", "#ff0000"),
            # sign(+0.0) は +0.0（リテラル -0 も §10.9.1 により +0.0）→ 1 / +0.0 = +∞ → 255
            ("rgb(calc(1 / sign(0)) 0 0)", "#ff0000"),
            ("rgb(calc(1 / sign(-0)) 0 0)", "#ff0000"),
            # sign(-0.0) は -0.0 を保持 → 1 / -0.0 = -∞ → 下限 0
            ("rgb(calc(1 / sign(-1 * 0)) 0 0)", "#000000"),
            ("rgb(calc(1 / sign(-1 * 0%)) 0 0)", "#000000"),
            ("rgb(calc(1 / sign(-1 * 0deg)) 0 0)", "#000000"),
            # atan2(-0.0, -1) = -180deg（符号付きゼロが後続演算へ伝播することの確認）
            ("hsl(atan2(sign(-1 * 0), -1) 100% 50%)", "#00ffff"),
            # ±∞
            ("rgb(abs(-infinity) abs(infinity) 0)", "#ffff00"),
            ("rgb(calc(127 * sign(infinity)) 0 0)", "#7f0000"),
            ("rgb(sign(-infinity) 0 0)", "#000000"),
            ("rgb(calc(127 * (1 - sign(-infinity))) 0 0)", "#fe0000"),
            ("hsl(abs(1deg * -infinity) 100% 50%)", "#ff0000"),
            ("color-mix(in srgb, red abs(-100% / 0), blue)", "#ff0000"),
            # NaN は途中で 0 に潰さず最外層でのみ 0 に解決
            ("rgb(abs(NaN) sign(NaN) 0)", "#000000"),
            ("rgb(calc(100 + abs(NaN)) calc(100 + sign(NaN)) calc(100 + sign(0 / 0)))", "#000000"),
        ])

    def test_all_color_positions_and_color_mix(self):
        self.check([
            # 旧カンマ構文 rgb() / rgba() / hsla()
            ("rgb(abs(-127), 0, 0)", "#7f0000"),
            ("rgb(abs(-50%), 0%, 0%)", "#800000"),
            ("rgba(abs(-50%), 0%, 0%, abs(-0.5))", ("#800000", 0.5)),
            ("hsla(abs(-120deg), abs(-100%), 50%, calc(0.5 * sign(10deg)))", ("#00ff00", 0.5)),
            # hwb / lab / lch / oklab / oklch / color()
            ("hwb(abs(-180deg) 0% 0%)", "#00ffff"),
            ("lab(abs(-50) 0 0 / abs(-0.5))", css_color("lab(50 0 0 / 0.5)")),
            ("lch(50 abs(-40) abs(-90deg))", css_color("lch(50 40 90)")),
            ("oklab(abs(-0.5) 0 0)", css_color("oklab(0.5 0 0)")),
            ("oklch(0.6 0.1 abs(-90deg))", css_color("oklch(0.6 0.1 90)")),
            ("color(srgb abs(-0.5) calc(0.5 * sign(1)) 0 / abs(-50%))", ("#808000", 0.5)),
            ("color(display-p3 abs(-0.5) calc(0.5 * sign(1)) 0)", css_color("color(display-p3 0.5 0.5 0)")),
            # 相対色（成分キーワードを abs() / sign() へ渡す）
            ("rgb(from rgb(255 0 0) abs(r - 300) g b / abs(alpha - 1.5))", ("#2d0000", 0.5)),
            ("hsl(from hsl(120 100% 50%) calc(h * sign(-1)) s l)", "#0000ff"),
            # color-mix() 割合位置（結果が百分率型になる式のみ有効）
            ("color-mix(in srgb, red abs(-50%), blue)", mix_srgb(RED, BLUE, 0.5)),
            ("color-mix(in srgb, red calc(50% * sign(10deg)), blue)", mix_srgb(RED, BLUE, 0.5)),
            ("color-mix(in srgb, red calc(50% * sign(-10%)), blue)", "#0000ff"),
            ("color-mix(in srgb, red calc(100% - abs(-25%)), blue)", mix_srgb(RED, BLUE, 0.75)),
        ])

    def test_nesting_and_existing_features(self):
        self.check([
            # calc / min / max / clamp / 三角関数 / 百分率どうしの除算 / abs・sign 相互入れ子
            ("rgb(abs(min(-127, -50)) calc(255 * abs(sin(-90deg))) calc(255 * sign(50% / 25%)))", "#7fffff"),
            ("rgb(clamp(0, abs(-127), 200) calc(255 * abs(sign(-5))) calc(255 * sign(abs(-5))))", "#7fffff"),
            # 段6hk の数値と百分率の加減算との併用
            ("rgb(calc(50% + abs(-127.5)) 0 0)", "#ff0000"),
        ])
        # light-dark() / color-scheme / @media 選好系との併用
        html = (
            "<style>"
            "@media (inverted-colors: none) and (prefers-color-scheme: light) {"
            "  #t { color-scheme: dark; background-color: light-dark(rgb(0 0 0), rgb(abs(-127) 0 0)) }"
            "}"
            "</style>"
            '<p id="t">T</p>'
        ).encode()
        self.assertEqual(layout(html, 320, 100)[0]["background"], "#7f0000")

    def test_invalid_declarations_and_safety_limits(self):
        for bad in (
            # 色相位置では percent hint が残るため abs(50%)・sign(50%) とも無効
            "hsl(abs(-50%) 100% 50%)",
            "hsl(sign(50%) 100% 50%)",
            "lch(50 40 sign(-10%))",
            # 結果型と位置型の不一致
            "rgb(abs(-90deg) 0 0)",
            "color(srgb abs(-1rad) 0 0)",
            "color-mix(in srgb, red sign(50%), blue)",
            "color-mix(in srgb, red abs(-50), blue)",
            "color-mix(in srgb, red abs(-50deg), blue)",
            "rgb(sign(1), 50%, 0%)",
            "hsl(120, sign(50%), 50%)",
            # 引数個数違い・空・none・構文不正
            "rgb(abs() 0 0)",
            "rgb(abs(1, 2) 0 0)",
            "rgb(abs(none) 0 0)",
            "rgb(abs (-1) 0 0)",
            "rgb(calc(abs(1, 2)) 0 0)",
            "rgb(sign() 0 0)",
            "rgb(sign(1, 2) 0 0)",
            "rgb(sign(none) 0 0)",
            "rgb(sign (-1) 0 0)",
            "rgb(calc(sign(1, 2)) 0 0)",
            # 対象外のその他数学関数は引き続き無効
            "rgb(exp(1) 0 0)",
            "rgb(hypot(3, 4) 0 0)",
            "rgb(round(1.5, 1) 0 0)",
        ):
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))

        # MAX_CALC_DEPTH = 8 の境界（上限以内は有効、超過は無効）。
        for fn in ("abs", "sign"):
            ok_nested = f"{fn}(" * MAX_CALC_DEPTH + "-1" + ")" * MAX_CALC_DEPTH
            too_deep = f"{fn}(" * (MAX_CALC_DEPTH + 1) + "-1" + ")" * (MAX_CALC_DEPTH + 1)
            with self.subTest(fn=fn, depth=MAX_CALC_DEPTH):
                self.assertIsNotNone(css_color(f"rgb(calc({ok_nested}) 0 0)"))
            with self.subTest(fn=fn, depth=MAX_CALC_DEPTH + 1):
                self.assertIsNone(css_color(f"rgb(calc({too_deep}) 0 0)"))

        # MAX_CALC_TOKENS = 64 の境界超過は無効。
        too_many = " + ".join(["abs(-1)"] * (MAX_CALC_TOKENS // 3 + 2))
        self.assertIsNone(css_color(f"rgb(calc({too_many}) 0 0)"))


if __name__ == "__main__":
    unittest.main()
