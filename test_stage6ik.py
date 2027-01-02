"""段6ik　行列型カスタム色の成分数（CSS Color 5 §5: 不足は 0、余りは無視、0 個は無効）。

--g はガンマ 2 の TRC と sRGB の D50 順応済み原色。成分 .5 は線形 .25 で、
sRGB 符号化 255 × (1.055 × .25^(1/2.4) − 0.055) = 136.96 → 0x89。
アルファ .5 の白との合成は、色を丸めてから (255 + c) / 2 を丸める。
"""

import struct
import unittest

from kagami import layout
from test_stage6if import profile, rule


FALLBACK = "#000080"
PROFILES = (rule(profile(curve=struct.pack(">4s4xIH", b"curv", 1, 512)), "--g")
            .replace("rendering-intent", "components: r, g, b; rendering-intent"))


def rows(declarations, profiles=PROFILES):
    css = "".join(f"#e{i}{{color:rgb(0 0 128);color:{d}}}" for i, d in enumerate(declarations))
    body = "".join(f"<p id=e{i}>x</p>" for i in range(len(declarations)))
    html = f"<style>{profiles}{css}</style>{body}"
    return [r["color"] for r in layout(html.encode(), 320) if r["text"].strip()]


class MatrixComponentCountTests(unittest.TestCase):
    def check(self, cases):
        for (value, want), actual in zip(cases, rows([v for v, _ in cases]), strict=True):
            with self.subTest(value=value):
                self.assertEqual(actual, want)

    def test_missing_and_excess(self):
        self.check([
            ("color(--g .5)", "#890000"), ("color(--g .5 .5)", "#898900"),
            ("color(--g 50% none)", "#890000"),
            ("color(--g .5 0 0 .5)", "#890000"), ("color(--g 0 .5 0 1 1 1)", "#008900"),
            ("color(--g .5 0 0 none 150% -2 calc(.1 * 2))", "#890000"),
        ])

    def test_alpha(self):
        self.check([
            ("color(--g .5 / .5)", "#c48080"), ("color(--g .5 0 0 1 / 50%)", "#c48080"),
            ("color(--g .5 / none)", "#ffffff"),
        ])

    def test_invalid(self):
        # 余りの成分も <number>・<percentage>・none として検証する（LUT 型と同じ）。
        self.check([(value, FALLBACK) for value in (
            "color(--g)", "color(--g / .5)", "color(--g .5 0 0 junk)",
            "color(--g .5 0 0 foo(1))", "color(--g .5 0 0 1px)", "color(--g .5 0 0 1 / x)",
            "color(--g .5 0 0 / .5 .5)", "color(--undefined .5px)",
        )])
        # 定義済み色空間は従来どおり3成分ちょうど。
        self.check([("color(srgb 1)", FALLBACK), ("color(srgb 1 0 0 0)", FALLBACK)])
        self.assertEqual(rows(["color(--x .5)"],
                              "@color-profile --x{src:url(https://example.invalid/p.icc)}"), ["#000000"])

    def test_composite_uses(self):
        self.check([
            ("color-mix(in srgb, color(--g .5), color(--g .5 0 0 1))", "#890000"),
            ("color-mix(in --g, color(--g .5), color(--g .5 0 0 1))", "#890000"),
            ("light-dark(color(--g .5), blue)", "#890000"),
            ("light-dark(blue, color(--g))", FALLBACK),
            ("rgb(from color(--g .5) r g b)", "#890000"),
            # 段6ii の相対色の結果側（回帰）。
            ("color(from red --g r)", "#ff0000"), ("color(from red --g r g b 1)", "#ff0000"),
        ])


if __name__ == "__main__":
    unittest.main()
