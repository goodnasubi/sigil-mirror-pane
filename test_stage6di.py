"""段6di　負の位置にはみ出す箱の文字行の折り返しと高さ。"""

import unittest

from kagami import supports_matches
from test_stage6ck import outer, rows, spots
from test_stage6cv import block

LONG = "hello world foo bar baz qux quux corge grault"
ALIGNS = ("start", "center", "end")
EXPECTED = ["hello world ", "foo bar baz ", "qux quux cor", "ge grault"]


def cell(css, align="start", text=LONG, track=60):
    return (f'<div style="display:grid;justify-items:{align};grid-template-columns:{track}px;width:300px">'
            f'<div style="border:2px solid;{css}">{text}</div></div><p>x</p>')


def lines(html):
    return [text for text, _, _ in spots(html) if text != "x"]


def following(html):
    return next(y for text, _, y in spots(html) if text == "x")


class NegativePositionWrapTests(unittest.TestCase):
    def test_lines_and_height_match_the_start_alignment(self):
        reference = cell("min-width:200px", "start")
        self.assertEqual(lines(reference), EXPECTED)
        self.assertEqual(outer(reference)[3], 84)
        for align, rect in (("center", [-72, 132]), ("end", [-144, 60])):
            with self.subTest(align=align):
                html = cell("min-width:200px", align)
                self.assertEqual(lines(html), EXPECTED)
                self.assertEqual(outer(html)[::2], rect)       # 外形（配置幅・位置）は従来どおり
                self.assertEqual(outer(html)[3], 84)
                self.assertEqual(following(html), following(reference))   # 後続要素の位置も一致する

    def test_text_follows_the_box_position(self):
        # 文字の表示位置は箱の位置に追随する（左端より左の部分が描画範囲外であること自体は変えない）。
        for align, x in (("start", 2), ("center", -70), ("end", -142)):
            with self.subTest(align=align):
                self.assertEqual({round(x0) for _, x0, _ in spots(cell("min-width:200px", align)) if _ != "x"} - {0}, {x})

    def test_positive_position_with_the_same_width_matches(self):
        positive = cell("width:200px", "start", track=300)
        self.assertEqual(lines(positive), EXPECTED)
        self.assertEqual(outer(positive)[3], 84)

    def test_px_equivalence_of_other_ways_to_overflow(self):
        cases = ("min-width:200px", "width:200px", "width:max-content;max-width:200px", "width:200px;min-width:100px",
                 "box-sizing:border-box;width:204px", "width:20em;max-width:200px")
        reference = lines(cell("min-width:200px", "start"))
        for css in cases:
            for align in ALIGNS:
                with self.subTest(css=css, align=align):
                    html = cell(css, align)
                    self.assertEqual(lines(html), reference)
                    self.assertEqual(outer(html)[3], 84)
        kw = LONG
        for align in ("center", "end"):
            with self.subTest(align=align):
                self.assertEqual(lines(cell("width:max-content", align, kw)), lines(cell("width:max-content", "start", kw)))
                self.assertEqual(outer(cell("width:max-content", align, kw))[3], outer(cell("width:max-content", "start", kw))[3])

    def test_short_one_character_and_empty_text(self):
        for text in ("hello", "a", ""):
            for align in ALIGNS:
                with self.subTest(text=text, align=align):
                    start, other = cell("min-width:200px", "start", text), cell("min-width:200px", align, text)
                    self.assertEqual(lines(other), lines(start))
                    self.assertEqual(following(other), following(start))   # 空の本文でも後続の位置が位置の符号で変わらない
                    if text:
                        self.assertEqual(outer(other)[3], outer(start)[3])

    def test_other_negative_positions_match(self):
        # grid 以外でも、負の位置の箱の行頭は左端で切られない。
        negative = f'<div style="margin-left:-100px;width:200px;border:2px solid">{LONG}</div><p>x</p>'
        positive = f'<div style="margin-left:100px;width:200px;border:2px solid">{LONG}</div><p>x</p>'
        self.assertEqual(lines(negative), lines(positive))
        self.assertEqual(following(negative), following(positive))

    def test_aspect_ratio_keeps_its_heights(self):
        for align in ALIGNS:
            with self.subTest(align=align):
                html = cell("min-width:200px;aspect-ratio:1", align)
                self.assertEqual(outer(html)[3], outer(cell("min-width:200px;aspect-ratio:1", "start"))[3])
                self.assertEqual(outer(html)[3], 204)   # 200px 四方（内容 84px より比率の高さが高い）
                tall = cell("width:50px;aspect-ratio:2", align, LONG)
                self.assertEqual(outer(tall)[3], outer(cell("width:50px;aspect-ratio:2", "start", LONG))[3])


class UnchangedPathTests(unittest.TestCase):
    def test_text_indent_and_positive_positions_stay(self):
        html = '<div style="text-indent:32px;width:200px">hello world foo</div><p>x</p>'
        self.assertEqual(spots(html)[0][1], 32)
        negative = '<div style="text-indent:-16px;width:200px;margin-left:48px">hello world foo</div><p>x</p>'
        self.assertEqual(spots(negative)[0][1] >= 0, True)   # 負の字下げは左端（0）を越えない
        self.assertEqual(outer(cell("max-width:100px", "center", "hello world foo bar baz", 300))[::2], [98, 202])
        self.assertEqual(outer(block("max-width:100px")), [0, 0, 104, 64])

    def test_boxes_keep_their_geometry(self):
        self.assertEqual(outer(cell("width:400px", "center", "x", 300))[::2], [-52, 352])         # 段6df
        self.assertEqual(outer(cell("min-width:400px", "end", "x", 300))[::2], [-104, 300])       # 段6de
        self.assertEqual(outer(cell("width:fit-content", "center", LONG, 60))[::2][1] - outer(cell("width:fit-content", "center", LONG, 60))[::2][0], 100)

    def test_out_of_scope_stays_out(self):
        self.assertEqual(outer(cell("width:400px", "safe center"))[::2], outer(cell("width:400px", "start"))[::2])   # safe 揃えは解釈しない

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
        for declaration in ("min-width:200px", "text-indent:-16px", "justify-items:center"):
            self.assertTrue(supports_matches(f"({declaration})"), declaration)
        for declaration in ("min-width:-1px", "text-indent:bogus"):
            self.assertFalse(supports_matches(f"({declaration})"), declaration)

    def test_invalid_declarations_keep_the_previous_one(self):
        for align in ALIGNS:
            with self.subTest(align=align):
                self.assertEqual(lines(cell("min-width:200px;min-width:-1px", align)), EXPECTED)


if __name__ == "__main__":
    unittest.main()
