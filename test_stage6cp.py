"""段6cp　aspect-ratio 残り補完4（列方向 flex-basis と比率・折り返しとの組み合わせ・min-content 系の現行固定）。"""

import unittest

from kagami import supports_matches
from test_stage6ck import outer, rows
from test_stage6co import coords

COLUMN = "flex-direction:column;height:300px;align-items:flex-start"
WRAP = "flex-direction:column;flex-wrap:wrap;height:200px;align-items:flex-start"
ROW_WRAP = "flex-wrap:wrap;align-items:flex-start;width:300px"


def flex(item, style, n=2):
    cells = "".join(f'<div style="{item};border:2px solid">{i}</div>' for i in range(n))
    return f'<div style="display:flex;{style}">{cells}</div><p>x</p>'


class ColumnFlexBasisTests(unittest.TestCase):
    def test_basis_is_the_content_height(self):
        # 列方向の flex-basis は内容の高さ（枠線・padding は外側に足す）。
        html = flex("flex-basis:80px", COLUMN)
        self.assertEqual(outer(html), [0, 0, 20, 84])
        self.assertEqual(coords(html), [(2, 2), (2, 86), (0, 300)])

    def test_basis_with_a_ratio_gives_the_width(self):
        html = flex("flex-basis:80px;aspect-ratio:2", COLUMN)
        self.assertEqual(outer(html), [0, 0, 164, 84])
        self.assertEqual(coords(html), [(2, 2), (2, 86), (0, 300)])

    def test_border_box_uses_the_outer_size(self):
        html = flex("box-sizing:border-box;flex-basis:80px;aspect-ratio:2", COLUMN)
        self.assertEqual(outer(html), [0, 0, 160, 80])

    def test_percent_basis_resolves_against_the_container_height(self):
        html = flex("flex-basis:25%;aspect-ratio:2", COLUMN)
        self.assertEqual(outer(html), [0, 0, 154, 79])

    def test_a_definite_width_keeps_its_width(self):
        self.assertEqual(outer(flex("flex-basis:80px;width:100px;aspect-ratio:2", COLUMN)), [0, 0, 104, 84])

    def test_stretch_keeps_the_ratio_height(self):
        # 幅が stretch で確定するときは比率の高さを使う（flex-basis による高さの確定は行わない。未対応・現行維持）。
        self.assertEqual(outer(flex("flex-basis:80px;aspect-ratio:2;align-self:stretch", COLUMN)), [0, 0, 320, 162])

    def test_without_a_ratio_the_basis_is_a_lower_bound(self):
        html = flex("flex-basis:20px;height:50px", COLUMN)
        self.assertEqual(outer(html), [0, 0, 20, 54])
        self.assertEqual(coords(html), [(2, 2), (2, 56), (0, 300)])


class ShrinkToFitAndLimitsTests(unittest.TestCase):
    def test_shrink_to_fit_column_flex_uses_basis_times_ratio(self):
        # inline-flex・float・絶対配置の列 flex でも、ブロックの flex と同じ幅になる。
        for host in ("display:inline-flex", "display:flex;float:left", "display:flex;position:absolute"):
            with self.subTest(host=host):
                st = host + ";flex-direction:column;height:300px;align-items:flex-start"
                self.assertEqual(outer(flex("flex-basis:80px;aspect-ratio:2", st)), [0, 0, 164, 84])
        st = "display:inline-flex;flex-direction:column;height:300px;align-items:flex-start"
        self.assertEqual(outer(flex("box-sizing:border-box;flex-basis:80px;aspect-ratio:2", st)), [0, 0, 160, 80])
        self.assertEqual(outer(flex("flex-basis:25%;aspect-ratio:2", st)), [0, 0, 154, 79])

    def test_shrink_to_fit_widths_do_not_count_min_and_max_width(self):
        # 収縮幅コンテナの幅の計算は min-width / max-width の clamp を数えない（既存の height 経路と同じ。未対応・現行維持）。
        inline = "display:inline-flex;flex-direction:column;height:300px;align-items:flex-start"
        block = inline.replace("display:inline-flex", "display:flex")
        self.assertEqual(outer(flex("flex-basis:80px;aspect-ratio:2;min-width:200px", block, 1)), [0, 0, 204, 104])
        self.assertEqual(outer(flex("flex-basis:80px;aspect-ratio:2;min-width:200px", inline, 1)), [0, 0, 164, 84])
        self.assertEqual(outer(flex("flex-basis:0px;aspect-ratio:2", block, 1)), [0, 0, 5, 24])
        self.assertEqual(outer(flex("flex-basis:0px;aspect-ratio:2", inline, 1)), [0, 0, 1, 24])

    def test_container_width_ignores_max_width_and_min_width_in_every_shrink_path(self):
        # コンテナ（枠線 1px）の矩形。収縮幅の 3 経路（inline-flex・float・絶対配置）は同じ幅 166 になり、
        # アイテムの max-width（アイテムは 104）も min-width も数えない。ブロックの flex はコンテナ幅（320）を使う。
        def container(host, item):
            st = host + ";flex-direction:column;height:300px;align-items:flex-start;border:1px solid"
            return rows(flex(item, st, 1))[0]["borders"][1][:4]
        for host in ("display:inline-flex", "display:flex;float:left", "display:flex;position:absolute"):
            for item in ("flex-basis:80px;aspect-ratio:2;max-width:100px", "flex-basis:80px;aspect-ratio:2;min-width:200px"):
                with self.subTest(host=host, item=item):
                    self.assertEqual(container(host, item), [0, 0, 166, 302])
        self.assertEqual(container("display:flex", "flex-basis:80px;aspect-ratio:2;max-width:100px"), [0, 0, 320, 302])

    def test_float_and_absolute_do_not_count_min_width_either(self):
        for host in ("display:flex;float:left", "display:flex;position:absolute"):
            with self.subTest(host=host):
                st = host + ";flex-direction:column;height:300px;align-items:flex-start"
                self.assertEqual(outer(flex("flex-basis:80px;aspect-ratio:2;min-width:200px", st, 1)), [0, 0, 164, 84])
                self.assertEqual(outer(flex("flex-basis:0px;aspect-ratio:2", st, 1)), [0, 0, 1, 24])

    def test_border_box_without_a_ratio_is_treated_as_content_box(self):
        # 比率のない列方向 flex-basis は box-sizing によらず内容の高さ（枠線は外側）。未対応・現行維持。
        html = flex("box-sizing:border-box;flex-basis:80px", COLUMN)
        self.assertEqual(outer(html), [0, 0, 20, 84])
        self.assertEqual(coords(html), [(2, 2), (2, 86), (0, 300)])

    def test_grow_does_not_follow_the_ratio_in_a_column(self):
        # 列方向で flex-grow により伸びた高さに、比率の幅は追随しない（未対応・現行維持。行方向は幅に追随する）。
        html = flex("flex-basis:80px;aspect-ratio:2;flex-grow:1", COLUMN)
        self.assertEqual(outer(html), [0, 0, 164, 150])
        self.assertEqual(coords(html), [(2, 2), (2, 152), (0, 300)])


class WrapCombinationTests(unittest.TestCase):
    def test_column_wrap_with_basis_and_ratio(self):
        html = flex("flex-basis:80px;aspect-ratio:2", WRAP, 4)
        self.assertEqual(coords(html), [(2, 2), (2, 86), (166, 2), (166, 86), (0, 200)])

    def test_column_wrap_with_basis_only(self):
        self.assertEqual(coords(flex("flex-basis:80px", WRAP, 4)), [(2, 2), (2, 86), (22, 2), (22, 86), (0, 200)])

    def test_column_wrap_with_a_definite_width_and_ratio(self):
        self.assertEqual(coords(flex("flex-basis:80px;width:50px;aspect-ratio:2", WRAP, 4)),
                         [(2, 2), (2, 86), (56, 2), (56, 86), (0, 200)])

    def test_row_wrap_basis_acts_like_width(self):
        a = flex("flex-basis:100px;aspect-ratio:2", ROW_WRAP, 4)
        b = flex("width:100px;aspect-ratio:2", ROW_WRAP, 4)
        self.assertEqual(coords(a), coords(b))
        self.assertEqual(coords(a), [(2, 2), (106, 2), (2, 56), (106, 56), (0, 108)])

    def test_row_wrap_with_grow_uses_the_grown_width(self):
        html = flex("flex-basis:100px;aspect-ratio:2;flex-grow:1", ROW_WRAP, 4)
        self.assertEqual(outer(html), [0, 0, 150, 77])
        self.assertEqual(coords(html), [(2, 2), (152, 2), (2, 79), (152, 79), (0, 154)])


class MinContentTests(unittest.TestCase):
    """min-content / max-content の min-height・height は解釈しない（現行維持）。ブロックでは内容の高さと同じ結果になる。"""

    def test_keywords_leave_the_block_unchanged(self):
        plain = outer('<div style="border:2px solid"><p>a</p></div><p>x</p>')
        for style in ("min-height:min-content", "min-height:max-content", "height:min-content",
                      "min-width:min-content", "max-height:min-content"):
            with self.subTest(style=style):
                self.assertEqual(outer(f'<div style="{style};border:2px solid"><p>a</p></div><p>x</p>'), plain)
        self.assertEqual(plain, [0, 0, 320, 24])


class UnchangedTests(unittest.TestCase):
    def test_row_flex_basis_is_unchanged(self):
        html = flex("flex-basis:80px;aspect-ratio:2", "align-items:flex-start", 2)
        self.assertEqual(outer(html), [0, 0, 84, 44])
        self.assertEqual(coords(html)[:2], [(2, 2), (86, 2)])

    def test_column_flex_without_basis_is_unchanged(self):
        html = flex("width:100px;aspect-ratio:2", COLUMN)
        self.assertEqual(outer(html), [0, 0, 104, 54])
        self.assertEqual(coords(html), [(2, 2), (2, 56), (0, 300)])

    def test_plain_column_basis_without_borders_is_unchanged(self):
        html = ('<div style="display:flex;flex-direction:column;height:300px"><div style="flex-basis:100px">A</div>'
                '<div>B</div></div>')
        from test_stage6bj import at
        self.assertEqual([y for _, _, y in at(html)], [0, 100])


class SupportsTests(unittest.TestCase):
    def test_supports_matches_the_supported_range(self):
        for cond, expected in [
            ("(flex-basis: 80px)", True),
            ("(flex-basis: 25%)", True),
            ("(aspect-ratio: 2)", True),
            ("(aspect-ratio: foo)", False),
            ("(min-height: min-content)", False),
        ]:
            with self.subTest(cond=cond):
                self.assertIs(supports_matches(cond), expected)


if __name__ == "__main__":
    unittest.main()
