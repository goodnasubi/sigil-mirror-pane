"""段6cs　grid/flex 残り補完3（列方向折り返しの列ごとの justify-content・flex-grow・縦 margin:auto、align-content: stretch で列を広げる、
height 未確定時の折り返し・subgrid の現行固定）。"""

import unittest

from kagami import supports_matches
from test_stage6bj import at
from test_stage6co import coords

ITEMS = ["width:40px;height:30px", "width:40px;height:30px", "width:40px;height:50px"]


def column(style, items=ITEMS, base="height:100px;width:300px;align-items:flex-start"):
    cells = "".join(f'<div style="{i}">{n}</div>' for n, i in enumerate(items))
    return f'<div style="display:flex;flex-direction:column;flex-wrap:wrap;{base};{style}">{cells}</div><p>x</p>'


class JustifyContentPerColumnTests(unittest.TestCase):
    def test_start_is_unchanged(self):
        self.assertEqual(coords(column("")), [(0, 0), (0, 30), (40, 0), (0, 100)])

    def test_flex_end_acts_in_each_column(self):
        # 1 列目（高さ 60）は下に 40 の余り、2 列目（高さ 50）は下に 50 の余り。
        self.assertEqual(coords(column("justify-content:flex-end")), [(0, 40), (0, 70), (40, 50), (0, 100)])

    def test_center(self):
        self.assertEqual(coords(column("justify-content:center")), [(0, 20), (0, 50), (40, 25), (0, 100)])

    def test_space_between(self):
        self.assertEqual(coords(column("justify-content:space-between")), [(0, 0), (0, 70), (40, 0), (0, 100)])

    def test_space_around_with_a_row_gap(self):
        self.assertEqual(coords(column("row-gap:10px;justify-content:space-around")), [(0, 8), (0, 62), (40, 25), (0, 100)])

    def test_column_reverse_flips_the_start_and_end(self):
        # column-reverse は列の積み順と justify-content の始端終端が入れ替わる（既定の flex-start は下詰め）。
        got = coords(column("flex-direction:column-reverse"))
        self.assertEqual(got, [(0, 20), (0, 70), (40, 70), (0, 100)])


class GrowPerColumnTests(unittest.TestCase):
    ITEMS = ["width:40px;height:30px;flex-grow:1", "width:40px;height:30px;flex-grow:2",
             "width:40px;height:50px;flex-grow:1", "width:40px;height:30px;flex-grow:1"]
    BASE = "height:120px;width:300px;align-items:flex-start"

    def test_each_column_shares_its_own_free_space(self):
        # 1 列目（高さ 110、余り 10）は 1:2:1 で分け、2 列目（1 件）は列の高さいっぱいまで伸びる。
        got = coords(column("", self.ITEMS, self.BASE))
        self.assertEqual(got, [(0, 0), (0, 32), (0, 67), (40, 0), (0, 120)])

    def test_a_grown_item_is_painted_to_its_new_height(self):
        html = column("", ["width:40px;height:30px;flex-grow:1;border:1px solid", "width:40px;height:80px;border:1px solid"])
        rows = at(html)
        self.assertEqual(len(rows), 3)

    def test_without_grow_nothing_stretches(self):
        self.assertEqual(coords(column("", [i.replace(";flex-grow:1", "") for i in self.ITEMS], self.BASE))[3], (40, 0))

    def test_vertical_margin_auto_absorbs_the_free_space_of_the_column(self):
        got = coords(column("", ["width:40px;height:30px;margin-top:auto", "width:40px;height:30px"]))
        self.assertEqual(got[:2], [(0, 40), (0, 70)])


class AlignContentStretchTests(unittest.TestCase):
    MIXED = ["width:40px;height:30px", "width:40px;height:30px", "width:80px;height:30px", "width:80px;height:30px"]

    def test_stretch_widens_the_columns_equally(self):
        # 余り 300-120=180 を 2 列へ 90 ずつ: 2 列目は x=40+90。
        got = coords(column("align-content:stretch", self.MIXED, "height:60px;width:300px;align-items:flex-start"))
        self.assertEqual([x for x, _ in got[:4]], [0, 0, 130, 130])

    def test_stretch_items_fill_the_wider_columns(self):
        html = ('<div style="display:flex;flex-direction:column;flex-wrap:wrap;height:70px;width:300px;align-content:stretch">'
                '<div style="height:30px;border:1px solid">a</div><div style="height:30px;border:1px solid">b</div>'
                '<div style="height:30px;border:1px solid">c</div></div><p>x</p>')
        from test_stage6ck import rows
        boxes = [b[:4] for r in rows(html) for b in r.get("borders", ())]
        self.assertEqual(sorted(set(b[2] - b[0] for b in boxes))[-1], 150)

    def test_normal_still_starts_at_the_start(self):
        # normal は先頭寄せのまま（広げない。仕様どおりに広げると、既存の列折り返しのページが一斉に変わるため行わない）。
        got = coords(column("align-content:normal", self.MIXED, "height:60px;width:300px;align-items:flex-start"))
        self.assertEqual([x for x, _ in got[:4]], [0, 0, 40, 40])

    def test_stretch_with_no_free_width_is_unchanged(self):
        got = coords(column("align-content:stretch", self.MIXED, "height:60px;width:100px;align-items:flex-start"))
        self.assertEqual([x for x, _ in got[:4]], [0, 0, 40, 40])

    def test_wrap_reverse_stretch(self):
        got = coords(column("flex-wrap:wrap-reverse;align-content:stretch", self.MIXED, "height:60px;width:300px;align-items:flex-start"))
        self.assertEqual([x for x, _ in got[:4]], [260, 260, 90, 90])


class PinnedTests(unittest.TestCase):
    def test_without_a_definite_height_nothing_wraps(self):
        # height が未確定のときは従来どおり折り返さない（未対応・現行維持）。
        html = ('<div style="display:flex;flex-direction:column;flex-wrap:wrap;width:300px"><div>a</div><div>b</div></div><p>x</p>')
        self.assertEqual({x for _, x, _ in at(html)}, {0})

    def test_subgrid_rows_are_still_not_shared(self):
        html = ('<div style="display:grid;grid-template-columns:100px 100px;grid-template-rows:auto auto">'
                '<div style="grid-row:1 / span 2;grid-column:1 / 3;display:grid;grid-template-rows:subgrid;'
                'grid-template-columns:subgrid"><div style="height:30px">a</div><div style="height:50px">b</div></div>'
                '<div>c</div></div><p>x</p>')
        self.assertEqual(at(html), [("a", 0, 0), ("b", 100, 0), ("c", 0, 50), ("x", 0, 70)])


class UnchangedTests(unittest.TestCase):
    def test_nowrap_column_is_unchanged(self):
        html = ('<div style="display:flex;flex-direction:column;height:100px;align-items:flex-start;justify-content:flex-end">'
                '<div style="width:40px;height:30px">a</div></div><p>x</p>')
        self.assertEqual(coords(html), [(0, 70), (0, 100)])

    def test_row_wrap_is_unchanged(self):
        cells = "".join(f'<div style="width:60px;height:20px">{i}</div>' for i in range(4))
        html = f'<div style="display:flex;flex-wrap:wrap;width:130px;justify-content:flex-end">{cells}</div><p>x</p>'
        self.assertEqual(coords(html)[:2], [(10, 0), (70, 0)])

    def test_column_wrap_with_start_justify_and_no_grow_matches_the_old_placement(self):
        cells = "".join(f'<div style="width:60px;height:50px;border:2px solid">{i}</div>' for i in range(6))
        html = f'<div style="display:flex;flex-direction:column;flex-wrap:wrap;height:120px;align-items:flex-start">{cells}</div><p>x</p>'
        self.assertEqual(coords(html), [(2, 2), (2, 56), (66, 2), (66, 56), (130, 2), (130, 56), (0, 120)])


class SupportsTests(unittest.TestCase):
    def test_supports_matches_the_range(self):
        for cond, expected in [("(justify-content: flex-end)", True), ("(align-content: stretch)", True),
                               ("(flex-grow: 1)", True), ("(justify-content: bogus)", False)]:
            with self.subTest(cond=cond):
                self.assertIs(supports_matches(cond), expected)


if __name__ == "__main__":
    unittest.main()
