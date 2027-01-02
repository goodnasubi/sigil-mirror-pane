"""段6ig　カスタム色を color-mix()・相対色構文・light-dark() へ接続する回帰。

期待値は ICC の原色（sRGB と同じ列）と TRC、CSS Color 4 §12・Color 5 §3〜4 の定義から手計算する。
--test は恒等の TRC なので (1 0 0) は sRGB の赤。--g は指数 2 の TRC なので (.5 0 0) は線形 .25 の赤で、
sRGB 符号化は 255 × (1.055 × .25^(1/2.4) − .055) = 136.96。
"""

import struct
import unittest

from kagami import layout
from test_stage6if import RGB, profile, rule, held_profile, version5


GAMMA = struct.pack(">4s4xIH", b"curv", 1, 512)
PROFILES = rule(profile()) + rule(profile(curve=GAMMA), "--g") + rule(profile(), "--Mixed")
FALLBACK = "#000080"


def rows(declarations, extra="", profiles=PROFILES):
    css = "".join(f"#e{i}{{color:rgb(0 0 128);color:{d}}}" for i, d in enumerate(declarations))
    body = "".join(f"<p id=e{i}>x</p>" for i in range(len(declarations)))
    html = f"<style>{profiles}{extra}{css}</style>{body}"
    return [r["color"] for r in layout(html.encode(), 320) if r["text"].strip()]


class CustomColorCompositeTests(unittest.TestCase):
    def check(self, cases, extra=""):
        for (value, want), got in zip(cases, rows([v for v, _ in cases], extra), strict=True):
            with self.subTest(value=value):
                self.assertEqual(got, want)

    def test_minimal_repro(self):
        self.check([
            ("color-mix(in srgb, color(--test 1 0 0) 50%, rgb(0 0 255))", "#800080"),
            ("rgb(from color(--test 1 0 0) r g b)", "#ff0000"),
            ("color-mix(in srgb, color(--undefined 1 0 0) 50%, rgb(0 0 255))", "#000080"),
        ])

    def test_color_mix(self):
        self.check([
            ("color-mix(in srgb, color(--g .5 0 0), blue)", "#440080"),
            # 線形 .125 と .5 の符号化は 99 と 188。
            ("color-mix(in srgb-linear, color(--g .5 0 0), blue)", "#6300bc"),
            ("color-mix(in srgb, color(--g calc(.25 * 2) none 0) 100%, blue 0%)", "#890000"),
            ("COLOR-MIX(in srgb, COLOR(--Mixed 100% 0 0) 25%, blue)", "#4000bf"),
            # アルファ .75、非乗算の色 (85, 0, 170) を白へ合成する。
            ("color-mix(in srgb, color(--test 1 0 0 / .5), blue)", "#8040bf"),
            # none のアルファは相手の .5 を引き継ぐ。色 (128, 0, 128) を白へ合成する。
            ("color-mix(in srgb, color(--test 1 0 0 / none), rgb(0 0 255 / .5))", "#c080c0"),
            ("color-mix(in srgb, color(--test 1 0 0) 60%, color(--test 0 0 1))", "#990066"),
            # currentColor は継承色（黒）。
            ("color-mix(in srgb, color(--test 1 0 0), currentColor)", "#800000"),
        ])

    def test_relative(self):
        self.check([
            ("rgb(from color(--test 1 0 0) b g r)", "#0000ff"),
            ("rgb(from color(--g .5 0 0) r g b)", "#890000"),
            ("hsl(from color(--test 1 0 0) calc(h + 120) s l)", "#00ff00"),
            ("color(from color(--g .5 0 0) srgb-linear r g b)", "#890000"),
            ("rgb(from color(--test 1 0 0 / .5) r g b)", "#ff8080"),
            ("rgb(from color-mix(in srgb, color(--test 1 0 0), blue) r g b)", "#800080"),
        ])

    def test_light_dark_and_nesting(self):
        self.check([
            ("light-dark(color(--test 1 0 0), blue)", "#ff0000"),
            ("light-dark(blue, color(--test 1 0 0))", "#0000ff"),
            ("color-mix(in srgb, light-dark(color(--test 1 0 0), lime), blue)", "#800080"),
            ("light-dark(color-mix(in srgb, color(--test 1 0 0), blue), lime)", "#800080"),
        ])
        self.check([
            ("light-dark(blue, color(--test 1 0 0))", "#ff0000"),
            ("light-dark(lime, color-mix(in srgb, color(--test 1 0 0), blue))", "#800080"),
        ], extra=":root{color-scheme:dark}")

    def test_unresolved_is_invalid(self):
        lut = rule(version5(profile(extra=((b"A2B0", b"mft2" + bytes(12)),))), "--lut")
        cmyk = bytearray(profile())
        cmyk[16:20] = b"CMYK"
        broken = (rule(held_profile(), "--broken") + rule(bytes(cmyk), "--cmyk") + lut
                  + rule(profile() + bytes(24576), "--big")
                  + "@color-profile --external {src:url(https://example.invalid/p.icc)}")
        values = [f"color-mix(in srgb, color(--{n} 1 0 0), blue)"
                  for n in ("broken", "cmyk", "lut", "big")]
        values += [
            "color-mix(in srgb, blue, color(--broken 1 0 0) 0%)",
            "rgb(from color(--broken 1 0 0) r g b)",
            "light-dark(blue, color(--broken 1 0 0))",
            "light-dark(color(--broken 1 0 0), blue)",
            "color-mix(in srgb, color(--test color(--test 1 0 0) 0 0), blue)",
            "color-mix(in srgb, color(--test), blue)",
            # カスタム色空間への色相補間法指定と、結果がカスタム色空間の相対色（対象外）は無効。
            "color-mix(in --test shorter hue, red, blue)",
            "color(from red --test r g b)",
        ]
        self.assertEqual(rows(values, profiles=PROFILES + broken), [FALLBACK] * len(values))
        self.assertEqual(rows(["color-mix(in srgb, color(--external 1 0 0), white)"], profiles=broken), ["#808080"])

    def test_other_properties_and_variables(self):
        html = (f"<style>{PROFILES}div{{--c:color(--Mixed 1 0 0);"
                "background-color:color-mix(in srgb, var(--c), blue);"
                "border:1px solid light-dark(color(--Mixed 1 0 0), blue)}</style><div>A</div>"
                '<p style="color:rgb(from color(--Mixed 1 0 0) r g b)">B</p>')
        result = [r for r in layout(html.encode(), 320) if r["text"].strip()]
        self.assertIn("#800080", repr(result))
        self.assertIn("#ff0000", repr(result[:-1]))
        self.assertEqual(result[-1]["color"], "#ff0000")

    def test_table_opacity(self):
        html = (f'<style>{PROFILES}</style><table style="background-color:yellow">'
                '<col style="background-color:blue"><tr><td style="background-color:'
                'color-mix(in srgb, color(--test 1 0 0 / .5), color(--test 1 0 0 / .5));'
                'opacity:.5">A</td></tr></table>')
        fills = [f for r in layout(html.encode(), 320) for f in r.get("fills", ())]
        self.assertEqual(fills[-1][4], "#4000bf")


if __name__ == "__main__":
    unittest.main()
