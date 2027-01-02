"""段6ij　LUT 型（lut8・lut16 の A2B0）の RGB・CMYK プロファイルをカスタム色へ接続する回帰。

格子値は sRGB の D50 順応済み原色から作り、期待値は ICC.1 の表の定義と CSS Color 4 の
sRGB 符号化 255 × (1.055 × L^(1/2.4) − 0.055) から手計算する。
L = .125 → 99 (0x63)、.25 → 137 (0x89)、.5 → 188 (0xbc)、.625 → 207 (0xcf)。
"""

import itertools
import struct
import unittest

from kagami import layout
from test_stage6if import RGB, profile, rule


IDENTITY = (65536, 0, 0, 0, 65536, 0, 0, 0, 65536)
FALLBACK = "#000080"


def xyz(linear):
    """線形 sRGB を PCSXYZ の u1Fixed15 へ。"""
    return [round(sum(v * column[i] for v, column in zip(linear, RGB)) * 32768) for i in range(3)]


def additive(node, grid):
    return xyz([n / (grid - 1) for n in node])


def cmyk(node, grid):
    c, m, y, k = (n / (grid - 1) for n in node)
    return xyz([(1 - v) * (1 - k) for v in (c, m, y)])


def lut(channels=3, nodes=additive, grid=2, wide=True, pcs=b"XYZ ", space=None, kind=None,
        matrix=IDENTITY, inputs=None, outputs=3, curve=None, out_curve=None, pad=b"", extra=()):
    full = 65535 if wide else 255
    curve = curve or ((0, full) if wide else tuple(range(256)))
    out_curve = out_curve or ((0, full) if wide else tuple(range(256)))
    body = [kind or (b"mft2" if wide else b"mft1"), bytes(4),
            bytes((channels if inputs is None else inputs, outputs, grid, 0)),
            struct.pack(">9i", *matrix)]
    if wide:
        body.append(struct.pack(">HH", len(curve), len(out_curve)))
    values = list(curve) * channels
    # itertools.product は最後の添字を最も速く動かすので、最初の入力チャンネルが最も遅い。
    for node in itertools.product(range(grid), repeat=channels):
        values.extend(nodes(node, grid))
    values.extend(list(out_curve) * 3)
    body.append(struct.pack(f">{len(values)}{'H' if wide else 'B'}", *values))
    tags = [(b"A2B0", b"".join(body) + pad), *extra]
    data = bytearray(132 + 12 * len(tags))
    data[8] = 2
    data[12:24] = b"prtr" + (space or (b"CMYK" if channels == 4 else b"RGB ")) + pcs
    data[36:40] = b"acsp"
    struct.pack_into(">I", data, 128, len(tags))
    for i, (name, payload) in enumerate(tags):
        struct.pack_into(">4sII", data, 132 + i * 12, name, len(data), len(payload))
        data.extend(payload + bytes(-len(payload) % 4))
    struct.pack_into(">I", data, 0, len(data))
    return bytes(data)


def neutral(wide):
    # 第1成分だけが L* を動かす。a*・b* は 0。
    light, zero = (0xff00, 0x8000) if wide else (255, 128)
    return lambda node, grid: [light * node[0] // (grid - 1), zero, zero]


PROFILES = rule(lut(), "--test") + rule(lut(4, cmyk), "--cmyk")


def rows(declarations, profiles=PROFILES):
    css = "".join(f"#e{i}{{color:rgb(0 0 128);color:{d}}}" for i, d in enumerate(declarations))
    body = "".join(f"<p id=e{i}>x</p>" for i in range(len(declarations)))
    html = f"<style>{profiles}{css}</style>{body}"
    return [r["color"] for r in layout(html.encode(), 320) if r["text"].strip()]


class LutProfileTests(unittest.TestCase):
    def check(self, cases, profiles=PROFILES):
        got = rows([value for value, _ in cases], profiles)
        for (value, want), actual in zip(cases, got, strict=True):
            with self.subTest(value=value):
                self.assertEqual(actual, want)

    def test_rgb_grid(self):
        self.check([
            ("color(--test 1 0 0)", "#ff0000"), ("color(--test 0 1 0)", "#00ff00"),
            ("color(--test 0 0 1)", "#0000ff"), ("color(--test 1 1 1)", "#ffffff"),
            ("color(--test .5 0 0)", "#bc0000"), ("color(--test 25% 50% .125)", "#89bc63"),
            ("color(--test 150% -1 0)", "#ff0000"), ("color(--test calc(.25 * 2) none 0)", "#bc0000"),
            ("color(--test 1 0 0 / .5)", "#ff8080"), ("color(--undefined 1 0 0)", "#000000"),
        ])

    def test_cmyk_grid(self):
        self.check([
            ("color(--cmyk 0 1 1 0)", "#ff0000"), ("color(--cmyk 1 0 0 0)", "#00ffff"),
            ("color(--cmyk 0 1 0 0)", "#ff00ff"), ("color(--cmyk 0 0 1 0)", "#ffff00"),
            ("color(--cmyk 0 0 0 1)", "#000000"), ("color(--cmyk 0 0 0 .75)", "#898989"),
            # 4次元の補間点。R = .5 × .5、G・B = .5。
            ("color(--cmyk .5 0 0 .5)", "#89bcbc"),
        ])

    def test_component_count(self):
        # CSS Color 5 §5: 不足は 0、余りは無視する。成分が無ければ無効。
        self.check([
            ("color(--test 1)", "#ff0000"), ("color(--test 1 0 0 .7)", "#ff0000"),
            ("color(--cmyk 0 1 1)", "#ff0000"), ("color(--cmyk 0 1 1 0 1 / .5)", "#ff8080"),
            ("color(--test)", FALLBACK), ("color(--test 1 0 0 junk)", FALLBACK),
            ("color(--test / .5)", FALLBACK),
        ])

    def test_tables_and_interpolation(self):
        def bent(node, grid):
            return xyz([(0, .25, 1)[node[0]], 0, 0])

        profiles = (rule(lut(nodes=bent, grid=3), "--grid")
                    + rule(lut(curve=(0, 16384, 65535)), "--in")
                    + rule(lut(out_curve=(0, 32768)), "--out")
                    + rule(lut(wide=False, pcs=b"Lab ", nodes=neutral(False)), "--lab8")
                    + rule(lut(pcs=b"Lab ", nodes=neutral(True)), "--lab16"))
        self.check([
            ("color(--grid .25 0 0)", "#630000"), ("color(--grid .5 0 0)", "#890000"),
            ("color(--grid .75 0 0)", "#cf0000"),
            ("color(--in .5 0 0)", "#890000"), ("color(--out 1 0 0)", "#bc0000"),
            # L* = 50 は lab(50% 0 0) と同じ #777777。
            ("color(--lab8 .5 0 0)", "#777777"), ("color(--lab16 .5 0 0)", "#777777"),
            ("color(--lab8 1 0 0)", "#ffffff"), ("color(--lab16 0 0 0)", "#000000"),
        ], profiles)

    def test_lut_takes_precedence_over_matrix(self):
        swapped = lambda node, grid: xyz([node[1], node[0], node[2]])
        matrix = [(c + b"XYZ", struct.pack(">4s4xiii", b"XYZ ", *(round(x * 65536) for x in col)))
                  for c, col in zip((b"r", b"g", b"b"), RGB)]
        matrix += [(c + b"TRC", b"curv" + bytes(8)) for c in (b"r", b"g", b"b")]
        self.check([("color(--test 1 0 0)", "#00ff00")],
                   rule(lut(nodes=swapped, extra=matrix), "--test"))

    def test_composite_uses(self):
        self.check([
            ("color-mix(in srgb, color(--test 1 0 0) 60%, blue)", "#990066"),
            ("rgb(from color(--cmyk 0 1 1 0) b g r)", "#0000ff"),
            ("light-dark(color(--cmyk 0 1 1 0), blue)", "#ff0000"),
            # LUT 型は逆変換を持たないので、補間色空間と相対色の結果には使えない。
            ("color-mix(in --test, red, blue)", FALLBACK),
            ("color(from red --test r g b)", FALLBACK),
        ], PROFILES.replace("rendering-intent", "components: r, g, b; rendering-intent"))
        html = (f'<style>{PROFILES}div{{--c:color(--cmyk 0 1 1 0);border:1px solid var(--c)}}</style>'
                '<div>A</div><table style="background-color:yellow">'
                '<col style="background-color:blue"><tr><td style="background-color:'
                'color(--cmyk 0 1 1 0 / .5);opacity:.5">B</td></tr></table>')
        result = layout(html.encode(), 320)
        self.assertIn("#ff0000", repr(result))
        fills = [f for r in result for f in r.get("fills", ())]
        self.assertEqual(fills[-1][4], "#4000bf")

    def test_invalid_profiles(self):
        matrix_cmyk = bytearray(profile())
        matrix_cmyk[16:20] = b"CMYK"
        good = lut()
        bad = {
            "matrix-cmyk": bytes(matrix_cmyk),
            "lut8-xyz": lut(wide=False, nodes=lambda node, grid: [0, 0, 0]),
            "mab": lut(kind=b"mAB "),
            "inputs": lut(inputs=4),
            "outputs": lut(outputs=4),
            "grid1": lut(grid=1, nodes=lambda node, grid: [0, 0, 0]),
            "grid-huge": good.replace(bytes((3, 3, 2, 0)), bytes((3, 3, 255, 0))),
            "matrix": lut(matrix=(32768, *IDENTITY[1:])),
            "entries": lut(curve=(0,)),
            "long": lut(pad=bytes(4)),
            "gray": lut(space=b"GRAY"),
            "short-tag": lut(extra=[(b"A2B1", bytes(8))]).replace(b"A2B0", b"A2B9").replace(b"A2B1", b"A2B0"),
            # CMYK の lut16 は格子 9 点で 24,576 バイトを超える。
            "too-big": lut(4, cmyk, grid=9),
        }
        self.assertGreater(len(bad["too-big"]), 24576)
        for name, data in bad.items():
            with self.subTest(name=name):
                # 段6kf: 欠落・チャンネル数違い・規定より短いタグは無効色。
                want = "#000000" if name in (
                    "matrix-cmyk", "inputs", "outputs", "gray", "short-tag",
                    # 段6kg: LUT の内部が読めないものも無効色。
                    "lut8-xyz", "mab", "grid1", "grid-huge", "entries") else FALLBACK
                self.assertEqual(rows(["color(--x 1 0 0)"], rule(data, "--x")), [want])
        # 段6kc: 不正な PCS は無効色。
        self.assertEqual(rows(["color(--x 1 0 0)"], rule(lut(pcs=b"Luv "), "--x")), ["#000000"])
        self.assertEqual(rows(["color(--x 1 0 0)"],
                              "@color-profile --x{src:url(https://example.invalid/p.icc)}"), ["#000000"])


if __name__ == "__main__":
    unittest.main()
