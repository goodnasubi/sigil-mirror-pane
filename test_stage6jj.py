"""段6jj　混在 mpet の c2sp・s2cp 恒等判定と未使用 D2B2・B2D2 の検証。

恒等は matf と g=1 の cvst を有理数で合成して確かめる。clut・xclt は入力を
0〜1 に切り詰めるため、実数の PCS 全体では恒等にならない。
"""

import struct
import unittest

from kagami import _icc_profile
from test_stage6if import rule
from test_stage6ij import FALLBACK
from test_stage6ik import rows
from test_stage6is import ABS, SCALE, WTPT
from test_stage6iw import b2a_passthrough, weighted
from test_stage6ix import v5
from test_stage6iy import nc_lut
from test_stage6jc import WHITE, profile
from test_stage6jd import IDENTITY, element, mpet
from test_stage6jf import RGB, curves
from test_stage6jg import clut
from test_stage6jh import UINT8, xclt

ONE = (1, 1, 0, 0)
CURVES = curves(ONE, ONE, ONE)
DOUBLE = curves((1, 2, 0, 0), (1, 4, 0, 0), (1, 0.5, 0, 0))
UNDO = element(((0.5, 0, 0), (0, 0.25, 0), (0, 0, 2)))
# 3 → 4 → 3。4 番目の成分は曲線を通してから捨てる。
WIDEN = element((*IDENTITY, (1, 1, 1)))
NARROW = element(tuple((*row, 0) for row in IDENTITY))
IDENTITIES = [
    mpet(3, 3, CURVES),
    mpet(3, 3, DOUBLE, UNDO),
    mpet(3, 3, UNDO, DOUBLE),
    mpet(3, 3, WIDEN, curves(ONE, ONE, ONE, (1, -3, 0, 0)), NARROW),
    mpet(3, 3, element(IDENTITY), CURVES, element(IDENTITY)),
]
PASS = clut((2, 2, 2), 3, lambda x, y, z: (x, y, z))
XPASS = xclt((2, 2, 2), 3, lambda x, y, z: (x, y, z), UINT8)
GRAY = mpet(3, 3, element(WHITE))


class MixedIdentityTests(unittest.TestCase):
    def rejected(self, data, intent="relative-colorimetric"):
        with self.assertRaises(ValueError):
            _icc_profile(data, intent)

    def test_reproduction(self):
        css = rule(profile(GRAY, extra=[(b"c2sp", mpet(3, 3, CURVES))]), "--mixed")
        self.assertEqual(rows(["color(--mixed 0.5 0.5 0.5)"], css), ["#bcbcbc"])

    def test_identity_both_directions(self):
        for tag in IDENTITIES:
            data = profile(GRAY, extra=[(b"c2sp", tag), (b"s2cp", tag), (b"B2A0", GRAY), WTPT])
            for intent in ("relative-colorimetric", ABS):
                with self.subTest(tag=tag, intent=intent):
                    forward, back = _icc_profile(data, intent)
                    plain = profile(GRAY, extra=[(b"B2A0", GRAY), WTPT])
                    expected_forward, expected_back = _icc_profile(plain, intent)
                    self.assertEqual(forward([0.5] * 3), expected_forward([0.5] * 3))
                    self.assertEqual(back([0.25] * 3), expected_back([0.25] * 3))

    def test_not_identity(self):
        third = struct.unpack(">f", struct.pack(">f", 1 / 3))[0]
        for tag in [
            mpet(3, 3, DOUBLE),
            mpet(3, 3, curves(ONE, ONE, (1, 1.5, 0, 0))),
            mpet(3, 3, curves(*[(1, third, 0, 0)] * 3), element(tuple(
                tuple(3 * v for v in row) for row in IDENTITY))),
            mpet(3, 3, RGB),
            mpet(3, 3, curves(*[(3, 1, 0, 0)] * 3)),
            # clut・xclt は 0〜1 の外で恒等でなくなるので、格子が恒等でも拒否する。
            mpet(3, 3, PASS),
            mpet(3, 3, XPASS),
            mpet(3, 3, CURVES, PASS),
            mpet(3, 3, *([CURVES] * 33)),
        ]:
            for name in (b"c2sp", b"s2cp"):
                with self.subTest(name=name, tag=tag):
                    self.rejected(profile(GRAY, extra=[(name, tag)]))
        _icc_profile(profile(GRAY, extra=[(b"c2sp", mpet(3, 3, *([CURVES] * 32)))]))

    def test_unused_d_tags(self):
        d = mpet(4, 3, clut((2,) * 4, 3, lambda *p: p[:3]), curves(*[(3, 1, 0, 0)] * 3), XPASS)
        b = mpet(3, 4, XPASS, element((*IDENTITY, (0, 0, 0))), curves(*[(2, 1, 0, 0)] * 4))
        extra = [(b"B2A0", b2a_passthrough(4)), WTPT]
        plain = nc_lut(4, nodes=weighted, extra=extra)
        data = nc_lut(4, nodes=weighted, extra=[*extra, (b"D2B2", d), (b"B2D2", b)])
        for intent in ("perceptual", "relative-colorimetric", ABS):
            with self.subTest(intent=intent):
                forward, back = _icc_profile(data, intent)
                expected_forward, expected_back = _icc_profile(plain, intent)
                self.assertEqual(forward([0, 0, 0, 1]), expected_forward([0, 0, 0, 1]))
                xyz = [0.5 * s for s in (SCALE if intent == ABS else (1, 1, 1))]
                self.assertEqual(back(xyz), expected_back(xyz))
        self.rejected(data, "saturation")

    def test_unused_d_tags_invalid(self):
        def patch(body, pos, value):
            return body[:pos] + value + body[pos + len(value):]

        for bad in [patch(CURVES, 36, b"curv"), patch(PASS, 12, b"\x01"),
                    patch(PASS, 28, struct.pack(">f", float("nan"))),
                    patch(XPASS, 13, b"\x04"), patch(PASS, 0, b"calc"), PASS[:-4]]:
            for name in (b"D2B2", b"B2D2"):
                with self.subTest(name=name, bad=bad):
                    self.rejected(profile(GRAY, extra=[(name, mpet(3, 3, bad))]))
        # 成分数の向きが違う。
        self.rejected(nc_lut(4, extra=[(b"D2B2", mpet(3, 3, PASS))]))
        for number in (b"0", b"1", b"3"):
            self.rejected(profile(GRAY, extra=[(b"D2B" + number, mpet(3, 3, PASS))]))

    def test_nonstandard(self):
        data = profile(GRAY, extra=[(b"c2sp", mpet(3, 3, CURVES)), (b"D2B2", mpet(3, 3, PASS))])
        _icc_profile(data)
        for bad in [v5(data, version=4), v5(data, spectral=b"rs00"),
                    v5(data, illuminant=(0, 65536, 0))]:
            self.rejected(bad)
        self.assertEqual(rows(["color(--mixed 0.5 0.5 0.5)"],
                              rule(v5(data, spectral=b"rs00"), "--mixed")), [FALLBACK])


if __name__ == "__main__":
    unittest.main()
