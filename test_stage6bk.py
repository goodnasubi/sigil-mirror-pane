"""段6bk　grid 残り補完2（inline-grid・grid-auto-flow・grid-auto-columns/rows・個別指定と負行番号）。"""

import unittest

from kagami import (
    MAX_ABSOLUTES, MAX_FLEX_ITEMS, MAX_GRID_ITEMS, MAX_GRID_TRACKS, MAX_STICKY,
    layout, supports_matches,
)
from viewer import document_text, find_matches


def render(html, width=320, zoom=100, **kwargs):
    return layout(html.encode(), width, zoom, **kwargs)


def spots(html, width=320, zoom=100):
    return [(r["text"], r["x"], r["y"] + r.get("dy", 0)) for r in render(html, width, zoom) if r["text"]]


def grid(style, body, width=320, zoom=100):
    return spots(f'<div style="display:grid;{style}">{body}</div>', width, zoom)


class InlineGridTests(unittest.TestCase):
    def test_inline_grid_flows_inline_with_surrounding_text_and_row_height(self):
        # inline-grid は行内に収縮して置かれ、前後の行内要素と同じ行に並ぶ。
        # 行の高さは inline-grid の高さまで広がり、次のブロックはその下に来る。
        html = (
            '<p>P<span style="display:inline-grid;grid-template-columns:40px 40px">'
            '<span>A</span><span>B</span><span>C</span><span>D</span>'
            '</span>Q</p><p>Next</p>'
        )
        got = spots(html, width=320)
        by_t = {t: (x, y) for t, x, y in got}
        self.assertEqual(by_t["P"], (0, 0))
        self.assertEqual(by_t["A"], (16, 0))
        self.assertEqual(by_t["B"], (56, 0))
        self.assertEqual(by_t["C"], (16, 20))
        self.assertEqual(by_t["D"], (56, 20))
        self.assertEqual(by_t["Q"], (96, 0))
        # inline-grid が 2 行（高さ 40px）あるため、Next は y=40 に置かれる。
        self.assertEqual(by_t["Next"], (0, 40))

    def test_inline_grid_differs_from_block_grid_and_wraps_when_narrow(self):
        # block grid は親幅いっぱいに広がり2つ目は下へ。inline-grid は内容幅で収縮し横に並ぶ。
        ig = ('<div style="display:inline-grid;grid-template-columns:40px 40px"><div>A</div><div>B</div></div>'
              '<div style="display:inline-grid;grid-template-columns:40px 40px"><div>C</div><div>D</div></div>')
        bg = ('<div style="display:grid;grid-template-columns:40px 40px"><div>A</div><div>B</div></div>'
              '<div style="display:grid;grid-template-columns:40px 40px"><div>C</div><div>D</div></div>')
        self.assertEqual(spots(ig, width=320), [("A", 0, 0), ("B", 40, 0), ("C", 80, 0), ("D", 120, 0)])
        self.assertEqual(spots(bg, width=320), [("A", 0, 0), ("B", 40, 0), ("C", 0, 20), ("D", 40, 20)])
        # 幅 120px では 80px + 80px が収まらないため 2 つ目の inline-grid は折り返す。
        self.assertEqual(spots(ig, width=120), [("A", 0, 0), ("B", 40, 0), ("C", 0, 20), ("D", 40, 20)])

    def test_inline_grid_two_word_syntax_and_text_align(self):
        html = ('<p style="text-align:right">X'
                '<span style="display:inline grid;grid-template-columns:40px 40px"><span>A</span><span>B</span></span></p>')
        got = spots(html, width=200)
        # X(16) + inline-grid(80) = 96 -> 右寄せで dx = 104。text-align:right はセル内にも継承(+24)。
        self.assertEqual(got, [("X", 104, 0), ("A", 144, 0), ("B", 184, 0)])


class AutoFlowTests(unittest.TestCase):
    def test_row_dense_fills_earlier_gaps(self):
        body = '<div style="grid-column:span 2">A</div><div style="grid-column:span 2">B</div><div>C</div>'
        # sparse (既定): A が (0,0..1)、B は行0に入らず (1,0..1)、C は B の後ろ (1,2)。
        sparse = grid("grid-template-columns:100px 100px 100px;grid-auto-flow:row", body)
        self.assertEqual(sparse, [("A", 0, 0), ("B", 0, 20), ("C", 200, 20)])
        # dense: C が行0の空き列2 (0,2) を埋める。
        for flow in ("dense", "row dense", "dense row"):
            with self.subTest(flow=flow):
                dense = grid(f"grid-template-columns:100px 100px 100px;grid-auto-flow:{flow}", body)
                self.assertEqual(dense, [("A", 0, 0), ("C", 200, 0), ("B", 0, 20)])

    def test_column_and_column_dense_with_order_and_explicit(self):
        # 2行明示 + grid-auto-flow: column -> 列優先で (0,0),(1,0),(0,1),(1,1) に詰める。
        body = "<div>A</div><div>B</div><div>C</div><div>D</div>"
        col = grid("grid-template-rows:30px 30px;grid-auto-columns:80px;grid-auto-flow:column", body)
        self.assertEqual(col, [("A", 0, 0), ("C", 80, 0), ("B", 0, 30), ("D", 80, 30)])
        # column dense で空きセルを埋める + order を尊重する。
        body2 = ('<div style="grid-row:span 2">A</div><div style="grid-row:span 2">B</div>'
                 '<div style="order:-1">C</div><div>D</div>')
        # order 順: C(row0,col0), A(span2 -> row0..1,col1), B(span2 -> row0..1,col2), D(dense -> row1,col0)。
        got = grid("grid-template-rows:20px 20px;grid-auto-columns:60px;grid-auto-flow:column dense", body2)
        self.assertEqual(got, [("C", 0, 0), ("A", 60, 0), ("B", 120, 0), ("D", 0, 20)])
        # 明示配置（行・列）が先に取り、残りが column フローで避ける。
        body3 = '<div style="grid-column:1;grid-row:1">X</div><div>A</div><div>B</div>'
        got3 = grid("grid-template-rows:20px 20px;grid-auto-columns:50px;grid-auto-flow:column", body3)
        self.assertEqual(got3, [("X", 0, 0), ("B", 50, 0), ("A", 0, 20)])


class AutoTrackSizeTests(unittest.TestCase):
    def test_grid_auto_rows_types_and_cycling(self):
        body = "<div>A</div><div>B</div><div>C</div>"
        # 長さ（複数指定の周期適用）
        self.assertEqual(grid("grid-template-columns:1fr;grid-auto-rows:30px 50px", body),
                         [("A", 0, 0), ("B", 0, 30), ("C", 0, 80)])
        # 明示行の後ろに暗黙行が続く
        self.assertEqual(grid("grid-template-columns:1fr;grid-template-rows:25px;grid-auto-rows:40px", body),
                         [("A", 0, 0), ("B", 0, 25), ("C", 0, 65)])
        # % と fr（確定 height あり）
        self.assertEqual(grid("grid-template-columns:1fr;height:100px;grid-auto-rows:30%", "<div>A</div><div>B</div>"),
                         [("A", 0, 0), ("B", 0, 30)])
        self.assertEqual(grid("grid-template-columns:1fr;height:100px;grid-auto-rows:1fr", "<div>A</div><div>B</div>"),
                         [("A", 0, 0), ("B", 0, 50)])
        # minmax(40px, auto): 短い中身は 40px、長い中身（3行=60px）は 60px に伸びる。
        self.assertEqual(
            grid("grid-template-columns:1fr;grid-auto-rows:minmax(40px, auto)", "<div>A</div><div>B<br>B<br>B</div><div>C</div>"),
            [("A", 0, 0), ("B", 0, 40), ("B", 0, 60), ("B", 0, 80), ("C", 0, 100)],
        )

    def test_grid_auto_columns_types_and_cycling(self):
        body = "<div>A</div><div>B</div><div>C</div>"
        # column フローでの複数暗黙列の周期適用（長さ）
        self.assertEqual(grid("grid-auto-flow:column;grid-auto-columns:50px 80px", body),
                         [("A", 0, 0), ("B", 50, 0), ("C", 130, 0)])
        # fr・%・minmax() の暗黙列
        self.assertEqual(grid("grid-auto-flow:column;grid-auto-columns:1fr", body, width=300),
                         [("A", 0, 0), ("B", 100, 0), ("C", 200, 0)])
        self.assertEqual(grid("grid-auto-flow:column;grid-auto-columns:25%", "<div>A</div><div>B</div>", width=200),
                         [("A", 0, 0), ("B", 50, 0)])
        self.assertEqual(
            grid("grid-template-columns:60px;grid-auto-columns:minmax(70px, 1fr)",
                 '<div>A</div><div style="grid-column:2">B</div>', width=200),
            [("A", 0, 0), ("B", 60, 0)],
        )


class LineEdgeAndNegativeNumberTests(unittest.TestCase):
    def test_individual_line_properties_and_override(self):
        # grid-column-start / end と grid-row-start / end の個別指定
        body = ('<div style="grid-column-start:2;grid-column-end:4;grid-row-start:1;grid-row-end:3">A</div>'
                '<div>B</div><div>C</div>')
        self.assertEqual(grid("grid-template-columns:100px 100px 100px", body),
                         [("B", 0, 0), ("A", 100, 0), ("C", 0, 20)])
        # 短縮形の後ろから個別指定で片側だけ上書きするカスケード
        body2 = ('<div style="grid-column:1 / 2;grid-column-end:4">A</div><div>B</div>')
        self.assertEqual(grid("grid-template-columns:100px 100px 100px", body2),
                         [("A", 0, 0), ("B", 0, 20)])

    def test_negative_lines_in_longhand_and_shorthands(self):
        # 3列グリッド（行線 1,2,3,4）で -1 は線 4、-2 は線 3。
        three = "grid-template-columns:100px 100px 100px"
        # grid-column: 1 / -1 で全3列スパン -> 次の B は行1へ。
        self.assertEqual(grid(three, '<div style="grid-column:1 / -1">A</div><div>B</div>'),
                         [("A", 0, 0), ("B", 0, 20)])
        # grid-column-end: -1（start は auto -> 最終列3へ）。
        self.assertEqual(grid(three, '<div style="grid-column-end:-1">A</div><div>B</div>'),
                         [("A", 200, 0), ("B", 0, 20)])
        # span 2 / -1 -> 線 2..4（列2〜3）。
        self.assertEqual(grid(three, '<div style="grid-column:span 2 / -1">A</div><div>B</div>'),
                         [("A", 100, 0), ("B", 0, 20)])
        # grid-area 短縮形内の負の行番号（1 / 1 / -1 / -1）
        self.assertEqual(
            grid("grid-template-columns:100px 100px;grid-template-rows:20px 20px",
                 '<div style="grid-area:1 / 1 / -1 / -1">A</div><div>B</div>'),
            [("A", 0, 0), ("B", 0, 40)],
        )
        # 範囲外の負の行番号（-20 -> 線 1 へクランプ）でも破綻しない。
        self.assertEqual(grid(three, '<div style="grid-column:-20 / -1">A</div><div>B</div>'),
                         [("A", 0, 0), ("B", 0, 20)])
        # |n| > MAX_GRID_LINE (=65) は不正値として宣言無視。
        self.assertEqual(grid(three, '<div style="grid-column:-99 / -1">A</div><div>B</div>'),
                         [("A", 0, 0), ("B", 100, 0)])
        # start > end の指定（3 / 1 -> 1 / 3 に入れ替え）
        self.assertEqual(grid(three, '<div style="grid-column:3 / 1">A</div><div>B</div>'),
                         [("A", 0, 0), ("B", 200, 0)])


class QueryCascadeAndCompatTests(unittest.TestCase):
    def test_supports_and_container_style_match_implementation(self):
        for cond, expected in [
            ("(display: inline-grid)", True),
            ("(display: inline grid)", True),
            ("(display: block grid)", True),
            ("(display: ruby-base-container)", False),
            ("(grid-auto-flow: row)", True),
            ("(grid-auto-flow: column)", True),
            ("(grid-auto-flow: dense)", True),
            ("(grid-auto-flow: column dense)", True),
            ("(grid-auto-flow: dense row)", True),
            ("(grid-auto-flow: row column)", False),
            ("(grid-auto-flow: bogus)", False),
            ("(grid-auto-columns: 50px)", True),
            ("(grid-auto-columns: minmax(40px, 1fr))", True),
            ("(grid-auto-rows: 20px auto 1fr)", True),
            ("(grid-auto-columns: repeat(2, 50px))", False),
            ("(grid-auto-columns: calc(10px + 1fr))", False),
            ("(grid-auto-rows: subgrid)", False),
            ("(grid-auto-rows: fit-content(1fr))", False),
            ("(grid-column-start: 2)", True),
            ("(grid-column-end: -1)", True),
            ("(grid-row-start: span 2)", True),
            ("(grid-row-end: auto)", True),
            ("(grid-column: 1 / -1)", True),
            ("(grid-column: span 2 / -1)", True),
            ("(grid-area: 1 / 1 / -1 / -1)", True),
            ("(grid-column-start: 0)", False),
            ("(grid-column-start: [main])", False),
            ("(grid-column-end: span 0)", False),
            ("(grid-template-columns: masonry)", False),
            ("(grid-template-columns: [main)", False),
            ("(grid-template-columns: fit-content(auto))", False),
        ]:
            with self.subTest(cond=cond):
                self.assertIs(supports_matches(cond), expected)

        css = (
            '<style>.c{container-type:inline-size;display:inline-grid;'
            'grid-auto-flow:column dense;grid-auto-columns:80px;grid-column:1 / -1}'
            '@container style(display: inline-grid){.k{color:#ff0000}}'
            '@container style(grid-auto-flow: dense column){.k{background-color:#0000ff}}'
            '@container style(grid-auto-columns: 80px){.k{font-weight:bold}}'
            '@container style(grid-column-end: -1){.k{font-style:italic}}</style>'
        )
        row = next(r for r in render(css + '<span class="c"><span class="k">A</span></span>') if r["text"] == "A")
        self.assertEqual((row["color"], row["background"], row["bold"], row["italic"]),
                         ("#ff0000", "#0000ff", True, True))

    def test_invalid_values_ignored_and_cascade_consistent(self):
        # 不正な宣言だけ無視され後続の規則が活きる。
        html = (
            '<style>.g{display:grid;grid-template-columns:100px 100px;'
            'grid-auto-flow:row column;grid-auto-rows:min-content;grid-auto-rows:35px}'
            'div.g{grid-auto-flow:dense}</style>'
            '<div class="g"><div style="grid-column-start:0;grid-column-end:-1">A</div><div>B</div><div>C</div></div>'
        )
        self.assertEqual(spots(html), [("B", 0, 0), ("A", 100, 0), ("C", 0, 35)])
        # var()・@media・非継承
        css = ('<style>.g{display:grid;grid-auto-flow:var(--f);--f:column;grid-auto-columns:80px}'
               '@media (max-width:300px){.g{grid-auto-flow:row}}</style>')
        self.assertEqual(spots(css + '<div class="g"><div>A</div><div>B</div></div>', width=320),
                         [("A", 0, 0), ("B", 80, 0)])
        self.assertEqual(spots(css + '<div class="g"><div>A</div><div>B</div></div>', width=280),
                         [("A", 0, 0), ("B", 0, 20)])

    def test_existing_layouts_hidden_links_search_copy_and_zoom(self):
        # 6bi/6bj（areas/minmax/auto-fit）・flex・float・position・非表示・リンク・見出し・拡大率 100/200%
        html = (
            '<h2>H</h2>'
            '<div style="float:left;width:40px">F</div>'
            '<p>Pre <span style="display:inline-grid;grid-template-columns:repeat(auto-fit,minmax(40px,40px));'
            'grid-auto-rows:25px">'
            '<span><a href="https://example.test/k">L</a></span>'
            '<span style="display:none">X</span><span hidden>Y</span>'
            '<span style="visibility:hidden">Z</span><span>B</span>'
            '</span> Post</p>'
            '<div style="clear:both;display:grid;grid-template-areas:\'a b\';grid-auto-rows:30px">'
            '<div style="grid-area:a;display:flex"><div>F1</div><div>F2</div></div>'
            '<div style="grid-area:b;position:relative;top:5px">R</div></div>'
        )
        for zoom in (100, 200):
            with self.subTest(zoom=zoom):
                links, heads = [], []
                rows = render(html, width=320 * zoom // 100, zoom=zoom, links=links, headings=heads)
                text = document_text(rows)
                for word in ("H", "F", "Pre", "L", "B", "Post", "F1", "F2", "R"):
                    self.assertIn(word, text)
                self.assertNotIn("X", text)
                self.assertNotIn("Y", text)
                self.assertEqual(links, ["https://example.test/k"])
                self.assertEqual([tuple(h[:2]) for h in heads], [("h2", "H")])
                self.assertEqual(len(list(find_matches(rows, "L"))), 1)
        # 200% 拡大で inline-grid のトラック幅・行高も2倍に追従する。
        p = '<p>P<span style="display:inline-grid;grid-template-columns:40px 40px;grid-auto-rows:30px"><span>A</span><span>B</span></span>Q</p><p>N</p>'
        self.assertEqual(spots(p, width=320, zoom=100), [("P", 0, 0), ("A", 16, 0), ("B", 56, 0), ("Q", 96, 0), ("N", 0, 30)])
        self.assertEqual(spots(p, width=640, zoom=200), [("P", 0, 0), ("A", 32, 0), ("B", 112, 0), ("Q", 192, 0), ("N", 0, 60)])

    def test_limits_unchanged_and_implicit_tracks_clamped_to_32(self):
        self.assertEqual(MAX_GRID_ITEMS, 64)
        self.assertEqual(MAX_GRID_TRACKS, 32)
        self.assertEqual(MAX_STICKY, 64)
        self.assertEqual(MAX_FLEX_ITEMS, 64)
        # column フローで 40 アイテム置いても暗黙列は 32 本で切り詰められ、宣言全体は無視されない。
        items = "<div>A</div>" * 40
        got = grid("grid-auto-flow:column;grid-auto-columns:8px", items, width=320)
        xs = sorted({x for _, x, _ in got})
        self.assertEqual(len(xs), MAX_GRID_TRACKS)
        self.assertEqual(xs[:3], [0, 8, 16])
        self.assertEqual(len(got), 40)


class InlineGridBudgetTests(unittest.TestCase):
    """PR #148 のレビュー指摘 P2: 行内グリッドは絶対配置・sticky の予算を呼び出し元と共有する。"""

    @staticmethod
    def cells(count, style):
        return ('<span style="display:inline-grid"><div style="%s">Z</div></span>' % style) * count

    def test_absolute_limit_is_shared_across_inline_grids(self):
        count = MAX_ABSOLUTES + 6
        rows = render('<div style="position:relative">' + self.cells(count, "position:absolute;left:100px;top:0") + "</div>")
        zs = [r for r in rows if r["text"] == "Z"]
        self.assertEqual(len(zs), count)
        placed = [r for r in zs if r["x"] >= 100]
        self.assertEqual(len(placed), MAX_ABSOLUTES)

    def test_absolute_limit_counts_outer_and_inner_together(self):
        outer = 10
        html = ('<div style="position:relative">'
                + '<div style="position:absolute;left:100px;top:0">Z</div>' * outer
                + self.cells(MAX_ABSOLUTES, "position:absolute;left:100px;top:0") + "</div>")
        zs = [r for r in render(html) if r["text"] == "Z"]
        self.assertEqual(len([r for r in zs if r["x"] >= 100]), MAX_ABSOLUTES)

    def test_absolute_ids_are_unique_for_copy_order(self):
        html = ('<div style="position:relative"><div style="position:absolute;left:100px;top:0">Z</div>'
                + self.cells(3, "position:absolute;left:100px;top:0") + "</div>")
        keys = [r["copy_line"][0] for r in render(html) if r["text"] == "Z" and "copy_line" in r]
        self.assertEqual(len(keys), len(set(keys)))

    def test_sticky_limit_is_shared_across_inline_grids(self):
        rows = render(self.cells(MAX_STICKY + 6, "position:sticky;top:0"))
        self.assertLessEqual(sum(1 for r in rows if r.get("sticky")), MAX_STICKY)
        self.assertEqual(len([r for r in rows if r["text"] == "Z"]), MAX_STICKY + 6)


if __name__ == "__main__":
    unittest.main()
