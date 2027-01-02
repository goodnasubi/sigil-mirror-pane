"""段6kg　版4以下の順変換 LUT の内部と値の異常を要素ごとに分類する。

格子点数・表の要素数・精度・要素の組・オフセット・宣言した大きさが読めないものは無効色。
予約域・詰め物・余分な末尾・整列・重なり・未知の関数型・曲線の値は判定保留のまま。
"""

import struct
import unittest

from kagami import _InvalidICC, _icc_profile
from test_stage6ij import lut
from test_stage6ik import FALLBACK, rows
from test_stage6io import (IDENT_CURV, curv_gamma, curve_set, icc_profile, mab_tag, make_clut,
                           para_gamma, srgb_matrix)
from test_stage6iw import zeros
from test_stage6ix import v5
from test_stage6jz import BLACK, VALUES, named
from test_stage6kc import GOOD_RED
from test_stage6kf import matrix


def mft(**kwargs):
    return lut(nodes=zeros, **kwargs)


def patch(data, offset, value):
    """A2B0 タグ内の offset から value を書き込む。"""
    start = struct.unpack_from(">I", data, 136)[0] + offset
    return data[:start] + value + data[start + len(value):]


def resize(data, delta):
    """A2B0 タグの宣言長を delta バイト変える。"""
    size, = struct.unpack_from(">I", data, 140)
    return data[:140] + struct.pack(">I", size + delta) + data[144:]


B = curve_set([IDENT_CURV] * 3)
CLUT = make_clut((2, 2, 2), lambda node, grids: [0, 0, 0])


def mab(**kwargs):
    parts = {"b_curves": B, "clut": CLUT, "a_curves": B, **kwargs}
    return icc_profile(mab_tag(**parts))


def b_only(curve):
    return icc_profile(mab_tag(b_curves=curve_set([curve, IDENT_CURV, IDENT_CURV])))


def offsets(index, value):
    return patch(mab(), 12 + 4 * index, struct.pack(">I", value))


INVALID = {
    # mft1 / mft2
    "mft-grid0": patch(mft(), 10, b"\0"),
    "mft-grid1": patch(mft(), 10, b"\1"),
    "mft-grid-huge": patch(mft(), 10, b"\xff"),
    "mft2-in-entries1": patch(mft(), 48, struct.pack(">H", 1)),
    "mft2-out-entries0": patch(mft(), 50, struct.pack(">H", 0)),
    "mft2-in-entries4097": patch(mft(), 48, struct.pack(">H", 4097)),
    "mft2-truncated": resize(mft(), -2),
    "mft1-truncated": resize(mft(wide=False, pcs=b"Lab "), -1),
    "mft1-xyz-pcs": mft(wide=False),
    # mAB の要素の組とオフセット
    "no-b": offsets(0, 0),
    "matrix-without-m": mab(matrix=srgb_matrix()),
    "m-without-matrix": mab(m_curves=B),
    "a-without-clut": icc_profile(mab_tag(b_curves=B, a_curves=B)),
    "clut-without-a": icc_profile(mab_tag(b_curves=B, clut=CLUT)),
    "no-clut-channels": icc_profile(mab_tag(inputs=4, b_curves=B), space=b"CMYK"),
    "offset-in-header": offsets(0, 16),
    "offset-out-of-range": offsets(3, 0x10000),
    # CLUT・行列
    "clut-grid1": mab(clut=make_clut((1, 2, 2), lambda node, grids: [0, 0, 0])),
    "clut-precision3": mab(clut=CLUT[:16] + b"\3" + CLUT[17:]),
    "clut-truncated": icc_profile(mab_tag(b_curves=B, clut=CLUT[:-2], a_curves=B, order=("B", "A", "clut"))),
    "clut-header-truncated": icc_profile(mab_tag(b_curves=B, clut=CLUT[:16], a_curves=B, order=("B", "A", "clut"))),
    "matrix-truncated": icc_profile(mab_tag(b_curves=B, m_curves=B, matrix=srgb_matrix()[:-4],
                                            order=("B", "M", "mat"))),
    # 内部の曲線
    "curve-signature": b_only(b"xxxx" + bytes(8)),
    "curve-header-truncated": icc_profile(mab_tag(b_curves=IDENT_CURV)),
    "curv-table-truncated": icc_profile(mab_tag(b_curves=B[:-12] + b"curv" + bytes(4) + struct.pack(">I", 4))),
    "para-truncated": icc_profile(mab_tag(b_curves=B[:-12] + b"para" + bytes(4) + struct.pack(">HH", 3, 0))),
    "a-curve-signature": mab(a_curves=curve_set([IDENT_CURV, b"XYZ " + bytes(8), IDENT_CURV])),
}

DEFERRED = {
    "mft-padding": patch(mft(), 11, b"\1"),
    "mft-trailing": mft(pad=bytes(4)),
    "mft-matrix-on-rgb": mft(matrix=(32768, 0, 0, 0, 65536, 0, 0, 0, 65536)),
    "clut-unused-grid": mab(clut=CLUT[:3] + b"\2" + CLUT[4:]),
    "clut-padding": mab(clut=CLUT[:17] + b"\1" + CLUT[18:]),
    "unaligned-offset": icc_profile(b"mAB " + bytes(4) + bytes((3, 3, 0, 0))
                                    + struct.pack(">5I", 34, 0, 0, 0, 0) + bytes(2) + B),
    "overlap": icc_profile(mab_tag(b_curves=B, clut=CLUT[:-4], a_curves=B, order=("B", "clut", "A"))),
    "para-unknown-function": b_only(b"para" + bytes(4) + struct.pack(">HHi", 5, 0, 65536)),
    "curve-reserved": b_only(b"curv\1\0\0\0" + bytes(4)),
    "curve-gamma0": b_only(curv_gamma(0)),
    "para-gamma0": b_only(para_gamma(0)),
    "para-negative-gamma": b_only(para_gamma(-1)),
    "para-a0": b_only(b"para" + bytes(4) + struct.pack(">HH3i", 1, 0, 65536, 0, 0)),
    "trc-gamma0": matrix(rTRC=curv_gamma(0)),
    "trc-para-a0": matrix(rTRC=b"para" + bytes(4) + struct.pack(">HH3i", 1, 0, 65536, 0, 0)),
    "v5-mft-grid1": v5(patch(mft(), 10, b"\1")),
    "v5-clut-precision3": v5(mab(clut=CLUT[:16] + b"\3" + CLUT[17:])),
    "v6-mft-grid1": patch(mft(), 10, b"\1")[:8] + b"\6" + patch(mft(), 10, b"\1")[9:],
}


class LutInternalTests(unittest.TestCase):
    def test_invalid_is_opaque_black(self):
        for label, data in INVALID.items():
            with self.subTest(case=label):
                self.assertEqual(rows(VALUES, named(data)), [BLACK, BLACK])
                with self.assertRaises(_InvalidICC):
                    _icc_profile(data)

    def test_deferred_keeps_previous(self):
        for label, data in DEFERRED.items():
            with self.subTest(case=label):
                self.assertEqual(rows(VALUES, named(data)), [FALLBACK, FALLBACK])

    def test_valid_and_unused_tables_unchanged(self):
        direct = ["color(--a 1 0 0)"]
        good = rows(direct, named(lut()))
        self.assertNotIn(good[0], (FALLBACK, BLACK))
        # 参照しない逆変換や別 intent の表の内部不備は順方向に影響しない。
        for extra in (b"B2A0", b"A2B2"):
            data = lut(extra=[(extra, b"mft2" + bytes(60))])
            self.assertEqual(rows(direct, named(data)), good)
        for data in (mab(), mft(wide=False, pcs=b"Lab ")):
            self.assertNotEqual(rows(direct, named(data)), [FALLBACK])
        bad = INVALID["mft-grid1"]
        for css in (named(bad + bytes(24576)), "@container (min-width:1px){" + named(bad) + "}"):
            self.assertEqual(rows(VALUES, css), [FALLBACK, FALLBACK])

    def test_precedence_syntax_and_composition(self):
        good = named(matrix())
        bad = named(INVALID["mft-grid1"])
        held = named(DEFERRED["mft-padding"])
        self.assertEqual(rows(VALUES, bad + good), GOOD_RED)
        self.assertEqual(rows(VALUES, good + bad), [BLACK, BLACK])
        self.assertEqual(rows(VALUES, good + "@layer low{" + bad + "}"), GOOD_RED)
        self.assertEqual(rows(VALUES, good + held), GOOD_RED)
        self.assertEqual(rows(["color(--a)", "color(from red --a x)"], bad), [FALLBACK] * 2)
        self.assertEqual(rows([
            "color(--a 1 0 0 / 0)", "color-mix(in srgb, color(--a 1), white)",
            "light-dark(color(--a 1), white)", "light-dark(white, color(--a 1))",
            "rgb(from color(--a 1) r g b)",
        ], bad), [BLACK, "#808080", BLACK, "#ffffff", BLACK])
        from kagami import layout
        html = (f"<style>{bad}div{{color:blue;color:color(--a 1)}}"
                "p{border:1px solid currentcolor;background-color:white;"
                "background-color:color(from currentcolor --a r g b)}</style><div><p>A</p></div>")
        row, = [r for r in layout(html.encode(), 320) if r["text"].strip()]
        self.assertEqual((row["color"], row["background"]), (BLACK, BLACK))
        self.assertIn(BLACK, repr(row["borders"]))


if __name__ == "__main__":
    unittest.main()
