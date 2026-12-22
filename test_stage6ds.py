"""段6ds　自動レイアウトの表で、colspan セルの指定幅 width・min-width がまたがる列へ配分される。"""

import unittest

from test_stage6ck import spots

LONG = "0123456789" * 3   # 半角 30 文字（折り返せない 1 語）


def table(first="", span=2, cells="bc", extra="", head="a"):
    return (f'<table {extra}><tr><td colspan="{span}" style="border:2px solid;{first}">{head}</td></tr>'
            f'<tr>{"".join(f"<td>{c}</td>" for c in cells)}</tr></table>')


def xs(html):
    return {text: x for text, x, _ in spots(html) if text != "│"}


class SpanWidthTests(unittest.TestCase):
    def test_width_is_shared_between_the_columns(self):
        # 単一列セルの width:200px は次のセルを左 208 に置く（段6dr）。2 列にまたがる場合は列と間隔の合計が同じ幅になる。
        self.assertEqual(xs(table("width:200px")), {"a": 2, "b": 0, "c": 112})
        self.assertEqual(xs(table("")), {"a": 2, "b": 0, "c": 32})

    def test_ways_to_give_the_same_width_agree(self):
        base = xs(table("width:200px"))
        for css in ("min-width:200px", "width:12.5em", "width:200px;min-width:10px", "width:300px;max-width:200px"):
            with self.subTest(css=css):
                self.assertEqual(xs(table(css)), base)
        attribute = ('<table><tr><td colspan="2" width="200" style="border:2px solid">a</td></tr>'
                     '<tr><td>b</td><td>c</td></tr></table>')
        self.assertEqual(xs(attribute), base)

    def test_max_width_and_min_width_precedence(self):
        self.assertEqual(xs(table("width:200px;max-width:100px"))["c"], 64)
        self.assertEqual(xs(table("min-width:200px;max-width:20px"))["c"], 112)   # min-width が勝つ

    def test_three_columns(self):
        self.assertEqual(xs(table("width:300px", span=3, cells="bcd")), {"a": 2, "b": 0, "c": 112, "d": 224})

    def test_smaller_width_keeps_the_content_columns(self):
        self.assertEqual(xs(table("width:20px"))["c"], 32)
        self.assertEqual(xs(table("width:100px"))["c"], 64)

    def test_wider_content_or_single_cell_wins(self):
        # 列がすでに指定幅以上なら動かさない（配分は不足分だけ）。
        self.assertEqual(xs(table("width:100px", cells=("0123456789ab", "c")))["c"], 13 * 16)
        wide = ('<table><tr><td colspan="2" style="width:100px">a</td></tr>'
                '<tr><td style="width:200px">b</td><td>c</td></tr></table>')
        self.assertEqual(xs(wide)["c"], 13 * 16)          # 200px = 12 字 + 間隔 1 字

    def test_largest_request_decides_among_spanning_cells(self):
        html = ('<table><tr><td colspan="2" style="width:120px">a</td></tr>'
                '<tr><td colspan="2" style="width:200px">b</td></tr>'
                '<tr><td>c</td><td>d</td></tr></table>')
        self.assertEqual(xs(html)["d"], xs(table("width:200px"))["c"])

    def test_spanned_cell_content_sizing_is_unchanged(self):
        # またがるセルの内容による列の決め方（折り返し）は従来どおり。指定幅がなければ同じ位置。
        self.assertEqual(xs(table("", head=LONG))["c"], 32)


class ReviewTests(unittest.TestCase):
    def test_column_max_width_hands_the_shortfall_to_the_other_column(self):
        # 列の max-width に達した列には配らず、不足分は余地のある列へ回す（Codex P2）。
        html = ('<table><colgroup><col style="max-width:16px"><col><col></colgroup>'
                '<tr><td colspan="2" style="border:2px solid;min-width:200px">a</td><td>e</td></tr>'
                '<tr><td>b</td><td>c</td><td>d</td></tr></table>')
        got = xs(html)
        self.assertEqual(got["d"], 13 * 16)   # 指定幅 12 字 + 間隔（第 1 列は 1 字、第 2 列が 10 字）
        self.assertEqual(got["c"], 32)

    def test_min_width_counts_when_width_is_unusable(self):
        base = xs(table("min-width:200px"))["c"]
        self.assertEqual(base, 112)
        for css in ("min-width:200px;width:0", "min-width:200px;width:50%", "min-width:200px;width:max-content"):
            with self.subTest(css=css):
                self.assertEqual(xs(table(css))["c"], base)

    def test_requests_for_the_same_span_are_aggregated(self):
        # 小さい要求を先に処理しても端数が左の列へ累積しない（Codex P2）。
        both = ('<table><tr><td colspan="2" style="width:64px">a</td></tr>'
                '<tr><td colspan="2" style="width:80px">b</td></tr><tr><td>c</td><td>d</td></tr></table>')
        only = ('<table><tr><td colspan="2" style="width:80px">b</td></tr><tr><td>c</td><td>d</td></tr></table>')
        self.assertEqual(xs(both)["d"], xs(only)["d"])
        reverse = both.replace("64px", "TMP").replace("80px", "64px").replace("TMP", "80px")
        self.assertEqual(xs(reverse)["d"], xs(only)["d"])


class UnchangedTests(unittest.TestCase):
    def test_fixed_layout_percent_and_keywords(self):
        self.assertEqual(xs(table("width:200px", extra="style='table-layout:fixed;width:300px'"))["c"], 160)
        self.assertEqual(xs(table("width:80%"))["c"], 32)
        self.assertEqual(xs(table("width:max-content"))["c"], 32)

    def test_single_column_cells_are_unchanged(self):
        single = '<table><tr><td style="border:2px solid;width:200px">a</td><td>c</td></tr></table>'
        self.assertEqual(xs(single), {"a": 2, "c": 208})
        self.assertEqual(xs('<table><tr><td>a</td><td>c</td></tr></table>'), {"a": 0, "c": 32})

    def test_col_element_width_and_caption(self):
        html = ('<table><caption>cap</caption><colgroup><col style="width:96px"><col></colgroup>'
                '<tr><td>b</td><td>c</td></tr></table>')
        self.assertEqual(xs(html)["c"], 112)

    def test_nested_in_shrink_width_container(self):
        outer = (f'<div style="display:flex"><div>{table("width:200px")}</div><div>X</div></div>')
        got = xs(outer)
        self.assertGreater(got["X"], got["c"])   # 隣の要素に重ならない


class DeclarationTests(unittest.TestCase):
    def test_invalid_declaration_keeps_the_next_rule(self):
        self.assertEqual(xs(table("width:bogus;width:200px"))["c"], 112)


if __name__ == "__main__":
    unittest.main()
