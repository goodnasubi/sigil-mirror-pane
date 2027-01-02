"""段6io　mAB（lutAToBType）順方向 ICC プロファイルをカスタム色へ接続する回帰。

sRGB 符号化 255 × (1.055 × L^(1/2.4) − 0.055):
L = .0625 → 71 (0x47)、.125 → 99 (0x63)、.25 → 137 (0x89)、.5 → 188 (0xbc)、.75 → 225 (0xe1)。
ICC v4 PCSXYZ は u1Fixed15（y × 65535 / 32768）、PCSLAB は L* = 100y、a*・b* = 255y − 128（0 は 0x8080）。
"""

import itertools
import struct
import unittest

from kagami import layout
from test_stage6if import RGB, rule
from test_stage6ij import additive, cmyk, xyz
from test_stage6ik import rows
from test_stage6im import b2a as b2a_rgb
from test_stage6in import b2a as b2a_gray


FALLBACK = "#000080"
IDENT_CURV = b"curv" + bytes(8)


def pad4(blob):
    return blob + bytes(-len(blob) % 4)


def curv_gamma(gamma):
    # count == 1 は 14 バイト（4 バイト境界へ 2 バイトのパディングが必要）。
    return struct.pack(">4s4sIH", b"curv", bytes(4), 1, round(gamma * 256))


def curv_table(values):
    return struct.pack(f">4s4sI{len(values)}H", b"curv", bytes(4), len(values), *values)


def para_gamma(gamma):
    return struct.pack(">4s4sHHi", b"para", bytes(4), 0, 0, round(gamma * 65536))


def curve_set(curves):
    parts = []
    for idx, curve in enumerate(curves):
        parts.append(pad4(curve) if idx + 1 < len(curves) else curve)
    return b"".join(parts)


def make_clut(grids, node_fn, prec=2):
    grid_bytes = bytes(grids) + bytes(16 - len(grids))
    values = []
    for node in itertools.product(*(range(g) for g in grids)):
        values.extend(node_fn(node, grids))
    code = "H" if prec == 2 else "B"
    return grid_bytes + bytes((prec, 0, 0, 0)) + struct.pack(f">{len(values)}{code}", *values)


def srgb_matrix(offset=(0.0, 0.0, 0.0), scale=1.0):
    # 線形 sRGB → PCSXYZ u1Fixed15（[0, 1] 正規化なので 32768 / 65535 倍）。
    factor = (32768 / 65535) * scale
    nums = [round(v * factor * 65536) for row in zip(*RGB) for v in row]
    nums.extend(round(v * (32768 / 65535) * 65536) for v in offset)
    return struct.pack(">12i", *nums)


def mab_tag(inputs=3, outputs=3, b_curves=None, matrix=None, m_curves=None, clut=None, a_curves=None,
            order=("B", "M", "mat", "clut", "A")):
    sections = {"B": b_curves, "M": m_curves, "mat": matrix, "clut": clut, "A": a_curves}
    offsets = {k: 0 for k in sections}
    body = bytearray()
    for key in order:
        blob = sections[key]
        if blob is not None:
            body.extend(bytes(-len(body) % 4))
            offsets[key] = 32 + len(body)
            body.extend(blob)
    header = struct.pack(
        ">4s4sBBHIIIII", b"mAB ", bytes(4), inputs, outputs, 0,
        offsets["B"], offsets["mat"], offsets["M"], offsets["clut"], offsets["A"],
    )
    return header + bytes(body)


def icc_profile(a2b0, space=b"RGB ", pcs=b"XYZ ", extra=()):
    tags = [(b"A2B0", a2b0), *extra]
    data = bytearray(132 + 12 * len(tags))
    data[8] = 4
    data[12:24] = b"prtr" + space + pcs
    data[36:40] = b"acsp"
    struct.pack_into(">I", data, 128, len(tags))
    for i, (name, payload) in enumerate(tags):
        struct.pack_into(">4sII", data, 132 + i * 12, name, len(data), len(payload))
        data.extend(pad4(payload))
    struct.pack_into(">I", data, 0, len(data))
    return bytes(data)


def lab_v4(lightness, a_axis=0.0, b_axis=0.0, prec=2):
    full = 65535 if prec == 2 else 255
    return [
        round(lightness / 100.0 * full),
        round((a_axis + 128.0) / 255.0 * full),
        round((b_axis + 128.0) / 255.0 * full),
    ]


# 最小再現用: M(恒等) + 行列(線形sRGB→PCSXYZ) + B(恒等)
MAB_RGB_MAT = icc_profile(mab_tag(
    b_curves=curve_set([IDENT_CURV] * 3),
    matrix=srgb_matrix(),
    m_curves=curve_set([IDENT_CURV] * 3),
))

# CMYK: A(恒等) + 16bit CLUT(2^4) + B(恒等)
MAB_CMYK = icc_profile(
    mab_tag(
        inputs=4,
        b_curves=curve_set([IDENT_CURV] * 3),
        clut=make_clut((2, 2, 2, 2), lambda node, grids: cmyk(node, 2), prec=2),
        a_curves=curve_set([IDENT_CURV] * 4),
    ),
    space=b"CMYK",
)

# GRAY: A(恒等) + 16bit CLUT(3点: 0, 0.25, 1) + B(恒等)
MAB_GRAY = icc_profile(
    mab_tag(
        inputs=1,
        b_curves=curve_set([IDENT_CURV] * 3),
        clut=make_clut((3,), lambda node, grids: xyz([(0.0, 0.25, 1.0)[node[0]]] * 3), prec=2),
        a_curves=curve_set([IDENT_CURV]),
    ),
    space=b"GRAY",
)

PROFILES = rule(MAB_RGB_MAT, "--mab") + rule(MAB_CMYK, "--cmyk") + rule(MAB_GRAY, "--gray")


class MabForwardTests(unittest.TestCase):
    def check(self, cases, profiles=PROFILES):
        got = rows([value for value, _ in cases], profiles)
        for (value, want), actual in zip(cases, got, strict=True):
            with self.subTest(value=value):
                self.assertEqual(actual, want)

    def test_minimal_repro_and_rgb_matrix_combo(self):
        # Issue #526 最小再現と成分規則（不足 0、余り無視、none、クランプ、アルファ）。
        self.check([
            ("color(--mab 0.5 0.25 0)", "#bc8900"),
            ("color-mix(in srgb, color(--mab 1 0 0), blue)", "#800080"),
            ("color(--mab 1 0 0)", "#ff0000"),
            ("color(--mab 0 1 0)", "#00ff00"),
            ("color(--mab 0 0 1)", "#0000ff"),
            ("color(--mab 1)", "#ff0000"),
            ("color(--mab 1 0 0 0.7)", "#ff0000"),
            ("color(--mab calc(0.25 * 2) none 0)", "#bc0000"),
            ("color(--mab 150% -1 0)", "#ff0000"),
            ("color(--mab 1 0 0 / 0.5)", "#ff8080"),
            ("color(--mab)", FALLBACK),
            ("color(--mab 1 0 0 junk)", FALLBACK),
            ("color(--mab / 0.5)", FALLBACK),
            ("color(--undefined 1 0 0)", "#000000"),
        ])

    def test_all_four_allowed_stage_combinations_and_order(self):
        # 1) B のみ（PCS Lab: L* を入力第1成分で動かし、a*・b* は 0x8080 固定 → L*=50 は #777777）。
        const_zero_ab = curv_table((0x8080, 0x8080))
        b_only = icc_profile(
            mab_tag(b_curves=curve_set([IDENT_CURV, const_zero_ab, const_zero_ab])),
            pcs=b"Lab ",
        )
        # 2) M + 行列 + B（M に 14 バイト curv(gamma=2) を並べて 4 バイト境界パディングを検証、
        #    行列はオフセット付き: R' = 0.5 * R^2 + 0.25）。
        #    入力 (0.5, 0, 0) → M: (0.25, 0, 0) → 行列: R=0.375? いや scale=0.5, offset_r=0.125 で
        #    0.25 * 0.5 + 0.125 = 0.25 (#890000)、入力 (0, 0, 0) → R=0.125 (#630000)。
        red_off = tuple(v * 0.125 for v in RGB[0])
        m_mat_b = icc_profile(mab_tag(
            b_curves=curve_set([IDENT_CURV] * 3),
            matrix=srgb_matrix(offset=red_off, scale=0.5),
            m_curves=curve_set([curv_gamma(2.0), para_gamma(2.0), curv_gamma(2.0)]),
        ))
        # 3) A + CLUT + B（非等間隔格子 (2, 3, 2) + 16-bit CLUT）。
        #    G チャンネルは 3 点 (0, 0.25, 1.0)。入力 (0.5, 0.5, 0) → (0.5, 0.25, 0) → #bc8900。
        def asym_node(node, grids):
            lin = (node[0] / (grids[0] - 1), (0.0, 0.25, 1.0)[node[1]], node[2] / (grids[2] - 1))
            return xyz(lin)

        a_clut_b = icc_profile(mab_tag(
            b_curves=curve_set([IDENT_CURV] * 3),
            clut=make_clut((2, 3, 2), asym_node, prec=2),
            a_curves=curve_set([IDENT_CURV] * 3),
            order=("A", "clut", "B"),
        ))
        # 4) 全 5 段（A → CLUT → M → 行列 → B）の順序検証（非可換変換）。
        #    入力 (0.5, 0, 0):
        #    A(curv 0→0.5→1 ではなく [0, 0.5, 1] 相当? いや A: gamma=2 → 0.25)
        #    → CLUT(恒等 2x2x2: 0.25 → 0.25)
        #    → M(線形表 [0, 0.5]: 0.25 → 0.125)
        #    → 行列(scale=2.0 で R=0.25 の PCSXYZ へ)
        #    → B(curv [0, 0.5]: 0.25 → 0.125 → 最終線形 R=0.125 → #630000)。
        #    もし B→行列→M→CLUT→A の逆順なら (0.5 → B:0.25 → 行列:2x → M:0.25 → A:0.0625) で別色になる。
        half_curv = curv_table((0, 32768))
        id_clut = make_clut((2, 2, 2), lambda node, grids: [65535 * n for n in node], prec=2)
        all_five = icc_profile(mab_tag(
            b_curves=curve_set([half_curv] * 3),
            matrix=srgb_matrix(scale=2.0),
            m_curves=curve_set([half_curv] * 3),
            clut=id_clut,
            a_curves=curve_set([para_gamma(2.0)] * 3),
            order=("B", "mat", "M", "clut", "A"),
        ))
        profiles = (
            rule(b_only, "--b") + rule(m_mat_b, "--mmb")
            + rule(a_clut_b, "--acb") + rule(all_five, "--all5")
        )
        self.check([
            ("color(--b 0.5 0 0)", "#777777"),
            ("color(--b 1 0 0)", "#ffffff"),
            ("color(--mmb 0 0 0)", "#630000"),
            ("color(--mmb 0.5 0 0)", "#890000"),
            ("color(--acb 0.5 0.5 0)", "#bc8900"),
            ("color(--all5 0.5 0 0)", "#630000"),
            ("color(--all5 1 0 0)", "#bc0000"),
        ], profiles)

    def test_cmyk_and_gray_and_lab_v4_encoding(self):
        # PCS Lab v4 符号化（L*=100 が 0xFFFF、a*=b*=0 が 0x8080）。
        gray_lab16 = icc_profile(
            mab_tag(
                inputs=1,
                b_curves=curve_set([IDENT_CURV] * 3),
                clut=make_clut((2,), lambda node, grids: lab_v4(100.0 * node[0], 0.0, 0.0, prec=2), prec=2),
                a_curves=curve_set([IDENT_CURV]),
            ),
            space=b"GRAY", pcs=b"Lab ",
        )
        rgb_lab8 = icc_profile(
            mab_tag(
                inputs=3,
                b_curves=curve_set([IDENT_CURV] * 3),
                clut=make_clut((2, 2, 2), lambda node, grids: lab_v4(100.0 * node[0], 40.0 * node[1], -40.0 * node[2], prec=1), prec=1),
                a_curves=curve_set([IDENT_CURV] * 3),
            ),
            space=b"RGB ", pcs=b"Lab ",
        )
        # lab(50% 40 -40) と一致することを確認する。
        expected_lab = rows(["lab(50% 40 -40)"], "")[0]
        profiles = PROFILES + rule(gray_lab16, "--glab") + rule(rgb_lab8, "--rlab")
        self.check([
            ("color(--cmyk 0 1 1 0)", "#ff0000"),
            ("color(--cmyk 0.5 0 0 0.5)", "#89bcbc"),
            ("color(--cmyk 0 1 1)", "#ff0000"),
            ("color(--cmyk 0 1 1 0 1 / 0.5)", "#ff8080"),
            ("color(--gray 0.5)", "#898989"),
            ("color(--gray 0.5 1 1)", "#898989"),
            ("color(--gray none)", "#000000"),
            ("color(--gray)", FALLBACK),
            ("color(--glab 0.5)", "#777777"),
            ("color(--glab 1)", "#ffffff"),
            ("color(--rlab 0.5 1 1)", expected_lab),
        ], profiles)

    def test_precedence_over_matrix_and_ktrc(self):
        # A2B0 (mAB) は行列型・kTRC 型より優先する。
        swapped_clut = make_clut((2, 2, 2), lambda node, grids: xyz([node[1], node[0], node[2]]), prec=2)
        matrix_tags = [(c + b"XYZ", struct.pack(">4s4xiii", b"XYZ ", *(round(x * 65536) for x in col)))
                       for c, col in zip((b"r", b"g", b"b"), RGB)]
        matrix_tags += [(c + b"TRC", IDENT_CURV) for c in (b"r", b"g", b"b")]
        rgb_both = icc_profile(
            mab_tag(b_curves=curve_set([IDENT_CURV] * 3), clut=swapped_clut, a_curves=curve_set([IDENT_CURV] * 3)),
            extra=matrix_tags,
        )
        gray_both = icc_profile(
            mab_tag(
                inputs=1,
                b_curves=curve_set([IDENT_CURV] * 3),
                clut=make_clut((3,), lambda node, grids: xyz([(0.0, 0.25, 1.0)[node[0]]] * 3), prec=2),
                a_curves=curve_set([IDENT_CURV]),
            ),
            space=b"GRAY", extra=[(b"kTRC", IDENT_CURV)],
        )
        self.check([
            ("color(--r 1 0 0)", "#00ff00"),
            ("color(--g 0.5)", "#898989"),
        ], rule(rgb_both, "--r") + rule(gray_both, "--g"))

    def test_composite_uses_and_borders_and_table_cells(self):
        self.check([
            ("color-mix(in srgb, color(--mab 1 0 0) 60%, blue)", "#990066"),
            ("rgb(from color(--cmyk 0 1 1 0) b g r)", "#0000ff"),
            ("light-dark(color(--gray 0.5), blue)", "#898989"),
        ])
        html = (f'<style>{PROFILES}div{{--c:color(--mab 1 0 0);border:1px solid var(--c)}}</style>'
                '<div>A</div><table style="background-color:yellow">'
                '<col style="background-color:blue"><tr><td style="background-color:'
                'color(--cmyk 0 1 1 0 / .5);opacity:.5">B</td></tr></table>')
        result = layout(html.encode(), 320)
        self.assertIn("#ff0000", repr(result))
        fills = [f for r in result for f in r.get("fills", ())]
        self.assertEqual(fills[-1][4], "#4000bf")

    def test_b2a_interaction(self):
        # B2A0 が mft2 なら逆変換を維持。B2A0 が mBA・欠落・破損なら順方向のみ残す。
        rgb_with_b2a = icc_profile(
            mab_tag(b_curves=curve_set([IDENT_CURV] * 3), matrix=srgb_matrix(), m_curves=curve_set([IDENT_CURV] * 3)),
            extra=[(b"B2A0", b2a_rgb())],
        )
        gray_with_b2a = icc_profile(
            mab_tag(
                inputs=1,
                b_curves=curve_set([IDENT_CURV] * 3),
                clut=make_clut((2,), lambda node, grids: xyz([float(node[0])] * 3), prec=2),
                a_curves=curve_set([IDENT_CURV]),
            ),
            space=b"GRAY", extra=[(b"B2A0", b2a_gray())],
        )
        mba_stub = b"mBA " + bytes(28)
        rgb_with_mba = icc_profile(
            mab_tag(b_curves=curve_set([IDENT_CURV] * 3), matrix=srgb_matrix(), m_curves=curve_set([IDENT_CURV] * 3)),
            extra=[(b"B2A0", mba_stub)],
        )
        rgb_with_bad_b2a = icc_profile(
            mab_tag(b_curves=curve_set([IDENT_CURV] * 3), matrix=srgb_matrix(), m_curves=curve_set([IDENT_CURV] * 3)),
            extra=[(b"B2A0", b2a_rgb()[:-4])],
        )
        profiles = (
            rule(rgb_with_b2a, "--ok").replace("rendering-intent", "components: r, g, b; rendering-intent")
            + rule(gray_with_b2a, "--gok").replace("rendering-intent", "components: k; rendering-intent")
            + rule(rgb_with_mba, "--mba").replace("rendering-intent", "components: r, g, b; rendering-intent")
            + rule(rgb_with_bad_b2a, "--badb").replace("rendering-intent", "components: r, g, b; rendering-intent")
            + rule(MAB_RGB_MAT, "--nob").replace("rendering-intent", "components: r, g, b; rendering-intent")
        )
        x = "color(xyz-d50 .5 .25 .125)"
        self.check([
            ("color(--ok 0.5 0.25 0)", "#bc8900"),
            (f"color-mix(in --ok, {x}, {x})", "#896347"),
            (f"color(from {x} --ok r g b)", "#896347"),
            ("color-mix(in --gok, red, blue)", "#4b4b4b"),
            ("color(from red --gok k)", "#5e5e5e"),
            # mBA・破損・欠落 B2A0: 順方向は有効、逆変換が要る指定は無効（ViewerError にしない）。
            ("color(--mba 0.5 0.25 0)", "#bc8900"),
            ("color-mix(in --mba, red, blue)", FALLBACK),
            ("color(from red --mba r g b)", FALLBACK),
            ("color(--badb 0.5 0.25 0)", "#bc8900"),
            ("color-mix(in --badb, red, blue)", FALLBACK),
            ("color(--nob 0.5 0.25 0)", "#bc8900"),
            ("color(from red --nob r g b)", FALLBACK),
        ], profiles)

    def test_invalid_mab_profiles(self):
        good_b = curve_set([IDENT_CURV] * 3)
        good_clut = make_clut((2, 2, 2), lambda node, grids: additive(node, 2), prec=2)
        bad_para = struct.pack(">4s4sHH5i", b"para", bytes(4), 3, 0,
                               round(2.2 * 65536), 65536, -65536, 0, 0)  # x=0.5>=d=0 で a*x+b < 0
        bad_clut_unused = bytearray(good_clut)
        bad_clut_unused[3] = 2  # RGB なのに第4チャンネルの格子点数が非 0
        bad_clut_prec = bytearray(good_clut)
        bad_clut_prec[16] = 3
        bad_clut_pad = bytearray(good_clut)
        bad_clut_pad[17] = 1
        bad = {
            "no-b": icc_profile(mab_tag(matrix=srgb_matrix(), m_curves=good_b)),
            "m-without-mat": icc_profile(mab_tag(b_curves=good_b, m_curves=good_b)),
            "mat-without-m": icc_profile(mab_tag(b_curves=good_b, matrix=srgb_matrix())),
            "a-without-clut": icc_profile(mab_tag(b_curves=good_b, a_curves=good_b)),
            "clut-without-a": icc_profile(mab_tag(b_curves=good_b, clut=good_clut)),
            "cmyk-no-clut": icc_profile(mab_tag(inputs=4, b_curves=good_b), space=b"CMYK"),
            "gray-no-clut": icc_profile(mab_tag(inputs=1, b_curves=good_b), space=b"GRAY"),
            "wrong-inputs": icc_profile(mab_tag(inputs=4, b_curves=good_b, clut=good_clut, a_curves=good_b)),
            "wrong-outputs": icc_profile(mab_tag(outputs=4, b_curves=curve_set([IDENT_CURV] * 4))),
            "header-pad": icc_profile(b"mAB " + bytes(4) + bytes((3, 3, 1, 0)) + struct.pack(">5I", 32, 0, 0, 0, 0) + good_b),
            "unaligned-off": icc_profile(b"mAB " + bytes(4) + bytes((3, 3, 0, 0)) + struct.pack(">5I", 34, 0, 0, 0, 0) + bytes(2) + good_b),
            "short-off": icc_profile(b"mAB " + bytes(4) + bytes((3, 3, 0, 0)) + struct.pack(">5I", 16, 0, 0, 0, 0) + good_b),
            "clut-unused": icc_profile(mab_tag(b_curves=good_b, clut=bytes(bad_clut_unused), a_curves=good_b)),
            "clut-grid1": icc_profile(mab_tag(b_curves=good_b, clut=make_clut((1, 2, 2), lambda n, g: [0, 0, 0]), a_curves=good_b)),
            "clut-prec": icc_profile(mab_tag(b_curves=good_b, clut=bytes(bad_clut_prec), a_curves=good_b)),
            "clut-pad": icc_profile(mab_tag(b_curves=good_b, clut=bytes(bad_clut_pad), a_curves=good_b)),
            "clut-trunc": icc_profile(mab_tag(b_curves=good_b, clut=good_clut[:-2], a_curves=good_b, order=("B", "A", "clut"))),
            "clut-overlap": icc_profile(mab_tag(b_curves=good_b, clut=good_clut[:-4], a_curves=good_b, order=("B", "clut", "A"))),
            "mat-trunc": icc_profile(mab_tag(b_curves=good_b, matrix=srgb_matrix()[:-4], m_curves=good_b, order=("B", "M", "mat"))),
            "bad-curve-sig": icc_profile(mab_tag(b_curves=b"xxxx" + bytes(32))),
            "bad-para-domain": icc_profile(mab_tag(b_curves=curve_set([bad_para, IDENT_CURV, IDENT_CURV]))),
            "bad-pcs": icc_profile(mab_tag(b_curves=good_b), pcs=b"Luv "),
            "too-big": icc_profile(
                mab_tag(
                    inputs=4,
                    b_curves=good_b,
                    clut=make_clut((9, 9, 9, 9), lambda node, grids: [0, 0, 0], prec=2),
                    a_curves=curve_set([IDENT_CURV] * 4),
                ),
                space=b"CMYK",
            ),
        }
        self.assertGreater(len(bad["too-big"]), 24576)
        for name, data in bad.items():
            with self.subTest(name=name):
                # 段6kc: 不正な PCS は無効色。
                # 段6kf・6kg: LUT のチャンネル数違いや内部が読めないものも無効色。
                held = ("header-pad", "unaligned-off", "clut-unused", "clut-pad", "clut-overlap",
                        "bad-para-domain", "too-big")
                want = FALLBACK if name in held else "#000000"
                self.assertEqual(rows(["color(--x 1 0 0)"], rule(data, "--x")), [want])
        self.assertEqual(
            rows(["color(--x 1 0 0)"], "@color-profile --x{src:url(https://example.invalid/p.icc)}"),
            ["#000000"],
        )


if __name__ == "__main__":
    unittest.main()
