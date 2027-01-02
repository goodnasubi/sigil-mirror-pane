"""段6ki　版5で、指定 intent の表が無いときの代替。

標準接続条件（_icc_standard_v5）では D2B の順 → A2B の順 → 行列型・GRAY の色材タグ。
A2B は perceptual 0・1・3、relative 1・3・0、absolute 3・1・0、saturation 2・0・1・3。
どの経路も無ければ無効色。標準接続条件でない版5と版6以上は従来どおり。
"""

import unittest

from kagami import _InvalidICC, _icc_profile, layout
from test_stage6il import gray
from test_stage6is import ABS, SCALE, WTPT
from test_stage6ik import FALLBACK, rows
from test_stage6ix import v5
from test_stage6jc import matf
from test_stage6jz import BLACK, VALUES, named
from test_stage6kc import GOOD_RED
from test_stage6kf import build, matrix
from test_stage6kh import lut_only, tagged

PERCEPTUAL, RELATIVE, SATURATION = "perceptual", "relative-colorimetric", "saturation"
INTENTS = (PERCEPTUAL, RELATIVE, ABS, SATURATION)
D65 = (0xf351, 0x10000, 0x116cc)
BROKEN = bytes(60)
ZERO = ((0, 0, 0),) * 3
IDENTITY = ((1, 0, 0), (0, 1, 0), (0, 0, 1))


def level(value):
    """入力に依らず同じ値を返す mpet。どの表が選ばれたかを値で見分ける。"""
    return matf(3, 3, ZERO, (value,) * 3)


def profile(extra, space=b"RGB ", pcs=b"XYZ ", version=5, **header):
    return v5(build(extra, space, pcs), version, **header)


def tables(*numbers, prefix=b"A2B"):
    return [(prefix + str(n).encode(), level((n + 1) / 16)) for n in numbers]


def with_intent(data, intent):
    return named(data).replace("rendering-intent: perceptual", f"rendering-intent: {intent}")


# (持っている表の番号, intent, 選ばれる表の番号)
FORWARD_ORDER = [
    ((1,), PERCEPTUAL, 1), ((3,), PERCEPTUAL, 3), ((1, 3), PERCEPTUAL, 1), ((0, 1, 3), PERCEPTUAL, 0),
    ((3,), RELATIVE, 3), ((0, 3), RELATIVE, 3), ((0,), RELATIVE, 0), ((0, 1, 3), RELATIVE, 1),
    ((0, 1, 3), ABS, 3), ((0, 1), ABS, 1), ((0,), ABS, 0), ((3,), ABS, 3),
    ((1,), SATURATION, 1), ((3,), SATURATION, 3), ((1, 3), SATURATION, 1), ((0, 2), SATURATION, 2),
]
REVERSE_ORDER = [
    ((0, 1, 3), PERCEPTUAL, 0), ((1, 3), PERCEPTUAL, 1), ((3,), PERCEPTUAL, 3),
    ((0, 1, 3), RELATIVE, 1), ((0, 3), RELATIVE, 0), ((3,), RELATIVE, 3),
    ((0, 1, 3), ABS, 3), ((0, 1), ABS, 1), ((0,), ABS, 0),
    ((1,), SATURATION, 1), ((0, 2), SATURATION, 2), ((3,), SATURATION, 3),
]


class Version5IntentTests(unittest.TestCase):
    def check_vector(self, actual, expected):
        for value, want in zip(actual, expected, strict=True):
            self.assertAlmostEqual(value, want, places=6)

    def test_forward_substitution(self):
        for numbers, intent, chosen in FORWARD_ORDER:
            with self.subTest(numbers=numbers, intent=intent):
                data = profile([*tables(*numbers), WTPT])
                value = [(chosen + 1) / 16] * 3
                if intent == ABS:  # absolute はどの番号の表も相対値に媒体白色点を掛ける。
                    value = [v * s for v, s in zip(value, SCALE)]
                elif chosen == 3:  # 代替で選ばれた3番は絶対値なので相対値に直す。
                    value = [v / s for v, s in zip(value, SCALE)]
                self.check_vector(_icc_profile(data, intent)[0]([0.5] * 3), value)

    def test_forward_substitution_lut(self):
        # mft2 の表でも同じ順。CMYK は行列型に代替できないので、選んだ表だけが経路。
        plain = _icc_profile(v5(lut_only(b"A2B1")), RELATIVE)[0]([0] * 4)
        for name, intent in ((b"A2B1", PERCEPTUAL), (b"A2B3", RELATIVE), (b"A2B1", SATURATION)):
            with self.subTest(name=name, intent=intent):
                self.check_vector(_icc_profile(v5(lut_only(name)), intent)[0]([0] * 4), plain)

    def test_reverse_substitution(self):
        for numbers, intent, chosen in REVERSE_ORDER:
            with self.subTest(numbers=numbers, intent=intent):
                data = profile([*tables(0), *tables(*numbers, prefix=b"B2A"), WTPT])
                # 定数の表なので、入力側の倍率は出力に影響しない。
                self.check_vector(_icc_profile(data, intent)[1]((0.25,) * 3), [(chosen + 1) / 16] * 3)

    def test_reverse_number3_input_is_absolute(self):
        data = profile([*tables(0), (b"B2A3", matf(3, 3, IDENTITY)), WTPT])
        xyz = (0.25, 0.25, 0.25)
        absolute = [v * s for v, s in zip(xyz, SCALE)]
        self.check_vector(_icc_profile(data, RELATIVE)[1](xyz), absolute)
        self.check_vector(_icc_profile(data, ABS)[1](absolute), xyz)

    def test_no_forward_path_is_invalid(self):
        cases = {
            "cmyk-a2b2-only": (v5(lut_only(b"A2B2")), (PERCEPTUAL, RELATIVE, ABS)),
            "cmyk-b2a-only": (profile([(b"B2A0", level(0.5))], b"CMYK"), INTENTS),
            "cmyk-b2d-only": (profile([(b"B2D0", matf(3, 4, ((1, 0, 0),) * 4))], b"CMYK"), (RELATIVE,)),
            "cmyk-d2b2-only": (profile([(b"D2B2", matf(4, 3, ((1, 0, 0, 0),) * 3))], b"CMYK"),
                               (RELATIVE,)),
            "cmyk-no-tags": (profile([], b"CMYK"), INTENTS),
            "cmyk-matrix-tags": (v5(matrix(space=b"CMYK")), INTENTS),
            "rgb-lab-matrix-tags": (v5(matrix(pcs=b"Lab ")), INTENTS),
            "matrix-missing-trc": (v5(tagged(matrix(drop=(b"rTRC",)), [(b"A2B2", BROKEN)])),
                                   (PERCEPTUAL, RELATIVE, ABS)),
            "gray-without-ktrc": (v5(gray(tag=b"B2A0", trc=BROKEN)), INTENTS),
        }
        for label, (data, intents) in cases.items():
            for intent in intents:
                with self.subTest(case=label, intent=intent):
                    with self.assertRaises(_InvalidICC):
                        _icc_profile(data, intent)
                    self.assertEqual(rows(VALUES, with_intent(data, intent)), [BLACK, BLACK])

    def test_matrix_and_gray_fallback(self):
        for name in (b"A2B2", b"B2A2", b"B2D2"):
            with self.subTest(name=name):
                data = v5(tagged(matrix(), [(name, level(0.5))]))
                self.assertEqual(rows(VALUES, with_intent(data, RELATIVE)), GOOD_RED)
        direct = ["color(--a .5)"]
        expected = rows(direct, named(v5(gray())))
        self.assertNotIn(expected[0], (FALLBACK, BLACK))
        for name, payload in ((b"A2B2", BROKEN), (b"B2A0", BROKEN), (b"B2D0", matf(3, 1, ((1, 0, 0),)))):
            with self.subTest(gray=name):
                data = v5(gray(extra=[(name, payload)]))
                self.assertEqual(rows(direct, with_intent(data, RELATIVE)), expected)
                self.assertIsNone(_icc_profile(data, RELATIVE)[1])

    def test_fallback_inverse(self):
        # 順方向が行列型でも、順に当たる B2D・B2A があれば行列の逆より優先し、読めなければ持たない。
        for name in (b"B2A0", b"B2A1", b"B2D0"):
            with self.subTest(name=name):
                data = v5(tagged(matrix(), [(name, level(0.5))]))
                self.check_vector(_icc_profile(data, RELATIVE)[1]((0.25,) * 3), [0.5] * 3)
                if name != b"B2D0":  # 形式を確認できない D タグは標準接続条件から外れる。
                    self.assertIsNone(_icc_profile(v5(tagged(matrix(), [(name, BROKEN)])), RELATIVE)[1])
        # 順に当たらない B2A2 は relative の逆変換に影響しない。
        self.assertIsNotNone(_icc_profile(v5(tagged(matrix(), [(b"B2A2", BROKEN)])), RELATIVE)[1])

    def test_deferred_keeps_previous(self):
        cases = {
            # 標準接続条件でない版5と版6以上は従来どおり。
            "d65-matrix-other-a2b": v5(tagged(matrix(), [(b"A2B2", BROKEN)]), illuminant=D65),
            "d65-cmyk-a2b2-only": v5(lut_only(b"A2B2"), illuminant=D65),
            "spectral-cmyk-no-tags": profile([], b"CMYK", spectral=b"rs\x00\x1f"),
            "v6-cmyk-a2b2-only": v5(lut_only(b"A2B2"), 6),
            "v6-matrix-other-a2b": v5(tagged(matrix(), [(b"A2B2", BROKEN)]), 6),
            # 形式を確認できない D タグは標準接続条件から外れる。
            "broken-d-tag": v5(tagged(matrix(), [(b"D2B2", BROKEN)])),
            # 選んだ表の内部不備は、次の表や行列型へ飛ばさない。
            "broken-substitute": v5(tagged(matrix(), [(b"A2B1", BROKEN)])),
            "broken-designated": profile([(b"A2B0", BROKEN), *tables(1)]),
            # 3番を代替に使うのに媒体白色点が読めない。
            "number3-broken-wtpt": profile([*tables(3), (b"wtpt", bytes(20))]),
        }
        for label, data in cases.items():
            with self.subTest(case=label):
                self.assertEqual(rows(VALUES, with_intent(data, PERCEPTUAL)), [FALLBACK, FALLBACK])

    def test_precedence_and_composition(self):
        good = named(v5(tagged(matrix(), [(b"B2A2", BROKEN)])))
        bad = named(profile([], b"CMYK"))
        self.assertEqual(rows(VALUES, bad + good), GOOD_RED)
        self.assertEqual(rows(VALUES, good + bad), [BLACK, BLACK])
        self.assertEqual(rows(VALUES, good + "@layer low{" + bad + "}"), GOOD_RED)
        self.assertEqual(rows([
            "color(--a 1 0 0 / 0)", "color-mix(in srgb, color(--a 1), white)",
            "light-dark(color(--a 1), white)", "rgb(from color(--a 1) r g b)",
        ], bad), [BLACK, "#808080", BLACK, BLACK])
        html = (f"<style>{bad}div{{color:blue;color:color(--a 1)}}"
                "p{border:1px solid currentcolor;background-color:white;"
                "background-color:color(from currentcolor --a r g b)}</style><div><p>A</p></div>")
        row, = [r for r in layout(html.encode(), 320) if r["text"].strip()]
        self.assertEqual((row["color"], row["background"]), (BLACK, BLACK))
        self.assertIn(BLACK, repr(row["borders"]))
        self.assertEqual(rows([
            "light-dark(color(--a 1 0 0), white)", "rgb(from color(--a 1 0 0) r g b)",
            "color-mix(in srgb, color(--a 1 0 0), color(--a 1 0 0))",
        ], good), GOOD_RED[:1] * 3)


if __name__ == "__main__":
    unittest.main()
