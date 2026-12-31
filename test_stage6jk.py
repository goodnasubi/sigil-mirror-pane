"""段6jk　g=2・3 曲線を含む c2sp・s2cp 恒等判定の多項式証明による限定拡張。

matf と cvst（g=1・2・3）の合成は Q[X, Y, Z] の多項式写像になる。float32 の
格納値を有理数のまま展開し、次数・項数・ビット長・倍精度上限の範囲で (X, Y, Z)
と厳密に一致する場合だけ恒等と認める。clut・xclt や非整数指数は引き続き未対応。
"""

import struct
import unittest

from kagami import _icc_profile
from test_stage6if import profile as matrix_profile, rule
from test_stage6ij import FALLBACK
from test_stage6ik import rows
from test_stage6il import gray as ktrc_gray
from test_stage6is import ABS, SCALE, WTPT
from test_stage6iw import b2a_passthrough, weighted
from test_stage6ix import v5
from test_stage6iy import nc_lut
from test_stage6jc import WHITE, profile
from test_stage6jd import IDENTITY, element, mpet
from test_stage6jf import RGB, curves
from test_stage6jg import clut
from test_stage6jh import UINT8, xclt

ONE = (1, 1, 0, 0)
GRAY = mpet(3, 3, element(WHITE))
WIDEN = element((*IDENTITY, (1, 1, 1)))
NARROW = element(tuple((*row, 0) for row in IDENTITY))
PASS = clut((2, 2, 2), 3, lambda x, y, z: (x, y, z))
XPASS = xclt((2, 2, 2), 3, lambda x, y, z: (x, y, z), UINT8)


def shear(target, source, curve, sign=1):
    """target 成分に sign * curve(source) を足す 3→4→4→3 の三角写像要素列。"""
    src_row = tuple(1 if i == source else 0 for i in range(3))
    widen = element((*IDENTITY, src_row))
    cv = curves(*(ONE if i < 3 else curve for i in range(4)))
    narrow = element(tuple(
        tuple((sign if j == 3 and i == target else (1 if i == j else 0)) for j in range(4))
        for i in range(3)
    ))
    return widen, cv, narrow


# 1. 余剰チャネルで g=2・3 を通して破棄する形。
DISCARD_G2 = mpet(3, 3, WIDEN, curves(ONE, ONE, ONE, (2, 1, 0, 0)), NARROW)
DISCARD_G3 = mpet(3, 3, WIDEN, curves(ONE, ONE, ONE, (3, 1, -0.5, 0.25)), NARROW)

# 2. 三角写像とその逆変換（g=2・g=3）の合成。
SHEAR_G2 = mpet(3, 3, *shear(1, 0, (2, 2, -1, 0.5), 1), *shear(1, 0, (2, 2, -1, 0.5), -1))
SHEAR_G3 = mpet(3, 3, *shear(2, 0, (3, 1, 0.5, -0.25), 1), *shear(2, 0, (3, 1, 0.5, -0.25), -1))

# 3. 2段ネストした三角写像（中間次数ちょうど 9 = 上限境界）。
NESTED_DEG9 = mpet(
    3, 3,
    *shear(1, 0, (3, 1, 0, 0), 1),
    *shear(2, 1, (3, 1, 0, 0), 1),
    *shear(2, 1, (3, 1, 0, 0), -1),
    *shear(1, 0, (3, 1, 0, 0), -1),
)

# 4. 全チャネルが g=2 を通過し ((v+1)^2 - (v-1)^2) / 4 = v で線形復元する形。
SPLIT_G2 = element((
    (1, 0, 0), (1, 0, 0),
    (0, 1, 0), (0, 1, 0),
    (0, 0, 1), (0, 0, 1),
))
PAIR_G2 = curves((2, 1, 1, 0), (2, 1, -1, 0), (2, 1, 1, 0), (2, 1, -1, 0),
                 (2, 1, 1, 0), (2, 1, -1, 0))
MERGE_G2 = element((
    (0.25, -0.25, 0, 0, 0, 0),
    (0, 0, 0.25, -0.25, 0, 0),
    (0, 0, 0, 0, 0.25, -0.25),
))
ALL_G2_CANCEL = mpet(3, 3, SPLIT_G2, PAIR_G2, MERGE_G2)

# 5. a=0 の退化曲線（定数生成）と後続 matf の定数打ち消し。
DEGEN_CONST = mpet(
    3, 3,
    WIDEN,
    curves(ONE, ONE, ONE, (2, 0, 1.5, 0.75)),
    element(((1, 0, 0, 1), (0, 1, 0, 0), (0, 0, 1, 0)), (-3, 0, 0)),
)

IDENTITIES = [
    DISCARD_G2,
    DISCARD_G3,
    SHEAR_G2,
    SHEAR_G3,
    NESTED_DEG9,
    ALL_G2_CANCEL,
    DEGEN_CONST,
]


class PolynomialIdentityTests(unittest.TestCase):
    def rejected(self, data, intent="relative-colorimetric"):
        with self.assertRaises(ValueError):
            _icc_profile(data, intent)

    def test_reproduction(self):
        # 最小再現: g=2 曲線を含む厳密恒等 c2sp が登録され、フォールバックしない。
        for tag in (DISCARD_G2, ALL_G2_CANCEL):
            with self.subTest(tag=tag):
                css = rule(profile(GRAY, extra=[(b"c2sp", tag)]), "--g23")
                self.assertEqual(rows(["color(--g23 0.5 0.5 0.5)"], css), ["#bcbcbc"])

    def test_identity_both_directions(self):
        plain = profile(GRAY, extra=[(b"B2A0", GRAY), WTPT])
        for tag in IDENTITIES:
            data = profile(GRAY, extra=[(b"c2sp", tag), (b"s2cp", tag), (b"B2A0", GRAY), WTPT])
            for intent in ("relative-colorimetric", ABS):
                with self.subTest(tag=tag, intent=intent):
                    forward, back = _icc_profile(data, intent)
                    expected_forward, expected_back = _icc_profile(plain, intent)
                    self.assertEqual(forward([0.5] * 3), expected_forward([0.5] * 3))
                    self.assertEqual(back([0.25] * 3), expected_back([0.25] * 3))

    def test_rejected_nonidentity_and_limits(self):
        # float32 の 1/6 は厳密でないため ((X+1)^3 + (X-1)^3 - 2X^3) * (1/6) は恒等でない。
        sixth = struct.unpack(">f", struct.pack(">f", 1 / 6))[0]
        approx_cubic = mpet(
            3, 3,
            element(((1, 0, 0), (1, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1))),
            curves((3, 1, 1, 0), (3, 1, -1, 0), (3, 1, 0, 0), ONE, ONE),
            element((
                (sixth, sixth, -2 * sixth, 0, 0),
                (0, 0, 0, 1, 0),
                (0, 0, 0, 0, 1),
            )),
        )
        # 微小な定数ずれは許容差ゼロで拒否する。
        tiny_bias = mpet(
            3, 3, SPLIT_G2, PAIR_G2,
            element(((0.25, -0.25, 0, 0, 0, 0),
                     (0, 0, 0.25, -0.25, 0, 0),
                     (0, 0, 0, 0, 0.25, -0.25)), (2 ** -100, 0, 0)),
        )
        # 次数上限超過: 余剰チャネルで 2乗→2乗→3乗（次数 12 > 9）してから破棄。
        over_degree = mpet(
            3, 3, WIDEN,
            curves(ONE, ONE, ONE, (2, 1, 0, 0)),
            curves(ONE, ONE, ONE, (2, 1, 0, 0)),
            curves(ONE, ONE, ONE, (3, 1, 0, 0)),
            NARROW,
        )
        # 項数上限超過: (X+Y+Z+1)^6 は次数 6 だが 84 項 (> 64) になる。
        over_terms = mpet(
            3, 3,
            element((*IDENTITY, (1, 1, 1)), (0, 0, 0, 1)),
            curves(ONE, ONE, ONE, (2, 1, 0, 0)),
            curves(ONE, ONE, ONE, (3, 1, 0, 0)),
            NARROW,
        )
        # 途中オーバーフロー: 2^120 を 3乗→3乗すると次数 9 のまま 2^1080 が倍精度上限を超える。
        over_float = mpet(
            3, 3, WIDEN,
            curves(ONE, ONE, ONE, (3, 2 ** 120, 0, 0)),
            curves(ONE, ONE, ONE, (3, 1, 0, 0)),
            NARROW,
        )
        # 要素数上限超過（33 個）。
        over_elements = mpet(
            3, 3, WIDEN,
            *([curves(ONE, ONE, ONE, ONE)] * 30),
            curves(ONE, ONE, ONE, (2, 1, 0, 0)),
            NARROW,
        )
        # 総演算回数上限超過（_ICC_PCC_MAX_OPS = 2048）:
        # 4 番目チャネルで 20 項の 3 次式を作り 255 成分へ広げてから破棄（数学上は恒等）。
        widen_255 = element((
            (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0),
            *([(0, 0, 0, 1)] * 252),
        ))
        narrow_255 = element(tuple(
            tuple(1 if j == i else 0 for j in range(255)) for i in range(3)
        ))
        over_ops = mpet(
            3, 3,
            element((*IDENTITY, (1, 1, 1)), (0, 0, 0, 1)),
            curves(ONE, ONE, ONE, (3, 1, 0, 0)),
            widen_255,
            narrow_255,
        )
        # 非整数指数（g=0.5, g=1/3）は _icc_cvst の形式で拒否する。
        half_pow = mpet(3, 3, curves(*[(2, 1, 0, 0)] * 3), curves(*[(0.5, 1, 0, 0)] * 3))
        third_pow = mpet(3, 3, curves(*[(3, 1, 0, 0)] * 3), curves(*[(1 / 3, 1, 0, 0)] * 3))

        for tag in [
            mpet(3, 3, RGB),
            mpet(3, 3, curves(*[(3, 1, 0, 0)] * 3)),
            approx_cubic,
            tiny_bias,
            over_degree,
            over_terms,
            over_float,
            over_elements,
            over_ops,
            half_pow,
            third_pow,
            mpet(3, 3, WIDEN, curves(ONE, ONE, ONE, (2, 1, 0, 0)), NARROW, PASS),
            mpet(3, 3, WIDEN, curves(ONE, ONE, ONE, (2, 1, 0, 0)), NARROW, XPASS),
        ]:
            for name in (b"c2sp", b"s2cp"):
                with self.subTest(name=name, tag=tag):
                    self.rejected(profile(GRAY, extra=[(name, tag)]))

        # 総演算回数超過の細工鎖は時間切れにならずフォールバックする。
        self.assertEqual(
            rows(["color(--g23 0.5 0.5 0.5)"],
                 rule(profile(GRAY, extra=[(b"c2sp", over_ops), (b"s2cp", over_ops)]), "--g23")),
            [FALLBACK],
        )

        # 要素数ちょうど 32（g=2 曲線を含む）は受理する。
        exact_elements = mpet(
            3, 3, WIDEN,
            *([curves(ONE, ONE, ONE, ONE)] * 29),
            curves(ONE, ONE, ONE, (2, 1, 0, 0)),
            NARROW,
        )
        _icc_profile(profile(GRAY, extra=[(b"c2sp", exact_elements)]))

    def test_damaged_nonstandard_and_existing(self):
        # 破損した c2sp・s2cp は拒否する。
        def patch(body, pos, value):
            return body[:pos] + value + body[pos + len(value):]

        cv_g2 = curves(ONE, ONE, ONE, (2, 1, 0, 0))
        for bad in [
            DISCARD_G2[:-4],
            mpet(3, 3, WIDEN, patch(cv_g2, 64, struct.pack(">f", float("nan"))), NARROW),
            mpet(3, 3, WIDEN, patch(cv_g2, 68, struct.pack(">f", float("inf"))), NARROW),
            mpet(3, 3, WIDEN, curves(ONE, ONE, ONE, (1, 1, 0.5, 0)), NARROW),
        ]:
            for name in (b"c2sp", b"s2cp"):
                with self.subTest(name=name, bad=bad):
                    self.rejected(profile(GRAY, extra=[(name, bad)]))

        # 非標準条件（版4・分光 PCS・D50 逸脱・非標準 svcn）は拒否しフォールバックする。
        data = profile(GRAY, extra=[(b"c2sp", SHEAR_G2), (b"s2cp", SHEAR_G3)])
        _icc_profile(data)
        for bad in [
            v5(data, version=4),
            v5(data, spectral=b"rs00"),
            v5(data, illuminant=(0, 65536, 0)),
            profile(GRAY, extra=[(b"c2sp", SHEAR_G2), (b"svcn", bytes(60))]),
        ]:
            self.rejected(bad)
        self.assertEqual(
            rows(["color(--g23 0.5 0.5 0.5)"], rule(v5(data, spectral=b"rs00"), "--g23")),
            [FALLBACK],
        )

        # 既存装置色空間（nc 4成分 LUT）・rendering-intent・absolute 白色点補正との整合。
        extra = [(b"B2A0", b2a_passthrough(4)), WTPT]
        plain_nc = nc_lut(4, nodes=weighted, extra=extra)
        with_pcc = nc_lut(4, nodes=weighted, extra=[*extra, (b"c2sp", SHEAR_G2), (b"s2cp", ALL_G2_CANCEL)])
        for intent in ("perceptual", "relative-colorimetric", "saturation", ABS):
            with self.subTest(intent=intent):
                forward, back = _icc_profile(with_pcc, intent)
                expected_forward, expected_back = _icc_profile(plain_nc, intent)
                self.assertEqual(forward([0, 0, 0, 1]), expected_forward([0, 0, 0, 1]))
                xyz = [0.5 * s for s in (SCALE if intent == ABS else (1, 1, 1))]
                self.assertEqual(back(xyz), expected_back(xyz))

        # 行列型・kTRC 型と、逆表だけ破損時に順方向を残す既存挙動が変わらない。
        self.assertEqual(rows(["color(--mat 0.5 0.5 0.5)"], rule(matrix_profile(), "--mat")),
                         ["#bbbcbc"])
        self.assertEqual(rows(["color(--gray 0.5)"], rule(ktrc_gray(), "--gray")),
                         ["#bcbcbc"])
        broken_b2a = profile(GRAY, extra=[(b"c2sp", DISCARD_G3), (b"B2A0", GRAY[:-4])])
        forward, back = _icc_profile(broken_b2a)
        self.assertIsNone(back)
        self.assertEqual(forward([0.5] * 3), _icc_profile(profile(GRAY))[0]([0.5] * 3))


if __name__ == "__main__":
    unittest.main()
