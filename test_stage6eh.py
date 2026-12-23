"""段6eh　列・列グループの border を仕様どおり扱う試験。

CSS Tables 3・CSS 2.1 の表モデルでは、border-collapse: separate で枠が付くのはセル・表自身・caption だけで、行・行グループ・
列・列グループの枠は無視される。collapse では列・列グループの枠も競合解決に参加し、太い・線種が上（実線、破線、点線の順）の
ほうが勝ち、同順位ならセル > 行 > 行グループ > 列 > 列グループ > 表の順で勝つ。hidden はその辺のすべての枠に勝つ。
列・列グループの padding は適用されない。ここでは、separate は枠なしの対照例と罫線・配置が一致すること、collapse は
競合解決の結果を雛形ごとに固定する。
"""

import unittest

from test_stage6ca import borders, runs
from test_stage6ef import LONG, SHORT, rows


def lines(html):
    return sorted(tuple(line) for box in borders(html) for line in box[4])


def table(kind, mode, layout, style, display="table", cell=""):
    wrap = f"display:{display};width:300px;table-layout:{layout};border-collapse:{mode}"
    cells = f'<td style="{cell}">{LONG}</td><td style="{cell}">{SHORT}</td>'
    if kind == "col":
        return f'<table style="{wrap}"><col style="{style}"><tr>{cells}</tr></table><p>end</p>'
    if kind == "colgroup":
        return f'<table style="{wrap}"><colgroup style="{style}"><col><col></colgroup><tr>{cells}</tr></table><p>end</p>'
    if kind == "colgroup-span":
        return f'<table style="{wrap}"><colgroup span="2" style="{style}"></colgroup><tr>{cells}</tr></table><p>end</p>'
    cell_div = lambda text: f'<div style="display:table-cell;{cell}">{text}</div>'
    row = f'<div style="display:table-row">{cell_div(LONG)}{cell_div(SHORT)}</div>'
    if kind == "css-col":
        return (f'<div style="{wrap}"><div style="display:table-column;{style}"></div>{row}</div><p>end</p>')
    return (f'<div style="{wrap}"><div style="display:table-column-group;{style}"><div style="display:table-column"></div>'
            f'<div style="display:table-column"></div></div>{row}</div><p>end</p>')


KINDS = ("col", "colgroup", "colgroup-span", "css-col", "css-colgroup")
BORDER = "border:4px solid red;padding:12px"


class SeparateModelTests(unittest.TestCase):
    def test_separate_ignores_column_borders_and_padding(self):
        # 罫線も描かず、配置も枠なしの対照例と一致する（列の padding も効かない）。
        for kind in KINDS:
            for layout in ("auto", "fixed"):
                for display in ("table", "inline-table"):
                    control = table(kind, "separate", layout, "", display)
                    with self.subTest(kind=kind, layout=layout, display=display):
                        for style in (BORDER, "border:8px double blue", "border:2px hidden", "border-left:6px dashed"):
                            styled = table(kind, "separate", layout, style, display)
                            self.assertEqual(rows(styled), rows(control))
                            self.assertEqual(lines(styled), lines(control))

    def test_separate_keeps_the_column_background(self):
        html = table("col", "separate", "auto", "background-color:#ff0000;border:4px solid blue")
        self.assertEqual(lines(html), [])
        self.assertTrue(any("fills" in run for run in runs(html)))

    def test_cell_borders_still_drawn_in_separate(self):
        html = table("col", "separate", "auto", BORDER, cell="border:2px solid black")
        self.assertEqual(lines(html), lines(table("col", "separate", "auto", "", cell="border:2px solid black")))
        self.assertTrue(lines(html))


class CollapseModelTests(unittest.TestCase):
    def test_collapse_draws_column_borders_without_insets(self):
        for kind in KINDS:
            for layout in ("auto", "fixed"):
                control = table(kind, "collapse", layout, "")
                styled = table(kind, "collapse", layout, BORDER)
                with self.subTest(kind=kind, layout=layout):
                    self.assertEqual(rows(styled), rows(control))     # padding は適用されない
                    self.assertEqual({line[0] for line in lines(styled)}, {0, 1, 2, 3})
                    self.assertTrue(all(line[1:] == (4, "solid", "#ff0000") for line in lines(styled)))
                    self.assertEqual(lines(control), [])

    def test_collapse_column_border_widens_the_column(self):
        html = ('<table style="border-collapse:collapse"><col style="COL"><tr>'
                f'<td style="max-width:72px">{LONG}</td><td>{SHORT}</td></tr></table>')
        self.assertEqual(sorted({x for _, x, _ in rows(html.replace("COL", "border-left:8px solid"))}), [0, 96])
        self.assertEqual(sorted({x for _, x, _ in rows(html.replace("COL", ""))}), [0, 80])

    def test_priority_of_elements(self):
        def build(col="", group="", row="", body="", cell="", whole=""):
            return (f'<table style="border-collapse:collapse;{whole}"><colgroup style="{group}"><col style="{col}"></colgroup>'
                    f'<tbody style="{body}"><tr style="{row}"><td style="{cell}">a</td></tr></tbody></table>')

        def top(width, style, color):
            return f"border-top:{width}px {style} {color}"
        red, blue = top(4, "solid", "red"), top(4, "solid", "blue")
        cases = (
            (dict(col=red), (4, "solid", "#ff0000")),
            (dict(group=red), (4, "solid", "#ff0000")),
            (dict(col=red, group=blue), (4, "solid", "#ff0000")),                       # 列 > 列グループ
            (dict(col=red, whole=blue), (4, "solid", "#ff0000")),                       # 列 > 表
            (dict(group=red, whole=blue), (4, "solid", "#ff0000")),                     # 列グループ > 表
            (dict(col=red, row=blue), (4, "solid", "#0000ff")),                         # 行 > 列
            (dict(col=red, body=blue), (4, "solid", "#0000ff")),                        # 行グループ > 列
            (dict(col=red, cell=blue), (4, "solid", "#0000ff")),                        # セル > 列
            (dict(col=top(8, "solid", "red"), row=blue), (8, "solid", "#ff0000")),      # 太いほうが勝つ
            (dict(col=red, whole=top(8, "solid", "blue")), (8, "solid", "#0000ff")),    # 太い表の罫線が列の罫線に勝つ
            (dict(group=red, whole=top(8, "solid", "blue")), (8, "solid", "#0000ff")),
            (dict(col=top(4, "dotted", "red"), group=blue), (4, "solid", "#0000ff")),   # 同じ太さなら実線の列グループが勝つ
            (dict(col=red, row=top(4, "dotted", "blue")), (4, "solid", "#ff0000")),     # 実線の列が点線の行に勝つ
            (dict(col=top(4, "none", "red"), whole=blue), (4, "solid", "#0000ff")),     # none は線を作らない
            (dict(col=top(2, "solid", "red"), group=top(6, "solid", "blue")), (6, "solid", "#0000ff")),
        )
        for kwargs, expected in cases:
            with self.subTest(**kwargs):
                self.assertEqual(lines(build(**kwargs)), [(0,) + expected])

    def test_hidden_suppresses_every_border_of_the_edge(self):
        hidden, red = "border-top:1px hidden", "border-top:4px solid red"

        def build(**fields):
            style = {key: fields.get(key, "") for key in "wgcre"}
            return (f'<table style="border-collapse:collapse;{style["w"]}"><colgroup style="{style["g"]}">'
                    f'<col style="{style["c"]}"></colgroup><tr style="{style["r"]}"><td style="{style["e"]}">a</td></tr></table>')

        for fields in (dict(c=hidden, e=red), dict(g=hidden, r=red), dict(e=hidden, c=red), dict(r=hidden, g=red),
                       dict(w=hidden, c=red), dict(w=hidden, g=red), dict(g=hidden, c=red), dict(c=hidden, g=red)):
            with self.subTest(fields=fields):
                self.assertEqual(lines(build(**fields)), [])
        self.assertEqual(lines(build(c=red)), [(0, 4, "solid", "#ff0000")])


class LayoutUnchangedTests(unittest.TestCase):
    def test_layouts_with_border_box_and_nesting(self):
        for mode in ("separate", "collapse"):
            for cell in ("", "box-sizing:border-box;padding:6px;border:2px solid"):
                html = table("col", mode, "auto", "X", cell=cell)
                nested = f'<table><tr><td>{html}</td></tr></table>'
                with self.subTest(mode=mode, cell=cell):
                    self.assertEqual(rows(html.replace("X", BORDER)), rows(html.replace("X", "")))
                    self.assertEqual(rows(nested.replace("X", BORDER)), rows(nested.replace("X", "")))

    def test_row_and_group_borders_unchanged(self):
        # 段6eg の行・行グループ: separate は無視、collapse は競合解決に参加する。
        html = ('<table style="border-collapse:MODE"><tbody style="border:4px solid red;padding:6px">'
                '<tr style="border:4px solid blue"><td>a</td></tr></tbody></table>')
        self.assertEqual(lines(html.replace("MODE", "separate")), [])
        self.assertTrue(lines(html.replace("MODE", "collapse")))


if __name__ == "__main__":
    unittest.main()
