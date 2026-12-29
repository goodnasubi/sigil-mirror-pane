"""段6hr　prefers-reduced-motion を @media へ接続する回帰。

期待値は Media Queries 5 の値（no-preference / reduce）・真偽文脈・誤りの扱いから、
選好なし（OS 設定は読まない）として手で求めた。
"""

import unittest

from kagami import layout

RED = "#ff0000"
M = "prefers-reduced-motion"

MATCH = [
    f"({M}: no-preference)", f"( {M.upper()} : NO-PREFERENCE )", f"not ({M})", f"not ({M}: reduce)",
    f"screen and ({M}: no-preference)", f"all and ({M}: no-preference)",
    f"only screen and ({M}: no-preference)", f"not print and ({M}: no-preference)",
    f"not screen and ({M}: reduce)", f"({M}: no-preference) and (min-width: 100px)",
    f"({M}: no-preference) and (prefers-color-scheme: light) and (forced-colors: none)"
    " and (prefers-contrast: no-preference) and (width: 480px)",
    f"(prefers-contrast: no-preference) and ({M}: no-preference)",
    f"({M}: reduce), ({M}: no-preference)", f"({M}: less), screen",
]
NO_MATCH = [
    f"({M})", f"({M}: reduce)", f"not ({M}: no-preference)", f"print and ({M}: no-preference)",
    f"screen and ({M}: reduce)", f"not screen and ({M}: no-preference)",
    f"({M}: no-preference) and (min-width: 481px)", f"({M}: no-preference) and (prefers-color-scheme: dark)",
    f"({M}: reduce), print",
    # タイプなしの only と、not の後の and は文法に無い。
    f"only ({M}: no-preference)", f"not ({M}: reduce) and (width: 480px)",
    f"not (width: 1px) and ({M}: no-preference)",
    # 未知の値と離散型への接頭辞は unknown で、not を付けても一致しない。
    f"({M}: less)", f"not ({M}: less)", f"({M}:)", f"not ({M}:)", f"({M}: 0)", f"not ({M}: 0)",
    f"(min-{M}: reduce)", f"not (min-{M}: reduce)", f"(max-{M}: no-preference)", f"not (max-{M}: no-preference)",
]


def render(css, body="<p>A</p>"):
    return layout(f"<style>{css}</style>{body}".encode(), 480)


class PrefersReducedMotionTests(unittest.TestCase):
    def assert_matches(self, css, want=True):
        self.assertEqual(render(css)[0]["color"], RED if want else "#000000")

    def test_queries(self):
        for queries, want in ((MATCH, True), (NO_MATCH, False)):
            for query in queries:
                with self.subTest(query=query):
                    self.assert_matches(f"@media {query}{{p{{color:red}}}}", want)

    def test_minimal_repro(self):
        css = (
            f"#a{{background-color:blue}}@media ({M}: no-preference){{#a{{background-color:red}}}}"
            f"#b{{background-color:red}}@media ({M}: reduce){{#b{{background-color:blue}}}}")
        rows = render(css, '<p id="a">A</p><p id="b">B</p>')
        self.assertEqual([(r["text"], r["background"]) for r in rows], [("A", RED), ("B", RED)])

    def test_nesting_with_other_rules(self):
        query = f"@media ({M}: no-preference)"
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
        condition = f"({M}: no-preference)"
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
