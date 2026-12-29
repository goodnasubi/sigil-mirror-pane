"""段6hs　prefers-reduced-transparency を @media へ接続する回帰。

期待値は Media Queries 5 §12.2 の値（no-preference / reduce）・真偽文脈・誤りの扱いから、
選好なし（OS 設定は読まない）として手で求めた。
"""

import unittest

from kagami import layout

RED = "#ff0000"
T = "prefers-reduced-transparency"

MATCH = [
    f"({T}: no-preference)", f"( {T.upper()} : NO-PREFERENCE )", f"not ({T})", f"not ({T}: reduce)",
    f"screen and ({T}: no-preference)", f"all and ({T}: no-preference)",
    f"only screen and ({T}: no-preference)", f"not print and ({T}: no-preference)",
    f"not screen and ({T}: reduce)", f"({T}: no-preference) and (min-width: 100px)",
    f"({T}: no-preference) and (prefers-color-scheme: light) and (forced-colors: none)"
    " and (prefers-contrast: no-preference) and (prefers-reduced-motion: no-preference) and (width: 480px)",
    f"(prefers-reduced-motion: no-preference) and ({T}: no-preference)",
    f"({T}: reduce), ({T}: no-preference)", f"({T}: less), screen",
]
NO_MATCH = [
    f"({T})", f"({T}: reduce)", f"not ({T}: no-preference)", f"print and ({T}: no-preference)",
    f"screen and ({T}: reduce)", f"not screen and ({T}: no-preference)",
    f"({T}: no-preference) and (min-width: 481px)", f"({T}: no-preference) and (prefers-color-scheme: dark)",
    f"({T}: no-preference) and (forced-colors: active)",
    f"({T}: no-preference) and (prefers-contrast: more)",
    f"({T}: no-preference) and (prefers-reduced-motion: reduce)",
    f"({T}: reduce), print",
    # タイプなしの only と、not の後の and は文法に無い。
    f"only ({T}: no-preference)", f"not ({T}: reduce) and (width: 480px)",
    f"not (width: 1px) and ({T}: no-preference)",
    # 未知の値と離散型への接頭辞は unknown で、not を付けても一致しない。
    f"({T}: less)", f"not ({T}: less)", f"({T}:)", f"not ({T}:)", f"({T}: 0)", f"not ({T}: 0)",
    f"(min-{T}: reduce)", f"not (min-{T}: reduce)", f"(max-{T}: no-preference)", f"not (max-{T}: no-preference)",
]


def render(css, body="<p>A</p>"):
    return layout(f"<style>{css}</style>{body}".encode(), 480)


class PrefersReducedTransparencyTests(unittest.TestCase):
    def assert_matches(self, css, want=True):
        self.assertEqual(render(css)[0]["color"], RED if want else "#000000")

    def test_queries(self):
        for queries, want in ((MATCH, True), (NO_MATCH, False)):
            for query in queries:
                with self.subTest(query=query):
                    self.assert_matches(f"@media {query}{{p{{color:red}}}}", want)

    def test_minimal_repro(self):
        css = (
            f"#a{{background-color:blue}}@media ({T}: no-preference){{#a{{background-color:red}}}}"
            f"#b{{background-color:red}}@media ({T}: reduce){{#b{{background-color:blue}}}}")
        rows = render(css, '<p id="a">A</p><p id="b">B</p>')
        self.assertEqual([(r["text"], r["background"]) for r in rows], [("A", RED), ("B", RED)])

    def test_nesting_with_other_rules(self):
        query = f"@media ({T}: no-preference)"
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
        condition = f"({T}: no-preference)"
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
