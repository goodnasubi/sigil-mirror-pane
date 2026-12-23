"""段6ee　セルの長さの min-width / max-width を content-box の内容寸法として換算する。

段6by 以来、セルの長さの min-width / max-width は列幅そのもの（余白・枠線を含む外寸）として
扱われ、段6ed で仕様どおりと確認された fit-content(<同じ長さ>) と外寸がずれていた。
CSS Tables 3 §3.8.2 では、セルの width / min-width / max-width は box-sizing に応じて
余白・枠線を差し引いた値（offsets-adjusted）で列の内在幅へ入り、外寸は余白・枠線を加えた
ものになる。border-collapse: collapse では各辺の競合解決後の枠線幅の半分を用いる。
本段では長さ・%・calc() の min-width / max-width を内容寸法として余白・枠線を加えて列幅へ
換算し、fit-content(<長さ>) 側も同じ換算（collapse の半分）にそろえる。
box-sizing: border-box は外寸のまま（現行維持）。width 側・caption・colspan・固定配置の
2 行目・高さ側・複数列同時 fit-content（引数なし）の循環は従来どおり。
"""

import unittest

from kagami import layout
from test_stage6du import rows

LONG = "aa bb cc dd ee ff gg hh ii jj kk ll mm nn"    # 最小内容幅 48px（3字）、最大内容幅 656px（41字）
SHORT = "iiii jjjj kk"

# 余白・枠線の合計が 16px（1字分）になる雛形を中心に、自動・固定配置で対照する。
CELL = '<td style="{box}{w}">%s</td>' % LONG
OTHER = '<td>%s</td>' % SHORT
BOXES = {
    "padding": "padding:8px;",
    "border": "border:8px solid;",
    "padding-border": "padding:4px;border:4px solid;",
}
TEMPLATES = {}
for _name, _box in BOXES.items():
    TEMPLATES[_name + "-auto"] = ('<table><tr>' + CELL + OTHER + '</tr></table>').replace("{box}", _box)
    TEMPLATES[_name + "-fixed"] = ('<table style="table-layout:fixed;width:320px"><tr>' + CELL + OTHER
                                   + '</tr></table>').replace("{box}", _box)
TEMPLATES["th-auto"] = TEMPLATES["padding-auto"].replace("<td", "<th", 1).replace("</td>", "</th>", 1)
TEMPLATES["css-table-auto"] = ('<div style="display:table"><div style="display:table-row">'
                               '<div style="display:table-cell;padding:8px;{w}">%s</div>'
                               '<div style="display:table-cell">%s</div></div></div>' % (LONG, SHORT))
TEMPLATES["css-table-fixed"] = TEMPLATES["css-table-auto"].replace(
    'display:table"', 'display:table;table-layout:fixed;width:320px"')
TEMPLATES["inline-table-auto"] = TEMPLATES["padding-auto"].replace("<table>", '<table style="display:inline-table">')
TEMPLATES["nested-auto"] = '<table><tr><td>' + TEMPLATES["padding-auto"] + '</td><td>q</td></tr></table>'
BORDER_BOX = {
    "auto": '<table><tr><td style="padding:8px;box-sizing:border-box;{w}">%s</td><td>%s</td></tr></table>' % (LONG, SHORT),
    "fixed": ('<table style="table-layout:fixed;width:320px"><tr>'
              '<td style="padding:8px;box-sizing:border-box;{w}">%s</td><td>%s</td></tr></table>' % (LONG, SHORT)),
}
PLAIN = '<table><tr><td style="{w}">%s</td><td>%s</td></tr></table>' % (LONG, SHORT)


def render(name, style):
    return rows(TEMPLATES[name].replace("{w}", style))


def fingerprint(result):
    return len(result), tuple(sorted({x for _, x, _ in result}))


class LengthConversionTests(unittest.TestCase):
    def test_length_is_the_content_width(self):
        # 長さ 64px は内容幅。列幅・折り返し・次のセルの位置（x=96）が fit-content(64px) と一致する。
        for name in TEMPLATES:
            with self.subTest(template=name):
                length = render(name, "max-width:64px")
                fit = render(name, "max-width:fit-content(64px)")
                # css-table / inline-table / nested では表全体の幅配分で隣の列の折り返しだけが
                # 変わりうるため、対象セルに絞って比べる（段6ed と同じ対照の取り方）。
                self.assertEqual([r for r in length if r[1] == 8], [r for r in fit if r[1] == 8])
                self.assertIn(96, {x for _, x, _ in length})

    def test_minimum_length_is_the_content_width(self):
        # 下限が上限に勝つ競合（段6ea・6ebの向き）でも同じ換算になる。
        for name in TEMPLATES:
            with self.subTest(template=name):
                self.assertEqual(render(name, "min-width:128px;max-width:64px"),
                                 render(name, "min-width:fit-content(128px);max-width:64px"))

    def test_calc_and_percent_lengths(self):
        for name in ("padding-auto", "padding-fixed"):
            with self.subTest(template=name):
                self.assertEqual(render(name, "max-width:calc(32px + 32px)"),
                                 render(name, "max-width:64px"))
                self.assertEqual(render(name, "min-width:calc(64px + 64px);max-width:64px"),
                                 render(name, "min-width:128px;max-width:64px"))
        # %・calc() の % も内容寸法として余白を加える（fit-content(<割合>) 自体は対象外）。
        self.assertEqual(fingerprint(render("padding-auto", "max-width:20%")), (42, (8, 96)))
        self.assertEqual(render("padding-auto", "max-width:calc(20% + 0px)"),
                         render("padding-auto", "max-width:20%"))

    def test_measured_values(self):
        # 着手時の実測（padding:8px、自動配置。値は行数 / x の集合）。ViewerError にはならない。
        # 換算前は max-width:64px が 15 / (8, 80)、min-width:128px;max-width:64px が 8 / (8, 144) だった。
        self.assertEqual(fingerprint(render("padding-auto", "max-width:64px")), (12, (8, 96)))
        self.assertEqual(fingerprint(render("padding-fixed", "max-width:64px")), (12, (8, 96)))
        self.assertEqual(fingerprint(render("padding-auto", "min-width:128px;max-width:64px")),
                         (8, (8, 160)))

    def test_border_box_length_is_the_outer_width(self):
        # border-box では長さも fit-content(<長さ>) の引数も外寸（現行維持）。
        for name, template in BORDER_BOX.items():
            with self.subTest(layout=name):
                self.assertEqual(rows(template.replace("{w}", "max-width:64px")),
                                 rows(template.replace("{w}", "max-width:fit-content(64px)")))
                self.assertEqual(fingerprint(rows(template.replace("{w}", "max-width:64px"))),
                                 (15, (8, 80)))

    def test_no_padding_or_border_is_unchanged(self):
        self.assertEqual(rows(PLAIN.replace("{w}", "max-width:64px")),
                         rows(PLAIN.replace("{w}", "max-width:fit-content(64px)")))
        self.assertEqual(fingerprint(rows(PLAIN.replace("{w}", "max-width:64px"))), (12, (0, 80)))

    def test_min_content_floor_still_applies_to_fit_content_only(self):
        # fit-content(<長さ>) は式どおり最小内容幅で止まる。長さ指定は内容幅の上限として切り詰める。
        for name in ("padding-auto", "padding-fixed"):
            with self.subTest(template=name):
                self.assertEqual(render(name, "max-width:fit-content(32px)"),
                                 render(name, "max-width:min-content"))
                self.assertNotEqual(render(name, "max-width:32px"),
                                    render(name, "max-width:fit-content(32px)"))


class BorderCollapseTests(unittest.TestCase):
    def test_collapse_uses_half_the_resolved_border(self):
        # collapse では左右とも競合解決後の枠線幅 8px の半分（合計 8px）だけを加える。
        # separate では枠線の全幅（合計 16px）を加える。
        for w in ("max-width:64px", "max-width:fit-content(64px)"):
            with self.subTest(w=w):
                self.assertEqual(fingerprint(rows('<table style="border-collapse:collapse"><tr>'
                                                  '<td style="border:8px solid;%s">%s</td><td>%s</td>'
                                                  '</tr></table>' % (w, LONG, SHORT))),
                                 (15, (8, 80)))
                self.assertEqual(fingerprint(rows('<table style="border-collapse:separate"><tr>'
                                                  '<td style="border:8px solid;%s">%s</td><td>%s</td>'
                                                  '</tr></table>' % (w, LONG, SHORT))),
                                 (12, (8, 96)))

    def test_collapse_resolved_border_comes_from_the_neighbour_and_table(self):
        # 隣のセルの左枠線 16px が勝つ境界では、その半分 8px を右側に数える。
        for w in ("max-width:64px", "max-width:fit-content(64px)"):
            with self.subTest(w=w):
                html = ('<table style="border-collapse:collapse"><tr>'
                        '<td style="border:8px solid;%s">%s</td>'
                        '<td style="border:16px solid">%s</td></tr></table>' % (w, LONG, SHORT))
                self.assertEqual(fingerprint(rows(html)), (15, (8, 88)))
                # 表自身の枠線 16px が左端の境界で勝つ場合も同じ。
                html = ('<table style="border-collapse:collapse;border:16px solid"><tr>'
                        '<td style="border:8px solid;%s">%s</td><td>%s</td></tr></table>'
                        % (w, LONG, SHORT))
                self.assertEqual(fingerprint(rows(html)), (15, (16, 88)))

    def test_collapse_hidden_border_adds_nothing_on_that_side(self):
        for w in ("max-width:64px", "max-width:fit-content(64px)"):
            with self.subTest(w=w):
                html = ('<table style="border-collapse:collapse"><tr>'
                        '<td style="border:8px solid;border-right-style:hidden;%s">%s</td>'
                        '<td>%s</td></tr></table>' % (w, LONG, SHORT))
                self.assertEqual(fingerprint(rows(html)), (15, (8, 80)))

    def test_collapse_rowspan_border_comes_from_every_spanned_row(self):
        # rowspan のセルは、またがる各行の隣接セルと競合解決する。2 行目の隣だけに
        # 太い罫線があっても、1 行目にある場合と同じ列幅になる（レビュー指摘）。
        def right(row):
            cells = ['<td style="border-left:8px solid">x</td>' if row == 1 else '<td>x</td>',
                     '<td style="border-left:8px solid">y</td>' if row == 2 else '<td>y</td>']
            return ('<table style="border-collapse:collapse"><tr>'
                    '<td rowspan="2" style="max-width:69px">%s</td>%s</tr>'
                    '<tr>%s</tr></table>' % (LONG, cells[0], cells[1]))

        def left(row):
            cells = ['<td style="border-right:8px solid">x</td>' if row == 1 else '<td>x</td>',
                     '<td style="border-right:8px solid">y</td>' if row == 2 else '<td>y</td>']
            return ('<table style="border-collapse:collapse"><tr>'
                    '%s<td rowspan="2" style="max-width:69px">%s</td></tr>'
                    '<tr>%s</tr></table>' % (cells[0], LONG, cells[1]))

        self.assertEqual(fingerprint(rows(right(2))), fingerprint(rows(right(1))))
        self.assertEqual(fingerprint(rows(right(2))), (13, (0, 96, 104)))
        self.assertEqual(fingerprint(rows(left(2))), fingerprint(rows(left(1))))
        self.assertEqual(fingerprint(rows(left(2))), (13, (0, 48)))
        # hidden はその行の区間だけを消す。全ての行で hidden ならその辺は 0 になる。
        def hidden(first, second):
            return ('<table style="border-collapse:collapse"><tr>'
                    '<td rowspan="2" style="border-right:8px solid;max-width:69px">%s</td>'
                    '<td style="%s">x</td></tr><tr><td style="%s">y</td></tr></table>'
                    % (LONG, first, second))

        self.assertEqual(fingerprint(rows(hidden("", "border-left-style:hidden"))), (13, (0, 96)))
        self.assertEqual(fingerprint(rows(hidden("border-left-style:hidden",
                                                 "border-left-style:hidden"))), (16, (0, 80)))

    def test_collapse_rowspan_stops_at_tbody_boundary(self):
        def layout(span):
            html = ('<table style="border-collapse:collapse"><tbody><tr>'
                    f'<td rowspan="{span}">a</td><td rowspan="{span}">b</td></tr></tbody>'
                    f'<tbody><tr><td style="max-width:69px">{LONG}</td>'
                    '<td style="border-left:8px solid">x</td></tr></tbody></table>')
            return fingerprint(rows(html))

        self.assertEqual(layout(2), layout(1))
        self.assertEqual(layout(2), (14, (0, 96, 104)))

    def test_collapse_rowspan_counts_empty_rows_of_the_group(self):
        # レビュー指摘: グループ末尾の空行（セルのない tr）も、rowspan が覆う実在の行として罫線の競合に数える。
        # 空行の区間では隣接セルがなく、自身の右 8px の罫線が残る（2 行目に通常の隣接セルがある形と同じ x=96）。
        def table(second, tail="", head=""):
            return ('<table style="border-collapse:collapse">%s<tbody>'
                    f'<tr><td rowspan="2" style="border-right:8px solid;max-width:69px">{LONG}</td>'
                    '<td style="border-left-style:hidden">x</td></tr>'
                    f'{second}</tbody>{tail}</table>' % head)

        trailing = fingerprint(rows(table("<tr></tr>")))
        self.assertEqual(trailing[1], fingerprint(rows(table("<tr><td>y</td></tr>")))[1])   # 行数は y の行の分だけ違う
        self.assertEqual(trailing[1], (0, 96))
        # 次のグループの直前の空行・後ろに別グループが続く形も同じ。
        self.assertEqual(fingerprint(rows(table("<tr></tr>", "<tbody><tr><td>z</td></tr></tbody>")))[1], trailing[1])
        # グループの途中（空行の後に hidden の隣接セルがある行が続く）でも、末尾の空行を足しても変わらない。
        middle = ('<table style="border-collapse:collapse"><tbody>'
                  f'<tr><td rowspan="3" style="border-right:8px solid;max-width:69px">{LONG}</td>'
                  '<td style="border-left-style:hidden">x</td></tr><tr></tr>'
                  '<tr><td style="border-left-style:hidden">y</td></tr>%s</tbody></table>')
        self.assertEqual(fingerprint(rows(middle % "")), fingerprint(rows(middle % "<tr></tr>")))
        # thead が先頭に並べ替えられる形。
        self.assertEqual(fingerprint(rows(table("<tr></tr>", "", "<thead><tr><td>h</td><td>h</td></tr></thead>")))[1],
                         fingerprint(rows(table("<tr><td>y</td></tr>", "", "<thead><tr><td>h</td><td>h</td></tr></thead>")))[1])

    def test_collapse_huge_rowspan_stays_within_the_existing_rows(self):
        # 罫線解決用グリッドは実在する行の範囲だけに展開する。1 行表で rowspan=1000 の
        # セルを 512 個並べても、メモリ上限に達せず表示できる（レビュー指摘）。
        document = ('<table style="border-collapse:collapse"><tr>'
                    + '<td rowspan="1000">x</td>' * 512 + '</tr></table>').encode()
        self.assertTrue(layout(document, 16384))

    def test_collapse_with_padding(self):
        # padding は全幅、枠線は半分を加える。長さ指定と fit-content(<長さ>) が一致する。
        for layout in ("", "table-layout:fixed;width:320px;"):
            with self.subTest(layout=layout):
                html = ('<table style="border-collapse:collapse;%s"><tr>'
                        '<td style="padding:8px;border:8px solid;{w}">%s</td><td>%s</td>'
                        '</tr></table>' % (layout, LONG, SHORT))
                self.assertEqual(rows(html.replace("{w}", "max-width:64px")),
                                 rows(html.replace("{w}", "max-width:fit-content(64px)")))


class UnchangedTests(unittest.TestCase):
    def test_width_side_is_unchanged(self):
        # width 側は段6dx で長さ指定と一致済み（現行維持）。固定配置では従来どおり無視される。
        self.assertEqual(render("padding-auto", "width:64px"),
                         render("padding-auto", "width:fit-content(64px)"))
        self.assertEqual(render("padding-fixed", "width:fit-content(64px)"), render("padding-fixed", ""))

    def test_caption_colspan_and_second_row_are_unchanged(self):
        caption = ('<table><caption>cap</caption><tr><td style="padding:8px;{w}">%s</td>'
                   '<td>%s</td></tr></table>' % (LONG, SHORT))
        self.assertEqual(rows(caption.replace("{w}", "max-width:64px")),
                         rows(caption.replace("{w}", "max-width:fit-content(64px)")))
        # colspan セルは列幅の上下限の換算対象外（従来どおり。段6ed の実測値のまま）。
        span = ('<table><tr><td colspan="2" style="padding:8px;{w}">%s</td></tr>'
                '<tr><td>x</td><td>y</td></tr></table>' % LONG)
        self.assertEqual(fingerprint(rows(span.replace("{w}", "max-width:fit-content(64px)"))),
                         (13, (0, 8, 32)))
        # 固定配置の2行目のセルは列幅を決めず、中身の折り返しだけが上限で決まる（従来どおり）。
        second = ('<table style="table-layout:fixed;width:320px"><tr><td>%s</td><td>x</td></tr>'
                  '<tr><td style="padding:8px;{w}">%s</td><td>y</td></tr></table>' % (LONG, LONG))
        self.assertEqual(rows(second.replace("{w}", "max-width:64px")),
                         rows(second.replace("{w}", "max-width:fit-content(64px)")))


if __name__ == "__main__":
    unittest.main()
