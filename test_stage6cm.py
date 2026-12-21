"""段6cm　aspect-ratio 残り補完2（% / calc() の min/max-width 併用・inline-block 指定高さの max-height 切り詰め・stretch / flex-basis / grid 行高の現行固定）。"""

import unittest

from kagami import supports_matches
from test_stage6ck import B, at, box, outer, rows, spots
from test_stage6cl import FLEX, GRID, IB, inline, item


class PercentLimitTests(unittest.TestCase):
    def test_percent_min_width_is_combined_with_the_move(self):
        self.assertEqual(outer(inline("aspect-ratio:2;min-height:60px;min-width:10%")), [0, 0, 124, 64])
        self.assertEqual(outer(inline("aspect-ratio:2;min-height:60px;min-width:calc(10% + 0px)")), [0, 0, 124, 64])

    def test_percent_max_width_is_combined_with_the_move(self):
        self.assertEqual(outer(inline("aspect-ratio:2;min-height:60px;max-width:90%")), [0, 0, 124, 64])
        self.assertEqual(outer(inline("aspect-ratio:2;min-height:60px;max-width:calc(90% + 0px)")), [0, 0, 124, 64])

    def test_min_height_wins_over_a_smaller_percent_max_width(self):
        self.assertEqual(outer(inline("aspect-ratio:2;min-height:60px;max-width:30%")), [0, 0, 124, 64])
        self.assertEqual(outer(inline("aspect-ratio:2;min-height:60px;max-width:calc(30% + 0px)")), [0, 0, 124, 64])

    def test_a_larger_percent_min_width_wins(self):
        self.assertEqual(outer(inline("aspect-ratio:2;min-height:60px;min-width:80%")), [0, 0, 260, 132])

    def test_percent_min_over_max(self):
        self.assertEqual(outer(inline("aspect-ratio:2;min-height:60px;min-width:50%;max-width:20%")), [0, 0, 164, 84])


class MaxHeightClampTests(unittest.TestCase):
    def test_inline_block_height_is_clamped_by_max_height(self):
        self.assertEqual(outer(inline("height:50px;max-height:30px")), [0, 0, 20, 34])

    def test_with_a_ratio_the_width_follows_the_clamped_height(self):
        self.assertEqual(outer(inline("height:50px;aspect-ratio:2;max-height:30px")), [0, 0, 64, 34])

    def test_min_height_wins_over_max_height(self):
        self.assertEqual(outer(inline("height:10px;min-height:30px;max-height:20px")), [0, 0, 20, 34])

    def test_block_is_unchanged(self):
        self.assertEqual(outer(box("height:50px;max-height:30px")), [0, 0, 320, 34])

    def test_a_larger_max_height_changes_nothing(self):
        self.assertEqual(outer(inline("height:30px;max-height:50px")), [0, 0, 20, 34])


class PinnedCurrentBehaviourTests(unittest.TestCase):
    """未対応（stretch・flex-basis・grid の行高再計算）の現行挙動を固定する。"""

    def test_flex_stretch_wins_over_the_ratio_height(self):
        html = f'<div style="{FLEX}"><div style="width:80px;aspect-ratio:2;{B}">a</div><div style="height:80px">b</div></div><p>x</p>'
        self.assertEqual(at(html, "x")[1], 84)

    def test_flex_start_keeps_the_ratio_height(self):
        html = f'<div style="{FLEX};align-items:flex-start"><div style="width:80px;aspect-ratio:2;{B}">a</div><div style="height:80px">b</div></div><p>x</p>'
        self.assertEqual(at(html, "b")[0], 86)

    def test_flex_basis_behaves_like_width_for_a_ratio_item(self):
        a = f'<div style="{FLEX};align-items:flex-start"><div style="flex-basis:80px;aspect-ratio:2;{B}">a</div><div>b</div></div><p>x</p>'
        b = a.replace("flex-basis:80px", "width:80px")
        self.assertEqual(at(a, "b")[0], 86)
        self.assertEqual(at(a, "x")[1], 48)
        self.assertEqual((at(a, "b"), at(a, "x")), (at(b, "b"), at(b, "x")))

    def test_grid_auto_rows_follow_the_ratio(self):
        html = f'<div style="{GRID}"><div style="aspect-ratio:1;{B}">a</div><div>b</div></div><p>x</p>'
        self.assertEqual(outer(html), [2, 2, 102, 102])
        self.assertEqual(at(html, "x"), (0, 104))


class UnchangedAndSupportsTests(unittest.TestCase):
    def test_pages_without_the_combination_are_unchanged(self):
        self.assertEqual(outer(inline("aspect-ratio:2;min-height:60px")), [0, 0, 124, 64])
        self.assertEqual(outer(inline("min-width:10%")), [0, 0, 36, 24])
        self.assertEqual(outer(inline("height:30px")), [0, 0, 20, 34])

    def test_invalid_ratio_is_ignored(self):
        self.assertEqual(outer(inline("aspect-ratio:foo;min-height:60px")), [0, 0, 20, 64])

    def test_supports(self):
        self.assertTrue(supports_matches("(aspect-ratio: 2)"))
        self.assertFalse(supports_matches("(aspect-ratio: foo)"))


if __name__ == "__main__":
    unittest.main()
