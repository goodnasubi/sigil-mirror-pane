"""段6il　GRAY 入力（kTRC）の ICC プロファイルをカスタム色へ接続する回帰。

PCS XYZ では kTRC の値 L が D50 白色点の L 倍になり、順応後は線形 sRGB の (L, L, L)。
sRGB 符号化 255 × (1.055 × L^(1/2.4) − 0.055): .25 → 137 (0x89)、.5 → 188 (0xbc)。
PCS Lab では L* = 100 L で、lab(50% 0 0) は #777777。
"""

import struct
import unittest

from test_stage6if import profile, rule
from test_stage6ik import rows


FALLBACK = "#000080"
IDENTITY = b"curv" + bytes(8)
GAMMA2 = struct.pack(">4s4xIH", b"curv", 1, 512)
PARA2 = struct.pack(">4s4xHHi", b"para", 0, 0, 2 * 65536)


def gray(trc=IDENTITY, pcs=b"XYZ ", tag=b"kTRC", extra=()):
    tags = [(tag, trc), *extra]
    data = bytearray(132 + 12 * len(tags))
    data[8] = 4
    data[12:24] = b"mntrGRAY" + pcs
    data[36:40] = b"acsp"
    struct.pack_into(">I", data, 128, len(tags))
    for i, (name, payload) in enumerate(tags):
        struct.pack_into(">4sII", data, 132 + i * 12, name, len(data), len(payload))
        data.extend(payload + bytes(-len(payload) % 4))
    struct.pack_into(">I", data, 0, len(data))
    return bytes(data)


PROFILES = (rule(gray(), "--gray") + rule(gray(GAMMA2), "--g2") + rule(gray(PARA2), "--para")
            + rule(gray(pcs=b"Lab "), "--lab"))


class GrayProfileTests(unittest.TestCase):
    def check(self, cases, profiles=PROFILES):
        for (value, want), actual in zip(cases, rows([v for v, _ in cases], profiles), strict=True):
            with self.subTest(value=value):
                self.assertEqual(actual, want)

    def test_curves_and_pcs(self):
        self.check([
            ("color(--gray 0)", "#000000"), ("color(--gray .25)", "#898989"),
            ("color(--gray .5)", "#bcbcbc"), ("color(--gray 1)", "#ffffff"),
            ("color(--g2 .5)", "#898989"), ("color(--para 50%)", "#898989"),
            ("color(--lab .5)", "#777777"), ("color(--lab 1)", "#ffffff"),
        ])

    def test_components_and_alpha(self):
        # CSS Color 5 §5: 余りは検証して無視し、0 個は無効。
        self.check([
            ("color(--gray .5 .25)", "#bcbcbc"), ("color(--gray .5 0 0 0 0)", "#bcbcbc"),
            ("color(--gray none)", "#000000"), ("color(--gray calc(.25 * 2))", "#bcbcbc"),
            ("color(--gray 150%)", "#ffffff"), ("color(--gray -1)", "#000000"),
            ("color(--gray .5 / .5)", "#dedede"), ("color(--gray 0 / none)", "#ffffff"),
            ("color(--gray)", FALLBACK), ("color(--gray / .5)", FALLBACK),
            ("color(--gray .5 junk)", FALLBACK), ("color(--undefined .5)", "#000000"),
        ])

    def test_composite_uses(self):
        self.check([
            ("color-mix(in srgb, color(--gray 1) 60%, blue)", "#9999ff"),
            ("light-dark(color(--gray .5), blue)", "#bcbcbc"),
            ("rgb(from color(--gray .5) r g b)", "#bcbcbc"),
            # 逆変換を持たないので、補間色空間と相対色の結果には使えない。
            ("color-mix(in --gray, red, blue)", FALLBACK),
            ("color(from red --gray r)", FALLBACK),
        ], PROFILES.replace("rendering-intent", "components: r, g, b; rendering-intent"))

    def test_invalid_profiles(self):
        matrix_gray = bytearray(profile())
        matrix_gray[16:20] = b"GRAY"
        bad = {
            "no-ktrc": gray(tag=b"gTRC"),
            "matrix-tags": bytes(matrix_gray),
            "curve": gray(b"curv" + bytes(4) + b"xxxx"),
            "range": gray(struct.pack(">4s4xHHiiii", b"para", 2, 0, 65536, 65536, 0, 65536)),
            "a2b0": gray(extra=[(b"A2B0", b"mft2" + bytes(44))]),
            "big": gray() + bytes(24576),
        }
        for name, data in bad.items():
            with self.subTest(name=name):
                # 段6kf: 欠落・チャンネル数違い・規定より短いタグは無効色。
                want = "#000000" if name in ("no-ktrc", "matrix-tags", "curve", "a2b0") else FALLBACK
                self.check([("color(--x .5)", want)], rule(data, "--x"))
        # 段6kh: 逆方向の表だけなら順変換は kTRC を使う。
        value = "color(--x .5)"
        self.assertEqual(rows([value], rule(gray(extra=[(b"B2A0", bytes(12))]), "--x")),
                         rows([value], rule(gray(), "--x")))
        # 段6kc: 不正な PCS は無効色。
        self.check([("color(--x .5)", "#000000")], rule(gray(pcs=b"Luv "), "--x"))


if __name__ == "__main__":
    unittest.main()
