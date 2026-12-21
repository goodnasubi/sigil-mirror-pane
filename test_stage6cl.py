"""段6cl　aspect-ratio 残り補完（min-height / max-height の幅への移し・flex / grid アイテム・inline-block の % / calc() 幅）。"""

import unittest

from kagami import supports_matches
from test_stage6ck import B, at, box, outer, rows, spots

IB = "display:inline-block"
FLEX = f"display:flex;{B}"
GRID = f"display:grid;grid-template-columns:100px 100px;{B}"


def inline(style, body="a"):
    return f'<span style="{IB};{style};{B}">{body}</span>b'


def item(container, style, body="a"):
    return f'<div style="{container}"><div style="{style};{B}">{body}</div><div>b</div></div><p>x</p>'


class MinMaxHeightTests(unittest.TestCase):
    def test_min_height_widens_a_shrink_to_fit_inline_block(self):
        html = inline("aspect-ratio:2;min-height:60px")
        self.assertEqual(outer(html), [0, 0, 124, 64])
        self.assertEqual(at(html, "b"), (124, 0))

    def test_max_height_narrows_a_shrink_to_fit_inline_block(self):
        html = inline("aspect-ratio:2;max-height:20px", "aaaa")
        self.assertEqual(outer(html), [0, 0, 44, 24])
        self.assertEqual(at(html, "b"), (44, 0))

    def test_a_larger_natural_width_than_min_height_times_ratio_is_kept(self):
        html = inline("aspect-ratio:2;min-height:4px", "aaaa")
        self.assertEqual(outer(html), [0, 0, 68, 36])

    def test_border_box_applies_to_the_outer_size(self):
        html = inline("box-sizing:border-box;aspect-ratio:2;min-height:60px")
        self.assertEqual(outer(html), [0, 0, 120, 60])

    def test_min_height_wins_over_max_height(self):
        # min が max に優先する（CSS）。幅も高さも min 側に従い、比率が保たれる。
        self.assertEqual(outer(inline("aspect-ratio:2;min-height:60px;max-height:20px")), [0, 0, 124, 64])
        self.assertEqual(outer(box("min-height:300px;max-height:40px")), [0, 0, 320, 304])
        # 比率のない inline-block の高さも min が優先する（段6clで max 優先から改めた）。
        self.assertEqual(outer(inline("min-height:60px;max-height:20px")), [0, 0, 20, 64])

    def test_inline_flex_and_inline_grid_follow_the_same_rule(self):
        for display in ("inline-flex", "inline-grid"):
            html = f'<span style="display:{display};aspect-ratio:2;min-height:60px;{B}">a</span>b'
            self.assertEqual(outer(html), [0, 0, 124, 64], display)

    def test_a_percent_or_calc_min_height_moves_when_it_resolves_to_pixels(self):
        # 親の高さが確定していれば % も px に解決され、移しが効く。確定していなければ min-height 自体が効かない（現行）。
        for value in ("30%", "calc(30px + 30px)"):
            html = f'<div style="height:200px"><span style="{IB};aspect-ratio:2;min-height:{value};{B}">a</span></div>'
            self.assertEqual(outer(html), [0, 0, 124, 64], value)
        self.assertEqual(outer(inline("aspect-ratio:2;min-height:30%")), [0, 0, 20, 24])

    def test_a_percent_min_or_max_width_is_combined_with_the_move(self):
        # 段6cm で % / calc() の幅の min/max も移しに含めた（段6cl では移さなかった）。
        self.assertEqual(outer(inline("aspect-ratio:2;min-height:60px;min-width:10%")), [0, 0, 124, 64])
        self.assertEqual(outer(inline("aspect-ratio:2;min-height:60px;max-width:90%")), [0, 0, 124, 64])

    def test_an_explicit_min_or_max_width_still_counts(self):
        self.assertEqual(outer(inline("aspect-ratio:2;min-height:60px;min-width:200px"))[2], 204)
        # min が max より優先される（CSS）。
        self.assertEqual(outer(inline("aspect-ratio:2;min-height:60px;max-width:50px"))[2], 124)

    def test_a_block_keeps_filling_its_container(self):
        # ブロックは幅が収縮でなく親いっぱいのため、min-height / max-height は幅へ移さない（現行維持）。
        self.assertEqual(outer(box("aspect-ratio:2;min-height:300px")), [0, 0, 320, 304])
        self.assertEqual(outer(box("aspect-ratio:2;max-height:40px")), [0, 0, 320, 44])

    def test_a_fixed_width_or_height_keeps_the_previous_rule(self):
        self.assertEqual(outer(box("width:100px;aspect-ratio:2;min-height:100px")), [0, 0, 104, 104])
        self.assertEqual(outer(inline("height:50px;aspect-ratio:2;min-height:10px")), [0, 0, 104, 54])


class PercentWidthInlineBlockTests(unittest.TestCase):
    def test_percent_and_calc_widths(self):
        for style in ("width:50%", "width:calc(50% + 0px)"):
            html = inline(f"{style};aspect-ratio:2")
            self.assertEqual(outer(html), [0, 0, 164, 84], style)
            self.assertEqual(at(html, "b"), (164, 0), style)

    def test_percent_max_width(self):
        self.assertEqual(outer(inline("width:200px;max-width:25%;aspect-ratio:2")), [0, 0, 84, 44])

    def test_an_empty_box_keeps_its_height(self):
        html = f'<span style="{IB};width:50%;aspect-ratio:2;{B}"></span><p>x</p>'
        self.assertEqual(at(html, "x"), (0, 84))
        # 比率がなければ空の箱の高さは文字の行（枠の分だけ）。
        self.assertEqual(at(html.replace("aspect-ratio:2;", ""), "x"), (0, 4))


class FlexGridItemTests(unittest.TestCase):
    def test_flex_item_width_gives_height(self):
        self.assertEqual(at(item(FLEX, "width:80px;aspect-ratio:2"), "x"), (0, 48))
        self.assertEqual(at(item(FLEX, "width:calc(25% + 0px);aspect-ratio:2"), "x"), (0, 48))

    def test_flex_item_height_gives_width(self):
        html = item(FLEX, "height:40px;aspect-ratio:2")
        self.assertEqual(at(html, "x"), (0, 48))
        self.assertEqual(at(html, "b"), (86, 2))

    def test_column_flex_item(self):
        self.assertEqual(at(item(f"{FLEX};flex-direction:column", "width:80px;aspect-ratio:2"), "x"), (0, 68))

    def test_a_growing_flex_item_takes_its_height_from_the_stretched_width(self):
        # 伸長した幅から比率で高さを求める（現行の動作を固定）。
        self.assertEqual(at(item(FLEX, "flex:1;aspect-ratio:2"), "x"), (0, 156))

    def test_grid_item_in_a_track(self):
        self.assertEqual(at(item(GRID, "aspect-ratio:2"), "x"), (0, 56))
        self.assertEqual(at(item(GRID, "width:80px;aspect-ratio:2"), "x"), (0, 48))
        self.assertEqual(at(item(GRID, "height:30px;aspect-ratio:2"), "x"), (0, 38))

    def test_flex_and_grid_without_ratio_are_unchanged(self):
        self.assertEqual(at(item(FLEX, "width:80px"), "x"), (0, 28))
        self.assertEqual(at(item(GRID, "width:80px"), "x"), (0, 28))


class ReplacedElementTests(unittest.TestCase):
    def test_an_image_with_a_ratio_is_just_its_alt_text(self):
        # 画像は取得せず alt を行内の文字として表示するだけで、寸法の指定（比率を含む）は効かない（現行維持）。
        plain = spots('<img alt="alt"><p>x</p>')
        for style in ("aspect-ratio:2", "width:100px;aspect-ratio:auto 2", "aspect-ratio:auto 16/9;object-fit:cover"):
            self.assertEqual(spots(f'<img alt="alt" style="{style}"><p>x</p>'), plain, style)


class UnchangedTests(unittest.TestCase):
    def test_pages_without_the_new_combinations_are_unchanged(self):
        self.assertEqual(outer(inline("width:80px;aspect-ratio:2")), [0, 0, 84, 44])
        self.assertEqual(outer(inline("min-height:60px")), [0, 0, 20, 64])
        self.assertEqual(outer(inline("max-height:20px", "aaaa")), [0, 0, 68, 24])
        self.assertEqual(outer(box("width:160px;aspect-ratio:2")), [0, 0, 164, 84])


class SupportsTests(unittest.TestCase):
    def test_no_new_declarations(self):
        for decl in ("aspect-ratio:2", "min-height:60px", "max-height:20px"):
            self.assertTrue(supports_matches(f"({decl})"), decl)
        for decl in ("aspect-ratio:bogus", "min-height:bogus"):
            self.assertFalse(supports_matches(f"({decl})"), decl)

    def test_supports_selects_the_rule(self):
        css = ("@supports (aspect-ratio:2){.r{aspect-ratio:2;min-height:60px}} "
               "@supports (aspect-ratio:bogus){.r{height:200px}}")
        html = f'<style>{css}</style><span class="r" style="{IB};{B}">a</span>b'
        self.assertEqual(outer(html), [0, 0, 124, 64])

    def test_an_invalid_ratio_does_not_break_the_following_rule(self):
        self.assertEqual(outer(inline("aspect-ratio:bogus;min-height:60px")), [0, 0, 20, 64])


if __name__ == "__main__":
    unittest.main()
