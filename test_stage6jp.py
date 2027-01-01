"""段6jp　版5・標準接続条件の Lab PCS の基準白色。"""

import unittest

from kagami import LAB_D50, _icc_profile, _parse_color_to_srgb
from test_stage6if import rule
from test_stage6ij import FALLBACK
from test_stage6ik import rows
from test_stage6il import gray
from test_stage6im import b2a
from test_stage6io import IDENT_CURV, curve_set, icc_profile, mab_tag
from test_stage6ip import mba_tag
from test_stage6is import ABS, WTPT
from test_stage6ix import D50
from test_stage6jc import profile
from test_stage6jd import element, mpet
from test_stage6jm import PERCEPTUAL, RELATIVE, SATURATION
from test_stage6jn import svcn
from test_stage6jo import HEADER, MEDIA, at

# 0.5 → Lab(42, 0, 0)。f = (42 + 16) / 116 = 1/2 なので XYZ は白の 1/8。
LAB = mpet(3, 3, element(((84, 0, 0), (0, 128, 0), (0, 0, 128)), (0, -64, -64)))
BACK = mpet(3, 3, element(((1 / 64, 0, 0), (0, 1 / 128, 0), (0, 0, 1 / 128)), (0, .5, .5)))


def sample(extra=(), **kwargs):
    return at(profile(LAB, pcs=b"Lab ", extra=[(b"B2A0", BACK), *extra]), **kwargs)


def eighth(white):
    return [v / (8 * 65536) for v in white]


class LabWhiteTests(unittest.TestCase):
    def vector(self, actual, expected):
        for value, want in zip(actual, expected, strict=True):
            self.assertAlmostEqual(value, want, places=9)

    def check_pair(self, data, white, intent=RELATIVE):
        forward, inverse = _icc_profile(data, intent)
        self.vector(forward([.5] * 3), eighth(white))
        self.vector(inverse(eighth(white)), (42 / 64, .5, .5))

    def test_embedded(self):
        self.check_pair(sample(), HEADER)
        self.check_pair(sample([svcn()]), D50)
        self.check_pair(sample(illuminant=D50), D50)
        self.check_pair(sample([WTPT]), MEDIA, ABS)
        css = rule(sample(), "--labpcs").replace("rendering-intent: perceptual", "")
        color = ["color(--labpcs 0.5 0.5 0.5)"]
        self.assertEqual(rows(color, css), ["#636363"])
        self.assertEqual(rows(color, rule(sample()[:-1], "--labpcs")), [FALLBACK])

    def test_d_tags(self):
        for number, intent in zip(b"0123", (PERCEPTUAL, RELATIVE, SATURATION, ABS)):
            suffix = bytes([number])
            tags = [(b"D2B" + suffix, LAB), (b"B2D" + suffix, BACK)]
            with self.subTest(intent=intent):
                self.check_pair(at(profile(BACK, pcs=b"Lab ", extra=tags)), HEADER, intent)
        fallback = at(profile(BACK, pcs=b"Lab ", extra=[(b"D2B3", LAB), (b"B2D3", BACK), WTPT]))
        # relative が 3 番に代替すると XYZ に照明 / 媒体白色点を掛ける。
        self.check_pair(fallback, [h * h / m for h, m in zip(HEADER, MEDIA)], RELATIVE)

    def test_broken_reverse(self):
        data = at(profile(LAB, pcs=b"Lab ", extra=[(b"B2A0", BACK[:-4])]))
        forward, inverse = _icc_profile(data)
        self.vector(forward([.5] * 3), eighth(HEADER))
        self.assertIsNone(inverse)

    def test_encoded_lab(self):
        curves = curve_set([IDENT_CURV] * 3)
        for front, back, scale in (
            (mab_tag(b_curves=curves), mba_tag(b_curves=curves), 1),
            (b2a(wide=False), b2a(wide=False), 1),
            (b2a(), b2a(), 0xff00 / 65535),
        ):
            data = at(icc_profile(front, pcs=b"Lab ", extra=[(b"B2A0", back)]))
            forward, inverse = _icc_profile(data)
            encoded = [v * scale for v in (.42, 128 / 255, 128 / 255)]
            self.vector(forward(encoded), eighth(HEADER))
            self.vector(inverse(eighth(HEADER)), encoded)

    def test_gray_and_css(self):
        forward, inverse = _icc_profile(at(gray(pcs=b"Lab ")))
        self.vector(forward([.42]), eighth(HEADER))
        self.assertIsNone(inverse)
        fixed = [w / 8 for w in LAB_D50]
        for color in ("lab(42% 0 0)", "lch(42% 0 0)"):
            self.vector(_parse_color_to_srgb(color, "xyz-d50")[:3], fixed)
        for data in (at(gray(pcs=b"Lab "), version=4),
                     at(gray(pcs=b"Lab "), spectral=b"rs05"),
                     at(gray(pcs=b"Lab ", extra=[(b"svcn", bytes(8))]))):
            self.vector(_icc_profile(data)[0]([.42]), fixed)
        for data in (sample(spectral=b"rs05"), sample([(b"c2sp", bytes(8))]), sample()[:-1]):
            with self.assertRaises(ValueError):
                _icc_profile(data)
