"""段6bv　表残り補完4（段6bu 指摘の修正・キャプション幅・table-layout: fixed の表 width・行/セルの height）。"""

import unittest

from kagami import layout, supports_matches
from viewer import document_text


def spots(html, width=320, zoom=100):
    return [(r["text"], r["x"], r["y"] + r.get("dy", 0)) for r in layout(html.encode(), width, zoom) if r["text"]]


def at(got, text):
    return next((x, y) for t, x, y in got if t == text)


def bars(got):
    return sorted(x for t, x, _ in got if t == "│")


def texts(got):
    return [t for t, _, _ in got if t != "│"]


ROW = "<tr><td>a</td><td>b</td><td>c</td></tr>"


class CollapsedLimitTests(unittest.TestCase):
    def test_collapsed_columns_beyond_cells_do_not_widen_the_limit(self):
        cols = "<col>" * 3 + '<col style="visibility:collapse">' * 3
        got = spots(f"<table>{cols}{ROW}</table>", width=64)
        # 残る列は 3 列で、64px（4 字）の表には収まらないので縦に並べる。
        self.assertEqual([y for t, _, y in got if t in ("a", "b", "c")], [0, 20, 40])

    def test_collapsed_columns_inside_cells_still_count_as_removed(self):
        html = ('<table><col><col style="visibility:collapse"><col style="visibility:collapse"><col><col>'
                "<tr><td>a</td><td>x</td><td>y</td><td>b</td><td>c</td></tr></table>")
        got = spots(html, width=80)
        self.assertEqual(texts(got), ["a", "b", "c"])
        self.assertEqual({y for _, _, y in got}, {0})


class AnonymousCellTests(unittest.TestCase):
    def test_empty_anonymous_cell_hides_separator(self):
        html = ('<div style="display:table;empty-cells:%s"><div style="display:table-row">'
                '<div style="display:table-cell">a</div><div></div>'
                '<div style="display:table-cell">c</div></div></div>')
        shown = bars(spots(html % "show"))
        hidden = bars(spots(html % "hide"))
        self.assertEqual(len(shown), 2)
        self.assertEqual(len(hidden), 1)


class ColumnGroupCollapseTests(unittest.TestCase):
    def test_html_and_css_group_collapse_win_over_visible_child(self):
        html = ('<table><colgroup style="visibility:collapse"><col style="visibility:visible"><col></colgroup><col>%s</table>'
                % ROW)
        got = spots(html)
        self.assertEqual(texts(got), ["c"])
        css = ('<div style="display:table"><div style="display:table-column-group;visibility:collapse">'
               '<div style="display:table-column;visibility:visible"></div><div style="display:table-column"></div></div>'
               '<div style="display:table-column"></div><div style="display:table-row">'
               '<div style="display:table-cell">a</div><div style="display:table-cell">b</div>'
               '<div style="display:table-cell">c</div></div></div>')
        self.assertEqual(texts(spots(css)), ["c"])


class CaptionWidthTests(unittest.TestCase):
    CAP = "A LONG CAPTION TEXT"

    def test_display_table_shrinks_to_caption(self):
        for side in ("top", "bottom"):
            html = (f'<div style="display:table;caption-side:{side}"><div style="display:table-caption">{self.CAP}</div>'
                    '<div style="display:table-row"><div style="display:table-cell">a</div></div></div>')
            got = spots(html)
            self.assertIn(self.CAP, texts(got), side)

    def test_inline_table_and_float_follow(self):
        html = '<table style="display:inline-table"><caption>A LONG CAPTION</caption><tr><td>a</td></tr></table><span>AFTER</span>'
        got = spots(html)
        self.assertIn("A LONG CAPTION", texts(got))
        self.assertGreater(at(got, "AFTER")[0], 0)

    def test_caption_does_not_change_table_without_it(self):
        plain = spots('<div style="display:table"><div style="display:table-row"><div style="display:table-cell">a</div>'
                      '<div style="display:table-cell">b</div></div></div>')
        self.assertEqual(at(plain, "b")[0], 32)

    def test_zoom(self):
        html = (f'<div style="display:table"><div style="display:table-caption">{self.CAP}</div>'
                '<div style="display:table-row"><div style="display:table-cell">a</div></div></div>')
        self.assertIn(self.CAP, texts(spots(html, width=640, zoom=200)))


class FixedWidthTests(unittest.TestCase):
    def test_table_width_shares_columns_equally(self):
        html = f'<table style="table-layout:fixed;width:160px">{ROW}</table>'
        got = spots(html)
        self.assertEqual((at(got, "a")[0], at(got, "b")[0], at(got, "c")[0]), (0, 64, 128))

    def test_percent_and_calc_widths(self):
        for width in ("50%", "calc(100px + 60px)"):
            got = spots(f'<table style="table-layout:fixed;width:{width}">{ROW}</table>')
            self.assertEqual(at(got, "b")[0], 64, width)

    def test_columns_with_widths_share_the_rest(self):
        got = spots(f'<table style="table-layout:fixed;width:200px"><col width="32">{ROW}</table>')
        self.assertEqual((at(got, "b")[0], at(got, "c")[0]), (48, 128))

    def test_auto_width_and_auto_layout_are_unchanged(self):
        auto_width = spots(f'<table style="table-layout:fixed">{ROW}</table>')
        self.assertEqual(at(auto_width, "b")[0], 32)
        # 段6ca: table-layout: auto でも、表自身の width があるときは列幅の合計が表の幅になるよう余りを配る（従来は 32）。
        auto_layout = spots(f'<table style="width:160px">{ROW}</table>')
        self.assertEqual(at(auto_layout, "b")[0], 64)

    def test_zoom_follows(self):
        got = spots(f'<table style="table-layout:fixed;width:160px">{ROW}</table>', width=640, zoom=200)
        self.assertEqual(at(got, "b")[0], 128)

    def test_css_table_width_is_shared_since_6bw(self):
        # 段6bw で display: table の width も HTML の <table> と同じ規則で配る（段6bv では対象外だった）。
        html = ('<div style="display:table;table-layout:fixed;width:160px"><div style="display:table-row">'
                '<div style="display:table-cell">a</div><div style="display:table-cell">b</div></div></div>')
        self.assertEqual(at(spots(html), "b")[0], 96)


class HeightTests(unittest.TestCase):
    def test_cell_and_row_height_set_the_row(self):
        got = spots('<table><tr><td style="height:60px">a</td><td>b</td></tr><tr><td>c</td></tr></table>')
        self.assertEqual(at(got, "c")[1], 60)
        got = spots('<table><tr style="height:60px"><td>a</td></tr><tr><td>c</td></tr></table>')
        self.assertEqual(at(got, "c")[1], 60)
        got = spots('<table><tbody style="height:100px"><tr><td>a</td></tr></tbody><tr><td>c</td></tr></table>')
        self.assertEqual(at(got, "c")[1], 100)

    def test_content_taller_than_height_stretches(self):
        got = spots('<table><tr><td style="height:10px">a<br>a2<br>a3</td></tr><tr><td>c</td></tr></table>')
        self.assertEqual((at(got, "a3")[1], at(got, "c")[1]), (40, 60))

    def test_percent_height_is_ignored(self):
        got = spots('<table><tr><td style="height:50%">a</td></tr><tr><td>c</td></tr></table>')
        self.assertEqual(at(got, "c")[1], 20)

    def test_vertical_align_uses_content_height(self):
        for align, expected in (("top", 0), ("middle", 20), ("bottom", 40)):
            got = spots(f'<table><tr><td style="height:60px;vertical-align:{align}">a</td><td>b</td></tr></table>')
            self.assertEqual(at(got, "a")[1], expected, align)
        got = spots('<table><tr style="height:60px"><td style="vertical-align:bottom">a</td></tr></table>')
        self.assertEqual(at(got, "a")[1], 40)
        got = spots('<table><tbody style="height:100px"><tr><td style="vertical-align:bottom">a</td></tr></tbody></table>')
        self.assertEqual(at(got, "a")[1], 80)

    def test_vertical_align_without_height_is_unchanged(self):
        got = spots('<table><tr><td style="vertical-align:bottom">a<br>a2</td><td style="vertical-align:bottom">b</td></tr></table>')
        self.assertEqual((at(got, "a")[1], at(got, "b")[1]), (0, 20))

    def test_css_rows_cells_and_groups(self):
        html = ('<div style="display:table"><div style="display:table-row;height:60px"><div style="display:table-cell;vertical-align:bottom">a</div></div>'
                '<div style="display:table-row"><div style="display:table-cell">c</div></div></div>')
        got = spots(html)
        self.assertEqual((at(got, "a")[1], at(got, "c")[1]), (40, 60))
        html = ('<div style="display:table"><div style="display:table-row-group;height:100px"><div style="display:table-row">'
                '<div style="display:table-cell;vertical-align:bottom">a</div></div></div>'
                '<div style="display:table-row"><div style="display:table-cell">c</div></div></div>')
        got = spots(html)
        self.assertEqual((at(got, "a")[1], at(got, "c")[1]), (80, 100))
        html = ('<div style="display:table"><div style="display:table-row"><div style="display:table-cell;height:60px">a</div></div>'
                '<div style="display:table-row"><div style="display:table-cell">c</div></div></div>')
        self.assertEqual(at(spots(html), "c")[1], 60)

    def test_zoom_follows(self):
        got = spots('<table><tr><td style="height:60px">a</td></tr><tr><td>c</td></tr></table>', width=640, zoom=200)
        self.assertEqual(at(got, "c")[1], 120)

    def test_collapsed_row_height_is_not_kept(self):
        got = spots('<table><tr style="visibility:collapse;height:60px"><td>z</td></tr><tr><td>c</td></tr></table>')
        self.assertEqual(texts(got), ["c"])
        self.assertEqual(at(got, "c")[1], 0)


class SupportsTests(unittest.TestCase):
    def test_supported_forms_are_true(self):
        for decl in ("height:40px", "width:calc(100px + 60px)", "table-layout:fixed"):
            self.assertTrue(supports_matches(f"({decl})"), decl)

    def test_unsupported_forms_are_false(self):
        for decl in ("height:weird", "table-layout:weird"):
            self.assertFalse(supports_matches(f"({decl})"), decl)

    def test_invalid_height_is_ignored_and_following_rules_apply(self):
        css = "td{height:weird;vertical-align:bottom} tr{height:60px}"
        got = spots(f"<style>{css}</style><table><tr><td>a</td></tr><tr><td>c</td></tr></table>")
        # 不正な height はその宣言だけを無視し、後続の規則（行の height・vertical-align）は効く。
        self.assertEqual((at(got, "a")[1], at(got, "c")[1]), (40, 100))

    def test_container_style_query_for_table_layout(self):
        css = ("div{container-type:inline-size;table-layout:fixed} "
               "@container style(table-layout:fixed){table{table-layout:fixed;width:160px}}")
        got = spots(f"<style>{css}</style><div><table>{ROW}</table></div>")
        self.assertEqual(at(got, "b")[0], 64)


class ExistingBehaviourTests(unittest.TestCase):
    def test_plain_table_unchanged(self):
        got = spots(f"<table>{ROW}</table>")
        self.assertEqual([x for t, x, _ in got if t in ("a", "b", "c")], [0, 32, 64])

    def test_hidden_and_collapsed_text_stays_out_of_search(self):
        html = ('<table><tr style="visibility:collapse;height:60px"><td>GONE</td></tr>'
                '<tr style="visibility:hidden"><td>GHOST</td></tr><tr><td>keep</td></tr></table>')
        text = document_text(layout(html.encode(), 320, 100))
        self.assertNotIn("GONE", text)
        self.assertNotIn("GHOST", text)
        self.assertIn("keep", text)


if __name__ == "__main__":
    unittest.main()
