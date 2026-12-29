"""段6hp　forced-colors を @media へ接続する回帰。

期待値は Media Queries 5 §12.4（値 none / active）・§2.4.2（真偽文脈で none は偽）・
§3.2（未知の値は not でも不一致）から、OS 設定を読まず強制上書き無効（none）として手で求めた。
"""

import unittest

from kagami import layout

RED, BLUE = "#ff0000", "#0000ff"

MATCH = [
    "(forced-colors: none)", "(forced-colors:none)", "( FORCED-COLORS : NONE )",
    "not (forced-colors: active)", "not (forced-colors)",
    "screen and (forced-colors: none)", "only screen and (forced-colors: none)",
    "all and (forced-colors: none)", "not print and (forced-colors: none)",
    "not screen and (forced-colors: active)", "not screen and (forced-colors)",
    "(forced-colors: none) and (min-width: 100px)",
    "(min-width: 480px) and (forced-colors: none) and (max-width: 480px)",
    "(forced-colors: none) and (prefers-color-scheme: light)",
    "(forced-colors: none) and (prefers-color-scheme)",
    "(forced-colors: active), (forced-colors: none)",
    "(forced-colors), (forced-colors: none)",
    "(forced-colors: auto), screen",
]
NO_MATCH = [
    # 実値が none のため、真偽文脈 (forced-colors) は偽（Media Queries 5 §2.4.2）。
    "(forced-colors)", "( FORCED-COLORS )",
    "(forced-colors: active)", "not (forced-colors: none)",
    "print and (forced-colors: none)", "screen and (forced-colors: active)",
    "screen and (forced-colors)", "not screen and (forced-colors: none)",
    "(forced-colors: none) and (min-width: 481px)",
    "(forced-colors: none) and (prefers-color-scheme: dark)",
    "(forced-colors: active), print", "(forced-colors), print",
    # 未知の値・名前・離散型への min-/max- 接頭辞は「unknown」で、not を付けても一致しない。
    "(forced-colors: auto)", "not (forced-colors: auto)",
    "(forced-colors: unknown)", "not (forced-colors: unknown)",
    "(forced-colors:)", "not (forced-colors:)",
    "(forced-colors: none active)", "not (forced-colors: none active)",
    "(min-forced-colors: none)", "not (min-forced-colors: none)",
    "(max-forced-colors: active)", "not (max-forced-colors: active)",
    "(forced-colors: 0)", "not (forced-colors: 0)",
]


def render(css, body="<p>A</p>"):
    return layout(f"<style>{css}</style>{body}".encode(), 480)


class ForcedColorsTests(unittest.TestCase):
    def assert_matches(self, css, want=True):
        self.assertEqual(render(css)[0]["color"], RED if want else "#000000")

    def test_queries(self):
        for queries, want in ((MATCH, True), (NO_MATCH, False)):
            for query in queries:
                with self.subTest(query=query):
                    self.assert_matches(f"@media {query}{{p{{color:red}}}}", want)

    def test_minimal_repro(self):
        css = (
            "#a{background-color:blue}@media (forced-colors: none){#a{background-color:red}}"
            "#b{background-color:red}@media (forced-colors: active){#b{background-color:blue}}")
        rows = render(css, '<p id="a">A</p><p id="b">B</p>')
        self.assertEqual([(r["text"], r["background"]) for r in rows], [("A", RED), ("B", RED)])

    def test_coexists_with_color_scheme_and_light_dark(self):
        css = (
            "#a{background-color:light-dark(red, blue)}"
            "@media (forced-colors: none) and (prefers-color-scheme: light){#b{background-color:red}}"
            "@media (forced-colors: active){#a{background-color:green}#b{background-color:green}}")
        rows = render(css, '<div style="color-scheme:dark"><p id="a">A</p></div><p id="b">B</p>')
        self.assertEqual([(r["text"], r["background"]) for r in rows], [("A", BLUE), ("B", RED)])

    def test_nesting_with_other_rules(self):
        query = "@media (forced-colors: none)"
        for css in (
            f"@media screen{{{query}{{p{{color:red}}}}}}",
            f"{query}{{@supports (color:red){{p{{color:red}}}}}}",
            f"@supports (color:red){{{query}{{p{{color:red}}}}}}",
            f"{query}{{@layer a{{p{{color:red}}}}}}",
            f"@layer a{{{query}{{p{{color:red}}}}}}",
            f"body{{container-type:inline-size}}{query}{{@container (min-width:1px){{p{{color:red}}}}}}",
            f"body{{container-type:inline-size}}@container (min-width:1px){{{query}{{p{{color:red}}}}}}",
        ):
            with self.subTest(css=css):
                self.assert_matches(css)

    def test_limits_unchanged(self):
        condition = "(forced-colors: none)"
        for n, want in ((32, True), (33, False)):
            with self.subTest(conditions=n):
                self.assert_matches(f"@media {' and '.join([condition] * n)}{{p{{color:red}}}}", want)
        for n, want in ((128, True), (129, False)):
            with self.subTest(queries=n):
                self.assert_matches(f"@media {','.join([condition] * n)}{{p{{color:red}}}}", want)
        for n, want in ((8, True), (9, False)):
            with self.subTest(depth=n):
                self.assert_matches(f"@media {condition}{{" * n + "p{color:red}" + "}" * n, want)


if __name__ == "__main__":
    unittest.main()
