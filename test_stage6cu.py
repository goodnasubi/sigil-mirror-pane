"""段6cu　aspect-ratio・内在寸法残り補完7（width の min-content / max-content / fit-content・border-box の行方向 flex-basis・
max-height: min-content と aspect-ratio・var() 経由・現行維持の固定）。"""

import unittest

from kagami import supports_matches
from test_stage6ck import outer, rows
from test_stage6co import coords

TEXT = "hello world foo"


def block(style, text=TEXT):
    return f'<div style="{style};border:2px solid">{text}</div><p>x</p>'


def row(item, text="a"):
    return ('<div style="display:flex;width:400px"><div style="' + item + f';border:2px solid;padding:5px">{text}</div>'
            '<div style="border:2px solid">b</div></div>')


class WidthKeywordTests(unittest.TestCase):
    def test_auto_fills_the_container(self):
        self.assertEqual(outer(block("")), [0, 0, 320, 24])

    def test_fit_content_and_max_content_shrink_to_the_content(self):
        for value in ("fit-content", "max-content"):
            with self.subTest(value=value):
                self.assertEqual(outer(block("width:" + value)), [0, 0, 244, 24])

    def test_min_content_wraps_at_the_longest_word(self):
        self.assertEqual(outer(block("width:min-content")), [0, 0, 100, 64])

    def test_a_long_text_is_capped_by_the_container(self):
        self.assertEqual(outer(block("width:fit-content", "word " * 80))[2], 320)

    def test_margin_auto_centers_the_shrunk_box(self):
        self.assertEqual(outer(block("width:fit-content;margin:0 auto")), [38, 0, 282, 24])

    def test_later_declarations_win(self):
        self.assertEqual(outer(block("width:100px;width:fit-content")), [0, 0, 244, 24])
        self.assertEqual(outer(block("width:fit-content;width:100px")), [0, 0, 104, 24][:2] + [104, outer(block("width:100px"))[3]])
        self.assertEqual(outer(block("width:fit-content;width:auto")), [0, 0, 320, 24])

    def test_var_and_calc_winners_are_followed(self):
        self.assertEqual(outer(block("--w:max-content;width:var(--w)")), [0, 0, 244, 24])
        self.assertEqual(outer(block("width:fit-content;width:var(--missing,200px)")), outer(block("width:200px")))
        self.assertEqual(outer(block("width:fit-content;width:calc(200px)")), outer(block("width:200px")))
        self.assertEqual(outer(block("width:200px;--w:fit-content;width:var(--w)")), [0, 0, 244, 24])

    def test_a_block_flex_container_shrinks_too(self):
        flex = '<div style="display:flex;{};border:2px solid"><div>a</div></div><p>x</p>'
        self.assertEqual(outer(flex.format("width:fit-content")), [0, 0, 20, 24])
        self.assertEqual(outer(flex.format("")), [0, 0, 320, 24])

    def test_a_ratio_box_with_a_height_keeps_the_width_of_the_content(self):
        # 幅が内容で決まるので、高さ（px）から比率で幅を求めない（auto の幅なら 120px の高さの 2 倍になる）。
        self.assertEqual(outer(block("width:fit-content;aspect-ratio:2;height:60px")), [0, 0, 244, 64])
        self.assertEqual(outer(block("aspect-ratio:2;height:60px"))[2], 124)

    def test_a_plain_block_without_border_padding_or_margin_shrinks(self):
        # 枠線・padding・margin・背景の無い外側の要素でも、キーワードの印は枠に残る（内側の枠線付きブロックの右端で測る）。
        wrap = '<div style="width:{}{}"><div style="border:1px solid">{}</div></div><p>x</p>'
        for extra in ("", ";background:#eee", ";color:#333"):
            with self.subTest(extra=extra):
                self.assertEqual(outer(wrap.format("fit-content", extra, TEXT)), [0, 0, 242, 22])
                self.assertEqual(outer(wrap.format("max-content", extra, TEXT)), [0, 0, 242, 22])
                self.assertEqual(outer(wrap.format("min-content", extra, TEXT)), [0, 0, 98, 62])
        self.assertEqual(outer(wrap.format("auto", "", TEXT)), [0, 0, 320, 22])

    def test_other_contexts_treat_the_keyword_as_auto(self):
        # 段6dc: flex アイテム・grid アイテムは内在幅に対応した（期待値の差し替え。test_stage6dc.py で固定）。
        # 段6du: 表要素自体も内在幅に対応した（期待値の差し替え。min-content は最小内容幅まで縮み、
        # max-content / fit-content は収まるので auto と同じ。test_stage6du.py で固定）。
        html = '<table style="{};border:1px solid"><tr><td style="border:1px solid">hello world</td></tr></table><p>x</p>'
        auto = outer(html.format("width:auto"))
        self.assertEqual(outer(html.format("width:min-content")), [1, 1, 113, 43])
        for kw in ("max-content", "fit-content"):
            with self.subTest(keyword=kw):
                self.assertEqual(outer(html.format("width:" + kw)), auto)

    def test_flex_and_grid_items_follow_the_keyword(self):
        # 段6dc: 行方向 flex では、アイテム自身の幅と次のアイテムの位置が割れない。
        flex = '<div style="display:flex"><div style="{};border:1px solid">hello world</div><div style="border:1px solid">b</div></div><p>x</p>'
        grid = '<div style="display:grid;grid-template-columns:300px"><div style="{};border:1px solid">hello world</div></div><p>x</p>'
        self.assertEqual(outer(flex.format("width:min-content")), [0, 0, 98, 42])
        self.assertEqual(coords(flex.format("width:min-content")), [(1, 1), (1, 21), (99, 1), (0, 42)])
        self.assertEqual(outer(flex.format("width:max-content")), outer(flex.format("width:auto")))
        self.assertEqual(outer(grid.format("width:min-content")), [0, 0, 98, 42])
        self.assertEqual(outer(grid.format("width:max-content")), [0, 0, 178, 22])
        self.assertEqual(outer(grid.format("width:fit-content")), [0, 0, 178, 22])

    def test_table_cells_and_parts_treat_the_keyword_as_auto(self):
        # 段6dx: セルの width の内在寸法キーワードは対応した（期待値の差し替え）。等価な長さ指定と同じ配置になる
        # （min-content は最長語＋区切りの空白 6 字 = 96px、max-content・fit-content は折り返さない 11 字 = 176px。test_stage6dx.py で固定）。
        cell = '<table><tr><td style="{};border:1px solid">hello world</td></tr></table><p>x</p>'
        for tag in ("td", "th"):
            html = cell.replace("td", tag)
            for kw, length in (("min-content", "96px"), ("max-content", "176px"), ("fit-content", "176px")):
                with self.subTest(tag=tag, keyword=kw):
                    self.assertEqual(rows(html.format("width:" + kw))[0]["borders"][0][:4],
                                     rows(html.format("width:" + length))[0]["borders"][0][:4])

    def test_col_and_colgroup_treat_the_keyword_as_auto(self):
        html = '<table><colgroup><col style="{}"></colgroup><tr><td style="border:1px solid">hello world</td></tr></table><p>x</p>'
        bare = '<table><col style="{}"><tr><td style="border:1px solid">hello world</td></tr></table><p>x</p>'
        auto = rows(html.format("width:auto"))[0]["borders"][0][:4]
        for kw in ("min-content", "max-content", "fit-content"):
            for template in (html, bare):
                with self.subTest(keyword=kw, template=template[:20]):
                    self.assertEqual(rows(template.format("width:" + kw))[0]["borders"][0][:4], auto)
        self.assertEqual(rows(html.format("--w:fit-content;width:var(--w)"))[0]["borders"][0][:4], auto)
        self.assertEqual(rows(html.format("width:50px;width:fit-content"))[0]["borders"][0][:4],
                         rows(html.format("width:auto"))[0]["borders"][0][:4])

    def test_a_flow_root_block_shrinks_like_flex_and_grid(self):
        html = '<div style="display:{};width:{};border:2px solid">' + TEXT + "</div><p>x</p>"
        self.assertEqual(outer(html.format("flow-root", "fit-content")), outer(html.format("flow-root", "max-content")))
        self.assertLess(outer(html.format("flow-root", "fit-content"))[2], 320)
        self.assertLess(outer(html.format("flow-root", "min-content"))[2], outer(html.format("flow-root", "max-content"))[2])
        self.assertEqual(outer(html.format("flow-root", "auto"))[2], 320)

    def test_flex_items_and_inline_blocks_keep_their_widths(self):
        # 行方向の flex アイテムの auto は元から内容幅（max-content）。変えない。
        item = '<div style="display:flex;width:300px"><div style="{};border:1px solid">hello world</div><div>b</div></div><p>x</p>'
        self.assertEqual(outer(item.format("width:fit-content")), outer(item.format("")))
        inline = '<div style="display:inline-block;{};border:1px solid">hello world</div><p>x</p>'
        self.assertEqual(outer(inline.format("width:fit-content")), outer(inline.format("")))
        self.assertEqual(outer(inline.format("width:min-content")), outer(inline.format("width:96px")))

    def test_pages_without_the_keyword_are_unchanged(self):
        self.assertEqual(outer(block("width:200px")), [0, 0, 204, 44])
        self.assertEqual(outer(block("width:50%")), [0, 0, 164, 44])
        self.assertEqual(outer(block("float:left")), [0, 0, 244, 24])
        self.assertEqual(outer(block("")), [0, 0, 320, 24])


class RowBasisTests(unittest.TestCase):
    def test_border_box_basis_is_the_outer_width(self):
        # border-box の行方向 flex-basis は外寸（枠線 2×2 + padding 5×2 を含む）。content-box は内容の幅（100 + 14）。
        self.assertEqual(outer(row("box-sizing:border-box;flex-basis:100px")), [0, 0, 100, 34])
        self.assertEqual(outer(row("flex-basis:100px")), [0, 0, 114, 34])

    def test_it_matches_a_border_box_width(self):
        self.assertEqual(outer(row("box-sizing:border-box;flex-basis:100px")), outer(row("box-sizing:border-box;width:100px")))

    def test_the_next_item_follows_the_outer_width(self):
        html = row("box-sizing:border-box;flex-basis:100px")
        self.assertEqual(coords(html)[:2], [(7, 7), (102, 2)])

    def test_a_basis_below_the_padding_and_border_keeps_them(self):
        self.assertEqual(outer(row("box-sizing:border-box;flex-basis:10px"))[2], 15)

    def test_a_percent_basis_is_the_outer_width_too(self):
        self.assertEqual(outer(row("box-sizing:border-box;flex-basis:25%"))[2], 80)   # 基準の幅は 320px

    def test_margins_are_outside_the_outer_width(self):
        html = row("box-sizing:border-box;flex-basis:100px;margin:0 10px")
        self.assertEqual(outer(html)[2] - outer(html)[0], 100)

    def test_inline_flex_measures_the_outer_width(self):
        html = ('<div style="display:inline-flex"><div style="box-sizing:border-box;flex-basis:100px;'
                'border:2px solid;padding:5px">a</div></div><p>x</p>')
        self.assertEqual(outer(html)[2], 100)

    def test_column_direction_is_as_in_6ct(self):
        html = ('<div style="display:flex;flex-direction:column;height:300px;align-items:flex-start">'
                '<div style="box-sizing:border-box;flex-basis:80px;border:2px solid">a</div></div>')
        self.assertEqual(outer(html), [0, 0, 20, 80])


class MaxHeightTests(unittest.TestCase):
    def ratio(self, style):
        return f'<div style="width:100px;aspect-ratio:2;{style};border:1px solid">a</div><p>x</p>'

    def test_max_height_content_drops_the_ratio_minimum(self):
        # 比率の最小の高さ（50px）は max-height が内容の高さなら効かず、内容の高さ（行 20 + 枠 2）になる。
        self.assertEqual(outer(self.ratio(""))[3], 52)
        self.assertEqual(outer(self.ratio("max-height:min-content"))[3], 22)
        self.assertEqual(outer(self.ratio("max-height:max-content"))[3], 22)
        self.assertEqual(outer(self.ratio("max-height:fit-content"))[3], 22)

    def test_an_explicit_min_height_still_wins(self):
        self.assertEqual(outer(self.ratio("max-height:min-content;min-height:40px"))[3], 42)

    def test_a_later_length_replaces_the_keyword(self):
        self.assertEqual(outer(self.ratio("max-height:min-content;max-height:30px"))[3], 32)
        self.assertEqual(outer(self.ratio("max-height:30px;max-height:min-content"))[3], 22)

    def test_it_follows_var(self):
        self.assertEqual(outer(self.ratio("--m:min-content;max-height:var(--m)"))[3], 22)
        self.assertEqual(outer(self.ratio("max-height:min-content;max-height:var(--missing,30px)"))[3], 32)

    def test_a_specified_height_is_not_capped(self):
        # 未対応（現行維持）: height が長さのとき max-height: min-content で内容の高さへ抑える動作は行わない。
        self.assertEqual(outer('<div style="height:80px;max-height:min-content;border:1px solid">a</div><p>x</p>')[3], 82)

    def test_without_a_ratio_nothing_changes(self):
        plain = outer('<div style="border:1px solid">a</div><p>x</p>')
        self.assertEqual(outer('<div style="max-height:min-content;border:1px solid">a</div><p>x</p>'), plain)

    def test_height_keyword_with_min_and_max_height_derives_no_width(self):
        # height が内容キーワード（自動の大きさではない）のとき、比率から幅を求めず、幅は auto（ブロックなら満たす）。
        html = '<div style="aspect-ratio:2;height:min-content;min-height:40px;max-height:90px;border:1px solid">a</div><p>x</p>'
        self.assertEqual(outer(html), [0, 0, 320, 42])


class SupportsTests(unittest.TestCase):
    def test_supports(self):
        for cond, expected in [("(width: min-content)", True), ("(width: max-content)", True),
                               ("(width: fit-content)", True), ("(max-height: min-content)", True),
                               ("(width: content)", False), ("(width: bogus)", False),
                               ("(min-width: bogus)", False), ("(max-width: bogus)", False)]:   # 段6cv: min-/max-width の内在寸法キーワードは真へ（test_stage6cv.py）
            with self.subTest(cond=cond):
                self.assertIs(supports_matches(cond), expected)

    def test_an_invalid_width_does_not_break_the_next_rule(self):
        self.assertEqual(outer(block("width:content;width:200px")), outer(block("width:200px")))
        self.assertEqual(outer(block("width:200px;width:content")), outer(block("width:200px")))


if __name__ == "__main__":
    unittest.main()
