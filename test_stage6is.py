"""段6is　v4未満の mntr プロファイルは、absolute でも媒体白色点を D50 とみなす。

wtpt が D65 (62289, 65536, 71372) の v2 sRGB 風プロファイルは、文字どおり補正すると
白が D65/D50 倍されて青みを帯びる。順逆は相殺しないよう別々に確かめる。
"""

import unittest

from kagami import _icc_profile
from test_stage6if import profile, rule
from test_stage6ij import FALLBACK, lut, neutral
from test_stage6ik import rows
from test_stage6il import gray
from test_stage6im import b2a
from test_stage6io import icc_profile
from test_stage6ip import A2B_GRAY_MAB, MBA_GRAY
from test_stage6ir import ABS, wtpt


D65 = wtpt(62289, 65536, 71372)
SCALE = (62289 / 63190, 1.0, 71372 / 54061)
V2, V4 = b"\x02\x40\x00\x00", b"\x04\x00\x00\x00"


def header(data, version=V2, kind=b"mntr"):
    data = bytearray(data)
    data[8:12] = version
    data[12:16] = kind
    return bytes(data)


# 行列型・kTRC 型・LUT 型（mft1・mft2・mAB/mBA）の順逆。
FORMS = {
    "matrix": (profile(extra=[D65]), [1, 1, 1]),
    "gray-xyz": (gray(extra=[D65]), [1]),
    "gray-lab": (gray(pcs=b"Lab ", extra=[D65]), [1]),
    "mft2": (lut(extra=[D65, (b"B2A0", b2a())]), [1, 1, 1]),
    "mft1-lab": (lut(wide=False, pcs=b"Lab ", nodes=neutral(False),
                     extra=[D65, (b"B2A0", b2a(wide=False))]), [1, 0, 0]),
    "mab-mba": (icc_profile(A2B_GRAY_MAB, space=b"GRAY", extra=[D65, (b"B2A0", MBA_GRAY)]), [1]),
}


class V2DisplayWhitePointTests(unittest.TestCase):
    def check(self, header_args, scale):
        for name, (data, values) in FORMS.items():
            with self.subTest(form=name, header=header_args):
                data = header(data, **header_args)
                forward, reverse = _icc_profile(data, ABS)
                relative, back = _icc_profile(data)
                for got, base, k in zip(forward(values), relative(values), scale, strict=True):
                    self.assertAlmostEqual(got, base * k)
                if back is None:
                    self.assertIsNone(reverse)
                else:
                    target = [.2, .1, .05]
                    got = reverse([v * k for v, k in zip(target, scale)])
                    for a, b in zip(got, back(target), strict=True):
                        self.assertAlmostEqual(a, b)

    def test_v2_display_is_d50(self):
        for version in (V2, b"\x00\x00\x00\x00", b"\x03\xff\xff\xff"):
            self.check({"version": version}, (1, 1, 1))

    def test_v4_and_later_display_uses_tag(self):
        for version in (V4, b"\x04\x40\x00\x00", b"\x05\x00\x00\x00"):
            self.check({"version": version}, SCALE)

    def test_v2_other_classes_use_tag(self):
        for kind in (b"prtr", b"scnr", b"spac"):
            self.check({"kind": kind}, SCALE)

    def test_document(self):
        def css(data, intent=ABS):
            return rule(data, "--v2").replace("perceptual", intent)

        data = header(profile(extra=[D65]))
        values = ["color(--v2 1 1 1)", "color-mix(in --v2, black, white)"]
        plain = rows(values, css(header(profile())))
        self.assertEqual(plain[0], "#ffffff")
        for intent in (ABS, "relative-colorimetric", "perceptual", "saturation"):
            self.assertEqual(rows(values, css(data, intent)), plain)
        self.assertNotEqual(rows(values, css(header(profile(extra=[D65]), V4)))[0], "#ffffff")

    def test_missing_and_broken_tag(self):
        forward, _ = _icc_profile(header(profile()), ABS)
        self.assertEqual(forward([1] * 3), _icc_profile(header(profile()))[0]([1] * 3))
        # 壊れた wtpt は、版とクラスによらず absolute の登録を無効にする（段6irのまま）。
        for bad in (bytes(8), bytes(20), wtpt(1, 0, 1)[1]):
            data = header(profile(extra=[(b"wtpt", bad)]))
            with self.assertRaises(ValueError):
                _icc_profile(data, ABS)
            self.assertIsNotNone(_icc_profile(data)[0])
            css = rule(data, "--v2").replace("perceptual", ABS)
            self.assertEqual(rows(["color(--v2 1 1 1)"], css), [FALLBACK])


if __name__ == "__main__":
    unittest.main()
