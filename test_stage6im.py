"""段6im　B2A0 による LUT 型カスタム色の逆変換（補間色空間と相対色の結果）。

A2B0 は段6ij の試験と同じ加法混色（装置の値 = 線形 sRGB）と CMYK。
B2A0 は入力を符号化した PCS をそのまま装置の値にする恒等格子なので、PCSXYZ では
装置の値 = XYZ × 32768 / 65535。color(xyz-d50 .5 .25 .125) は装置の値 (.25, .125, .0625)。
sRGB 符号化 255 × (1.055 × L^(1/2.4) − 0.055):
.0625 → 71 (0x47)、.125 → 99 (0x63)、.25 → 137 (0x89)、.75 → 225 (0xe1)、
.875 → 240 (0xf0)、.9375 → 248 (0xf8)。
"""

import itertools
import struct
import unittest

from kagami import layout
from test_stage6if import rule
from test_stage6ij import IDENTITY, cmyk, lut, neutral
from test_stage6ik import rows


FALLBACK = "#000080"
X = "color(xyz-d50 .5 .25 .125)"


def b2a(outputs=3, wide=True, matrix=IDENTITY, inputs=3):
    full = 65535 if wide else 255
    curve = (0, full) if wide else tuple(range(256))
    body = [b"mft2" if wide else b"mft1", bytes(4), bytes((inputs, outputs, 2, 0)),
            struct.pack(">9i", *matrix)]
    if wide:
        body.append(struct.pack(">HH", 2, 2))
    values = list(curve) * inputs
    for node in itertools.product(range(2), repeat=inputs):
        values.extend([*(full * n for n in node), *([0] * outputs)][:outputs - (outputs == 4)])
        if outputs == 4:
            values.append(0)  # K は常に 0。
    values.extend(list(curve) * outputs)
    body.append(struct.pack(f">{len(values)}{'H' if wide else 'B'}", *values))
    return b"".join(body)


def with_b2a(name, payload, channels=3, components=None, **kwargs):
    if channels == 4:
        kwargs.setdefault("nodes", cmyk)
    css = rule(lut(channels, extra=[(b"B2A0", payload)] if payload is not None else [], **kwargs), name)
    components = components or ("c, m, y, k" if channels == 4 else "r, g, b")
    return css.replace("rendering-intent", f"components: {components}; rendering-intent")


PROFILES = (with_b2a("--lut", b2a()) + with_b2a("--k", b2a(4), 4)
            + with_b2a("--swap", b2a(matrix=(0, 65536, 0, 65536, 0, 0, 0, 0, 65536)))
            + with_b2a("--lab8", b2a(wide=False), wide=False, pcs=b"Lab ", nodes=neutral(False))
            + with_b2a("--lab16", b2a(), pcs=b"Lab ", nodes=neutral(True)))


class LutInverseTests(unittest.TestCase):
    def check(self, cases, profiles=PROFILES):
        for (value, want), actual in zip(cases, rows([v for v, _ in cases], profiles), strict=True):
            with self.subTest(value=value):
                self.assertEqual(actual, want)

    def test_rgb_mix_and_relative(self):
        self.check([
            (f"color-mix(in --lut, {X}, {X})", "#896347"),
            # 黒と半々: 装置の値は (.125, .0625, .03125)。
            (f"color-mix(in --lut, {X}, black)", "#634731"),
            (f"color(from {X} --lut r g b)", "#896347"),
            (f"color(from {X} --lut b g r)", "#476389"),
            (f"color(from {X} --lut calc(r * 2) g)", "#bc6300"),
            (f"color(from {X} --lut r g b 1 1)", "#896347"),
            # B2A の行列は PCSXYZ の時に適用する（X と Y を入れ替える）。
            (f"color(from {X} --swap r g b)", "#638947"),
        ])

    def test_cmyk_mix_and_relative(self):
        self.check([
            (f"color(from {X} --k c m y k)", "#e1f0f8"),
            (f"color(from {X} --k k k k k c)", "#ffffff"),
            (f"color(from {X} --k c c c)", "#e1e1e1"),
            (f"color-mix(in --k, {X}, {X})", "#e1f0f8"),
            # この B2A0 は A2B0 の逆写像ではない。内側の結果（線形 .75, .875, .9375）を XYZ D50 経由で
            # 逆変換すると c, m, y ≒ (.399, .426, .385)。X の (.25, .125, .0625) と平均する。
            (f"color-mix(in --k, color-mix(in --k, {X}, {X}), {X})", "#d6dde4"),
            (f"rgb(from color-mix(in --k, {X}, {X}) r g b)", "#e1f0f8"),
        ])

    def test_issue_repro_and_current_color(self):
        # red・blue の XYZ D50 は sRGB の順応済み原色の列。装置の値はその 32768/65535 倍。
        self.check([
            ("color-mix(in --lut, red, blue)", "#6a4b76"),
            ("color(from red --lut r g b)", "#815e14"),
        ])
        for name, want in (("--lut", "#815e14"), ("--k", None)):
            names = "c m y k" if want is None else "r g b"
            html = (f"<style>{PROFILES}p{{color:red;border:1px solid color(from currentColor {name} {names})}}"
                    "</style><p>x</p>")
            with self.subTest(name=name):
                result = repr(layout(html.encode(), 320))
                self.assertIn(want or rows([f"color(from red {name} {names})"], PROFILES)[0], result)

    def test_lab_pcs(self):
        # A2B0 は第1成分だけが L* を動かす。lab(50% 25 0) の装置の値は
        # lut8 で (.5, 153/255, 128/255)、lut16 の旧来符号化で (.498, .598, .5)。
        self.check([
            ("color(from lab(50% 25 0) --lab8 r g b)", "#777777"),
            ("color(from lab(50% 25 0) --lab8 g g g)", "#919191"),
            ("color(from lab(50% 25 0) --lab16 r g b)", "#767676"),
            ("color(from lab(50% 25 0) --lab16 g g g)", "#909090"),
            ("color-mix(in --lab8, lab(50% 0 0), lab(50% 0 0))", "#777777"),
        ])

    def test_alpha(self):
        self.check([
            (f"color-mix(in --lut, color(xyz-d50 .5 .25 .125 / .5), {X} 0%)", "#c4b1a3"),
            (f"color-mix(in --k, color(xyz-d50 .5 .25 .125 / .5), {X} 0%)", "#f0f8fc"),
            (f"color(from {X} --k c m y k / .5)", "#f0f8fc"),
        ])

    def test_without_usable_b2a(self):
        good = b2a()
        bad = {
            "none": with_b2a("--x", None),
            "truncated": with_b2a("--x", good[:-2]),
            "type": with_b2a("--x", b"mBA " + good[4:]),
            "outputs": with_b2a("--x", b2a(4)),
            "inputs": with_b2a("--x", b2a(inputs=4)),
            "lut8-xyz": with_b2a("--x", b2a(wide=False)),
            "lab-matrix": with_b2a("--x", b2a(matrix=(32768, *IDENTITY[1:])), pcs=b"Lab ",
                                   nodes=neutral(True)),
        }
        for name, profiles in bad.items():
            with self.subTest(name=name):
                got = rows(["color(--x 1 0 0)", "color-mix(in --x, red, blue)",
                            "color(from red --x r g b)"], profiles)
                self.assertNotEqual(got[0], FALLBACK)  # 順方向は残る。
                self.assertEqual(got[1:], [FALLBACK] * 2)

    def test_components_count(self):
        # 段6jx: alpha を含む4個の名前は --c の成分数と一致するので有効（下で確認する）。
        self.check([(f"color(from red --a r)", FALLBACK), (f"color(from red --b r)", FALLBACK),
                    (f"color(from red --c x)", FALLBACK)],
                   with_b2a("--a", b2a(), components="r, g, b, a")
                   + with_b2a("--b", b2a(4), 4, components="c, m, y")
                   + with_b2a("--c", b2a(4), 4, components="c, m, y, alpha"))


if __name__ == "__main__":
    unittest.main()
