"""段6jm　対応する intent で D2B0・D2B1・D2B3・B2D0・B2D1・B2D3 を実行する。

番号ごとに倍率の違う対角行列を使い、どの表が選ばれたかを値で確かめる。
順方向は装置 (1, 1, 1) が倍率 k の灰色、逆方向は XYZ 0.5 が 0.5 × 倍率になる。
"""

import struct
import unittest

from kagami import LAB_D50, _icc_profile
from test_stage6if import rule
from test_stage6ij import FALLBACK
from test_stage6ik import rows
from test_stage6is import ABS, SCALE, WTPT, wtpt
from test_stage6iw import weighted
from test_stage6ix import D50, lut, v5
from test_stage6jc import WHITE, profile
from test_stage6jd import element, mpet

PERCEPTUAL, RELATIVE, SATURATION = "perceptual", "relative-colorimetric", "saturation"
INTENTS = (PERCEPTUAL, RELATIVE, ABS, SATURATION)
UNIT_WTPT = wtpt(*D50)


def diagonal(k):
    return element(((k, 0, 0), (0, k, 0), (0, 0, k)))


FORWARD_SCALE = {b"0": 1 / 2, b"1": 1 / 4, b"2": 1 / 8, b"3": 1 / 16}
BACKWARD_SCALE = {b"0": 1 / 2, b"1": 1 / 4, b"2": 1 / 8, b"3": 1 / 16}


def d2b(number, k=None):
    return b"D2B" + number, mpet(3, 3, diagonal(k or FORWARD_SCALE[number]), element(WHITE))


def b2d(number):
    return b"B2D" + number, mpet(3, 3, diagonal(BACKWARD_SCALE[number]))


GRAY = mpet(3, 3, element(WHITE))
TWICE = mpet(3, 3, diagonal(2))

# iccDEV の版5の順。入力側と出力側で違う。
D2B_ORDER = {PERCEPTUAL: "013", RELATIVE: "130", ABS: "310", SATURATION: "2013"}
B2D_ORDER = {PERCEPTUAL: "013", RELATIVE: "103", ABS: "301", SATURATION: "2013"}


class DTransformTests(unittest.TestCase):
    def check_vector(self, actual, expected, places=7):
        for value, want in zip(actual, expected, strict=True):
            self.assertAlmostEqual(value, want, places=places)

    def gray(self, k):
        return [v * k for v in LAB_D50]

    def rejected(self, data, intent=RELATIVE):
        with self.assertRaises(ValueError):
            _icc_profile(data, intent)

    def test_reproduction(self):
        data = profile(GRAY, extra=[d2b(b"1"), b2d(b"1")])
        css = rule(data, "--d2b1").replace("; rendering-intent: perceptual", "")
        self.assertNotIn("rendering-intent", css)
        self.assertEqual(rows(["color(--d2b1 1 1 1)"], css), ["#898989"])

    def test_selection_and_fallback_order(self):
        for numbers in ("0", "1", "2", "3", "01", "03", "13", "013", "0123"):
            tags = [make(n.encode()) for n in numbers for make in (d2b, b2d)]
            data = profile(GRAY, extra=[*tags, (b"B2A0", TWICE), UNIT_WTPT])
            for intent in INTENTS:
                with self.subTest(numbers=numbers, intent=intent):
                    forward, back = _icc_profile(data, intent)
                    chosen = next((n for n in D2B_ORDER[intent] if n in numbers), None)
                    # 対応する D タグが無ければ A2B0・B2A0。
                    want = FORWARD_SCALE[chosen.encode()] if chosen else 1
                    self.check_vector(forward([1] * 3), self.gray(want))
                    chosen = next((n for n in B2D_ORDER[intent] if n in numbers), None)
                    want = BACKWARD_SCALE[chosen.encode()] if chosen else 2
                    self.check_vector(back([.25] * 3), [.25 * want] * 3)

    def test_absolute_scaling(self):
        # 0・1 番は媒体相対なので、absolute では従来どおり白色点の倍率を掛ける。
        for number in (b"0", b"1"):
            data = profile(GRAY, extra=[d2b(number), b2d(number), WTPT])
            forward, back = _icc_profile(data, ABS)
            k = FORWARD_SCALE[number]
            self.check_vector(forward([1] * 3), [v * s for v, s in zip(self.gray(k), SCALE)])
            self.check_vector(back([.5 * s for s in SCALE]), [.5 * BACKWARD_SCALE[number]] * 3)

    def test_absolute_tag_needs_unit_white(self):
        # 3 番は、媒体白色点の倍率が 1 でなければ実行しない。
        data = profile(GRAY, extra=[d2b(b"1"), d2b(b"3"), b2d(b"1"), b2d(b"3"), WTPT])
        self.rejected(data, ABS)
        forward, _ = _icc_profile(data, RELATIVE)
        self.check_vector(forward([1] * 3), self.gray(1 / 4))
        # 代替で 3 番に当たる場合も同じ。順方向は登録せず、逆方向は逆表なしにする。
        only = profile(GRAY, extra=[d2b(b"3"), WTPT])
        for intent in INTENTS:
            self.rejected(only, intent)
        inverse_only = profile(GRAY, extra=[b2d(b"3"), (b"B2A0", TWICE), WTPT])
        for intent in INTENTS:
            forward, back = _icc_profile(inverse_only, intent)
            self.assertIsNone(back)
            self.assertIsNotNone(forward)
        for bad_wtpt in (wtpt(0xf6d6, 0x10000, 0xd32b), (b"wtpt", b"XYZ " + bytes(4))):
            self.rejected(profile(GRAY, extra=[d2b(b"3"), bad_wtpt]))

    def test_each_direction_and_a2b_priority(self):
        extra = [(b"A2B1", GRAY), (b"A2B3", GRAY), (b"B2A1", TWICE), (b"B2A3", TWICE), d2b(b"0"), b2d(b"0")]
        forward, back = _icc_profile(profile(GRAY, extra=extra), RELATIVE)
        self.check_vector(forward([1] * 3), self.gray(1 / 2))
        self.check_vector(back([.25] * 3), [.125] * 3)

    def test_lut_profile_and_existing_behaviour(self):
        def rgb(*extra):
            return v5(lut(space=b"RGB ", nodes=weighted, extra=list(extra)))

        plain = _icc_profile(rgb())[0]([1] * 3)
        data = rgb(d2b(b"1"))
        self.check_vector(_icc_profile(data)[0]([1] * 3), self.gray(1 / 4))
        # 版 4・非標準条件・壊れた D タグは、従来どおり LUT を使う。
        broken = (b"D2B1", d2b(b"1")[1][:-1])
        for other in (v5(data, version=4), v5(data, illuminant=(0, 65536, 0)), rgb(broken),
                      rgb(d2b(b"1"), (b"D2B0", broken[1]))):
            self.check_vector(_icc_profile(other)[0]([1] * 3), plain)

    def test_broken_or_unsupported(self):
        for name in (b"D2B0", b"D2B1", b"D2B3", b"B2D0", b"B2D1", b"B2D3"):
            for bad in (GRAY[:-1], GRAY + bytes(4), GRAY[:24] + b"calc" + GRAY[28:]):
                with self.subTest(name=name, bad=bad):
                    self.rejected(profile(GRAY, extra=[(name, bad)]))
        data = profile(GRAY, extra=[d2b(b"1")])
        for bad in (v5(data, version=4), v5(data, spectral=b"rs00"),
                    v5(data, illuminant=(0, 65536, 0)),
                    profile(GRAY, extra=[d2b(b"1"), (b"svcn", bytes(60))]),
                    profile(GRAY, extra=[d2b(b"1"), (b"D2B4", GRAY)])):
            self.rejected(bad)
        css = rule(v5(data, spectral=b"rs00"), "--d2b1")
        self.assertEqual(rows(["color(--d2b1 1 1 1)"], css), [FALLBACK])


if __name__ == "__main__":
    unittest.main()
