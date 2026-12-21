"""段6cq　grid/flex 残り補完2（列方向 flex 折り返しの列ごとの幅・align-content による列配置・wrap-reverse の列順・
列内の margin:auto、minmax(<長さ>, fit-content())、subgrid 行高共有の現行固定）。"""

import unittest

from kagami import layout, supports_matches
from test_stage6bj import at
from test_stage6co import coords, grid

LONG = " ".join(["aaaa"] * 13)


def column(style, items, base="height:60px;width:300px;align-items:flex-start"):
    cells = "".join(f'<div style="{i}">{n}</div>' for n, i in enumerate(items))
    return f'<div style="display:flex;flex-direction:column;flex-wrap:wrap;{base};{style}">{cells}</div><p>x</p>'


MIXED = ["width:40px;height:30px", "width:40px;height:30px", "width:80px;height:30px", "width:80px;height:30px"]


class ColumnWidthTests(unittest.TestCase):
    def test_each_column_has_its_own_width(self):
        # 1 列目（幅40）の実幅の直後から 2 列目が始まる（共通列幅 80 ではない）。
        self.assertEqual(coords(column("", MIXED)), [(0, 0), (0, 30), (40, 0), (40, 30), (0, 60)])

    def test_a_wider_first_column_pushes_the_second(self):
        items = ["width:80px;height:30px", "width:20px;height:30px", "width:40px;height:30px"]
        self.assertEqual(coords(column("", items)), [(0, 0), (0, 30), (80, 0), (0, 60)])

    def test_column_gap_is_added_between_the_actual_widths(self):
        self.assertEqual(coords(column("column-gap:10px", MIXED)), [(0, 0), (0, 30), (50, 0), (50, 30), (0, 60)])

    def test_align_items_uses_the_width_of_its_own_column(self):
        got = coords(column("", MIXED, "height:60px;width:300px;align-items:flex-end"))
        self.assertEqual(got, [(0, 0), (0, 30), (40, 0), (40, 30), (0, 60)])
        items = ["width:80px;height:30px", "width:20px;height:30px", "width:40px;height:30px"]
        got = coords(column("", items, "height:60px;width:300px;align-items:flex-end"))
        self.assertEqual(got, [(0, 0), (60, 30), (80, 0), (0, 60)])

    def test_a_single_column_is_unchanged(self):
        self.assertEqual(coords(column("", MIXED[:2], "height:100px;width:300px;align-items:flex-start")),
                         [(0, 0), (0, 30), (0, 100)])


class ColumnPlacementTests(unittest.TestCase):
    def test_align_content_places_the_columns(self):
        for value, expected in (("flex-end", [180, 180, 220, 220]), ("center", [90, 90, 130, 130]),
                                ("space-between", [0, 0, 220, 220])):
            with self.subTest(value=value):
                got = coords(column(f"align-content:{value}", MIXED))
                self.assertEqual([x for x, _ in got[:4]], expected)
                self.assertEqual([y for _, y in got[:4]], [0, 30, 0, 30])

    def test_align_content_space_around_and_evenly(self):
        self.assertEqual([x for x, _ in coords(column("align-content:space-around", MIXED))[:4]], [45, 45, 175, 175])
        self.assertEqual([x for x, _ in coords(column("align-content:space-evenly", MIXED))[:4]], [60, 60, 160, 160])

    def test_normal_and_start_keep_the_columns_at_the_start(self):
        # normal・flex-start は先頭寄せ。stretch は段6cs で列を広げるようになった（test_stage6cs）。
        for value in ("normal", "flex-start"):
            with self.subTest(value=value):
                self.assertEqual(coords(column(f"align-content:{value}", MIXED))[:4], [(0, 0), (0, 30), (40, 0), (40, 30)])

    def test_wrap_reverse_lines_the_columns_up_from_the_right(self):
        got = coords(column("flex-wrap:wrap-reverse", MIXED))
        self.assertEqual(got, [(260, 0), (260, 30), (180, 0), (180, 30), (0, 60)])

    def test_wrap_reverse_flips_align_content(self):
        got = coords(column("flex-wrap:wrap-reverse;align-content:flex-end", MIXED))
        self.assertEqual([x for x, _ in got[:4]], [80, 80, 0, 0])

    def test_margin_auto_inside_a_column(self):
        items = ["width:80px;height:30px", "width:20px;height:30px;margin-left:auto",
                 "width:20px;height:30px;margin:0 auto"]
        got = coords(column("", items, "height:100px;width:300px;align-items:flex-start"))
        self.assertEqual(got, [(0, 0), (60, 30), (30, 60), (0, 100)])

    def test_margin_auto_beats_the_default_stretch(self):
        # 既定の align-items: stretch でも、margin:auto の幅 auto アイテムは内容幅で中央に置く（nowrap と同じ）。
        html = ('<div style="display:flex;flex-direction:column;flex-wrap:wrap;height:100px;width:80px">'
                '<div style="width:80px;height:30px">a</div><div style="height:30px;margin:0 auto">bb</div></div><p>x</p>')
        nowrap = html.replace("flex-wrap:wrap;", "")
        self.assertEqual(coords(html)[1], coords(nowrap)[1])
        self.assertGreater(coords(html)[1][0], 0)

    def test_space_between_does_not_accumulate_rounding(self):
        # 幅 41px・幅 10px の列 3 つ: 最後の列の右端がコンテナ幅を超えない。
        cells = "".join(f'<div style="width:10px;height:30px;background:red">{i}</div>' for i in range(3))
        html = (f'<div style="display:flex;flex-direction:column;flex-wrap:wrap;height:30px;width:41px;'
                f'align-items:flex-start;align-content:space-between">{cells}</div><p>x</p>')
        xs = [x for x, _ in coords(html)[:3]]
        self.assertEqual(xs[0], 0)
        self.assertLessEqual(xs[2] + 10, 41)

    def test_column_widths_do_not_change_nowrap_columns(self):
        html = ('<div style="display:flex;flex-direction:column;height:100px;align-items:flex-start">'
                '<div style="width:40px;height:30px">a</div><div style="width:80px;height:30px">b</div></div><p>x</p>')
        self.assertEqual(coords(html), [(0, 0), (0, 30), (0, 100)])


class ProbeSideEffectTests(unittest.TestCase):
    def test_headings_and_anchors_are_registered_once_at_the_real_position(self):
        # 列の振り分けのための仮置きで、見出しを二重登録せず、アンカーを仮置きの位置に残さない。
        html = ('<div style="display:flex;flex-direction:column;flex-wrap:wrap;height:100px;width:300px;align-items:flex-start">'
                '<div style="width:80px;height:30px">a</div>'
                '<div style="width:80px;height:30px"><a id="tgt" href="#tgt">L</a><h2>H</h2></div></div><p>x</p>')
        anchors, headings = {}, []
        layout(html.encode(), 320, anchors=anchors, headings=headings)
        self.assertEqual(headings, [["h2", "H", 50]])
        self.assertEqual(anchors["tgt"], 30)


    def test_details_marker_survives_the_probe(self):
        # 仮置きで self.marked を消費せず、details の ▶ の印が nowrap と同じく出る。
        html = ('<div style="display:flex;flex-direction:column;{}height:100px;width:300px;align-items:flex-start">'
                '<div style="width:200px"><details><summary>sum</summary>body</details></div></div><p>x</p>')
        wrap = layout(html.format("flex-wrap:wrap;").encode(), 320)
        nowrap = layout(html.format("").encode(), 320)
        marks = lambda rows: [r.get("decoration") for r in rows if r.get("tag") == "summary"]
        self.assertEqual(marks(wrap), marks(nowrap))
        self.assertIn("▶", marks(wrap))


class MinmaxFitContentTests(unittest.TestCase):
    def cols(self, style):
        html = (f'<div style="display:grid;{style}"><div style="border:2px solid">{LONG}</div>'
                '<div style="border:2px solid">b</div></div><p>x</p>')
        return coords(html)

    def second_x(self, style):
        return self.cols(style)[-2][0]

    def test_it_is_between_the_lower_bound_and_fit_content(self):
        # 中身が上限より広い: fit-content(120px) の幅（枠 2px を含む）。
        self.assertEqual(self.second_x("grid-template-columns:minmax(50px, fit-content(120px)) 100px"), 122)
        self.assertEqual(self.second_x("grid-template-columns:minmax(50px, fit-content(120px)) 1fr"), 122)
        self.assertEqual(self.second_x("grid-template-columns:fit-content(120px) 100px"), 122)

    def test_a_lower_bound_above_the_limit_wins(self):
        self.assertEqual(self.second_x("grid-template-columns:minmax(150px, fit-content(120px)) 100px"), 152)

    def test_a_short_content_stays_at_the_lower_bound(self):
        a = coords(grid("grid-template-columns:minmax(50px, fit-content(120px)) 100px"))
        self.assertEqual(a[:2], [(2, 2), (52, 2)])

    def test_percent_lower_bound(self):
        a = coords(grid("grid-template-columns:minmax(10%, fit-content(30px)) 100px;width:400px"))
        self.assertEqual(a[:2], [(2, 2), (34, 2)])

    def test_rows(self):
        html = (f'<div style="display:grid;grid-template-columns:200px;grid-template-rows:minmax(30px, fit-content({{}}))">'
                f'<div style="border:2px solid">{LONG}</div><div style="border:2px solid">b</div></div><p>x</p>')
        self.assertEqual(coords(html.format("60px"))[-2], (2, 62))
        self.assertEqual(coords(html.format("10px"))[-2], (2, 32))

    def test_inline_grid(self):
        html = (f'<div style="display:inline-grid;grid-template-columns:minmax(50px, fit-content(120px)) 100px">'
                f'<div style="border:2px solid">{LONG}</div><div style="border:2px solid">b</div></div><p>x</p>')
        self.assertEqual(coords(html)[-2][0], 122)

    def test_invalid_forms_are_ignored(self):
        for bad in ("minmax(1fr, fit-content(60px))", "minmax(20px, fit-content(2fr))", "minmax(20px, fit-content())",
                    "minmax(min-content, fit-content(60px))"):
            with self.subTest(bad=bad):
                self.assertEqual(coords(grid(f"grid-template-columns:{bad} 100px"))[:2], [(2, 2), (2, 26)])

    def test_supports_matches_the_range(self):
        for cond, expected in [
            ("(grid-template-columns: minmax(50px, fit-content(120px)) 1fr)", True),
            ("(grid-template-columns: minmax(10%, fit-content(30px)))", True),
            ("(grid-template-rows: minmax(30px, fit-content(60px)))", True),
            ("(grid-template-columns: minmax(auto, fit-content(60px)))", True),
            ("(grid-template-columns: minmax(1fr, fit-content(60px)))", False),
            ("(grid-template-columns: minmax(20px, fit-content(2fr)))", False),
            ("(grid-template-columns: minmax(min-content, fit-content(60px)))", False),
        ]:
            with self.subTest(cond=cond):
                self.assertIs(supports_matches(cond), expected)


class SubgridTests(unittest.TestCase):
    def test_subgrid_rows_are_still_not_shared(self):
        # 現行維持（未対応）: subgrid の行高は親と共有しない（段6co と同じ代表ページ）。
        # 親の行 2 本に subgrid の 2 項目を載せたとき、a(30px)・b(50px) は親の行高に影響せず同じ行に並ぶ。
        html = ('<div style="display:grid;grid-template-columns:100px 100px;grid-template-rows:auto auto">'
                '<div style="grid-row:1 / span 2;grid-column:1 / 3;display:grid;grid-template-rows:subgrid;'
                'grid-template-columns:subgrid"><div style="height:30px">a</div><div style="height:50px">b</div></div>'
                '<div>c</div></div><p>x</p>')
        self.assertEqual(at(html), [("a", 0, 0), ("b", 100, 0), ("c", 0, 50), ("x", 0, 70)])


class UnchangedTests(unittest.TestCase):
    def test_row_flex_wrap_is_unchanged(self):
        cells = "".join(f'<div style="width:60px;height:20px">{i}</div>' for i in range(4))
        html = f'<div style="display:flex;flex-wrap:wrap;width:130px">{cells}</div><p>x</p>'
        self.assertEqual(coords(html), [(0, 0), (60, 0), (0, 20), (60, 20), (0, 40)])

    def test_uniform_column_wrap_matches_the_older_representative_case(self):
        cells = "".join(f'<div style="width:60px;height:50px;border:2px solid">{i}</div>' for i in range(6))
        html = f'<div style="display:flex;flex-direction:column;flex-wrap:wrap;height:120px;align-items:flex-start">{cells}</div><p>x</p>'
        self.assertEqual(coords(html), [(2, 2), (2, 56), (66, 2), (66, 56), (130, 2), (130, 56), (0, 120)])


if __name__ == "__main__":
    unittest.main()
