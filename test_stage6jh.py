"""段6jh　mpet 内の xclt（拡張 CLUT）要素を clut・matf・cvst と表順に適用する。

格子値の型は float32・float16・uint16・uint8。整数型は最大値で割る。
期待値は手計算できる値を使う。
"""

import itertools
import struct
import unittest

from kagami import _icc_profile
from test_stage6if import rule
from test_stage6ij import FALLBACK
from test_stage6ik import rows
from test_stage6is import ABS, SCALE, WTPT
from test_stage6ix import v5
from test_stage6iy import ncsig
from test_stage6jc import WHITE, pcs_xyz, profile
from test_stage6jd import IDENTITY, element, mpet
from test_stage6jf import curves
from test_stage6jg import clut

FLOAT32, FLOAT16, UINT16, UINT8 = range(4)
CODES = {FLOAT32: "f", FLOAT16: "e", UINT16: "H", UINT8: "B"}


def xclt_raw(grids, outputs, values, storage=FLOAT32):
    # values は格納する値そのもの（整数型は符号値）。
    head = struct.pack(">4sIHHHH16s", b"xclt", 0, len(grids), outputs, storage, 0, bytes(grids))
    return head + struct.pack(f">{len(values)}{CODES[storage]}", *values)


def xclt(grids, outputs, function, storage=FLOAT32):
    axes = [[i / (g - 1) for i in range(g)] for g in grids]
    values = [v for point in itertools.product(*axes) for v in function(*point)]
    if storage == UINT16:
        values = [round(v * 65535) for v in values]
    elif storage == UINT8:
        values = [round(v * 255) for v in values]
    return xclt_raw(grids, outputs, values, storage)


def aligned(inputs, outputs, *elements, tail=True):
    # iccDEV の Write と同じく、要素長に含めない 0 で次の 4 バイト境界まで埋める。
    offset = 16 + 8 * len(elements)
    table = body = b""
    for index, item in enumerate(elements):
        padding = bytes(-len(item) % 4) if tail or index + 1 < len(elements) else b""
        table += struct.pack(">II", offset, len(item))
        body += item + padding
        offset += len(item) + len(padding)
    head = struct.pack(">4sIHHI", b"mpet", 0, inputs, outputs, len(elements))
    return head + table + body


def square(x):
    return (0, 0.25, 1)[round(2 * x)]


def identity(x, y, z):
    return x, y, z


SQUARES = xclt((3, 3, 3), 3, lambda *p: map(square, p))
GRAY = mpet(3, 3, SQUARES, element(WHITE))
PASS = xclt((2, 2, 2), 3, identity)


class MpetXclutTests(unittest.TestCase):
    def check_vector(self, actual, expected, places=7):
        for value, want in zip(actual, expected, strict=True):
            self.assertAlmostEqual(value, want, places=places)

    def rejected(self, data):
        with self.assertRaises(ValueError):
            _icc_profile(data)

    def test_reproduction(self):
        css = rule(profile(GRAY), "--mpetxclt")
        self.assertEqual(rows(["color(--mpetxclt 0.5 0.5 0.5)"], css), ["#898989"])

    def test_storage_types(self):
        # 格子の端が (low, high) の 1 次元の表。中点は両端の平均。
        cases = ((FLOAT32, (-0.5, 1.5), (-0.5, 1.5)), (FLOAT16, (-0.5, 1.5), (-0.5, 1.5)),
                 (UINT16, (13107, 65535), (0.2, 1)), (UINT8, (51, 255), (0.2, 1)))
        for storage, codes, (low, high) in cases:
            with self.subTest(storage=storage):
                values = [code for code in codes for _ in range(3)]
                tag = aligned(1, 3, xclt_raw((2,), 3, values, storage))
                forward, _ = _icc_profile(profile(tag, b"GRAY"))
                self.check_vector(forward([0]), [low] * 3)
                self.check_vector(forward([0.5]), [(low + high) / 2] * 3)
                self.check_vector(forward([1]), [high] * 3)
                back_table = xclt_raw((2, 2, 2), 3, [codes[0]] * 12 + [codes[1]] * 12, storage)
                _, back = _icc_profile(profile(GRAY, extra=[(b"B2A0", aligned(3, 3, back_table))]))
                # 装置の成分は逆変換の最後に 0〜1 へ収める。
                self.check_vector(back((0.5, 0.5, 0.5)),
                                  [min(1, max(0, (low + high) / 2))] * 3)

    def test_interpolation_and_axis_order(self):
        corner = xclt((2, 2, 2), 3, lambda x, y, z: (x * y * z,) * 3, UINT8)
        forward, _ = _icc_profile(profile(mpet(3, 3, corner)))
        self.check_vector(forward([0.5] * 3), [0.125] * 3)
        uneven = xclt((2, 3, 5), 3, identity, FLOAT16)
        forward, _ = _icc_profile(profile(aligned(3, 3, uneven)))
        self.check_vector(forward([0.25, 0.75, 0.625]), [0.25, 0.75, 0.625])

    def test_clipping(self):
        # 入力は格子の範囲 0〜1 に切り詰め、格子値と後段は切り詰めない。
        double = element(((2, 0, 0), (0, 2, 0), (0, 0, 2)), (0, -1, 0))
        wide = xclt((2, 2, 2), 3, lambda x, y, z: (4 * x, 4 * y - 2, 4 * z), FLOAT16)
        quarter = element(((0.25, 0, 0), (0, 0.25, 0), (0, 0, 0.25)))
        forward, _ = _icc_profile(profile(aligned(3, 3, double, wide)))
        self.check_vector(forward([0.75, 0.25, 0.25]), [4, -2, 2])
        forward, _ = _icc_profile(profile(aligned(3, 3, wide, quarter)))
        self.check_vector(forward([1, 0, 0.5]), [1, -0.5, 0.5])

    def test_mixed_both_directions(self):
        down = xclt((2, 2, 2), 1, lambda x, y, z: (x,), UINT8)
        up = clut((3,), 3, lambda g: (g, 2 * g, 1 - g))
        a2b = aligned(3, 3, curves((2, 1, 0, 0), (2, 1, 0, 0), (2, 1, 0, 0)), down, up,
                      element(IDENTITY))
        b2a = aligned(3, 3, PASS, clut((3, 3, 3), 3, lambda *p: map(square, p)), SQUARES)
        forward, back = _icc_profile(profile(a2b, extra=[(b"B2A0", b2a)]))
        self.check_vector(forward([0.5, 1, 1]), [0.25, 0.5, 0.75])
        self.check_vector(back((0.5, 1, 0)), [0.125, 1, 0])
        # 装置 4 成分と nc の 2 成分。
        a2b = mpet(4, 3, xclt((2, 2, 2, 2), 3, lambda c, m, y, k: (c, m, k)))
        b2a = mpet(3, 4, xclt((2, 2, 2), 4, lambda x, y, z: (x, y, z, x), UINT16))
        forward, back = _icc_profile(profile(a2b, b"CMYK", extra=[(b"B2A0", b2a)]))
        self.assertEqual(forward.channels, 4)
        self.check_vector(forward([0.25, 0.5, 1, 0.75]), [0.25, 0.5, 0.75])
        self.check_vector(back((0.25, 0.5, 0.75)), [0.25, 0.5, 0.75, 0.25])
        a2b = mpet(2, 3, xclt((2, 2), 3, lambda x, y: (x, y, x * y)))
        forward, _ = _icc_profile(profile(a2b, ncsig(2)))
        self.check_vector(forward([0.5, 0.5]), [0.5, 0.5, 0.25])

    def test_alignment_padding(self):
        # 2 格子点 × 1 出力の uint8 は 34 バイトで、後ろに 2 バイトの詰め物が要る。
        narrow = xclt_raw((2,), 1, (0, 255), UINT8)
        self.assertEqual(len(narrow), 34)
        widen = element(((WHITE[0][0],), (1,), (WHITE[2][2],)))
        for tag in (aligned(1, 3, narrow, widen), aligned(1, 3, narrow, widen, tail=False)):
            forward, _ = _icc_profile(profile(tag, b"GRAY"))
            self.check_vector(forward([0.25])[1:2], [0.25])
        head = element(((1, 0, 0),))
        for tail in (True, False):
            forward, _ = _icc_profile(profile(aligned(3, 3, head, narrow, widen, tail=tail)))
            self.check_vector(forward([0.5, 0, 0])[1:2], [0.5])
        # 末尾の要素は詰め物の有無のどちらも受理する。
        last = xclt_raw((2,), 3, (0, 0, 0, 255, 255, 255), UINT8)
        for tail in (True, False):
            forward, _ = _icc_profile(profile(aligned(1, 3, last, tail=tail), b"GRAY"))
            self.check_vector(forward([0.5]), [0.5] * 3)
        good = aligned(1, 3, narrow, widen)
        start = 32 + len(narrow)  # mpet の頭と位置表 32 バイトの後の要素の終わり
        bad = [good[:start] + b"\x00\x01" + good[start + 2:], mpet(1, 3, narrow, widen),
               aligned(1, 3, last) + bytes(4), aligned(1, 3, last, tail=False) + b"\x00",
               aligned(1, 3, last, tail=False) + b"\x00\x01",
               # xclt 以外の要素の後ろには詰め物を認めない。
               mpet(3, 3, element(IDENTITY)) + bytes(4)]
        for tag in bad:
            with self.subTest(tag=tag):
                space = b"GRAY" if tag[8:10] == b"\x00\x01" else b"RGB "
                self.rejected(profile(tag, space))

    def test_lab_pcs(self):
        lab = xclt((2, 2, 2), 3, lambda x, y, z: (100 * x, 256 * y - 128, 256 * z - 128))
        normalize = element(((1 / 128, 0, 0), (0, 1 / 256, 0), (0, 0, 1 / 256)), (0, 0.5, 0.5))
        forward, back = _icc_profile(profile(
            mpet(3, 3, lab), pcs=b"Lab ", extra=[(b"B2A0", mpet(3, 3, normalize, PASS))]))
        self.check_vector(forward([0.5, 0.75, 0.25]), pcs_xyz(50, 64, -64))
        self.check_vector(back(pcs_xyz(64, 64, -64)), [0.5, 0.75, 0.25], places=6)

    def test_intents(self):
        tag = mpet(3, 3, SQUARES)
        data = profile(mpet(3, 3, SQUARES, SQUARES),
                       extra=[(b"A2B1", tag), (b"B2A1", tag), WTPT])
        for intent in ("perceptual", "saturation"):
            self.check_vector(_icc_profile(data, intent)[0]([0.5] * 3), [0.125] * 3)
        forward, back = _icc_profile(data, ABS)
        self.check_vector(forward([0.5] * 3), [0.25 * s for s in SCALE])
        self.check_vector(back([0.5 * s for s in SCALE]), [0.25] * 3)

    def test_conditions(self):
        for name in (b"c2sp", b"s2cp"):
            with self.subTest(name=name):
                self.rejected(profile(GRAY, extra=[(name, mpet(3, 3, PASS))]))
        # 段6jj・6jl: D2B2・B2D2 は形式を確認できれば受理し、saturation では実行する。
        for name in (b"D2B2", b"B2D2"):
            data = profile(GRAY, extra=[(name, mpet(3, 3, PASS))])
            _icc_profile(data)
            _icc_profile(data, "saturation")
        for data in (v5(profile(GRAY), spectral=b"rs00"), v5(profile(GRAY), version=4),
                     profile(GRAY, extra=[(b"svcn", bytes(60))])):
            self.rejected(data)
        # 段6ki: A2B3・B2A3 を持つ mpet も接続する。
        _icc_profile(profile(GRAY, extra=[(b"A2B3", mpet(3, 3, PASS))]))
        self.assertIsNotNone(_icc_profile(profile(GRAY, extra=[(b"B2A0", GRAY), (b"B2A3", GRAY)]))[1])

    def test_damaged(self):
        def patch(pos, value, body=PASS):
            return body[:pos] + value + body[pos + len(value):]

        def header(inputs, outputs, grids, data=b""):
            return struct.pack(">4sIHHHH16s", b"xclt", 0, inputs, outputs, 0, 0, grids) + data

        bad = [PASS[:i] for i in (12, 28, 31, 32, len(PASS) - 4)]
        bad += [PASS + bytes(4), patch(0, b"calc"), patch(7, b"\x01"), patch(9, b"\x02"),
                patch(11, b"\x02"), patch(11, b"\x00"),
                # 格子値の型（未定義と、長さの合わない型）と予約域。
                patch(13, b"\x04"), patch(12, b"\x01"), patch(13, b"\x01"), patch(13, b"\x02"),
                patch(13, b"\x03"), patch(15, b"\x01"), patch(14, b"\x01"),
                # 格子点数。
                patch(16, b"\x01"), patch(16, b"\x00"), patch(16, b"\x03"), patch(19, b"\x02"),
                patch(31, b"\x01"), header(3, 3, bytes([255] * 3))]
        for storage, values in ((FLOAT32, (float("nan"), float("inf"), float("-inf"))),
                                (FLOAT16, (float("nan"), float("inf"), float("-inf")))):
            for value in values:
                bad.append(xclt_raw((2, 2, 2), 3, (value,) + (0,) * 23, storage))
        tags = [mpet(3, 3, item) for item in bad]
        tags += [mpet(3, 3, element(((1, 0, 0), (0, 1, 0))), PASS),
                 mpet(3, 3, element(((1, 0, 0),) * 17), header(17, 3, bytes([2] * 16)))]
        for tag in tags:
            with self.subTest(tag=tag[:64]):
                self.rejected(profile(tag))
                forward, back = _icc_profile(profile(GRAY, extra=[(b"B2A0", tag)]))
                self.assertIsNone(back)
                self.check_vector(forward([0.5] * 3)[1:2], [0.25])
        self.assertEqual(rows(["color(--x 1 0 0)"], rule(profile(tags[-1]), "--x")), [FALLBACK])

    def test_nonfinite_intermediate(self):
        huge = element(((3e38,) * 3,) * 3)
        forward, _ = _icc_profile(profile(mpet(3, 3, *[huge] * 9, PASS)))
        with self.assertRaises(ValueError):
            forward([1, 1, 1])


if __name__ == "__main__":
    unittest.main()
