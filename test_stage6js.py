"""段6js　CSS Color 5 の未定義名は invalid color。Color 4 の使用値は不透明な黒。"""

import unittest

from kagami import layout
from test_stage6if import profile, rule
from test_stage6ik import FALLBACK, rows
from test_stage6jq import with_class


BLACK = "#000000"


class UndefinedProfileTests(unittest.TestCase):
    def test_absolute_syntax_and_alpha(self):
        valid = [
            "color(--undefined 0.5 0.5 0.5)",
            "color(--missing none / 0)",
            "color(--missing 1 2 3 4 / none)",
            "color(--missing 50% calc(.2 + .3) / 25%)",
        ]
        invalid = [
            "color(-- 1)", "color(--missing)", "color(--missing / 0)",
            "color(--missing 1, 2)", "color(--missing 1 bad)", "color(--missing 1 / x)",
            "color(--missing 1 / 0 / 1)", "color(--missing color(--other 1))",
        ]
        self.assertEqual(rows(valid, ""), [BLACK] * len(valid))
        self.assertEqual(rows(invalid, ""), [FALLBACK] * len(invalid))

    def test_case_sensitive_names_and_registered_colors(self):
        css = rule(profile(), "--RGB")
        for signature in (b"abst", b"link", b"nmcl"):
            css += rule(with_class(profile(), signature), "--" + signature.decode())
        self.assertEqual(rows([
            "red", "color(--RGB 1 0 0)", "color(--rgb 1 0 0)", "color(--missing 1)",
            "color(--abst 1)", "color(--link 1)", "color(--nmcl 1)",
        ], css), ["#ff0000", "#ff0000"] + [BLACK] * 5)

    def test_inheritance_currentcolor_and_background(self):
        html = b"""<style>
            div { color:blue; color:color(--missing 1 / 0) }
            p { border:1px solid currentcolor; background-color:white;
                --bg:color(--missing 1 / 0); background-color:var(--bg) }
        </style><div><p>A</p></div>"""
        row, = [r for r in layout(html, 320) if r["text"].strip()]
        self.assertEqual(row["color"], BLACK)
        self.assertEqual(row["background"], BLACK)
        self.assertIn(BLACK, repr(row["borders"]))

    def test_composite_inputs_and_unsupported_targets(self):
        self.assertEqual(rows([
            "color-mix(in srgb, color(--missing 1 / 0), white)",
            "rgb(from color(--missing 1) r g b)",
            "light-dark(color(--missing 1), red)",
            "light-dark(red, color(--missing 1))",
            "color-mix(in --missing, red, blue)",
            "color(from red --missing r g b)",
        ], ""), ["#808080", BLACK, BLACK, "#ff0000", FALLBACK, FALLBACK])

    def test_container_profile_defers_only_its_name(self):
        good = rule(profile(), "--p")
        css = "@container (min-width: 1px) {" + good + "}"
        self.assertEqual(rows(["color(--p 1 0 0)", "color(--missing 1)"], css), [FALLBACK, BLACK])
        self.assertEqual(rows(["color(--p 1 0 0)"], good + css), ["#ff0000"])

    def test_unavailable_profiles_and_candidate_limit(self):
        good = rule(profile(), "--p")
        for css in (rule(profile().replace(b"mntr", b"xxxx"), "--p"), rule(profile() + bytes(24576), "--p"),
                    "@color-profile --p{src:url(https://example.invalid/p.icc)}"):
            self.assertEqual(rows(["color(--p 1)", "color(--P 1)"], css), [FALLBACK, BLACK])
            self.assertEqual(rows(["color(--p 1 0 0)"], good + css), ["#ff0000"])
        self.assertEqual(rows(["color(--missing 1)"], good * 16), [BLACK])
        # 17 件目以降は名前も収集せず、未登録名の判定を保留する。
        self.assertEqual(rows(["color(--p 1 0 0)", "color(--late 1)", "color(--missing 1)"],
                              good * 16 + rule(profile(), "--late")), ["#ff0000", FALLBACK, FALLBACK])


if __name__ == "__main__":
    unittest.main()
