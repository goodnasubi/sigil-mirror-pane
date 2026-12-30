"""段6is・段6it　v4未満の mntr プロファイルは、absolute でも媒体白色点を D50 とみなす。

wtpt が D65 (62289, 65536, 71372) の v2 sRGB 風プロファイルは、文字どおり補正すると
白が D65/D50 倍されて青みを帯びる。順逆は相殺しないよう別々に確かめる。
段6it で形式別検査の wtpt を Y も D50 と異なる値 (62289, 32768, 71372; Y倍率 0.5) にし、
Y のみを参照する MBA_GRAY の逆方向検査でも補正の有無を識別できるようにした。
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
# D65 の X・Z に加え、Y も D50 (65536) の半分 (32768) にして全 3 軸の倍率を 1 以外にする。
WTPT = wtpt(62289, 32768, 71372)
SCALE = (62289 / 63190, 0.5, 71372 / 54061)
V2, V4 = b"\x02\x40\x00\x00", b"\x04\x00\x00\x00"


def header(data, version=V2, kind=b"mntr"):
    data = bytearray(data)
    data[8:12] = version
    data[12:16] = kind
    return bytes(data)


# 行列型・kTRC 型・LUT 型（mft1・mft2・mAB/mBA）の順逆。
FORMS = {
    "matrix": (profile(extra=[WTPT]), [1, 1, 1]),
    "gray-xyz": (gray(extra=[WTPT]), [1]),
    "gray-lab": (gray(pcs=b"Lab ", extra=[WTPT]), [1]),
    "mft2": (lut(extra=[WTPT, (b"B2A0", b2a())]), [1, 1, 1]),
    "mft1-lab": (lut(wide=False, pcs=b"Lab ", nodes=neutral(False),
                     extra=[WTPT, (b"B2A0", b2a(wide=False))]), [1, 0, 0]),
    "mab-mba": (icc_profile(A2B_GRAY_MAB, space=b"GRAY", extra=[WTPT, (b"B2A0", MBA_GRAY)]), [1]),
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

    def test_mab_mba_reverse_distinguishes_white_point(self):
        # MBA_GRAY は PCSXYZ の Y のみを u1Fixed15 (Y * 32768 / 65535) で線形補間する。
        # WTPT の Y=32768 (D50=65536 の 0.5 倍) に対し、scaled=[.2*kx, .05, .05*kz] を入力すると:
        # - 補正あり (v4 mntr / v2 prtr): Y=0.05/0.5=0.1 → 0.1 * 32768 / 65535
        # - 補正なし (v2 mntr / relative): Y=0.05       → 0.05 * 32768 / 65535
        base = FORMS["mab-mba"][0]
        target = [.2, .1, .05]
        scaled = [v * k for v, k in zip(target, SCALE)]
        with_corr = 0.1 * 32768 / 65535
        without_corr = 0.05 * 32768 / 65535

        for header_args, expected, other in (
            ({"version": V4}, with_corr, without_corr),
            ({"version": V2, "kind": b"prtr"}, with_corr, without_corr),
            ({"version": V2}, without_corr, with_corr),
        ):
            with self.subTest(header=header_args):
                data = header(base, **header_args)
                _, reverse = _icc_profile(data, ABS)
                _, back = _icc_profile(data)
                self.assertAlmostEqual(reverse(scaled)[0], expected)
                self.assertNotAlmostEqual(reverse(scaled)[0], other)
                self.assertAlmostEqual(back(scaled)[0], without_corr)


if __name__ == "__main__":
    unittest.main()
