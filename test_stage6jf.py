"""段6jf　mpet の曲線集合と行列を表順に適用する。"""

import struct
import unittest

from kagami import _icc_profile
from test_stage6if import rule
from test_stage6ik import rows
from test_stage6is import ABS, SCALE, WTPT
from test_stage6ix import v5
from test_stage6jc import WHITE, profile
from test_stage6jd import FIRST, element, mpet


def curves(*params):
    # cvst の各位置は要素先頭から。curf の単一区間は parf 型0 (aX+b)^g+c。
    n = len(params)
    table = b"".join(struct.pack(">II", 12 + 8*n + 40*i, 40) for i in range(n))
    body = b"".join(struct.pack(">4sIHH4sIHH4f", b"curf", 0, 1, 0, b"parf", 0, 0, 0, *p)
                    for p in params)
    return struct.pack(">4sIHH", b"cvst", 0, n, n) + table + body


SQUARE = (2, 1, 0, 0)
RGB = curves(SQUARE, SQUARE, SQUARE)
GRAY = mpet(3, 3, RGB, element(WHITE))


class CurveSetTests(unittest.TestCase):
    def test_reproduction(self):
        css = rule(profile(GRAY), "--mpetcurv")
        self.assertEqual(rows(["color(--mpetcurv 0.5 0.5 0.5)"], css), ["#898989"])

    def test_mixed_both_directions(self):
        varied = curves(SQUARE, (3, 1, -1, 0.5), (1, 0.5, 0, 0))
        tag = mpet(3, 3, FIRST, varied)
        forward, back = _icc_profile(profile(tag, extra=[(b"B2A0", tag)]))
        # 装置で (1, .25, 1) → 行列で (2.25, .5, 2) → 負の底もそのまま累乗。
        self.assertEqual(forward([2, 0.25, 1]), [5.0625, 0.375, 1])
        self.assertEqual(back((0.125, 0.25, 2)), (0.25, 0.375, 1))
        # 3 → 1 → 1 → 3。途中の負値をゼロにしない。
        tag = mpet(3, 3, element(((-2, 0, 0),)), curves(SQUARE), element(((1,),) * 3))
        self.assertEqual(_icc_profile(profile(tag))[0]([0.75, 0, 0]), [2.25] * 3)

    def test_intents(self):
        tag = mpet(3, 3, RGB)
        data = profile(mpet(3, 3, RGB, RGB), extra=[(b"A2B1", tag), (b"B2A1", tag), WTPT])
        for intent in ("perceptual", "saturation"):
            self.assertEqual(_icc_profile(data, intent)[0]([0.5] * 3), [0.0625] * 3)
        forward, back = _icc_profile(data, ABS)
        self.assertEqual(forward([0.5] * 3), [0.25 * s for s in SCALE])
        self.assertEqual(back([0.5 * s for s in SCALE]), (0.25,) * 3)

    def test_conditions(self):
        for name in (b"c2sp", b"s2cp"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                _icc_profile(profile(GRAY, extra=[(name, mpet(3, 3, RGB))]))
        # 段6jj・6jl: D2B2・B2D2 は形式を確認できれば受理し、saturation では実行する。
        for name in (b"D2B2", b"B2D2"):
            data = profile(GRAY, extra=[(name, mpet(3, 3, RGB))])
            _icc_profile(data)
            _icc_profile(data, "saturation")
        for data in (v5(profile(GRAY), spectral=b"rs00"), v5(profile(GRAY), version=4),
                     profile(GRAY, extra=[(b"svcn", bytes(60))])):
            with self.assertRaises(ValueError):
                _icc_profile(data)
        # 段6ki: A2B3・B2A3 を持つ mpet も接続する。
        _icc_profile(profile(GRAY, extra=[(b"A2B3", mpet(3, 3, RGB))]))
        self.assertIsNotNone(_icc_profile(profile(GRAY, extra=[(b"B2A0", GRAY), (b"B2A3", GRAY)]))[1])

    def test_damaged(self):
        def patch(pos, value):
            return RGB[:pos] + value + RGB[pos + len(value):]

        for bad in (RGB[:-4], RGB + bytes(4), patch(0, b"clut"), patch(11, b"\x02"),
                    patch(15, b"\xfc"), patch(23, b"\x24"), patch(19, b"\x24"),
                    patch(36, b"curv"), patch(43, b"\x01"), patch(45, b"\x02"),
                    patch(48, b"samf"), patch(57, b"\x01"), patch(59, b"\x01"),
                    patch(60, struct.pack(">f", 0.5)), patch(64, struct.pack(">f", float("nan"))),
                    curves(SQUARE)):
            tag = mpet(3, 3, FIRST, bad)
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                _icc_profile(profile(tag))
            forward, back = _icc_profile(profile(GRAY, extra=[(b"B2A0", tag)]))
            self.assertIsNone(back)
            self.assertEqual(forward([0.5] * 3)[1], 0.25)

    def test_overflow(self):
        huge = curves(*[(3, 1e30, 0, 0)] * 3)
        css = rule(profile(mpet(3, 3, huge, huge)), "--overflow")
        self.assertEqual(rows(["color(--overflow 1 1 1)"], css), ["#000080"])


if __name__ == "__main__":
    unittest.main()
