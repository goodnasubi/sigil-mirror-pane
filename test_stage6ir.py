"""段6ir　ICC 媒体白色点。順逆が相殺しないよう各方向を別々に検証する。"""

import struct
import unittest

from kagami import _icc_profile
from test_stage6if import profile, rule
from test_stage6ij import FALLBACK, lut, neutral
from test_stage6ik import rows
from test_stage6il import gray
from test_stage6im import b2a
from test_stage6io import icc_profile
from test_stage6ip import A2B_GRAY_MAB, MBA_GRAY
from test_stage6iq import primary


ABS = "absolute-colorimetric"
WHITE = "color(--abs 1 1 1)"


def wtpt(x, y, z):
    return b"wtpt", struct.pack(">4s4xiii", b"XYZ ", x, y, z)


HALF = wtpt(31595, 32768, 27030)


class WhitePointTests(unittest.TestCase):
    def test_document(self):
        css = rule(profile(extra=[HALF]), "--abs")
        # 線形 sRGB 約 0.5。原色と白色点の丸めで R だけ 187、G/B は 188。
        self.assertEqual(rows([WHITE], css.replace("perceptual", ABS)), ["#bbbcbc"])
        for intent in ("perceptual", "relative-colorimetric", "saturation"):
            self.assertEqual(rows([WHITE], css.replace("perceptual", intent)), ["#ffffff"])
        self.assertEqual(rows([WHITE], css.replace("rendering-intent: perceptual", "")), ["#ffffff"])

    def test_scale_each_axis(self):
        # X は半分、Y は 1/4、Z は等倍。0 番への退避でも補正する。
        tag = wtpt(31595, 16384, 54061)
        for data, values in [
            (profile(extra=[tag]), [1, 1, 1]),
            (lut(extra=[tag, (b"B2A0", b2a())]), [1, 1, 1]),
            (icc_profile(A2B_GRAY_MAB, space=b"GRAY", extra=[tag, (b"B2A0", MBA_GRAY)]), [1]),
            (gray(extra=[tag]), [1]),
            (gray(pcs=b"Lab ", extra=[tag]), [1]),
        ]:
            forward, reverse = _icc_profile(data, ABS)
            relative, back = _icc_profile(data)
            x, y, z = relative(values)
            self.assertEqual(forward(values), [x / 2, y / 4, z])
            if back is None:
                self.assertIsNone(reverse)
            else:
                self.assertEqual(reverse([.125, .0625, .25]), back([.25, .25, .25]))

    def test_lab_tables(self):
        for wide in (False, True):
            data = lut(wide=wide, pcs=b"Lab ", nodes=neutral(wide),
                       extra=[HALF, (b"B2A1", b2a(wide=wide))])
            forward, reverse = _icc_profile(data, ABS)
            white = forward([1, 0, 0])
            self.assertAlmostEqual(white[1], .5)
            # Y=.5 を逆補正して L*=100。mft2 は旧 Lab 符号化。
            self.assertAlmostEqual(reverse(white)[0], 0xff00 / 65535 if wide else 1)

    def test_missing_d50_and_invalid(self):
        for extra in ([], [wtpt(63190, 65536, 54061)]):
            forward, reverse = _icc_profile(profile(extra=extra), ABS)
            self.assertEqual(forward([1] * 3), _icc_profile(profile())[0]([1] * 3))
            self.assertAlmostEqual(reverse(forward([.25] * 3))[0], .25)
        for bad in (bytes(8), bytes(20), HALF[1][:4] + b"oops" + HALF[1][8:],
                    HALF[1][:-1], wtpt(1, 0, 1)[1], wtpt(-1, 1, 1)[1]):
            data = profile(extra=[(b"wtpt", bad)])
            with self.assertRaises(ValueError):
                _icc_profile(data, ABS)
            self.assertEqual(_icc_profile(data)[0]([1] * 3), _icc_profile(profile())[0]([1] * 3))
        css = rule(data, "--abs").replace("perceptual", ABS)
        self.assertEqual(rows([WHITE, "color-mix(in --abs, black, white)"], css), [FALLBACK] * 2)

    def test_unavailable_inverse(self):
        for extra in ([], [(b"B2A1", bytes(8))]):
            data = lut(extra=[HALF, *extra])
            forward, reverse = _icc_profile(data, ABS)
            self.assertIsNone(reverse)
            self.assertAlmostEqual(forward([1, 1, 1])[1], .5, places=4)
        data = lut(extra=[(b"B2A1", b2a())])
        self.assertIsNone(_icc_profile(data, "perceptual")[1])
        self.assertIsNotNone(_icc_profile(data, ABS)[1])

    def test_perceptual_only_table_one(self):
        data = bytearray(icc_profile(primary(1), extra=[(b"B2A1", b2a())]))
        data[132:136] = b"A2B1"
        css = rule(bytes(data), "--abs")
        # 段6kh: perceptual は A2B0 も行列型タグも無いので無効色。
        self.assertEqual(rows([WHITE], css), ["#000000"])
        self.assertEqual(rows([WHITE], css.replace("perceptual", ABS)), ["#00ff00"])
