"""段6kf　版4以下の変換経路タグの内部失敗を小区分ごとに分類する。

欠落・型違い・規定より短い・LUT のチャンネル数違いは無効プロファイル（不透明な黒）。
予約域の非ゼロ、余分な末尾、未知の関数型、値の異常、版5以上は判定保留のまま。
"""

import struct
import unittest

from kagami import _InvalidICC, _icc_profile, layout
from test_stage6if import RGB, profile, rule
from test_stage6ij import lut
from test_stage6ik import FALLBACK, rows
from test_stage6il import gray
from test_stage6iw import zeros
from test_stage6ix import v5
from test_stage6jq import with_class
from test_stage6jz import BLACK, VALUES, named
from test_stage6kc import ALLOWED, GOOD_RED


IDENT = b"curv" + bytes(8)
XYZ = struct.pack(">4s4xiii", b"XYZ ", 100, 100, 100)


def build(tags, space=b"RGB ", pcs=b"XYZ ", version=4):
    data = bytearray(132 + 12 * len(tags))
    data[8] = version
    data[12:24] = b"mntr" + space + pcs
    data[36:40] = b"acsp"
    struct.pack_into(">I", data, 128, len(tags))
    for i, (name, payload) in enumerate(tags):
        struct.pack_into(">4sII", data, 132 + i * 12, name, len(data), len(payload))
        data.extend(payload + bytes(-len(payload) % 4))
    struct.pack_into(">I", data, 0, len(data))
    return bytes(data)


def matrix(version=4, space=b"RGB ", pcs=b"XYZ ", drop=(), **replace):
    tags = [(c + b"XYZ", struct.pack(">4s4xiii", b"XYZ ", *(round(x * 65536) for x in col)))
            for c, col in zip((b"r", b"g", b"b"), RGB)]
    tags += [(c + b"TRC", IDENT) for c in (b"r", b"g", b"b")]
    return build([(n, replace.get(n.decode(), p)) for n, p in tags if n not in drop], space, pcs, version)


def lut_tag(**kwargs):
    data = lut(nodes=zeros, **kwargs)
    offset, size = struct.unpack_from(">II", data, 136)
    return data[offset:offset + size]


LUT = lut_tag()


def a2b(tag, space=b"RGB ", version=4, name=b"A2B0"):
    return build([(name, tag)], space, b"Lab ", version)


INVALID = {
    # 変換経路のタグが無い
    **{f"missing-{n.decode()}": matrix(drop=(n,)) for n in (b"rXYZ", b"gXYZ", b"bXYZ", b"rTRC", b"gTRC", b"bTRC")},
    "v2-missing-rTRC": matrix(version=2, drop=(b"rTRC",)),
    "rgb-lab-matrix": matrix(pcs=b"Lab "),
    "cmyk-matrix-only": matrix(space=b"CMYK"),
    "gray-no-ktrc": gray(tag=b"gTRC"),
    "empty-rgb": build([]),
    # 型が違う
    "xyz-type": matrix(rXYZ=b"curv" + XYZ[4:]),
    "trc-type": matrix(gTRC=XYZ),
    "ktrc-type": gray(XYZ),
    "a2b-type-xyz": a2b(XYZ + bytes(60)),
    "a2b-type-mba": a2b(b"mBA " + LUT[4:]),
    "a2b-type-mpet": a2b(b"mpet" + LUT[4:]),
    # 規定より短い
    "xyz-short": matrix(rXYZ=XYZ[:-4]),
    "xyz-no-number": matrix(bXYZ=XYZ[:8]),
    "curv-short-header": matrix(rTRC=b"curv" + bytes(4)),
    "curv-short-table": matrix(rTRC=b"curv" + bytes(4) + struct.pack(">IH", 3, 0)),
    "para-short-header": matrix(rTRC=b"para" + bytes(4)),
    "para-short-params": matrix(rTRC=b"para" + bytes(4) + struct.pack(">HHi", 3, 0, 65536)),
    "ktrc-short": gray(b"curv" + bytes(4)),
    "mft1-short": a2b(b"mft1" + bytes(4) + bytes((3, 3)) + bytes(30)),
    "mft2-short": a2b(LUT[:50]),
    "mab-short": a2b(b"mAB " + bytes(4) + bytes((3, 3)) + bytes(18)),
    # LUT のチャンネル数が装置色空間・PCS と合わない
    "lut-inputs": a2b(lut_tag(inputs=4)),
    "lut-outputs": a2b(lut_tag(outputs=4)),
    "lut-rgb-as-cmyk": a2b(LUT, space=b"CMYK"),
    # 段6kh: 指定 intent の表も A2B0 も行列型タグも無い。
    "other-intent-only": a2b(LUT, space=b"CMYK", name=b"A2B2"),
    # 段6ki: 版5の標準接続条件でも順変換の経路が一つも無ければ無効色。
    "v5-missing-rTRC": v5(matrix(drop=(b"rTRC",))),
    "v5-cmyk-matrix-only": v5(matrix(space=b"CMYK")),
}

DEFERRED = {
    "xyz-reserved": matrix(rXYZ=XYZ[:4] + b"\1\0\0\0" + XYZ[8:]),
    "curv-reserved": matrix(rTRC=b"curv\1\0\0\0" + bytes(4)),
    "xyz-extra-number": matrix(rXYZ=XYZ + bytes(12)),
    "curv-trailing": matrix(rTRC=IDENT + bytes(4)),
    "para-unknown-function": matrix(rTRC=b"para" + bytes(4) + struct.pack(">HHi", 5, 0, 65536)),
    "curv-zero-gamma": matrix(rTRC=b"curv" + bytes(4) + struct.pack(">IH", 1, 0)),
    "lut-padding": a2b(LUT[:11] + b"\1" + LUT[12:]),
    "v5-trc-type": v5(matrix(gTRC=XYZ)),
    "v6-missing-rTRC": matrix(version=6, drop=(b"rTRC",)),
}


class TagFailureTests(unittest.TestCase):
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

    def test_valid_and_metadata_unchanged(self):
        # wtpt・desc・cprt などのメタデータの欠落や不備は、変換できるプロファイルを無効にしない。
        for data in (matrix(), profile(), profile(extra=[(b"desc", bytes(8)), (b"wtpt", bytes(8))])):
            self.assertEqual(rows(VALUES, named(data)), GOOD_RED)
        # 参照しない逆変換の不備は順方向に影響しない。
        self.assertEqual(rows(VALUES, named(lut(nodes=zeros, extra=[(b"B2A0", bytes(12))]))),
                         rows(VALUES, named(lut(nodes=zeros))))
        bad = matrix(drop=(b"rTRC",))
        for css in (named(bad + bytes(24576)),
                    "@container (min-width:1px){" + named(bad) + "}",
                    rule(profile(), "--other") * 16 + named(bad)):
            with self.subTest(css=css[:60]):
                self.assertEqual(rows(VALUES, css), [FALLBACK, FALLBACK])

    def test_every_allowed_class(self):
        for signature in ALLOWED:
            with self.subTest(signature=signature):
                data = with_class(matrix(drop=(b"rTRC",)), signature)
                self.assertEqual(rows(VALUES, named(data)), [BLACK, BLACK])

    def test_precedence_syntax_and_composition(self):
        good = named(profile())
        bad = named(matrix(drop=(b"rTRC",)))
        held = named(matrix(rTRC=IDENT + bytes(4)))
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
