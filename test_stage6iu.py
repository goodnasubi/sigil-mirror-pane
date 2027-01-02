"""段6iu　Lab・XYZ 装置値は正規化した表の座標。PCS の符号化とは独立。"""

import unittest

from kagami import LAB_D50, _icc_profile
from test_stage6if import rule
from test_stage6ij import FALLBACK, IDENTITY, lut, neutral
from test_stage6ik import rows
from test_stage6im import b2a
from test_stage6io import IDENT_CURV, curve_set, icc_profile, mab_tag
from test_stage6ip import mba_tag
from test_stage6is import ABS, SCALE, WTPT


SPACES = (b"Lab ", b"XYZ ")
B = curve_set([IDENT_CURV] * 3)
FORWARD = mab_tag(b_curves=B)
BACK = mba_tag(b_curves=B)


class DeviceLutTests(unittest.TestCase):
    def check_vector(self, actual, expected):
        for value, want in zip(actual, expected, strict=True):
            self.assertAlmostEqual(value, want)

    def test_document(self):
        for space in SPACES:
            with self.subTest(space=space):
                css = rule(lut(space=space), "--x")
                self.assertEqual(rows([f"color(--x {v})" for v in (
                    ".5 .5 .5", "50%", "2 -1 0 1", "")], css),
                    ["#bbbcbc", "#bc0000", "#ff0000", FALLBACK])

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
            data = icc_profile(FORWARD, space, b"Lab ", [(b"B2A0", BACK)])
            forward, back = _icc_profile(data)
            values = [.5, 128 / 255, 128 / 255]
            self.check_vector(forward(values), xyz)
            self.check_vector(back(xyz), values)

    def test_xyz_pcs_intent(self):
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

    def test_table_matrix_and_bad_reverse(self):
        matrix = (32768, *IDENTITY[1:])
        data = lut(space=b"XYZ ", matrix=matrix, extra=[(b"B2A0", b2a())])
        forward, back = _icc_profile(data)
        self.check_vector(forward([2, 0, 0]), _icc_profile(lut())[0]([.5, 0, 0]))
        self.check_vector(back([1, .5, .25]), [32768 / 65535, 16384 / 65535, 8192 / 65535])
        with self.assertRaises(ValueError):
            _icc_profile(lut(space=b"Lab ", matrix=matrix))
        for space in SPACES:
            forward, back = _icc_profile(lut(space=space, extra=[(b"B2A0", b2a(outputs=4))]))
            self.assertIsNone(back)
            self.check_vector(forward([0, 0, 0]), [0, 0, 0])
