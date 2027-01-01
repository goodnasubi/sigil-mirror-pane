"""段6jn　媒体白色点が D50 でない版5プロファイルで D2B3・B2D3 を実行する。

iccDEV と同じく、番号 3 の表は absolute では相対値（0・1 番と同じく wtpt / D50 を掛ける）、
他の intent が代替に使うときは絶対値（相対 = 絶対 × PCS 照明 / wtpt）として扱う。
WTPT の倍率 SCALE は X・Y・Z のどれも 1 でないので、掛け忘れ・逆掛け・二重掛けを区別できる。
"""

import struct
import unittest

from kagami import LAB_D50, _icc_profile
from test_stage6if import rule
from test_stage6ij import FALLBACK
from test_stage6ik import rows
from test_stage6is import ABS, SCALE, WTPT, wtpt
from test_stage6ix import D50, v5
from test_stage6jc import WHITE, profile
from test_stage6jd import element, mpet
from test_stage6jm import INTENTS, PERCEPTUAL, RELATIVE, SATURATION, UNIT_WTPT, b2d, d2b, diagonal

OTHERS = (PERCEPTUAL, RELATIVE, SATURATION)
GRAY = mpet(3, 3, element(WHITE))
K3 = 1 / 16  # D2B3・B2D3 の対角の値。
BOTH = [d2b(b"3"), b2d(b"3")]


def svcn():
    # 段6iz の標準接続条件（2度視野・D50）。
    return b"svcn", struct.pack(">4sII8sIf8s6f", b"svcn", 0, 1, bytes(8), 1, 5000, bytes(8),
                                0.9642, 1.0, 0.8249, 0, 0, 0)


class NonD50AbsoluteTagTests(unittest.TestCase):
    def check_vector(self, actual, expected, places=7):
        for value, want in zip(actual, expected, strict=True):
            self.assertAlmostEqual(value, want, places=places)

    def gray(self, k, scale=(1, 1, 1)):
        return [k * white * s for white, s in zip(LAB_D50, scale)]

    def test_absolute_intent_treats_tag_as_relative(self):
        forward, back = _icc_profile(profile(GRAY, extra=[*BOTH, WTPT]), ABS)
        self.check_vector(forward([1] * 3), self.gray(K3, SCALE))
        self.check_vector(back([.5 * s for s in SCALE]), [.5 * K3] * 3)

    def test_other_intents_treat_tag_as_absolute(self):
        data = profile(GRAY, extra=[*BOTH, WTPT])
        inverse = [1 / s for s in SCALE]
        for intent in OTHERS:
            with self.subTest(intent=intent):
                forward, back = _icc_profile(data, intent)
                self.assertEqual(forward.channels, 3)
                self.check_vector(forward([1] * 3), self.gray(K3, inverse))
                self.check_vector(back([.5] * 3), [.5 * s * K3 for s in SCALE])

    def test_each_direction_is_scaled_independently(self):
        # 他の intent で片方向だけが 3 番になる場合、その方向だけに倍率を掛ける。
        forward, back = _icc_profile(profile(GRAY, extra=[d2b(b"3"), b2d(b"1"), WTPT]), RELATIVE)
        self.check_vector(forward([1] * 3), self.gray(K3, [1 / s for s in SCALE]))
        self.check_vector(back([.5] * 3), [.125] * 3)
        forward, back = _icc_profile(profile(GRAY, extra=[d2b(b"1"), b2d(b"3"), WTPT]), PERCEPTUAL)
        # perceptual は 1 番が先。3 番は選ばれない。
        self.check_vector(forward([1] * 3), self.gray(1 / 4))
        self.check_vector(back([.5] * 3), [.5 * s * K3 for s in SCALE])
        # 順方向が A2B でも、B2D3 の倍率は変わらない。
        forward, back = _icc_profile(profile(GRAY, extra=[b2d(b"3"), WTPT]), RELATIVE)
        self.check_vector(forward([1] * 3), self.gray(1))
        self.check_vector(back([.5] * 3), [.5 * s * K3 for s in SCALE])

    def test_illuminant_source(self):
        # 他の intent の分母は、svcn が無ければヘッダの PCS 照明、標準の svcn があれば D50。
        header = (0xf6d6, 0x10000, 0xd340)
        data = v5(profile(GRAY, extra=[d2b(b"3"), WTPT]), illuminant=header)
        white = struct.unpack(">iii", WTPT[1][8:])
        self.check_vector(_icc_profile(data)[0]([1] * 3),
                          self.gray(K3, [h / w for h, w in zip(header, white)]))
        data = v5(profile(GRAY, extra=[d2b(b"3"), WTPT, svcn()]), illuminant=header)
        self.check_vector(_icc_profile(data)[0]([1] * 3), self.gray(K3, [1 / s for s in SCALE]))

    def test_lab_pcs(self):
        # L* = 100v の灰色は XYZ D50 × 1（v = 1）。倍率は XYZ に戻してから掛ける。
        lab = mpet(3, 3, element(((100, 0, 0), (0, 0, 0), (0, 0, 0))))
        back = mpet(3, 3, element(((.01, 0, 0), (.01, 0, 0), (.01, 0, 0))))
        data = profile(lab, pcs=b"Lab ", extra=[(b"D2B3", lab), (b"B2D3", back), WTPT])
        white = [v / 65536 for v in D50]
        relative = [w / s for w, s in zip(white, SCALE)]
        forward, _ = _icc_profile(data, ABS)
        self.check_vector(forward([1] * 3), [w * s for w, s in zip(white, SCALE)], places=6)
        forward, inverse = _icc_profile(data, RELATIVE)
        self.check_vector(forward([1] * 3), relative, places=6)
        # 相対の白 / SCALE は、B2D3 の入口で絶対の白（L* = 100）になる。
        self.check_vector(inverse(relative), [1] * 3, places=6)

    def test_document(self):
        data = profile(GRAY, extra=[*BOTH, WTPT])
        for intent, scale in ((ABS, SCALE), (RELATIVE, [1 / s for s in SCALE])):
            with self.subTest(intent=intent):
                css = rule(data, "--d2b3").replace("perceptual", intent)
                xyz = " ".join(map(repr, self.gray(K3, scale)))
                actual, want = rows(["color(--d2b3 1 1 1)", f"color(xyz-d50 {xyz})"], css)
                self.assertEqual(actual, want)
                self.assertNotEqual(actual, FALLBACK)

    def test_unit_or_missing_white_is_not_scaled(self):
        for extra in ([], [UNIT_WTPT]):
            data = profile(GRAY, extra=[*BOTH, *extra])
            for intent in INTENTS:
                with self.subTest(extra=extra, intent=intent):
                    forward, back = _icc_profile(data, intent)
                    self.check_vector(forward([1] * 3), self.gray(K3))
                    self.check_vector(back([.5] * 3), [.5 * K3] * 3)

    def test_media_relative_tags_are_unchanged(self):
        data = profile(GRAY, extra=[d2b(b"0"), d2b(b"1"), d2b(b"2"), b2d(b"0"), b2d(b"1"), b2d(b"2"),
                                    *BOTH, WTPT])
        for intent, k in ((PERCEPTUAL, 1 / 2), (RELATIVE, 1 / 4), (SATURATION, 1 / 8)):
            with self.subTest(intent=intent):
                forward, back = _icc_profile(data, intent)
                self.check_vector(forward([1] * 3), self.gray(k))
                self.check_vector(back([.5] * 3), [.5 * k] * 3)

    def test_invalid_white_is_not_connected(self):
        zero_y = wtpt(62289, 0, 71372)
        for bad in (zero_y, wtpt(-1, 0x10000, 0xd32d), (b"wtpt", b"XYZ " + bytes(4)),
                    (b"wtpt", WTPT[1] + bytes(4)), (b"wtpt", b"text" + WTPT[1][4:])):
            with self.subTest(bad=bad):
                for intent in INTENTS:
                    with self.assertRaises(ValueError):
                        _icc_profile(profile(GRAY, extra=[d2b(b"3"), bad]), intent)
                # B2D3 だけなら、他の intent は順方向を残して逆表なしにする。
                data = profile(GRAY, extra=[b2d(b"3"), (b"B2A0", GRAY), bad])
                for intent in OTHERS:
                    forward, back = _icc_profile(data, intent)
                    self.check_vector(forward([1] * 3), self.gray(1))
                    self.assertIsNone(back)
                with self.assertRaises(ValueError):
                    _icc_profile(data, ABS)

    def test_nonstandard_or_broken_is_unchanged(self):
        # 非標準条件・版4では D タグを使わず、従来どおりの扱いのまま。
        data = profile(GRAY, extra=[*BOTH, WTPT])
        for other in (v5(data, version=4), v5(data, spectral=b"rs00"),
                      v5(data, illuminant=(0, 65536, 0))):
            for intent in INTENTS:
                with self.assertRaises(ValueError):
                    _icc_profile(other, intent)
        for name in (b"D2B3", b"B2D3"):
            with self.assertRaises(ValueError):
                _icc_profile(profile(GRAY, extra=[(name, GRAY[:-1]), WTPT]))


if __name__ == "__main__":
    unittest.main()
