"""段6cr　aspect-ratio 残り補完5（列方向 stretch 時の flex-basis 高さ・flex-grow への比率幅の追随・収縮幅の min/max-width・
内在寸法キーワードと交差軸の下限の現行固定）。"""

import unittest

from kagami import supports_matches
from test_stage6ck import outer, rows
from test_stage6cp import COLUMN, flex
from test_stage6co import coords

WIDE = "flex-direction:column;height:300px;width:200px"
START = "flex-direction:column;height:300px;align-items:flex-start"


class StretchBasisHeightTests(unittest.TestCase):
    def one(self, item, style=WIDE, n=1):
        cells = "".join(f'<div style="{item}">{i}</div>' for i in range(n))
        return f'<div style="display:flex;{style}">{cells}</div><p>x</p>'

    def test_stretch_item_takes_its_height_from_the_basis(self):
        # 幅 200px の列 flex で flex-basis:60px; aspect-ratio:2 は、高さ 60px（比率の 100px ではない）。
        html = self.one("flex-basis:60px;aspect-ratio:2;border:1px solid")
        self.assertEqual(outer(html), [0, 0, 200, 62])
        self.assertEqual(coords(html)[-1], (0, 300))

    def test_explicit_stretch_and_default_are_the_same(self):
        a = outer(self.one("flex-basis:60px;aspect-ratio:2;border:1px solid"))
        b = outer(self.one("flex-basis:60px;aspect-ratio:2;border:1px solid;align-self:stretch"))
        self.assertEqual(a, b)

    def test_a_taller_content_keeps_its_height(self):
        html = self.one("flex-basis:20px;aspect-ratio:2;border:1px solid", n=1).replace(">0<", "><p>a</p><p>b</p><p>c</p><")
        self.assertGreater(outer(html)[3], 22)

    def test_border_box_basis_is_the_outer_height(self):
        html = self.one("flex-basis:60px;aspect-ratio:2;box-sizing:border-box;border:1px solid")
        self.assertEqual(outer(html), [0, 0, 200, 60])

    def test_a_definite_height_or_width_is_unchanged(self):
        self.assertEqual(outer(self.one("flex-basis:60px;aspect-ratio:2;height:30px;border:1px solid"))[3], 32)
        self.assertEqual(outer(self.one("flex-basis:60px;aspect-ratio:2;width:100px;border:1px solid"))[2], 102)

    def test_without_a_basis_the_ratio_height_is_kept(self):
        self.assertEqual(outer(self.one("aspect-ratio:2;border:1px solid"))[3], 101)

    def test_column_wrap_uses_the_same_rule(self):
        cells = "".join(f'<div style="flex-basis:60px;aspect-ratio:2;border:1px solid">{i}</div>' for i in range(2))
        html = f'<div style="display:flex;flex-direction:column;flex-wrap:wrap;height:200px;width:200px">{cells}</div><p>x</p>'
        self.assertEqual(outer(html)[3], 62)


class GrowFollowTests(unittest.TestCase):
    def test_width_follows_the_grown_height(self):
        html = flex("flex-basis:80px;aspect-ratio:2;flex-grow:1", COLUMN)
        self.assertEqual(outer(html), [0, 0, 296, 150])

    def test_border_box_follows_the_outer_height(self):
        self.assertEqual(outer(flex("flex-basis:80px;aspect-ratio:2;flex-grow:1;box-sizing:border-box", COLUMN)),
                         [0, 0, 300, 150])

    def test_max_width_clamps_the_followed_width(self):
        self.assertEqual(outer(flex("flex-basis:80px;aspect-ratio:2;flex-grow:1;max-width:100px", COLUMN)), [0, 0, 104, 150])

    def test_without_grow_the_width_stays(self):
        self.assertEqual(outer(flex("flex-basis:80px;aspect-ratio:2", COLUMN)), [0, 0, 164, 84])

    def test_stretch_items_are_not_followed(self):
        # 幅が stretch で確定するアイテムは、幅を比率から決めない。
        st = "flex-direction:column;height:300px"
        self.assertEqual(outer(flex("flex-basis:80px;aspect-ratio:2;flex-grow:1", st))[2], 320)



class ShrinkClampTests(unittest.TestCase):
    def test_min_and_max_width_count_in_the_shrink_to_fit_widths(self):
        for host in ("display:inline-flex", "display:flex;float:left", "display:flex;position:absolute"):
            with self.subTest(host=host):
                st = host + ";" + START
                self.assertEqual(outer(flex("flex-basis:80px;aspect-ratio:2;min-width:200px", st, 1)), [0, 0, 204, 104])
                self.assertEqual(outer(flex("flex-basis:80px;aspect-ratio:2;max-width:100px", st, 1)), [0, 0, 104, 84])

    def test_it_matches_the_block_flex(self):
        for item in ("flex-basis:80px;aspect-ratio:2;min-width:200px", "flex-basis:80px;aspect-ratio:2;max-width:100px"):
            with self.subTest(item=item):
                self.assertEqual(outer(flex(item, "display:inline-flex;" + START, 1)),
                                 outer(flex(item, "display:flex;" + START, 1)))

    def test_without_limits_the_width_is_unchanged(self):
        self.assertEqual(outer(flex("flex-basis:80px;aspect-ratio:2", "display:inline-flex;" + START, 1)), [0, 0, 164, 84])



class KeywordTests(unittest.TestCase):
    def test_intrinsic_keywords_are_still_ignored(self):
        # 未対応（現行維持）: min-height / height の min-content・max-content は宣言を無視し、内容の高さのまま。
        plain = outer('<div style="border:2px solid"><p>a</p></div><p>x</p>')
        for style in ("min-height:min-content", "min-height:max-content", "height:min-content", "max-height:max-content"):
            with self.subTest(style=style):
                self.assertEqual(outer(f'<div style="{style};border:2px solid"><p>a</p></div><p>x</p>'), plain)


class SupportsTests(unittest.TestCase):
    def test_supports_is_unchanged(self):
        for cond, expected in [("(aspect-ratio: 2)", True), ("(flex-basis: 60px)", True), ("(aspect-ratio: bogus)", False),
                               ("(min-height: min-content)", False)]:
            with self.subTest(cond=cond):
                self.assertIs(supports_matches(cond), expected)


class UnchangedTests(unittest.TestCase):
    def test_row_flex_ratio_and_basis_are_unchanged(self):
        html = ('<div style="display:flex;width:300px"><div style="flex-basis:100px;aspect-ratio:2;border:1px solid">a</div></div><p>x</p>')
        self.assertEqual(outer(html), [0, 0, 102, 52])

    def test_a_block_with_a_ratio_is_unchanged(self):
        self.assertEqual(outer('<div style="width:100px;aspect-ratio:2;border:1px solid">a</div><p>x</p>'), [0, 0, 102, 52])

    def test_column_flex_without_a_ratio_is_unchanged(self):
        html = flex("flex-basis:80px", COLUMN)
        self.assertEqual(outer(html), [0, 0, 20, 84])


if __name__ == "__main__":
    unittest.main()
