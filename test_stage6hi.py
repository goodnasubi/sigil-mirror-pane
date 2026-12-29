"""段6hi　絶対 color() の calc() の回帰。

期待値は CSS Color 4 の見本コード（conversions.js）の行列と伝達関数を書き写した独立検算による。
"""

import math
import unittest

from kagami import css_color, layout

_SRGB = ((12831 / 3959, -329 / 214, -1974 / 3959),
         (-851781 / 878810, 1648619 / 878810, 36519 / 878810),
         (705 / 12673, -2585 / 12673, 705 / 667))
_D50_TO_D65 = ((0.955473421488075, -0.02309845494876471, 0.06325924320057072),
               (-0.0283697093338637, 1.0099953980813041, 0.021041441191917323),
               (0.012314014864481998, -0.020507649298898964, 1.330365926242124))
_P3 = ((608311 / 1250200, 189793 / 714400, 198249 / 1000160),
       (35783 / 156275, 247089 / 357200, 198249 / 2500400),
       (0, 32229 / 714400, 5220557 / 5000800))
_A98 = ((573536 / 994567, 263643 / 1420810, 187206 / 994567),
        (591459 / 1989134, 6239551 / 9945670, 374412 / 4972835),
        (53769 / 1989134, 351524 / 4972835, 4929758 / 4972835))
_PROPHOTO = ((0.79776664490064230, 0.13518129740053308, 0.03134773412839220),
             (0.28807482881940130, 0.71183523424187300, 0.00008993693872564),
             (0.0, 0.0, 0.82510460251046020))
_REC2020 = ((63426534 / 99577255, 20160776 / 139408157, 47086771 / 278816314),
            (26158966 / 99577255, 472592308 / 697040785, 8267143 / 139408157),
            (0, 19567812 / 697040785, 295819943 / 278816314))


def _mul(matrix, v):
    return [sum(m * c for m, c in zip(row, v)) for row in matrix]


def _signed(value, f):
    return math.copysign(f(abs(value)), value)


def _srgb_linear(v):
    return _signed(v, lambda a: a / 12.92 if a <= 0.04045 else ((a + 0.055) / 1.055) ** 2.4)


def _gam(v):
    return _signed(v, lambda a: 12.92 * a if a <= 0.0031308 else 1.055 * a ** (1 / 2.4) - 0.055)


def expected(space, c0, c1, c2, alpha=1.0):
    c = (c0, c1, c2)
    if space == "srgb":
        out = c
    else:
        if space == "srgb-linear":
            linear = c
        else:
            if space == "display-p3":
                xyz = _mul(_P3, [_srgb_linear(v) for v in c])
            elif space == "display-p3-linear":
                xyz = _mul(_P3, c)
            elif space == "a98-rgb":
                xyz = _mul(_A98, [_signed(v, lambda a: a ** (563 / 256)) for v in c])
            elif space == "prophoto-rgb":
                lin = [v / 16 if abs(v) <= 16 / 512 else _signed(v, lambda a: a ** 1.8) for v in c]
                xyz = _mul(_D50_TO_D65, _mul(_PROPHOTO, lin))
            elif space == "rec2020":
                xyz = _mul(_REC2020, [_signed(v, lambda a: a ** 2.4) for v in c])
            elif space == "xyz-d50":
                xyz = _mul(_D50_TO_D65, c)
            else:
                xyz = c
            linear = _mul(_SRGB, xyz)
        out = [_gam(v) for v in linear]
    text = "#" + "".join(f"{int(round(255 * min(1, max(0, v)), 9) + 0.5):02x}" for v in out)
    return text if alpha == 1.0 else (text, alpha)


SPACES = ("srgb", "srgb-linear", "display-p3", "display-p3-linear", "a98-rgb", "prophoto-rgb", "rec2020",
          "xyz", "xyz-d50", "xyz-d65")


class AbsoluteColorCalcTests(unittest.TestCase):
    def check(self, cases):
        for value, want in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(value), want)

    def test_stage6hk_calc(self):
        # 段6hk: 旧無効例を、百分率換算・最外層の処理を手計算した式と比較。
        for expr, reference in (
            ("color(srgb calc(0.5 + 10%) 0 0)", "color(srgb .6 0 0)"),
            ("color(srgb calc(1e999) 0 0)", "color(srgb 3.4028234663852886e38 0 0)"),
            ("color(srgb calc(1 / 0) 0 0)", "color(srgb 3.4028234663852886e38 0 0)"),
            ("color(srgb calc(NaN) 0 0)", "color(srgb 0 0 0)"),
            ("color(srgb calc(1e308 * 10) 0 0)", "color(srgb 3.4028234663852886e38 0 0)"),
        ):
            with self.subTest(expr=expr):
                expected = css_color(reference, "#ff0000")
                self.assertIsNotNone(expected)
                self.assertEqual(css_color(expr, "#ff0000"), expected)

    def test_components_in_every_space(self):
        for space in SPACES:
            self.check([
                (f"color({space} calc(100% / 2) calc(0.1 + 0.1) 30%)", expected(space, .5, .2, .3)),
                (f"COLOR({space.upper()} CALC(calc(0.25) * 2) none calc(60%))", expected(space, .5, 0, .6)),
            ])

    def test_alpha(self):
        self.check([
            ("color(srgb 1 0 0 / calc(1 / 2))", ("#ff0000", 0.5)),
            ("color(srgb 1 0 0/calc(20% * 2))", ("#ff0000", 0.4)),
            ("color(srgb 1 0 0 / calc(150%))", "#ff0000"),
            ("color(srgb 1 0 0 / calc(-1))", ("#ff0000", 0.0)),
            ("color(srgb calc(1) 0 0 / none)", ("#ff0000", 0.0)),
        ])

    def test_out_of_range_is_preserved(self):
        self.check([
            ("color(srgb calc(2) calc(-1) 0)", expected("srgb", 2, -1, 0)),
            ("color(display-p3 calc(120%) calc(-0.1) 0)", expected("display-p3", 1.2, -.1, 0)),
            # 起源色・混合入力へは切り詰めずに渡す。
            ("rgb(from color(srgb calc(2) 0 0) calc(r / 2) g b)", "#ff0000"),
            ("color(from color(srgb calc(2) 0 0) srgb calc(r / 2) g b)", "#ff0000"),
            ("color(from color(xyz-d50 calc(-0.2) 0 0) xyz-d50 calc(x + 0.4) y z)", expected("xyz-d50", .2, 0, 0)),
            ("color-mix(in srgb-linear, color(srgb-linear calc(2) 0 0), black)", expected("srgb-linear", 1, 0, 0)),
        ])

    def test_as_input_of_other_syntax(self):
        calc = "color(display-p3 calc(50%) calc(0.1 + 0.1) 0.3 / calc(80%))"
        plain = "color(display-p3 0.5 0.2 0.3 / 0.8)"
        for wrap in (
            "color-mix(in oklab, {}, red)", "color-mix(in srgb, {}, blue 25%)", "color-mix(in lch, {}, red, blue)",
            "color-mix(in display-p3, color-mix(in xyz, {}, white), red)", "rgb(from {} r g b)",
            "oklch(from {} l c h)", "color(from {} a98-rgb r g b)",
        ):
            with self.subTest(wrap=wrap):
                self.assertEqual(css_color(wrap.format(calc)), css_color(wrap.format(plain)))
        # 欠落は欠落のまま、color-mix() で相手の成分を引き継ぐ。
        self.check([
            ("color-mix(in srgb, color(srgb calc(1) none 0), color(srgb 1 1 0))", "#ffff00"),
        ])

    def test_compositing(self):
        table = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:{}">A</td><td style="background-color:{}">B</td>'
            '<td style="color:{};border:1px solid {}">C</td></tr></table>'
        )
        repro = table.format(
            "color(display-p3 calc(100% / 2) 0 0)", "color(srgb calc(1) 0 0 / calc(1 / 2))",
            "color(xyz-d50 calc(0.1 + 0.1) 0.2 0.3)", "color(rec2020 calc(75%) calc(0%) calc(0))")
        ref = table.format("color(display-p3 .5 0 0)", "rgba(255,0,0,0.5)",
                           "color(xyz-d50 0.2 0.2 0.3)", "color(rec2020 0.75 0 0)")
        self.assertEqual(layout(repro.encode(), 320, 100), layout(ref.encode(), 320, 100))
        composite = (
            '<table style="background-color:yellow"><col style="background-color:{}">'
            '<tr><td style="background-color:{};opacity:.5">A</td></tr></table>'
        )
        self.assertEqual(
            layout(composite.format("color(srgb 0 0 calc(1))", "color(srgb 1 0 0 / calc(40%))").encode(), 320, 100),
            layout(composite.format("blue", "rgba(255,0,0,0.4)").encode(), 320, 100))

    def test_limits(self):
        self.assertIsNotNone(css_color(f"color(srgb {'calc(' * 9}1{')' * 9} 0 0)"))
        self.assertIsNone(css_color(f"color(srgb {'calc(' * 10}1{')' * 10} 0 0)"))
        self.assertIsNotNone(css_color(f"color(srgb calc({'1 + ' * 31}1) 0 0)"))
        self.assertIsNone(css_color(f"color(srgb calc({'1 + ' * 32}1) 0 0)"))
        value = "color(srgb calc(1) 0 0)"
        for _ in range(8):
            value = f"color(from {value} srgb r g b)"
        self.assertEqual(css_color(value), "#ff0000")
        for _ in range(3000):
            value = f"color(from {value} srgb r g b)"
        self.assertIsNone(css_color(value))

    def test_invalid_declarations_ignored(self):
        for bad in (
            "color(srgb r g b)", "color(srgb calc(r) 0 0)", "color(xyz calc(x) 0 0)", "color(srgb 0 0 0 / calc(alpha))",
            "color(srgb, 1, 0, 0)", "color(srgb calc(1), 0, 0)", "color(--x calc(1) 0 0)", "color(foo calc(1) 0 0)",
            "color(calc(1) 0 0)", "color(srgb calc(1) 0)", "color(srgb calc(1) 0 0 0)",
            "color(srgb calc(1) 0 0 /)", "color(srgb calc(1) 0 0 / calc(1) calc(1))", "color(srgb calc(1) 0 0 / 1 / 1)",
            "color(srgb calc(1deg) 0 0)", "color(srgb 0 0 0 / calc(1deg))",
            "color(srgb calc(1px) 0 0)",
            "color(srgb calc(1 0 0)",
            "color(srgb calc(1)) 0 0)", "color(srgb calc() 0 0)", "color(srgb progress(1, 0, 1) 0 0)",
            "unsupported-color(color(srgb calc(1) 0 0), red)",
        ):
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))
        html = '<p style="background-color:red;background-color:color(srgb calc(1px) 0 0)">A</p>'
        self.assertEqual(layout(html.encode(), 320, 100),
                         layout(b'<p style="background-color:red">A</p>', 320, 100))

    def test_existing_syntaxes_unchanged(self):
        self.check([
            ("color(srgb 50% none 0)", "#800000"),
            ("color(display-p3 .5 0 0)", expected("display-p3", .5, 0, 0)),
            ("color(from red srgb calc(r) g b)", "#ff0000"),
            ("rgb(calc(255) 0 0)", "#ff0000"),
            ("hsl(calc(120) 100% 50%)", "#00ff00"),
            ("lch(calc(50) 0 0)", css_color("lch(50 0 0)")),
            ("oklch(calc(0.5) 0 0)", css_color("oklch(0.5 0 0)")),
            ("currentcolor", None),
        ])


if __name__ == "__main__":
    unittest.main()
