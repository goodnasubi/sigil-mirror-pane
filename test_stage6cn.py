"""段6cn　aspect-ratio 残り補完3（flex-basis と比率・flex stretch・grid 自動行・% 幅の箱の現行固定）。"""

import unittest

from kagami import supports_matches
from test_stage6ck import B, at, box, outer, rows, spots
from test_stage6cl import FLEX, GRID, IB, inline


def flex(item, n=1, extra=";align-items:flex-start", sibling="<div>b</div>"):
    items = "".join(f'<div style="{item};{B}">a</div>' for _ in range(n))
    return f'<div style="{FLEX}{extra}">{items}{sibling}</div><p>x</p>'


def grid(item, extra=""):
    return f'<div style="{GRID}{extra}"><div style="{item};{B}">a</div><div>b</div></div><p>x</p>'


class FlexBasisTests(unittest.TestCase):
    def test_flex_basis_wins_over_width_for_the_ratio_height(self):
        # flex-basis があれば主軸は flex-basis で決まる（width ではない）。高さは配置後の幅から比率で求める。
        html = flex("flex-basis:200px;aspect-ratio:2;width:300px")
        self.assertEqual(outer(html), [2, 2, 206, 106])
        self.assertEqual(at(html, "x")[1], 108)
        self.assertEqual(outer(html), outer(flex("flex-basis:200px;aspect-ratio:2")))

    def test_flex_basis_with_shrink_uses_the_shrunk_width(self):
        html = flex("flex-basis:200px;flex-shrink:1;aspect-ratio:2", n=2)
        self.assertEqual(outer(html), [2, 2, 152, 79])
        self.assertEqual(at(html, "x")[1], 81)

    def test_flex_basis_with_grow_uses_the_grown_width(self):
        html = flex("flex-basis:100px;flex-grow:1;aspect-ratio:2;width:50px", n=2)
        self.assertEqual(outer(html), [2, 2, 152, 79])
        html = flex("flex:1;width:50px;aspect-ratio:2")
        self.assertEqual(outer(html), [2, 2, 302, 154])

    def test_flex_basis_px_percent_calc_match_width(self):
        for basis, width in (("80px", "80px"), ("25%", "25%"), ("calc(25% + 0px)", "calc(25% + 0px)")):
            a = flex(f"flex-basis:{basis};aspect-ratio:2")
            b = flex(f"width:{width};aspect-ratio:2")
            self.assertEqual((outer(a), at(a, "x")), (outer(b), at(b, "x")))

    def test_auto_basis_keeps_the_width_rule(self):
        html = flex("flex-basis:auto;width:80px;aspect-ratio:2")
        self.assertEqual(outer(html), [2, 2, 86, 46])

    def test_a_definite_height_keeps_its_height(self):
        self.assertEqual(outer(flex("flex-basis:200px;height:30px;aspect-ratio:2")), [2, 2, 206, 36])

    def test_outside_flex_the_declaration_is_inert(self):
        self.assertEqual(outer(inline("aspect-ratio:2;width:80px")), outer(inline("aspect-ratio:2;width:80px;flex-basis:200px")))


class OutsideFlexTests(unittest.TestCase):
    def test_flex_basis_does_not_change_a_grid_item(self):
        # flex 外では flex-basis は無効。grid アイテムで有無により高さが変わらない（レビュー指摘の対応）。
        for extra in ("min-width:120px", "max-width:40px", "padding:10px"):
            a = grid(f"width:80px;aspect-ratio:2;{extra}")
            b = grid(f"width:80px;aspect-ratio:2;{extra};flex-basis:200px")
            self.assertEqual((outer(a), at(a, "x")), (outer(b), at(b, "x")), extra)

    def test_flex_basis_does_not_change_a_block_or_absolute_box(self):
        for extra in ("", ";position:absolute"):
            a = box(f"width:80px;aspect-ratio:2{extra}")
            b = box(f"width:80px;aspect-ratio:2;flex-basis:200px{extra}")
            self.assertEqual(outer(a), outer(b))


class PinnedCurrentBehaviourTests(unittest.TestCase):
    """CSS の規則に照らして現行が妥当、または未対応の組み合わせの現行挙動を固定する。"""

    def test_stretch_wins_when_the_item_has_a_definite_width(self):
        # 幅が確定した flex アイテムの交差軸（高さ）が引き伸ばされると、比率の高さより stretch が優先される（CSS と同じ）。
        html = f'<div style="{FLEX}"><div style="width:80px;aspect-ratio:2;{B}">a</div><div style="height:80px">b</div></div><p>x</p>'
        self.assertEqual(at(html, "x")[1], 84)
        self.assertEqual(at(flex("width:80px;aspect-ratio:2", extra=""), "x")[1], 48)

    def test_flex_start_keeps_the_ratio_height(self):
        self.assertEqual(outer(flex("width:80px;aspect-ratio:2")), [2, 2, 86, 46])

    def test_column_flex_stretches_the_width_and_derives_the_height(self):
        html = f'<div style="display:flex;flex-direction:column;{B}"><div style="aspect-ratio:2;{B}">a</div><div>b</div></div><p>x</p>'
        self.assertEqual(outer(html), [2, 2, 318, 162])
        self.assertEqual(at(html, "x")[1], 184)

    def test_column_flex_basis_decides_the_height_when_stretched(self):
        # 段6cr: 幅が stretch で確定する列方向のアイテムは、比率の高さ（162）ではなく flex-basis から高さを決める（枠線 2px×2 を足して 66）。
        html = f'<div style="display:flex;flex-direction:column;{B}"><div style="flex-basis:60px;aspect-ratio:2;{B}">a</div><div>b</div></div><p>x</p>'
        self.assertEqual(outer(html), [2, 2, 318, 66])

    def test_grid_auto_rows_follow_the_stretched_width(self):
        html = grid("aspect-ratio:2")
        self.assertEqual(outer(html), [2, 2, 102, 54])
        self.assertEqual(at(html, "x")[1], 56)
        self.assertEqual(outer(grid("aspect-ratio:2", ";justify-items:start")), [2, 2, 22, 26])

    def test_grid_min_height_and_fixed_height(self):
        self.assertEqual(outer(grid("aspect-ratio:2;min-height:50px")), [2, 2, 102, 56])
        self.assertEqual(outer(grid("height:30px;aspect-ratio:2")), [2, 2, 66, 36])

    def test_a_percent_width_is_definite_so_min_height_does_not_move_into_it(self):
        # 幅が % で確定している箱では min-height は高さだけを押し上げる（CSS と同じ。幅は移さない）。
        self.assertEqual(outer(inline("width:20%;aspect-ratio:2;min-height:60px")), [0, 0, 68, 64])
        self.assertEqual(outer(inline("width:50%;aspect-ratio:2;min-height:60px")), [0, 0, 164, 84])
        self.assertEqual(outer(inline("width:20%;aspect-ratio:2;max-height:10px")), [0, 0, 68, 14])


class UnchangedAndSupportsTests(unittest.TestCase):
    def test_pages_without_ratio_are_unchanged(self):
        self.assertEqual(outer(flex("flex-basis:200px;width:300px")), [2, 2, 206, 26])
        self.assertEqual(outer(flex("flex-basis:80px")), [2, 2, 86, 26])

    def test_pages_without_flex_basis_are_unchanged(self):
        self.assertEqual(outer(flex("width:80px;aspect-ratio:2")), [2, 2, 86, 46])
        self.assertEqual(outer(inline("width:80px;aspect-ratio:2")), [0, 0, 84, 44])

    def test_supports(self):
        self.assertTrue(supports_matches("(aspect-ratio: 2)"))
        self.assertTrue(supports_matches("(flex-basis: 80px)"))
        self.assertFalse(supports_matches("(aspect-ratio: foo)"))

    def test_invalid_ratio_is_ignored_and_later_rules_apply(self):
        self.assertEqual(outer(flex("flex-basis:200px;aspect-ratio:foo;aspect-ratio:2")), [2, 2, 206, 106])
        self.assertEqual(outer(flex("flex-basis:200px;aspect-ratio:foo")), [2, 2, 206, 26])


if __name__ == "__main__":
    unittest.main()
