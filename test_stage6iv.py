"""段6iv　CMY・Luv・Yxy・YCbCr・HSV・HLS の装置値も正規化した表の座標。PCS の符号化とは独立。"""

import unittest

from kagami import LAB_D50, _icc_profile
from test_stage6if import profile, rule
from test_stage6ij import FALLBACK, IDENTITY, lut, neutral
from test_stage6ik import rows
from test_stage6im import b2a
from test_stage6io import IDENT_CURV, curve_set, icc_profile, mab_tag
from test_stage6ip import mba_tag
from test_stage6is import ABS, SCALE, WTPT


SPACES = (b"CMY ", b"Luv ", b"Yxy ", b"YCbr", b"HSV ", b"HLS ")
B = curve_set([IDENT_CURV] * 3)
# 恒等の B カーブだけの mAB・mBA。PCSXYZ では XYZ = 装置値 × 65535 / 32768 とその逆。
FORWARD = mab_tag(b_curves=B)
BACK = mba_tag(b_curves=B)


class OtherDeviceLutTests(unittest.TestCase):
    def check_vector(self, actual, expected):
        for value, want in zip(actual, expected, strict=True):
            self.assertAlmostEqual(value, want)

    def test_document_forward(self):
        for space in SPACES:
            with self.subTest(space=space):
                css = rule(lut(space=space), "--x")
                self.assertEqual(rows([f"color(--x {v})" for v in (
                    ".5 .5 .5", "0 50% 0", "50%", "2 -1 0 1", "")], css),
                    ["#bbbcbc", "#00bc00", "#bc0000", "#ff0000", FALLBACK])

    def test_document_reverse(self):
        # 順逆が厳密に打ち消し合うので、装置値の中点と成分の並べ替えが直接指定と一致する。
        for space in SPACES:
            with self.subTest(space=space):
                data = icc_profile(FORWARD, space, extra=[(b"B2A0", BACK)])
                css = rule(data, "--x").replace("rendering-intent", "components: a, b, c; rendering-intent")
                got = rows([
                    "color-mix(in --x, color(--x .1 .2 .3), color(--x .3 .2 .1))",
                    "color(--x .2 .2 .2)",
                    "color(from color(--x .1 .2 .3) --x c b a)",
                    "color(--x .3 .2 .1)",
                ], css)
                self.assertNotIn(FALLBACK, got)
                self.assertEqual(got[0], got[1])
                self.assertEqual(got[2], got[3])

    def test_lab_pcs(self):
        # L*=50, a*=b*=0 → 相対輝度 ((50+16)/116)^3。
        xyz = [w * (66 / 116) ** 3 for w in LAB_D50]
        for space in SPACES:
            for wide in (False, True):
                with self.subTest(space=space, wide=wide):
                    data = lut(space=space, pcs=b"Lab ", wide=wide, nodes=neutral(wide),
                               extra=[(b"B2A0", b2a(wide=wide))])
                    forward, back = _icc_profile(data)
                    self.check_vector(forward([.5, 0, 1]), xyz)
                    values = ([32640 / 65535, 32768 / 65535, 32768 / 65535]
                              if wide else [.5, 128 / 255, 128 / 255])
                    self.check_vector(back(xyz), values)
            with self.subTest(space=space, kind="mab"):
                forward, back = _icc_profile(icc_profile(FORWARD, space, b"Lab ", [(b"B2A0", BACK)]))
                values = [.5, 128 / 255, 128 / 255]
                self.check_vector(forward(values), xyz)
                self.check_vector(back(xyz), values)

    def test_intent_and_absolute(self):
        # 0 番は破損。absolute は順逆とも 1 番を選び、XYZ 境界で補正する。
        for space in SPACES:
            with self.subTest(space=space):
                data = icc_profile(bytes(8), space, extra=[
                    (b"A2B1", FORWARD), (b"B2A0", bytes(8)), (b"B2A1", BACK), WTPT])
                forward, back = _icc_profile(data, ABS)
                values = [.125, .25, .375]
                self.check_vector(forward(values), [v * 65535 / 32768 * k for v, k in zip(values, SCALE)])
                self.check_vector(back(SCALE), [32768 / 65535] * 3)
                # 段6kf: perceptual が選ぶ 0 番は規定より短いので無効色。
                self.assertEqual(rows(["color(--test 1 0 0)"], rule(data)), ["#000000"])

    def test_broken_and_mismatched(self):
        matrix = (32768, *IDENTITY[1:])
        for space in SPACES:
            with self.subTest(space=space):
                # 逆表だけの破損は順変換を残す。順表の成分数違いと非恒等の行列は登録しない。
                forward, back = _icc_profile(lut(space=space, extra=[(b"B2A0", b2a(outputs=4))]))
                self.assertIsNone(back)
                self.check_vector(forward([0, 0, 0]), [0, 0, 0])
                # 段6kf: 順表のチャンネル数違いは無効色。
                self.assertEqual(rows(["color(--x 1 0 0)"], rule(lut(space=space, inputs=4), "--x")), ["#000000"])
                self.assertEqual(rows(["color(--x 1 0 0)"], rule(lut(space=space, matrix=matrix), "--x")),
                                 [FALLBACK])

    def test_unsupported(self):
        # 1CLR（主要 CMM 受理）と 規格外署名と版4の LMS は段6kb、LUT を持たない行列型は段6kf で無効色。
        self.assertEqual(rows(["color(--x 1 0 0)"], rule(lut(space=b"1CLR"), "--x")), [FALLBACK])
        for space in (b"MCH3", b"LMS "):
            with self.subTest(space=space):
                self.assertEqual(rows(["color(--x 1 0 0)"], rule(lut(space=space), "--x")), ["#000000"])
        for space in SPACES:
            with self.subTest(space=space, kind="matrix"):
                data = bytearray(profile())
                data[16:20] = space
                self.assertEqual(rows(["color(--x 1 0 0)"], rule(bytes(data), "--x")), ["#000000"])


if __name__ == "__main__":
    unittest.main()
