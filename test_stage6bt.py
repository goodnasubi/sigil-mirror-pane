"""段6bt　表残り補完2（<col>・<colgroup>・display:table-column / table-column-group・table-layout・border-collapse / border-spacing）。"""

import unittest

import kagami
from kagami import layout, supports_matches
from viewer import document_text, find_matches


def spots(html, width=320, zoom=100):
    return [(r["text"], r["x"], r["y"] + r.get("dy", 0)) for r in layout(html.encode(), width, zoom) if r["text"]]


def at(got, text):
    return next((x, y) for t, x, y in got if t == text)


ROWS = "<tr><td>a</td><td>b</td><td>c</td></tr><tr><td>aa</td><td>bb</td><td>cc</td></tr>"
PLAIN = spots(f"<table>{ROWS}</table>")


def xs(got):
    return [at(got, t)[0] for t in ("a", "b", "c")]


class ColTests(unittest.TestCase):
    def test_default_table_unchanged(self):
        self.assertEqual(xs(PLAIN), [0, 48, 96])

    def test_col_width_attribute_px(self):
        got = spots(f'<table><col width="100"><col><col>{ROWS}</table>')
        self.assertEqual(xs(got), [0, 112, 160])

    def test_col_width_css_px_and_percent(self):
        got = spots(f'<table><col style="width:100px"><col><col style="width:30%">{ROWS}</table>')
        self.assertEqual(xs(got), [0, 112, 160])
        got = spots(f'<table><col width="50%"><col><col>{ROWS}</table>')
        self.assertEqual(xs(got), [0, 160, 208])

    def test_col_css_beats_attribute(self):
        got = spots(f'<table><col width="100" style="width:50px"><col><col>{ROWS}</table>')
        self.assertEqual(xs(got)[1], 64)

    def test_col_span(self):
        got = spots(f'<table><col span="2" width="80"><col>{ROWS}</table>')
        self.assertEqual(xs(got), [0, 96, 192])

    def test_col_narrower_than_content_keeps_content(self):
        got = spots("<table><col width=\"8\"><tr><td>long</td><td>x</td></tr></table>")
        self.assertEqual(at(got, "x")[0], 80)

    def test_colgroup_span_and_width(self):
        got = spots(f'<table><colgroup span="2" width="80"></colgroup>{ROWS}</table>')
        self.assertEqual(xs(got), [0, 96, 192])

    def test_colgroup_with_cols_ignores_group_span(self):
        got = spots(f'<table><colgroup span="3" width="80"><col width="48"></colgroup>{ROWS}</table>')
        self.assertEqual(xs(got)[1], 64)

    def test_hidden_col_is_ignored(self):
        got = spots(f'<table><col style="display:none;width:200px"><col width="100">{ROWS}</table>')
        self.assertEqual(xs(got)[1], 112)

    def test_invalid_col_width_is_ignored(self):
        for bad in ("-5", "abc", "12px5", ""):
            got = spots(f'<table><col width="{bad}">{ROWS}</table>')
            self.assertEqual(got, PLAIN, bad)
        got = spots(f'<table><col style="width:abc"><col style="width:-3px">{ROWS}</table>')
        self.assertEqual(got, PLAIN)

    def test_extra_cols_beyond_columns_are_harmless(self):
        got = spots(f'<table><col width="80"><col><col><col width="300">{ROWS}</table>')
        self.assertEqual(xs(got)[:2], [0, 96])

    def test_col_limit(self):
        cols = "".join('<col width="16">' for _ in range(kagami.MAX_COLS + 20))
        got = spots(f"<table>{cols}<tr><td>a</td></tr></table>")
        self.assertEqual(at(got, "a"), (0, 0))
        self.assertEqual(kagami.MAX_COLS, 64)

    def test_zoom_200(self):
        got = spots(f'<table><col width="100"><col><col>{ROWS}</table>', width=640, zoom=200)
        self.assertEqual(xs(got), [0, 224, 320])


class FixedLayoutTests(unittest.TestCase):
    def test_fixed_equal_shares_for_unspecified_columns(self):
        got = spots(f'<table style="table-layout:fixed"><col style="width:96px"><col><col>{ROWS}</table>')
        self.assertEqual(xs(got), [0, 112, 224])

    def test_fixed_uses_first_row_cell_width(self):
        got = spots('<table style="table-layout:fixed"><tr><td style="width:64px">a</td><td>b</td><td>c</td></tr></table>')
        self.assertEqual(xs(got), [0, 80, 208])
        got = spots('<table style="table-layout:fixed"><tr><td width="64">a</td><td>b</td><td>c</td></tr></table>')
        self.assertEqual(xs(got), [0, 80, 208])

    def test_fixed_without_widths_is_auto(self):
        got = spots(f'<table style="table-layout:fixed">{ROWS}</table>')
        self.assertEqual(got, PLAIN)

    def test_auto_uses_cell_width(self):
        # 段6dr: 自動配置でもセルの指定幅が列幅を決める（旧 test_auto_ignores_cell_width の期待値を差し替え）。
        got = spots('<table style="table-layout:auto"><tr><td style="width:64px">a</td><td>b</td><td>c</td></tr></table>')
        self.assertEqual(xs(got), [0, 80, 112])

    def test_fixed_ignores_content_width(self):
        html = '<table style="table-layout:fixed"><col style="width:48px"><col style="width:48px"><tr><td>wide text</td><td>x</td></tr></table>'
        got = spots(html)
        self.assertEqual(at(got, "x")[0], 64)

    def test_fixed_columns_scale_down_when_too_wide(self):
        got = spots('<table style="table-layout:fixed"><col style="width:400px"><col style="width:400px"><tr><td>a</td><td>b</td></tr></table>', width=160)
        self.assertLess(at(got, "b")[0], 160)

    def test_invalid_table_layout_is_ignored(self):
        got = spots(f'<table style="table-layout:weird"><col width="100">{ROWS}</table>')
        self.assertEqual(xs(got), [0, 112, 160])

    def test_wrapping_in_fixed_column(self):
        got = spots('<table style="table-layout:fixed"><col style="width:48px"><col style="width:96px"><tr><td>abcdef</td><td>x</td></tr></table>')
        self.assertEqual(at(got, "x")[0], 64)


class SpacingTests(unittest.TestCase):
    def test_single_value_sets_both(self):
        got = spots(f'<table style="border-spacing:32px">{ROWS}</table>')
        self.assertEqual(xs(got), [0, 64, 128])
        self.assertEqual(at(got, "aa")[1], 60)

    def test_two_values_horizontal_then_vertical(self):
        got = spots(f'<table style="border-spacing:16px 40px">{ROWS}</table>')
        self.assertEqual(xs(got), [0, 48, 96])
        self.assertEqual(at(got, "aa")[1], 60)

    def test_small_spacing_changes_nothing(self):
        self.assertEqual(spots(f'<table style="border-spacing:2px">{ROWS}</table>'), PLAIN)
        self.assertEqual(spots(f'<table style="border-spacing:0">{ROWS}</table>'), PLAIN)

    def test_collapse_ignores_spacing(self):
        got = spots(f'<table style="border-collapse:collapse;border-spacing:32px">{ROWS}</table>')
        self.assertEqual(got, PLAIN)
        got = spots(f'<table style="border-collapse:separate;border-spacing:32px">{ROWS}</table>')
        self.assertEqual(xs(got), [0, 64, 128])

    def test_inherited_from_ancestor(self):
        got = spots(f'<div style="border-spacing:32px"><table>{ROWS}</table></div>')
        self.assertEqual(xs(got), [0, 64, 128])
        got = spots(f'<div style="border-collapse:collapse;border-spacing:32px"><table>{ROWS}</table></div>')
        self.assertEqual(got, PLAIN)
        got = spots(f'<div style="border-collapse:collapse"><table style="border-collapse:separate;border-spacing:32px">{ROWS}</table></div>')
        self.assertEqual(xs(got), [0, 64, 128])

    def test_em_units(self):
        got = spots(f'<table style="border-spacing:2em">{ROWS}</table>')
        self.assertEqual(xs(got), [0, 64, 128])

    def test_invalid_values_are_ignored(self):
        for bad in ("-4px", "10%", "1px 2px 3px", "auto", "5", "4px junk", "1cm"):
            self.assertEqual(spots(f'<table style="border-spacing:{bad}">{ROWS}</table>'), PLAIN, bad)
        self.assertEqual(spots(f'<table style="border-collapse:weird">{ROWS}</table>'), PLAIN)

    def test_invalid_value_keeps_earlier_valid_one(self):
        got = spots(f'<table style="border-spacing:32px;border-spacing:-1px">{ROWS}</table>')
        self.assertEqual(xs(got), [0, 64, 128])

    def test_spanning_cell_with_spacing(self):
        got = spots('<table style="border-spacing:32px"><tr><td colspan="2">wide cell here</td></tr><tr><td>a</td><td>b</td></tr></table>')
        self.assertGreater(at(got, "b")[0], at(got, "a")[0])

    def test_zoom_200(self):
        got = spots(f'<table style="border-spacing:32px">{ROWS}</table>', width=640, zoom=200)
        self.assertEqual(xs(got), [0, 128, 256])


class CssColumnTests(unittest.TestCase):
    BODY = ('<div style="display:table">{cols}<div style="display:table-row">'
            '<div style="display:table-cell">a</div><div style="display:table-cell">b</div></div></div>')

    def test_table_column_sets_width(self):
        got = spots(self.BODY.format(cols='<div style="display:table-column;width:80px"></div>'))
        self.assertEqual(at(got, "b")[0], 96)

    def test_table_column_content_is_not_shown(self):
        got = spots(self.BODY.format(cols='<div style="display:table-column;width:80px">hidden text</div>'))
        self.assertNotIn("hidden text", [t for t, _, _ in got])
        self.assertEqual(at(got, "b")[0], 96)

    def test_table_column_group_with_columns(self):
        cols = ('<div style="display:table-column-group"><div style="display:table-column;width:48px"></div>'
                '<div style="display:table-column;width:80px"></div></div>')
        got = spots(self.BODY.format(cols=cols))
        self.assertEqual(at(got, "b")[0], 64)

    def test_table_column_group_alone_counts_as_one_column(self):
        got = spots(self.BODY.format(cols='<div style="display:table-column-group;width:80px"></div>'))
        self.assertEqual(at(got, "b")[0], 96)

    def test_span_element_works_too(self):
        got = spots(self.BODY.format(cols='<span style="display:table-column;width:80px"></span>'))
        self.assertEqual(at(got, "b")[0], 96)

    def test_table_layout_and_spacing_on_css_table(self):
        html = ('<div style="display:table;table-layout:fixed;border-spacing:32px">'
                '<div style="display:table-column;width:48px"></div>'
                '<div style="display:table-row"><div style="display:table-cell">a</div>'
                '<div style="display:table-cell">b</div></div></div>')
        got = spots(html)
        self.assertEqual(at(got, "b")[0], 80)

    def test_column_display_outside_a_table_is_ignored(self):
        # 列の内容は（表の外でも）表示せず、前後の本文は変えない。
        got = spots('<p>x</p><div style="display:table-column;width:80px">y</div><p>z</p>')
        self.assertEqual([t for t, _, _ in got], ["x", "z"])

    def test_without_column_nothing_changes(self):
        got = spots(self.BODY.format(cols=""))
        self.assertEqual(at(got, "b")[0], 32)


class SupportsTests(unittest.TestCase):
    def test_supported_forms_are_true(self):
        for decl in ("table-layout:fixed", "table-layout:auto", "border-collapse:collapse", "border-collapse:separate",
                     "border-spacing:4px", "border-spacing:4px 8px", "border-spacing:0",
                     "display:table-column", "display:table-column-group"):
            self.assertTrue(supports_matches(f"({decl})"), decl)

    def test_unsupported_forms_are_false(self):
        for decl in ("table-layout:weird", "border-collapse:inherit2", "border-spacing:-1px", "border-spacing:10%",
                     "border-spacing:1px 2px 3px", "display:table-column-weird", "empty-cells:weird", "caption-side:inline-start"):
            self.assertFalse(supports_matches(f"({decl})"), decl)

    def test_supports_blocks_apply_or_not(self):
        css = "@supports (table-layout:fixed){table{border-spacing:32px}} @supports (table-layout:weird){table{border-spacing:0}}"
        got = spots(f"<style>{css}</style><table>{ROWS}</table>")
        self.assertEqual(xs(got), [0, 64, 128])

    def test_container_style_query(self):
        css = ("div{container-type:inline-size;--on:1} "
               "@container style(--on:1){table{border-spacing:32px}}")
        got = spots(f"<style>{css}</style><div><table>{ROWS}</table></div>")
        self.assertEqual(xs(got), [0, 64, 128])

    def test_variables(self):
        css = "table{--s:32px;border-spacing:var(--s)}"
        got = spots(f"<style>{css}</style><table>{ROWS}</table>")
        self.assertEqual(xs(got), [0, 64, 128])
        css = "table{--l:fixed;table-layout:var(--l)} col{width:96px}"
        got = spots(f"<style>{css}</style><table><col><col><col>{ROWS}</table>")
        self.assertEqual(xs(got), [0, 112, 224])

    def test_layer_and_important(self):
        css = ("@layer a{table{border-spacing:32px !important}} table{border-spacing:0 !important}")
        got = spots(f"<style>{css}</style><table>{ROWS}</table>")
        self.assertEqual(xs(got), [0, 64, 128])


class ReviewFixTests(unittest.TestCase):
    def test_large_spacing_keeps_columns_on_screen(self):
        for spacing in ("200px", "5000px", "4096px 4096px"):
            got = spots(f'<table style="border-spacing:{spacing}"><tr><td>hello world</td><td>foo bar</td><td>baz</td></tr></table>')
            self.assertTrue(got)
            self.assertTrue(all(0 <= x < 320 for _, x, _ in got), spacing)
            self.assertTrue(all(y >= 0 for _, _, y in got), spacing)
        got = spots('<table style="border-spacing:5000px"><tr><td>a</td><td>b</td></tr></table>')
        self.assertLess(at(got, "b")[0], 320)

    def test_empty_table_with_spacing_does_not_rewind(self):
        got = spots('<p>before</p><table style="border-spacing:32px"><caption>cap</caption></table><p>after</p>')
        self.assertEqual([at(got, t)[1] for t in ("before", "cap", "after")], [0, 20, 40])
        got = spots('<div style="border-spacing:32px"><p>x</p><div style="display:table-column;width:80px">y</div><p>z</p></div>')
        self.assertEqual([at(got, t)[1] for t in ("x", "z")], [0, 20])

    def test_table_column_group_content_is_hidden(self):
        html = ('<div style="display:table"><div style="display:table-column-group">hidden_cg</div>'
                '<div style="display:table-row"><div style="display:table-cell">a</div></div></div>')
        self.assertEqual([t for t, _, _ in spots(html)], ["a"])
        got = spots('<p>x</p><div style="display:table-column-group">hidden_out</div><p>z</p>')
        self.assertEqual([t for t, _, _ in got], ["x", "z"])
        html = ('<div style="display:table"><div style="display:table-column-group">'
                '<div style="display:table-column;width:80px"></div><div>leak</div></div>'
                '<div style="display:table-row"><div style="display:table-cell">a</div>'
                '<div style="display:table-cell">b</div></div></div>')
        got = spots(html)
        self.assertNotIn("leak", [t for t, _, _ in got])
        self.assertEqual(at(got, "b")[0], 96)
        css = '.cg::before{content:"GEN"} .cg::after{content:"END"}'
        got = spots(f'<style>{css}</style><div style="display:table"><div class="cg" style="display:table-column-group"></div>'
                    '<div style="display:table-row"><div style="display:table-cell">a</div></div></div>')
        self.assertEqual([t for t, _, _ in got], ["a"])

    def test_container_style_query_defaults_and_inheritance(self):
        def colored(css, body):
            rows = layout(f"<style>{css}</style>{body}".encode(), 320, 100)
            return [r["color"] for r in rows if r["text"]][0]

        base = ".c{container-type:inline-size}"
        for query in ("table-layout:auto", "border-collapse:separate", "border-spacing:0"):
            css = f"{base} @container style({query}){{p{{color:#ff0000}}}}"
            self.assertEqual(colored(css, "<div class='c'><p>t</p></div>"), "#ff0000", query)
        for query in ("table-layout:fixed", "border-collapse:collapse", "border-spacing:8px"):
            css = f"{base} @container style({query}){{p{{color:#ff0000}}}}"
            self.assertEqual(colored(css, "<div class='c'><p>t</p></div>"), "#000000", query)
        parent = "<div style='border-collapse:collapse;border-spacing:32px'><div class='c'><p>t</p></div></div>"
        for query in ("border-collapse:collapse", "border-spacing:32px", "border-spacing:32px 32px"):
            css = f"{base} @container style({query}){{p{{color:#ff0000}}}}"
            self.assertEqual(colored(css, parent), "#ff0000", query)
        css = f"{base} @container style(table-layout:fixed){{p{{color:#ff0000}}}}"
        self.assertEqual(colored(css, "<div class='c' style='table-layout:fixed'><p>t</p></div>"), "#ff0000")

    def test_css_table_cell_width_in_fixed_layout(self):
        html = ('<div style="display:table;table-layout:fixed"><div style="display:table-row">'
                '<div style="display:table-cell;width:64px">a</div><div style="display:table-cell">b</div>'
                '<div style="display:table-cell">c</div></div></div>')
        got = spots(html)
        self.assertEqual([at(got, t)[0] for t in "abc"], [0, 80, 112])
        got = spots(html.replace("table-layout:fixed", "table-layout:auto"))
        # 段6dr: 自動配置でもセルの指定幅が列幅を決めるため、固定配置と同じ位置になる。
        self.assertEqual([at(got, t)[0] for t in "abc"], [0, 80, 112])

    def test_hidden_colgroup_children_are_ignored(self):
        got = spots('<table><colgroup style="display:none"><col width="100"></colgroup><tr><td>a</td><td>b</td></tr></table>')
        self.assertEqual(at(got, "b")[0], 32)
        got = spots('<table><colgroup hidden><col width="100"></colgroup><tr><td>a</td><td>b</td></tr></table>')
        self.assertEqual(at(got, "b")[0], 32)
        got = spots('<table><colgroup><col width="100"></colgroup><tr><td>a</td><td>b</td></tr></table>')
        self.assertEqual(at(got, "b")[0], 112)


class SecondReviewFixTests(unittest.TestCase):
    def test_html_colgroup_with_table_column_group_display_keeps_table(self):
        html = ('<table><colgroup style="display:table-column-group"><col width="100"></colgroup>'
                '<tr><td>a</td><td>b</td></tr></table>')
        got = spots(html)
        self.assertEqual((at(got, "a"), at(got, "b")), ((0, 0), (112, 0)))
        got = spots('<table><colgroup style="display:table-column-group;width:100px"></colgroup>'
                    '<tr><td>a</td><td>b</td></tr></table>')
        self.assertEqual((at(got, "a"), at(got, "b")), ((0, 0), (112, 0)))

    def test_natural_width_uses_cell_column_position_and_visual_first_row(self):
        span = ('<table style="display:inline-table;table-layout:fixed"><tr><td colspan="2">a</td><td width="160">b</td></tr>'
                '<tr><td>1</td><td>2</td><td>1234567890</td></tr></table><span>AFTER</span>')
        cols = span.replace("<tr><td colspan", '<col><col><col width="160"><tr><td colspan', 1).replace(' width="160">b', ">b")
        self.assertEqual(spots(span, width=400), spots(cols, width=400))
        self.assertEqual(at(spots(span, width=400), "AFTER")[0], 224)
        foot = ('<table style="display:inline-table;table-layout:fixed"><tfoot><tr><td width="200">f1</td><td>f2</td></tr></tfoot>'
                '<tbody><tr><td width="64">b1</td><td>b2</td></tr></tbody></table><span>AFTER</span>')
        got = spots(foot)
        self.assertEqual(at(got, "b2")[0], 80)
        self.assertEqual(at(got, "AFTER")[0], 112)

    def test_col_hidden_attribute_is_ignored(self):
        got = spots('<table><colgroup><col hidden width="100"></colgroup><tr><td>a</td><td>b</td></tr></table>')
        self.assertEqual(at(got, "b")[0], 32)
        got = spots('<table><col hidden width="100"><col width="64"><tr><td>a</td><td>b</td></tr></table>')
        self.assertEqual(at(got, "a")[0], 0)
        self.assertEqual(at(got, "b")[0], 80)


class ThirdReviewFixTests(unittest.TestCase):
    def test_inline_table_with_colspan_row_keeps_column_widths(self):
        for html in ('<table style="display:inline-table;table-layout:fixed"><tr><td colspan="2">a</td>'
                     '<td width="160">b</td></tr></table><span>AFTER</span>',
                     '<table style="display:inline-table"><col><col><col width="160"><tr><td colspan="2">a</td>'
                     '<td>b</td></tr></table><span>AFTER</span>'):
            got = spots(html, width=400)
            self.assertEqual(at(got, "a"), (0, 0))
            self.assertEqual(at(got, "b")[1], 0)
            self.assertGreater(at(got, "AFTER")[0], at(got, "b")[0])

    def test_unclosed_colgroups_keep_source_order(self):
        closed = spots('<table><colgroup width="100"></colgroup><colgroup width="64"></colgroup>'
                       '<tr><td>a</td><td>b</td><td>c</td></tr></table>', width=400)
        omitted = spots('<table><colgroup width="100"><colgroup width="64">'
                        '<tr><td>a</td><td>b</td><td>c</td></tr></table>', width=400)
        self.assertEqual(closed, omitted)
        cols = spots('<table><colgroup width="100"><colgroup><col width="64"></colgroup>'
                     '<tr><td>a</td><td>b</td><td>c</td></tr></table>', width=400)
        self.assertEqual(cols, closed)


class FourthReviewFixTests(unittest.TestCase):
    def test_hidden_unclosed_colgroup_does_not_swallow_next(self):
        row = '<tr><td>a</td><td>b</td><td>c</td></tr></table>'
        for first in ('hidden width="100"', 'style="display:none" width="100"'):
            closed = spots('<table><colgroup %s></colgroup><colgroup width="64"></colgroup>%s' % (first, row), width=400)
            omitted = spots('<table><colgroup %s><colgroup width="64">%s' % (first, row), width=400)
            self.assertEqual(closed, omitted)
        closed = spots('<table><colgroup hidden width="100"></colgroup><colgroup><col width="64"></colgroup>' + row, width=400)
        omitted = spots('<table><colgroup hidden width="100"><colgroup><col width="64"></colgroup>' + row, width=400)
        self.assertEqual(closed, omitted)
        sheet = '<style>colgroup + colgroup { width: 100px; }</style>'
        self.assertEqual(spots(sheet + '<table><colgroup></colgroup><colgroup></colgroup>' + row, width=400),
                         spots(sheet + '<table><colgroup><colgroup>' + row, width=400))

    def test_inline_table_measure_counts_spanned_columns_and_gaps(self):
        for html in ('<table style="display:inline-table"><col width="160"><col width="160"><col>'
                     '<tr><td colspan="2">a</td><td>b</td></tr></table><span>AFTER</span>',
                     '<table style="display:inline-table;border-spacing:64px 0"><col width="80"><col width="80">'
                     '<col width="80"><tr><td colspan="2">a</td><td>b</td></tr></table><span>AFTER</span>'):
            block = spots(html.replace("inline-table", "table", 1).replace("<span>AFTER</span>", ""), width=600)
            got = spots(html, width=600)
            self.assertEqual(at(got, "b"), at(block, "b"))
            self.assertGreater(at(got, "AFTER")[0], at(got, "b")[0])

    def test_inline_table_measure_follows_grid_for_overlarge_colspan_and_rowspan(self):
        for html in ('<table style="display:inline-table"><col><col><col width="160"><tr><td colspan="5">a</td>'
                     '<td>b</td></tr></table><span>AFTER</span>',
                     '<table style="display:inline-table"><col><col width="160"><tr><td rowspan="2">a</td></tr>'
                     '<tr><td>c</td></tr></table><span>AFTER</span>'):
            block = spots(html.replace("inline-table", "table", 1).replace("<span>AFTER</span>", ""), width=600)
            got = spots(html, width=600)
            for text in ("a", "b", "c"):
                if text in dict((t, 0) for t, _, _ in block):
                    self.assertEqual(at(got, text), at(block, text))


class FifthReviewFixTests(unittest.TestCase):
    def test_inline_table_measure_keeps_one_char_per_column(self):
        for style, html in (("", '<tr><td colspan="2">a</td><td>b</td></tr>'),
                            ("", "<tr><td></td><td>b</td></tr>"),
                            (";border-spacing:64px 0", '<tr><td colspan="2">a</td><td>b</td></tr>')):
            table = '<table style="display:%s%s">' + html + "</table>"
            block = spots(table % ("table", style), width=600)
            got = spots((table % ("inline-table", style)) + "<span>AFTER</span>", width=600)
            self.assertEqual(at(got, "b"), at(block, "b"))
            self.assertGreater(at(got, "AFTER")[0], at(got, "b")[0])


class SixthReviewFixTests(unittest.TestCase):
    def test_fixed_first_row_overlarge_colspan_matches_clamped_grid(self):
        def page(span):
            return ('<table style="display:inline-table;table-layout:fixed"><tr><td colspan="%d">a</td>'
                    '<td width="160">b</td></tr><tr><td>1</td><td>2</td></tr></table><span>AFTER</span>' % span)
        self.assertEqual(spots(page(5), width=600), spots(page(2), width=600))

    def test_unclosed_colgroup_with_open_child_still_closes(self):
        closed = spots('<table style="visibility:hidden"><colgroup hidden width="100"><span></span></colgroup>'
                       '<colgroup width="64"></colgroup><tr style="visibility:visible"><td>a</td><td>b</td>'
                       '<td>c</td></tr></table>', width=600)
        omitted = spots('<table style="visibility:hidden"><colgroup hidden width="100"><span>'
                        '<colgroup width="64"><tr style="visibility:visible"><td>a</td><td>b</td>'
                        '<td>c</td></tr></table>', width=600)
        self.assertEqual(closed, omitted)


def nested8(inner):
    html = "<table><tr><td>" + inner + "</td><td>END8</td></tr></table>"
    for _ in range(7):
        html = "<table><tr><td>" + html + "</td></tr></table>"
    return html


class SeventhReviewFixTests(unittest.TestCase):
    def test_spanning_cell_does_not_inflate_columns_with_col_width(self):
        html = ('<table%s><col width="160"><col><tr><td colspan="2">1234567890</td></tr>'
                '<tr><td>a</td><td>b</td></tr></table>')
        block = spots(html % "", width=600)
        self.assertEqual(at(block, "b")[0], 176)
        shrink = spots((html % ' style="display:inline-table"') + "<span>AFTER</span>", width=600)
        self.assertEqual((at(shrink, "a"), at(shrink, "b")), (at(block, "a"), at(block, "b")))
        three = spots('<table><col width="160"><col><col><tr><td colspan="2">1234567890</td><td>c</td></tr>'
                      '<tr><td>a</td><td>b</td><td>d</td></tr></table>', width=600)
        self.assertEqual(at(three, "c")[0], 208)

    def test_columns_in_ignored_deep_table_do_not_leak(self):
        plain = spots(nested8("<table><tr><td>x</td></tr></table>"), width=600)
        self.assertEqual(at(plain, "END8")[0], 32)
        for inner in ('<table><col width="300"><tr><td>x</td></tr></table>',
                      '<table><colgroup width="300"></colgroup><tr><td>x</td></tr></table>'):
            self.assertEqual(spots(nested8(inner), width=600), plain)
        got = spots(nested8("<table><colgroup hidden><tr><td>VIS</td></tr></table>AFTER9"), width=600)
        self.assertTrue(any("VIS" in t for t, _, _ in got) and any("AFTER9" in t for t, _, _ in got))
        got = spots(nested8('<div style="display:table"><div style="display:table-column">LEAK_COL</div>'
                            '<div style="display:table-column-group">LEAK_CG</div></div>'), width=600)
        self.assertFalse(any("LEAK" in t for t, _, _ in got))

    def test_hidden_child_cols_still_override_colgroup_width(self):
        got = spots('<table><colgroup style="width:200px"><col hidden><col width="48"></colgroup>'
                    '<tr><td>a</td><td>b</td><td>c</td></tr></table>', width=600)
        self.assertEqual(at(got, "b")[0], 64)
        for col in ("<col hidden>", '<col style="display:none">'):
            got = spots('<table><colgroup style="width:200px">%s</colgroup><tr><td>a</td><td>b</td></tr></table>' % col,
                        width=600)
            self.assertEqual(at(got, "b")[0], 32)


class ExistingBehaviourTests(unittest.TestCase):
    def test_colspan_rowspan_caption_and_groups(self):
        html = ("<table><caption>cap</caption><tfoot><tr><td>f1</td><td>f2</td></tr></tfoot>"
                "<tbody><tr><td rowspan=\"2\">r</td><td>x</td></tr><tr><td>y</td></tr></tbody>"
                "<thead><tr><th colspan=\"2\">head</th></tr></thead></table>")
        self.assertEqual(spots(html), spots(html.replace("<table>", '<table style="border-spacing:0">')))
        got = spots(html)
        self.assertLess(at(got, "head")[1], at(got, "f1")[1])

    def test_vertical_align_in_cells_still_works(self):
        html = '<table><col width="64"><tr><td style="vertical-align:bottom">a</td><td>b<br>c<br>d</td></tr></table>'
        got = spots(html)
        self.assertGreater(at(got, "a")[1], at(got, "b")[1])

    def test_table_parts_display_still_works(self):
        html = ('<div style="display:table"><div style="display:table-row"><div style="display:table-cell">a</div>'
                '<div style="display:table-cell">b</div></div></div>')
        got = spots(html)
        self.assertGreater(at(got, "b")[0], at(got, "a")[0])

    def test_flex_and_inline_table_with_cols(self):
        html = ('<div style="display:flex"><div>L</div>'
                f'<table><col width="64"><tr><td>a</td><td>b</td></tr></table></div>')
        got = spots(html)
        self.assertGreater(at(got, "b")[0], at(got, "a")[0])
        html = f'<p>t <table style="display:inline-table"><col width="64"><tr><td>a</td><td>b</td></tr></table> u</p>'
        got = spots(html)
        self.assertGreater(at(got, "b")[0], at(got, "a")[0] + 48)

    def test_nested_tables_keep_their_own_columns(self):
        html = ('<table><col width="96"><tr><td><table><col width="48"><tr><td>i</td><td>j</td></tr></table></td>'
                '<td>o</td></tr></table>')
        got = spots(html)
        self.assertEqual(at(got, "j")[0] - at(got, "i")[0], 64)
        self.assertGreater(at(got, "o")[0], at(got, "j")[0])

    def test_hidden_tables_stay_out_of_search_and_links(self):
        html = ('<table style="display:none"><col width="100"><tr><td>secret</td></tr></table>'
                '<table hidden><tr><td>nope</td></tr></table>'
                '<table style="visibility:hidden"><tr><td>ghost</td></tr></table>'
                '<table><col width="64"><tr><td><a href="https://example.com/x">link</a></td><td>keep</td></tr></table>')
        links = []
        got = layout(html.encode(), 320, 100, links=links)
        text = document_text(got)
        self.assertIn("keep", text)
        for word in ("secret", "nope", "ghost"):
            self.assertNotIn(word, text)
            self.assertEqual(list(find_matches(got, word)), [])
        self.assertEqual(len(links), 1)

    def test_other_limits_unchanged(self):
        self.assertEqual((kagami.MAX_TABLE_DEPTH, kagami.MAX_SPAN, kagami.MAX_GRID_ITEMS, kagami.MAX_GRID_TRACKS,
                          kagami.MAX_FLEX_ITEMS, kagami.MAX_STICKY, kagami.MAX_LAYERS),
                         (8, 1000, 64, 32, 64, 64, 64))


if __name__ == "__main__":
    unittest.main()
