"""段6ca　表残り補完8（collapse 異種罫線の優先規則・span の辺ずれ統合・縦並び列要素・auto の余り再配分・列グループの枠）。"""

import unittest

from kagami import layout, supports_matches


def runs(html, width=320, zoom=100):
    return layout(html.encode(), width, zoom)


def spots(html, width=320, zoom=100):
    return [(r["text"], r["x"], r["y"] + r.get("dy", 0)) for r in runs(html, width, zoom) if r["text"]]


def at(got, text):
    return next((x, y) for t, x, y in got if t == text)


def fills(html, **kw):
    return [f for r in runs(html, **kw) for f in r.get("fills", ())]


def borders(html, **kw):
    return [b for r in runs(html, **kw) for b in r.get("borders", ())]


def sides(html, **kw):
    return [sorted(side for side, *_ in lines) for _, _, _, _, lines in borders(html, **kw)]


def segment(html, side, **kw):
    # 指定の辺の線分（縦の辺は (x, 上, 下)、横の辺は (y, 左, 右)）を、描かれているものすべて並べる。
    out = []
    for left, top, right, bottom, lines in borders(html, **kw):
        for line in lines:
            if line[0] == side:
                out.append({0: (top, left, right), 1: (right, top, bottom),
                            2: (bottom, left, right), 3: (left, top, bottom)}[side])
    return sorted(out)


C = '<table style="border-collapse:collapse">%s</table>'


def two(left, right):
    return C % f'<tr><td style="border:{left}">a</td><td style="border:{right}">b</td></tr>'


class PriorityTests(unittest.TestCase):
    def test_wider_border_wins_on_either_side(self):
        self.assertEqual(sides(two("1px solid #000", "3px solid #000")), [[0, 2, 3], [0, 1, 2, 3]])
        self.assertEqual(sides(two("3px solid #000", "1px solid #000")), [[0, 1, 2, 3], [0, 1, 2]])

    def test_solid_beats_dashed_beats_dotted_at_the_same_width(self):
        self.assertEqual(sides(two("2px dashed #000", "2px solid #000")), [[0, 2, 3], [0, 1, 2, 3]])
        self.assertEqual(sides(two("2px solid #000", "2px dashed #000")), [[0, 1, 2, 3], [0, 1, 2]])
        self.assertEqual(sides(two("2px dotted #000", "2px dashed #000")), [[0, 2, 3], [0, 1, 2, 3]])

    def test_same_width_and_style_with_different_colors_keep_the_left_cell(self):
        self.assertEqual(sides(two("2px solid #f00", "2px solid #00f")), [[0, 1, 2, 3], [0, 1, 2]])

    def test_one_line_is_drawn_between_cells(self):
        # 異種・異太さ・異色のどの組み合わせでも、境界の線は 1 本だけ（左右の辺の合計が 1）。
        for left, right in (("1px solid #000", "2px dashed #f00"), ("2px dotted #000", "1px solid #f00"),
                            ("3px solid #000", "3px solid #f00")):
            first, second = sides(two(left, right))
            self.assertEqual(first.count(1) + second.count(3), 1, (left, right))

    def test_vertical_neighbours_follow_the_same_rule(self):
        html = C % ('<tr><td style="border:1px solid #000">a</td></tr>'
                    '<tr><td style="border:3px solid #000">b</td></tr>')
        upper, lower = sides(html)
        self.assertNotIn(2, upper)
        self.assertIn(0, lower)
        html = C % ('<tr><td style="border:3px solid #000">a</td></tr>'
                    '<tr><td style="border:1px solid #000">b</td></tr>')
        upper, lower = sides(html)
        self.assertIn(2, upper)
        self.assertNotIn(0, lower)

    def test_table_border_beats_thinner_cell_edges_only(self):
        cell = '<td style="border:%s">a</td>'
        thick = f'<table style="border-collapse:collapse;border:3px solid #000"><tr>{cell % "1px solid #000"}</tr></table>'
        self.assertEqual(sorted(sides(thick), key=len), [[], [0, 1, 2, 3]])
        thin = f'<table style="border-collapse:collapse;border:1px solid #000"><tr>{cell % "3px solid #000"}</tr></table>'
        # 段6ce: 表のほうが細いときは、CSS の優先（セル > 表）に従い、表の罫線を省く（段6ca・6cb は両方を残していた）。
        self.assertEqual(sorted(sides(thin), key=len), [[0, 1, 2, 3]])

    def test_separate_and_default_keep_both_lines(self):
        for style in ("border-collapse:separate", ""):
            html = f'<table style="{style}"><tr><td style="border:1px solid #000">a</td><td style="border:3px solid #f00">b</td></tr></table>'
            self.assertEqual(sides(html), [[0, 1, 2, 3], [0, 1, 2, 3]], style)

    def test_zoom_follows(self):
        got = sides(two("1px solid #000", "3px solid #000"), zoom=200)
        self.assertEqual(got, [[0, 2, 3], [0, 1, 2, 3]])

    def test_column_line_weaker_than_the_neighbour_cell_is_dropped(self):
        html = ('<table style="border-collapse:collapse"><col style="border-right:1px solid #f00"><col>'
                '<tr><td>a</td><td style="border-left:3px solid #000">b</td></tr></table>')
        flat = [s for side in sides(html) for s in side]
        self.assertEqual(flat.count(1), 0)
        self.assertEqual(flat.count(3), 1)


class SpanTests(unittest.TestCase):
    def test_rowspan_left_border_keeps_the_part_that_does_not_overlap(self):
        html = C % ('<tr><td style="border:2px solid #000">a</td>'
                    '<td rowspan="2" style="border:2px solid #000">b<br>b2<br>b3</td></tr>'
                    '<tr><td style="border:2px solid #000">c</td></tr>')
        # a（上 24px）の右辺は 1 本。跨ぐセル b（上 64px）の左辺は a と重なる 0〜24 が省かれ、24〜64 だけが別の線として残る。
        self.assertEqual(segment(html, 1)[0], (32, 0, 24))
        self.assertEqual([s for s in segment(html, 3) if s[0] == 48], [(48, 24, 64)])

    def test_colspan_bottom_edge_is_split_by_the_thicker_neighbour(self):
        html = C % ('<tr><td colspan="2" style="border:1px solid #000">top</td></tr>'
                    '<tr><td style="border:1px solid #000">a</td><td style="border:3px solid #000">b</td></tr>')
        # 上の幅広のセルの下辺は、太い b の上辺と重なる右の区間が省かれ、左の区間（x 0〜48）だけが残る。
        # a の上辺は同じ太さなので上のセルが勝ち、省かれる。b の上辺（太い）は全区間が残る。
        self.assertEqual(segment(html, 2), [(22, 0, 48), (44, 0, 32), (48, 48, 80)])
        self.assertEqual(segment(html, 0), [(0, 0, 80), (22, 48, 80)])

    def test_adjacent_cells_with_different_column_counts_merge_in_the_overlap(self):
        html = C % ('<tr><td colspan="2" style="border:2px solid #000">w</td><td style="border:2px solid #000">x</td></tr>'
                    '<tr><td style="border:2px solid #000">a</td><td style="border:2px solid #000">b</td>'
                    '<td style="border:2px solid #000">c</td></tr>')
        flat = [s for side in sides(html) for s in side]
        # 全てのセルが同じ罫線なので、重なる辺は 1 本ずつになる。
        self.assertLess(len(flat), 6 * 4)

    def test_aligned_collapse_table_merges_one_line_per_edge(self):
        html = C % ('<tr><td style="border:1px solid #000">a</td><td style="border:1px solid #000">b</td></tr>'
                    '<tr><td style="border:1px solid #000">c</td><td style="border:1px solid #000">d</td></tr>')
        self.assertEqual(sides(html), [[0, 1, 2, 3], [0, 1, 2], [1, 2, 3], [1, 2]])


ROWS = "".join(f"<td>c{i}</td>" for i in range(12))


class StackedColumnTests(unittest.TestCase):
    COL = '<col style="background-color:#0f0;border:2px solid #f00">' + "<col>" * 11

    def test_column_background_is_drawn_for_stacked_cells(self):
        got = fills(f"<table>{self.COL}<tr>{ROWS}</tr><tr>{ROWS}</tr></table>")
        self.assertEqual(len(got), 2)
        self.assertTrue(all(f[4] == "#00ff00" for f in got))

    def test_cell_background_wins_over_the_column(self):
        got = fills(f'<table>{self.COL}<tr><td style="background-color:#00f">c0</td>{ROWS[11:]}</tr></table>'.replace(
            ROWS[11:], "".join(f"<td>d{i}</td>" for i in range(11))))
        self.assertEqual(got, [[0, 0, 320, 20, "#0000ff"]])

    def test_hidden_collapsed_and_empty_cells_get_no_paint(self):
        cells = "".join(f"<td>d{i}</td>" for i in range(11))
        cases = [
            f'<table>{self.COL}<tr><td style="visibility:hidden">c0</td>{cells}</tr></table>',
            f'<table>{self.COL}<tr style="visibility:collapse"><td>c0</td>{cells}</tr></table>',
            f'<table style="empty-cells:hide">{self.COL}<tr><td></td>{cells}</tr></table>',
            f'<table style="display:none">{self.COL}<tr><td>c0</td>{cells}</tr></table>',
        ]
        for html in cases:
            self.assertEqual(fills(html), [], html)

    def test_collapsed_column_gets_no_paint(self):
        col = '<col style="background-color:#0f0;visibility:collapse">' + "<col>" * 11
        cells = "".join(f"<td>d{i}</td>" for i in range(11))
        self.assertEqual(fills(f"<table>{col}<tr><td>c0</td>{cells}</tr></table>"), [])

    def test_borders_use_left_right_on_each_cell_and_top_bottom_on_first_and_last(self):
        # 段6eh: 列・列グループの罫線は border-collapse: collapse でだけ描く（separate では無視。仕様の差分）。
        got = sides(f"<table style='border-collapse:collapse'>{self.COL}<tr>{ROWS}</tr><tr>{ROWS}</tr><tr>{ROWS}</tr></table>")
        # 縦に並ぶ 3 つのセル（c0）: 左右は全て、上は最初、下は最後。
        self.assertEqual(got, [[0, 1, 3], [1, 3], [1, 2, 3]])

    def test_cell_own_border_wins(self):
        cells = "".join(f"<td>d{i}</td>" for i in range(11))
        html = f'<table>{self.COL}<tr><td style="border-left:3px solid #000">c0</td>{cells}</tr></table>'
        got = [s for b in borders(html) for s in b[4]]
        self.assertEqual([line for line in got if line[0] == 3 and line[1] == 2], [])

    def test_zoom_200_and_plain_table_have_no_paint(self):
        self.assertEqual(len(fills(f"<table>{self.COL}<tr>{ROWS}</tr></table>", zoom=200, width=640)), 1)
        self.assertEqual(fills(f"<table><tr>{ROWS}</tr></table>"), [])
        self.assertEqual(borders(f"<table><tr>{ROWS}</tr></table>"), [])


def room_total(html, last, width=320, zoom=100):
    got = spots(html, width, zoom)
    return at(got, last)[0]


class AutoRedistributionTests(unittest.TestCase):
    def test_columns_fill_the_table_width(self):
        html = '<table style="width:240px"><tr><td>a</td><td>bbbb</td></tr></table>'
        got = spots(html)
        self.assertEqual(at(got, "b" * 4)[0], 64)
        # 列幅の合計 = 表の幅（15 字）- 間隔 1 字。左の列 3 字 + 間隔 1 字の右が 64px。
        bars = [x for t, x, _ in got if t == "│"]
        self.assertEqual(bars, [48])

    def test_without_own_width_nothing_changes(self):
        got = spots('<table><tr><td>a</td><td>bbbb</td></tr></table>')
        self.assertEqual(at(got, "bbbb")[0], 32)

    def test_max_width_is_respected_and_the_rest_goes_to_other_columns(self):
        html = ('<table style="width:240px"><col><col style="max-width:32px"><tr><td>a</td><td>bbbb</td></tr></table>')
        got = spots(html)
        self.assertEqual(at(got, "a")[0], 0)
        self.assertEqual(at(got, "bb")[0], 208)

    def test_min_width_still_wins_over_max_width(self):
        html = ('<table style="width:240px"><col style="min-width:96px;max-width:32px"><col><tr><td>a</td><td>b</td></tr></table>')
        self.assertEqual(at(spots(html), "b")[0], 112)

    def test_fixed_layout_and_css_table_are_not_double_counted(self):
        fixed = '<table style="table-layout:fixed;width:160px"><tr><td>a</td><td>b</td></tr></table>'
        self.assertEqual(at(spots(fixed), "b")[0], 96)
        css = ('<div style="display:table;width:160px"><div style="display:table-row">'
               '<div style="display:table-cell">a</div><div style="display:table-cell">b</div></div></div>')
        self.assertEqual(at(spots(css), "b")[0], 96)

    def test_zoom_200(self):
        html = '<table style="width:240px"><tr><td>a</td><td>bbbb</td></tr></table>'
        self.assertEqual(at(spots(html, width=640, zoom=200), "bbbb")[0], 128)


class GroupFrameTests(unittest.TestCase):
    GROUP = '<colgroup style="border:2px solid #f00"><col><col></colgroup>'
    BODY = "<tr><td>a</td><td>b</td></tr><tr><td>c</td><td>d</td></tr>"

    def lines(self, html, **kw):
        return sorted((x, y, sorted(side for side, *_ in lines)) for x, y, _, _, lines in borders(html, **kw))

    def test_group_border_encloses_all_columns(self):
        # 段6eh: 列・列グループの罫線は border-collapse: collapse でだけ描く（separate では無視。仕様の差分）。
        got = [sorted(side for side, *_ in lines) for *_, lines in borders(f"<table style='border-collapse:collapse'>{self.GROUP}{self.BODY}</table>")]
        # 4 セル: 左上は上・左、右上は上・右、左下は下・左、右下は下・右（グループ全体を囲む 1 つの枠）。
        self.assertEqual(sorted(got), [[0, 1], [0, 3], [1, 2], [2, 3]])

    def test_single_column_group_gets_all_four_sides(self):
        # 段6eh: 列・列グループの罫線は border-collapse: collapse でだけ描く（separate では無視。仕様の差分）。
        html = '<table style="border-collapse:collapse"><colgroup style="border:2px solid #f00"><col></colgroup><tr><td>a</td><td>b</td></tr></table>'
        self.assertEqual(sides(html), [[0, 1, 2, 3]])

    def test_column_own_border_wins_over_the_group_on_the_same_side(self):
        # 段6eh: 列・列グループの罫線は border-collapse: collapse でだけ描く（separate では無視。仕様の差分）。
        html = ('<table style="border-collapse:collapse"><colgroup style="border:2px solid #f00"><col style="border-top:3px solid #00f"><col></colgroup>'
                f"{self.BODY}</table>")
        top_lines = [line for b in borders(html) for line in b[4] if line[0] == 0]
        # 最初の行の上辺: 左の列は自身の 3px 青、右の列はグループの 2px 赤。
        self.assertEqual(sorted((line[1], line[3]) for line in top_lines), [(2, "#ff0000"), (3, "#0000ff")])

    def test_cell_own_border_wins_over_the_group(self):
        html = ('<table><colgroup style="border:2px solid #f00"><col><col></colgroup>'
                '<tr><td style="border-left:3px solid #000">a</td><td>b</td></tr></table>')
        got = [line for b in borders(html) for line in b[4] if line[0] == 3]
        self.assertEqual([line[3] for line in got], ["#000000"])

    def test_hidden_and_collapsed_parts_get_no_frame(self):
        # 段6eh: 列・列グループの罫線は border-collapse: collapse でだけ描く（separate では無視。仕様の差分）。
        hidden = f'<table style="border-collapse:collapse"><colgroup style="border:2px solid #f00;visibility:hidden"><col><col></colgroup>{self.BODY}</table>'
        self.assertEqual(borders(hidden), [])
        collapsed = ('<table style="border-collapse:collapse"><colgroup style="border:2px solid #f00;visibility:collapse"><col><col></colgroup>'
                     f'<col>{self.BODY}</table>')
        self.assertEqual(borders(collapsed), [])
        none = f'<table style="border-collapse:collapse"><colgroup style="border:2px solid #f00;display:none"><col><col></colgroup>{self.BODY}</table>'
        self.assertEqual(borders(none), [])
        # 詰めた行にも描かない。枠の上辺は残る最初の行へ移る。
        row = (f'<table style="border-collapse:collapse">{self.GROUP}<tr style="visibility:collapse"><td>a</td><td>b</td></tr>'
               '<tr><td>c</td><td>d</td></tr></table>')
        got = sorted(sorted(side for side, *_ in lines) for *_, lines in borders(row))
        self.assertEqual(got, [[0, 1, 2], [0, 2, 3]])
        hidden_cell = (f'<table style="border-collapse:collapse">{self.GROUP}<tr><td style="visibility:hidden">a</td><td>b</td></tr></table>')
        self.assertEqual(len(borders(hidden_cell)), 1)

    def test_first_column_collapsed_moves_the_left_edge(self):
        # 段6eh: 列・列グループの罫線は border-collapse: collapse でだけ描く（separate では無視。仕様の差分）。
        html = ('<table style="border-collapse:collapse"><colgroup style="border:2px solid #f00"><col style="visibility:collapse"><col><col></colgroup>'
                "<tr><td>a</td><td>b</td><td>c</td></tr></table>")
        got = sorted(sorted(side for side, *_ in lines) for *_, lines in borders(html))
        self.assertEqual(got, [[0, 1, 2], [0, 2, 3]])

    def test_css_column_group(self):
        # 段6eh: 列・列グループの罫線は border-collapse: collapse でだけ描く（separate では無視。仕様の差分）。
        html = ('<div style="display:table;border-collapse:collapse"><div style="display:table-column-group;border:2px solid #f00">'
                '<div style="display:table-column"></div><div style="display:table-column"></div></div>'
                '<div style="display:table-row"><div style="display:table-cell">a</div>'
                '<div style="display:table-cell">b</div></div></div>')
        got = sorted(sorted(side for side, *_ in lines) for *_, lines in borders(html))
        self.assertEqual(got, [[0, 1, 2], [0, 2, 3]])

    def test_group_background_still_paints_each_column(self):
        html = ('<table><colgroup style="background-color:#0f0"><col><col></colgroup>'
                "<tr><td>a</td><td>b</td></tr></table>")
        self.assertEqual(len(fills(html)), 2)
        self.assertEqual(borders(html), [])


class SupportsTests(unittest.TestCase):
    def test_supported_forms_are_true(self):
        for decl in ("border-collapse:collapse", "border:2px solid red", "table-layout:auto", "width:calc(100px + 60px)",
                     "background-color:#0f0"):
            self.assertTrue(supports_matches(f"({decl})"), decl)

    def test_unsupported_forms_are_false(self):
        for decl in ("border-collapse:weird", "table-layout:weird", "width:weird"):
            self.assertFalse(supports_matches(f"({decl})"), decl)

    def test_invalid_declarations_are_ignored_and_following_rules_apply(self):
        css = "table{border-collapse:weird;border-collapse:collapse;width:weird;width:240px}"
        html = f'<style>{css}</style><table><tr><td style="border:1px solid #000">a</td><td style="border:3px solid #000">b</td></tr></table>'
        self.assertEqual(sides(html), [[0, 2, 3], [0, 1, 2, 3]])
        self.assertEqual(at(spots(html), "b")[0] > 32, True)

    def test_container_style_query_for_collapse(self):
        css = ("div.o{container-type:inline-size;border-collapse:collapse} "
               "@container style(border-collapse:collapse){table{border-collapse:collapse}}")
        html = (f'<style>{css}</style><div class="o"><table><tr><td style="border:1px solid #000">a</td>'
                '<td style="border:3px solid #000">b</td></tr></table></div>')
        self.assertEqual(sides(html), [[0, 2, 3], [0, 1, 2, 3]])


if __name__ == "__main__":
    unittest.main()
