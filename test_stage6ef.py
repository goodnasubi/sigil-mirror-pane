"""段6ef　セルの margin を仕様どおり無視する試験。

CSS Tables 3 では、表の内部要素（セル・行・行グループ・列・列グループ）の margin は適用されない。従来の Kagami は、
td・th の margin を inset として数え、列幅・折り返し・次のセルの位置・行の高さが margin なしの場合とずれていた
（display: table-cell は無視していた）。ここでは、margin のあるセルと無いセルが同じ配置になることを雛形ごとに固定する。
caption・表自身の margin は通常のブロックと同じく効き続ける。
"""

import unittest

from test_stage6du import rows

LONG = "aa bb cc dd ee ff gg hh ii jj kk ll mm nn"    # 最小内容幅 3 字、最大内容幅 41 字
SHORT = "iiii jjjj kk"
CELL = '<td style="border:2px solid;{m}{w}">%s</td>' % LONG
OTHER = '<td style="border:2px solid">%s</td>' % SHORT
FIXED = 'table-layout:fixed;width:300px;'

TEMPLATES = {
    "td": '<table><tr>%s%s</tr></table>' % (CELL, OTHER),
    "th": '<table><tr>%s%s</tr></table>' % (CELL.replace("td", "th"), OTHER),
    "fixed": '<table style="%s"><tr>%s%s</tr></table>' % (FIXED, CELL, OTHER),
    "css-table": ('<div style="display:table"><div style="display:table-row">'
                  '<div style="display:table-cell;border:2px solid;{m}{w}">%s</div>'
                  '<div style="display:table-cell;border:2px solid">%s</div></div></div>' % (LONG, SHORT)),
    "css-fixed": ('<div style="display:table;%s"><div style="display:table-row">'
                  '<div style="display:table-cell;border:2px solid;{m}{w}">%s</div>'
                  '<div style="display:table-cell;border:2px solid">%s</div></div></div>' % (FIXED, LONG, SHORT)),
    "inline-table": '<table style="display:inline-table"><tr>%s%s</tr></table>' % (CELL, OTHER),
    "nested": '<table><tr><td><table><tr>%s%s</tr></table></td><td>q</td></tr></table>' % (CELL, OTHER),
    "padding": '<table><tr>%s%s</tr></table>' % (CELL.replace("{m}", "padding:6px;{m}"), OTHER),
    "border-box": '<table><tr>%s%s</tr></table>' % (CELL.replace("{m}", "box-sizing:border-box;padding:6px;{m}"), OTHER),
    "collapse": '<table style="border-collapse:collapse"><tr>%s%s</tr></table>' % (CELL, OTHER),
    "collapse-fixed": '<table style="border-collapse:collapse;%s"><tr>%s%s</tr></table>' % (FIXED, CELL, OTHER),
    "separate": '<table style="border-collapse:separate;border-spacing:4px"><tr>%s%s</tr></table>' % (CELL, OTHER),
}
MARGINS = ("margin:8px", "margin-left:8px", "margin-top:8px", "margin-bottom:8px", "margin:0 20px",
           "margin:5%", "margin:calc(4px + 4px)", "margin:-4px", "margin:auto")
BOUNDS = ("", "max-width:80px", "min-width:120px", "width:100px", "max-width:fit-content(80px)",
          "min-width:fit-content(120px);max-width:60px", "max-width:min-content")


def render(name, margin, bound=""):
    return rows(TEMPLATES[name].replace("{m}", margin and margin + ";").replace("{w}", bound))


def fingerprint(result):
    return len(result), tuple(sorted({x for _, x, _ in result})), max((y for _, _, y in result), default=0)


class CellMarginIsIgnoredTests(unittest.TestCase):
    def test_margin_does_not_change_the_layout(self):
        # 列幅・折り返し・次のセルの位置・行の高さが、margin なしの対照例と完全に一致する。
        for name in TEMPLATES:
            for bound in BOUNDS:
                control = render(name, "", bound)
                for margin in MARGINS:
                    with self.subTest(template=name, bound=bound, margin=margin):
                        self.assertEqual(render(name, margin, bound), control)

    def test_the_control_layouts_are_not_trivial(self):
        # 対照例の前提: 指定した上下限は配置に効いている（自動配置で見る）。
        self.assertNotEqual(fingerprint(render("td", "", "max-width:80px")), fingerprint(render("td", "")))
        self.assertEqual(fingerprint(render("td", "", "max-width:80px")), (12, (2, 98), 202))
        self.assertEqual(fingerprint(render("td", "margin:8px")), (7, (2, 178), 82))
        self.assertEqual(fingerprint(render("fixed", "margin:8px")), (8, (2, 162), 102))

    def test_margin_does_not_change_lengths_and_fit_content(self):
        # 長さ指定と fit-content(<同じ長さ>) の対照は、margin の有無でずれない。
        for name in ("td", "fixed", "css-table", "border-box", "collapse"):
            for margin in ("", "margin:8px", "margin:0 20px"):
                with self.subTest(template=name, margin=margin):
                    self.assertEqual(render(name, margin, "max-width:fit-content(80px)"),
                                     render(name, margin, "max-width:80px"))

    def test_cell_with_a_block_display_is_not_a_cell(self):
        # display を指定した td は表のセルではない（従来どおり、ブロックの margin が効く）。
        block = '<table><tr><td style="display:block;{m}">%s</td></tr></table>' % LONG
        self.assertNotEqual(rows(block.replace("{m}", "margin-left:16px")), rows(block.replace("{m}", "")))


class MarginOfOtherPartsTests(unittest.TestCase):
    def test_rows_groups_and_columns_ignore_margin(self):
        control = rows('<table><colgroup><col></colgroup><tbody><tr>%s%s</tr></tbody></table>'
                       % (CELL.replace("{m}", "").replace("{w}", "max-width:80px"), OTHER))
        for part in ("tr", "tbody", "colgroup", "col"):
            with self.subTest(part=part):
                html = '<table><colgroup><col></colgroup><tbody><tr>%s%s</tr></tbody></table>' % (
                    CELL.replace("{m}", "").replace("{w}", "max-width:80px"), OTHER)
                html = html.replace("<%s>" % part, '<%s style="margin:12px">' % part, 1)
                self.assertEqual(rows(html), control)

    def test_caption_and_table_margins_still_apply(self):
        # caption は通常のブロックとして、表自身も通常の箱として margin が効く（現行維持）。
        caption = '<table><caption style="{c}">cap</caption><tr><td>a</td></tr></table>'
        self.assertNotEqual(rows(caption.replace("{c}", "margin-left:24px")), rows(caption.replace("{c}", "")))
        table = '<table style="{c}"><tr><td>a</td></tr></table>'
        self.assertNotEqual(rows(table.replace("{c}", "margin-left:24px")), rows(table.replace("{c}", "")))


if __name__ == "__main__":
    unittest.main()
