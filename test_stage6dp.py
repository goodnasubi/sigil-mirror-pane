"""段6dp　grid 列トラック（auto / min-content / max-content / fit-content）がアイテムの width・min-width・max-width を数える。"""

import unittest

from kagami import supports_matches
from test_stage6ck import spots


def grid(columns, first="", second="", extra=""):
    return (f'<div style="display:grid;grid-template-columns:{columns};width:300px;{extra}">'
            f'<div style="border:2px solid;{first}">a</div><div style="{second}">b</div></div>')


def xs(html):
    return {text: x for text, x, _ in spots(html)}


class ColumnTrackTests(unittest.TestCase):
    TRACKS = ("auto 1fr", "min-content 1fr", "max-content 1fr", "fit-content(100px) 1fr")

    def test_specified_width_makes_the_track(self):
        for columns in self.TRACKS:
            with self.subTest(columns=columns):
                self.assertEqual(xs(grid(columns, "width:50px")), {"a": 2, "b": 54})

    def test_min_width_makes_the_track(self):
        for columns in self.TRACKS:
            with self.subTest(columns=columns):
                self.assertEqual(xs(grid(columns, "min-width:80px")), {"a": 2, "b": 84})

    def test_max_width_caps_the_content(self):
        for columns in self.TRACKS:
            with self.subTest(columns=columns):
                self.assertEqual(xs(grid(columns, "max-width:10px"))["b"], 14)

    def test_min_width_wins_over_max_width(self):
        self.assertEqual(xs(grid("auto 1fr", "min-width:80px;max-width:20px"))["b"], 84)

    def test_fixed_column_follows_the_auto_column(self):
        html = grid("auto 100px", "width:50px", extra="justify-content:start")
        self.assertEqual(xs(html), {"a": 2, "b": 54})
        # 既定の justify-content: normal では auto 列が余りを吸収する（現行の分布）。
        self.assertEqual(xs(grid("auto 100px", "width:50px"))["b"], 200)

    def test_largest_outer_size_among_rows_decides(self):
        html = ('<div style="display:grid;grid-template-columns:auto 1fr;width:300px">'
                '<div style="border:2px solid;width:50px">a</div><div>b</div>'
                '<div style="border:2px solid;width:90px">c</div><div>d</div></div>')
        got = xs(html)
        self.assertEqual((got["b"], got["d"]), (94, 94))

    def test_px_equivalence_of_ways_to_give_the_same_size(self):
        base = xs(grid("auto 1fr", "width:64px"))
        for css in ("min-width:64px", "width:4em", "width:64px;min-width:10px", "width:100px;max-width:64px"):
            with self.subTest(css=css):
                self.assertEqual(xs(grid("auto 1fr", css)), base)
        self.assertEqual(base, {"a": 2, "b": 68})

    def test_text_wrapping_follows_the_specified_width(self):
        text = "hello world foo bar baz"
        html = grid("auto 1fr", "width:100px").replace(">a<", f">{text}<")
        fixed = [t for t, _, _ in spots(html) if t != "b"]
        other = grid("auto 1fr", "min-width:100px;max-width:100px").replace(">a<", f">{text}<")
        self.assertEqual(fixed, [t for t, _, _ in spots(other) if t != "b"])
        self.assertGreater(len(fixed), 1)


class UnchangedTests(unittest.TestCase):
    def test_text_and_padding_only_columns(self):
        long = grid("auto 1fr").replace(">a<", ">0123456789<")
        self.assertEqual(xs(long)["b"], 164)
        padded = grid("auto 1fr", "padding:20px").replace(">a<", ">x<")
        self.assertEqual(xs(padded)["b"], 60)

    def test_rows_fr_gap_and_minmax(self):
        html = grid("1fr 2fr", extra="column-gap:10px")
        self.assertEqual(xs(html)["b"], 107)   # (300-10) の 1/3 の次の列
        html = grid("minmax(50px, 1fr) 1fr")
        self.assertEqual(xs(html)["b"], 150)
        html = ('<div style="display:grid;grid-template-rows:auto 1fr;height:80px;width:300px">'
                '<div style="border:2px solid;height:80px">a</div><div>b</div></div>')
        ys = {t: y for t, _, y in spots(html)}
        self.assertEqual(ys["b"], 84)

    def test_percent_and_intrinsic_widths_are_not_counted(self):
        self.assertEqual(xs(grid("auto 1fr", "width:50%"))["b"], 20)
        self.assertEqual(xs(grid("auto 1fr", "width:max-content"))["b"], 20)

    def test_table_cells_are_unchanged(self):
        page = '<table><tr><td style="width:200px;border:2px solid">hello world</td><td>x</td></tr></table>'
        self.assertEqual(spots(page)[0][1], 2)


class SupportsTests(unittest.TestCase):
    def test_supports_is_unchanged(self):
        self.assertTrue(supports_matches("(grid-template-columns: auto 1fr)"))
        self.assertTrue(supports_matches("(grid-template-columns: fit-content(100px) 1fr)"))
        self.assertFalse(supports_matches("(grid-template-columns: fit-content)"))

    def test_invalid_declaration_keeps_the_previous_one(self):
        html = grid("auto 1fr;grid-template-columns:bogus")
        self.assertEqual(xs(html)["b"], 20)


if __name__ == "__main__":
    unittest.main()
