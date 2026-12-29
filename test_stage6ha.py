"""段6ha　color() の相対色構文（from …）の回帰。

期待値は CSS Color 4 §19 の定義式（独立に記述した行列・伝達関数）による検算と一致する。
"""

import math
import unittest

from kagami import CurrentColorMix, css_color, layout


def _srgb_lin(c):
    a = abs(c)
    v = a / 12.92 if a <= 0.04045 else ((a + 0.055) / 1.055) ** 2.4
    return math.copysign(v, c)


def _srgb_gam(c):
    a = abs(c)
    v = 12.92 * a if a <= 0.0031308 else 1.055 * (a ** (1.0 / 2.4)) - 0.055
    return math.copysign(v, c)


def _mat_mul(mat, vec):
    return tuple(sum(a * b for a, b in zip(row, vec)) for row in mat)


def _rgb_to_hex(rgb):
    return "#" + "".join(f"{max(0, min(255, int(round(max(0.0, min(1.0, c)) * 255, 9) + 0.5))):02x}" for c in rgb)


# CSS Color 4 §19 の有理数行列（独立検算用）
_LIN_SRGB_TO_XYZ65 = (
    (506752 / 1228815, 87881 / 245763, 12673 / 70218),
    (87098 / 409605, 175762 / 245763, 12673 / 175545),
    (7918 / 409605, 87881 / 737289, 1001167 / 1053270),
)
_XYZ65_TO_LIN_SRGB = (
    (12831 / 3959, -329 / 214, -1974 / 3959),
    (-851781 / 878810, 1648619 / 878810, 36519 / 878810),
    (705 / 12673, -2585 / 12673, 705 / 667),
)
_LIN_P3_TO_XYZ65 = (
    (608311 / 1250200, 189793 / 714400, 198249 / 1000160),
    (35783 / 156275, 247089 / 357200, 198249 / 2500400),
    (0.0, 32229 / 714400, 5220557 / 5000800),
)
_XYZ65_TO_LIN_P3 = (
    (446124 / 178915, -333277 / 357830, -72051 / 178915),
    (-14852 / 17905, 63121 / 35810, 423 / 17905),
    (11844 / 330415, -50337 / 660830, 316169 / 330415),
)
_D65_TO_D50 = (
    (1.0479298208405488, 0.022946793341019088, -0.05019222954313557),
    (0.029627815688159344, 0.990434484573249, -0.01707382502938514),
    (-0.009243058152591178, 0.015055144896577895, 0.7518742899580008),
)
_D50_TO_D65 = (
    (0.9554734527042182, -0.023098536874261423, 0.0632593086610217),
    (-0.028369706963208136, 1.0099954580058226, 0.021041398966943008),
    (0.012314001688319899, -0.020507696433477912, 1.3303659366080753),
)


def srgb_to_xyz65(r, g, b):
    return _mat_mul(_LIN_SRGB_TO_XYZ65, (_srgb_lin(r), _srgb_lin(g), _srgb_lin(b)))


def xyz65_to_hex(x, y, z):
    lin = _mat_mul(_XYZ65_TO_LIN_SRGB, (x, y, z))
    return _rgb_to_hex(tuple(_srgb_gam(c) for c in lin))


def srgb_to_p3(r, g, b):
    lin_p3 = _mat_mul(_XYZ65_TO_LIN_P3, srgb_to_xyz65(r, g, b))
    return tuple(_srgb_gam(c) for c in lin_p3)


def p3_to_hex(r, g, b):
    xyz = _mat_mul(_LIN_P3_TO_XYZ65, (_srgb_lin(r), _srgb_lin(g), _srgb_lin(b)))
    return xyz65_to_hex(*xyz)


def srgb_to_xyz50(r, g, b):
    return _mat_mul(_D65_TO_D50, srgb_to_xyz65(r, g, b))


def xyz50_to_hex(x, y, z):
    return xyz65_to_hex(*_mat_mul(_D50_TO_D65, (x, y, z)))


def mix(space, first, second):
    return f"color-mix(in {space}, {first}, {second})"


class RelativeColorFuncTests(unittest.TestCase):
    def check(self, cases):
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(value), expected)

    def test_stage6hk_calc(self):
        # 段6hk: 旧無効例を、百分率換算・最外層の処理を手計算した式と比較。
        for expr, reference in (
            ("color(from red srgb calc(r + 10%) g b)", "color(from red srgb 1.1 g b)"),
            ("color(from red xyz calc(x + 10%) y z)", "color(from red xyz calc(x + .1) y z)"),
            ("color(from red srgb calc(r / 0) g b)", "color(from red srgb 3.4028234663852886e38 g b)"),
            ("color(from currentcolor srgb calc(r / 0) g b)", "color(from currentcolor srgb 3.4028234663852886e38 g b)"),
            ("color(from red srgb calc(1e400) g b)", "color(from red srgb 3.4028234663852886e38 g b)"),
            ("color(from color(srgb-linear 1e308 0 0) srgb-linear calc(r * 2) g b)", "color(from color(srgb-linear 1e308 0 0) srgb-linear 3.4028234663852886e38 g b)"),
        ):
            with self.subTest(expr=expr):
                expected = css_color(reference, "#ff0000")
                self.assertIsNotNone(expected)
                self.assertEqual(css_color(expr, "#ff0000"), expected)

    def test_keywords_and_spaces_match_independent_values(self):
        pr, pg, pb = srgb_to_p3(1.0, 0.5, 0.25)
        x65, y65, z65 = srgb_to_xyz65(1.0, 0.5, 0.25)
        x50, y50, z50 = srgb_to_xyz50(1.0, 0.5, 0.25)
        self.check([
            # 基本・大文字小文字
            ("color(from red srgb r g b)", "#ff0000"),
            ("COLOR(FROM RED SRGB R G B)", "#ff0000"),
            ("color(from rgb(255 0 0) srgb calc(r / 2) g b)", "#800000"),
            ("color(from #ff8040 srgb b g r)", "#4080ff"),
            ("color(from red srgb r calc(alpha / 2) b)", "#ff8000"),
            # 全定義済み色空間の往復と演算
            ("color(from red srgb-linear r g b)", "#ff0000"),
            ("color(from color(srgb 0.5 0.5 0.5) srgb-linear calc(r * 2) g b)",
             _rgb_to_hex((_srgb_gam(_srgb_lin(0.5) * 2), 0.5, 0.5))),
            ("color(from color(srgb 1 0.5 0.25) display-p3 calc(r * 0.8) g b)",
             p3_to_hex(pr * 0.8, pg, pb)),
            ("color(from red display-p3-linear r g b)", "#ff0000"),
            ("color(from red a98-rgb r g b)", "#ff0000"),
            ("color(from red prophoto-rgb r g b)", "#ff0000"),
            ("color(from red rec2020 r g b)", "#ff0000"),
            # XYZ 系空間の x・y・z キーワード（単独・対応しない位置・calc() 内）
            ("color(from red xyz x y z)", "#ff0000"),
            ("COLOR(FROM RED XYZ-D65 X Y Z)", "#ff0000"),
            ("color(from red xyz-d50 x y z)", "#ff0000"),
            ("color(from color(srgb 1 0.5 0.25) xyz calc(x * 0.8) y z)",
             xyz65_to_hex(x65 * 0.8, y65, z65)),
            ("color(from color(srgb 1 0.5 0.25) xyz-d65 z y x)",
             xyz65_to_hex(z65, y65, x65)),
            ("color(from color(srgb 1 0.5 0.25) xyz-d50 calc(x * 0.8) y z)",
             xyz50_to_hex(x50 * 0.8, y50, z50)),
            # 数値・百分率（100% = 1.0）・calc() 内の百分率
            ("color(from red srgb 50% 25% 100%)", "#8040ff"),
            ("color(from red srgb calc(50%) calc(25% * 2) 0.25)", "#808040"),
            ("color(from red xyz 50% 50% 50%)", xyz65_to_hex(0.5, 0.5, 0.5)),
        ])

    def test_alpha(self):
        self.check([
            # アルファ省略時は起源色のアルファを引き継ぐ（絶対 color() の既定 1 とは異なる）。
            ("color(from color(display-p3 1 0 0 / 0.5) display-p3 r g b)", ("#ff0000", 0.5)),
            ("color(from rgb(255 0 0 / .5) srgb r g b)", ("#ff0000", 0.5)),
            ("color(from rgb(255 0 0 / .5) srgb r g b / alpha)", ("#ff0000", 0.5)),
            ("color(from rgb(255 0 0 / .5) srgb r g b / calc(alpha * 0.5))", ("#ff0000", 0.25)),
            ("color(from blue srgb r g b / 50%)", ("#0000ff", 0.5)),
            ("color(from blue srgb r g b / 0.25)", ("#0000ff", 0.25)),
            ("color(from red srgb r g b / calc(alpha * 3))", "#ff0000"),
            ("color(from red srgb r g b / calc(alpha - 2))", ("#ff0000", 0.0)),
            ("color(from red srgb r g b / none)", ("#ff0000", 0.0)),
            ("color(from color(srgb 0.5 0 0) srgb 1 0 0 / r)", ("#ff0000", 0.5)),
            ("color(from transparent srgb r g b)", ("#000000", 0.0)),
        ])

    def test_origin_colors_and_as_input(self):
        for origin in (
            "blue", "#0000ff", "#00f", "rgb(0 0 255)", "hsl(240 100% 50%)", "hwb(240 0% 0%)",
            "color(srgb 0 0 1)", "color-mix(in srgb, blue, blue)",
            "rgb(from blue r g b)", "hsl(from blue h s l)", "hwb(from blue h w b)",
            "lab(from blue l a b)", "lch(from blue l c h)", "oklab(from blue l a b)",
            "oklch(from blue l c h)", "color(from color(from blue srgb r g b) srgb r g b)",
        ):
            with self.subTest(origin=origin):
                self.assertEqual(css_color(f"color(from {origin} srgb r g calc(b * 0.5))"), "#000080")
        for origin in ("lab(100% 0 0)", "lch(100% 0 0)", "oklab(100% 0 0)", "oklch(100% 0 0)"):
            with self.subTest(origin=origin):
                self.assertEqual(css_color(f"color(from {origin} srgb calc(r * 0.5) calc(g * 0.5) calc(b * 0.5))"), "#808080")
        # display-p3 の純青は sRGB 変換で B > 1 となり、切り詰め前の値で計算される。
        p3_blue_srgb = tuple(
            _srgb_gam(c) for c in _mat_mul(_XYZ65_TO_LIN_SRGB, _mat_mul(_LIN_P3_TO_XYZ65, (0.0, 0.0, 1.0)))
        )
        self.assertEqual(
            css_color("color(from color(display-p3 0 0 1) srgb r g calc(b * 0.5))"),
            _rgb_to_hex((p3_blue_srgb[0], p3_blue_srgb[1], p3_blue_srgb[2] * 0.5)),
        )
        inner = "color(from red srgb r g b)"
        self.check([
            (mix("srgb", inner, "blue"), "#800080"),
            (mix("oklch", inner, "blue"), css_color(mix("oklch", "red", "blue"))),
            (mix("srgb", mix("srgb", inner, "blue"), "white"), "#bf80bf"),
            (f"color-mix(in srgb, {inner}, lime, blue)", css_color("color-mix(in srgb, red, lime, blue)")),
            (f"rgb(from {inner} r g b)", "#ff0000"),
            (f"hsl(from {inner} h s l)", "#ff0000"),
            (f"hwb(from {inner} h w b)", "#ff0000"),
            (f"lab(from {inner} l a b)", "#ff0000"),
            (f"lch(from {inner} l c h)", "#ff0000"),
            (f"oklab(from {inner} l a b)", "#ff0000"),
            (f"oklch(from {inner} l c h)", "#ff0000"),
            (f"color(from {inner} xyz x y z)", "#ff0000"),
        ])

    def test_missing_components_and_alpha(self):
        self.check([
            # 単独参照は欠落のまま、calc() 内は 0。直接描画時は 0。
            ("color(from color(srgb none 0.5 0.25) srgb r g b)", "#008040"),
            ("color(from color(srgb none 0.5 0.25) srgb calc(r + 0.5) g b)", "#808040"),
            # color-mix() では単独参照で保った欠落成分が相手から補完される。
            (mix("srgb", "color(from color(srgb none 0.5 0.25) srgb r g b)", "color(srgb 1 0.5 0.25)"), "#ff8040"),
            # XYZ の欠落成分も同様。
            ("color(from color(xyz none 0.5 0.25) xyz x y z)", xyz65_to_hex(0.0, 0.5, 0.25)),
            ("color(from color(xyz none 0.5 0.25) xyz calc(x + 0.5) y z)", xyz65_to_hex(0.5, 0.5, 0.25)),
            (mix("xyz", "color(from color(xyz none 0.5 0.25) xyz x y z)", "color(xyz 0.5 0.5 0.25)"),
             xyz65_to_hex(0.5, 0.5, 0.25)),
            # 欠落アルファは省略・/ alpha で引き継ぎ、calc() 内では 0、color-mix() では相手から補完。
            ("color(from color(srgb 1 0 0 / none) srgb r g b)", ("#ff0000", 0.0)),
            ("color(from color(srgb 1 0 0 / none) srgb r g b / alpha)", ("#ff0000", 0.0)),
            ("color(from color(srgb 1 0 0 / none) srgb r g b / calc(alpha + 0.5))", ("#ff0000", 0.5)),
            (mix("srgb", "color(from color(srgb 1 0 0 / none) srgb r g b)", "color(srgb 0 0 1 / 0.5)"),
             ("#800080", 0.5)),
            # 異空間の類似成分（RGB ↔ XYZ）で欠落が引き継がれる。
            ("color(from color(srgb none none none) display-p3 r g b)", "#000000"),
            (mix("display-p3", "color(from color(srgb none 0.5 0.25) display-p3 r g b)", "color(display-p3 1 0.5 0.25)"),
             css_color(mix("display-p3", "color(srgb none 0.5 0.25)", "color(display-p3 1 0.5 0.25)"))),
        ])

    def test_out_of_range_and_computed_values(self):
        self.check([
            # 直接描画時のみ sRGB へ変換後に [0, 1] へ切り詰める。
            ("color(from red srgb 1.5 -0.2 0)", "#ff0000"),
            ("color(from red srgb-linear 2 -1 0)", "#ff0000"),
            ("color(from red display-p3 1.5 -0.5 0)", "#ff0000"),
            # 入れ子の起源色・color-mix() 入力では範囲外の計算値を切り詰めずに保持する。
            ("color(from color(from red srgb 1.5 -0.2 0) srgb calc(r - 1) calc(g + 0.5) b)",
             _rgb_to_hex((0.5, 0.3, 0.0))),
            (mix("srgb", "color(from red srgb 1.5 -0.2 0)", "color(srgb 0.5 0.2 0)"), "#ff0000"),
            ("color(from color(from red srgb-linear 2 0 0) srgb-linear calc(r / 4) g b)",
             css_color("color(srgb-linear 0.5 0 0)")),
            ("color(from color(from red display-p3 1.5 0 0) display-p3 calc(r - 1) g b)",
             css_color("color(display-p3 0.5 0 0)")),
            ("color(from color(from red xyz 2 0 0) xyz calc(x / 4) y z)",
             xyz65_to_hex(0.5, 0.0, 0.0)),
        ])

    def test_currentcolor_and_compositing(self):
        self.assertEqual(css_color("color(from currentcolor srgb r g b)"),
                         CurrentColorMix("color(from currentcolor srgb r g b)"))
        self.assertEqual(css_color("color(from currentcolor srgb r g b)", "#336699"), "#336699")
        table = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:{}">A</td><td style="background-color:{}">B</td>'
            '<td style="background-color:{};color:{};border:1px solid {}">C</td></tr></table>'
        )
        repro = table.format(
            "color(from red srgb r g b)",
            "color(from rgb(255 0 0) srgb calc(r / 2) g b)",
            "color(from color(display-p3 1 0 0 / 0.5) display-p3 r g b)",
            "color(from blue srgb r g b / 50%)",
            "color(from currentcolor srgb r g b)",
        )
        ref = table.format("red", "#800000", "rgba(255,0,0,0.5)", "rgba(0,0,255,0.5)", "rgba(0,0,255,0.5)")
        self.assertEqual(layout(repro.encode(), 320, 100), layout(ref.encode(), 320, 100))
        # color 自身に書いた currentcolor は継承値で解決する。
        inherited = '<div style="color:#336699"><p style="color:{}">A</p></div>'
        self.assertEqual(
            layout(inherited.format("color(from currentcolor srgb r g b / 50%)").encode(), 320, 100),
            layout(inherited.format("rgba(51,102,153,0.5)").encode(), 320, 100),
        )
        # opacity 併用と表列背景との合成。
        composite = (
            '<table style="background-color:yellow"><col style="background-color:{}">'
            '<tr><td style="background-color:{};opacity:.5">A</td></tr></table>'
        )
        self.assertEqual(
            layout(composite.format("color(from blue srgb r g b)", "color(from red srgb r g b / 40%)").encode(), 320, 100),
            layout(composite.format("blue", "rgba(255,0,0,0.4)").encode(), 320, 100),
        )

    def test_depth_limits(self):
        value = "red"
        for _ in range(8):
            value = f"color(from {value} srgb r g b)"
        self.assertEqual(css_color(value), "#ff0000")
        self.assertIsNone(css_color(f"color(from {value} srgb r g b)"))
        deep = value
        for _ in range(3000):
            deep = f"color(from {deep} srgb r g b)"
        self.assertIsNone(css_color(deep))
        mix7 = "red"
        for _ in range(7):
            mix7 = f"color-mix(in srgb, {mix7}, red)"
        self.assertEqual(css_color(f"color(from {mix7} srgb r g b)"), "#ff0000")
        mix8 = f"color-mix(in srgb, {mix7}, red)"
        self.assertIsNone(css_color(f"color(from {mix8} srgb r g b)"))
        # calc() は MAX_CALC_DEPTH = 8（外側の calc( の内側に8段まで）。
        self.assertIsNotNone(css_color(f"color(from red srgb {'calc(' * 9}r{')' * 9} g b)"))
        self.assertIsNone(css_color(f"color(from red srgb {'calc(' * 10}r{')' * 10} g b)"))

    def test_invalid_declarations_ignored(self):
        for bad in (
            "color(from)",
            "color(from red)",
            "color(from red srgb)",
            "color(from red srgb r g)",
            "color(from red srgb r g b b)",
            "color(from red unknown r g b)",
            "color(from red --custom r g b)",
            "color(srgb r g b)",
            "color(xyz x y z)",
            # 出力空間に無い成分キーワード
            "color(from red srgb x y z)",
            "color(from red display-p3 x y z)",
            "color(from red srgb-linear x y z)",
            "color(from red xyz r g b)",
            "color(from red xyz-d50 r g b)",
            "color(from red xyz-d65 r g b)",
            "color(from red srgb l g b)",
            "color(from red srgb r c b)",
            "color(from red srgb r g h)",
            "color(from red srgb w g b)",
            # カンマ区切り・スラッシュ不正
            "color(from red, srgb, r, g, b)",
            "color(from red srgb r, g, b)",
            "color(from red srgb r g b /)",
            "color(from red srgb r g b / 1 1)",
            "color(from red srgb r g b / 1 / 1)",
            # calc() の型混在・単位・非有限値・括弧不整合
            "color(from red srgb 1e999 g b)",
            "color(from red srgb NaN g b)",
            "color(from red srgb 10deg g b)",
            "color(from red srgb 1px g b)",
            "color(from red srgb calc(r g b)",
            # 不正起源色・未対応構文・変換オーバーフロー
            "color(from notacolor srgb r g b)",
            "color(from unsupported-color(red, blue) srgb r g b)",
            "color(from color(--custom 1 0 0) srgb r g b)",
            "color(from color(srgb 1e200 0 0) display-p3 r g b)",
            "color(from color(srgb 1e200 0 0) srgb-linear r g b)",
            "unsupported-color(red, blue)",
        ):
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))
        html = '<p style="background-color:red;background-color:color(from red srgb x y z)">A</p>'
        self.assertEqual(layout(html.encode(), 320, 100),
                         layout(b'<p style="background-color:red">A</p>', 320, 100))

    def test_existing_syntaxes_unchanged(self):
        self.check([
            ("red", "#ff0000"),
            ("#112233", "#112233"),
            ("rgb(255 0 0 / 50%)", ("#ff0000", 0.5)),
            ("hsl(120 100% 50%)", "#00ff00"),
            ("hwb(240 0% 0%)", "#0000ff"),
            ("lab(100% 0 0)", "#ffffff"),
            ("lch(0% 0 0)", "#000000"),
            ("oklab(100% 0 0)", "#ffffff"),
            ("oklch(0% 0 0)", "#000000"),
            ("color(srgb 1 0 0)", "#ff0000"),
            ("color(srgb-linear 0.5 0.5 0.5)", "#bcbcbc"),
            ("color(display-p3 0.5 0.25 0.25)", "#893b3e"),
            ("color(display-p3-linear 1 0 0)", "#ff0000"),
            ("color(a98-rgb 0.5 0.25 0.25)", "#923e3e"),
            ("color(prophoto-rgb 0.5 0.5 0.5)", "#929292"),
            ("color(rec2020 0.5 0.25 0.25)", "#932333"),
            ("color(xyz 0.95047 1 1.08883)", "#ffffff"),
            ("color(xyz-d50 0.96430 1 0.82510)", "#ffffff"),
            ("color(xyz-d65 0.95047 1 1.08883)", "#ffffff"),
            ("color(srgb none 1 0)", "#00ff00"),
            ("color-mix(in srgb, red, blue)", "#800080"),
            ("color-mix(in srgb, red, lime, blue)", "#555555"),
            ("rgb(from red r g b)", "#ff0000"),
            ("hsl(from red h s l)", "#ff0000"),
            ("hwb(from red h w b)", "#ff0000"),
            ("lab(from red l a b)", "#ff0000"),
            ("lch(from red l c h)", "#ff0000"),
            ("oklab(from red l a b)", "#ff0000"),
            ("oklch(from red l c h)", "#ff0000"),
            ("transparent", None),
            ("currentcolor", None),
        ])


if __name__ == "__main__":
    unittest.main()
