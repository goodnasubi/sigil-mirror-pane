"""段6jd　mpet 内の matf を複数個連ねた A2B・B2A。

各要素は 行列 × 入力 + 定数 で、表の順に適用する。期待値は手計算できる2進の小数。
"""

import struct
import unittest

from kagami import LAB_D50, _icc_profile, _lab_to_xyz50
from test_stage6if import rule
from test_stage6ij import FALLBACK
from test_stage6ik import rows
from test_stage6ip import with_components
from test_stage6is import ABS, SCALE, WTPT
from test_stage6jc import WHITE, profile


IDENTITY = ((1, 0, 0), (0, 1, 0), (0, 0, 1))


def element(matrix, constants=()):
    values = (*(v for row in matrix for v in row), *constants)
    return struct.pack(f">4sIHH{len(values)}f", b"matf", 0, len(matrix[0]), len(matrix), *values)


def mpet(inputs, outputs, *elements):
    offset = 16 + 8 * len(elements)
    table = b""
    for body in elements:
        table += struct.pack(">II", offset, len(body))
        offset += len(body)
    head = struct.pack(">4sIHHI", b"mpet", 0, inputs, outputs, len(elements))
    return head + table + b"".join(elements)


# 順序を区別できる 2 段: 先に 2 倍して定数を足し、次に成分を回して半分にする。
FIRST = element(((2, 0, 0), (0, 2, 0), (0, 0, 2)), (0.25, 0, 0))
SECOND = element(((0, 0.5, 0), (0, 0, 0.5), (0.5, 0, 0)))
CHAIN = mpet(3, 3, FIRST, SECOND)
GRAY_CHAIN = mpet(3, 3, element(WHITE), element(IDENTITY))


class MpetChainTests(unittest.TestCase):
    def check_vector(self, actual, expected, places=7):
        for value, want in zip(actual, expected, strict=True):
            self.assertAlmostEqual(value, want, places=places)

    def rejected(self, data):
        with self.assertRaises(ValueError):
            _icc_profile(data)

    def test_minimal_reproduction(self):
        css = rule(profile(GRAY_CHAIN), "--mpet2")
        self.assertEqual(rows(["color(--mpet2 0.5 0.5 0.5)", "color(--mpet2 0.25 0.25 0.25)"], css),
                         ["#bcbcbc", "#898989"])

    def test_order_both_directions(self):
        data = profile(CHAIN, extra=[(b"B2A0", CHAIN)])
        forward, back = _icc_profile(data)
        # (1, .5, .25) → (2.25, 1, .5) → (.5, .25, 1.125)
        self.check_vector(forward([1, 0.5, 0.25]), [0.5, 0.25, 1.125])
        # (.25, .125, .0625) → (.75, .25, .125) → (.125, .0625, .375)
        self.check_vector(back((0.25, 0.125, 0.0625)), [0.125, 0.0625, 0.375])
        # 途中の値は切り詰めない。端（装置の入力と逆変換の出力）だけ 0〜1。
        over = mpet(3, 3, element(((4, 0, 0),) * 3), element(((0.25, 0, 0),) * 3))
        forward, back = _icc_profile(profile(over, extra=[(b"B2A0", over)]))
        self.check_vector(forward([0.75, 0, 0]), [0.75] * 3)
        self.check_vector(back((0.75, 0, 0)), [0.75] * 3)

    def test_intermediate_channels(self):
        # 3 → 1 → 5 → 3。中間の成分数は装置や PCS と違ってよい。
        down = element(((0.5, 0.25, 0.25),))
        wide = element(((1,), (2,), (3,), (4,), (5,)), (0, 0, 0, 0, 0.5))
        out = element(((1, 0, 0, 0, 0), (0, 1, 0, 0, 0), (0, 0, 0, 0, 1)))
        forward, _ = _icc_profile(profile(mpet(3, 3, down, wide, out)))
        self.check_vector(forward([1, 1, 0]), [0.75, 1.5, 4.25])
        # 装置 4 成分と逆表。
        a2b = mpet(4, 3, element(((1, 0, 0, 0), (0, 1, 0, 0))), element(((1, 0), (0, 1), (1, 1))))
        b2a = mpet(3, 4, element(((1, 0, 0),)), element(((1,), (0.5,), (0.25,), (0.125,))))
        forward, back = _icc_profile(profile(a2b, b"CMYK", extra=[(b"B2A0", b2a)]))
        self.assertEqual(forward.channels, 4)
        self.check_vector(forward([0.5, 0.25, 1, 1]), [0.5, 0.25, 0.75])
        self.check_vector(back((0.5, 0, 0)), [0.5, 0.25, 0.125, 0.0625])

    def test_optional_constants_and_many_elements(self):
        half = element(((0.5, 0, 0), (0, 0.5, 0), (0, 0, 0.5)))
        shift = element(IDENTITY, (0.25, 0.25, 0.25))
        forward, _ = _icc_profile(profile(mpet(3, 3, half, shift, half, shift)))
        self.check_vector(forward([1, 1, 1]), [0.625] * 3)
        forward, _ = _icc_profile(profile(mpet(3, 3, *[element(IDENTITY)] * 40)))
        self.check_vector(forward([0.5, 0.25, 1]), [0.5, 0.25, 1])

    def test_lab_and_absolute(self):
        a2b = mpet(3, 3, element(((100, 0, 0), (0, 256, 0), (0, 0, 256))),
                   element(IDENTITY, (0, -128, -128)))
        forward, _ = _icc_profile(profile(a2b, pcs=b"Lab "))
        self.check_vector(forward([0.5, 0.75, 0.25]), _lab_to_xyz50(50, 64, -64))
        data = profile(CHAIN, extra=[WTPT, (b"B2A0", mpet(3, 3, *[element(IDENTITY)] * 2))])
        forward, back = _icc_profile(data, ABS)
        self.check_vector(forward([1, 0.5, 0.25]),
                          [v * s for v, s in zip((0.5, 0.25, 1.125), SCALE)])
        self.check_vector(back([0.25 * s for s in SCALE]), [0.25] * 3)

    def test_overflow(self):
        # float32 の上限を重ねて掛けても例外は ValueError に限り、宣言はフォールバックする。
        huge = element(((3e38,) * 3,) * 3)
        data = profile(mpet(3, 3, *[huge] * 9), extra=[(b"B2A0", mpet(3, 3, *[huge] * 9))])
        forward, back = _icc_profile(data)
        with self.assertRaises(ValueError):
            forward([1, 1, 1])
        with self.assertRaises(ValueError):
            back(LAB_D50)
        self.assertEqual(rows(["color(--x 1 1 1)", "color-mix(in --x, red, blue)"],
                              rule(data, "--x")), [FALLBACK] * 2)

    def test_damaged(self):
        def patched(offset, fmt, value):
            tag = bytearray(CHAIN)
            struct.pack_into(fmt, tag, offset, value)
            return bytes(tag)

        size = len(SECOND)
        second = 32 + len(FIRST)
        bad = [CHAIN[:i] for i in range(8, len(CHAIN))] + [CHAIN + bytes(4)]
        bad += [patched(offset, fmt, value) for offset, fmt, value in [
            (8, ">H", 4), (10, ">H", 4), (12, ">I", 0), (12, ">I", 1), (12, ">I", 3),
            (12, ">I", 0xffffffff), (16, ">I", 24), (20, ">I", len(FIRST) - 4),
            (24, ">I", 32), (24, ">I", second - 4), (24, ">I", second + 4), (28, ">I", size + 4),
            (second, ">4s", b"curv"), (second, ">4s", b"clut"), (second + 4, ">I", 1),
            (second + 8, ">H", 2), (second + 10, ">H", 2), (second + 12, ">f", float("inf")),
            (32 + 12, ">f", float("nan"))]]
        # 中間の成分数の不一致、0 成分、256 成分、共有と逆順の要素。
        two = element(((1, 0, 0), (0, 1, 0)))
        bad += [mpet(3, 3, two, element(IDENTITY)),
                mpet(3, 3, struct.pack(">4sIHH", b"matf", 0, 3, 0), element(IDENTITY)),
                mpet(3, 3, element(((1, 0, 0),) * 256), element(((1,) * 256,) * 3)),
                struct.pack(">4sIHHIIIII", b"mpet", 0, 3, 3, 2, 32, size, 32, size) + SECOND,
                struct.pack(">4sIHHIIIII", b"mpet", 0, 3, 3, 2, second, size, 32,
                            len(FIRST)) + FIRST + SECOND]
        for tag in bad:
            with self.subTest(tag=tag[:48]):
                data = profile(tag)
                self.rejected(data)
                _, back = _icc_profile(profile(extra=[(b"B2A0", tag)]))
                self.assertIsNone(back)
        self.assertEqual(rows(["color(--x 1 0 0)"], rule(profile(bad[-1]), "--x")), [FALLBACK])

    def test_css(self):
        inverse = tuple(tuple(1 / v if v else 0 for v in row) for row in WHITE)
        data = profile(GRAY_CHAIN,
                       extra=[(b"B2A0", mpet(3, 3, element(inverse), element(IDENTITY)))])
        gray = "color(xyz-d50 " + " ".join(repr(0.5 * v) for v in LAB_D50) + ")"
        self.assertEqual(rows([
            "color(--mpet2 0.5 0.5 0.5)",
            f"color(from {gray} --mpet2 g g g)",
            f"color-mix(in --mpet2, {gray}, {gray})",
        ], with_components(data, "--mpet2", "r, g, b")), ["#bcbcbc"] * 3)


if __name__ == "__main__":
    unittest.main()
