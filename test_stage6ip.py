"""段6ip　mBA（lutBToAType）逆変換 ICC プロファイルをカスタム色へ接続する回帰。

sRGB 符号化 255 × (1.055 × L^(1/2.4) − 0.055):
L = .03125 → 49 (0x31)、.0625 → 71 (0x47)、.125 → 99 (0x63)、
.25 → 137 (0x89)、.5 → 188 (0xbc)、.75 → 225 (0xe1)、
.875 → 240 (0xf0)、.9375 → 248 (0xf8)。
ICC v4 PCSXYZ は u1Fixed15（XYZ × 32768 / 65535）、
PCSLAB は L* / 100、(a* + 128) / 255、(b* + 128) / 255（a* = b* = 0 が 128 / 255 = 0x8080）。
"""

import struct
import unittest

from kagami import layout
from test_stage6if import RGB, rule
from test_stage6ij import cmyk, lut, xyz
from test_stage6ik import rows
from test_stage6im import b2a as b2a_mft2
from test_stage6io import (
    FALLBACK,
    IDENT_CURV,
    curv_gamma,
    curv_table,
    curve_set,
    icc_profile,
    lab_v4,
    mab_tag,
    make_clut,
    para_gamma,
    srgb_matrix,
)

X = "color(xyz-d50 .5 .25 .125)"


def _inv3(m):
    a, b, c = m[0]
    d, e, f = m[1]
    g, h, i = m[2]
    det = a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g)
    return [
        [(e * i - f * h) / det, (c * h - b * i) / det, (b * f - c * e) / det],
        [(f * g - d * i) / det, (a * i - c * g) / det, (c * d - a * f) / det],
        [(d * h - e * g) / det, (b * g - a * h) / det, (a * e - b * d) / det],
    ]


def srgb_inv_matrix(offset=(0.0, 0.0, 0.0)):
    # PCSXYZ u1Fixed15 → 線形 sRGB（srgb_matrix の逆行列）。
    m_fwd = [[v * (32768 / 65535) for v in row] for row in zip(*RGB)]
    m_inv = _inv3(m_fwd)
    nums = [round(v * 65536) for row in m_inv for v in row]
    nums.extend(round(v * 65536) for v in offset)
    return struct.pack(">12i", *nums)


def mba_tag(inputs=3, outputs=3, b_curves=None, matrix=None, m_curves=None, clut=None, a_curves=None,
            order=("B", "mat", "M", "clut", "A")):
    return b"mBA " + mab_tag(
        inputs=inputs, outputs=outputs,
        b_curves=b_curves, matrix=matrix, m_curves=m_curves, clut=clut, a_curves=a_curves,
        order=order,
    )[4:]


def with_components(profile_bytes, name, components):
    return rule(profile_bytes, name).replace(
        "rendering-intent", f"components: {components}; rendering-intent"
    )


# 最小再現用: A2B0=mAB (線形sRGB→PCSXYZ), B2A0=mBA (PCSXYZ→線形sRGB)
A2B_RGB_MAB = mab_tag(
    b_curves=curve_set([IDENT_CURV] * 3),
    matrix=srgb_matrix(),
    m_curves=curve_set([IDENT_CURV] * 3),
)
MBA_RGB_INV = mba_tag(
    b_curves=curve_set([IDENT_CURV] * 3),
    matrix=srgb_inv_matrix(),
    m_curves=curve_set([IDENT_CURV] * 3),
)
PROF_RGB_MBA = icc_profile(A2B_RGB_MAB, extra=[(b"B2A0", MBA_RGB_INV)])

# CMYK: A2B0=mAB, B2A0=mBA (B(3本) + 16-bit CLUT(2^3→4: c,m,y=PCS, k=0) + A(4本))
A2B_CMYK_MAB = mab_tag(
    inputs=4,
    b_curves=curve_set([IDENT_CURV] * 3),
    clut=make_clut((2, 2, 2, 2), lambda node, grids: cmyk(node, 2), prec=2),
    a_curves=curve_set([IDENT_CURV] * 4),
)
MBA_CMYK = mba_tag(
    outputs=4,
    b_curves=curve_set([IDENT_CURV] * 3),
    clut=make_clut((2, 2, 2), lambda node, grids: [65535 * node[0], 65535 * node[1], 65535 * node[2], 0], prec=2),
    a_curves=curve_set([IDENT_CURV] * 4),
)
PROF_CMYK_MBA = icc_profile(A2B_CMYK_MAB, space=b"CMYK", extra=[(b"B2A0", MBA_CMYK)])

# GRAY: A2B0=mAB (入力1→無彩色XYZ), B2A0=mBA (B(3本) + 16-bit CLUT(2^3→1: Y=node[1]) + A(1本))
A2B_GRAY_MAB = mab_tag(
    inputs=1,
    b_curves=curve_set([IDENT_CURV] * 3),
    clut=make_clut((2,), lambda node, grids: xyz([float(node[0])] * 3), prec=2),
    a_curves=curve_set([IDENT_CURV]),
)
MBA_GRAY = mba_tag(
    outputs=1,
    b_curves=curve_set([IDENT_CURV] * 3),
    clut=make_clut((2, 2, 2), lambda node, grids: [65535 * node[1]], prec=2),
    a_curves=curve_set([IDENT_CURV]),
)
PROF_GRAY_MBA = icc_profile(A2B_GRAY_MAB, space=b"GRAY", extra=[(b"B2A0", MBA_GRAY)])

PROFILES = (
    with_components(PROF_RGB_MBA, "--mba", "r, g, b")
    + with_components(PROF_CMYK_MBA, "--cmyk", "c, m, y, k")
    + with_components(PROF_GRAY_MBA, "--gray", "k")
)


class MbaInverseTests(unittest.TestCase):
    def check(self, cases, profiles=PROFILES):
        got = rows([value for value, _ in cases], profiles)
        for (value, want), actual in zip(cases, got, strict=True):
            with self.subTest(value=value):
                self.assertEqual(actual, want)

    def test_minimal_repro_and_rgb_roundtrip(self):
        # Issue #528 最小再現: 線形 sRGB の red(1,0,0) と blue(0,0,1) の半々 → (.5, 0, .5) → #bc00bc。
        self.check([
            ("color(--mba 0.5 0.25 0)", "#bc8900"),
            ("color-mix(in --mba, red, blue)", "#bc00bc"),
            ("color(from red --mba r g b)", "#ff0000"),
            ("color(from red --mba b g r)", "#0000ff"),
            ("color(from red --mba calc(r * 0.5) g b)", "#bc0000"),
            ("color(from red --mba r)", "#ff0000"),
            ("color(from red --mba r g b 0.5)", "#ff0000"),
            ("color(from red --mba r g b / 0.5)", "#ff8080"),
        ])

    def test_all_four_allowed_stage_combinations_and_order(self):
        half_curv = curv_table((0, 32768))
        # 1) B のみ（恒等曲線: X=(.5, .25, .125) → PCSXYZ符号化 (.25, .125, .0625) → #896347）
        b_only = icc_profile(A2B_RGB_MAB, extra=[(b"B2A0", mba_tag(b_curves=curve_set([IDENT_CURV] * 3)))])
        # 1b) B のみ（半分曲線: (.25, .125, .0625) → (.125, .0625, .03125) → #634731）
        b_half = icc_profile(A2B_RGB_MAB, extra=[(b"B2A0", mba_tag(b_curves=curve_set([half_curv] * 3)))])
        # 2) B + 行列 + M（14バイト curv_gamma(2.0) の4バイト境界パディング＋オフセット付き行列）
        #    X=(.5, .25, .125) → PCSXYZ (.25, .125, .0625)
        #    → B(gamma=2): (.0625, .015625, .00390625)
        #    → 行列(対角 2.0 + オフセット (.125, 0, 0)): R = 0.125 + 0.125 = 0.25
        #    → M(恒等): R = 0.25 → G, B は 0 固定にするため行列の 2,3 行を 0 にする → #890000。
        mat_r_only = struct.pack(
            ">12i",
            round(2.0 * 65536), 0, 0,
            0, 0, 0,
            0, 0, 0,
            round(0.125 * 65536), 0, 0,
        )
        b_mat_m = icc_profile(A2B_RGB_MAB, extra=[(b"B2A0", mba_tag(
            b_curves=curve_set([curv_gamma(2.0), para_gamma(2.0), curv_gamma(2.0)]),
            matrix=mat_r_only,
            m_curves=curve_set([IDENT_CURV] * 3),
        ))])
        # 3) B + CLUT + A（非等間隔格子 (2, 3, 2) の 16-bit CLUT、セクション並び順を変えたタグ）
        #    入力 color(xyz-d50 1 1 0) → PCSXYZ (.5, .5, 0)
        #    G チャンネルは 3 点 (0, 0.25, 1.0) の中央なので 0.25 → (.5, .25, 0) → #bc8900。
        def asym_node(node, grids):
            return [
                round(node[0] / (grids[0] - 1) * 65535),
                round((0.0, 0.25, 1.0)[node[1]] * 65535),
                round(node[2] / (grids[2] - 1) * 65535),
            ]

        b_clut_a = icc_profile(A2B_RGB_MAB, extra=[(b"B2A0", mba_tag(
            b_curves=curve_set([IDENT_CURV] * 3),
            clut=make_clut((2, 3, 2), asym_node, prec=2),
            a_curves=curve_set([IDENT_CURV] * 3),
            order=("A", "clut", "B"),
        ))])
        # 4) 全 5 段（B → 行列 → M → CLUT → A）の非可換順序検証。
        #    入力 color(xyz-d50 1 0 0) → PCSXYZ (.5, 0, 0)
        #    → B(gamma=2): (.25, 0, 0)
        #    → 行列(恒等 + オフセット (.25, 0, 0)): (.5, 0, 0)
        #    → M(×0.5): (.25, 0, 0)
        #    → CLUT(恒等 2x2x2): (.25, 0, 0)
        #    → A(×0.5): (.125, 0, 0) → #630000。
        #    （誤って mAB 順 A→CLUT→M→行列→B なら (0.5→0.25→0.25→0.125→0.375→0.140625) で #690000）
        mat_shift = struct.pack(
            ">12i",
            65536, 0, 0,
            0, 65536, 0,
            0, 0, 65536,
            round(0.25 * 65536), 0, 0,
        )
        id_clut = make_clut((2, 2, 2), lambda node, grids: [65535 * n for n in node], prec=2)
        all_five = icc_profile(A2B_RGB_MAB, extra=[(b"B2A0", mba_tag(
            b_curves=curve_set([para_gamma(2.0)] * 3),
            matrix=mat_shift,
            m_curves=curve_set([half_curv] * 3),
            clut=id_clut,
            a_curves=curve_set([half_curv] * 3),
            order=("A", "clut", "M", "mat", "B"),
        ))])
        # 5) 完全に同じ範囲を共有する B と M カーブ（正当な共有は許可）。
        shared_curves = curve_set([IDENT_CURV] * 3)
        shared_mba = (
            struct.pack(">4s4sBBHIIIII", b"mBA ", bytes(4), 3, 3, 0, 32, 32 + len(shared_curves), 32, 0, 0)
            + shared_curves + srgb_inv_matrix()
        )
        prof_shared = icc_profile(A2B_RGB_MAB, extra=[(b"B2A0", shared_mba)])

        profiles = (
            with_components(b_only, "--b", "r, g, b")
            + with_components(b_half, "--bh", "r, g, b")
            + with_components(b_mat_m, "--bmm", "r, g, b")
            + with_components(b_clut_a, "--bca", "r, g, b")
            + with_components(all_five, "--all5", "r, g, b")
            + with_components(prof_shared, "--sh", "r, g, b")
        )
        self.check([
            (f"color(from {X} --b r g b)", "#896347"),
            (f"color(from {X} --bh r g b)", "#634731"),
            (f"color(from {X} --bmm r g b)", "#890000"),
            ("color(from color(xyz-d50 1 1 0) --bca r g b)", "#bc8900"),
            ("color(from color(xyz-d50 1 0 0) --all5 r g b)", "#630000"),
            ("color-mix(in --sh, red, blue)", "#bc00bc"),
        ], profiles)

    def test_cmyk_and_gray_and_lab_v4_encoding(self):
        # PCS Lab v4 符号化（L*/100, (a*+128)/255, (b*+128)/255）の逆変換。
        # A2B0 は第 1 成分だけが L* を動かす（a*=b*=0 固定）。
        const_zero_ab = curv_table((0x8080, 0x8080))
        a2b_lab_rgb = mab_tag(b_curves=curve_set([IDENT_CURV, const_zero_ab, const_zero_ab]))
        # B2A0 (mBA): 8-bit CLUT の恒等表。lab(50% 25 0) → (.5, 153/255, 128/255)。
        mba_lab8 = mba_tag(
            b_curves=curve_set([IDENT_CURV] * 3),
            clut=make_clut((2, 2, 2), lambda node, grids: [255 * n for n in node], prec=1),
            a_curves=curve_set([IDENT_CURV] * 3),
        )
        # B2A0 (mBA): B のみ（16-bit 相当の連続曲線）。lab(50% 25 0) でも v4 符号化で 153/255 (= 0.6) → L*=60 → #919191。
        mba_lab_b = mba_tag(b_curves=curve_set([IDENT_CURV] * 3))
        # GRAY + PCS Lab: A2B0=mAB (L*=100k, a*=b*=0), B2A0=mBA (L* をそのまま k へ)。
        a2b_lab_gray = mab_tag(
            inputs=1,
            b_curves=curve_set([IDENT_CURV] * 3),
            clut=make_clut((2,), lambda node, grids: lab_v4(100.0 * node[0], 0.0, 0.0, prec=2), prec=2),
            a_curves=curve_set([IDENT_CURV]),
        )
        mba_lab_gray = mba_tag(
            outputs=1,
            b_curves=curve_set([IDENT_CURV] * 3),
            clut=make_clut((2, 2, 2), lambda node, grids: [65535 * node[0]], prec=2),
            a_curves=curve_set([IDENT_CURV]),
        )
        prof_lab8 = icc_profile(a2b_lab_rgb, pcs=b"Lab ", extra=[(b"B2A0", mba_lab8)])
        prof_lab_b = icc_profile(a2b_lab_rgb, pcs=b"Lab ", extra=[(b"B2A0", mba_lab_b)])
        prof_glab = icc_profile(a2b_lab_gray, space=b"GRAY", pcs=b"Lab ", extra=[(b"B2A0", mba_lab_gray)])

        profiles = (
            PROFILES
            + with_components(prof_lab8, "--lab8", "r, g, b")
            + with_components(prof_lab_b, "--labb", "r, g, b")
            + with_components(prof_glab, "--glab", "k")
        )
        self.check([
            # CMYK: X=(.5, .25, .125) → c,m,y,k = (.25, .125, .0625, 0) → 線形 RGB (.75, .875, .9375) → #e1f0f8
            (f"color(from {X} --cmyk c m y k)", "#e1f0f8"),
            (f"color(from {X} --cmyk k k k k c)", "#ffffff"),
            (f"color-mix(in --cmyk, {X}, {X})", "#e1f0f8"),
            (f"color-mix(in --cmyk, color-mix(in --cmyk, {X}, {X}), {X})", "#d6dde4"),
            # GRAY: red の Y (D50) ≒ 0.2225 → PCSXYZ Y ≒ 0.11125 → k ≒ 0.11125 → #5e5e5e
            # 入れ子: 内側の結果 (Y ≒ 0.11125) を再逆変換すると k ≒ 0.055625、white (Y=1.0) は k ≒ 0.5。
            # 平均 k ≒ 0.2778 → sRGB 符号化 144 (0x90) → #909090。
            ("color-mix(in --gray, red, blue)", "#4b4b4b"),
            ("color(from red --gray k)", "#5e5e5e"),
            ("color-mix(in --gray, color(from red --gray k), white)", "#909090"),
            # PCS Lab v4 符号化（lut16 旧来符号化の #767676 / #909090 とは異なり #777777 / #919191）
            ("color(from lab(50% 25 0) --lab8 r g b)", "#777777"),
            ("color(from lab(50% 25 0) --lab8 g g g)", "#919191"),
            ("color(from lab(50% 25 0) --labb r g b)", "#777777"),
            ("color(from lab(50% 25 0) --labb g g g)", "#919191"),
            ("color-mix(in --glab, lab(20% 0 0), lab(80% 0 0))", "#777777"),
            ("color(from lab(50% 25 -10) --glab k)", "#777777"),
        ], profiles)

    def test_mixed_a2b_and_b2a_formats(self):
        # A2B0 が mft2 で B2A0 が mBA、および A2B0 が mAB で B2A0 が mft2 の両方を維持。
        mft2_with_mba = lut(3, extra=[(b"B2A0", MBA_RGB_INV)])
        mab_with_mft2 = icc_profile(A2B_RGB_MAB, extra=[(b"B2A0", b2a_mft2())])
        profiles = (
            with_components(mft2_with_mba, "--m2mba", "r, g, b")
            + with_components(mab_with_mft2, "--mabm2", "r, g, b")
        )
        self.check([
            ("color(--m2mba 0.5 0.25 0)", "#bc8900"),
            ("color-mix(in --m2mba, red, blue)", "#bc00bc"),
            ("color(from red --m2mba r g b)", "#ff0000"),
            ("color(--mabm2 0.5 0.25 0)", "#bc8900"),
            (f"color-mix(in --mabm2, {X}, {X})", "#896347"),
            (f"color(from {X} --mabm2 r g b)", "#896347"),
        ], profiles)

    def test_variables_borders_table_cells_alpha_and_current_color(self):
        self.check([
            ("color-mix(in --mba, color(from red --mba r g b), blue)", "#bc00bc"),
            ("color-mix(in --mba, rgb(255 0 0 / 0.5), blue 0%)", "#ff8080"),
            (f"color(from {X} --cmyk c m y k / 0.5)", "#f0f8fc"),
        ])
        html = (
            f"<style>{PROFILES}"
            "div{--c:color-mix(in --mba, red, blue);border:1px solid var(--c)}"
            "p{color:red;border:1px solid color(from currentColor --mba b g r)}"
            "</style>"
            "<div>A</div><p>C</p>"
            '<table style="background-color:yellow"><col style="background-color:blue">'
            '<tr><td style="background-color:color(from red --mba r g b / .5);opacity:.5">B</td></tr></table>'
        )
        result = layout(html.encode(), 320)
        rendered = repr(result)
        self.assertIn("#bc00bc", rendered)
        self.assertIn("#0000ff", rendered)
        fills = [f for r in result for f in r.get("fills", ())]
        self.assertEqual(fills[-1][4], "#4000bf")

    def test_invalid_mba_keeps_forward_only_without_viewer_error(self):
        good_b = curve_set([IDENT_CURV] * 3)
        good_clut = make_clut((2, 2, 2), lambda node, grids: [65535 * n for n in node], prec=2)
        bad_para = struct.pack(">4s4sHH5i", b"para", bytes(4), 3, 0,
                               round(2.2 * 65536), 65536, -65536, 0, 0)
        overflow_para = struct.pack(">4s4sHH3i", b"para", bytes(4), 1, 0,
                                    32767 * 65536, 32767 * 65536, 0)
        bad_clut_unused = bytearray(good_clut)
        bad_clut_unused[3] = 2
        bad_clut_prec = bytearray(good_clut)
        bad_clut_prec[16] = 3
        bad_clut_pad = bytearray(good_clut)
        bad_clut_pad[17] = 1

        bad_rgb = {
            "no-b": mba_tag(matrix=srgb_inv_matrix(), m_curves=good_b),
            "m-without-mat": mba_tag(b_curves=good_b, m_curves=good_b),
            "mat-without-m": mba_tag(b_curves=good_b, matrix=srgb_inv_matrix()),
            "a-without-clut": mba_tag(b_curves=good_b, a_curves=good_b),
            "clut-without-a": mba_tag(b_curves=good_b, clut=good_clut),
            "wrong-inputs": mba_tag(inputs=4, b_curves=curve_set([IDENT_CURV] * 4), clut=make_clut((2, 2, 2, 2), lambda n, g: [0, 0, 0]), a_curves=good_b),
            "wrong-outputs": mba_tag(outputs=4, b_curves=good_b, clut=make_clut((2, 2, 2), lambda n, g: [0, 0, 0, 0]), a_curves=curve_set([IDENT_CURV] * 4)),
            "reserved": b"mBA " + b"\x00\x00\x00\x01" + bytes((3, 3, 0, 0)) + struct.pack(">5I", 32, 0, 0, 0, 0) + good_b,
            "header-pad": b"mBA " + bytes(4) + bytes((3, 3, 1, 0)) + struct.pack(">5I", 32, 0, 0, 0, 0) + good_b,
            "unaligned-off": b"mBA " + bytes(4) + bytes((3, 3, 0, 0)) + struct.pack(">5I", 34, 0, 0, 0, 0) + bytes(2) + good_b,
            "short-off": b"mBA " + bytes(4) + bytes((3, 3, 0, 0)) + struct.pack(">5I", 16, 0, 0, 0, 0) + good_b,
            "clut-unused": mba_tag(b_curves=good_b, clut=bytes(bad_clut_unused), a_curves=good_b),
            "clut-grid1": mba_tag(b_curves=good_b, clut=make_clut((1, 2, 2), lambda n, g: [0, 0, 0]), a_curves=good_b),
            "clut-prec": mba_tag(b_curves=good_b, clut=bytes(bad_clut_prec), a_curves=good_b),
            "clut-pad": mba_tag(b_curves=good_b, clut=bytes(bad_clut_pad), a_curves=good_b),
            "clut-trunc": mba_tag(b_curves=good_b, clut=good_clut[:-2], a_curves=good_b, order=("B", "A", "clut")),
            "clut-overlap": mba_tag(b_curves=good_b, clut=good_clut[:-4], a_curves=good_b, order=("B", "clut", "A")),
            "mat-trunc": mba_tag(b_curves=good_b, matrix=srgb_inv_matrix()[:-4], m_curves=good_b, order=("B", "M", "mat")),
            "bad-curve-sig": mba_tag(b_curves=b"xxxx" + bytes(32)),
            "bad-para-domain": mba_tag(b_curves=curve_set([bad_para, IDENT_CURV, IDENT_CURV])),
            "bad-para-overflow": mba_tag(b_curves=curve_set([overflow_para, IDENT_CURV, IDENT_CURV])),
        }
        for name, bad_b2a in bad_rgb.items():
            prof = icc_profile(A2B_RGB_MAB, extra=[(b"B2A0", bad_b2a)])
            css = with_components(prof, "--x", "r, g, b")
            with self.subTest(name=name):
                got = rows(["color(--x 0.5 0.25 0)", "color-mix(in --x, red, blue)", "color(from red --x r g b)"], css)
                self.assertEqual(got, ["#bc8900", FALLBACK, FALLBACK])

        # CMYK・GRAY で CLUT 無しの mBA は順方向のみ残す。
        bad_cmyk = icc_profile(A2B_CMYK_MAB, space=b"CMYK", extra=[(b"B2A0", mba_tag(outputs=4, b_curves=good_b))])
        bad_gray = icc_profile(A2B_GRAY_MAB, space=b"GRAY", extra=[(b"B2A0", mba_tag(outputs=1, b_curves=good_b))])
        for label, prof, fwd, comps, names in (
            ("cmyk-no-clut", bad_cmyk, "color(--x 0 1 1 0)", "c, m, y, k", "c m y k"),
            ("gray-no-clut", bad_gray, "color(--x 1)", "k", "k"),
        ):
            css = with_components(prof, "--x", comps)
            with self.subTest(name=label):
                got = rows([fwd, "color-mix(in --x, red, blue)", f"color(from red --x {names})"], css)
                self.assertNotEqual(got[0], FALLBACK)
                self.assertEqual(got[1:], [FALLBACK, FALLBACK])

    def test_components_validation_and_limits(self):
        # components の個数不一致・重複・none は相対色で無効。段6jx: alpha は成分名にできる。
        bad_comps = (
            with_components(PROF_RGB_MBA, "--a", "r, g")
            + with_components(PROF_RGB_MBA, "--b", "r, g, r")
            + with_components(PROF_RGB_MBA, "--c", "r, g, none")
            + with_components(PROF_RGB_MBA, "--d", "r, g, alpha")
            + with_components(PROF_CMYK_MBA, "--e", "c, m, y")
            + with_components(PROF_GRAY_MBA, "--f", "k, l")
        )
        self.check([
            ("color(from red --a r g)", FALLBACK),
            ("color(from red --b r g r)", FALLBACK),
            ("color(from red --c r g none)", FALLBACK),
            ("color(from red --d r g b)", FALLBACK),
            ("color(from red --e c m y)", FALLBACK),
            ("color(from red --f k l)", FALLBACK),
            ("color-mix(in --undefined, red, blue)", FALLBACK),
        ], bad_comps)
        # 復号後 24,576 バイト超過・外部 URL のみは無効。
        too_big = icc_profile(
            A2B_RGB_MAB,
            extra=[(b"B2A0", mba_tag(
                b_curves=curve_set([IDENT_CURV] * 3),
                clut=make_clut((17, 17, 17), lambda n, g: [0, 0, 0], prec=2),
                a_curves=curve_set([IDENT_CURV] * 3),
            ))],
        )
        self.assertGreater(len(too_big), 24576)
        self.assertEqual(
            rows(["color(--x 1 0 0)", "color-mix(in --x, red, blue)"], with_components(too_big, "--x", "r, g, b")),
            [FALLBACK, FALLBACK],
        )
        self.assertEqual(
            rows(
                ["color-mix(in --ext, red, blue)"],
                "@color-profile --ext{src:url(https://example.invalid/p.icc);components:r,g,b}",
            ),
            [FALLBACK],
        )


if __name__ == "__main__":
    unittest.main()
