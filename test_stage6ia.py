"""段6ia　scripting を @media へ接続する回帰。

期待値は Media Queries 5 の値（none / initial-only / enabled）・真偽文脈・誤りの扱いから、
CSS 評価の実値を none（JS は既定で無効）として手で求めた。
"""

import unittest

from kagami import layout

RED = "#ff0000"
M = "scripting"
OTHERS = (
    "(prefers-color-scheme: light) and (forced-colors: none) and (prefers-contrast: no-preference)"
    " and (prefers-reduced-motion: no-preference) and (prefers-reduced-transparency: no-preference)"
    " and (prefers-reduced-data: no-preference) and (inverted-colors: none)")

MATCH = [
    f"({M}: none)", f"( {M.upper()} : NONE )", f"not ({M})", f"not ({M}: enabled)",
    f"not ({M}: initial-only)", f"screen and ({M}: none)", f"all and ({M}: none)",
    f"only screen and ({M}: none)", f"not print and ({M}: none)", f"not screen and ({M}: enabled)",
    f"({M}: none) and (width: 480px) and {OTHERS}", f"{OTHERS} and ({M}: none)",
    f"({M}: enabled), ({M}: none)", f"({M}: yes), screen",
]
NO_MATCH = [
    f"({M})", f"({M}: enabled)", f"({M}: initial-only)", f"not ({M}: none)", f"print and ({M}: none)",
    f"screen and ({M}: enabled)", f"not screen and ({M}: none)",
    f"({M}: none) and (min-width: 481px)", f"({M}: none) and (prefers-color-scheme: dark)",
    f"({M}: initial-only), print",
    # タイプなしの only と、not の後の and は文法に無い。
    f"only ({M}: none)", f"not ({M}: enabled) and (width: 480px)", f"not (width: 1px) and ({M}: none)",
    # 未知の値と離散型への接頭辞は unknown で、not を付けても一致しない。
    f"({M}: yes)", f"not ({M}: yes)", f"({M}: initial)", f"not ({M}: initial)",
    f"({M}: no-preference)", f"not ({M}: no-preference)", f"({M}:)", f"not ({M}:)",
    f"({M}: 0)", f"not ({M}: 0)",
    f"(min-{M}: none)", f"not (min-{M}: none)", f"(max-{M}: none)", f"not (max-{M}: none)",
]


def render(css, body="<p>A</p>"):
    return layout(f"<style>{css}</style>{body}".encode(), 480)


class ScriptingMediaTests(unittest.TestCase):
    def assert_matches(self, css, want=True, body="<p>A</p>"):
        self.assertEqual(render(css, body)[0]["color"], RED if want else "#000000")

    def test_queries(self):
        for queries, want in ((MATCH, True), (NO_MATCH, False)):
            for query in queries:
                with self.subTest(query=query):
                    self.assert_matches(f"@media {query}{{p{{color:red}}}}", want)

    def test_minimal_repro(self):
        css = (
            f"#a{{background-color:blue}}@media ({M}: none){{#a{{background-color:red}}}}"
            f"#b{{background-color:red}}@media ({M}: enabled){{#b{{background-color:blue}}}}")
        rows = render(css, '<p id="a">A</p><p id="b">B</p>')
        self.assertEqual([(r["text"], r["background"]) for r in rows], [("A", RED), ("B", RED)])

    def test_script_element_does_not_change_value(self):
        # 文書にスクリプトがあっても、CSS 評価の実値は none のまま。
        self.assert_matches(f"@media ({M}: none){{p{{color:red}}}}", True,
                            "<script>var a = 1;</script><p>A</p>")

    def test_nesting_with_other_rules(self):
        query = f"@media ({M}: none)"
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
        condition = f"({M}: none)"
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
