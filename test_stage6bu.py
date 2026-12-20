"""段6bu　表残り補完3（empty-cells・caption-side・visibility: collapse）。"""

import unittest

from kagami import layout, supports_matches
from viewer import document_text, find_matches


def spots(html, width=320, zoom=100):
    return [(r["text"], r["x"], r["y"] + r.get("dy", 0)) for r in layout(html.encode(), width, zoom) if r["text"]]


def at(got, text):
    return next((x, y) for t, x, y in got if t == text)


def bars(got):
    return sorted(x for t, x, _ in got if t == "│")


def texts(got):
    return [t for t, _, _ in got if t != "│"]


ROW = "<tr><td>a</td><td>b</td><td>c</td></tr>"
ROWS = ROW + "<tr><td>aa</td><td>bb</td><td>cc</td></tr>"
CELLS = '<tr><td></td><td>b</td><td> </td><td>d</td><td><span></span></td><td>e</td></tr>'


class EmptyCellsTests(unittest.TestCase):
    def test_default_shows_every_separator(self):
        self.assertEqual(bars(spots(f"<table>{CELLS}</table>")), [16, 48, 80, 112, 144])

    def test_hide_skips_separator_of_empty_cells(self):
        got = spots(f'<table style="empty-cells:hide">{CELLS}</table>')
        # 空セル（空・空白のみ・子要素だけ）の左の区切りは出さない。
        self.assertEqual(bars(got), [16, 80, 144])
        self.assertEqual(texts(got), ["b", "d", "e"])

    def test_show_is_the_default(self):
        self.assertEqual(spots(f'<table style="empty-cells:show">{CELLS}</table>'),
                         spots(f"<table>{CELLS}</table>"))

    def test_content_cells_are_not_empty(self):
        html = '<table style="empty-cells:hide"><tr><td>a</td><td><img src="x" alt="IMG"></td><td><hr></td><td><table><tr><td>n</td></tr></table></td></tr></table>'
        self.assertEqual(len(bars(spots(html))), 3)

    def test_inherited_and_overridden_per_cell(self):
        got = spots('<table style="empty-cells:hide"><tr><td>a</td><td style="empty-cells:show"></td><td>b</td><td></td></tr></table>')
        self.assertEqual(bars(got), [16, 48])
        # 行・行グループへの指定も子のセルへ継承する。
        got = spots('<table><tbody style="empty-cells:hide"><tr><td></td><td>b</td></tr></tbody></table>')
        self.assertEqual(bars(got), [16])

    def test_collapsed_borders_ignore_empty_cells(self):
        html = f'<table style="empty-cells:hide;border-collapse:collapse">{CELLS}</table>'
        self.assertEqual(bars(spots(html)), [16, 48, 80, 112, 144])

    def test_css_cells(self):
        html = ('<div style="display:table;empty-cells:hide"><div style="display:table-row">'
                '<div style="display:table-cell">a</div><div style="display:table-cell"></div>'
                '<div style="display:table-cell">c</div></div></div>')
        self.assertEqual(bars(spots(html)), [48])

    def test_zoom_follows(self):
        got = spots(f'<table style="empty-cells:hide">{CELLS}</table>', width=640, zoom=200)
        self.assertEqual(bars(got), [32, 160, 288])

    def test_invalid_value_is_ignored(self):
        hidden = spots(f'<table style="empty-cells:hide">{CELLS}</table>')
        self.assertEqual(spots(f'<table style="empty-cells:hide;empty-cells:weird">{CELLS}</table>'), hidden)
        self.assertEqual(spots(f'<table style="empty-cells:weird">{CELLS}</table>'), spots(f"<table>{CELLS}</table>"))


class CaptionSideTests(unittest.TestCase):
    TABLE = "<table{style}><caption>CAP</caption><tr><td>a</td></tr></table>AFTER"

    def test_default_top(self):
        got = spots(self.TABLE.format(style=""))
        self.assertEqual((at(got, "CAP"), at(got, "a")), ((0, 0), (0, 20)))

    def test_bottom_html_caption(self):
        got = spots(self.TABLE.format(style=' style="caption-side:bottom"'))
        self.assertEqual((at(got, "a"), at(got, "CAP"), at(got, "AFTER")), ((0, 0), (0, 20), (0, 40)))

    def test_caption_own_declaration(self):
        got = spots("<table><caption style=\"caption-side:bottom\">CAP</caption><tr><td>a</td></tr></table>")
        self.assertEqual((at(got, "a"), at(got, "CAP")), ((0, 0), (0, 20)))

    def test_top_overrides_inherited_bottom(self):
        html = '<table style="caption-side:bottom"><caption style="caption-side:top">CAP</caption><tr><td>a</td></tr></table>'
        self.assertEqual(at(spots(html), "CAP"), (0, 0))

    def test_css_caption(self):
        html = ('<div style="display:table;caption-side:bottom"><div style="display:table-row"><div style="display:table-cell">'
                'abcdefgh</div></div><div style="display:table-caption">CAPTION</div></div>')
        got = spots(html)
        self.assertLess(at(got, "abcdefgh")[1], at(got, "CAPTION")[1])

    def test_multi_row_table_and_zoom(self):
        html = '<table style="caption-side:bottom"><caption>CAP</caption>' + ROWS + "</table>"
        got = spots(html, width=640, zoom=200)
        self.assertEqual(at(got, "a")[1], 0)
        self.assertGreater(at(got, "CAP")[1], at(got, "aa")[1])

    def test_vertical_fallback_keeps_caption_at_bottom(self):
        html = '<table style="caption-side:bottom"><caption>CAP</caption><tr><td>aa</td><td>bb</td><td>cc</td></tr></table>'
        got = spots(html, width=48)
        self.assertGreater(at(got, "CAP")[1], at(got, "cc")[1])

    def test_logical_and_invalid_values_are_ignored(self):
        for value in ("block-end", "inline-start", "left", "weird"):
            html = f'<table style="caption-side:{value}"><caption>CAP</caption><tr><td>a</td></tr></table>'
            self.assertEqual(at(spots(html), "CAP"), (0, 0), value)
        html = '<table style="caption-side:bottom;caption-side:weird"><caption>CAP</caption><tr><td>a</td></tr></table>'
        self.assertGreater(at(spots(html), "CAP")[1], at(spots(html), "a")[1])


class CollapseRowTests(unittest.TestCase):
    def test_row_collapse_removes_the_row(self):
        got = spots('<table><tr style="visibility:collapse"><td>H1</td><td>H2</td></tr><tr><td>x</td><td>y</td></tr></table>')
        self.assertEqual((at(got, "x"), at(got, "y")), ((0, 0), (32, 0)))
        self.assertNotIn("H1", texts(got))

    def test_row_hidden_keeps_place(self):
        got = spots('<table><tr style="visibility:hidden"><td>H1</td></tr><tr><td>x</td></tr></table>')
        self.assertEqual(at(got, "x"), (0, 20))

    def test_group_collapse_removes_all_rows(self):
        got = spots('<table><thead style="visibility:collapse"><tr><td>H</td></tr><tr><td>H2</td></tr></thead>'
                    '<tbody><tr><td>x</td></tr></tbody></table>')
        self.assertEqual(texts(got), ["x"])
        self.assertEqual(at(got, "x"), (0, 0))

    def test_visible_children_of_collapsed_row_are_not_shown(self):
        got = spots('<table><tr style="visibility:collapse"><td style="visibility:visible">V</td></tr><tr><td>x</td></tr></table>')
        self.assertEqual(texts(got), ["x"])

    def test_table_collapse_stays_hidden_equivalent(self):
        got = spots('<table style="visibility:collapse"><tr><td>a</td></tr><tr><td style="visibility:visible">b</td></tr></table>')
        self.assertEqual(texts(got), ["b"])
        self.assertEqual(at(got, "b"), (0, 20))

    def test_non_table_element_collapse_is_hidden(self):
        got = spots('<p style="visibility:collapse">gone</p><p>shown</p>')
        self.assertEqual(texts(got), ["shown"])

    def test_css_row_and_group_collapse(self):
        html = ('<div style="display:table"><div style="display:table-row-group;visibility:collapse"><div style="display:table-row">'
                '<div style="display:table-cell">ZZ</div></div></div>'
                '<div style="display:table-row;visibility:collapse"><div style="display:table-cell">YY</div></div>'
                '<div style="display:table-row"><div style="display:table-cell">a</div></div></div>')
        got = spots(html)
        self.assertEqual(texts(got), ["a"])
        self.assertEqual(at(got, "a"), (0, 0))

    def test_collapsed_row_text_is_not_searchable_or_linked(self):
        html = ('<table><tr style="visibility:collapse"><td><a href="https://example.com/x">LINK</a></td></tr>'
                '<tr><td><a href="https://example.com/y">keep</a></td></tr></table>')
        links = []
        got = layout(html.encode(), 320, 100, links=links)
        self.assertNotIn("LINK", document_text(got))
        self.assertEqual(list(find_matches(got, "LINK")), [])
        self.assertEqual(len(links), 1)

    def test_rowspan_is_kept_as_written(self):
        got = spots('<table><tr><td rowspan="2">A</td><td>1</td></tr><tr style="visibility:collapse"><td>2</td></tr><tr><td>3</td><td>4</td></tr></table>')
        self.assertEqual(at(got, "1")[1], 0)
        self.assertNotIn("2", texts(got))


class CollapseColumnTests(unittest.TestCase):
    def test_col_collapse_removes_the_column(self):
        got = spots(f'<table><col><col style="visibility:collapse"><col>{ROWS}</table>')
        self.assertEqual(texts(got), ["a", "c", "aa", "cc"])
        self.assertEqual((at(got, "a")[0], at(got, "c")[0]), (0, 48))

    def test_colgroup_collapse_removes_its_columns(self):
        got = spots(f'<table><colgroup style="visibility:collapse"><col><col></colgroup><col>{ROWS}</table>')
        self.assertEqual(texts(got), ["c", "cc"])
        self.assertEqual(at(got, "c"), (0, 0))

    def test_colgroup_without_children_uses_span(self):
        got = spots(f'<table><colgroup span="2" style="visibility:collapse"></colgroup><col>{ROWS}</table>')
        self.assertEqual(texts(got), ["c", "cc"])

    def test_hidden_col_keeps_place(self):
        got = spots(f'<table><col><col style="visibility:hidden"><col>{ROWS}</table>')
        self.assertEqual(texts(got), ["a", "b", "c", "aa", "bb", "cc"])

    def test_spanning_cell_keeps_remaining_columns(self):
        got = spots('<table><col><col style="visibility:collapse"><col><tr><td colspan="2">ab</td><td>c</td></tr>'
                    '<tr><td>1</td><td>2</td><td>3</td></tr></table>')
        self.assertEqual(texts(got), ["ab", "c", "1", "3"])
        self.assertEqual((at(got, "ab")[0], at(got, "c")[0]), (0, 48))

    def test_collapsed_column_widths_do_not_count(self):
        got = spots('<table><col width="160"><col width="160" style="visibility:collapse"><col>'
                    '<tr><td>a</td><td>b</td><td>c</td></tr></table>')
        self.assertEqual(at(got, "c")[0], 176)

    def test_inline_table_and_narrow_view(self):
        html = ('<table style="display:inline-table"><col><col style="visibility:collapse"><col>'
                "<tr><td>a</td><td>b</td><td>c</td></tr></table><span>AFTER</span>")
        got = spots(html)
        self.assertEqual(at(got, "c")[1], 0)
        self.assertEqual(at(got, "AFTER")[1], 0)

    def test_css_column_collapse(self):
        html = ('<div style="display:table"><div style="display:table-column"></div>'
                '<div style="display:table-column;visibility:collapse"></div>'
                '<div style="display:table-row"><div style="display:table-cell">a</div>'
                '<div style="display:table-cell">b</div><div style="display:table-cell">c</div></div></div>')
        got = spots(html)
        self.assertEqual(texts(got), ["a", "c"])

    def test_zoom_follows(self):
        got = spots(f'<table><col><col style="visibility:collapse"><col>{ROW}</table>', width=640, zoom=200)
        self.assertEqual(texts(got), ["a", "c"])
        self.assertEqual(at(got, "c")[0], 64)


class SupportsTests(unittest.TestCase):
    def test_supported_forms_are_true(self):
        for decl in ("empty-cells:show", "empty-cells:hide", "caption-side:top", "caption-side:bottom",
                     "visibility:collapse"):
            self.assertTrue(supports_matches(f"({decl})"), decl)

    def test_unsupported_forms_are_false(self):
        for decl in ("empty-cells:weird", "empty-cells:inherit2", "caption-side:inline-start", "caption-side:block-end",
                     "caption-side:left"):
            self.assertFalse(supports_matches(f"({decl})"), decl)

    def test_supports_block_applies_or_not(self):
        css = ("@supports (caption-side:bottom){table{caption-side:bottom}} "
               "@supports (caption-side:inline-start){table{caption-side:top}}")
        got = spots(f"<style>{css}</style><table><caption>CAP</caption><tr><td>a</td></tr></table>")
        self.assertGreater(at(got, "CAP")[1], at(got, "a")[1])

    def test_container_style_queries(self):
        css = ("div{container-type:inline-size;empty-cells:hide;caption-side:bottom} "
               "@container style(empty-cells:hide){table{border-spacing:32px}} "
               "@container style(caption-side:bottom){caption{font-weight:bold}} "
               "@container style(empty-cells:show){table{border-spacing:0}}")
        got = spots(f'<style>{css}</style><div><table><tr><td>a</td><td>b</td></tr></table></div>')
        self.assertEqual(at(got, "b")[0], 48)

    def test_container_visibility_query_distinguishes_collapse(self):
        css = ("div{container-type:inline-size} "
               "@container style(visibility:collapse){b{color:red;font-weight:bold}} ")
        html = f'<style>{css}</style><div style="visibility:collapse"><b style="visibility:visible">x</b></div>'
        hidden = f'<style>{css}</style><div style="visibility:hidden"><b style="visibility:visible">x</b></div>'
        self.assertNotEqual(layout(html.encode(), 320, 100), layout(hidden.encode(), 320, 100))

    def test_variables(self):
        css = "table{--s:bottom;caption-side:var(--s)}"
        got = spots(f"<style>{css}</style><table><caption>CAP</caption><tr><td>a</td></tr></table>")
        self.assertGreater(at(got, "CAP")[1], at(got, "a")[1])

    def test_invalid_declaration_does_not_break_following_rules(self):
        css = "table{empty-cells:weird;caption-side:bottom;border-spacing:32px}"
        got = spots(f"<style>{css}</style><table><caption>CAP</caption><tr><td>a</td><td>b</td></tr></table>")
        self.assertEqual(at(got, "b")[0], 48)
        self.assertGreater(at(got, "CAP")[1], at(got, "a")[1])


class ExistingBehaviourTests(unittest.TestCase):
    def test_plain_table_unchanged(self):
        got = spots(f"<table>{ROWS}</table>")
        self.assertEqual([x for t, x, _ in got if t in ("a", "b", "c")], [0, 48, 96])

    def test_hidden_cells_still_keep_place(self):
        got = spots('<table><tr><td style="visibility:hidden">h</td><td>b</td></tr></table>')
        self.assertEqual(at(got, "b")[0], 32)

    def test_search_and_text_of_visible_rows(self):
        got = layout(f'<table><tr style="visibility:collapse"><td>GONE</td></tr>{ROW}</table>'.encode(), 320, 100)
        self.assertNotIn("GONE", document_text(got))
        self.assertIn("a", document_text(got))


if __name__ == "__main__":
    unittest.main()
