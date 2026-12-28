"""段6hj　rec2020 伝達関数をガンマ 2.4（ITU-R BT.1886）へ是正する回帰。

期待値は kagami.py の内部定数・変換関数を使わず、CSS Color Module Level 4
§10.8 / §19（conversions.js）の有理数行列とガンマ 2.4 伝達関数から独立検算する。
"""

import math
import unittest

from kagami import css_color, layout

_LIN2020_TO_XYZ = (
    (63426534 / 99577255, 20160776 / 139408157, 47086771 / 278816314),
    (26158966 / 99577255, 472592308 / 697040785, 8267143 / 139408157),
    (0.0, 19567812 / 697040785, 295819943 / 278816314),
)
_XYZ_TO_LIN2020 = (
    (30757411 / 17917100, -6372589 / 17917100, -4539589 / 17917100),
    (-19765991 / 29648200, 47925759 / 29648200, 467509 / 29648200),
    (792561 / 44930125, -1921689 / 44930125, 42328811 / 44930125),
)
_XYZ_TO_LINSRGB = (
    (12831 / 3959, -329 / 214, -1974 / 3959),
    (-851781 / 878810, 1648619 / 878810, 36519 / 878810),
    (705 / 12673, -2585 / 12673, 705 / 667),
)
_LINSRGB_TO_XYZ = (
    (506752 / 1228815, 87881 / 245763, 12673 / 70218),
    (87098 / 409605, 175762 / 245763, 12673 / 175545),
    (7918 / 409605, 87881 / 737289, 1001167 / 1053270),
)


def _mul(matrix, vec):
    return [sum(a * b for a, b in zip(row, vec)) for row in matrix]


def _lin_2020(c):
    return math.copysign(abs(c) ** 2.4, c)


def _gam_2020(c):
    return math.copysign(abs(c) ** (1.0 / 2.4), c)


def _lin_srgb(c):
    a = abs(c)
    v = a / 12.92 if a <= 0.04045 else ((a + 0.055) / 1.055) ** 2.4
    return math.copysign(v, c)


def _gam_srgb(c):
    a = abs(c)
    v = 12.92 * a if a <= 0.0031308 else 1.055 * (a ** (1.0 / 2.4)) - 0.055
    return math.copysign(v, c)


def _srgb_to_hex(rgb):
    return "#" + "".join(f"{round(255 * min(1.0, max(0.0, v))):02x}" for v in rgb)


def _rec2020_to_hex(r, g, b, alpha=1.0):
    xyz = _mul(_LIN2020_TO_XYZ, [_lin_2020(r), _lin_2020(g), _lin_2020(b)])
    srgb = [_gam_srgb(v) for v in _mul(_XYZ_TO_LINSRGB, xyz)]
    out = _srgb_to_hex(srgb)
    return out if alpha == 1.0 else (out, alpha)


def _srgb_to_rec2020(r, g, b):
    xyz = _mul(_LINSRGB_TO_XYZ, [_lin_srgb(r), _lin_srgb(g), _lin_srgb(b)])
    return [_gam_2020(v) for v in _mul(_XYZ_TO_LIN2020, xyz)]


def text_run(runs, text):
    return next(r for r in runs if r.get("text") == text)


def fills(runs):
    return [f for r in runs for f in r.get("fills", ())]


def borders(runs):
    return [b for r in runs for b in r.get("borders", ())]


class Rec2020Gamma24Tests(unittest.TestCase):
    def check(self, cases):
        for expr, want in cases:
            with self.subTest(expr=expr):
                self.assertEqual(css_color(expr), want)

    def test_minimal_repro_table_cell(self):
        # 最小再現: セルA・Bの背景、セルCの文字色・枠色がすべてガンマ 2.4 で解決される。
        red_2020 = _srgb_to_rec2020(1.0, 0.0, 0.0)
        blue_2020 = _srgb_to_rec2020(0.0, 0.0, 1.0)
        want_a = _rec2020_to_hex(0.5, 0.0, 0.0)
        want_b = _rec2020_to_hex(0.75, 0.0, 0.0)
        want_c_color = _rec2020_to_hex(*[(x + y) * 0.5 for x, y in zip(red_2020, blue_2020)])
        want_c_border = _rec2020_to_hex(red_2020[0] * 0.5, red_2020[1], red_2020[2])
        self.assertEqual((want_a, want_b, want_c_color, want_c_border),
                         ("#980000", "#eb0000", "#a01290", "#6e4718"))

        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:color(rec2020 0.5 0 0)">A</td>'
            '<td style="background-color:color(rec2020 calc(75%) calc(0%) calc(0))">B</td>'
            '<td style="color:color-mix(in rec2020, red, blue);'
            'border:1px solid color(from red rec2020 calc(r * 0.5) g b)">C</td>'
            '</tr></table>'
        )
        runs = layout(html.encode(), 400, 100)
        self.assertEqual(text_run(runs, "A")["background"], want_a)
        self.assertEqual(text_run(runs, "B")["background"], want_b)
        self.assertEqual(text_run(runs, "C")["color"], want_c_color)
        self.assertEqual([line[3] for line in borders(runs)[0][4]], [want_c_border] * 4)

    def test_absolute_rec2020_direct_calc_none_and_case(self):
        self.check([
            # 直値・割合・calc()・none 混在・大文字小文字
            ("color(rec2020 0.5 0 0)", _rec2020_to_hex(0.5, 0.0, 0.0)),
            ("color(rec2020 0 0.5 0)", _rec2020_to_hex(0.0, 0.5, 0.0)),
            ("color(rec2020 0 0 0.5)", _rec2020_to_hex(0.0, 0.0, 0.5)),
            ("color(rec2020 0.5 0.5 0.5)", _rec2020_to_hex(0.5, 0.5, 0.5)),
            ("color(rec2020 calc(75%) calc(0%) calc(0))", _rec2020_to_hex(0.75, 0.0, 0.0)),
            ("COLOR(REC2020 calc(100% / 2) none calc(0.1 + 0.15))", _rec2020_to_hex(0.5, 0.0, 0.25)),
            ("Color(Rec2020 0.2 none 0.4 / calc(1 / 2))", _rec2020_to_hex(0.2, 0.0, 0.4, 0.5)),
            # 暗部（旧区分関数と最も差が大きい領域）
            ("color(rec2020 0.05 0.05 0.05)", _rec2020_to_hex(0.05, 0.05, 0.05)),
            ("color(rec2020 0.1 0.15 0.2)", _rec2020_to_hex(0.1, 0.15, 0.2)),
            # 負成分は符号を保って |c|^2.4（拡張範囲）
            ("color(rec2020 0.6 -0.2 0.3)", _rec2020_to_hex(0.6, -0.2, 0.3)),
            ("color(rec2020 0.5 calc(-0.25) 0.4)", _rec2020_to_hex(0.5, -0.25, 0.4)),
            # 成分 0・1 の不動点は現行と一致
            ("color(rec2020 0 0 0)", "#000000"),
            ("color(rec2020 1 1 1)", "#ffffff"),
            ("color(rec2020 1 0 0)", "#ff0000"),
            ("color(rec2020 0 1 0)", "#00ff00"),
            ("color(rec2020 0 0 1)", "#0000ff"),
        ])

    def test_color_mix_in_rec2020_and_rec2020_inputs(self):
        red_2020 = _srgb_to_rec2020(1.0, 0.0, 0.0)
        blue_2020 = _srgb_to_rec2020(0.0, 0.0, 1.0)
        # color-mix(in rec2020, ...) の sRGB 入力・rec2020 入力・calc()・none・大文字小文字
        mix_rb_30 = _rec2020_to_hex(*[0.3 * r + 0.7 * b for r, b in zip(red_2020, blue_2020)])
        mix_r20_50 = _rec2020_to_hex(0.25, 0.25, 0.0)
        mix_none = _rec2020_to_hex(red_2020[0], 0.5 * 0.5 + 0.5 * red_2020[1], 0.5 * 0.0 + 0.5 * red_2020[2])
        # 他空間（srgb）で rec2020 入力を補間してもガンマ 2.4 で解決された値が使われる
        xyz_r = _mul(_LIN2020_TO_XYZ, [_lin_2020(0.5), 0.0, 0.0])
        srgb_r = [_gam_srgb(v) for v in _mul(_XYZ_TO_LINSRGB, xyz_r)]
        mix_in_srgb = _srgb_to_hex([0.5 * v for v in srgb_r])
        self.check([
            ("color-mix(in rec2020, red 30%, blue)", mix_rb_30),
            ("COLOR-MIX(IN REC2020, RED 30%, BLUE)", mix_rb_30),
            ("color-mix(in rec2020, color(rec2020 0.5 0 0), color(rec2020 0 0.5 0))", mix_r20_50),
            ("color-mix(in rec2020, color(rec2020 calc(50%) 0 0), color(rec2020 0 calc(25% * 2) 0))", mix_r20_50),
            ("color-mix(in rec2020, color(rec2020 none 0.5 0), red)", mix_none),
            ("color-mix(in srgb, color(rec2020 0.5 0 0), black)", mix_in_srgb),
        ])

    def test_relative_color_origin_and_output_rec2020(self):
        red_2020 = _srgb_to_rec2020(1.0, 0.0, 0.0)
        # 出力空間が rec2020（sRGB 起源・rec2020 起源・大文字小文字・アルファ）
        self.check([
            ("color(from red rec2020 r g b)", "#ff0000"),
            ("color(from red rec2020 calc(r * 0.5) g b)",
             _rec2020_to_hex(red_2020[0] * 0.5, red_2020[1], red_2020[2])),
            ("COLOR(FROM RED REC2020 CALC(R * 0.5) G B / 0.5)",
             _rec2020_to_hex(red_2020[0] * 0.5, red_2020[1], red_2020[2], 0.5)),
            ("color(from color(rec2020 0.5 0.25 0.25) rec2020 calc(r * 0.8) g b)",
             _rec2020_to_hex(0.4, 0.25, 0.25)),
            # 起源色が rec2020（出力空間が他空間）
            ("rgb(from color(rec2020 0.5 0.25 0.25) r g b)", _rec2020_to_hex(0.5, 0.25, 0.25)),
            ("color(from color(rec2020 0.5 0 0) srgb r g b)", _rec2020_to_hex(0.5, 0.0, 0.0)),
            ("oklab(from color(rec2020 0.5 0.25 0.25) l a b)", _rec2020_to_hex(0.5, 0.25, 0.25)),
        ])

    def test_extreme_components_ratio_uses_gamma_2_4(self):
        # _REC2020_TO_SRGB_ROWS[0] = (1.660491..., -0.587641..., -0.072849...)。
        # R = r * 1e120, G = 1e120, B = 0 で R_srgb が 0 を跨ぐ臨界比 r は:
        #   旧指数 1/0.45 ≒ 2.2222: r ≒ 0.6267（r=0.635 で R > 0 -> #ffff00）
        #   新指数 2.4:             r ≒ 0.6487（r=0.635 で R < 0 -> #00ff00、r=0.66 で R > 0 -> #ffff00）
        self.check([
            ("color(rec2020 0.635e120 1e120 0)", "#00ff00"),
            ("color(rec2020 0.66e120 1e120 0)", "#ffff00"),
            ("color(rec2020 -0.635e120 -1e120 0)", "#ff00ff"),
            ("color(rec2020 calc(0.635e120) calc(1e120) 0)", "#00ff00"),
            ("color(from color(rec2020 0.635 1 0) rec2020 calc(r * 1e120) calc(g * 1e120) 0)", "#00ff00"),
        ])

    def test_missing_out_of_range_alpha_and_opacity_preserved(self):
        # 範囲外成分の保持（相対色・color-mix へ切り詰めずに渡る）と直接描画時の切り詰め
        self.check([
            ("color(from color(rec2020 2 0 0) rec2020 calc(r / 4) g b)", _rec2020_to_hex(0.5, 0.0, 0.0)),
            ("color(from color(rec2020 -0.5 0 0) rec2020 calc(r + 1) g b)", _rec2020_to_hex(0.5, 0.0, 0.0)),
            ("color-mix(in rec2020, color(rec2020 1.5 0 0), color(rec2020 -0.5 0 0))", _rec2020_to_hex(0.5, 0.0, 0.0)),
            # 欠落成分は単独参照で欠落のまま引き継ぎ、calc() と直接描画では 0
            ("color-mix(in rec2020, color(from color(rec2020 none 0.5 0) rec2020 r g b), color(rec2020 0.5 0.5 0))",
             _rec2020_to_hex(0.5, 0.5, 0.0)),
            # アルファの範囲外切り詰めと none
            ("color(rec2020 0.5 0 0 / 1.5)", _rec2020_to_hex(0.5, 0.0, 0.0)),
            ("color(rec2020 0.5 0 0 / -0.5)", (_rec2020_to_hex(0.5, 0.0, 0.0), 0.0)),
            ("color(rec2020 0.5 0 0 / none)", (_rec2020_to_hex(0.5, 0.0, 0.0), 0.0)),
        ])
        # opacity 併用・<col> 背景合成が同値の rgba() と一致する
        tpl = (
            '<table style="background-color:yellow"><col style="background-color:blue">'
            '<tr><td style="background-color:{c};color:{c};opacity:0.5">A</td></tr></table>'
        )
        self.assertEqual(
            layout(tpl.format(c="color(rec2020 0.5 0 0 / 0.5)").encode(), 320, 100),
            layout(tpl.format(c="rgba(152,0,0,0.5)").encode(), 320, 100),
        )

    def test_non_rec2020_syntaxes_unchanged(self):
        self.check([
            ("red", "#ff0000"),
            ("#123456", "#123456"),
            ("rgb(255 0 0 / 0.5)", ("#ff0000", 0.5)),
            ("hsl(120 100% 50%)", "#00ff00"),
            ("hwb(240 0% 0%)", "#0000ff"),
            ("lab(50% 40 -20)", "#ab5a9a"),
            ("lch(50% 30 120)", "#697e49"),
            ("oklab(50% 0.1 -0.05)", "#88497e"),
            ("oklch(50% 0.1 180)", "#007565"),
            ("color(srgb 0.5 0.25 0.25)", "#804040"),
            ("color(srgb-linear 0.5 0 0)", "#bc0000"),
            ("color(display-p3 0.5 0.25 0.25)", "#893b3e"),
            ("color(display-p3-linear 0.5 0.5 0.5)", "#bcbcbc"),
            ("color(a98-rgb 0.5 0.25 0.25)", "#923e3e"),
            ("color(prophoto-rgb 0.5 0.5 0.5)", "#929292"),
            ("color(xyz 0.472 0.372 0.131)", "#f38854"),
            ("color(xyz-d50 0.482 0.385 0.105)", "#ec8e56"),
            ("color(xyz-d65 0 0.5 0)", "#00f800"),
            ("rgb(255 none 0)", "#ff0000"),
            ("color-mix(in srgb, red 30%, blue)", "#4c00b2"),
            ("color-mix(in display-p3, red 30%, blue)", "#4d08bd"),
            ("color-mix(in a98-rgb, red 30%, blue)", "#4b00b4"),
            ("color-mix(in prophoto-rgb, red 30%, blue)", "#9303c6"),
            ("rgb(from red calc(r / 2) g b)", "#800000"),
            ("color(from red display-p3 r g b)", "#ff0000"),
            ("rgb(calc(100 + 55) 0 0)", "#9b0000"),
            ("color(display-p3 calc(50%) calc(25%) 0.25)", "#893b3e"),
            ("transparent", None),
        ])
        html = '<div style="color:#123456;background-color:transparent;border:1px solid currentcolor">A</div>'
        runs = layout(html.encode(), 320, 100)
        self.assertEqual(fills(runs), [])
        self.assertEqual(borders(runs)[0][4][0][3], "#123456")

    def test_invalid_declarations_ignored(self):
        invalids = [
            "color(rec2020, 0.5, 0, 0)",
            "color(--custom 0.5 0 0)",
            "color(rec2020-linear 0.5 0 0)",
            "color(rec2020 0.5 0)",
            "color(rec2020 0.5 0 0 0)",
            "color(rec2020 calc(10deg) 0 0)",
            "unsupported-color(color(rec2020 0.5 0 0), white)",
            "color-mix(in rec2020, color(--custom 1 0 0), blue)",
            "color(from red --custom r g b)",
        ]
        for bad in invalids:
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))
        html = (
            '<p style="color:#112233;color:color(rec2020, 0.5, 0, 0);'
            'color:unsupported-color(red, blue);background-color:color(rec2020 0.5 0 0)">A</p>'
        )
        runs = layout(html.encode(), 320, 100)
        run = text_run(runs, "A")
        self.assertEqual((run["color"], run["background"]), ("#112233", "#980000"))


if __name__ == "__main__":
    unittest.main()
