"""段6hv　色成分・アルファ・color-mix() 割合への三角関数の接続の回帰。

期待値は CSS Values 4 §10.4・§10.4.1・§10.8・§10.9・§10.9.1・§10.12 および各色空間の定義から独立に計算する。
"""

import math
import unittest

from kagami import MAX_CALC_DEPTH, MAX_CALC_TOKENS, css_color, layout


def srgb_byte_hex(channels):
    return "#" + "".join(f"{max(0, min(255, round(round(v * 255, 9)))):02x}" for v in channels)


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


class ColorTrigMathTests(unittest.TestCase):
    def check(self, cases, current=None):
        for value, want in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(value, current), want)

    def test_minimal_repro(self):
        self.assertEqual(css_color("rgb(calc(255 * sin(90deg)) 0 0)"), "#ff0000")
        html = (
            "<style>"
            "#a { background-color: blue; background-color: rgb(calc(255 * sin(90deg)) 0 0) }"
            "</style>"
            '<p id="a">A</p>'
        ).encode()
        ref = (
            "<style>#a { background-color: #ff0000 }</style>"
            '<p id="a">A</p>'
        ).encode()
        self.assertEqual(layout(html, 320, 100), layout(ref, 320, 100))

    def test_sin_cos_tan_units_and_numbers(self):
        # 角度（deg/grad/rad/turn）と数値（ラジアン）の独立検算。
        self.check([
            ("rgb(calc(255 * sin(90deg)) calc(255 * cos(0deg)) calc(255 * tan(45deg)))", "#ffffff"),
            ("rgb(calc(255 * sin(100grad)) calc(255 * cos(200grad)) calc(255 * sin(0.25turn)))", "#ff00ff"),
            ("rgb(calc(255 * sin(1.5707963267948966rad)) 0 0)", "#ff0000"),
            ("rgb(calc(255 * sin(30deg)) calc(255 * cos(60deg)) 0)",
             srgb_byte_hex((math.sin(math.radians(30)), math.cos(math.radians(60)), 0.0))),
            ("rgb(calc(255 * sin(1)) calc(255 * cos(1)) calc(255 * tan(0.5)))",
             srgb_byte_hex((math.sin(1.0), math.cos(1.0), math.tan(0.5)))),
            # 負の角度と周期性（180deg, 270deg, 360deg, 450deg）
            ("rgb(calc(255 * sin(450deg)) calc(255 * cos(360deg)) calc(255 * sin(180deg)))", "#ffff00"),
            ("rgb(calc(255 * (1 + sin(270deg))) calc(255 * (1 + cos(180deg))) calc(255 * tan(225deg)))", "#0000ff"),
            # 大文字小文字を区別しない
            ("RGB(CALC(255 * SIN(90DEG)) CALC(255 * COS(0TURN)) CALC(255 * TAN(50GRAD)))", "#ffffff"),
            # トップレベル直接指定（calc() なし）
            ("color(srgb sin(90deg) cos(60deg) tan(45deg) / sin(30deg))",
             (srgb_byte_hex((1.0, 0.5, 1.0)), 0.5)),
        ])

    def test_inverse_trig_functions_and_hue_positions(self):
        # asin/acos/atan/atan2 は角度（度）を返し、色相位置で使える。
        self.check([
            ("hsl(asin(1) 100% 50%)", hsl_to_srgb_hex(90.0, 100.0, 50.0)),
            ("hsl(asin(-1) 100% 50%)", hsl_to_srgb_hex(-90.0, 100.0, 50.0)),
            ("hsl(acos(0) 100% 50%)", hsl_to_srgb_hex(90.0, 100.0, 50.0)),
            ("hsl(acos(-1) 100% 50%)", hsl_to_srgb_hex(180.0, 100.0, 50.0)),
            ("hsl(acos(0.5) 100% 50%)", hsl_to_srgb_hex(60.0, 100.0, 50.0)),
            ("hsl(atan(1) 100% 50%)", hsl_to_srgb_hex(45.0, 100.0, 50.0)),
            ("hsl(atan(-1) 100% 50%)", hsl_to_srgb_hex(-45.0, 100.0, 50.0)),
            # atan2(): 4象限・同型2引数（数値・百分率・角度）
            ("hsl(atan2(1, 1) 100% 50%)", hsl_to_srgb_hex(45.0, 100.0, 50.0)),
            ("hsl(atan2(1, -1) 100% 50%)", hsl_to_srgb_hex(135.0, 100.0, 50.0)),
            ("hsl(atan2(-1, -1) 100% 50%)", hsl_to_srgb_hex(-135.0, 100.0, 50.0)),
            ("hsl(atan2(-1, 1) 100% 50%)", hsl_to_srgb_hex(-45.0, 100.0, 50.0)),
            ("hsl(atan2(50%, 50%) 100% 50%)", hsl_to_srgb_hex(45.0, 100.0, 50.0)),
            ("hsl(atan2(90deg, 0deg) 100% 50%)", hsl_to_srgb_hex(90.0, 100.0, 50.0)),
            ("hsl(atan2(0.25turn, 100grad) 100% 50%)", hsl_to_srgb_hex(45.0, 100.0, 50.0)),
            # 大文字小文字を区別しない
            ("HSL(ATAN2(1, 0) 100% 50%)", hsl_to_srgb_hex(90.0, 100.0, 50.0)),
            ("HSL(ASIN(0.5) 100% 50%)", hsl_to_srgb_hex(30.0, 100.0, 50.0)),
            ("HSL(ACOS(0.5) 100% 50%)", hsl_to_srgb_hex(60.0, 100.0, 50.0)),
            ("HSL(ATAN(1) 100% 50%)", hsl_to_srgb_hex(45.0, 100.0, 50.0)),
            # 他の色空間の色相位置（hwb / lch / oklch / 旧カンマ構文 hsla）
            ("hsla(atan2(1, 0), 100%, 50%, sin(30deg))", (hsl_to_srgb_hex(90.0, 100.0, 50.0), 0.5)),
            ("hwb(acos(-1) 0% 0%)", "#00ffff"),
            ("lch(50 40 atan2(1, 0))", css_color("lch(50 40 90)")),
            ("oklch(0.6 0.1 asin(1))", css_color("oklch(0.6 0.1 90)")),
        ])

    def test_all_color_positions_relative_and_color_mix(self):
        self.check([
            # 旧カンマ構文 rgb() / rgba()
            ("rgb(calc(255 * sin(90deg)), 0, 0)", "#ff0000"),
            ("rgba(calc(100% * sin(30deg)), 0%, 0%, cos(60deg))", ("#800000", 0.5)),
            # lab / oklab / color(display-p3)
            ("lab(calc(50 * sin(90deg)) 0 0 / cos(60deg))", css_color("lab(50 0 0 / 0.5)")),
            ("oklab(calc(0.5 * sin(90deg)) 0 0)", css_color("oklab(0.5 0 0)")),
            ("color(display-p3 sin(30deg) cos(60deg) tan(45deg))", css_color("color(display-p3 0.5 0.5 1)")),
            # 相対色（成分キーワードを三角関数へ渡す）
            ("rgb(from rgb(255 0 0) calc(r * sin(30deg)) g b / calc(alpha * cos(60deg)))", ("#800000", 0.5)),
            ("hsl(from hsl(120 100% 50%) calc(h * 1deg + atan2(1, 0)) s l)", hsl_to_srgb_hex(210.0, 100.0, 50.0)),
            # color-mix() 割合位置（結果が百分率型になる式のみ有効）
            ("color-mix(in srgb, red calc(50% * sin(90deg)), blue)", mix_srgb(RED, BLUE, 0.5)),
            ("color-mix(in srgb, red calc(100% * sin(30deg)), blue)", mix_srgb(RED, BLUE, 0.5)),
            ("color-mix(in srgb, red calc(100% * cos(atan2(0, 1))), blue)", "#ff0000"),
        ])

    def test_nesting_and_combination_with_existing_features(self):
        self.check([
            # calc / min / max / clamp と三角関数の相互入れ子
            ("rgb(calc(255 * sin(asin(0.4))) calc(255 * cos(acos(0.6))) calc(255 * sin(atan2(1, 0))))", "#6699ff"),
            ("rgb(calc(255 * max(sin(30deg), cos(0deg))) calc(255 * min(tan(45deg), sin(30deg))) 0)", "#ff8000"),
            ("hsl(clamp(none, atan2(1, 1), 180deg) 100% 50%)", hsl_to_srgb_hex(45.0, 100.0, 50.0)),
            ("hsl(calc(atan(tan(45deg)) + asin(sin(30deg))) 100% 50%)", hsl_to_srgb_hex(75.0, 100.0, 50.0)),
            ("rgb(calc(255 * sin(calc(30deg + 60deg))) 0 0)", "#ff0000"),
            # 段6hk の数値と百分率の加減算との併用
            ("rgb(calc(50% + 127.5 * sin(90deg)) 0 0)", "#ff0000"),
        ])
        # light-dark() / color-scheme / @media 選好系との併用
        html = (
            "<style>"
            "@media (inverted-colors: none) and (prefers-color-scheme: light) {"
            "  #t { color-scheme: dark; background-color: light-dark(rgb(0 0 0), rgb(calc(255 * sin(90deg)) 0 0)) }"
            "}"
            "</style>"
            '<p id="t">T</p>'
        ).encode()
        self.assertEqual(layout(html, 320, 100)[0]["background"], "#ff0000")

    def test_non_finite_and_out_of_domain(self):
        # CSS Values 4 §10.4.1・§10.9.1・§10.12:
        # tan(90deg)=+∞, tan(-90deg)=-∞, 定義域外・sin(±∞)等は NaN、最外層でのみ解消。
        self.check([
            ("rgb(calc(tan(90deg)) 0 0)", "#ff0000"),
            ("rgb(calc(tan(450deg)) 0 0)", "#ff0000"),
            ("rgb(calc(tan(-90deg)) 0 0)", "#000000"),
            ("rgb(calc(tan(270deg)) 0 0)", "#000000"),
            ("hsl(atan(tan(90deg)) 100% 50%)", hsl_to_srgb_hex(90.0, 100.0, 50.0)),
            ("hsl(atan(tan(-90deg)) 100% 50%)", hsl_to_srgb_hex(-90.0, 100.0, 50.0)),
            # 1 / sin(180deg) は特殊角の厳密 0 により +∞ となり上限 255 に解決。
            ("rgb(calc(1 / sin(180deg)) 0 0)", "#ff0000"),
            # sin/cos/tan(±∞), sin(NaN) -> NaN -> 最外層で 0。
            ("rgb(calc(255 * sin(infinity)) calc(255 * cos(-infinity)) calc(255 * tan(infinity)))", "#000000"),
            ("rgb(calc(255 * sin(NaN)) 0 0)", "#000000"),
            # asin/acos の定義域外 (|x| > 1) -> NaN -> 色相位置で 0deg (赤)。
            ("hsl(asin(2) 100% 50%)", "#ff0000"),
            ("hsl(asin(-2) 100% 50%)", "#ff0000"),
            ("hsl(acos(1.5) 100% 50%)", "#ff0000"),
            ("hsl(asin(infinity) 100% 50%)", "#ff0000"),
            # 途中の NaN が外側まで伝播し最外層で 0 に解決。
            ("rgb(calc(255 * sin(asin(2))) 0 0)", "#000000"),
            # atan(±∞) -> ±90deg
            ("hsl(atan(infinity) 100% 50%)", hsl_to_srgb_hex(90.0, 100.0, 50.0)),
            ("hsl(atan(-infinity) 100% 50%)", hsl_to_srgb_hex(-90.0, 100.0, 50.0)),
            # atan2 の特殊値（ゼロ・符号付きゼロ・±∞・NaN）
            ("hsl(atan2(0, 0) 100% 50%)", "#ff0000"),
            ("hsl(atan2(0, -1 / infinity) 100% 50%)", "#00ffff"),
            ("hsl(atan2(infinity, infinity) 100% 50%)", hsl_to_srgb_hex(45.0, 100.0, 50.0)),
            ("hsl(atan2(infinity, -infinity) 100% 50%)", hsl_to_srgb_hex(135.0, 100.0, 50.0)),
            ("hsl(atan2(-infinity, -infinity) 100% 50%)", hsl_to_srgb_hex(-135.0, 100.0, 50.0)),
            ("hsl(atan2(NaN, 1) 100% 50%)", "#ff0000"),
            # 色相位置の ±∞ は 0deg に解決。
            ("hsl(calc(1deg * tan(90deg)) 100% 50%)", "#ff0000"),
        ])

    def test_invalid_declarations_and_safety_limits(self):
        for bad in (
            # 型不一致（sin/cos/tan に百分率、asin/acos/atan に角度や百分率、atan2 に異型）
            "rgb(calc(255 * sin(50%)) 0 0)",
            "rgb(calc(255 * cos(50%)) 0 0)",
            "rgb(calc(255 * tan(50%)) 0 0)",
            "hsl(asin(90deg) 100% 50%)",
            "hsl(acos(1rad) 100% 50%)",
            "hsl(atan(0.5turn) 100% 50%)",
            "hsl(asin(50%) 100% 50%)",
            "hsl(atan2(1, 1deg) 100% 50%)",
            "hsl(atan2(1, 50%) 100% 50%)",
            "hsl(atan2(50%, 90deg) 100% 50%)",
            # 結果型と位置型の不一致（角度を色成分に、数値を color-mix 割合に、百分率を色相に）
            "rgb(asin(1) 0 0)",
            "rgb(acos(0) 0 0)",
            "rgb(atan(1) 0 0)",
            "rgb(atan2(1, 1) 0 0)",
            "rgb(calc(asin(2)) 0 0)",
            "rgb(calc(90deg) 0 0)",
            "color-mix(in srgb, red sin(90deg), blue)",
            "color-mix(in srgb, red atan2(1, 1), blue)",
            "hsl(calc(50%) 100% 50%)",
            "hsl(calc(50% + 10) 100% 50%)",
            "lch(50 40 calc(10 + 50%))",
            "hsl(from hsl(120 100% 50%) calc(h + atan2(1, 0)) s l)",
            # 引数個数違い・空・none・構文不正
            "rgb(sin() 0 0)",
            "rgb(sin(0, 1) 0 0)",
            "hsl(asin() 100% 50%)",
            "hsl(asin(0, 1) 100% 50%)",
            "hsl(atan2() 100% 50%)",
            "hsl(atan2(1) 100% 50%)",
            "hsl(atan2(1, 2, 3) 100% 50%)",
            "rgb(sin(none) 0 0)",
            "hsl(atan2(none, 1) 100% 50%)",
            "rgb(sin (90deg) 0 0)",
            # 対象外のその他数学関数は引き続き無効
            "rgb(sqrt(1) 0 0)",
            "rgb(pow(2, 2) 0 0)",
            "rgb(abs(-1) 0 0)",
        ):
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))

        # MAX_CALC_DEPTH = 8 の境界（上限以内は有効、超過は無効）。
        ok_nested = "sin(" * MAX_CALC_DEPTH + "0" + ")" * MAX_CALC_DEPTH
        too_deep = "sin(" * (MAX_CALC_DEPTH + 1) + "0" + ")" * (MAX_CALC_DEPTH + 1)
        self.assertEqual(css_color(f"rgb(calc({ok_nested}) 0 0)"), "#000000")
        self.assertIsNone(css_color(f"rgb(calc({too_deep}) 0 0)"))
        # MAX_CALC_TOKENS = 64 の境界超過は無効。
        too_many = " + ".join(["sin(0)"] * (MAX_CALC_TOKENS // 3 + 2))
        self.assertIsNone(css_color(f"rgb(calc({too_many}) 0 0)"))


if __name__ == "__main__":
    unittest.main()
