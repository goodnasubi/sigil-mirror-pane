"""段6iz　標準の分光観察条件を明記した ICC.2 LUT。"""

import struct
import unittest

from kagami import _icc_profile, _icc_tags
from test_stage6if import profile, rule
from test_stage6ij import FALLBACK
from test_stage6ik import rows
from test_stage6il import gray
from test_stage6io import icc_profile
from test_stage6ip import with_components
from test_stage6is import ABS, SCALE, WTPT
from test_stage6iw import b2a_passthrough, weighted
from test_stage6ix import lms, v5
from test_stage6iy import nc_lut


SVCN = struct.pack(">4sII8xIf8x6f", b"svcn", 0, 1, 1, 5000, .9642, 1, .8249, 0, 0, 0)
STANDARD = (b"svcn", SVCN)


class ViewingConditionsTests(unittest.TestCase):
    def test_css(self):
        data = lms(extra=[STANDARD, (b"B2A0", b2a_passthrough(3))])
        x = "color(xyz-d50 .5 .25 .125)"
        self.assertEqual(rows([
            "color(--lms 0.5 0.5 0.5)",
            "color(--lms 150% -1 0 1)",
            "color(--lms 1)",
            f"color(from {x} --lms m l s)",
            f"color-mix(in --lms, {x}, {x})",
        ], with_components(data, "--lms", "l, m, s")),
            ["#bbbcbc", "#ff0000", "#ff0000", "#638947", "#896347"])

    def test_both_directions(self):
        for n, build in [(3, lms), (4, lambda **kw: nc_lut(4, **kw))]:
            data = build(nodes=weighted, extra=[STANDARD, (b"B2A0", b2a_passthrough(n))])
            forward, back = _icc_profile(data)
            # 最終軸だけ 1。節点の XYZ 符号値は 2^(15-n)、PCSXYZ の 1 は 32768。
            self.assertEqual(forward([0] * (n - 1) + [1]), [2 ** -n] * 3)
            xyz = (.5, .25, .125)
            expected = [v * 32768 / 65535 for v in xyz] + [0] * (n - 3)
            for got, want in zip(back(xyz), expected, strict=True):
                self.assertAlmostEqual(got, want, places=4)

    def test_absolute_and_broken_tables(self):
        first = bytes(_icc_tags(lms(nodes=weighted))[b"A2B0"])
        data = v5(icc_profile(bytes(8), b"LMS ", extra=[
            STANDARD, WTPT, (b"A2B1", first), (b"B2A1", b2a_passthrough(3))]))
        with self.assertRaises(ValueError):
            _icc_profile(data, "perceptual")
        forward, back = _icc_profile(data, ABS)
        for got, scale in zip(forward([1, 0, 0]), SCALE, strict=True):
            self.assertAlmostEqual(got, .5 * scale)
        for got in back(SCALE):
            self.assertAlmostEqual(got, 32768 / 65535, places=4)
        self.assertIsNone(_icc_profile(lms(extra=[STANDARD, (b"B2A0", bytes(8))]))[1])

    def test_scaled_d50(self):
        tag = bytearray(SVCN)
        struct.pack_into(">f", tag, 24, 5003)
        struct.pack_into(">6f", tag, 36, 96.42, 100, 82.51, 19.284, 20, 16.498)
        data = lms(extra=[(b"svcn", bytes(tag))])
        self.assertEqual(rows(["color(--x .5 .5 .5)"], rule(data, "--x")), ["#bbbcbc"])

    def test_nonstandard_or_damaged(self):
        bad = [SVCN[:i] for i in range(8, 60)] + [SVCN + bytes(4)]
        for offset, value in [(0, b"view"), (4, 1), (8, 2), (8, 99), (12, 1), (16, 65536),
                              (18, 1), (20, 2), (20, 99), (24, 6500.), (28, 1), (32, 65536),
                              (34, 1), (36, float("nan")), (40, 0.), (44, 1.09),
                              (48, float("inf")), (52, -1.), (56, .1)]:
            tag = bytearray(SVCN)
            fmt = {bytes: ">4s", int: ">I", float: ">f"}[type(value)]
            struct.pack_into(fmt, tag, offset, value)
            bad.append(bytes(tag))
        for tag in bad:
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                _icc_profile(lms(extra=[(b"svcn", tag)]))
        data = nc_lut(3, extra=[(b"svcn", bad[-1])])
        self.assertEqual(rows(["color(--x 1 0 0)"], rule(data, "--x")), [FALLBACK])

    def test_other_conditions(self):
        data = lms(extra=[STANDARD])
        for invalid in [v5(data, version=4), v5(data, spectral=b"rs00"),
                        v5(data, illuminant=(0, 65536, 0))]:
            with self.assertRaises(ValueError):
                _icc_profile(invalid)
        for name in (b"c2sp", b"s2cp", b"D2B0", b"B2D3"):
            with self.assertRaises(ValueError):
                _icc_profile(lms(extra=[STANDARD, (name, bytes(8))]))

    def test_existing_matrix_and_gray(self):
        for build, values in [(profile, [.5] * 3), (gray, [.5])]:
            expected = _icc_profile(v5(build()))[0](values)
            data = v5(build(extra=[(b"svcn", bytes(8))]))
            self.assertEqual(_icc_profile(data)[0](values), expected)
