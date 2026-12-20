"""段6bw　表残り補完5（CSS表の fixed 配分・列幅の余り・表の height・rowspan の按分・height 属性・段6bv 軽微所見）。"""

import unittest

from kagami import layout, supports_matches
from viewer import document_text


def spots(html, width=320, zoom=100):
    return [(r["text"], r["x"], r["y"] + r.get("dy", 0)) for r in layout(html.encode(), width, zoom) if r["text"]]


def at(got, text):
    return next((x, y) for t, x, y in got if t == text)


def bars(got):
    return sorted((x, y) for t, x, y in got if t == "│")


CSS_ROW = ('<div style="display:table-row"><div style="display:table-cell">a</div>'
           '<div style="display:table-cell">b</div></div>')


class ValignBoundaryTests(unittest.TestCase):
    CELL = '<table><tr><td style="height:100px;vertical-align:%s">%s</td><td>b</td></tr></table>'

    def test_text_aligns_by_its_own_height(self):
        self.assertEqual(at(spots(self.CELL % ("bottom", "a")), "a"), (0, 80))
        self.assertEqual(at(spots(self.CELL % ("middle", "a")), "a"), (0, 40))
        self.assertEqual(at(spots(self.CELL % ("top", "a")), "a"), (0, 0))

    def test_image_alt_and_nested_table_align_by_their_text(self):
        # 画像（代替文字）・入れ子の表・inline-block は、中の文字の下端で揃える（枠・余白は数えない）。
        self.assertEqual(at(spots(self.CELL % ("bottom", '<img alt="IMG">')), "IMG"), (0, 80))
        self.assertEqual(at(spots(self.CELL % ("bottom", "<table><tr><td>n</td></tr></table>")), "n"), (0, 80))
        inline = '<span style="display:inline-block">i</span>'
        self.assertEqual(at(spots(self.CELL % ("bottom", inline)), "i"), (0, 80))

    def test_empty_cell_with_height_keeps_the_row_height_and_does_not_fail(self):
        got = spots('<table><tr><td style="height:60px;vertical-align:bottom"></td><td>b</td></tr>'
                    "<tr><td>c</td></tr></table>")
        self.assertEqual(at(got, "c")[1], 60)

    def test_content_over_the_height_grows_the_row_without_shifting(self):
        html = ('<table><tr><td style="height:10px;vertical-align:bottom">a<br>b<br>c</td><td>x</td></tr>'
                "<tr><td>d</td></tr></table>")
        got = spots(html)
        self.assertEqual([at(got, t)[1] for t in "abc"], [0, 20, 40])
        self.assertEqual(at(got, "d")[1], 60)

    def test_percent_height_is_ignored(self):
        got = spots('<table><tr><td style="height:50%;vertical-align:bottom">a</td></tr><tr><td>c</td></tr></table>')
        self.assertEqual((at(got, "a")[1], at(got, "c")[1]), (0, 20))


class AnonymousCellTests(unittest.TestCase):
    def test_ancestor_frames_do_not_leak_into_anonymous_cells(self):
        plain = spots('<div style="display:table"><div style="display:table-row"><div>a</div>'
                      '<div style="display:table-cell">b</div></div></div>')
        wrapped = spots('<div style="height:200px;padding-left:0"><div style="display:table">'
                        '<div style="display:table-row"><div>a</div>'
                        '<div style="display:table-cell">b</div></div></div></div>')
        self.assertEqual(plain, wrapped)

    def test_anonymous_cell_height_follows_its_own_frame_only(self):
        html = ('<div style="height:200px"><div style="display:table"><div style="display:table-row">'
                '<div style="display:table-cell;vertical-align:bottom">a</div>'
                '<div style="height:60px">b</div></div></div></div>')
        got = spots(html)
        # 行の高さは匿名セル自身の height（60px）で決まり、祖先の 200px は数えない。a は中身の高さで下に揃う。
        self.assertEqual((at(got, "a")[1], at(got, "b")[1]), (40, 0))


class CssTableWidthTests(unittest.TestCase):
    def css(self, extra):
        return f'<div style="display:table;table-layout:fixed;{extra}">{CSS_ROW}</div>'

    def test_own_width_is_shared_like_html(self):
        css = at(spots(self.css("width:160px")), "b")[0]
        html = at(spots('<table style="table-layout:fixed;width:160px"><tr><td>a</td><td>b</td></tr></table>'), "b")[0]
        self.assertEqual((css, html), (96, 96))

    def test_calc_width_and_zoom(self):
        self.assertEqual(at(spots(self.css("width:calc(100px + 60px)")), "b")[0], 96)
        self.assertEqual(at(spots(self.css("width:160px"), width=640, zoom=200), "b")[0], 192)

    def test_auto_unspecified_and_table_layout_auto_are_unchanged(self):
        self.assertEqual(at(spots(self.css("width:auto")), "b")[0], 32)
        self.assertEqual(at(spots(self.css("")), "b")[0], 32)
        auto = '<div style="display:table;width:160px">%s</div>' % CSS_ROW
        self.assertEqual(at(spots(auto), "b")[0], 32)

    def test_percent_width_is_shared_over_the_container(self):
        self.assertEqual(at(spots(self.css("width:50%"), width=320), "b")[0], 96)


class RemainderTests(unittest.TestCase):
    COLS = '<col style="width:%s"><col style="width:%s">'

    def table(self, extra, cols):
        return (f'<table style="table-layout:fixed;{extra}">{cols}<tr><td>a</td><td>b</td></tr></table>')

    def test_remainder_is_shared_in_proportion_to_the_widths(self):
        cols = self.COLS % ("32px", "96px")
        narrow = at(spots(self.table("", cols)), "b")[0]
        wide = at(spots(self.table("width:256px", cols)), "b")[0]
        # 幅が指定の合計より広い表では、余りを各列の幅に比例して配る（指定のない表は従来どおり）。
        self.assertEqual(narrow, 48)
        self.assertEqual(wide, 80)

    def test_no_remainder_without_own_width_or_when_widths_exceed(self):
        cols = self.COLS % ("32px", "32px")
        self.assertEqual(at(spots(self.table("", cols)), "b")[0], 48)
        over = at(spots(self.table("width:48px", self.COLS % ("64px", "64px"))), "b")[0]
        self.assertLessEqual(over, 48)

    def test_max_and_min_width_of_the_table_follow_the_box(self):
        base = '<table style="table-layout:fixed;%s"><tr><td>a</td><td>b</td></tr></table>'
        self.assertEqual(at(spots(base % "width:300px;max-width:160px"), "b")[0], 96)
        self.assertEqual(at(spots(base % "width:100px;min-width:160px"), "b")[0], 96)


class TableHeightTests(unittest.TestCase):
    def test_extra_height_is_shared_between_rows(self):
        got = spots('<table style="height:100px"><tr><td>a</td></tr><tr><td>b</td></tr></table><p>x</p>')
        self.assertEqual((at(got, "a")[1], at(got, "b")[1], at(got, "x")[1]), (0, 50, 100))

    def test_three_rows_remainder_goes_to_the_last(self):
        got = spots('<table style="height:100px"><tr><td>a</td></tr><tr><td>b</td></tr><tr><td>c</td></tr></table>')
        self.assertEqual([at(got, t)[1] for t in "abc"], [0, 33, 66])

    def test_smaller_percent_and_auto_height_are_unchanged(self):
        base = '<table style="height:%s"><tr><td>a</td></tr><tr><td>b</td></tr></table><p>x</p>'
        for value in ("20px", "50%", "auto"):
            got = spots(base % value)
            self.assertEqual(at(got, "b")[1], 20, value)

    def test_css_table_height_and_zoom(self):
        row = '<div style="display:table-row"><div style="display:table-cell">%s</div></div>'
        html = '<div style="display:table;height:100px">' + row % "a" + row % "b" + "</div>"
        self.assertEqual(at(spots(html), "b")[1], 50)
        self.assertEqual(at(spots(html, width=640, zoom=200), "b")[1], 100)


class RowspanTests(unittest.TestCase):
    TABLE = ('<table><tr><td rowspan="2">a<br>a2<br>a3<br>a4</td><td>b</td></tr>'
             "<tr><td>c</td></tr><tr><td>d</td></tr></table>")

    def test_spanning_cell_is_spread_over_the_rows_it_spans(self):
        got = spots(self.TABLE)
        self.assertEqual((at(got, "b")[1], at(got, "c")[1], at(got, "d")[1]), (0, 20, 80))

    def test_short_spanning_cell_does_not_stretch_rows(self):
        got = spots('<table><tr><td rowspan="2">a</td><td>b</td></tr><tr><td>c</td></tr><tr><td>d</td></tr></table>')
        self.assertEqual((at(got, "c")[1], at(got, "d")[1]), (20, 40))

    def test_rowspan_stops_at_the_group_end(self):
        html = ("<table><thead><tr><td rowspan=\"3\">h<br>h2<br>h3</td><td>x</td></tr></thead>"
                "<tbody><tr><td>b</td></tr></tbody></table>")
        got = spots(html)
        self.assertEqual(at(got, "b")[1], 60)

    def test_every_cell_text_stays_in_the_document_text(self):
        text = document_text(layout(self.TABLE.encode(), 320, 100))
        for word in ("a2", "a3", "a4", "b", "c", "d"):
            self.assertIn(word, text)


class HeightAttributeTests(unittest.TestCase):
    def test_td_and_th_height_attribute(self):
        for tag in ("td", "th"):
            got = spots(f'<table><tr><{tag} height="60">a</{tag}><td>b</td></tr><tr><td>c</td></tr></table>')
            self.assertEqual(at(got, "c")[1], 60, tag)

    def test_tr_height_attribute(self):
        got = spots('<table><tr height="60"><td>a</td><td>b</td></tr><tr><td>c</td></tr></table>')
        self.assertEqual(at(got, "c")[1], 60)

    def test_percent_and_invalid_values_are_ignored(self):
        for value in ("50%", "tall", "-5", ""):
            got = spots(f'<table><tr><td height="{value}">a</td></tr><tr><td>c</td></tr></table>')
            self.assertEqual(at(got, "c")[1], 20, value)

    def test_css_height_wins_over_the_attribute(self):
        got = spots('<table><tr><td height="100" style="height:40px">a</td></tr><tr><td>c</td></tr></table>')
        self.assertEqual(at(got, "c")[1], 40)

    def test_content_over_the_attribute_grows_the_row(self):
        got = spots('<table><tr><td height="10">a<br>b<br>c</td></tr><tr><td>d</td></tr></table>')
        self.assertEqual(at(got, "d")[1], 60)

    def test_vertical_align_and_zoom(self):
        html = '<table><tr><td height="60" valign="x" style="vertical-align:bottom">a</td><td>b</td></tr></table>'
        self.assertEqual(at(spots(html), "a")[1], 40)
        self.assertEqual(at(spots(html, width=640, zoom=200), "a")[1], 80)


class InlineTableWrapTests(unittest.TestCase):
    CELL = '<div style="display:inline-table"><div style="display:table-row"><div style="display:table-cell">%s</div></div></div>'

    def test_text_after_a_full_width_inline_table_starts_on_the_next_line(self):
        got = spots(self.CELL % ("a" * 20) + "after words here")
        self.assertEqual(at(got, "after words here"), (0, 20))

    def test_following_text_wraps_by_character_like_plain_text(self):
        # 単語境界の折り返しは行わない（README の方針）。表の後ろでも通常の文字と同じ送りで折り返す。
        plain = spots("a" * 10 + "after words here")
        table = spots(self.CELL % ("a" * 10) + "after words here")
        self.assertEqual("".join(t for t, _, _ in plain), "".join(t for t, _, _ in table))
        self.assertEqual(sorted({y for _, _, y in plain}), sorted({y for _, _, y in table}))

    def test_too_long_cell_wraps_inside_and_text_follows(self):
        got = spots(self.CELL % ("a" * 79) + "tail")
        self.assertEqual(at(got, "tail"), (0, 80))


class SupportsTests(unittest.TestCase):
    def test_supported_forms_are_true(self):
        for decl in ("height:40px", "width:calc(100px + 60px)", "table-layout:fixed", "min-width:10px"):
            self.assertTrue(supports_matches(f"({decl})"), decl)

    def test_unsupported_forms_are_false(self):
        for decl in ("height:weird", "table-layout:weird", "width:weird"):
            self.assertFalse(supports_matches(f"({decl})"), decl)

    def test_invalid_declarations_are_ignored_and_following_rules_apply(self):
        css = "table{width:weird;table-layout:fixed;width:160px;height:weird}"
        got = spots(f"<style>{css}</style><table><tr><td>a</td><td>b</td></tr></table>")
        self.assertEqual(at(got, "b")[0], 96)

    def test_container_style_query_for_css_table_layout(self):
        css = ("div.o{container-type:inline-size;table-layout:fixed} "
               "@container style(table-layout:fixed){.t{display:table;table-layout:fixed;width:160px}}")
        html = f'<style>{css}</style><div class="o"><div class="t">{CSS_ROW}</div></div>'
        self.assertEqual(at(spots(html), "b")[0], 96)


class ExistingBehaviourTests(unittest.TestCase):
    def test_plain_tables_are_unchanged(self):
        got = spots("<table><tr><td>a</td><td>b</td></tr><tr><td>c</td><td>d</td></tr></table>")
        self.assertEqual([(t, x, y) for t, x, y in got if t != "│"],
                         [("a", 0, 0), ("b", 32, 0), ("c", 0, 20), ("d", 32, 20)])

    def test_separators_follow_taller_rows(self):
        got = spots('<table><tr height="60"><td>a</td><td>b</td></tr></table>')
        self.assertEqual(bars(got), [(16, 0), (16, 20), (16, 40)])


if __name__ == "__main__":
    unittest.main()
