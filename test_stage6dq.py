"""段6dq　grid fr 列の自動最小値が、アイテムの width・min-width・max-width を数える。"""

import unittest

from kagami import supports_matches
from test_stage6ck import spots

LONG = "0123456789012345678901234567890123456789"   # 半角 40 文字（折り返せない 1 語）


def grid(columns, first="", text="a", extra=""):
    return (f'<div style="display:grid;grid-template-columns:{columns};width:300px;{extra}">'
            f'<div style="border:2px solid;{first}">{text}</div><div>b</div></div>')


def xs(html):
    return {text: x for text, x, _ in spots(html)}


class FrMinimumTests(unittest.TestCase):
    AUTO_MIN = ("1fr 1fr", "minmax(auto, 1fr) 1fr", "minmax(min-content, 1fr) 1fr")

    def test_specified_width_makes_the_minimum(self):
        for columns in self.AUTO_MIN:
            with self.subTest(columns=columns):
                self.assertEqual(xs(grid(columns, "width:200px")), {"a": 2, "b": 204})

    def test_min_width_makes_the_minimum(self):
        for columns in self.AUTO_MIN:
            with self.subTest(columns=columns):
                self.assertEqual(xs(grid(columns, "min-width:200px")), {"a": 2, "b": 204})

    def test_size_within_the_share_keeps_the_share(self):
        for columns in self.AUTO_MIN:
            with self.subTest(columns=columns):
                self.assertEqual(xs(grid(columns, "width:100px"))["b"], 150)
                self.assertEqual(xs(grid(columns, "max-width:10px"))["b"], 150)

    def test_fr_ratio_with_a_wider_minimum(self):
        self.assertEqual(xs(grid("1fr 2fr", "width:200px"))["b"], 204)
        self.assertEqual(xs(grid("1fr 2fr", "width:100px"))["b"], 104)   # 最小値 104 > 配分 100
        self.assertEqual(xs(grid("1fr 2fr"))["b"], 100)

    def test_max_width_and_min_width_precedence(self):
        self.assertEqual(xs(grid("1fr 1fr", "width:200px;max-width:100px"))["b"], 150)
        self.assertEqual(xs(grid("1fr 1fr", "min-width:200px;max-width:20px"))["b"], 204)

    def test_explicit_minimum_is_not_widened(self):
        for first in ("width:200px", "min-width:200px"):
            with self.subTest(first=first):
                self.assertEqual(xs(grid("minmax(50px, 1fr) 1fr", first))["b"], 150)

    def test_content_minimum_still_counts(self):
        self.assertEqual(xs(grid("1fr 1fr", text=LONG))["b"], 304)

    def test_largest_outer_size_among_rows_decides(self):
        html = ('<div style="display:grid;grid-template-columns:1fr 1fr;width:300px">'
                '<div style="border:2px solid;width:180px">a</div><div>b</div>'
                '<div style="border:2px solid;width:220px">c</div><div>d</div></div>')
        got = xs(html)
        self.assertEqual((got["b"], got["d"]), (224, 224))

    def test_px_equivalence_of_ways_to_give_the_same_size(self):
        base = xs(grid("1fr 1fr", "width:200px"))
        for css in ("min-width:200px", "width:12.5em", "width:200px;min-width:10px", "width:300px;max-width:200px"):
            with self.subTest(css=css):
                self.assertEqual(xs(grid("1fr 1fr", css)), base)


class UnchangedTests(unittest.TestCase):
    def test_auto_columns_and_plain_fr_distribution(self):
        self.assertEqual(xs(grid("auto 1fr", "width:50px"))["b"], 54)           # 段6dp
        self.assertEqual(xs(grid("1fr 1fr"))["b"], 150)
        self.assertEqual(xs(grid("1fr 2fr", extra="column-gap:10px"))["b"], 107)
        self.assertEqual(xs(grid("minmax(50px, 1fr) 1fr"))["b"], 150)

    def test_percent_and_keyword_widths_are_not_counted(self):
        self.assertEqual(xs(grid("1fr 1fr", "width:80%"))["b"], 150)
        self.assertEqual(xs(grid("1fr 1fr", "width:max-content"))["b"], 150)

    def test_rows_and_table_cells_are_unchanged(self):
        html = ('<div style="display:grid;grid-template-rows:auto 1fr;height:80px;width:300px">'
                '<div style="border:2px solid;height:80px">a</div><div>b</div></div>')
        self.assertEqual({t: y for t, _, y in spots(html)}["b"], 84)
        page = '<table><tr><td style="width:200px;border:2px solid">hello world</td><td>x</td></tr></table>'
        self.assertEqual(spots(page)[0][1], 2)


class SupportsTests(unittest.TestCase):
    def test_supports_is_unchanged(self):
        self.assertTrue(supports_matches("(grid-template-columns: 1fr 1fr)"))
        self.assertTrue(supports_matches("(grid-template-columns: minmax(auto, 1fr) 1fr)"))
        self.assertFalse(supports_matches("(grid-template-columns: minmax(1fr))"))

    def test_invalid_declaration_keeps_the_previous_one(self):
        self.assertEqual(xs(grid("1fr 1fr;grid-template-columns:bogus", "width:200px"))["b"], 204)


if __name__ == "__main__":
    unittest.main()
