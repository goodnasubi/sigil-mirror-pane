"""段6ei　border-collapse: collapse の表自身の padding を適用しない試験。

CSS Tables 3・CSS 2.1 の表モデルでは、collapse の表の枠はセルの外縁の罫線と一致し、表自身の padding は適用されない。
separate では表自身の padding が効く。従来は collapse でも padding が内側の余白になり、セルの位置・表の大きさがずれていた。
ここでは、collapse の表が padding なしの対照例と罫線・配置まで一致すること、separate は従来どおり余白が入ること、
表自身の border・margin・caption・セルの padding / border は変わらないことを雛形ごとに固定する。
"""

import unittest

from test_stage6ca import borders
from test_stage6ef import LONG, SHORT, rows


def lines(html):
    return sorted(tuple(line) for box in borders(html) for line in box[4])


def table(kind, mode, layout, style, cell="border:2px solid", caption=""):
    base = f"table-layout:{layout};border-collapse:{mode};{style}"
    cells = f'<td style="{cell}">{LONG}</td><td style="{cell}">{SHORT}</td>'
    if kind == "table":
        return f'<table style="{base}">{caption}<tr>{cells}</tr></table><p>end</p>'
    if kind == "inline":
        return f'<table style="display:inline-table;{base}"><tr>{cells}</tr></table><p>end</p>'
    if kind == "nested":
        return f'<table><tr><td><table style="{base}"><tr>{cells}</tr></table></td><td>q</td></tr></table><p>end</p>'
    css = lambda text: f'<div style="display:table-cell;{cell}">{text}</div>'
    return (f'<div style="display:table;{base}"><div style="display:table-row">{css(LONG)}{css(SHORT)}</div></div>'
            '<p>end</p>')


KINDS = ("table", "inline", "nested", "css")
PADDINGS = ("padding:10px", "padding:5%", "padding:-6px")
SHAPES = ("", "width:300px;", "width:300px;height:200px;", "border:3px solid blue;", "margin:8px;",
          "border:3px solid blue;margin:8px;width:300px;", "box-sizing:border-box;width:300px;border:3px solid blue;")


class CollapseIgnoresTablePaddingTests(unittest.TestCase):
    def test_layout_and_borders_match_the_control(self):
        for kind in KINDS:
            for layout in ("auto", "fixed"):
                for shape in SHAPES:
                    control = table(kind, "collapse", layout, shape)
                    for padding in PADDINGS:
                        with self.subTest(kind=kind, layout=layout, shape=shape, padding=padding):
                            styled = table(kind, "collapse", layout, shape + padding)
                            self.assertEqual(rows(styled), rows(control))
                            self.assertEqual(lines(styled), lines(control))

    def test_cell_padding_and_border_are_kept(self):
        cell = "box-sizing:border-box;padding:6px;border:3px solid red"
        for kind in KINDS:
            control = table(kind, "collapse", "auto", "", cell)
            with self.subTest(kind=kind):
                self.assertEqual(rows(table(kind, "collapse", "auto", "padding:12px", cell)), rows(control))
                self.assertNotEqual(rows(control), rows(table(kind, "collapse", "auto", "", "border:2px solid")))

    def test_caption_padding_still_applies(self):
        # caption は両モデルで padding が効く（表自身の padding とは別）。
        for mode in ("collapse", "separate"):
            plain = table("table", mode, "auto", "", caption="<caption>cap</caption>")
            padded = table("table", mode, "auto", "", caption='<caption style="padding:12px">cap</caption>')
            with self.subTest(mode=mode):
                self.assertNotEqual(rows(padded), rows(plain))
            both = table("table", mode, "auto", "padding:10px", caption='<caption style="padding:12px">cap</caption>')
            if mode == "collapse":
                self.assertEqual(rows(both), rows(padded))

    def test_table_border_and_margin_still_apply(self):
        for shape in ("border:3px solid blue;", "margin:8px;"):
            with self.subTest(shape=shape):
                self.assertNotEqual(rows(table("table", "collapse", "auto", shape)), rows(table("table", "collapse", "auto", "")))
        self.assertTrue(lines(table("table", "collapse", "auto", "border:3px solid blue;")))


class SeparateKeepsTablePaddingTests(unittest.TestCase):
    def test_separate_applies_the_padding(self):
        for kind in KINDS:
            for layout in ("auto", "fixed"):
                control = rows(table(kind, "separate", layout, "width:300px;"))
                with self.subTest(kind=kind, layout=layout):
                    shifted = rows(table(kind, "separate", layout, "width:300px;padding:10px"))
                    self.assertNotEqual(shifted, control)
                    # 先頭の文字は左へ 10px、上へ 10px 内側になる。
                    self.assertEqual(shifted[0][1] - control[0][1], 10)
                    self.assertEqual(shifted[0][2] - control[0][2], 10)

    def test_separate_padding_with_border_box_and_height(self):
        html = table("table", "separate", "auto", "box-sizing:border-box;width:300px;height:200px;border:3px solid blue;")
        self.assertNotEqual(rows(html.replace("blue;", "blue;padding:12px")), rows(html))


class UnchangedTests(unittest.TestCase):
    def test_inherited_collapse_does_not_reach_a_separate_nested_table(self):
        # border-collapse は継承する。入れ子の表が separate を指定していれば、その表自身の padding は効く。
        html = ('<table style="border-collapse:collapse"><tr><td><table style="border-collapse:separate;PAD">'
                '<tr><td>a</td></tr></table></td></tr></table>')
        self.assertNotEqual(rows(html.replace("PAD", "padding:10px")), rows(html.replace("PAD", "")))
        inherited = ('<table style="border-collapse:collapse"><tr><td><table style="PAD">'
                     '<tr><td>a</td></tr></table></td></tr></table>')
        self.assertEqual(rows(inherited.replace("PAD", "padding:10px")), rows(inherited.replace("PAD", "")))


if __name__ == "__main__":
    unittest.main()
