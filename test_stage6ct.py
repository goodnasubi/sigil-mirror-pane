"""段6ct　aspect-ratio 残り補完6（height の min-content / max-content / fit-content・border-box の列方向 flex-basis・
交差軸 min-height:auto・収縮幅の %・あふれ・grow の置き直しの現行固定）。"""

import unittest

from kagami import supports_matches
from test_stage6ck import outer, rows
from test_stage6cp import COLUMN, WRAP, flex
from test_stage6co import coords

START = "flex-direction:column;height:300px;align-items:flex-start"


def block(style):
    return f'<div style="width:100px;aspect-ratio:2;{style};border:1px solid">a</div><p>x</p>'


class HeightKeywordTests(unittest.TestCase):
    def test_a_content_height_does_not_use_the_ratio(self):
        # height: min-content / max-content / fit-content は内容の高さ（比率の 50px ではなく、行の高さ 20 + 枠 2）。
        for value in ("min-content", "max-content", "fit-content"):
            with self.subTest(value=value):
                self.assertEqual(outer(block(f"height:{value}")), [0, 0, 102, 22])

    def test_auto_and_the_plain_ratio_are_unchanged(self):
        self.assertEqual(outer(block("")), [0, 0, 102, 52])
        self.assertEqual(outer(block("height:auto")), [0, 0, 102, 52])

    def test_a_later_length_replaces_the_keyword(self):
        self.assertEqual(outer(block("height:min-content;height:80px")), [0, 0, 102, 82])
        self.assertEqual(outer(block("height:80px;height:min-content")), [0, 0, 102, 22])

    def test_the_keyword_follows_var_and_calc_winners(self):
        # height と内容キーワードの印は同じ値に持つので、var()・calc() の後勝ちにも追随する（比率の高さに戻る・内容の高さのまま）。
        self.assertEqual(outer(block("--h:min-content;height:var(--h)")), [0, 0, 102, 22])
        self.assertEqual(outer(block("height:80px;--h:min-content;height:var(--h)")), [0, 0, 102, 22])
        self.assertEqual(outer(block("height:min-content;height:calc(80px)")), [0, 0, 102, 82])
        self.assertEqual(outer(block("--h:80px;height:min-content;height:var(--h)")), [0, 0, 102, 82])
        auto = '<div style="aspect-ratio:2;border:1px solid;{}">a</div><p>x</p>'
        self.assertEqual(outer(auto.format("height:min-content;height:calc(80px)")), outer(auto.format("height:80px")))

    def test_min_and_max_height_keywords_change_nothing(self):
        for style in ("min-height:min-content", "min-height:max-content", "max-height:min-content", "max-height:max-content"):
            with self.subTest(style=style):
                self.assertEqual(outer(block(style)), [0, 0, 102, 52])

    def test_block_without_a_ratio_is_unchanged(self):
        plain = outer('<div style="border:2px solid"><p>a</p></div><p>x</p>')
        for style in ("height:min-content", "min-height:max-content", "max-height:max-content", "height:fit-content"):
            with self.subTest(style=style):
                self.assertEqual(outer(f'<div style="{style};border:2px solid"><p>a</p></div><p>x</p>'), plain)

    def test_a_flex_item_with_a_content_height_ignores_the_ratio(self):
        a = outer(flex("aspect-ratio:2;height:min-content;width:100px", COLUMN, 1))
        b = outer(flex("aspect-ratio:2;width:100px", COLUMN, 1))
        self.assertLess(a[3], b[3])

    def test_invalid_keywords_are_ignored(self):
        for style in ("height:content", "height:min-content2", "height:stretch"):
            with self.subTest(style=style):
                self.assertEqual(outer(block(style)), [0, 0, 102, 52])

    def test_supports(self):
        for cond, expected in [("(height: min-content)", True), ("(height: max-content)", True),
                               ("(height: fit-content)", True), ("(min-height: min-content)", True),
                               ("(max-height: max-content)", True), ("(height: content)", False),
                               ("(height: bogus)", False)]:
            with self.subTest(cond=cond):
                self.assertIs(supports_matches(cond), expected)

    def test_width_keywords_are_still_not_interpreted(self):
        # 未対応（現行維持）: width / min-width / max-width の min-content・max-content は宣言を無視する。
        self.assertEqual(outer('<div style="width:max-content;border:1px solid">a</div><p>x</p>')[2],
                         outer('<div style="border:1px solid">a</div><p>x</p>')[2])


class BorderBoxBasisTests(unittest.TestCase):
    def test_border_box_basis_is_the_outer_height(self):
        html = flex("box-sizing:border-box;flex-basis:80px", COLUMN)
        self.assertEqual(outer(html), [0, 0, 20, 80])
        self.assertEqual(coords(html), [(2, 2), (2, 82), (0, 300)])

    def test_content_box_basis_adds_the_border(self):
        html = flex("flex-basis:80px", COLUMN)
        self.assertEqual(outer(html), [0, 0, 20, 84])
        self.assertEqual(coords(html), [(2, 2), (2, 86), (0, 300)])

    def test_a_basis_below_the_content_keeps_the_content(self):
        self.assertEqual(outer(flex("box-sizing:border-box;flex-basis:10px", COLUMN)), [0, 0, 20, 24])

    def test_column_wrap_uses_the_outer_height_too(self):
        self.assertEqual(coords(flex("box-sizing:border-box;flex-basis:80px", WRAP, 4)),
                         [(2, 2), (2, 82), (22, 2), (22, 82), (0, 200)])

    def test_vertical_margins_are_added_outside_the_outer_height(self):
        # border-box の flex-basis は外寸（margin は含まない）: 80 + 上下 margin 10 ずつ → 次のアイテムは 12 + 80 + 20 の位置。
        item = "flex-basis:80px;margin:10px 0"
        self.assertEqual(coords(flex("box-sizing:border-box;" + item, COLUMN, 2)), [(2, 12), (2, 112), (0, 300)])
        self.assertEqual(coords(flex(item, COLUMN, 2)), [(2, 12), (2, 116), (0, 300)])
        self.assertEqual(coords(flex("box-sizing:border-box;" + item, WRAP, 2)), [(2, 12), (2, 112), (0, 200)])

    def test_a_ratio_item_keeps_its_margins_too(self):
        self.assertEqual(coords(flex("box-sizing:border-box;flex-basis:80px;aspect-ratio:2;margin:10px 0", COLUMN, 2)),
                         [(2, 12), (2, 112), (0, 300)])

    def test_grow_regrow_keeps_margins_out_of_the_ratio_width(self):
        # grow 後の置き直しでも、border-box＋比率の高さは margin を除いた外寸（スロット 200 − 20 = 180、幅 90）。
        html = ('<div style="display:flex;flex-direction:column;height:200px;align-items:flex-start">'
                '<div style="box-sizing:border-box;flex-basis:80px;aspect-ratio:0.5;flex-grow:1;'
                'border:2px solid;margin:10px 0">a</div></div>')
        self.assertEqual(outer(html), [0, 10, 90, 190])
        plain = html.replace("margin:10px 0", "margin:0")
        self.assertEqual(outer(plain), [0, 0, 100, 200])

    def test_the_ratio_case_is_unchanged(self):
        self.assertEqual(outer(flex("box-sizing:border-box;flex-basis:80px;aspect-ratio:2", COLUMN)), [0, 0, 160, 80])

    def test_row_direction_is_unchanged(self):
        html = flex("box-sizing:border-box;flex-basis:80px", "width:300px", 1)
        self.assertEqual(outer(html)[2], 84)


class PinnedTests(unittest.TestCase):
    def test_cross_axis_minimum_follows_the_content(self):
        # flex・grid アイテムは、指定した height より内容が高いと内容の高さまで伸びる（現行維持。min-height:auto の
        # 内容下限は既に効いている。ブロックも同じ扱い）。overflow が hidden ならスクロール可能として指定の高さのまま。
        item = '<div style="height:10px;border:1px solid{}"><p>a</p><p>b</p></div><p>x</p>'
        for host in ("display:flex", "display:flex;flex-direction:column", "display:grid"):
            with self.subTest(host=host):
                self.assertEqual(outer(f'<div style="{host}">' + item.format("") + "</div>")[3], 42)
        self.assertEqual(outer('<div style="display:flex">' + item.format(";overflow:hidden") + "</div>")[3], 12)

    def test_percent_limits_in_shrink_to_fit_follow_their_own_base(self):
        # 収縮幅コンテナの幅の計算は min-width / max-width の % を数えない（現行維持）。アイテムの配置では
        # コンテナの幅を基準に解決されるため、inline-flex とブロックの flex で結果が違う。
        st = START
        self.assertEqual(outer(flex("flex-basis:80px;aspect-ratio:2;max-width:10%", "display:inline-flex;" + st, 1)), [0, 0, 20, 84])
        self.assertEqual(outer(flex("flex-basis:80px;aspect-ratio:2;max-width:10%", "display:flex;" + st, 1)), [0, 0, 36, 84])
        self.assertEqual(outer(flex("flex-basis:80px;aspect-ratio:2;min-width:90%", "display:inline-flex;" + st, 1)), [0, 0, 164, 84])

    def test_a_column_shorter_than_its_items_grows(self):
        # コンテナ高さ不足時のあふれは、従来どおりコンテナが内容に合わせて伸びる（CSS ではあふれるだけ。現行維持）。
        st = "flex-direction:column;height:100px;border:1px solid"
        html = flex("flex-basis:200px", st, 2)
        self.assertEqual(rows(html)[0]["borders"][-1][:4], [0, 0, 320, 410])

    def test_grow_regrow_keeps_text_wrapping_stable(self):
        html = flex("flex-basis:80px;aspect-ratio:2;flex-grow:1", START, 1).replace(">0<", ">aaa bbb ccc ddd eee fff ggg hhh<")
        self.assertEqual(outer(html), [0, 0, 320, 300])
        self.assertEqual(coords(html), [(2, 2), (2, 22), (0, 300)])


class UnchangedTests(unittest.TestCase):
    def test_pages_without_the_new_forms_are_unchanged(self):
        self.assertEqual(outer(flex("flex-basis:80px;aspect-ratio:2;flex-grow:1", COLUMN)), [0, 0, 296, 150])
        self.assertEqual(outer(flex("flex-basis:60px;aspect-ratio:2", "flex-direction:column;height:300px;width:200px")),
                         [0, 0, 200, 64])
        self.assertEqual(coords(flex("flex-basis:80px;aspect-ratio:2", WRAP, 4)), [(2, 2), (2, 86), (166, 2), (166, 86), (0, 200)])


if __name__ == "__main__":
    unittest.main()
