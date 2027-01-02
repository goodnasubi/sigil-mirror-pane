"""段6jg　mpet 内の clut 要素を matf・cvst と表順に適用する。

格子値は float32。最初の入力が最も遅く変化し、多重線形で補間する。
期待値は手計算できる2進の小数を使う。
"""

import itertools
import struct
import unittest

from kagami import _icc_profile
from test_stage6if import rule
from test_stage6ij import FALLBACK
from test_stage6ik import rows
from test_stage6is import ABS, SCALE, WTPT
from test_stage6ix import v5
from test_stage6iy import ncsig
from test_stage6jc import WHITE, pcs_xyz, profile
from test_stage6jd import IDENTITY, element, mpet
from test_stage6jf import RGB, curves


def clut(grids, outputs, function):
    # 格子点の座標 (0〜1) から出力を作る。積の順は最初の入力が最も遅い。
    axes = [[i / (g - 1) for i in range(g)] for g in grids]
    values = [v for point in itertools.product(*axes) for v in function(*point)]
    head = struct.pack(">4sIHH16s", b"clut", 0, len(grids), outputs, bytes(grids))
    return head + struct.pack(f">{len(values)}f", *values)


def square(x):
    return (0, 0.25, 1)[round(2 * x)]


SQUARES = clut((3, 3, 3), 3, lambda *p: map(square, p))
GRAY = mpet(3, 3, SQUARES, element(WHITE))
PASS = clut((2, 2, 2), 3, lambda x, y, z: (x, y, z))


class MpetClutTests(unittest.TestCase):
    def check_vector(self, actual, expected, places=7):
        for value, want in zip(actual, expected, strict=True):
            self.assertAlmostEqual(value, want, places=places)

    def rejected(self, data):
        with self.assertRaises(ValueError):
            _icc_profile(data)

    def test_reproduction(self):
        css = rule(profile(GRAY), "--mpetclut")
        self.assertEqual(rows(["color(--mpetclut 0.5 0.5 0.5)"], css), ["#898989"])

    def test_interpolation_and_axis_order(self):
        # 1 点だけ 1 の格子の中心は多重線形で 1/8（四面体補間の 1/2 ではない）。
        corner = clut((2, 2, 2), 3, lambda x, y, z: (x * y * z,) * 3)
        forward, _ = _icc_profile(profile(mpet(3, 3, corner)))
        self.check_vector(forward([0.5] * 3), [0.125] * 3)
        # 軸ごとに格子点数が違っても、第 i 入力が第 i 軸に対応する。
        uneven = clut((2, 3, 5), 3, lambda x, y, z: (x, y, z))
        forward, _ = _icc_profile(profile(mpet(3, 3, uneven)))
        self.check_vector(forward([0.25, 0.75, 0.625]), [0.25, 0.75, 0.625])

    def test_clipping(self):
        # 入力は格子の範囲 0〜1 に切り詰め、格子値と後段は切り詰めない。
        double = element(((2, 0, 0), (0, 2, 0), (0, 0, 2)), (0, -1, 0))
        wide = clut((2, 2, 2), 3, lambda x, y, z: (4 * x, 4 * y - 2, 4 * z))
        quarter = element(((0.25, 0, 0), (0, 0.25, 0), (0, 0, 0.25)))
        forward, _ = _icc_profile(profile(mpet(3, 3, double, wide)))
        self.check_vector(forward([0.75, 0.25, 0.25]), [4, -2, 2])
        forward, _ = _icc_profile(profile(mpet(3, 3, wide, quarter)))
        self.check_vector(forward([1, 0, 0.5]), [1, -0.5, 0.5])

    def test_mixed_both_directions(self):
        down = clut((2, 2, 2), 1, lambda x, y, z: (x,))
        up = clut((3,), 3, lambda g: (g, 2 * g, 1 - g))
        a2b = mpet(3, 3, curves((2, 1, 0, 0), (2, 1, 0, 0), (2, 1, 0, 0)), down, up,
                   element(IDENTITY))
        forward, back = _icc_profile(profile(a2b, extra=[(b"B2A0", mpet(3, 3, PASS, SQUARES))]))
        self.check_vector(forward([0.5, 1, 1]), [0.25, 0.5, 0.75])
        self.check_vector(back((0.5, 2, -1)), [0.25, 1, 0])
        # 装置 4 成分と nc の 2 成分。
        a2b = mpet(4, 3, clut((2, 2, 2, 2), 3, lambda c, m, y, k: (c, m, k)))
        b2a = mpet(3, 4, clut((2, 2, 2), 4, lambda x, y, z: (x, y, z, x)))
        forward, back = _icc_profile(profile(a2b, b"CMYK", extra=[(b"B2A0", b2a)]))
        self.assertEqual(forward.channels, 4)
        self.check_vector(forward([0.25, 0.5, 1, 0.75]), [0.25, 0.5, 0.75])
        self.check_vector(back((0.25, 0.5, 0.75)), [0.25, 0.5, 0.75, 0.25])
        a2b = mpet(2, 3, clut((2, 2), 3, lambda x, y: (x, y, x * y)))
        forward, _ = _icc_profile(profile(a2b, ncsig(2)))
        self.check_vector(forward([0.5, 0.5]), [0.5, 0.5, 0.25])

    def test_lab_pcs(self):
        lab = clut((2, 2, 2), 3, lambda x, y, z: (100 * x, 256 * y - 128, 256 * z - 128))
        # 逆方向の PCS は実数の L*a*b* なので、clut の前に matf で格子の範囲に写す。
        normalize = element(((1 / 128, 0, 0), (0, 1 / 256, 0), (0, 0, 1 / 256)), (0, 0.5, 0.5))
        forward, back = _icc_profile(profile(
            mpet(3, 3, lab), pcs=b"Lab ", extra=[(b"B2A0", mpet(3, 3, normalize, PASS))]))
        self.check_vector(forward([0.5, 0.75, 0.25]), pcs_xyz(50, 64, -64))
        self.check_vector(back(pcs_xyz(64, 64, -64)), [0.5, 0.75, 0.25], places=6)

    def test_intents(self):
        tag = mpet(3, 3, SQUARES)
        data = profile(mpet(3, 3, SQUARES, SQUARES),
                       extra=[(b"A2B1", tag), (b"B2A1", tag), WTPT])
        for intent in ("perceptual", "saturation"):
            # 0.5 → 0.25 → 0 と 0.25 の間の中点。
            self.check_vector(_icc_profile(data, intent)[0]([0.5] * 3), [0.125] * 3)
        forward, back = _icc_profile(data, ABS)
        self.check_vector(forward([0.5] * 3), [0.25 * s for s in SCALE])
        self.check_vector(back([0.5 * s for s in SCALE]), [0.25] * 3)

    def test_conditions(self):
        for name in (b"c2sp", b"s2cp"):
            with self.subTest(name=name):
                self.rejected(profile(GRAY, extra=[(name, mpet(3, 3, PASS))]))
        # 段6jj・6jl: D2B2・B2D2 は形式を確認できれば受理し、saturation では実行する。
        for name in (b"D2B2", b"B2D2"):
            data = profile(GRAY, extra=[(name, mpet(3, 3, PASS))])
            _icc_profile(data)
            _icc_profile(data, "saturation")
        for data in (v5(profile(GRAY), spectral=b"rs00"), v5(profile(GRAY), version=4),
                     profile(GRAY, extra=[(b"svcn", bytes(60))])):
            self.rejected(data)
        # 段6ki: A2B3・B2A3 を持つ mpet も接続する。
        _icc_profile(profile(GRAY, extra=[(b"A2B3", mpet(3, 3, PASS))]))
        self.assertIsNotNone(_icc_profile(profile(GRAY, extra=[(b"B2A0", GRAY), (b"B2A3", GRAY)]))[1])

    def test_damaged(self):
        def patch(pos, value):
            return PASS[:pos] + value + PASS[pos + len(value):]

        def header(inputs, outputs, grids, data=b""):
            return struct.pack(">4sIHH16s", b"clut", 0, inputs, outputs, grids) + data

        bad = [PASS[:i] for i in (12, 27, 28, len(PASS) - 4)]
        bad += [PASS + bytes(4), patch(0, b"xclt"), patch(0, b"calc"), patch(7, b"\x01"),
                patch(9, b"\x02"), patch(11, b"\x02"), patch(11, b"\x00"),
                patch(12, b"\x01"), patch(12, b"\x00"), patch(12, b"\x03"), patch(15, b"\x02"),
                patch(27, b"\x01"), patch(28, struct.pack(">f", float("nan"))),
                patch(len(PASS) - 4, struct.pack(">f", float("inf"))),
                header(3, 3, bytes([255] * 3))]
        tags = [mpet(3, 3, item) for item in bad]
        # 要素間の成分数の不一致、17 入力の格子。
        tags += [mpet(3, 3, element(((1, 0, 0), (0, 1, 0))), PASS),
                 mpet(3, 3, element(((1, 0, 0),) * 17), header(17, 3, bytes([2] * 16)))]
        for tag in tags:
            with self.subTest(tag=tag[:64]):
                data = profile(tag)
                self.rejected(data)
                forward, back = _icc_profile(profile(GRAY, extra=[(b"B2A0", tag)]))
                self.assertIsNone(back)
                self.check_vector(forward([0.5] * 3)[1:2], [0.25])
        self.assertEqual(rows(["color(--x 1 0 0)"], rule(profile(tags[-1]), "--x")), [FALLBACK])

    def test_nonfinite_intermediate(self):
        # 前段があふれた値は格子の端に丸めず、宣言をフォールバックする。
        huge = element(((3e38,) * 3,) * 3)
        forward, _ = _icc_profile(profile(mpet(3, 3, *[huge] * 9, PASS)))
        with self.assertRaises(ValueError):
            forward([1, 1, 1])


if __name__ == "__main__":
    unittest.main()
