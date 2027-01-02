"""段6iy　ICC.2 nc Nチャンネル装置色空間の LUT 型 ICC をカスタム色へ接続する回帰。

署名 'nc' + 16 ビット成分数（6e630001h〜6e63FFFFh = 1〜65535 成分、0 は無効）は
ICC.2:2019 §6.2（表9）・§7.2.8（表15）の定義（ICC.1 には無い）。
版 5 で、分光 PCS・非標準の接続条件・多要素変換タグを持たないプロファイルだけを登録する。
CSS の成分は段6iu〜6ixと同じく 0〜1 の値をそのまま表の座標にする。
sRGB 符号化 255 × (1.055 × L^(1/2.4) − 0.055):
L = .0625 → 71 (0x47)、.125 → 99 (0x63)、.25 → 137 (0x89)、.5 → 188 (0xbc)。
"""

import struct
import unittest

from kagami import ICC_BYTE_LIMIT, _icc_profile
from test_stage6if import profile, rule
from test_stage6ij import FALLBACK, IDENTITY, lut, xyz
from test_stage6ik import rows
from test_stage6il import gray
from test_stage6io import IDENT_CURV, curve_set, icc_profile, mab_tag, make_clut
from test_stage6ip import mba_tag, with_components
from test_stage6is import ABS, SCALE, WTPT
from test_stage6iw import b2a_passthrough, b2a_table, mab, primaries, weighted, zeros
from test_stage6ix import PCS_D50, v5


def ncsig(n):
    return b"nc" + struct.pack(">H", n)


def nc_lut(n, **kwargs):
    kwargs.setdefault("nodes", primaries)
    return v5(lut(channels=n, space=ncsig(n), **kwargs))


def nc_mab(n, node_fn, prec=2, pcs=b"XYZ ", extra=()):
    return v5(icc_profile(mab(n, node_fn, prec), ncsig(n), pcs, extra))


class NcNChannelLutTests(unittest.TestCase):
    def check_vector(self, actual, expected, places=7):
        for value, want in zip(actual, expected, strict=True):
            self.assertAlmostEqual(value, want, places=places)

    def fallback(self, data):
        self.assertEqual(rows(["color(--x 1 0 0)"], rule(data, "--x")), [FALLBACK])

    def test_minimal_reproduction(self):
        # 赤の丸め（187）は表の PCSXYZ 符号化の精度による。同じ表の RGB プロファイルと一致する。
        for data in (nc_lut(3), lut(nodes=primaries)):
            self.assertEqual(rows(["color(--nc 0.5 0.5 0.5)"], rule(data, "--nc")), ["#bbbcbc"])

    def test_forward_channel_order(self):
        # 1〜11 成分は mft2 と 16 ビット mAB、12 成分は 8 ビット mAB が復号後上限に収まる。
        for n in range(1, 13):
            forms = {}
            if n <= 11:
                forms["mft2"] = nc_lut(n, nodes=weighted)
                forms["mab16"] = nc_mab(n, lambda node, grids: weighted(node, 2), prec=2)
            else:
                forms["mab8"] = nc_mab(n, lambda node, grids: [
                    sum(v << (7 - i % 8) for i, v in enumerate(node)) % 256] * 3, prec=1)
            for form, data in forms.items():
                forward, back = _icc_profile(data)
                self.assertIsNone(back)
                self.assertEqual(forward.channels, n)
                for i in range(n):
                    with self.subTest(n=n, form=form, channel=i):
                        values = [0.0] * n
                        values[i] = 1.0
                        if form == "mab8":
                            want = (1 << (7 - i % 8)) / 255 * 65535 / 32768
                        else:
                            code = 1 << (14 - i)
                            want = code / 32768 if form == "mft2" else code / 65535 * 65535 / 32768
                        self.check_vector(forward(values), [want] * 3)

    def test_forward_pcs_lab(self):
        # 最後の成分が L*（0〜100）、a*・b* は 0。L* = 50 → 相対輝度 ((50+16)/116)^3。
        for n in (1, 3, 5, 12):
            forms = {
                "mft1": nc_lut(n, pcs=b"Lab ", wide=False,
                               nodes=lambda node, grid: [255 * node[-1], 128, 128]),
            }
            if n <= 5:
                forms["mft2"] = nc_lut(n, pcs=b"Lab ",
                                       nodes=lambda node, grid: [0xff00 * node[-1], 0x8000, 0x8000])
                forms["mab"] = nc_mab(n, lambda node, grids: [65535 * node[-1], 0x8080, 0x8080],
                                      prec=2, pcs=b"Lab ")
            for form, data in forms.items():
                with self.subTest(n=n, form=form):
                    forward, _ = _icc_profile(data)
                    self.check_vector(forward([0] * (n - 1) + [1]), PCS_D50)
                    self.check_vector(forward([1] * (n - 1) + [0]), [0, 0, 0])
                    self.check_vector(forward([0] * (n - 1) + [.5]), [w * (66 / 116) ** 3 for w in PCS_D50])

    def test_document_forward(self):
        for n in (1, 2, 3, 4, 7, 11):
            with self.subTest(n=n):
                css = rule(nc_lut(n), "--nc")
                second = "#00bc00" if n >= 2 else "#000000"
                third = "#bc0089" if n >= 3 else "#bc0000"
                self.assertEqual(rows([
                    "color(--nc .5 0 0)", "color(--nc 0% 50%)", "color(--nc .5 0 .25)",
                    "color(--nc 2 -1 0 0 0 0 0 0 0 0 0 0 0 0 0 1)", "color(--nc)",
                ], css), ["#bc0000", second, third, "#ff0000", FALLBACK])

    def test_reverse_channel_order(self):
        xyz50 = (.5, .25, .125)
        encoded = [v * 32768 / 65535 for v in xyz50]
        for n in range(1, 12):
            want = [encoded[j % 3] * (j + 1) * 4096 / 65535 for j in range(n)]
            clut = make_clut([2, 2, 2], lambda node, grids: [node[j % 3] * (j + 1) * 4096 for j in range(n)])
            back_mba = mba_tag(outputs=n, b_curves=curve_set([IDENT_CURV] * 3), clut=clut,
                               a_curves=curve_set([IDENT_CURV] * n))
            for form, tag in (("mft2", b2a_table(n)), ("mba", back_mba)):
                with self.subTest(n=n, form=form):
                    data = nc_lut(n, nodes=zeros, extra=[(b"B2A0", tag)])
                    _, back = _icc_profile(data)
                    self.check_vector(back(xyz50), want)

    def test_document_reverse(self):
        x = "color(xyz-d50 .5 .25 .125)"
        for n in (1, 2, 3, 4, 7):
            with self.subTest(n=n):
                names = [f"c{i}" for i in range(n)]
                data = nc_lut(n, extra=[(b"B2A0", b2a_passthrough(n))])
                css = with_components(data, "--nc", ", ".join(names))
                green = "63" if n >= 2 else "00"
                blue = "47" if n >= 3 else "00"
                mixed = f"color-mix(in --nc, {x}, {x})"
                queries = [
                    mixed,
                    f"color(from {x} --nc {' '.join(names)})",
                    f"color(from color(--nc .25 .125 .0625) --nc {' '.join(names)})",
                    f"color-mix(in srgb, {mixed}, {mixed})",
                ]
                if n >= 2:
                    swapped = " ".join([names[1], names[0], *names[2:]])
                    queries.append(f"color(from {x} --nc {swapped})")
                got = rows(queries, css)
                self.assertEqual(got[0], f"#89{green}{blue}")
                self.assertEqual(got[1], f"#89{green}{blue}")
                self.assertNotEqual(got[2], FALLBACK)
                self.assertEqual(got[3], f"#89{green}{blue}")
                if n >= 2:
                    self.assertEqual(got[4], f"#6389{blue}")

    def test_components_count(self):
        for n, names in ((1, "a, b"), (4, "a, b, c")):
            with self.subTest(n=n):
                data = nc_lut(n, extra=[(b"B2A0", b2a_passthrough(n))])
                css = with_components(data, "--nc", names)
                expr = " ".join(part.strip() for part in names.split(","))
                self.assertEqual(rows([f"color(from color(xyz-d50 .5 .25 .125) --nc {expr})",
                                       "color(--nc .5)"], css), [FALLBACK, "#bc0000"])

    def test_intent_and_absolute(self):
        # 0 番は破損。absolute は順逆とも 1 番を選び、XYZ 境界で媒体白色点を補正する。
        for n in (1, 3, 5, 9):
            with self.subTest(n=n):
                data = v5(icc_profile(bytes(8), ncsig(n), extra=[
                    (b"A2B1", mab(n, lambda node, grids: [65535 * node[0]] * 3, 2)),
                    (b"B2A0", bytes(8)), (b"B2A1", b2a_table(n)), WTPT]))
                forward, back = _icc_profile(data, ABS)
                self.check_vector(forward([.25] + [0] * (n - 1)), [.25 * 65535 / 32768 * k for k in SCALE])
                self.check_vector(back(SCALE), [32768 / 65535 * (j + 1) * 4096 / 65535 for j in range(n)])
                self.fallback(data)

    def test_d50_approximation(self):
        data = v5(nc_lut(3), illuminant=(0xf6d6, 0x10000, round(.8251 * 65536)))
        self.assertEqual(rows(["color(--x 1 0 0)"], rule(data, "--x")), ["#ff0000"])

    def test_requires_iccmax_standard_connection(self):
        good = lut(channels=3, space=ncsig(3), nodes=primaries)
        extras = {name.decode(): nc_lut(3, extra=[(name, bytes(8))])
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

    def test_zero_and_over_limit_channels(self):
        # 0 成分（nc0000）は ICC.2 表 15 の範囲外で無効（段6kb で無効色の黒）。
        zero = v5(lut(channels=3, space=ncsig(0), nodes=zeros))
        with self.assertRaises(ValueError):
            _icc_profile(zero)
        self.assertEqual(rows(["color(--x 1 0 0)"], rule(zero, "--x")), ["#000000"])

        # 13 成分以上は 2 点格子でも復号後上限（24,576 バイト）を超える。上限は変えず登録しない。
        self.assertGreaterEqual((1 << 13) * 3, ICC_BYTE_LIMIT)
        over13 = v5(lut(channels=13, space=ncsig(13), nodes=zeros, wide=False, pcs=b"Lab "))
        with self.assertRaises(ValueError):
            _icc_profile(over13)
        self.fallback(over13)

        # 13・17・255・256・65535 成分を偽装した短い表は格子を確保せず即座に拒否する。
        for n in (13, 17, 255, 256, 65535):
            with self.subTest(n=n):
                short = bytearray(mab(2, lambda node, grids: [0, 0, 0]))
                short[8] = min(n, 255)
                data = v5(icc_profile(bytes(short), ncsig(n)))
                with self.assertRaises(ValueError):
                    _icc_profile(data)
                self.fallback(data)

    def test_unsupported_tables_and_signatures(self):
        matrix = (32768, *IDENTITY[1:])
        cases = {
            "mpet": v5(icc_profile(b"mpet" + bytes(12), ncsig(3))),
            "pcs-nc": nc_lut(3, pcs=ncsig(3)),
            "inputs": nc_lut(3, inputs=4),
            "outputs": nc_lut(3, outputs=4),
            "matrix": nc_lut(3, matrix=matrix),
            "long": nc_lut(3, pad=bytes(4)),
            "matrix-profile": v5(profile()[:16] + ncsig(3) + profile()[20:]),
            "ktrc-profile": v5(gray()[:16] + ncsig(1) + gray()[20:]),
            "upper-NC": v5(lut(space=b"NC\x00\x03", nodes=zeros)),
            "mixed-Nc": v5(lut(space=b"Nc\x00\x03", nodes=zeros)),
            "mcs": v5(lut(space=b"mc\x00\x03", nodes=zeros)),
            "spectral": v5(lut(space=b"rs\x00\x03", nodes=zeros)),
            "mch3": v5(lut(space=b"MCH3", nodes=zeros)),
        }
        # 段6ki: 版5で順変換の経路が無い matrix-profile・ktrc-profile は無効色。
        invalid = {"upper-NC", "mixed-Nc", "mcs", "mch3", "pcs-nc", "matrix-profile", "ktrc-profile"}
        for name, data in cases.items():
            with self.subTest(name=name):
                want = "#000000" if name in invalid else FALLBACK
                self.assertEqual(rows(["color(--x 1 0 0)"], rule(data, "--x")), [want])

    def test_broken_reverse_keeps_forward(self):
        for n in (1, 3, 5):
            with self.subTest(n=n):
                forward, back = _icc_profile(nc_lut(n, nodes=zeros, extra=[(b"B2A0", b2a_table(n + 1))]))
                self.assertIsNone(back)
                self.check_vector(forward([0] * n), [0, 0, 0])

    def test_other_spaces_unchanged(self):
        # 版・照明・タグの条件は ICC.2 署名だけ。既存の装置色空間・行列型・kTRC 型は従来どおり。
        data = lut(nodes=lambda node, grid: xyz(node), extra=[(b"svcn", bytes(8)), (b"D2B0", bytes(8))])
        self.assertEqual(rows(["color(--x 1 0 0)"], rule(data, "--x")), ["#ff0000"])
        self.assertEqual(rows(["color(--x 1 0 0)"], rule(profile(), "--x")), ["#ff0000"])
        self.assertEqual(rows(["color(--x 1)"], rule(gray(), "--x")), ["#ffffff"])


if __name__ == "__main__":
    unittest.main()
