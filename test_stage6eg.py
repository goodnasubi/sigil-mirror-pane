"""段6eg　行・行グループの余白と collapse の罫線。"""

import unittest

from test_stage6ca import borders, runs
from test_stage6ef import LONG, SHORT, fingerprint, render, rows


def sample(group, row, mode, layout, display="table", css=False):
    cell = 'border:2px solid;padding:3px;box-sizing:border-box'
    parts = (f'<{group} style="GROUP"><tr style="{row}"><td style="{cell}">{LONG}</td>'
             f'<td style="{cell}">{SHORT}</td></tr></{group}>')
    if css:
        role = {"thead": "header-group", "tbody": "row-group", "tfoot": "footer-group"}[group]
        for tag, part in ((group, role), ("tr", "row"), ("td", "cell")):
            parts = parts.replace(f'<{tag} style="', f'<div style="display:table-{part};').replace(f'</{tag}>', '</div>')
    tag = "div" if css else "table"
    return (f'<{tag} style="display:{display};width:300px;table-layout:{layout};border-collapse:{mode}">'
            f'{parts}</{tag}><div>end</div>')


def lines(html):
    return [tuple(line) for box in borders(html) for line in box[4]]


class RowEdgesTests(unittest.TestCase):
    def test_html_row_and_group_independently(self):
        html = ('<table style="width:300px;border-collapse:collapse"><tbody style="G"><tr style="R">'
                f'<td style="border:2px solid">{LONG}</td><td style="border:2px solid">{SHORT}</td>'
                '</tr></tbody></table><div>end</div>')
        control = rows(html.replace("G", "").replace("R", ""))
        self.assertEqual(control[-1], ("end", 0, 124))
        self.assertEqual(fingerprint(control[:-1]), (8, (2, 162), 102))
        for part in ("G", "R"):
            styled = html.replace(part, "padding:12px;border:6px solid red").replace("G", "").replace("R", "")
            self.assertEqual(rows(styled), control)
            self.assertIn((0, 6, "solid", "#ff0000"), lines(styled))

    def test_layout_matches_control(self):
        for i, padding in enumerate(("12px 8px 6px 4px", "5%", "calc(5% + 2px)", "-4px", "calc(2px - 8px)", "10px")):
            group = ("thead", "tbody", "tfoot")[i % 3]
            for mode in ("collapse", "separate"):
                style = f'padding:{padding};margin:8px;border:6px solid red'
                html = sample(group, "ROW", mode, ("auto", "fixed")[i % 2],
                              "inline-table" if i in (1, 5) else "table", i >= 3)
                control = html.replace("ROW", "").replace("GROUP", "")
                styled = html.replace("ROW", style).replace("GROUP", style)
                with self.subTest(group=group, mode=mode, padding=padding):
                    self.assertEqual(rows(styled), rows(control))
                    if mode == "separate":
                        self.assertEqual(borders(styled), borders(control))
                    else:
                        self.assertIn((0, 6, "solid", "#ff0000"), lines(styled))

    def test_nested_and_none(self):
        html = ('<table><tr><td><table style="border-collapse:collapse"><tbody style="X">'
                '<tr style="X"><td>a</td></tr></tbody></table></td></tr></table>')
        self.assertEqual(runs(html.replace("X", "padding:12px;border:8px none")), runs(html.replace("X", "")))

    def test_columns_do_not_add_insets(self):
        for mode in ("separate", "collapse"):
            html = (f'<table style="border-collapse:{mode}"><colgroup style="X"><col style="X"></colgroup>'
                    '<tr><td>a</td><td>b</td></tr></table>')
            self.assertEqual(rows(html.replace("X", "padding:10px;border:4px solid")), rows(html.replace("X", "")))

    def test_priority(self):
        html = ('<table style="border-collapse:collapse;border-top:4px solid black">'
                '<col style="border-top:4px solid blue"><tbody style="border-top:GROUP">'
                '<tr style="border-top:ROW"><td style="border-top:CELL">a</td></tr></tbody></table>')
        for group, row, cell, expected in (
                ("4px solid red", "none", "none", "#ff0000"),
                ("4px solid red", "4px solid lime", "none", "#00ff00"),
                ("4px solid red", "4px solid lime", "4px solid white", "#ffffff"),
                ("6px dotted red", "5px solid lime", "4px solid white", "#ff0000"),
                ("5px solid red", "5px dashed lime", "5px dotted white", "#ff0000"),
                ("4px solid red", "1px hidden", "8px solid white", None)):
            with self.subTest(group=group, row=row, cell=cell):
                got = lines(html.replace("GROUP", group).replace("ROW", row).replace("CELL", cell))
                self.assertEqual([line[3] for line in got], [expected] if expected else [])

    def test_group_perimeter_and_adjacent_cell(self):
        html = ('<table style="border-collapse:collapse"><tbody style="border:4px solid red">'
                '<tr style="border-bottom:4px solid blue"><td>a</td></tr>'
                '<tr><td style="border-top:4px solid black">b</td></tr></tbody></table>')
        self.assertCountEqual(lines(html), [(s, 4, "solid", "#ff0000") for s in (0, 1, 1, 2, 3, 3)]
                              + [(0, 4, "solid", "#000000")])

    def test_resolved_width(self):
        html = ('<table style="border-collapse:collapse"><tr style="X">'
                f'<td style="max-width:72px">{LONG}</td><td>{SHORT}</td></tr></table>')
        self.assertEqual(sorted({x for _, x, _ in rows(html.replace("X", "border-left:8px solid"))}), [0, 96])
        self.assertEqual(sorted({x for _, x, _ in rows(html.replace("X", ""))}), [0, 80])

    def test_preserved_limits_and_boxes(self):
        self.assertEqual(fingerprint(render("td", "", "max-width:fit-content(25%)")), (15, (2, 98), 262))
        self.assertEqual(render("td", "", "height:max-content"), render("td", ""))
        html = '<table style="border-collapse:collapse;T"><caption style="C">cap</caption><tr><td>a</td></tr></table>'
        style = "padding:6px;border:4px solid"
        # 段6ei: 期待値の差し替え。collapse の表自身の padding は適用しない（枠線 4px だけが内側へ入る。従来は padding 6px も入っていた）。
        self.assertEqual(rows(html.replace("T", style).replace("C", "")), [("cap", 4, 4), ("a", 4, 24)])
        self.assertEqual(rows(html.replace("T", "").replace("C", style)), [("cap", 10, 10), ("a", 0, 40)])
