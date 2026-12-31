"""段6jl　saturation で D2B2・B2D2 を実行する。

版5・標準接続条件では、iccDEV は saturation のとき D2B2・B2D2 を方向ごとに
A2B・B2A より先に使う。期待値は手計算できる行列・曲線・格子で作る。
"""

import struct
import unittest

from kagami import LAB_D50, _icc_profile, _lab_to_xyz50
from test_stage6if import rule
from test_stage6ij import FALLBACK
from test_stage6ik import rows
from test_stage6is import ABS, SCALE, WTPT
from test_stage6iw import weighted
from test_stage6ix import lut, v5
from test_stage6jc import WHITE, profile
from test_stage6jd import IDENTITY, element, mpet
from test_stage6jf import RGB
from test_stage6jg import SQUARES
from test_stage6jh import SQUARES as XSQUARES


def diagonal(x, y, z):
    return element(((x, 0, 0), (0, y, 0), (0, 0, z)))


# 灰色の明るさ x の表と、saturation 用の明るさ x/4 の表。
GRAY = mpet(3, 3, element(WHITE))
QUARTER = mpet(3, 3, diagonal(.25, .25, .25), element(WHITE))
TWICE = mpet(3, 3, diagonal(2, 2, 2))
HALVE = mpet(3, 3, diagonal(.5, .5, .5))
D = [(b"D2B2", QUARTER), (b"B2D2", HALVE)]
BASE = [(b"B2A0", TWICE), WTPT]


class SaturationTransformTests(unittest.TestCase):
    def check_vector(self, actual, expected, places=7):
        for value, want in zip(actual, expected, strict=True):
            self.assertAlmostEqual(value, want, places=places)

    def rejected(self, data, intent="saturation"):
        with self.assertRaises(ValueError):
            _icc_profile(data, intent)

    def test_reproduction(self):
        css = rule(profile(GRAY, extra=D), "--d2b2")
        saturation = css.replace("perceptual", "saturation")
        self.assertIn("saturation", saturation)
        self.assertEqual(rows(["color(--d2b2 1 1 1)"], saturation), ["#898989"])
        self.assertEqual(rows(["color(--d2b2 1 1 1)"], css), ["#ffffff"])

    def test_both_directions(self):
        data = profile(GRAY, extra=[*D, *BASE])
        forward, back = _icc_profile(data, "saturation")
        self.check_vector(forward([1, 1, 1]), [v / 4 for v in LAB_D50])
        self.check_vector(back([.5, .5, .5]), [.25] * 3)
        for intent in ("perceptual", "relative-colorimetric", ABS):
            forward, back = _icc_profile(data, intent)
            scale = SCALE if intent == ABS else (1, 1, 1)
            self.check_vector(forward([1, 1, 1]), [v * s for v, s in zip(LAB_D50, scale)])
            self.check_vector(back([.25 * s for s in scale]), [.5] * 3)

    def test_each_direction_independent(self):
        forward, back = _icc_profile(profile(GRAY, extra=[D[0], *BASE]), "saturation")
        self.check_vector(forward([1, 1, 1]), [v / 4 for v in LAB_D50])
        self.check_vector(back([.25] * 3), [.5] * 3)
        forward, back = _icc_profile(profile(GRAY, extra=[D[1], *BASE]), "saturation")
        self.check_vector(forward([1, 1, 1]), list(LAB_D50))
        self.check_vector(back([.5] * 3), [.25] * 3)
        # 逆表が B2D2 しかなくても接続する。
        self.check_vector(_icc_profile(profile(GRAY, extra=[D[1]]), "saturation")[1]([1] * 3),
                          [.5] * 3)
        # A2B が無くても D2B2 があれば順方向を接続する（他の intent は従来どおり拒否）。
        data = v5(profile(GRAY, extra=[D[0]])).replace(b"A2B0", b"zzzz")
        self.check_vector(_icc_profile(data, "saturation")[0]([1] * 3), [v / 4 for v in LAB_D50])
        self.rejected(data, "relative-colorimetric")

    def test_priority_over_a2b2_and_a2b3(self):
        extra = [(b"A2B2", GRAY), (b"A2B3", GRAY), (b"B2A2", TWICE), (b"B2A3", TWICE), *D]
        forward, back = _icc_profile(profile(GRAY, extra=extra), "saturation")
        self.check_vector(forward([1, 1, 1]), [v / 4 for v in LAB_D50])
        self.check_vector(back([.5] * 3), [.25] * 3)

    def test_lut_profile(self):
        data = v5(lut(space=b"RGB ", nodes=weighted, extra=[D[0]]))
        plain = v5(lut(space=b"RGB ", nodes=weighted))
        self.check_vector(_icc_profile(data, "saturation")[0]([1, 1, 1]),
                          [v / 4 for v in LAB_D50])
        expected = _icc_profile(plain, "saturation")[0]([1, 1, 1])
        self.check_vector(_icc_profile(data)[0]([1, 1, 1]), expected)
        # 版 4・非標準条件・壊れた D2B2 は、従来どおり LUT を使う。
        broken = v5(lut(space=b"RGB ", nodes=weighted, extra=[(b"D2B2", QUARTER[:-1])]))
        for other in (v5(data, version=4), v5(data, illuminant=(0, 65536, 0)), broken):
            self.check_vector(_icc_profile(other, "saturation")[0]([1, 1, 1]), expected)

    def test_elements(self):
        for body in (RGB, SQUARES, XSQUARES):
            tag = mpet(3, 3, body, element(WHITE))
            forward, _ = _icc_profile(profile(GRAY, extra=[(b"D2B2", tag)]), "saturation")
            self.check_vector(forward([.5] * 3), [v / 4 for v in LAB_D50])

    def test_lab_pcs_and_range(self):
        # 装置の入力は 0〜1 に収め、Lab PCS の実数値は切り詰めない。
        lab = mpet(3, 3, element(((100, 0, 0), (0, 0, 0), (0, 0, 0))))
        back = mpet(3, 3, element(((.02, 0, 0), (0, 0, 0), (0, 0, 0))))
        data = profile(lab, pcs=b"Lab ", extra=[(b"D2B2", lab), (b"B2D2", back)])
        forward, inverse = _icc_profile(data, "saturation")
        self.check_vector(forward([2, 0, 0]), _lab_to_xyz50(100, 0, 0))
        self.check_vector(inverse(_lab_to_xyz50(100, 0, 0)), [1, 0, 0])

    def test_broken_or_unsupported(self):
        for name in (b"D2B2", b"B2D2"):
            for bad in (QUARTER[:-1], QUARTER + bytes(4), GRAY[:24] + b"calc" + GRAY[28:]):
                with self.subTest(name=name, bad=bad):
                    # mpet の表しか無ければ登録しない。
                    self.rejected(profile(GRAY, extra=[(name, bad)]))
        for number in (b"0", b"1", b"3"):
            self.rejected(profile(GRAY, extra=[*D, (b"D2B" + number, QUARTER)]))
        data = profile(GRAY, extra=D)
        for bad in (v5(data, version=4), v5(data, spectral=b"rs00"),
                    v5(data, illuminant=(0, 65536, 0)),
                    profile(GRAY, extra=[*D, (b"svcn", bytes(60))]),
                    profile(GRAY, extra=[*D, (b"c2sp", HALVE)])):
            self.rejected(bad)
        css = rule(v5(data, spectral=b"rs00"), "--d2b2").replace("perceptual", "saturation")
        self.assertEqual(rows(["color(--d2b2 1 1 1)"], css), [FALLBACK])

    def test_non_finite_result(self):
        huge = diagonal(*[3e38] * 3)
        tag = mpet(3, 3, *([huge] * 9))
        forward, _ = _icc_profile(profile(GRAY, extra=[(b"D2B2", tag)]), "saturation")
        with self.assertRaises(ValueError):
            forward([1, 1, 1])


if __name__ == "__main__":
    unittest.main()
