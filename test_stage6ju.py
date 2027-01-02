"""段6ju　成分名を含む相対色の禁止クラス・未定義名の使用値。

成分名は @color-profile の components 記述子で決まる。禁止クラスの定義に
有効な components があれば不透明な黒、成分名が定義されない形は直前の宣言を残す。
"""

import unittest

from kagami import layout
from test_stage6if import profile, rule
from test_stage6ik import FALLBACK, rows
from test_stage6jq import with_class


BLACK = "#000000"
CLASSES = (b"abst", b"link", b"nmcl")


def forbidden(signature, components=None, name=None):
    css = rule(with_class(profile(), signature), name or "--" + signature.decode())
    if components is None:
        return css
    changed = css.replace("rendering-intent: perceptual",
                          f"components: {components}; rendering-intent: perceptual")
    assert changed != css
    return changed


class ComponentKeywordTests(unittest.TestCase):
    def check(self, templates, expected, components="r, g, b"):
        for signature in CLASSES:
            name = "--" + signature.decode()
            with self.subTest(name=name, components=components):
                declarations = [t.format(n=name) for t in templates]
                self.assertEqual(rows(declarations, forbidden(signature, components)),
                                 [expected] * len(declarations))

    def test_issue_reproduction_undefined_keeps_previous(self):
        # 定義が無ければ components も無く、成分名は使えない（CSS Color 5）。
        self.assertEqual(rows([
            "color(from red --undefined r g b)",
            "color(from red --undefined calc(r) g b)",
        ], ""), [FALLBACK, FALLBACK])

    def test_declared_components_are_opaque_black(self):
        self.check([
            "color(from red {n} r g b)",
            "color(from red {n} calc(r) g b)",
            "color(from red {n} R 50% none / 0)",
            "color(from red {n} b b b b b / r)",
            "color(from red {n} calc(r * .5 + g) 0 0 / calc(r / 2))",
            "color(from currentcolor {n} r)",
            "color(from color({n} 1) {n} g)",
        ], BLACK)
        self.check(["color(from red {n} c m y k)"], BLACK, "c, m, y, k")
        self.check(["color(from red {n} c15)"], BLACK,
                   ", ".join(f"c{i}" for i in range(1, 16)))

    def test_invalid_syntax_keeps_previous(self):
        self.check([
            "color(from red {n} x)",
            "color(from red {n} r g x)",
            "color(from red {n} calc(x) 0 0)",
            "color(from red {n} r / x)",
            "color(from red {n} r, g)",
            "color(from bad {n} r)",
            "color(from red {n} calc(r + 10deg) 0 0)",
            # 成分名は相対色の中だけで使える。
            "color({n} r g b)",
        ], FALLBACK)

    def test_absent_or_invalid_descriptor_keeps_previous(self):
        for components in (None, "r, r", "none, g", "r g", "1, 2", "",
                           ", ".join(f"c{i}" for i in range(1, 17))):
            self.check(["color(from red {n} r)", "color(from red {n} c1)"], FALLBACK, components)
            self.check(["color(from red {n} 1)"], BLACK, components)

    def test_last_valid_descriptor_and_last_rule_win(self):
        css = forbidden(b"abst", "a, b; components: p, q; components: q q", "--x")
        self.assertEqual(rows(["color(from red --x p q)", "color(from red --x a)"], css),
                         [BLACK, FALLBACK])
        css = forbidden(b"abst", "p", "--x") + forbidden(b"link", "q", "--x")
        self.assertEqual(rows(["color(from red --x q)", "color(from red --x p)"], css),
                         [BLACK, FALLBACK])

    def test_propagation(self):
        css = forbidden(b"abst", "r, g, b", "--x")
        self.assertEqual(rows([
            "rgb(from color(from red --x r g b) r g b)",
            "light-dark(color(from red --x r g b), red)",
            "color-mix(in srgb, color(from red --x r g b), white)",
            "color-mix(in --x, red, blue)",
        ], css), [BLACK, BLACK, "#808080", FALLBACK])
        html = ("<style>" + css + """
            div { color:blue; color:color(from red --x r g b / 0) }
            p { border:1px solid currentcolor; background-color:white;
                --bg:color(from currentcolor --x g); background-color:var(--bg) }
        </style><div><p>A</p></div>""").encode()
        row, = [r for r in layout(html, 320) if r["text"].strip()]
        self.assertEqual(row["color"], BLACK)
        self.assertEqual(row["background"], BLACK)
        self.assertIn(BLACK, repr(row["borders"]))

    def test_unavailable_profiles_keep_previous(self):
        named = forbidden(b"abst", "r, g, b", "--x")
        broken = rule(profile().replace(b"RGB ", b"CMYK"), "--x").replace(
            "rendering-intent: perceptual", "components: r, g, b; rendering-intent: perceptual")
        for css in (broken, "@color-profile --x{src:url(https://example.invalid/p.icc);"
                            "components:r,g,b}",
                    "@container (min-width: 1px) {" + named + "}",
                    rule(profile(), "--p") * 16 + named):
            self.assertEqual(rows(["color(from red --x r g b)"], css), [FALLBACK])

    def test_valid_profiles_unchanged(self):
        css = rule(profile(), "--p") + rule(profile(), "--q").replace(
            "rendering-intent: perceptual", "components: r, g, b; rendering-intent: perceptual")
        self.assertEqual(rows([
            "color(from red --q r g b)",
            "color(from red --q x)",
            "color(from red --p r g b)",
            "color(--q 1 0 0)",
        ], css), ["#ff0000", FALLBACK, FALLBACK, "#ff0000"])


if __name__ == "__main__":
    unittest.main()
