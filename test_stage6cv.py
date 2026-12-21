"""段6cv　aspect-ratio・内在寸法残り補完8（min-width / max-width の内在寸法キーワード・fit-content(<長さ>)・
flex / grid アイテム・inline-block の現行維持・@supports の真偽）。"""

import unittest

from kagami import supports_matches
from test_stage6ck import outer
from test_stage6co import coords

TEXT = "hello world foo"


def block(style, text=TEXT):
    return f'<div style="{style};border:2px solid">{text}</div><p>x</p>'


class MinMaxWidthKeywordTests(unittest.TestCase):
    # 内容: 最長行 244px（枠線込み）、最長の語 100px（枠線込み）。コンテナは 320px。
    def test_max_width_max_content_does_not_grow_past_the_content(self):
        self.assertEqual(outer(block("")), [0, 0, 320, 24])
        for value in ("max-content", "fit-content"):
            with self.subTest(value=value):
                self.assertEqual(outer(block("max-width:" + value)), [0, 0, 244, 24])

    def test_max_width_min_content_wraps_at_the_longest_word(self):
        self.assertEqual(outer(block("max-width:min-content")), [0, 0, 100, 64])

    def test_max_width_does_not_widen_a_narrower_width(self):
        self.assertEqual(outer(block("width:30px;max-width:min-content"))[2], 34)
        self.assertEqual(outer(block("width:300px;max-width:max-content"))[2], 244)

    def test_min_width_keeps_the_box_from_getting_narrower_than_the_content(self):
        self.assertEqual(outer(block("width:100px;min-width:max-content"))[2], 244)
        self.assertEqual(outer(block("width:20px;min-width:min-content"))[2], 100)
        self.assertEqual(outer(block("width:100px;min-width:fit-content"))[2], 244)
        # 内容より広い width は min-width で変わらない。
        self.assertEqual(outer(block("width:300px;min-width:max-content"))[2], 304)

    def test_min_width_wins_over_max_width(self):
        self.assertEqual(outer(block("min-width:max-content;max-width:min-content"))[2], 244)

    def test_an_auto_width_block_with_only_min_width_still_fills(self):
        for value in ("min-content", "max-content", "fit-content"):
            with self.subTest(value=value):
                self.assertEqual(outer(block("min-width:" + value)), [0, 0, 320, 24])

    def test_later_declarations_and_var_win(self):
        self.assertEqual(outer(block("max-width:max-content;max-width:none")), outer(block("")))
        self.assertEqual(outer(block("max-width:100px;max-width:max-content")), [0, 0, 244, 24])
        self.assertEqual(outer(block("max-width:max-content;max-width:100px"))[2], 104)
        self.assertEqual(outer(block("--m:max-content;max-width:var(--m)")), [0, 0, 244, 24])
        self.assertEqual(outer(block("width:20px;min-width:min-content;min-width:0"))[2], 24)

    def test_margin_auto_centers_the_limited_box(self):
        self.assertEqual(outer(block("max-width:max-content;margin:0 auto"))[:3:2], [38, 282])

    def test_tables_and_cells_ignore_the_keywords(self):
        html = '<table style="{}"><tr><td style="border:1px solid">hello world</td></tr></table><p>x</p>'
        self.assertEqual(outer(html.format("max-width:min-content")), outer(html.format("")))
        self.assertEqual(outer(html.format("min-width:max-content")), outer(html.format("")))


class FitContentLengthTests(unittest.TestCase):
    def test_a_length_between_the_min_and_max_content(self):
        self.assertEqual(outer(block("width:fit-content(100px)")), [0, 0, 104, 64])

    def test_below_the_min_content_it_stops_at_the_min_content(self):
        self.assertEqual(outer(block("width:fit-content(10px)")), [0, 0, 100, 64])

    def test_above_the_max_content_it_stops_at_the_max_content(self):
        self.assertEqual(outer(block("width:fit-content(1000px)")), [0, 0, 244, 24])

    def test_percent_and_em_lengths(self):
        self.assertEqual(outer(block("width:fit-content(50%)")), [0, 0, 164, 44])
        self.assertEqual(outer(block("width:fit-content(7.5em)"))[2], 124)

    def test_in_min_width_and_max_width(self):
        self.assertEqual(outer(block("max-width:fit-content(100px)")), [0, 0, 104, 64])
        self.assertEqual(outer(block("width:50px;min-width:fit-content(120px)"))[2], 124)

    def test_invalid_arguments_are_ignored(self):
        plain = outer(block(""))
        for bad in ("fit-content(auto)", "fit-content()", "fit-content(1fr)", "fit-content(-5px)", "fit-content(10)",
                    "fit-content(10px 20px)", "fit-content(calc(10px + 5px))"):
            with self.subTest(bad=bad):
                self.assertEqual(outer(block("width:" + bad)), plain)
        # 不正な宣言だけを無視し、後続の規則は効く。
        self.assertEqual(outer(block("width:fit-content(auto);width:200px")), outer(block("width:200px")))

    def test_the_fit_content_width_keeps_the_next_block_in_place(self):
        self.assertEqual(coords(block("width:fit-content(100px)")), coords(block("width:100px")))


class CurrentBehaviourTests(unittest.TestCase):
    # 現行維持（試験で固定）: flex・grid アイテム・inline-block・表の width キーワードは auto と同じ。
    def test_flex_grid_items_and_inline_block_treat_the_keywords_as_auto(self):
        contexts = {
            "flex": '<div style="display:flex"><div style="{};border:1px solid">hello world</div><div style="border:1px solid">b</div></div><p>x</p>',
            "grid": '<div style="display:grid;grid-template-columns:300px"><div style="{};border:1px solid">hello world</div></div><p>x</p>',
            "inline-block": '<div style="display:inline-block;{};border:1px solid">hello world</div><p>x</p>',
        }
        for name, html in contexts.items():
            auto = html.format("width:auto")
            for style in ("width:min-content", "width:max-content", "width:fit-content", "width:fit-content(50px)",
                          "min-width:min-content", "max-width:max-content", "max-width:fit-content(30px)"):
                with self.subTest(context=name, style=style):
                    self.assertEqual(outer(html.format(style)), outer(auto))
                    self.assertEqual(coords(html.format(style)), coords(auto))

    def test_flow_root_and_block_flex_containers_follow_the_block_rules(self):
        html = '<div style="display:{};{};border:2px solid">' + TEXT + "</div><p>x</p>"
        self.assertEqual(outer(html.format("flow-root", "max-width:max-content")), [0, 0, 244, 24])
        self.assertEqual(outer(html.format("flow-root", "width:fit-content(100px)")), [0, 0, 104, 64])

    def test_absolute_blocks_ignore_the_limit_keywords(self):
        html = '<div style="position:absolute;{};border:2px solid">hello world foo</div><p>x</p>'
        self.assertEqual(outer(html.format("max-width:min-content")), outer(html.format("")))


class UnchangedTests(unittest.TestCase):
    def test_pages_without_the_keywords_are_unchanged(self):
        self.assertEqual(outer(block("width:200px")), [0, 0, 204, 44])
        self.assertEqual(outer(block("width:50%")), [0, 0, 164, 44])
        self.assertEqual(outer(block("max-width:200px")), [0, 0, 204, 44])
        self.assertEqual(outer(block("min-width:400px"))[2], 320)
        self.assertEqual(outer(block("float:left")), [0, 0, 244, 24])
        self.assertEqual(outer(block("")), [0, 0, 320, 24])
        self.assertEqual(outer(block("width:fit-content")), [0, 0, 244, 24])
        self.assertEqual(outer(block("width:min-content")), [0, 0, 100, 64])


class SupportsTests(unittest.TestCase):
    def test_supports(self):
        for cond, expected in [
                ("(min-width: min-content)", True), ("(min-width: max-content)", True), ("(min-width: fit-content)", True),
                ("(max-width: min-content)", True), ("(max-width: max-content)", True), ("(max-width: fit-content)", True),
                ("(width: fit-content(100px))", True), ("(max-width: fit-content(50%))", True),
                ("(width: fit-content(auto))", False), ("(width: fit-content(1fr))", False), ("(width: fit-content())", False),
                ("(min-width: content)", False), ("(max-width: bogus)", False), ("(min-height: fit-content(10px))", False),
                ("(width: min-content)", True), ("(max-height: min-content)", True)]:
            with self.subTest(cond=cond):
                self.assertIs(supports_matches(cond), expected)

    def test_an_invalid_value_does_not_break_the_next_rule(self):
        self.assertEqual(outer(block("max-width:content;max-width:200px")), outer(block("max-width:200px")))
        self.assertEqual(outer(block("max-width:200px;max-width:content")), outer(block("max-width:200px")))


class ColumnKeywordTests(unittest.TestCase):
    # <col> / <colgroup> は様式の組み立てを通らないので、内在寸法の min-width / max-width は auto と同じ（ViewerError にしない）。
    CELL = '<td style="border:1px solid">hello world</td>'

    def test_col_keywords_match_no_keyword(self):
        bare = outer(f'<table><col><tr>{self.CELL}</tr></table><p>x</p>')
        for key in ("min-width", "max-width"):
            for value in ("min-content", "max-content", "fit-content", "fit-content(50px)", "fit-content(20%)"):
                with self.subTest(key=key, value=value):
                    self.assertEqual(outer(f'<table><col style="{key}:{value}"><tr>{self.CELL}</tr></table><p>x</p>'), bare)
                    self.assertEqual(outer(f'<table><colgroup><col style="{key}:{value}"></colgroup><tr>{self.CELL}</tr></table><p>x</p>'), bare)
                    self.assertEqual(outer(f'<table><colgroup style="{key}:{value}"></colgroup><tr>{self.CELL}</tr></table><p>x</p>'), bare)
                    self.assertEqual(outer(f'<table><colgroup style="{key}:{value}"><col></colgroup><tr>{self.CELL}</tr></table><p>x</p>'), bare)


if __name__ == "__main__":
    unittest.main()
