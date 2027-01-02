"""段6jz　未知のクラス署名を持つ ICC プロファイルを参照する色は無効色。

CSS Color 5 が有効とするのは Input・Display・Output・ColorSpace の4クラスだけ。
"""

import unittest

from kagami import layout
from test_stage6if import profile, rule
from test_stage6ik import FALLBACK, rows
from test_stage6jq import with_class


BLACK = "#000000"
VALUES = ["color(--a 1 0 0)", "color(from red --a 0.5 0.5 0.5)"]
# ICC.2 の cenc・mid ・mlnk・mvis と、どの規格にも無い署名。大文字違いも別の署名。
UNKNOWN = (b"cenc", b"mid ", b"mlnk", b"mvis", b"xxxx", b"MNTR", bytes(4))


def named(data, name="--a", components="r, g, b"):
    css = rule(data, name).replace("rendering-intent", f"components: {components}; rendering-intent")
    assert "components" in css
    return css


def unknown(signature=b"xxxx", name="--a"):
    return named(with_class(profile(), signature), name)


class UnknownClassTests(unittest.TestCase):
    def test_unknown_classes_are_opaque_black(self):
        for signature in UNKNOWN:
            with self.subTest(signature=signature):
                self.assertEqual(rows(VALUES + ["color(--a 1 0 0 / 0)", "color(from red --a r g b / 0)"],
                                      unknown(signature)), [BLACK] * 4)

    def test_allowed_classes_unchanged(self):
        for signature in (b"scnr", b"mntr", b"prtr", b"spac"):
            with self.subTest(signature=signature):
                self.assertEqual(rows(["color(--a 1 0 0)", "color(from red --a r g b)"],
                                      named(with_class(profile(), signature))), ["#ff0000", "#ff0000"])

    def test_syntax_errors_and_composition(self):
        css = unknown()
        self.assertEqual(rows([
            "color(--a)", "color(--a 1, 0)", "color(from red --a x)", "color(from red --a alpha)",
            "color-mix(in --a, red, blue)",
        ], css), [FALLBACK] * 5)
        self.assertEqual(rows([
            "color-mix(in srgb, color(--a 1), white)", "light-dark(color(--a 1), white)",
            "light-dark(white, color(--a 1))", "rgb(from color(--a 1) r g b)",
        ], css), ["#808080", BLACK, "#ffffff", BLACK])
        html = (f"<style>{css}div{{color:blue;color:color(--a 1)}}"
                "p{border:1px solid currentcolor;background-color:white;"
                "background-color:color(from currentcolor --a r g b)}</style><div><p>A</p></div>")
        row, = [r for r in layout(html.encode(), 320) if r["text"].strip()]
        self.assertEqual((row["color"], row["background"]), (BLACK, BLACK))
        self.assertIn(BLACK, repr(row["borders"]))

    def test_last_definition_wins(self):
        good = named(profile())
        bad = unknown()
        self.assertEqual(rows(VALUES, bad + good), ["#ff0000", "#bbbcbc"])
        self.assertEqual(rows(VALUES, good + bad), [BLACK, BLACK])
        self.assertEqual(rows(VALUES, good + "@layer low{" + bad + "}"), ["#ff0000", "#bbbcbc"])

    def test_deferred_cases_unchanged(self):
        data = with_class(profile(), b"xxxx")
        many_tags = with_class(profile(extra=[(i.to_bytes(4, "big"), bytes(8)) for i in range(128)]),
                               b"xxxx")
        for css in (rule(many_tags, "--a"),
                    rule(data + bytes(24576), "--a"),
                    rule(profile().replace(b"RGB ", b"CMYK"), "--a"),
                    "@color-profile --a{src:url(https://example.invalid/a.icc)}",
                    "@color-profile --a{src:url(data:application/vnd.iccprofile)}",
                    "@container (min-width:1px){" + unknown() + "}",
                    rule(profile(), "--other") * 16 + unknown()):
            with self.subTest(css=css[:60]):
                self.assertEqual(rows(VALUES, css), [FALLBACK, FALLBACK])


if __name__ == "__main__":
    unittest.main()
