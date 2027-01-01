"""段6jo　absolute 倍率の分母を PCS 照明にする（版5・標準接続条件）。

iccDEV（CIccXform::Begin と CIccProfile::getNormIlluminantXYZ）と同じく、absolute の倍率は
wtpt / PCS 照明。PCS 照明は標準の svcn があれば D50、無ければヘッダの値。
ヘッダの照明 HEADER は D50 の近似値の範囲内で 3 成分とも固定 D50 と違うので、
分母の取り違え（固定 D50）と軸の取り違えを区別できる。版4以下と非標準条件は固定 D50 のまま。
"""

import struct
import unittest

from kagami import LAB_D50, _icc_profile
from test_stage6if import profile as matrix_profile, rule
from test_stage6ij import FALLBACK, lut
from test_stage6ik import rows
from test_stage6il import gray
from test_stage6is import ABS, SCALE, WTPT, wtpt
from test_stage6ix import D50, v5
from test_stage6ja import pcc
from test_stage6jc import WHITE, profile
from test_stage6jd import element, mpet
from test_stage6jm import PERCEPTUAL, RELATIVE, SATURATION, b2d, d2b
from test_stage6jn import svcn

HEADER = (D50[0] + 20, D50[1] - 20, D50[2] + 20)
MEDIA = struct.unpack(">iii", WTPT[1][8:])
BY_HEADER = [m / h for m, h in zip(MEDIA, HEADER)]
HALF = mpet(3, 3, element(WHITE))  # 順逆の恒等に近い土台。
K = {b"0": 1 / 2, b"1": 1 / 4, b"3": 1 / 16}


def at(data, illuminant=HEADER, **kwargs):
    return v5(data, illuminant=illuminant, **kwargs)


class PcsIlluminantDenominatorTests(unittest.TestCase):
    def check_vector(self, actual, expected, places=7):
        for value, want in zip(actual, expected, strict=True):
            self.assertAlmostEqual(value, want, places=places)

    def gray(self, k, scale=(1, 1, 1)):
        return [k * white * s for white, s in zip(LAB_D50, scale)]

    def check_scale(self, data, scale):
        """absolute の順方向は relative の scale 倍、逆方向は scale で割ってから relative に渡す。"""
        forward, back = _icc_profile(data, ABS)
        relative, relative_back = _icc_profile(data)
        values = [1, 1, 1]  # kTRC 型は先頭の成分だけを使う。
        self.check_vector(forward(values), [v * s for v, s in zip(relative(values), scale)])
        if relative_back is None:
            self.assertIsNone(back)
        else:
            xyz = [.25, .25, .25]
            self.check_vector(back([v * s for v, s in zip(xyz, scale)]), relative_back(xyz))

    def test_header_differs_from_fixed_d50(self):
        # 試験の前提: 固定 D50 の分母とは 7 桁の比較で区別できる。
        for ours, fixed in zip(BY_HEADER, SCALE):
            self.assertGreater(abs(ours - fixed), 1e-5)

    def test_existing_tables(self):
        # A2B・B2A の mpet、lut16、行列型、kTRC 型。
        for name, data in [
            ("mpet", profile(HALF, extra=[(b"B2A0", HALF), WTPT])),
            ("lut", lut(extra=[WTPT])),
            ("matrix", matrix_profile(extra=[WTPT])),
            ("gray", gray(extra=[WTPT])),
            ("gray-lab", gray(pcs=b"Lab ", extra=[WTPT])),
        ]:
            with self.subTest(name=name):
                self.check_scale(at(data), BY_HEADER)

    def test_d_tags_by_number(self):
        # absolute は 3・1・0 の順。どの番号でも同じ分母。
        for number, k in K.items():
            with self.subTest(number=number):
                data = at(profile(HALF, extra=[d2b(number), b2d(number), WTPT]))
                forward, back = _icc_profile(data, ABS)
                self.check_vector(forward([1] * 3), self.gray(k, BY_HEADER))
                self.check_vector(back([.5 * s for s in BY_HEADER]), [.5 * k] * 3)

    def test_number_3_for_other_intents_is_consistent(self):
        # 段6jn の他 intent の 3 番代替は逆向きの倍率で、同じ分母を使う。
        data = at(profile(HALF, extra=[d2b(b"3"), b2d(b"3"), WTPT]))
        inverse = [1 / s for s in BY_HEADER]
        for intent in (PERCEPTUAL, RELATIVE, SATURATION):
            with self.subTest(intent=intent):
                forward, back = _icc_profile(data, intent)
                self.check_vector(forward([1] * 3), self.gray(K[b"3"], inverse))
                self.check_vector(back([.5] * 3), [.5 * K[b"3"] * s for s in BY_HEADER])

    def test_lab_pcs(self):
        lab = mpet(3, 3, element(((100, 0, 0), (0, 0, 0), (0, 0, 0))))
        back = mpet(3, 3, element(((.01, 0, 0), (.01, 0, 0), (.01, 0, 0))))
        data = at(profile(lab, pcs=b"Lab ", extra=[(b"B2A0", back), WTPT]))
        forward, inverse = _icc_profile(data, ABS)
        self.check_vector(forward([1] * 3), [v / 65536 for v in MEDIA], places=6)
        self.check_vector(inverse([v / 65536 for v in MEDIA]), [1] * 3, places=6)

    def test_standard_svcn_uses_d50(self):
        self.check_scale(at(profile(HALF, extra=[(b"B2A0", HALF), WTPT, svcn()])), SCALE)

    def test_white_equal_to_header_is_not_scaled(self):
        self.check_scale(at(profile(HALF, extra=[(b"B2A0", HALF), wtpt(*HEADER)])), (1, 1, 1))

    def test_fixed_d50_header_and_missing_white_are_unchanged(self):
        self.check_scale(profile(HALF, extra=[(b"B2A0", HALF), WTPT]), SCALE)
        self.check_scale(at(profile(HALF, extra=[(b"B2A0", HALF)])), (1, 1, 1))

    def test_version_4_and_earlier_are_unchanged(self):
        for version in (2, 4):
            for name, data in [("lut", lut(extra=[WTPT])), ("matrix", matrix_profile(extra=[WTPT]))]:
                with self.subTest(version=version, name=name):
                    data = bytearray(at(data, version=version))
                    data[12:16] = b"spac"
                    self.check_scale(bytes(data), SCALE)
        # 版4未満の表示用は段6isのまま倍率を掛けない。
        data = bytearray(at(lut(extra=[WTPT]), version=2))
        data[12:16] = b"mntr"
        self.check_scale(bytes(data), (1, 1, 1))

    def test_nonstandard_conditions_are_unchanged(self):
        # 標準接続条件を確認できない版5は、従来の固定 D50 のまま（未対応として記録）。
        base = lut(extra=[WTPT])
        nonstandard = (b"svcn", svcn()[1][:-1])
        shifted = (b"c2sp", pcc(constants=(.5, 0, 0)))
        for name, data in [
            ("spectral", at(base, spectral=b"rs00")),
            ("illuminant", at(base, illuminant=(D50[0], D50[1], D50[2] + 100))),
            ("svcn", at(lut(extra=[WTPT, nonstandard]))),
            ("c2sp", at(lut(extra=[WTPT, shifted]))),
            ("d2b4", at(lut(extra=[WTPT, (b"D2B4", HALF)]))),
        ]:
            with self.subTest(name=name):
                self.check_scale(data, SCALE)

    def test_invalid_white_is_not_connected(self):
        for bad in (wtpt(62289, 0, 71372), (b"wtpt", b"text" + WTPT[1][4:]),
                    (b"wtpt", WTPT[1] + bytes(4))):
            data = at(lut(extra=[bad]))
            with self.assertRaises(ValueError):
                _icc_profile(data, ABS)
            _icc_profile(data, RELATIVE)

    def test_document(self):
        data = at(profile(HALF, extra=[(b"B2A0", HALF), WTPT]))
        css = rule(data, "--abs").replace("perceptual", ABS)
        xyz = " ".join(map(repr, self.gray(1, BY_HEADER)))
        actual, want = rows(["color(--abs 1 1 1)", f"color(xyz-d50 {xyz})"], css)
        self.assertEqual(actual, want)
        self.assertNotEqual(actual, FALLBACK)


if __name__ == "__main__":
    unittest.main()
