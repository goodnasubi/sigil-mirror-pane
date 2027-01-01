"""段6jw　有効なカスタム色空間への相対色に alpha キーワードはない。"""

import unittest

from kagami import layout
from test_stage6if import profile, rule
from test_stage6ik import FALLBACK, PROFILES, rows
from test_stage6jv import ALPHA_FORMS

VALID = PROFILES.replace("--g", "--valid")
UNNAMED = rule(profile(), "--valid")


class CustomAlphaTests(unittest.TestCase):
    def test_keyword_is_a_parse_error(self):
        forms = ALPHA_FORMS + (
            "color(from red {n} r g b / alpha)",
            "color(from red {n} r g b / calc(alpha / 2))",
            "color(from red {n} r g b calc(ALPHA))",
            "color(from currentcolor {n} r g b / AlPhA)",
        )
        for css in (VALID, UNNAMED):
            with self.subTest(components=css == VALID):
                values = [form.format(n="--valid") for form in forms]
                self.assertEqual(rows(values, css), [FALLBACK] * len(values))

    def test_allowed_channels_and_origin_alpha(self):
        self.assertEqual(rows([
            "light-dark(color(from red --valid b r g), blue)",
            "color-mix(in srgb, color(from red --valid r g b), red)",
            "color(from red --valid 50% none 1 / 50%)",
            "color(from red --valid r g b / calc(r / 2))",
            "color(from rgb(255 0 0 / .5) --valid r g b)",
            "color(from red --valid r g b / none)",
            "color(from red srgb r g b / alpha)",
            "color(from red xyz x y z / calc(alpha / 2))",
            "color(from color(from red srgb r g b / alpha) --valid r g b)",
        ], VALID), ["#00ff00", "#ff0000", "#c480ff", "#ff8080", "#ff8080", "#ffffff",
                    "#ff0000", "#ff8080", "#ff0000"])

    def test_inheritance_and_background(self):
        bad = "color(from currentcolor --valid r g b / alpha)"
        html = (f"<style>{VALID}div{{color:navy;color:{bad}}}"
                f"td{{background-color:blue;background-color:{bad}}}</style>"
                "<div><p>x</p></div><table><tr><td>y</td></tr></table>")
        result = layout(html.encode(), 320)
        self.assertEqual([r["color"] for r in result if r["text"].strip() == "x"], [FALLBACK])
        self.assertIn("#0000ff", [f[4] for r in result for f in r.get("fills", ())])

    def test_explicit_alpha_component_name(self):
        # 段6jx: 記述子で宣言した alpha は、その成分を指す。
        css = VALID.replace("components: r, g, b", "components: alpha, g, b")
        self.assertEqual(rows(["color(from red --valid alpha g b)",
                               "color(--valid 1 0 0)"], css), ["#ff0000", "#ff0000"])

    def test_other_profile_states(self):
        value = "color(from red --valid 1 0 0)"
        for css in (UNNAMED, rule(profile().replace(b"mntr", b"xxxx"), "--valid")):
            self.assertEqual(rows([value], css), [FALLBACK])
        self.assertEqual(rows([value], ""), ["#000000"])


if __name__ == "__main__":
    unittest.main()
