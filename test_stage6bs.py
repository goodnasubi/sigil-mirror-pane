"""段6bs　表の部品 display（table-row / table-cell / table-*-group / table-caption）の限定対応。"""

import time
import unittest

import kagami
from kagami import layout, supports_matches
from viewer import document_text, find_matches


def render(html, width=320, zoom=100, **kwargs):
    return layout(html.encode(), width, zoom, **kwargs)


def spots(html, width=320, zoom=100):
    return [(r["text"], r["x"], r["y"] + r.get("dy", 0))
            for r in render(html, width, zoom) if r["text"] and r["text"] != kagami.SEPARATOR]


def at(items, text):
    return next((x, y) for t, x, y in items if t == text)


class TablePartDisplayBasicTests(unittest.TestCase):
    def test_div_table_rows_and_cells(self):
        html = (
            '<div style="display:table">'
            '  <div style="display:table-row">'
            '    <div style="display:table-cell">A</div>'
            '    <div style="display:table-cell">B</div>'
            '  </div>'
            '  <div style="display:table-row">'
            '    <div style="display:table-cell">C</div>'
            '    <div style="display:table-cell">D</div>'
            '  </div>'
            '</div><p>after</p>'
        )
        rows = render(html)
        got = [(r["text"], r["x"], r["y"]) for r in rows if r["text"] and r["text"] != kagami.SEPARATOR]
        self.assertEqual(at(got, "A")[1], at(got, "B")[1])
        self.assertLess(at(got, "A")[0], at(got, "B")[0])
        self.assertEqual(at(got, "C")[1], at(got, "D")[1])
        self.assertGreater(at(got, "C")[1], at(got, "A")[1])
        self.assertEqual(at(got, "A")[0], at(got, "C")[0])
        self.assertEqual(at(got, "B")[0], at(got, "D")[0])
        self.assertGreater(at(got, "after")[1], at(got, "C")[1])
        self.assertTrue(any(r["text"] == kagami.SEPARATOR for r in rows))

    def test_span_table_parts(self):
        html = (
            '<span style="display:table-row">'
            '<span style="display:table-cell">S1</span>'
            '<span style="display:table-cell">S2</span>'
            '</span><p>end</p>'
        )
        got = spots(html)
        self.assertEqual(at(got, "S1")[1], at(got, "S2")[1])
        self.assertLess(at(got, "S1")[0], at(got, "S2")[0])
        self.assertGreater(at(got, "end")[1], at(got, "S1")[1])

    def test_display_table_margin_auto_and_border_not_duplicated(self):
        html = (
            '<div style="display:table;margin:0 auto;border:1px solid #000">'
            '<div style="display:table-row">'
            '<div style="display:table-cell">A</div>'
            '<div style="display:table-cell">B</div>'
            '</div></div><p>n</p>'
        )
        rows = render(html)
        got = [(r["text"], r["x"], r["y"]) for r in rows if r["text"] and r["text"] != kagami.SEPARATOR]
        # 中央寄せされている（x > 100）かつ A と B が同じ行に横並び。
        self.assertGreater(at(got, "A")[0], 100)
        self.assertEqual(at(got, "A")[1], at(got, "B")[1])
        self.assertLess(at(got, "A")[0], at(got, "B")[0])
        # 外側の border が 1 つだけ描かれ、セルごとに二重描画されない。
        bordered = [b for r in rows for b in r.get("borders", ())]
        self.assertEqual(len(bordered), 1)

    def test_inline_table_with_css_table_parts(self):
        html = (
            '<div>a<span style="display:inline-table">'
            '<span style="display:table-row">'
            '<span style="display:table-cell">X</span>'
            '<span style="display:table-cell">Y</span>'
            '</span></span>b</div><p>n</p>'
        )
        got = spots(html)
        self.assertEqual(len({at(got, t)[1] for t in ("a", "X", "Y", "b")}), 1)
        self.assertLess(at(got, "a")[0], at(got, "X")[0])
        self.assertLess(at(got, "X")[0], at(got, "Y")[0])
        self.assertLess(at(got, "Y")[0], at(got, "b")[0])
        self.assertGreater(at(got, "n")[1], at(got, "a")[1])


class TableGroupsCaptionAndAnonymousTests(unittest.TestCase):
    def test_header_body_footer_groups_and_caption_order(self):
        html = (
            '<div style="display:table">'
            '  <div style="display:table-caption">CAP</div>'
            '  <div style="display:table-footer-group">'
            '    <div style="display:table-row"><div style="display:table-cell">F1</div><div style="display:table-cell">F2</div></div>'
            '  </div>'
            '  <div style="display:table-row-group">'
            '    <div style="display:table-row"><div style="display:table-cell">B1</div><div style="display:table-cell">B2</div></div>'
            '  </div>'
            '  <div style="display:table-header-group">'
            '    <div style="display:table-row"><div style="display:table-cell">H1</div><div style="display:table-cell">H2</div></div>'
            '  </div>'
            '</div>'
        )
        rows = render(html)
        cap = next(r for r in rows if r["text"] == "CAP")
        self.assertTrue(cap.get("bold"))
        got = [(r["text"], r["x"], r["y"]) for r in rows if r["text"] and r["text"] != kagami.SEPARATOR]
        # CAP -> H1/H2 -> B1/B2 -> F1/F2 の順に並ぶ。
        self.assertLess(at(got, "CAP")[1], at(got, "H1")[1])
        self.assertLess(at(got, "H1")[1], at(got, "B1")[1])
        self.assertLess(at(got, "B1")[1], at(got, "F1")[1])
        self.assertEqual(at(got, "H1")[1], at(got, "H2")[1])
        self.assertEqual(at(got, "B1")[1], at(got, "B2")[1])
        self.assertEqual(at(got, "F1")[1], at(got, "F2")[1])

    def test_anonymous_table_and_row_for_bare_cells_and_rows(self):
        # 親に display:table がなくても連続する table-cell は 1 行に横並び。
        got = spots('<div style="display:table-cell">A</div> \n <div style="display:table-cell">B</div><p>after</p>')
        self.assertEqual(at(got, "A")[1], at(got, "B")[1])
        self.assertLess(at(got, "A")[0], at(got, "B")[0])
        self.assertGreater(at(got, "after")[1], at(got, "A")[1])

        # 親に display:table がない連続する table-row は 1 つの表にまとまる。
        html = (
            '<div style="display:table-row"><div style="display:table-cell">R1C1</div><div style="display:table-cell">R1C2</div></div>'
            '<div style="display:table-row"><div style="display:table-cell">R2C1</div><div style="display:table-cell">R2C2</div></div>'
            'trailing'
        )
        got2 = spots(html)
        self.assertEqual(at(got2, "R1C1")[1], at(got2, "R1C2")[1])
        self.assertEqual(at(got2, "R2C1")[1], at(got2, "R2C2")[1])
        self.assertGreater(at(got2, "R2C1")[1], at(got2, "R1C1")[1])
        self.assertGreater(at(got2, "trailing")[1], at(got2, "R2C1")[1])

    def test_direct_child_inside_table_row_becomes_anonymous_cell(self):
        html = '<div style="display:table-row"><div>X</div><div style="display:table-cell">Y</div></div><p>z</p>'
        got = spots(html)
        self.assertEqual(at(got, "X")[1], at(got, "Y")[1])
        self.assertLess(at(got, "X")[0], at(got, "Y")[0])
        self.assertGreater(at(got, "z")[1], at(got, "X")[1])


class WrappingZoomAndValignTests(unittest.TestCase):
    def test_wrapping_and_zoom_100_200(self):
        html = (
            '<div style="display:table"><div style="display:table-row">'
            '<div style="display:table-cell">' + "長い文章です" * 5 + '</div>'
            '<div style="display:table-cell">x</div>'
            '</div></div>'
        )
        g1 = spots(html, width=160, zoom=100)
        g2 = spots(html, width=320, zoom=200)
        # 折り返し行が複数あり、右セル x は先頭行に並ぶ。
        self.assertGreater(len(g1), 2)
        self.assertEqual(at(g1, "x")[1], 0)
        self.assertEqual(at(g2, "x")[1], 0)
        self.assertEqual(at(g2, "x")[0], at(g1, "x")[0] * 2)

    def test_cell_vertical_align_with_stage6br(self):
        html = (
            '<div style="display:table"><div style="display:table-row">'
            '<div style="display:table-cell;vertical-align:top">T</div>'
            '<div style="display:table-cell;vertical-align:middle">M</div>'
            '<div style="display:table-cell;vertical-align:bottom">B</div>'
            '<div style="display:table-cell">1<br>2<br>3</div>'
            '</div></div><p>after</p>'
        )
        got = spots(html)
        self.assertEqual(at(got, "T")[1], 0)
        self.assertEqual(at(got, "M")[1], 20)
        self.assertEqual(at(got, "B")[1], 40)
        self.assertEqual(at(got, "after")[1], 60)

        g2 = spots(html, width=640, zoom=200)
        self.assertEqual(at(g2, "T")[1], 0)
        self.assertEqual(at(g2, "M")[1], 40)
        self.assertEqual(at(g2, "B")[1], 80)
        self.assertEqual(at(g2, "after")[1], 120)

    def test_cell_baseline_valign_and_margin_ignored(self):
        html = (
            '<div style="display:table"><div style="display:table-row">'
            '<div style="display:table-cell;vertical-align:baseline;font-size:32px">BIG</div>'
            '<div style="display:table-cell;vertical-align:baseline;margin:20px">sm</div>'
            '</div></div>'
        )
        got = spots(html)
        self.assertEqual(at(got, "BIG")[1], 0)
        self.assertEqual(at(got, "sm")[1], 16)


class SupportsContainerCascadeAndInvalidTests(unittest.TestCase):
    def test_supports_truth_table(self):
        supported = [
            "(display: table-row-group)",
            "(display: table-header-group)",
            "(display: table-footer-group)",
            "(display: table-row)",
            "(display: table-cell)",
            "(display: table-caption)",
            "(display: TABLE-CELL)",
        ]
        unsupported = [
            "(display: ruby-base-container)",
            "(display: ruby-text-container)",
            "(display: table-bogus)",
            "(display: block table-cell)",
            "(display: inline table-row)",
            "not (display: table-cell)",
        ]
        for cond in supported:
            with self.subTest(supported=cond):
                self.assertTrue(supports_matches(cond))
        for cond in unsupported:
            with self.subTest(unsupported=cond):
                self.assertFalse(supports_matches(cond))

    def test_container_style_queries_match_implementation(self):
        html = (
            '<style>'
            '.r{container-type:inline-size;display:table-row}'
            '@container style(display: table-row){.ok{color:#ff0000}}'
            '@container style(display: table-cell){.ok{color:#00ff00}}'
            '@container style(display: ruby-base-container){.ok{color:#0000ff}}'
            '</style>'
            '<div class="r"><div style="display:table-cell"><span class="ok">X</span></div></div>'
        )
        row = next(r for r in render(html) if r["text"] == "X")
        self.assertEqual(row["color"], "#ff0000")

    def test_cascade_var_important_layer_and_invalid_ignored(self):
        html = (
            '<style>'
            ':root{--c:table-cell}'
            '@layer base { .c { display: block !important; } }'
            '@layer over { .c { display: var(--c); } }'
            '.x { display: table-bogus; color: #ff0000; display: table-cell; }'
            '.y { display: ruby-base-container; color: #0000ff; }'
            '</style>'
            '<div class="x">A</div><div class="x">B</div>'
            '<div class="y">Y1</div><div class="y">Y2</div>'
            '<div class="c">C1</div><div class="c">C2</div>'
        )
        rows = render(html)
        got = [(r["text"], r["x"], r["y"]) for r in rows if r["text"] and r["text"] != kagami.SEPARATOR]
        # .x: 不正値 table-bogus だけ無視され、後続の color と display:table-cell が効く。
        self.assertEqual(at(got, "A")[1], at(got, "B")[1])
        self.assertLess(at(got, "A")[0], at(got, "B")[0])
        self.assertEqual(next(r for r in rows if r["text"] == "A")["color"], "#ff0000")
        # .y: 未対応の ruby-base-container は無視され通常のブロックのまま、color は効く。
        self.assertGreater(at(got, "Y2")[1], at(got, "Y1")[1])
        self.assertEqual(next(r for r in rows if r["text"] == "Y1")["color"], "#0000ff")
        # .c: @layer の !important 反転で base の display:block !important が勝つ。
        self.assertGreater(at(got, "C2")[1], at(got, "C1")[1])


class CompatibilityHiddenAndLimitsTests(unittest.TestCase):
    def test_blockified_in_flex_grid_float_and_position(self):
        # flex の子は表部品にせず通常の flex アイテム。
        flex_got = spots('<div style="display:flex"><div style="display:table-cell">A</div><div style="display:table-cell">B</div></div>')
        flex_plain = spots('<div style="display:flex"><div>A</div><div>B</div></div>')
        self.assertEqual(flex_got, flex_plain)
        # grid の子も通常の grid アイテム。
        grid_got = spots('<div style="display:grid;grid-template-columns:1fr 1fr"><div style="display:table-cell">A</div><div style="display:table-cell">B</div></div>')
        grid_plain = spots('<div style="display:grid;grid-template-columns:1fr 1fr"><div>A</div><div>B</div></div>')
        self.assertEqual(grid_got, grid_plain)
        # float / position:absolute もブロック化。
        self.assertEqual(
            spots('<div style="display:table-cell;float:left;width:40px">F</div><p>N</p>'),
            spots('<div style="float:left;width:40px">F</div><p>N</p>'),
        )
        self.assertEqual(
            spots('<div style="display:table-cell;position:absolute;top:20px;left:30px">P</div>'),
            spots('<div style="position:absolute;top:20px;left:30px">P</div>'),
        )

    def test_hidden_links_headings_search_and_copy(self):
        html = (
            '<div style="display:table">'
            '  <div style="display:table-row">'
            '    <div style="display:table-cell"><h2 id="h">見出し</h2></div>'
            '    <div style="display:table-cell"><a href="https://example.com/ok">表示リンク</a></div>'
            '    <div style="display:table-cell;display:none"><a href="https://example.com/no1">非表示1</a></div>'
            '    <div style="display:table-cell;visibility:hidden"><a href="https://example.com/no2">非表示2</a></div>'
            '  </div>'
            '  <div hidden><div style="display:table-row">'
            '    <div style="display:table-cell"><a href="https://example.com/no3">非表示3</a></div>'
            '  </div></div>'
            '</div>'
        )
        links, headings = [], []
        rows = render(html, links=links, headings=headings)
        text = document_text(rows)
        self.assertIn("見出し", text)
        self.assertIn("表示リンク", text)
        self.assertNotIn("非表示1", text)
        self.assertNotIn("非表示2", text)
        self.assertNotIn("非表示3", text)
        self.assertEqual(links, ["https://example.com/ok"])
        self.assertEqual([h[:2] for h in headings], [["h2", "見出し"]])
        self.assertEqual(len(list(find_matches(rows, "表示リンク"))), 1)
        self.assertEqual(len(list(find_matches(rows, "非表示1"))), 0)
        self.assertEqual(len(list(find_matches(rows, "非表示2"))), 0)

    def test_nested_depth_limit_stray_html_parts_and_existing_limits(self):
        # 既存上限定数が変わっていないことを確認。
        self.assertEqual(kagami.MAX_TABLE_DEPTH, 8)
        self.assertEqual(kagami.MAX_SPAN, 1000)
        self.assertEqual(kagami.MAX_GRID_ITEMS, 64)
        self.assertEqual(kagami.MAX_GRID_TRACKS, 32)
        self.assertEqual(kagami.MAX_FLEX_ITEMS, 64)
        self.assertEqual(kagami.MAX_STICKY, 64)
        self.assertEqual(kagami.MAX_LAYERS, 64)

        # MAX_TABLE_DEPTH を超える入れ子でも落ちずに本文を描画できる。
        inner = "DEEP"
        for _ in range(12):
            inner = f'<div style="display:table-row"><div style="display:table-cell">{inner}</div></div>'
        rows = render(inner)
        self.assertIn("DEEP", document_text(rows))

        # CSS 表セル内の孤立した HTML tr/td でも落ちない。
        rows2 = render('<div style="display:table-cell"><tr><td>X</td></tr></div>')
        self.assertIn("X", document_text(rows2))

        # 多数の CSS 表セルでも 2 秒以内に配置できる。
        many = '<div style="display:table">' + (
            '<div style="display:table-row"><div style="display:table-cell">a</div>'
            '<div style="display:table-cell">b</div></div>' * 60
        ) + '</div>'
        start = time.monotonic()
        rows3 = render(many)
        self.assertLess(time.monotonic() - start, kagami.SECONDS)
        self.assertIn("a", document_text(rows3))


if __name__ == "__main__":
    unittest.main()
