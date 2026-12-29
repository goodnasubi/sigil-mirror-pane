"""段6hq　Media Queries 5 §12.3 の選好なしを前提に、期待色を手計算する。"""

import unittest

from kagami import layout

RED, BLUE = "#ff0000", "#0000ff"
PREF = "(prefers-contrast: no-preference)"


def render(css, body="<p>A</p>"):
    return layout(f"<style>{css}</style>{body}".encode(), 480)


class PrefersContrastTests(unittest.TestCase):
    def check_query(self, query, expected):
        with self.subTest(query=query):
            css = f"p{{color:blue}}@media {query}{{p{{color:red}}}}"
            self.assertEqual(render(css)[0]["color"], expected)

    def test_values_and_boolean(self):
        self.check_query(PREF, RED)
        self.check_query("not " + PREF, BLUE)
        self.check_query("( PREFERS-CONTRAST : NO-PREFERENCE )", RED)
        for query in ("(prefers-contrast:less)", "(prefers-contrast: more)",
                      "(prefers-contrast: custom)", "(prefers-contrast)"):
            self.check_query(query, BLUE)
            self.check_query("not " + query, RED)

    def test_invalid(self):
        for query in ("(prefers-contrast: auto)", "(prefers-contrast:)",
                      "(prefers-contrast: more less)", "(prefers-contrast: 0)",
                      "(min-prefers-contrast: more)", "(max-prefers-contrast: less)"):
            self.check_query(query, BLUE)
            self.check_query("not " + query, BLUE)
            self.check_query(f"{query}, {PREF}", RED)
        self.check_query("only " + PREF, BLUE)
        self.check_query("not (prefers-contrast: more) and (width: 480px)", BLUE)

    def test_combinations(self):
        for query in (f"only screen and {PREF}", f"all and {PREF}", f"not print and {PREF}",
                      "not screen and (prefers-contrast: less)", f"(prefers-contrast), {PREF}",
                      f"(min-width:480px) and {PREF} and (prefers-color-scheme:light) and (forced-colors:none)"):
            self.check_query(query, RED)
        for query in (f"print and {PREF}", f"not screen and {PREF}", "(prefers-contrast:more), print",
                      f"{PREF} and (min-width:481px)", f"(prefers-color-scheme:dark) and {PREF}",
                      f"{PREF} and (forced-colors:active)", "(width:480px) and (prefers-contrast)"):
            self.check_query(query, BLUE)

    def test_nesting(self):
        for rule in ("@media screen", "@supports (color:red)", "@layer a", "@container (min-width:1px)"):
            for condition, expected in ((PREF, BLUE), ("(prefers-contrast: more)", RED)):
                media = "@media " + condition
                for outer, inner in ((rule, media), (media, rule)):
                    with self.subTest(outer=outer, inner=inner):
                        css = ("body{container-type:inline-size;color:red;color-scheme:dark}"
                               f"{outer}{{{inner}{{p{{color:light-dark(red,blue)}}}}}}")
                        self.assertEqual(render(css)[0]["color"], expected)

    def test_minimal_repro(self):
        css = (
            "#a{background-color:blue}@media (prefers-contrast: no-preference){#a{background-color:red}}"
            "#b{background-color:red}@media (prefers-contrast: more){#b{background-color:blue}}")
        rows = render(css, '<p id="a">A</p><p id="b">B</p>')
        self.assertEqual([(r["text"], r["background"]) for r in rows], [("A", RED), ("B", RED)])

    def test_limits_unchanged(self):
        condition = "(prefers-contrast: no-preference)"
        for n, want in ((32, True), (33, False)):
            with self.subTest(conditions=n):
                self.assertEqual(render(f"@media {' and '.join([condition] * n)}{{p{{color:red}}}}")[0]["color"], RED if want else "#000000")
        for n, want in ((128, True), (129, False)):
            with self.subTest(queries=n):
                self.assertEqual(render(f"@media {','.join([condition] * n)}{{p{{color:red}}}}")[0]["color"], RED if want else "#000000")
        for n, want in ((8, True), (9, False)):
            with self.subTest(depth=n):
                self.assertEqual(render(f"@media {condition}{{" * n + "p{color:red}" + "}" * n)[0]["color"], RED if want else "#000000")


if __name__ == "__main__":
    unittest.main()
