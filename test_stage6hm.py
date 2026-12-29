"""段6hm　色成分・アルファ・color-mix() 割合の min()・max()・clamp() の回帰。

期待値は CSS Values 4 §10.2〜§10.3・§10.9・§10.12 および各色空間の定義から独立に計算する。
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


class ColorMathFunctionsTests(unittest.TestCase):
    def check(self, cases, current=None):
        for value, want in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(value, current), want)

    def test_minimal_repro(self):
        self.check([
            ("rgb(min(100%, 50%) 0 0)", "#800000"),
            ("rgb(clamp(0, 300, 255) 0 0)", "#ff0000"),
            ("color-mix(in srgb, red max(10%, 50%), blue)", mix_srgb(RED, BLUE, 0.5)),
        ])
        html = (
            '<table><tr>'
            '<td style="background-color:rgb(min(100%, 50%) 0 0)">A</td>'
            '<td style="background-color:rgb(clamp(0, 300, 255) 0 0)">B</td>'
            '<td style="color:color-mix(in srgb, red max(10%, 50%), blue)">C</td>'
            '</tr></table>'
        ).encode()
        ref = (
            '<table><tr>'
            '<td style="background-color:#800000">A</td>'
            '<td style="background-color:#ff0000">B</td>'
            '<td style="color:#800080">C</td>'
            '</tr></table>'
        ).encode()
        self.assertEqual(layout(html, 320, 100), layout(ref, 320, 100))

    def test_all_color_functions_and_alpha(self):
        self.check([
            # rgb / rgba（空白区切り・旧カンマ構文・アルファ）
            ("rgb(min(200, 128, 255) max(0, 64) clamp(0, 32, 255) / min(0.5, 1))", ("#804020", 0.5)),
            ("rgba(min(100%, 50%), max(0%, 25%), clamp(0%, 10%, 50%), clamp(0, 0.25, 1))", ("#80401a", 0.25)),
            ("RGB(MIN(100, 50) MAX(10, 20) CLAMP(0, 30, 40))", "#32141e"),
            # hsl / hsla（角度単位の比較）
            ("hsl(min(180deg, 0.25turn) max(20%, 100%) clamp(10%, 50%, 90%))", hsl_to_srgb_hex(90.0, 100.0, 50.0)),
            ("hsla(max(200grad, 120deg), min(100%, 80%), clamp(0%, 50%, 100%), max(0.2, 0.5))",
             css_color("hsla(180deg, 80%, 50%, 0.5)")),
            # hwb
            ("hwb(clamp(60deg, 0.5turn, 240deg) min(20%, 0%) max(0%, 0%) / min(0.8, 1))", ("#00ffff", 0.8)),
            # lab / lch / oklab / oklch / color()
            ("lab(min(50, 80) clamp(-200, 0, 200) max(-10, 0) / clamp(0, 0.75, 1))",
             css_color("lab(50 0 0 / 0.75)")),
            ("lch(max(50, 20) min(40, 80) clamp(0deg, 180deg, 360deg))",
             css_color("lch(50 40 180)")),
            ("oklab(clamp(0, 0.5, 1) min(0, 0.2) max(0, -0.1))",
             css_color("oklab(0.5 0 0)")),
            ("oklch(min(0.6, 0.9) max(0.1, 0.05) clamp(90deg, 120deg, 180deg))",
             css_color("oklch(0.6 0.1 120)")),
            ("color(srgb min(1, 0.5) max(0, 0.25) clamp(0, 0.75, 1) / min(0.5, 0.9))",
             ("#8040bf", 0.5)),
            ("color(display-p3 max(0, 0.5) min(1, 0.5) clamp(0, 0.5, 1))",
             css_color("color(display-p3 0.5 0.5 0.5)")),
            # 相対色（from ...）
            ("rgb(from rgb(100 150 200) min(r, 128) max(g, 200) clamp(0, b, 100) / min(alpha, 0.5))",
             ("#64c864", 0.5)),
            ("hsl(from hsl(120 100% 50%) min(h, 60) max(s, 50) clamp(20, l, 80))",
             hsl_to_srgb_hex(60.0, 100.0, 50.0)),
            ("oklch(from oklch(0.7 0.2 120) min(l, 0.5) max(c, 0.1) clamp(60, h, 90))",
             css_color("oklch(0.5 0.2 90)")),
            ("color(from color(srgb 0.2 0.4 0.6) srgb min(r, 0.5) max(g, 0.5) clamp(0, b, 0.5))",
             "#338080"),
        ])

    def test_nesting_and_calc_integration(self):
        self.check([
            ("rgb(calc(min(100, 50) + 10) max(calc(10 * 2), 15) clamp(0, calc(100 + 200), 255))", "#3c14ff"),
            ("rgb(min(max(10, 40), clamp(0, 30, 50)) 0 0)", "#1e0000"),
            ("rgb(calc(2 * min(10%, 50%)) 0 0)", "#330000"),
            ("color-mix(in srgb, red calc(min(20%, 60%) + 30%), blue)", mix_srgb(RED, BLUE, 0.5)),
            ("color-mix(in srgb, red clamp(10%, calc(25% * 2), 80%), blue)", mix_srgb(RED, BLUE, 0.5)),
            ("color-mix(in srgb, red max(-10%, -5%), blue)", "#0000ff"),
            ("color-mix(in srgb, red min(150%, 120%), blue)", "#ff0000"),
        ])

    def test_clamp_bounds_none_and_non_finite(self):
        self.check([
            # 下限 > 上限 のとき下限が勝つ（max(MIN, min(VAL, MAX))）
            ("rgb(clamp(200, 100, 50) 0 0)", "#c80000"),
            ("rgb(clamp(100%, 50%, 20%) 0 0)", "#ff0000"),
            # clamp() の none キーワード
            ("rgb(clamp(none, 300, 255) 0 0)", "#ff0000"),
            ("rgb(clamp(128, 50, none) 0 0)", "#800000"),
            ("rgb(clamp(none, 128, none) 0 0)", "#800000"),
            # ±infinity と 0 除算
            ("rgb(clamp(0, 1 / 0, 255) 0 0)", "#ff0000"),
            ("rgb(clamp(0, -1 / 0, 255) 0 0)", "#000000"),
            ("rgb(min(128, infinity) max(64, -infinity) min(32, -infinity))", "#804000"),
            ("rgb(max(128, infinity) 0 0)", "#ff0000"),
            ("hsl(min(120deg, infinity * 1deg) 100% 50%)", hsl_to_srgb_hex(120.0, 100.0, 50.0)),
            ("hsl(max(120deg, infinity * 1deg) 100% 50%)", hsl_to_srgb_hex(0.0, 100.0, 50.0)),
            # NaN 伝播（引数の位置に関わらず結果は NaN → 最外層で 0）
            ("rgb(min(128, NaN) min(NaN, 128) max(128, NaN))", "#000000"),
            ("rgb(max(NaN, 128) clamp(0, NaN, 255) clamp(NaN, 128, 255))", "#000000"),
            ("rgb(clamp(0, 128, NaN) 0 0)", "#000000"),
            ("rgb(clamp(none, NaN, 255) 0 0)", "#000000"),
            ("color-mix(in srgb, red min(50%, NaN * 1%), blue)", "#0000ff"),
            # 負のゼロの伝播（1 / min(-0, 0) → -inf → 0）
            ("rgb(calc(1 / min(-1 * 0, 0)) calc(1 / max(-1 * 0, 0)) 0)", "#00ff00"),
        ])

    def test_mixed_percent_rules(self):
        # 色成分・アルファでは数値と百分率の混在は Kagami 拡張（段6hk）により基準換算で有効。
        self.check([
            ("rgb(min(100%, 128) 0 0)", "#800000"),
            ("rgb(clamp(0, 50%, 200) 0 0)", "#800000"),
            ("rgb(255 0 0 / min(50%, 0.25))", ("#ff0000", 0.25)),
        ])
        # 旧カンマ構文は評価後の型が一致する場合のみ有効。
        self.assertEqual(css_color("rgb(min(100%, 50%), 0%, 0%)"), "#800000")
        self.assertIsNone(css_color("rgb(min(100%, 128), 0%, 0%)"))
        # color-mix() 割合と角度位置での型混在は無効。
        for bad in (
            "color-mix(in srgb, red min(50%, 10), blue)",
            "color-mix(in srgb, red clamp(0, 50%, 100%), blue)",
            "color-mix(in srgb, red min(10, 20), blue)",
            "hsl(min(120deg, 120) 100% 50%)",
            "hsl(min(50%, 100%) 100% 50%)",
        ):
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))

    def test_limits_unchanged(self):
        self.assertEqual((MAX_CALC_DEPTH, MAX_CALC_TOKENS), (8, 64))
        # 深さ 8（最外層 0 + 入れ子 8 段）は有効、深さ 9 は無効。
        ok_nested = "min(" * 9 + "128" + ", 255)" * 8 + ")"
        ng_nested = "min(" * 10 + "128" + ", 255)" * 9 + ")"
        self.assertEqual(css_color(f"rgb({ok_nested} 0 0)"), "#800000")
        self.assertIsNone(css_color(f"rgb({ng_nested} 0 0)"))
        # トークン数 63（1 + 31*2）は有効、65（1 + 32*2）は無効。
        ok_tokens = "min(" + ", ".join(["128"] * 32) + ")"
        ng_tokens = "min(" + ", ".join(["128"] * 33) + ")"
        self.assertEqual(css_color(f"rgb({ok_tokens} 0 0)"), "#800000")
        self.assertIsNone(css_color(f"rgb({ng_tokens} 0 0)"))

    def test_document_paths(self):
        def render(color_expr):
            return layout((
                "<style>.q{--x:1} @container style(background-color:%(c)s){span{color:green}}"
                " @supports (color:%(c)s){i{color:%(c)s}}</style>"
                '<table style="border-collapse:separate"><col style="background-color:%(c)s">'
                '<tr><td>A</td><td style="background-color:%(c)s">B</td>'
                '<td style="color:%(c)s;border:1px solid %(c)s">C<i>D</i></td></tr></table>'
                '<div style="background-color:%(c)s"><span>E</span></div>' % {"c": color_expr}).encode(), 320, 200)

        self.assertEqual(render("rgb(min(100%, 50%) 0 0)"), render("#800000"))
        self.assertNotEqual(render("rgb(min(100%, 50%) 0 0)"), render("rgb(min() 0 0)"))

    def test_invalid_declarations_ignored(self):
        for bad in (
            "rgb(min() 0 0)",
            "rgb(max() 0 0)",
            "rgb(min(1,) 0 0)",
            "rgb(min(, 1) 0 0)",
            "rgb(min(1 2) 0 0)",
            "rgb(clamp(1, 2) 0 0)",
            "rgb(clamp(1, 2, 3, 4) 0 0)",
            "rgb(clamp(0, none, 255) 0 0)",
            "rgb(clamp(none + 1, 0, 255) 0 0)",
            "rgb(min(none, 1) 0 0)",
            "rgb(calc(none) 0 0)",
            "rgb(min(1, 2)+min(3, 4) 0 0)",
            "rgb(min (1, 2) 0 0)",
            "rgb(progress(1, 0, 1) 0 0)",
        ):
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))
        html = b'<p style="background-color:lime;background-color:rgb(clamp(1, 2) 0 0)">A</p>'
        ref = b'<p style="background-color:lime">A</p>'
        self.assertEqual(layout(html, 320, 100), layout(ref, 320, 100))


if __name__ == "__main__":
    unittest.main()
