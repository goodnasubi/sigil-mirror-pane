"""段6ix　LMS 装置色空間の LUT 型 ICC をカスタム色へ接続する回帰。

署名 'LMS ' は ICC.2:2019 表15（ICC.1 には無い）。版5で、分光 PCS・非標準の接続条件・
多要素変換タグを持たないプロファイルだけを登録する。
CSS の成分は段6iu〜6iwと同じく 0〜1 の値をそのまま表の座標にする。
sRGB 符号化 255 × (1.055 × L^(1/2.4) − 0.055):
L = .0625 → 71 (0x47)、.125 → 99 (0x63)、.25 → 137 (0x89)、.5 → 188 (0xbc)。
"""

import struct
import unittest

from kagami import _icc_profile
from test_stage6if import profile, rule
from test_stage6ij import FALLBACK, IDENTITY, lut, xyz
from test_stage6ik import rows
from test_stage6io import IDENT_CURV, curve_set, icc_profile, mab_tag, make_clut
from test_stage6ip import mba_tag, with_components
from test_stage6is import ABS, SCALE, WTPT
from test_stage6iw import b2a_passthrough, b2a_table, primaries, weighted, zeros

D50 = (0xf6d6, 0x10000, 0xd32d)
PCS_D50 = tuple(v / 65536 for v in D50)


def v5(data, version=5, illuminant=D50, spectral=bytes(4)):
    data = bytearray(data)
    data[8] = version
    struct.pack_into(">iii", data, 68, *illuminant)
    data[100:104] = spectral
    # 段6ke: 分光 PCS を持つ例は、署名の数に合う波長範囲も書く。
    if spectral[:2] in (b"rs", b"ts", b"es"):
        struct.pack_into(">eeH", data, 104, 380, 780, int.from_bytes(spectral[2:], "big"))
    return bytes(data)


def lms(**kwargs):
    kwargs.setdefault("nodes", primaries)
    return v5(lut(space=b"LMS ", **kwargs))


def mab(node_fn, pcs=b"XYZ ", extra=()):
    tag = mab_tag(b_curves=curve_set([IDENT_CURV] * 3), clut=make_clut([2] * 3, node_fn, 2),
                  a_curves=curve_set([IDENT_CURV] * 3))
    return v5(icc_profile(tag, b"LMS ", pcs, extra))


def mba(node_fn):
    return mba_tag(b_curves=curve_set([IDENT_CURV] * 3), clut=make_clut([2] * 3, node_fn, 2),
                   a_curves=curve_set([IDENT_CURV] * 3))


class LmsLutTests(unittest.TestCase):
    def check_vector(self, actual, expected, places=7):
        for value, want in zip(actual, expected, strict=True):
            self.assertAlmostEqual(value, want, places=places)

    def fallback(self, data):
        self.assertEqual(rows(["color(--x 1 0 0)"], rule(data, "--x")), [FALLBACK])

    def test_minimal_reproduction(self):
        # 赤の丸め（187）は表の PCSXYZ 符号化の精度による。同じ表の RGB プロファイルと一致する。
        for data in (lms(), lut(nodes=primaries)):
            self.assertEqual(rows(["color(--lms 0.5 0.5 0.5)"], rule(data, "--lms")), ["#bbbcbc"])

    def test_forward_channel_order(self):
        # L・M・S の順。i 番目だけを 1 にすると PCSXYZ の符号値は 2^(14-i)。
        forms = {
            "mft2": (lms(nodes=weighted), lambda code: code / 32768),
            "mab": (mab(lambda node, grids: weighted(node, 2)),
                    lambda code: code / 65535 * 65535 / 32768),
        }
        for form, (data, decode) in forms.items():
            forward, back = _icc_profile(data)
            self.assertIsNone(back)
            self.assertEqual(forward.channels, 3)
            for i in range(3):
                with self.subTest(form=form, channel=i):
                    values = [0.0] * 3
                    values[i] = 1.0
                    self.check_vector(forward(values), [decode(1 << (14 - i))] * 3)

    def test_forward_pcs_lab(self):
        # 第3成分が L*、a*・b* は 0。L* = 50 → 相対輝度 ((50+16)/116)^3。
        forms = {
            "mft1": lms(pcs=b"Lab ", wide=False, nodes=lambda node, grid: [255 * node[2], 128, 128]),
            "mft2": lms(pcs=b"Lab ", nodes=lambda node, grid: [0xff00 * node[2], 0x8000, 0x8000]),
            "mab": mab(lambda node, grids: [65535 * node[2], 0x8080, 0x8080], b"Lab "),
        }
        for form, data in forms.items():
            with self.subTest(form=form):
                forward, _ = _icc_profile(data)
                self.check_vector(forward([0, 0, 1]), PCS_D50)
                self.check_vector(forward([1, 1, 0]), [0, 0, 0])
                self.check_vector(forward([0, 0, .5]), [w * (66 / 116) ** 3 for w in PCS_D50])

    def test_document_forward(self):
        self.assertEqual(rows([
            "color(--lms .5 0 0)", "color(--lms 0% 50%)", "color(--lms .5 0 .25)",
            "color(--lms 2 -1 0 9)", "color(--lms)",
        ], rule(lms(), "--lms")), ["#bc0000", "#00bc00", "#bc0089", "#ff0000", FALLBACK])

    def test_document_reverse(self):
        x = "color(xyz-d50 .5 .25 .125)"
        passthrough = mba(lambda node, grids: [65535 * v for v in node])
        for form, data in (("mft2", lms(extra=[(b"B2A0", b2a_passthrough(3))])),
                           ("mba", mab(lambda node, grids: primaries(node, 2),
                                       extra=[(b"B2A0", passthrough)]))):
            with self.subTest(form=form):
                _, back = _icc_profile(data)
                self.check_vector(back((.5, .25, .125)),
                                  [v * 32768 / 65535 for v in (.5, .25, .125)], places=4)
                mixed = f"color-mix(in --lms, {x}, {x})"
                got = rows([
                    mixed,
                    f"color(from {x} --lms l m s)",
                    f"color(from {x} --lms m l s)",
                    f"color-mix(in srgb, {mixed}, {mixed})",
                ], with_components(data, "--lms", "l, m, s"))
                self.assertEqual(got, ["#896347", "#896347", "#638947", "#896347"])

    def test_intent_and_absolute(self):
        # 0 番は破損。absolute は順逆とも 1 番を選び、XYZ 境界で媒体白色点を補正する。
        first = mab_tag(b_curves=curve_set([IDENT_CURV] * 3),
                        clut=make_clut([2] * 3, lambda node, grids: [65535 * node[0]] * 3, 2),
                        a_curves=curve_set([IDENT_CURV] * 3))
        data = v5(icc_profile(bytes(8), b"LMS ", extra=[
            (b"A2B1", first), (b"B2A0", bytes(8)), (b"B2A1", b2a_table(3)), WTPT]))
        forward, back = _icc_profile(data, ABS)
        self.check_vector(forward([.25, 0, 0]), [.25 * 65535 / 32768 * k for k in SCALE])
        self.check_vector(back(SCALE), [32768 / 65535 * (j + 1) * 4096 / 65535 for j in range(3)])
        self.fallback(data)  # perceptual は破損した 0 番を選ぶ。

    def test_d50_approximation(self):
        data = v5(lms(), illuminant=(0xf6d6, 0x10000, round(.8251 * 65536)))
        self.assertEqual(rows(["color(--x 1 0 0)"], rule(data, "--x")), ["#ff0000"])

    def test_requires_iccmax_standard_connection(self):
        good = lut(space=b"LMS ", nodes=primaries)
        extras = {name.decode(): lms(extra=[(name, bytes(8))])
                  for name in (b"svcn", b"c2sp", b"s2cp", b"D2B0", b"D2B3", b"B2D0", b"B2D1")}
        bad = {
            "v2": v5(good, version=2),
            "v4": v5(good, version=4),
            "no-illuminant": v5(good, illuminant=(0, 0, 0)),
            "d65": v5(good, illuminant=(0xf351, 0x10000, 0x116cc)),
            "spectral-pcs": v5(good, spectral=b"rs\x00\x1f"),
            **extras,
        }
        for name, data in bad.items():
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    _icc_profile(data)
                want = "#000000" if name in ("v2", "v4") else FALLBACK
                self.assertEqual(rows(["color(--x 1 0 0)"], rule(data, "--x")), [want])

    def test_unsupported_tables(self):
        matrix = (32768, *IDENTITY[1:])
        cases = {
            "mpet": v5(icc_profile(b"mpet" + bytes(12), b"LMS ")),
            "pcs-lms": lms(pcs=b"LMS "),
            "inputs": lms(inputs=4),
            "outputs": lms(outputs=4),
            "matrix": lms(matrix=matrix),
            "long": lms(pad=bytes(4)),
            "matrix-profile": v5(profile()[:16] + b"LMS " + profile()[20:]),
            "mcs": v5(lut(space=b"mc\x00\x03", nodes=zeros)),
        }
        for name, data in cases.items():
            with self.subTest(name=name):
                # 段6ki: 版5で順変換の経路が無い matrix-profile は無効色。
                want = "#000000" if name in ("mcs", "pcs-lms", "matrix-profile") else FALLBACK
                self.assertEqual(rows(["color(--x 1 0 0)"], rule(data, "--x")), [want])

    def test_broken_reverse_keeps_forward(self):
        forward, back = _icc_profile(lms(extra=[(b"B2A0", b2a_table(4))]))
        self.assertIsNone(back)
        self.check_vector(forward([0, 0, 0]), [0, 0, 0])

    def test_other_spaces_unchanged(self):
        # 版・照明・タグの条件は 'LMS ' だけ。他の装置色空間は従来どおり登録する。
        data = lut(nodes=lambda node, grid: xyz(node), extra=[(b"svcn", bytes(8)), (b"D2B0", bytes(8))])
        self.assertEqual(rows(["color(--x 1 0 0)"], rule(data, "--x")), ["#ff0000"])


if __name__ == "__main__":
    unittest.main()
