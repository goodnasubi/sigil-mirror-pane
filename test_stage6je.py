"""段6je　標準接続条件と未使用タグの matf 連鎖。"""

import struct
import unittest

from kagami import _icc_profile
from test_stage6if import rule
from test_stage6ij import FALLBACK
from test_stage6ik import rows
from test_stage6is import ABS, SCALE, WTPT
from test_stage6iw import b2a_passthrough, weighted
from test_stage6ix import lms, v5
from test_stage6iy import nc_lut
from test_stage6iz import STANDARD
from test_stage6jd import CHAIN, FIRST, IDENTITY, element, mpet


# (2x + 1/4, 2y, 2z) を半分にして x から 1/8 を引く。
HALF = ((.5, 0, 0), (0, .5, 0), (0, 0, .5))
PCC = mpet(3, 3, FIRST, element(HALF, (-.125, 0, 0)))
WIDE = element((*IDENTITY, (0, 0, 0)))
NARROW = element(tuple((*row, 0) for row in IDENTITY))
PCC_TAGS = [(b"c2sp", PCC), (b"s2cp", mpet(3, 3, WIDE, NARROW, element(IDENTITY)))]


class ConnectionChainTests(unittest.TestCase):
    def test_css(self):
        for name, tag in [*PCC_TAGS, (b"D2B2", CHAIN), (b"B2D2", CHAIN), (b"c2sp", CHAIN)]:
            css = rule(lms(extra=[(name, tag)]), "--c2sp2")
            expected = FALLBACK if name == b"c2sp" and tag == CHAIN else "#bbbcbc"
            self.assertEqual(rows(["color(--c2sp2 0.5 0.5 0.5)"], css), [expected])

    def test_pcc_chain_limit(self):
        for count, expected in [(32, "#bbbcbc"), (33, FALLBACK)]:
            tag = mpet(3, 3, *([element(IDENTITY)] * count))
            for name in (b"c2sp", b"s2cp"):
                css = rule(lms(extra=[(name, tag)]), "--c2sp2")
                self.assertEqual(rows(["color(--c2sp2 0.5 0.5 0.5)"], css), [expected])

    def test_both_directions(self):
        # 未使用の 4→3 と 3→4 は非恒等。実際の変換には既存の LUT を使う。
        d = mpet(4, 3, NARROW, FIRST)
        b = mpet(3, 4, FIRST, WIDE)
        data = nc_lut(4, nodes=weighted, extra=[STANDARD, *PCC_TAGS, WTPT, (b"D2B2", d),
                                                (b"B2D2", b), (b"B2A0", b2a_passthrough(4))])
        for intent in ("perceptual", "relative-colorimetric", ABS):
            forward, back = _icc_profile(data, intent)
            scale = SCALE if intent == ABS else (1, 1, 1)
            self.assertEqual(forward([0, 0, 0, 1]), [s / 16 for s in scale])
            xyz = (.5, .25, .125)
            actual = back([x * s for x, s in zip(xyz, scale)])
            for got, want in zip(actual, [x * 32768 / 65535 for x in xyz] + [0], strict=True):
                self.assertAlmostEqual(got, want, places=4)
        for name, tag in [(b"D2B2", d), (b"B2D2", b)]:
            with self.assertRaises(ValueError):
                _icc_profile(nc_lut(4, extra=[(name, tag)]), "saturation")
            with self.assertRaises(ValueError):
                _icc_profile(nc_lut(4, extra=[(name, CHAIN)]))

    def test_nonidentity(self):
        def shift(x):
            return element(IDENTITY, (x, 0, 0))

        # 数学上は恒等でも、途中の 2^1080 は倍精度の範囲を超える。
        def scale(power):
            return element(tuple(tuple(x * 2 ** power for x in row) for row in IDENTITY))

        overflow = mpet(3, 3, *([scale(120)] * 9 + [scale(-120)] * 9))
        for tag in [CHAIN, mpet(3, 3, FIRST, element(HALF)),
                    mpet(3, 3, shift(1), shift(2 ** -100), shift(-1)),
                    overflow]:
            for name in (b"c2sp", b"s2cp"):
                with self.assertRaises(ValueError):
                    _icc_profile(lms(extra=[(name, tag)]))

    def test_invalid_chains(self):
        second = 32 + len(FIRST)
        bad = [PCC[:-1], PCC + bytes(4), mpet(3, 3, WIDE, FIRST)]
        for offset, fmt, value in [(24, ">I", second - 4), (24, ">I", len(PCC)),
                                   (second, ">4s", b"calc"), (second + 12, ">f", float("inf")),
                                   (len(PCC) - 4, ">f", float("nan"))]:
            tag = bytearray(PCC)
            struct.pack_into(fmt, tag, offset, value)
            bad.append(bytes(tag))
        for name in (b"c2sp", b"s2cp", b"D2B2", b"B2D2"):
            for tag in bad:
                with self.subTest(name=name, tag=tag), self.assertRaises(ValueError):
                    _icc_profile(lms(extra=[(name, tag)]))

    def test_nonstandard(self):
        data = lms(extra=PCC_TAGS)
        for bad in [v5(data, spectral=b"rs00"), v5(data, illuminant=(0, 65536, 0)),
                    lms(extra=[*PCC_TAGS, (b"svcn", bytes(60))])]:
            with self.assertRaises(ValueError):
                _icc_profile(bad)


if __name__ == "__main__":
    unittest.main()
