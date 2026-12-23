"""段6dj　safe / unsafe 揃え（justify-items・justify-self・justify-content・align-items・align-self）。"""

import unittest

from kagami import supports_matches
from test_stage6ck import outer, spots

LONG = "hello world foo bar baz qux quux corge grault"
EXPECTED = ["hello world ", "foo bar baz ", "qux quux cor", "ge grault"]


def grid(items, css="width:100px", track=300, text="x", extra=""):
    return (f'<div style="display:grid;{items};grid-template-columns:{track}px;width:300px;{extra}">'
            f'<div style="border:2px solid;{css}">{text}</div></div><p>x</p>')


def flex(container, css="width:100px", height=None):
    size = f";height:{height}px" if height else ""
    return f'<div style="display:flex;width:300px{size};{container}"><div style="border:2px solid;{css}">x</div></div><p>x</p>'


def span(html):
    return outer(html)[::2]


def lines(html):
    return [text for text, _, _ in spots(html) if text != "x"]


class FitsTests(unittest.TestCase):
    def test_grid_safe_and_unsafe_match_the_plain_value_when_it_fits(self):
        for word, rect in (("center", [98, 202]), ("end", [196, 300]), ("flex-end", [196, 300]), ("self-end", [196, 300]),
                           ("right", [196, 300]), ("start", [0, 104]), ("left", [0, 104]), ("flex-start", [0, 104])):
            for modifier in ("safe", "unsafe"):
                with self.subTest(word=word, modifier=modifier):
                    self.assertEqual(span(grid(f"justify-items:{modifier} {word}")), rect)
                    self.assertEqual(span(grid("justify-items:start", f"width:100px;justify-self:{modifier} {word}")), rect)

    def test_flex_justify_content_and_cross_axis(self):
        for word, rect in (("center", [98, 202]), ("end", [196, 300]), ("flex-end", [196, 300]), ("start", [0, 104])):
            for modifier in ("safe", "unsafe"):
                with self.subTest(word=word, modifier=modifier):
                    self.assertEqual(span(flex(f"justify-content:{modifier} {word}")), rect)
        for word, rows in (("center", [38, 62]), ("end", [76, 100]), ("start", [0, 24])):
            for modifier in ("safe", "unsafe"):
                with self.subTest(word=word, modifier=modifier):
                    html = flex(f"align-items:{modifier} {word}", "width:100px", 100)
                    self.assertEqual(outer(html)[1::2], rows)
                    html = flex("", f"width:100px;align-self:{modifier} {word}", 100)
                    self.assertEqual(outer(html)[1::2], rows)

    def test_grid_content_and_align(self):
        html = ('<div style="display:grid;width:300px;grid-template-columns:100px;justify-content:safe center">'
                '<div style="border:2px solid">x</div></div><p>x</p>')
        self.assertEqual(span(html), [100, 200])   # トラック 100px をコンテナの中央へ（枠線の外寸 100px）
        html = ('<div style="display:grid;width:300px;height:100px;grid-template-columns:300px;align-items:safe end">'
                '<div style="border:2px solid;width:100px">x</div></div><p>x</p>')
        self.assertEqual(outer(html)[1::2], [76, 100])


class OverflowTests(unittest.TestCase):
    def test_safe_moves_to_the_start_and_unsafe_keeps_the_plain_position(self):
        # 幅 60px のトラックに外寸 204px の箱（min-width:200px）。
        for plain, rect in (("center", [-72, 132]), ("end", [-144, 60])):
            with self.subTest(plain=plain):
                html = lambda value: grid(f"justify-items:{value}", "min-width:200px", 60)
                self.assertEqual(span(html(plain)), rect)
                self.assertEqual(span(html(f"unsafe {plain}")), rect)
                self.assertEqual(span(html(f"safe {plain}")), [0, 204])

    def test_exactly_fitting_boxes_are_not_moved(self):
        self.assertEqual(span(grid("justify-items:safe end", "min-width:96px", 100)), [0, 100])
        self.assertEqual(span(grid("justify-items:safe center", "width:96px", 100)), [0, 100])
        self.assertEqual(span(grid("justify-items:safe end", "width:96px", 110)), [10, 110])

    def test_px_equivalence_of_other_ways_to_overflow(self):
        for css in ("min-width:200px", "width:200px", "width:max-content;max-width:200px", "width:20em;max-width:200px"):
            for plain in ("center", "end"):
                with self.subTest(css=css, plain=plain):
                    safe = grid(f"justify-items:safe {plain}", css, 60, LONG)
                    self.assertEqual(span(safe), [0, 204])
                    self.assertEqual(lines(safe), lines(grid("justify-items:start", css, 60, LONG)))
                    self.assertEqual(span(grid(f"justify-items:unsafe {plain}", css, 60, LONG)),
                                     span(grid(f"justify-items:{plain}", css, 60, LONG)))

    def test_text_wrapping_and_height_follow_stage_6di(self):
        for value in ("safe center", "safe end", "unsafe center", "unsafe end"):
            with self.subTest(value=value):
                html = grid(f"justify-items:{value}", "min-width:200px", 60, LONG)
                self.assertEqual(lines(html), EXPECTED)
                self.assertEqual(outer(html)[3], 84)

    def test_justify_self_overrides_justify_items(self):
        item = lambda items, own: grid(f"justify-items:{items}", f"min-width:200px;{own}", 60)
        self.assertEqual(span(item("center", "justify-self:safe center")), [0, 204])
        self.assertEqual(span(item("safe center", "justify-self:unsafe center")), [-72, 132])
        self.assertEqual(span(item("safe end", "justify-self:center")), [-72, 132])
        self.assertEqual(span(item("safe end", "justify-self:auto")), [0, 204])
        self.assertEqual(span(item("start", "justify-self:safe end")), [0, 204])

    def test_cross_axis_overflow_follows_stage_6do(self):
        # 段6do: 交差軸（縦）のはみ出しは、修飾なし・unsafe は終端/中央へ、safe は始端へ寄る。
        for value, expect in (("center", [-27, 77]), ("safe center", [0, 104]), ("unsafe center", [-27, 77]),
                              ("end", [-54, 50]), ("safe end", [0, 104])):
            with self.subTest(value=value):
                html = flex(f"align-items:{value}", "width:100px;height:100px", 50)
                self.assertEqual(outer(html)[1::2], expect)


class UnchangedPathTests(unittest.TestCase):
    def test_plain_alignments_and_earlier_stages_keep_their_results(self):
        self.assertEqual(span(grid("justify-items:center", "min-width:200px", 60)), [-72, 132])     # 段6de〜6di
        self.assertEqual(span(grid("justify-items:end", "width:400px", 300)), [-104, 300])           # 段6df
        self.assertEqual(span(grid("justify-items:stretch", "max-width:100px", 300)), [0, 104])      # 段6dd
        self.assertEqual(span(grid("justify-items:normal", "width:100px", 300)), [0, 104])
        self.assertEqual(span(flex("justify-content:space-between")), [0, 104])
        html = ('<div style="display:grid;width:300px;grid-template-columns:100px 100px;align-content:safe center;height:100px">'
                '<div style="border:2px solid">x</div></div><p>x</p>')
        self.assertEqual(outer(html)[1::2], outer(html.replace("safe center", "center"))[1::2])   # 段6co の align-content

    def test_out_of_scope_stays_out(self):
        def second_column(css):
            html = (f'<div style="display:grid;grid-template-columns:auto auto;width:300px">'
                    f'<div style="border:2px solid;{css}">A1 hello world foo</div><div style="border:2px solid">B1</div></div><p>x</p>')
            return next(x for text, x, _ in spots(html) if text == "B1")

        # 段6dp: 内在寸法キーワードの width は列トラックへ数えない（従来どおり）。px の width は数える（期待値の差し替え。266 → 184）。
        self.assertEqual(second_column("width:min-content"), second_column(""))
        self.assertEqual(second_column("width:96px"), 184)
        table = '<table style="{}"><tr><td style="border:2px solid">hello world foo</td></tr></table>'
        # 段6du: 表要素自体の width の内在寸法は対応した（期待値の差し替え。test_stage6du.py で固定）。
        self.assertNotEqual(outer(table.format("width:min-content")), outer(table.format("")))
        for css in ("min-width:max-content",):
            with self.subTest(css=css):
                self.assertEqual(outer(table.format(css)), outer(table.format("")))


class SupportsTests(unittest.TestCase):
    def test_supports_follows(self):
        for declaration in ("justify-items:safe center", "justify-items:unsafe end", "justify-self:safe end",
                            "justify-content:unsafe end", "justify-content:safe center", "align-items:safe center",
                            "align-self:safe center", "align-self:unsafe flex-end", "align-content:safe center"):
            self.assertTrue(supports_matches(f"({declaration})"), declaration)
        for declaration in ("justify-items:safe", "justify-items:safe stretch", "justify-items:center safe",
                            "justify-items:safe safe center", "justify-content:safe space-between", "align-items:safe baseline",
                            "justify-items:safe normal", "justify-self:safe auto", "justify-items:unsafe", "align-self:safe"):
            self.assertFalse(supports_matches(f"({declaration})"), declaration)

    def test_invalid_declarations_keep_the_previous_one(self):
        self.assertEqual(span(grid("justify-items:safe center;justify-items:safe", "width:100px")), [98, 202])
        self.assertEqual(span(grid("justify-items:end;justify-items:center safe", "width:100px")), [196, 300])
        self.assertEqual(span(grid("justify-items:start", "width:100px;justify-self:end;justify-self:safe stretch")), [196, 300])


if __name__ == "__main__":
    unittest.main()
