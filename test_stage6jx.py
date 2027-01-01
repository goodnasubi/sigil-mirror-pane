"""段6jx　components で alpha と名付けた成分は、その名前で成分値を指す。

--valid はガンマ 2 の行列型。基色 rgb(255 0 0 / .25) の第1成分は 1、透明度は .25 なので、
どちらに束縛したかが白との合成後の色で分かる。
"""

import unittest

from kagami import layout
from test_stage6if import profile, rule
from test_stage6ik import FALLBACK, PROFILES, rows
from test_stage6jq import with_class


VALID = PROFILES.replace("--g", "--valid").replace("components: r, g, b", "components: alpha, g, b")
BASE = "color(from rgb(255 0 0 / 0.25) --valid "


class AlphaComponentNameTests(unittest.TestCase):
    def check(self, cases, css=VALID):
        for (value, want), actual in zip(cases, rows([v for v, _ in cases], css), strict=True):
            with self.subTest(value=value):
                self.assertEqual(actual, want)

    def test_component_positions_and_calc(self):
        self.assertIn("components: alpha, g, b", VALID)
        self.check([
            # 省略したアルファは基色の .25。
            (BASE + "alpha g b)", "#ffbfbf"),
            (BASE + "calc(alpha) g b)", "#ffbfbf"),
            (BASE + "ALPHA g b)", "#ffbfbf"),
            (BASE + "g alpha b)", "#bfffbf"),
            (BASE + "g b alpha)", "#bfbfff"),
        ])

    def test_slash_position_uses_component(self):
        # 黒の透明度が成分値 1 になる（基色の .25 なら #bfbfbf）。
        self.check([
            (BASE + "g g g / alpha)", "#000000"),
            (BASE + "alpha g b / calc(alpha / 2))", "#ff8080"),
            (BASE + "alpha g b / g)", "#ffffff"),
            (BASE + "alpha g b / none)", "#ffffff"),
            (BASE + "alpha g b / 1)", "#ff0000"),
        ])

    def test_invalid_descriptor_or_value_keeps_previous(self):
        for components in ("alpha, Alpha, b", "alpha, g", "alpha, g, b, x", "alpha, none, b"):
            css = VALID.replace("components: alpha, g, b", "components: " + components)
            self.check([(BASE + "alpha g g)", FALLBACK), ("color(--valid 1 0 0)", "#ff0000")], css)
        self.check([(BASE + value, FALLBACK) for value in (
            "r g b)", "alpha g x)", "alpha g b / r)",
        )])

    def test_composite_uses_and_currentcolor(self):
        self.check([
            ("light-dark(color(from red --valid alpha g b), blue)", "#ff0000"),
            ("color-mix(in srgb, color(from red --valid alpha g b), blue)", "#7f0080"),
            ("rgb(from color(from red --valid alpha g b) r g b)", "#ff0000"),
        ])
        html = (f"<style>{VALID}div{{color:rgb(255 0 0 / .25)}}"
                "p{color:color(from currentcolor --valid alpha g b)}</style><div><p>x</p></div>")
        row, = [r for r in layout(html.encode(), 320) if r["text"].strip()]
        self.assertEqual(row["color"], "#ffbfbf")

    def test_forbidden_class_is_opaque_black(self):
        css = rule(with_class(profile(), b"abst"), "--a").replace(
            "rendering-intent: perceptual",
            "components: alpha, g, b; rendering-intent: perceptual")
        self.check([
            ("color(from red --a alpha g b)", "#000000"),
            ("color(from red --a g g g / alpha)", "#000000"),
            ("color(from red --a r g b)", FALLBACK),
        ], css)


if __name__ == "__main__":
    unittest.main()
