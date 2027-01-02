"""段6ji　MCS 署名を装置色空間の nc と取り違えない。"""

import unittest

from kagami import _icc_profile, _icc_standard_v5, _icc_tags
from test_stage6if import rule
from test_stage6ij import lut
from test_stage6ik import rows
from test_stage6is import ABS, WTPT
from test_stage6iw import b2a_table, primaries, weighted
from test_stage6ix import v5
from test_stage6iy import ncsig
from test_stage6jc import profile as mpet_profile


MC3 = b"mc\x00\x03"


class McDeviceTests(unittest.TestCase):
    def test_minimal_reproduction(self):
        # 段6kb: 装置色空間欄の mc は ICC.2 のデータ色空間署名ではないため無効色の黒。
        for space, expected in ((MC3, "#000000"), (ncsig(3), "#bbbcbc")):
            data = v5(lut(space=space, nodes=primaries))
            if space == ncsig(3):
                self.assertTrue(_icc_standard_v5(data, _icc_tags(data)))
            self.assertEqual(rows(["color(--mcs 0.5 0.5 0.5)"], rule(data, "--mcs")), [expected])

    def test_matching_tables_do_not_make_mc_a_device_space(self):
        for n in (1, 3, 5):
            data = v5(lut(channels=n, space=ncsig(n), nodes=weighted,
                          extra=[(b"B2A0", b2a_table(n)), WTPT]))
            forward, back = _icc_profile(data)
            # 末尾成分だけを 1 にすると XYZ の各符号値は 2^(15-n)。
            xyz = forward([0] * (n - 1) + [1])
            for value in xyz:
                self.assertAlmostEqual(value, 2 ** -n)
            # XYZ 各軸の 0.5 は符号値 16384。逆表の各軸の最大値は (j+1)*4096。
            values = back([.5] * 3)
            self.assertEqual(len(values), n)
            for j, value in enumerate(values):
                self.assertAlmostEqual(value, 16384 * (j + 1) * 4096 / 65535 ** 2)
            mc = data[:16] + b"mc" + data[18:]
            for intent in ("relative-colorimetric", "perceptual", "saturation", ABS):
                with self.subTest(n=n, intent=intent), self.assertRaises(ValueError):
                    _icc_profile(mc, intent)

    def test_separate_mcs_field_and_invalid_profiles(self):
        data = v5(lut(space=MC3, nodes=primaries))
        # MCS 欄を埋めても装置色空間欄のゼロや mc を補えない。
        for space in (bytes(4), MC3):
            with self.assertRaises(ValueError):
                _icc_profile(data[:16] + space + data[20:116] + MC3 + data[120:])
        self.assertEqual(rows(["color(--x 1 0 0)"], rule(data[:-1], "--x")), ["#000000"])
        for bad in (mpet_profile(space=MC3), v5(data, spectral=b"rs\x00\x1f"),
                    v5(data, illuminant=(0, 0, 0)), v5(data, version=4),
                    *(data[:16] + sig + data[20:] for sig in
                      (b"mc\0\0", b"mc\0\4", b"mc\xff\xff", b"MC\0\3", b"mc03"))):
            self.assertEqual(rows(["color(--x 1 0 0)"], rule(bad, "--x")), ["#000000"])
