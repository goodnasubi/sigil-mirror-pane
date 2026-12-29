"""段6ht　prefers-reduced-data を @media へ接続する回帰。

期待値は Media Queries 5 §12.7 の値（no-preference / reduce）・真偽文脈・誤りの扱いから、
選好なし（OS 設定は読まない）として手で求めた。
"""

import unittest

from kagami import layout

RED = "#ff0000"
DATA = "prefers-reduced-data"

MATCH = [
    f"({DATA}: no-preference)", f"( {DATA.upper()} : NO-PREFERENCE )", f"not ({DATA})", f"not ({DATA}: reduce)",
    f"screen and ({DATA}: no-preference)", f"all and ({DATA}: no-preference)",
    f"only screen and ({DATA}: no-preference)", f"not print and ({DATA}: no-preference)",
    f"not screen and ({DATA}: reduce)", f"({DATA}: no-preference) and (min-width: 100px)",
    f"({DATA}: no-preference) and (prefers-color-scheme: light) and (forced-colors: none)"
    " and (prefers-contrast: no-preference) and (prefers-reduced-motion: no-preference)"
    " and (prefers-reduced-transparency: no-preference) and (width: 480px)",
    f"(prefers-reduced-motion: no-preference) and ({DATA}: no-preference)",
    f"({DATA}: reduce), ({DATA}: no-preference)", f"({DATA}: less), screen",
]
NO_MATCH = [
    f"({DATA})", f"({DATA}: reduce)", f"not ({DATA}: no-preference)", f"print and ({DATA}: no-preference)",
    f"screen and ({DATA}: reduce)", f"not screen and ({DATA}: no-preference)",
    f"({DATA}: no-preference) and (min-width: 481px)", f"({DATA}: no-preference) and (prefers-color-scheme: dark)",
    f"({DATA}: no-preference) and (forced-colors: active)",
    f"({DATA}: no-preference) and (prefers-contrast: more)",
    f"({DATA}: no-preference) and (prefers-reduced-motion: reduce)",
    f"({DATA}: no-preference) and (prefers-reduced-transparency: reduce)",
    f"({DATA}: reduce), print",
    # タイプなしの only と、not の後の and は文法に無い。
    f"only ({DATA}: no-preference)", f"not ({DATA}: reduce) and (width: 480px)",
    f"not (width: 1px) and ({DATA}: no-preference)",
    # 未知の値と離散型への接頭辞は unknown で、not を付けても一致しない。
    f"({DATA}: less)", f"not ({DATA}: less)", f"({DATA}:)", f"not ({DATA}:)", f"({DATA}: 0)", f"not ({DATA}: 0)",
    f"(min-{DATA}: reduce)", f"not (min-{DATA}: reduce)", f"(max-{DATA}: no-preference)", f"not (max-{DATA}: no-preference)",
]


def render(css, body="<p>A</p>"):
    return layout(f"<style>{css}</style>{body}".encode(), 480)


class PrefersReducedDataTests(unittest.TestCase):
    def assert_matches(self, css, want=True):
        self.assertEqual(render(css)[0]["color"], RED if want else "#000000")

    def test_queries(self):
        for queries, want in ((MATCH, True), (NO_MATCH, False)):
            for query in queries:
                with self.subTest(query=query):
                    self.assert_matches(f"@media {query}{{p{{color:red}}}}", want)

    def test_minimal_repro(self):
        css = (
            f"#a{{background-color:blue}}@media ({DATA}: no-preference){{#a{{background-color:red}}}}"
            f"#b{{background-color:red}}@media ({DATA}: reduce){{#b{{background-color:blue}}}}")
        rows = render(css, '<p id="a">A</p><p id="b">B</p>')
        self.assertEqual([(r["text"], r["background"]) for r in rows], [("A", RED), ("B", RED)])

    def test_nesting_with_other_rules(self):
        query = f"@media ({DATA}: no-preference)"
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

    def test_nested_mismatch(self):
        for outer, inner in (("screen", f"({DATA}: reduce)"), (f"({DATA})", "all")):
            with self.subTest(outer=outer, inner=inner):
                self.assert_matches(f"@media {outer}{{@media {inner}{{p{{color:red}}}}}}", False)

    def test_limits_unchanged(self):
        condition = f"({DATA}: no-preference)"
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
