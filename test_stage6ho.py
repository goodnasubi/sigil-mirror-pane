"""段6ho　prefers-color-scheme を @media へ接続する回帰。

期待値は Media Queries 5 の値（light / dark）・真偽文脈・誤りの扱いから、
利用者の選好を light（OS 設定は読まない）として手で求めた。
"""

import unittest

from kagami import layout

RED, BLUE = "#ff0000", "#0000ff"

MATCH = [
    "(prefers-color-scheme)", "(prefers-color-scheme: light)", "( PREFERS-COLOR-SCHEME : LIGHT )",
    "not (prefers-color-scheme: dark)", "screen and (prefers-color-scheme: light)",
    "only screen and (prefers-color-scheme: light)", "all and (prefers-color-scheme)",
    "not print and (prefers-color-scheme: light)", "not screen and (prefers-color-scheme: dark)",
    "(prefers-color-scheme: light) and (min-width: 100px)",
    "(min-width: 480px) and (prefers-color-scheme) and (max-width: 480px)",
    "(prefers-color-scheme: dark), (prefers-color-scheme: light)", "(prefers-color-scheme: sepia), screen",
]
NO_MATCH = [
    "(prefers-color-scheme: dark)", "not (prefers-color-scheme: light)", "not (prefers-color-scheme)",
    "print and (prefers-color-scheme: light)", "screen and (prefers-color-scheme: dark)",
    "not screen and (prefers-color-scheme: light)", "(prefers-color-scheme: light) and (min-width: 481px)",
    "(prefers-color-scheme: dark), print",
    # 未知の値・名前は「unknown」で、not を付けても一致しない。
    "(prefers-color-scheme: no-preference)", "not (prefers-color-scheme: no-preference)",
    "(prefers-color-scheme: sepia)", "not (prefers-color-scheme: sepia)",
    "(prefers-color-scheme:)", "not (prefers-color-scheme:)", "(prefers-color-scheme: light dark)",
    "not (min-prefers-color-scheme: light)", "not (prefers-color-scheme: 0)",
]


def render(css, body="<p>A</p>"):
    return layout(f"<style>{css}</style>{body}".encode(), 480)


class PrefersColorSchemeTests(unittest.TestCase):
    def assert_matches(self, css, want=True):
        self.assertEqual(render(css)[0]["color"], RED if want else "#000000")

    def test_queries(self):
        for queries, want in ((MATCH, True), (NO_MATCH, False)):
            for query in queries:
                with self.subTest(query=query):
                    self.assert_matches(f"@media {query}{{p{{color:red}}}}", want)

    def test_minimal_repro(self):
        css = (
            "#a{background-color:blue}@media (prefers-color-scheme: light){#a{background-color:red}}"
            "#b{background-color:red}@media (prefers-color-scheme: dark){#b{background-color:blue}}"
            "#c{background-color:light-dark(red, blue)}@media (prefers-color-scheme: dark){#c{background-color:green}}")
        rows = render(css, '<p id="a">A</p><p id="b">B</p><div style="color-scheme:dark"><p id="c">C</p></div>')
        self.assertEqual([(r["text"], r["background"]) for r in rows], [("A", RED), ("B", RED), ("C", BLUE)])

    def test_page_color_scheme_declaration_does_not_change_preference(self):
        for scheme in ("dark", "only dark", "dark light"):
            with self.subTest(scheme=scheme):
                self.assert_matches(f":root{{color-scheme:{scheme}}}@media (prefers-color-scheme:light){{p{{color:red}}}}")
                self.assert_matches(f":root{{color-scheme:{scheme}}}@media (prefers-color-scheme:dark){{p{{color:red}}}}",
                                    False)

    def test_nesting_with_other_rules(self):
        query = "@media (prefers-color-scheme: light)"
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
        condition = "(prefers-color-scheme)"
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
