"""段6in　GRAY の LUT 型（A2B0・B2A0）プロファイルをカスタム色へ接続する回帰。

A2B0 は装置の値 L を D50 白色点の L 倍にする（順応後は線形 sRGB の (L, L, L)）。
B2A0 は符号化した PCSXYZ の Y をそのまま装置の値にする（装置の値 = Y × 32768 / 65535）。
sRGB 符号化 255 × (1.055 × L^(1/2.4) − 0.055):
.125 → 99 (0x63)、.25 → 137 (0x89)、.5 → 188 (0xbc)。
red・blue の Y（D50）は .2225・.0606 なので、装置の値は .1113 (0x5e)、平均は .0708 (0x4b)。
"""

import itertools
import struct
import unittest

from kagami import css_color, layout, _embedded_profile
from test_stage6if import rule
from test_stage6ij import IDENTITY, lut, neutral, xyz
from test_stage6ik import rows


FALLBACK = "#000080"
X = "color(xyz-d50 .5 .25 .125)"


def linear(node, grid):
    return xyz([node[0] / (grid - 1)] * 3)


def b2a(wide=True, matrix=IDENTITY, inputs=3, outputs=1, axis=1):
    full = 65535 if wide else 255
    curve = (0, full) if wide else tuple(range(256))
    body = [b"mft2" if wide else b"mft1", bytes(4), bytes((inputs, outputs, 2, 0)),
            struct.pack(">9i", *matrix)]
    if wide:
        body.append(struct.pack(">HH", 2, 2))
    values = list(curve) * inputs
    for node in itertools.product(range(2), repeat=inputs):
        values.extend([full * node[min(axis, inputs - 1)]] * outputs)
    values.extend(list(curve) * outputs)
    body.append(struct.pack(f">{len(values)}{'H' if wide else 'B'}", *values))
    return b"".join(body)


def data(payload=None, nodes=linear, **kwargs):
    extra = [] if payload is None else [(b"B2A0", payload)]
    return lut(1, nodes, space=b"GRAY", extra=extra, **kwargs)


def gray(name, payload=None, components="k", **kwargs):
    return rule(data(payload, **kwargs), name).replace(
        "rendering-intent", f"components: {components}; rendering-intent")


PROFILES = (gray("--g", b2a())
            + gray("--bent", b2a(), nodes=lambda node, grid: xyz([(0, .25, 1)[node[0]]] * 3), grid=3)
            + gray("--x", b2a(matrix=(0, 65536, 0, 65536, 0, 0, 0, 0, 65536)))
            + gray("--lab8", b2a(wide=False, axis=0), nodes=neutral(False), wide=False, pcs=b"Lab ")
            + gray("--lab16", b2a(axis=0), nodes=neutral(True), pcs=b"Lab "))


class GrayLutTests(unittest.TestCase):
    def check(self, cases, profiles=PROFILES):
        for (value, want), actual in zip(cases, rows([v for v, _ in cases], profiles), strict=True):
            with self.subTest(value=value):
                self.assertEqual(actual, want)

    def test_forward(self):
        self.check([
            ("color(--g 0)", "#000000"), ("color(--g .25)", "#898989"), ("color(--g 100%)", "#ffffff"),
            ("color(--bent .5)", "#898989"), ("color(--g .25 1 1)", "#898989"),
            ("color(--g none)", "#000000"), ("color(--g 2)", "#ffffff"),
            ("color(--g)", FALLBACK), ("color(--g .5 junk)", FALLBACK),
            ("color(--lab8 .5)", "#777777"), ("color(--lab16 .5)", "#777777"),
            ("color-mix(in srgb, color(--g 1) 60%, blue)", "#9999ff"),
            ("light-dark(color(--g .25), blue)", "#898989"),
            ("rgb(from color(--g .25) r g b)", "#898989"),
        ])

    def test_inverse(self):
        self.check([
            ("color-mix(in --g, red, blue)", "#4b4b4b"),
            ("color(from red --g k)", "#5e5e5e"),
            (f"color(from {X} --g k)", "#636363"),
            (f"color(from {X} --g calc(k * 2) 1 1)", "#898989"),
            (f"color(from {X} --x k)", "#898989"),  # 行列で X と Y を入れ替える（X = .5）。
            ("color(from red --g)", FALLBACK),
            ("color(from lab(50% 25 0) --lab8 k)", "#777777"),
            ("color(from lab(50% 25 0) --lab16 k)", "#767676"),
        ])

    def test_alpha_and_nesting(self):
        half = "color(xyz-d50 .5 .25 .125 / .5)"
        self.check([
            (f"color-mix(in --g, {half}, {X} 0%)", "#b1b1b1"),
            (f"color(from {half} --g k)", "#b1b1b1"),
            (f"color(from {X} --g k / .5)", "#b1b1b1"),
            # 内側の結果（線形 .125）の Y は .125 なので、もう一度逆変換すると .0625 (#47)。
            (f"color-mix(in --g, color-mix(in --g, {X}, {X}), color-mix(in --g, {X}, {X}))", "#474747"),
            (f"rgb(from color-mix(in --g, {X}, {X}) r g b)", "#636363"),
            (f"color-mix(in srgb, color-mix(in --g, {X}, {X}), {X} 0%)", "#636363"),
        ])

    def test_current_color_and_borders(self):
        html = (f"<style>{PROFILES}p{{color:red;border:1px solid color(from currentColor --g k)}}"
                "div{--c:color-mix(in --g, red, blue);border:1px solid var(--c)}</style>"
                "<p>x</p><div>y</div>")
        result = repr(layout(html.encode(), 320))
        self.assertIn("#5e5e5e", result)
        self.assertIn("#4b4b4b", result)

    def test_without_usable_b2a(self):
        good = b2a()
        bad = {"none": None, "truncated": good[:-2], "outputs": b2a(outputs=3),
               "inputs": b2a(inputs=1), "lut8-xyz": b2a(wide=False)}
        for name, payload in bad.items():
            with self.subTest(name=name):
                self.check([("color(--z .25)", "#898989"), ("color-mix(in --z, red, blue)", FALLBACK),
                            ("color(from red --z k)", FALLBACK)], gray("--z", payload))
        self.check([("color(from red --z a)", FALLBACK)], gray("--z", good, components="a, b"))

    def test_invalid_a2b(self):
        self.check([("color(--z .5)", "#000000")], rule(data(b2a())[:-4], "--z"))
        for name, broken in (("inputs", lut(3, space=b"GRAY")),
                             ("pcs", data(pcs=b"Luv "))):
            with self.subTest(name=name):
                self.check([("color(--z .5)", FALLBACK)], rule(broken, "--z"))

    def test_direct_css_color_with_one_component(self):
        # PR #521 の所見1: 内部の色解析へ直接渡しても ValueError にしない。
        import base64

        block = "src:url(data:;base64,%s)" % base64.b64encode(data(b2a())).decode()
        profiles = {"--g": ((0,), *_embedded_profile(block))}
        for value, want in (("color-mix(in srgb, color(--g .25), color(--g .25))", "#898989"),
                            ("color-mix(in srgb, color(--g none), color(--g none))", "#000000"),
                            ("color-mix(in --g, color(--g .25), color(--g .25))", None)):
            with self.subTest(value=value):
                got = css_color(value, profiles=profiles)
                self.assertIsNotNone(got)
                if want:
                    self.assertEqual(got, want)


if __name__ == "__main__":
    unittest.main()
