"""段6ja　恒等変換の c2sp・s2cp を持つ ICC.2 LUT。"""

import struct
import unittest

from kagami import _icc_profile
from test_stage6if import rule
from test_stage6ij import FALLBACK
from test_stage6ik import rows
from test_stage6ip import with_components
from test_stage6is import ABS, SCALE, WTPT
from test_stage6iw import b2a_passthrough, weighted
from test_stage6ix import lms, v5
from test_stage6iy import nc_lut
from test_stage6iz import STANDARD


IDENTITY = (1, 0, 0, 0, 1, 0, 0, 0, 1)


def pcc(matrix=IDENTITY, constants=(0, 0, 0)):
    values = (*matrix, *constants)
    element = struct.pack(f">4sIHH{len(values)}f", b"matf", 0, 3, 3, *values)
    return struct.pack(">4sIHHIII", b"mpet", 0, 3, 3, 1, 24, len(element)) + element


def patched(offset, fmt, value):
    tag = bytearray(pcc())
    struct.pack_into(fmt, tag, offset, value)
    return bytes(tag)


BOTH = [(b"c2sp", pcc()), (b"s2cp", pcc())]


class IdentityPccTests(unittest.TestCase):
    def test_css(self):
        data = lms(extra=[*BOTH, (b"B2A0", b2a_passthrough(3))])
        x = "color(xyz-d50 .5 .25 .125)"
        self.assertEqual(rows([
            "color(--lms 0.5 0.5 0.5)",
            "color(--lms 1)",
            f"color(from {x} --lms m l s)",
            f"color-mix(in --lms, {x}, {x})",
        ], with_components(data, "--lms", "l, m, s")),
            ["#bbbcbc", "#ff0000", "#638947", "#896347"])

    def test_both_directions(self):
        extras = [BOTH, BOTH[:1], BOTH[1:], [*BOTH, STANDARD],
                  [(b"c2sp", pcc(constants=())), (b"s2cp", pcc(constants=()))]]
        for extra in extras:
            for n, build in [(3, lms), (4, lambda **kw: nc_lut(4, **kw))]:
                with self.subTest(names=[name for name, _ in extra], n=n):
                    data = build(nodes=weighted, extra=[*extra, (b"B2A0", b2a_passthrough(n))])
                    forward, back = _icc_profile(data)
                    self.assertEqual(forward([0] * (n - 1) + [1]), [2 ** -n] * 3)
                    xyz = (.5, .25, .125)
                    expected = [v * 32768 / 65535 for v in xyz] + [0] * (n - 3)
                    for got, want in zip(back(xyz), expected, strict=True):
                        self.assertAlmostEqual(got, want, places=4)

    def test_absolute_white(self):
        data = lms(extra=[*BOTH, WTPT, (b"B2A0", b2a_passthrough(3))])
        forward, _ = _icc_profile(data, ABS)
        relative, _ = _icc_profile(data)
        for got, base, scale in zip(forward([1, 0, 0]), relative([1, 0, 0]), SCALE, strict=True):
            self.assertAlmostEqual(got, base * scale)

    def test_conversion_or_damaged(self):
        good = pcc()
        bad = [good[:i] for i in range(8, len(good))] + [good + bytes(4)]
        bad += [pcc((.5, 0, 0, 0, 1, 0, 0, 0, 1)), pcc((0, 1, 0, 1, 0, 0, 0, 0, 1)),
                pcc(constants=(0, .1, 0)), pcc((float("nan"),) * 9)]
        bad += [patched(offset, fmt, value) for offset, fmt, value in [
            (0, ">4s", b"mft2"), (4, ">I", 1), (8, ">H", 4), (10, ">H", 4), (12, ">I", 2),
            (16, ">I", 28), (20, ">I", 44), (24, ">4s", b"cvst"), (28, ">I", 1),
            (32, ">H", 4), (34, ">H", 4)]]
        for name in (b"c2sp", b"s2cp"):
            for tag in bad:
                with self.subTest(name=name, tag=tag), self.assertRaises(ValueError):
                    other = b"s2cp" if name == b"c2sp" else b"c2sp"
                    _icc_profile(lms(extra=[(name, tag), (other, good)]))
        data = nc_lut(3, extra=[(b"c2sp", bad[-1])])
        self.assertEqual(rows(["color(--x 1 0 0)"], rule(data, "--x")), [FALLBACK])

    def test_other_conditions_still_rejected(self):
        data = lms(extra=BOTH)
        for invalid in [v5(data, version=4), v5(data, spectral=b"rs00"),
                        v5(data, illuminant=(0, 65536, 0)), lms(extra=[*BOTH, (b"svcn", bytes(60))]),
                        lms(extra=[*BOTH, (b"D2B0", pcc())]), lms(extra=[*BOTH, (b"B2D0", pcc())])]:
            with self.assertRaises(ValueError):
                _icc_profile(invalid)


if __name__ == "__main__":
    unittest.main()
