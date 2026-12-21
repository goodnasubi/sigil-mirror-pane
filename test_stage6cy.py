"""段6cy　grid トラックの cq 単位（grid-template-columns/rows・repeat/minmax/calc 内・grid-auto-*）の解決と @supports の追随。"""

import unittest

from kagami import supports_matches
from test_stage6ck import rows

BOX = '<div style="container-type:size;width:200px;height:100px">{}</div><p>x</p>'
ITEM = '<div style="border:1px solid">a</div>'


def grid(style, inner=2, display="grid", wrap=BOX):
    html = wrap.format(f'<div style="display:{display};{style}">' + ITEM * inner + "</div>")
    return [b[:4] for b in rows(html)[0]["borders"]][:3]


class GridTrackCqTests(unittest.TestCase):
    def same(self, cq, px, **kw):
        self.assertEqual(grid(cq, **kw), grid(px, **kw))

    def test_template_columns(self):
        self.same("grid-template-columns:50cqw 50cqw", "grid-template-columns:100px 100px")
        self.same("grid-template-columns:25cqi 1fr", "grid-template-columns:50px 1fr")
        self.same("grid-template-columns:20cqmin 1fr", "grid-template-columns:20px 1fr")
        self.same("grid-template-columns:10cqmax 1fr", "grid-template-columns:20px 1fr")

    def test_template_rows(self):
        self.same("grid-template-rows:50cqh 1fr", "grid-template-rows:50px 1fr")
        self.same("grid-template-rows:25cqb 1fr", "grid-template-rows:25px 1fr")

    def test_inside_repeat_minmax_and_calc(self):
        self.same("grid-template-columns:repeat(2,25cqw)", "grid-template-columns:repeat(2,50px)")
        self.same("grid-template-columns:minmax(10cqw,50cqw) 1fr", "grid-template-columns:minmax(20px,100px) 1fr")
        self.same("grid-template-columns:calc(50cqw - 10px) 1fr", "grid-template-columns:90px 1fr")
        # 解決後に負になる calc() は、cq を使わない負の calc() と同じく無効で、トラック指定なしと同じになる。
        self.same("grid-template-columns:calc(10px - 10cqw) 1fr", "")

    def test_line_names_are_not_rewritten(self):
        # 行名（[...]）の中の `-<数>cqw` は識別子の一部。cq を含まない宣言が無効になってはいけない。
        self.same("grid-template-columns:[x-50cqw] 100px 100px", "grid-template-columns:[x] 100px 100px")
        self.same("grid-template-columns:50cqw [x-50cqw] 50cqw", "grid-template-columns:100px [x] 100px")
        self.assertNotEqual(grid("grid-template-columns:[x-50cqw] 100px 100px"), grid(""))

    def test_a_calc_that_is_positive_only_in_this_container(self):
        # 幅と高さの比・大きさで符号が決まる calc() も、配置時の寸法で正なら有効（50cqw - 60cqh - 1px = 39px）。
        self.same("grid-template-columns:calc(50cqw - 60cqh - 1px) 1fr", "grid-template-columns:39px 1fr")
        self.same("grid-template-columns:minmax(calc(50cqw - 60cqh - 1px),1fr) 1fr", "grid-template-columns:minmax(39px,1fr) 1fr")
        self.assertTrue(supports_matches("(grid-template-columns: calc(50cqw - 60cqh - 1px))"))

    def test_auto_tracks(self):
        self.same("grid-auto-columns:50cqw;grid-auto-flow:column", "grid-auto-columns:100px;grid-auto-flow:column")
        self.same("grid-auto-rows:30cqh", "grid-auto-rows:30px")

    def test_inline_grid(self):
        self.same("grid-template-columns:50cqw 50cqw", "grid-template-columns:100px 100px", display="inline-grid")

    def test_without_a_container_the_default_is_used(self):
        plain = "{}<p>x</p>"
        self.assertEqual(grid("grid-template-columns:50cqw 50cqw", wrap=plain), grid("grid-template-columns:160px 160px", wrap=plain))  # 表示幅 320px が既定のコンテナ幅（50cqw は 160px）

    def test_the_declaration_is_no_longer_dropped(self):
        self.assertNotEqual(grid("grid-template-columns:50cqw 50cqw"), grid(""))

    def test_existing_tracks_are_unchanged(self):
        self.same("grid-template-columns:100px 1fr", "grid-template-columns:100px 1fr")
        self.assertEqual(grid("grid-template-columns:50% 50%"), grid("grid-template-columns:100px 100px"))
        self.assertEqual(grid("grid-template-columns:calc(50% - 10px) 1fr"), grid("grid-template-columns:90px 1fr"))
        self.assertEqual(grid("grid-template-columns:repeat(2,1fr)"), grid("grid-template-columns:1fr 1fr"))
        self.assertEqual(grid("grid-template-columns:50px;gap:10cqw"), grid("grid-template-columns:50px;gap:20px"))

    def test_invalid_values_are_ignored(self):
        for style in ("grid-template-columns:50cqx", "grid-template-columns:50 cqw", "grid-auto-rows:cqw"):
            with self.subTest(style=style):
                self.assertEqual(grid(style), grid(""))

    def test_shorthands_are_not_interpreted(self):
        # 未対応（現行維持）: grid-template / grid の中の cq 単位は宣言ごと無視する。
        self.assertEqual(grid("grid-template:50cqw / 50cqw"), grid(""))


class SupportsTests(unittest.TestCase):
    def test_supports(self):
        for cond, expected in [("(grid-template-columns: 50cqw)", True), ("(grid-template-columns: 50cqw 1fr)", True),
                               ("(grid-template-rows: repeat(2, 10cqh))", True), ("(grid-auto-columns: 10cqi)", True),
                               ("(grid-auto-rows: calc(10cqh + 2px))", True), ("(grid-template-columns: 50cqx)", False),
                               ("(grid-template-columns: bogus)", False)]:
            with self.subTest(cond=cond):
                self.assertIs(supports_matches(cond), expected)


if __name__ == "__main__":
    unittest.main()
