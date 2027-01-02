"""段6ke　版5の分光 PCS 波長範囲欄（104:116）と PCS 非ゼロ時の分光 PCS 欄の整合。

参照実装 iccDEV の CheckHeader が CriticalError とする組は無効プロファイル（不透明な黒）。
整合する分光接続（PCS ゼロ）は未対応なので判定保留、版4以下と版6以上は既存挙動のまま。
"""

import struct
import unittest

from kagami import _InvalidICC, _icc_profile, _icc_tags, layout
from test_stage6if import profile, rule
from test_stage6ij import lut
from test_stage6ik import FALLBACK, rows
from test_stage6iw import zeros
from test_stage6ix import v5
from test_stage6jq import with_class
from test_stage6jz import BLACK, VALUES, named
from test_stage6kc import ALLOWED, GOOD_RED, header


V5 = v5(lut(nodes=zeros))
V5_MAT = header(profile(), b"XYZ ", 5)
NONE = (0, 0, 0)
VIS = (380, 780, 31)
BI = (300, 700, 3)


def ranged(sig, spectral=VIS, bispectral=NONE, base=V5, pcs=bytes(4)):
    buf = bytearray(header(base, pcs, 5, sig))
    buf[104:116] = struct.pack(">eeHeeH", *spectral, *bispectral)
    return bytes(buf)


def sig(prefix, channels):
    return prefix + channels.to_bytes(2, "big")


def sp(channels, prefix=b"rs"):
    return sig(prefix, channels)


# (分光 PCS 署名, 波長範囲, 双分光の波長範囲)
CONSISTENT = {
    "rs31": (sp(31), VIS, NONE),
    "ts2": (sp(2, b"ts"), (380, 780, 2), NONE),
    "es31": (sp(31, b"es"), VIS, NONE),
    "bs93": (sp(93, b"bs"), VIS, BI),
    "sm768": (sp(768, b"sm"), VIS, BI),
}
INCONSISTENT = {
    "rs31-all-zero": (sp(31), NONE, NONE),
    "rs31-steps30": (sp(31), (380, 780, 30), NONE),
    "ts1-steps1": (sp(1, b"ts"), (380, 780, 1), NONE),
    "es31-end-equals-start": (sp(31, b"es"), (380, 380, 31), NONE),
    "rs31-reversed": (sp(31), (780, 380, 31), NONE),
    "rs31-nan": (sp(31), (380, float("nan"), 31), NONE),
    "rs31-inf": (sp(31), (380, float("inf"), 31), NONE),
    "rs31-bispectral-set": (sp(31), VIS, BI),
    "bs92-product": (sp(92, b"bs"), VIS, BI),
    "bs93-no-bispectral": (sp(93, b"bs"), VIS, NONE),
    "bs31-bisteps1": (sp(31, b"bs"), VIS, (300, 700, 1)),
    "bs93-bireversed": (sp(93, b"bs"), VIS, (700, 300, 3)),
    "sm768-no-range": (sp(768, b"sm"), NONE, NONE),
    "sm768-no-bispectral": (sp(768, b"sm"), VIS, NONE),
}


class SpectralRangeTests(unittest.TestCase):
    def assert_black(self, data):
        with self.assertRaises(_InvalidICC):
            _icc_tags(data)
        self.assertEqual(rows(VALUES, named(data)), [BLACK, BLACK])

    def test_inconsistent_range_is_opaque_black(self):
        for label, args in INCONSISTENT.items():
            for pcs, base in ((bytes(4), V5), (b"XYZ ", V5_MAT)):
                with self.subTest(case=label, pcs=pcs):
                    self.assert_black(ranged(*args, base=base, pcs=pcs))

    def test_consistent_range(self):
        for label, args in CONSISTENT.items():
            with self.subTest(case=label):
                # PCS ゼロは分光接続が未対応なので保留、測色 PCS があれば従来どおり変換する。
                held = ranged(*args)
                with self.assertRaises(ValueError) as caught:
                    _icc_profile(held)
                self.assertNotIsInstance(caught.exception, _InvalidICC)
                self.assertEqual(rows(VALUES, named(held)), [FALLBACK, FALLBACK])
                self.assertEqual(rows(VALUES, named(ranged(*args, base=V5_MAT, pcs=b"XYZ "))), GOOD_RED)

    def test_invalid_signature_with_colorimetric_pcs(self):
        for signature in (b"xxxx", b"RS\x00\x1f", sp(0), b"\x00\x00\x00\x1f"):
            with self.subTest(signature=signature):
                self.assert_black(ranged(signature, base=V5_MAT, pcs=b"XYZ "))

    def test_unchanged_sections(self):
        # 版5で分光 PCS 欄がゼロなら、範囲欄が非ゼロでも警告どまりで従来どおり。
        self.assertEqual(rows(VALUES, named(ranged(bytes(4), base=V5_MAT, pcs=b"XYZ "))), GOOD_RED)
        # 版4以下の 100:116 は予約域。版6以上は将来版。
        for version in (2, 4, 6):
            for signature in (b"xxxx", sp(31)):
                with self.subTest(version=version, signature=signature):
                    data = header(profile(), b"XYZ ", version, signature)
                    self.assertEqual(rows(VALUES, named(data)), GOOD_RED)
        self.assertEqual(rows(VALUES, named(header(profile(), bytes(4), 6, sp(31)))), [FALLBACK, FALLBACK])
        bad = ranged(sp(31), NONE)
        for css in (named(bad + bytes(24576)),
                    "@container (min-width:1px){" + named(bad) + "}",
                    rule(profile(), "--other") * 16 + named(bad)):
            with self.subTest(css=css[:60]):
                self.assertEqual(rows(VALUES, css), [FALLBACK, FALLBACK])

    def test_every_allowed_class(self):
        for signature in ALLOWED:
            with self.subTest(signature=signature):
                base = with_class(V5_MAT, signature)
                self.assert_black(ranged(sp(31), NONE, base=base, pcs=b"XYZ "))
                self.assertEqual(rows(["color(--a 1 0 0)"], named(ranged(sp(31), base=base, pcs=b"XYZ "))),
                                 ["#ff0000"])

    def test_precedence_syntax_and_composition(self):
        good = named(profile())
        bad = named(ranged(sp(31), NONE))
        held = named(ranged(sp(31)))
        self.assertEqual(rows(VALUES, bad + good), GOOD_RED)
        self.assertEqual(rows(VALUES, good + bad), [BLACK, BLACK])
        self.assertEqual(rows(VALUES, good + "@layer low{" + bad + "}"), GOOD_RED)
        self.assertEqual(rows(VALUES, good + held), GOOD_RED)
        self.assertEqual(rows([
            "color(--a)", "color(--a 1, 0)", "color(from red --a x)",
            "color(from red --a alpha)", "color-mix(in --a, red, blue)",
        ], bad), [FALLBACK] * 5)
        self.assertEqual(rows([
            "color(--a 1 0 0 / 0)", "color(from red --a r g b / none)",
            "color-mix(in srgb, color(--a 1), white)",
            "light-dark(color(--a 1), white)", "light-dark(white, color(--a 1))",
            "rgb(from color(--a 1) r g b)",
        ], bad), [BLACK, BLACK, "#808080", BLACK, "#ffffff", BLACK])
        html = (f"<style>{bad}div{{color:blue;color:color(--a 1)}}"
                "p{border:1px solid currentcolor;background-color:white;"
                "background-color:color(from currentcolor --a r g b)}</style><div><p>A</p></div>")
        row, = [r for r in layout(html.encode(), 320) if r["text"].strip()]
        self.assertEqual((row["color"], row["background"]), (BLACK, BLACK))
        self.assertIn(BLACK, repr(row["borders"]))


if __name__ == "__main__":
    unittest.main()
