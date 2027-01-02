"""段6jt　禁止クラス・未定義名を相対色の出力色空間にした色は不透明な黒。

color-mix() の補間色空間は、CSS Color 5 が <color-interpolation-method> 自体を
無効とするため、黒にせず直前の有効な宣言を残す。
"""

import unittest

from kagami import layout
from test_stage6if import profile, rule
from test_stage6ik import FALLBACK, rows
from test_stage6jq import with_class


BLACK = "#000000"
FORBIDDEN = "".join(
    rule(with_class(profile(), signature), "--" + signature.decode())
    for signature in (b"abst", b"link", b"nmcl")
)
NAMES = ("--abst", "--link", "--nmcl", "--undefined")


class InvalidRelativeSpaceTests(unittest.TestCase):
    def check(self, templates, expected, css=FORBIDDEN):
        for name in NAMES:
            with self.subTest(name=name):
                declarations = [t.format(n=name) for t in templates]
                self.assertEqual(rows(declarations, css), [expected] * len(declarations))

    def test_issue_reproduction(self):
        self.assertEqual(rows([
            "color-mix(in --undefined, red, blue)",
            "color(from red --undefined 0.5 0.5 0.5)",
        ], ""), [FALLBACK, BLACK])

    def test_valid_syntax_is_opaque_black(self):
        self.check([
            "color(from red {n} 0.5 0.5 0.5)",
            "color(from red {n} 0.5)",
            "color(from red {n} 1 2 3 4 / 0)",
            "color(from red {n} none 50% calc(.2 + .3) / none)",
            "color(from rgb(1 2 3 / 0) {n} 0 0 0 / 0.5)",
            "color(from currentcolor {n} 1)",
            "color(from color(display-p3 1 0 0) {n} 1)",
            "color(from color({n} 1) {n} 1)",
        ], BLACK)

    def test_invalid_or_undecidable_syntax_keeps_previous(self):
        self.check([
            "color(from red {n})",
            "color(from {n} 1)",
            "color(from bad {n} 1)",
            "color(from red {n} 1, 2)",
            "color(from red {n} bad)",
            "color(from red {n} 1 / x)",
            "color(from red {n} 1 / 0 / 1)",
            "color(from red {n} 1 / 0 1)",
            "color(from red {n} color(--other 1))",
            # 成分名は components が分からないので判定しない。
            "color(from red {n} r g b)",
            "color(from red {n} calc(r * .5) 0 0)",
        ], FALLBACK)

    def test_interpolation_space_keeps_previous(self):
        self.check([
            "color-mix(in {n}, red, blue)",
            "color-mix(in {n}, red 30%, currentcolor)",
            "color-mix(in {n} shorter hue, red, blue)",
        ], FALLBACK)

    def test_propagates_to_composite_inputs(self):
        self.check([
            "rgb(from color(from red {n} 1) r g b)",
            "light-dark(color(from red {n} 1), red)",
        ], BLACK)
        self.check(["color-mix(in srgb, color(from red {n} 1), white)"], "#808080")
        self.check(["light-dark(red, color(from red {n} 1))"], "#ff0000")

    def test_inheritance_currentcolor_background_and_var(self):
        html = b"""<style>
            div { color:blue; color:color(from red --missing 1 / 0) }
            p { border:1px solid currentcolor; background-color:white;
                --bg:color(from currentcolor --missing 1); background-color:var(--bg) }
        </style><div><p>A</p></div>"""
        row, = [r for r in layout(html, 320) if r["text"].strip()]
        self.assertEqual(row["color"], BLACK)
        self.assertEqual(row["background"], BLACK)
        self.assertIn(BLACK, repr(row["borders"]))

    def test_unavailable_profiles_keep_previous(self):
        good = rule(profile(), "--p")
        relative = "color(from red --p 1 0 0)"
        for css in (rule(profile().replace(b"RGB ", b"CMYK"), "--p"), rule(profile() + bytes(24576), "--p"),
                    "@color-profile --p{src:url(https://example.invalid/p.icc)}",
                    "@container (min-width: 1px) {" + good + "}"):
            self.assertEqual(rows([relative], css), [FALLBACK])
        # 17 件目以降は名前を収集しないので、未登録名の判定を保留する。
        self.assertEqual(rows(["color(from red --late 1)"],
                              good * 16 + rule(profile(), "--late")), [FALLBACK])

    def test_registered_and_absolute_colors_are_unchanged(self):
        named = rule(profile(), "--q").replace(
            "rendering-intent: perceptual", "components: r, g, b; rendering-intent: perceptual")
        css = rule(profile(), "--p") + named + FORBIDDEN
        self.assertEqual(rows([
            "color(--p 1 0 0)",
            # components の無い定義への相対色は、従来どおり直前の宣言を残す。
            "color(from red --p 1 0 0)",
            "color(from red --q r g b)",
            "color(from red --q 1 0 0)",
            "color(from red srgb r g b)",
            "color-mix(in --p, red, red)",
            "color-mix(in srgb, red, blue)",
            "color(--abst 1)",
            "color(--undefined 1)",
        ], css), ["#ff0000", FALLBACK, "#ff0000", "#ff0000", "#ff0000", "#ff0000",
                  "#800080", BLACK, BLACK])


if __name__ == "__main__":
    unittest.main()
