"""段6iw　nCLR（多色・可変成分数）の LUT 型 ICC をカスタム色へ接続する回帰。

署名と成分数は ICC.1:2022 表19（2CLR〜9CLR・ACLR〜FCLR = 2〜15色）。
CSS の成分は段6iu・6ivと同じく 0〜1 の値をそのまま表の座標にする。
sRGB 符号化 255 × (1.055 × L^(1/2.4) − 0.055):
L = .0625 → 71 (0x47)、.125 → 99 (0x63)、.25 → 137 (0x89)、.5 → 188 (0xbc)。
"""

import itertools
import struct
import unittest

from kagami import ICC_BYTE_LIMIT, LAB_D50, _icc_profile
from test_stage6if import profile, rule
from test_stage6ij import FALLBACK, IDENTITY, lut, xyz
from test_stage6ik import rows
from test_stage6io import IDENT_CURV, curve_set, icc_profile, mab_tag, make_clut
from test_stage6ip import mba_tag, with_components
from test_stage6is import ABS, SCALE, WTPT


def sig(n):
    return f"{n:X}CLR".encode()


def zeros(node, grid):
    return [0, 0, 0]


def primaries(node, grid):
    # 先頭2成分が赤・緑、3成分以上なら第3成分が青。残りの成分は色に寄与しない。
    values = [float(v) for v in node[:3]] + [0.0] * (3 - len(node[:3]))
    return xyz(values)


def weighted(node, grid):
    # 第 i 成分だけを 1 にすると PCSXYZ の符号値が 2^(14-i) になる。成分の順序を全成分で区別できる。
    return [sum(v << (14 - i) for i, v in enumerate(node))] * 3


def b2a_table(n):
    # 恒等の入力表と2点格子。第 j 出力は PCS の第 (j % 3) 成分 × (j + 1) × 4096 / 65535。
    body = [b"mft2", bytes(4), bytes((3, n, 2, 0)), struct.pack(">9i", *IDENTITY),
            struct.pack(">HH", 2, 2)]
    values = [0, 65535] * 3
    for node in itertools.product(range(2), repeat=3):
        values.extend(node[j % 3] * (j + 1) * 4096 for j in range(n))
    values.extend([0, 65535] * n)
    body.append(struct.pack(f">{len(values)}H", *values))
    return b"".join(body)


def b2a_passthrough(n):
    # 先頭3成分は PCS の符号値そのまま、残りは 0。
    body = [b"mft2", bytes(4), bytes((3, n, 2, 0)), struct.pack(">9i", *IDENTITY),
            struct.pack(">HH", 2, 2)]
    values = [0, 65535] * 3
    for node in itertools.product(range(2), repeat=3):
        values.extend(65535 * node[j] if j < 3 else 0 for j in range(n))
    values.extend([0, 65535] * n)
    body.append(struct.pack(f">{len(values)}H", *values))
    return b"".join(body)


def mab(n, node_fn, prec=1):
    return mab_tag(inputs=n, b_curves=curve_set([IDENT_CURV] * 3),
                   clut=make_clut([2] * n, node_fn, prec),
                   a_curves=curve_set([IDENT_CURV] * n))


class NColorLutTests(unittest.TestCase):
    def check_vector(self, actual, expected, places=7):
        for value, want in zip(actual, expected, strict=True):
            self.assertAlmostEqual(value, want, places=places)

    def test_forward_channel_order(self):
        # mft2 は 11 色、8ビットの mAB は 12 色までが復号後の上限に収まる。
        for n in range(2, 13):
            forms = {}
            if n <= 11:
                forms["mft2"] = lut(channels=n, space=sig(n), nodes=weighted)
                forms["mab16"] = icc_profile(mab(n, lambda node, grids: weighted(node, 2), 2), sig(n))
            else:
                # 12色の PCSXYZ は8ビットの mAB。符号値は /255 で、値は u1Fixed15 の復号を通る。
                forms["mab8"] = icc_profile(mab(n, lambda node, grids: [
                    sum(v << (7 - i % 8) for i, v in enumerate(node)) % 256] * 3), sig(n))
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

    def test_forward_mft1_lab(self):
        # 8ビットの表は PCSLAB のみ。最後の成分が L* を 0〜100 に動かす。
        for n in (2, 3, 5, 12):
            with self.subTest(n=n):
                data = lut(channels=n, space=sig(n), pcs=b"Lab ", wide=False,
                           nodes=lambda node, grid: [255 * node[-1], 128, 128])
                forward, _ = _icc_profile(data)
                self.check_vector(forward([0] * (n - 1) + [1]), LAB_D50)
                self.check_vector(forward([1] * (n - 1) + [0]), [0, 0, 0])
                # L* = 50 → 相対輝度 ((50+16)/116)^3。
                self.check_vector(forward([0] * (n - 1) + [.5]), [w * (66 / 116) ** 3 for w in LAB_D50])

    def test_document_forward(self):
        for n in (2, 3, 4, 7, 11):
            with self.subTest(n=n):
                css = rule(lut(channels=n, space=sig(n), nodes=primaries), "--nclr")
                third = "#bc0089" if n >= 3 else "#bc0000"
                self.assertEqual(rows([
                    "color(--nclr .5 0 0)", "color(--nclr 0% 50%)", "color(--nclr .5 0 .25)",
                    "color(--nclr 2 -1 0 0 0 0 0 0 0 0 0 0 0 0 0 1)", "color(--nclr)",
                ], css), ["#bc0000", "#00bc00", third, "#ff0000", FALLBACK])

    def test_reverse_channel_order(self):
        xyz50 = (.5, .25, .125)
        encoded = [v * 32768 / 65535 for v in xyz50]
        # 順表が登録できない 13 色以上は、逆表だけでは登録しない（test_over_limit）。
        for n in range(2, 12):
            want = [encoded[j % 3] * (j + 1) * 4096 / 65535 for j in range(n)]
            clut = make_clut([2, 2, 2], lambda node, grids: [node[j % 3] * (j + 1) * 4096 for j in range(n)])
            back_mba = mba_tag(outputs=n, b_curves=curve_set([IDENT_CURV] * 3), clut=clut,
                               a_curves=curve_set([IDENT_CURV] * n))
            for form, tag in (("mft2", b2a_table(n)), ("mba", back_mba)):
                with self.subTest(n=n, form=form):
                    data = lut(channels=n, space=sig(n), nodes=zeros, extra=[(b"B2A0", tag)])
                    _, back = _icc_profile(data)
                    self.check_vector(back(xyz50), want)

    def test_document_reverse(self):
        x = "color(xyz-d50 .5 .25 .125)"
        for n in (2, 3, 4, 7):
            with self.subTest(n=n):
                names = [f"c{i}" for i in range(n)]
                data = lut(channels=n, space=sig(n), nodes=primaries, extra=[(b"B2A0", b2a_passthrough(n))])
                css = with_components(data, "--n", ", ".join(names))
                blue = "47" if n >= 3 else "00"
                swapped = " ".join([names[1], names[0], *names[2:]])
                mixed = f"color-mix(in --n, {x}, {x})"
                got = rows([
                    mixed,
                    f"color(from {x} --n {' '.join(names)})",
                    f"color(from {x} --n {swapped})",
                    f"color(from color(--n .25 .125 .0625) --n {' '.join(names)})",
                    f"color-mix(in srgb, {mixed}, {mixed})",
                ], css)
                self.assertEqual(got[0], f"#8963{blue}")
                self.assertEqual(got[1], f"#8963{blue}")
                self.assertEqual(got[2], f"#6389{blue}")
                self.assertNotIn(FALLBACK, got[3:])
                self.assertEqual(got[4], f"#8963{blue}")

    def test_components_count(self):
        data = lut(channels=4, space=b"4CLR", nodes=primaries, extra=[(b"B2A0", b2a_passthrough(4))])
        css = with_components(data, "--n", "a, b, c")
        self.assertEqual(rows(["color(from color(xyz-d50 .5 .25 .125) --n a b c)",
                               "color(--n .5)"], css), [FALLBACK, "#bc0000"])

    def test_intent_and_absolute(self):
        # 0 番は破損。absolute は順逆とも 1 番を選び、XYZ 境界で媒体白色点を補正する。
        for n in (2, 5, 9):
            with self.subTest(n=n):
                data = icc_profile(bytes(8), sig(n), extra=[
                    (b"A2B1", mab(n, lambda node, grids: [65535 * node[0]] * 3, 2)),
                    (b"B2A0", bytes(8)), (b"B2A1", b2a_table(n)), WTPT])
                forward, back = _icc_profile(data, ABS)
                self.check_vector(forward([.25] + [0] * (n - 1)), [.25 * 65535 / 32768 * k for k in SCALE])
                self.check_vector(back(SCALE), [32768 / 65535 * (j + 1) * 4096 / 65535 for j in range(n)])
                # 段6kf: perceptual が選ぶ 0 番は規定より短いので無効色。
                self.assertEqual(rows(["color(--test 1 0)"], rule(data)), ["#000000"])

    def test_broken_and_mismatched(self):
        matrix = (32768, *IDENTITY[1:])
        for n in (2, 3, 6):
            with self.subTest(n=n):
                # 逆表の成分数違いは順変換を残す。順表の成分数違い・長さ違い・非恒等の行列は登録しない。
                forward, back = _icc_profile(lut(channels=n, space=sig(n), nodes=zeros,
                                                 extra=[(b"B2A0", b2a_table(n + 1))]))
                self.assertIsNone(back)
                self.check_vector(forward([0] * n), [0, 0, 0])
                # 段6kf: 順表のチャンネル数違いは無効色。
                for data in (lut(channels=n, space=sig(n), inputs=n + 1, nodes=zeros),
                             lut(channels=n, space=sig(n + 1), nodes=zeros),
                             lut(channels=n, space=sig(n), nodes=zeros, outputs=4)):
                    self.assertEqual(rows(["color(--x 1 0 0)"], rule(data, "--x")), ["#000000"])
                for data in (lut(channels=n, space=sig(n), nodes=zeros, pad=bytes(4)),
                             lut(channels=n, space=sig(n), nodes=zeros, matrix=matrix)):
                    self.assertEqual(rows(["color(--x 1 0 0)"], rule(data, "--x")), [FALLBACK])

    def test_over_limit(self):
        # 13〜15色は2点格子でも復号後の上限を超える。上限は変えず、登録しない。
        for n in (13, 14, 15):
            with self.subTest(n=n):
                # 8ビットの格子だけで上限に達し、ヘッダと曲線を足すと超える。
                self.assertGreaterEqual((1 << n) * 3, ICC_BYTE_LIMIT)
                data = lut(channels=n, space=sig(n), nodes=zeros, wide=False, pcs=b"Lab ")
                with self.assertRaises(ValueError):
                    _icc_profile(data)
                # 成分数だけ大きく宣言した短い表は、格子を確保せず長さの照合で拒否する。
                short = bytearray(mab(2, lambda node, grids: [0, 0, 0]))
                short[8] = n
                with self.assertRaises(ValueError):
                    _icc_profile(icc_profile(bytes(short), sig(n)))

    def test_unsupported(self):
        # 1CLR（主要 CMM 受理）と 規格外署名と版4の LMS は段6kb、LUT を持たない行列型は段6kf で無効色。
        self.assertEqual(rows(["color(--x 1 0 0)"], rule(lut(space=b"1CLR"), "--x")), [FALLBACK])
        for space in (b"0CLR", b"GCLR", b"aCLR", b"MCH3", b"LMS "):
            with self.subTest(space=space):
                self.assertEqual(rows(["color(--x 1 0 0)"], rule(lut(space=space), "--x")), ["#000000"])
        data = bytearray(profile())
        data[16:20] = b"3CLR"
        self.assertEqual(rows(["color(--x 1 0 0)"], rule(bytes(data), "--x")), ["#000000"])


if __name__ == "__main__":
    unittest.main()
