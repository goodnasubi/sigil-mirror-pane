"""段6jc　mpet 内の matf 1 個の A2B・B2A を持つ版5 ICC。

出力は行列（行優先）× 入力 + 定数。PCS は符号化しない XYZ D50 または L*a*b* の実数値。
期待値は手計算できる2進の小数を使う。
"""

import struct
import unittest

from kagami import LAB_D50, _icc_profile, _lab_to_xyz50
from test_stage6if import rule
from test_stage6ij import FALLBACK, lut
from test_stage6ik import rows
from test_stage6io import icc_profile
from test_stage6ip import with_components
from test_stage6is import ABS, SCALE, WTPT
from test_stage6iw import b2a_passthrough
from test_stage6ix import v5
from test_stage6iy import ncsig
from test_stage6ja import pcc


def matf(inputs, outputs, matrix, constants=()):
    values = (*(v for row in matrix for v in row), *constants)
    element = struct.pack(f">4sIHH{len(values)}f", b"matf", 0, inputs, outputs, *values)
    return struct.pack(">4sIHHIII", b"mpet", 0, inputs, outputs, 1, 24, len(element)) + element


def profile(a2b0=None, space=b"RGB ", pcs=b"XYZ ", extra=()):
    return v5(icc_profile(a2b0 or matf(3, 3, FORWARD), space, pcs, extra))


# 装置値 (x, x, x) が D50 の明るさ x の灰色になる行列。
WHITE = ((LAB_D50[0], 0, 0), (0, 1, 0), (0, 0, LAB_D50[2]))
FORWARD = ((0.5, 0.25, 0), (0, 0.5, 0.25), (0.25, 0, 0.5))
OFFSET = (0.125, 0, 0.0625)
BACKWARD = ((2, 0, 0), (0, 1, -1), (0, 0, 4))
BACK_OFFSET = (0, 0.5, -0.25)


class MpetMatrixTests(unittest.TestCase):
    def check_vector(self, actual, expected, places=7):
        for value, want in zip(actual, expected, strict=True):
            self.assertAlmostEqual(value, want, places=places)

    def rejected(self, data, intent="relative-colorimetric"):
        with self.assertRaises(ValueError):
            _icc_profile(data, intent)

    def test_minimal_reproduction(self):
        css = rule(profile(matf(3, 3, WHITE)), "--mpet")
        self.assertEqual(rows(["color(--mpet 0.5 0.5 0.5)", "color(--mpet 0.25 0.25 0.25)"], css),
                         ["#bcbcbc", "#898989"])

    def test_both_directions(self):
        data = profile(matf(3, 3, FORWARD, OFFSET),
                       extra=[(b"B2A0", matf(3, 3, BACKWARD, BACK_OFFSET))])
        forward, back = _icc_profile(data)
        self.check_vector(forward([1, 0.5, 0.25]), [0.75, 0.3125, 0.4375])
        self.check_vector(back((0.25, 0.5, 0.25)), [0.5, 0.75, 0.75])
        # 装置の成分は入力も逆変換の出力も 0〜1 に収める。
        self.check_vector(forward([2, -1, 0]), [0.625, 0, 0.3125])
        self.check_vector(back((1, 0, 1)), [1, 0, 1])
        for value in (float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                back((value, 0, 0))

    def test_without_constants(self):
        data = profile(extra=[(b"B2A0", matf(3, 3, BACKWARD))])
        forward, back = _icc_profile(data)
        self.check_vector(forward([1, 0.5, 0.25]), [0.625, 0.3125, 0.375])
        self.check_vector(back((0.25, 0.5, 0.25)), [0.5, 0.25, 1])

    def test_device_channels(self):
        for space, n in [(b"GRAY", 1), (b"CMYK", 4), (b"LMS ", 3), (ncsig(2), 2),
                         (b"CCLR", 12), (ncsig(12), 12)]:
            with self.subTest(space=space):
                # 第 i 成分の寄与を 2^-(i+1) にして順序を区別する。逆表の第 j 出力は PCS の X / 2^j。
                a2b = matf(n, 3, [[2 ** -(i + 1) for i in range(n)]] * 3)
                b2a = matf(3, n, [[2 ** -j, 0, 0] for j in range(n)])
                forward, back = _icc_profile(profile(a2b, space, extra=[(b"B2A0", b2a)]))
                self.assertEqual(forward.channels, n)
                for i in range(n):
                    device = [int(k == i) for k in range(n)]
                    self.check_vector(forward(device), [2 ** -(i + 1)] * 3)
                self.check_vector(back((0.5, 0, 0)), [0.5 * 2 ** -j for j in range(n)])
        for space in (b"DCLR", ncsig(13)):
            self.rejected(profile(matf(13, 3, [[0] * 13] * 3), space))

    def test_pcs_lab(self):
        # A2B は L*・a*・b* の実数値をそのまま出す。
        a2b = matf(3, 3, ((100, 0, 0), (0, 256, 0), (0, 0, 256)), (0, -128, -128))
        b2a = matf(3, 3, ((1 / 128, 0, 0), (0, 1 / 256, 0), (0, 0, 1 / 256)), (0, 0.5, 0.5))
        forward, back = _icc_profile(profile(a2b, pcs=b"Lab ", extra=[(b"B2A0", b2a)]))
        self.check_vector(forward([0.5, 0.75, 0.25]), _lab_to_xyz50(50, 64, -64))
        self.check_vector(back(_lab_to_xyz50(64, 64, -64)), [0.5, 0.75, 0.25])
        self.check_vector(back(LAB_D50), [100 / 128, 0.5, 0.5])

    def test_intent_selection_and_white(self):
        def gray(level):
            return matf(3, 3, ((0, 0, 0),) * 3, (level,) * 3)

        data = profile(gray(0.125), extra=[
            (b"A2B1", gray(0.25)), (b"A2B2", gray(0.5)),
            (b"B2A0", gray(0.125)), (b"B2A1", gray(0.25)), (b"B2A2", gray(0.5)), WTPT])
        for intent, level in [("perceptual", 0.125), ("relative-colorimetric", 0.25),
                              ("saturation", 0.5)]:
            forward, back = _icc_profile(data, intent)
            self.check_vector(forward([0, 0, 0]), [level] * 3)
            self.check_vector(back((0, 0, 0)), [level] * 3)
        forward, _ = _icc_profile(data, ABS)
        self.check_vector(forward([0, 0, 0]), [0.25 * s for s in SCALE])
        # absolute の逆変換は媒体白色点で割ってから行列に渡す。
        data = profile(extra=[WTPT, (b"B2A0", matf(3, 3, ((1, 0, 0), (0, 1, 0), (0, 0, 1))))])
        _, back = _icc_profile(data, ABS)
        self.check_vector(back([0.25 * s for s in SCALE]), [0.25] * 3)

    def test_absolute_specific_tags(self):
        good = matf(3, 3, FORWARD)
        for intent in ("perceptual", "relative-colorimetric", "saturation", ABS):
            self.rejected(profile(extra=[(b"A2B3", good)]), intent)
            forward, back = _icc_profile(
                profile(extra=[(b"B2A0", good), (b"B2A3", good)]), intent)
            self.assertIsNotNone(forward)
            self.assertIsNone(back)

    def test_mixed_with_lut(self):
        # 版5の mft2 順表と mpet 逆表。版2は従来どおり順方向だけ。
        table = lut(extra=[(b"B2A0", matf(3, 3, BACKWARD, BACK_OFFSET))])
        self.assertIsNone(_icc_profile(table)[1])
        _, back = _icc_profile(v5(table))
        self.check_vector(back((0.25, 0.5, 0.25)), [0.5, 0.75, 0.75])
        # mpet 順表と mft2 逆表。
        _, back = _icc_profile(profile(extra=[(b"B2A0", b2a_passthrough(3))]))
        self.check_vector(back((0.5, 0.25, 0.125)),
                          [v * 32768 / 65535 for v in (0.5, 0.25, 0.125)], places=4)

    def test_damaged(self):
        good = matf(3, 3, FORWARD, OFFSET)
        element = good[24:]
        two = struct.pack(">4sIHHIIIII", b"mpet", 0, 3, 3, 2,
                          32, len(element), 32 + len(element), len(element)) + element * 2

        def patched(offset, fmt, value):
            tag = bytearray(good)
            struct.pack_into(fmt, tag, offset, value)
            return bytes(tag)

        bad = [good[:i] for i in range(8, len(good)) if i != len(good) - 12]
        bad += [good + bytes(4), two, matf(4, 3, [[0] * 4] * 3), matf(3, 4, [[0] * 3] * 4)]
        bad += [matf(3, 3, FORWARD, (float(v), 0, 0)) for v in ("nan", "inf")]
        bad += [patched(offset, fmt, value) for offset, fmt, value in [
            (4, ">I", 1), (8, ">H", 4), (10, ">H", 4), (12, ">I", 0), (12, ">I", 2),
            (16, ">I", 28), (20, ">I", 44), (24, ">4s", b"cvst"), (24, ">4s", b"calc"),
            (24, ">4s", b"clut"), (28, ">I", 1), (32, ">H", 4), (34, ">H", 4),
            (36, ">f", float("nan"))]]
        for tag in bad:
            with self.subTest(tag=tag):
                data = profile(tag)
                self.rejected(data)
                self.assertEqual(rows(["color(--x 1 0 0)"], rule(data, "--x")), [FALLBACK])
                # 逆表だけの不備は順方向を残す。
                _, back = _icc_profile(profile(extra=[(b"B2A0", tag)]))
                self.assertIsNone(back)

    def test_conditions(self):
        data = profile()
        identity = [(b"c2sp", pcc()), (b"s2cp", pcc())]
        self.assertIsNotNone(_icc_profile(profile(extra=identity))[0])
        moved = pcc(constants=(0.5, 0, 0))
        for invalid in [v5(data, version=4), v5(data, version=2), v5(data, spectral=b"rs00"),
                        v5(data, illuminant=(0, 65536, 0)), profile(extra=[(b"svcn", bytes(60))]),
                        profile(extra=[(b"c2sp", moved)]), profile(extra=[(b"s2cp", moved)]),
                        profile(extra=[(b"D2B0", pcc())]), profile(extra=[(b"B2D1", pcc())])]:
            self.rejected(invalid)

    def test_css(self):
        data = profile(matf(3, 3, WHITE),
                       extra=[(b"B2A0", matf(3, 3, ((1 / LAB_D50[0], 0, 0), (0, 1, 0),
                                                    (0, 0, 1 / LAB_D50[2]))))])
        gray = "color(xyz-d50 " + " ".join(repr(0.5 * v) for v in LAB_D50) + ")"
        self.assertEqual(rows([
            "color(--mpet 0.5 0.5 0.5)",
            f"color(from {gray} --mpet g g g)",
            f"color-mix(in --mpet, {gray}, {gray})",
        ], with_components(data, "--mpet", "r, g, b")), ["#bcbcbc"] * 3)

    def test_huge_coefficients(self):
        # float32 の上限付近でも CSS の計算は例外にならず、sRGB の範囲に収まる。
        huge = matf(3, 3, ((3e38,) * 3,) * 3)
        for pcs in (b"XYZ ", b"Lab "):
            css = rule(profile(huge, pcs=pcs, extra=[(b"B2A0", huge)]), "--x")
            result = rows(["color(--x 1 1 1)", "color-mix(in --x, color(--x 1 1 1), red)",
                           "color-mix(in oklab, color(--x 1 1 1), red)"], css)
            for value in result:
                self.assertRegex(value, r"^#[0-9a-f]{6}$")


if __name__ == "__main__":
    unittest.main()
