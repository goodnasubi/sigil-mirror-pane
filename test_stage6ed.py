"""段6ed　セルの min-width / max-width: fit-content(<長さ>) の余白・枠線換算が仕様どおりであることの固定。

仕様確認（着手時）:
- CSS Sizing 4 §3.2: fit-content(<length-percentage>) は
  min(max-content, max(min-content, stretch(<length-percentage>)))。
- CSS Box Sizing 3 §3.3: box-sizing の影響を受ける値には素の <length-percentage> だけでなく
  fit-content() のような関数記法の中の値も含まれる。content-box では内容寸法、border-box では外寸。
- CSS Tables 3 §3.8.2: セルの width / min-width / max-width は box-sizing に応じて余白・枠線を差し引いた
  値（offsets-adjusted）で列の内在幅へ入り、外寸は余白・枠線を加えたものになる。

つまり content-box の fit-content(64px) は内容幅 64px（外寸は余白・枠線の分だけ広い）が仕様どおりで、
現行実装（段6dy）もそうなっている。同じ数値の長さ指定 max-width:64px と外寸がずれるのは、Kagami が
段6by 以来セルの長さの min-width / max-width を列幅そのもの（外寸）として扱う近似を採っているためで、
fit-content 側の誤りではない。長さ指定側の換算は影響範囲が大きいため本段では変えず（範囲外として報告）、
ここでは fit-content 側が仕様どおりであることを、余白・枠線分だけ大きい長さ指定との一致で固定する。
border-box では引数が外寸なので、同じ数値の長さ指定と一致する。width 側（段6dx）も長さ指定と一致済み。
caption・colspan・固定配置の width キーワード・高さ側は従来どおり。
"""

import unittest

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


class FitContentLengthTests(unittest.TestCase):
    def test_content_box_argument_is_the_content_width(self):
        # 引数 64px は内容幅。列幅・折り返し・次のセルの位置は、余白・枠線 16px 分だけ大きい
        # 長さ指定 80px と一致し、同じ数値の 64px とは一致しない（ずれは長さ指定側の近似による）。
        for name in TEMPLATES:
            with self.subTest(template=name):
                fit = render(name, "max-width:fit-content(64px)")
                length = render(name, "max-width:80px")
                # 対象セルの折り返しと次のセルの位置（x=96）が一致する。css-table / inline-table / nested では
                # 表全体の幅配分で隣の列の折り返しだけが変わるため、対象セルに絞って比べる。
                self.assertEqual([r for r in fit if r[1] == 8], [r for r in length if r[1] == 8])
                self.assertIn(96, {x for _, x, _ in fit})
                self.assertNotEqual(fit, render(name, "max-width:64px"))

    def test_minimum_content_box_argument_is_the_content_width(self):
        # 下限が上限に勝つ競合（段6ea・6ebの向き）でも同じ換算になる。
        for name in TEMPLATES:
            with self.subTest(template=name):
                self.assertEqual(render(name, "min-width:fit-content(128px);max-width:64px"),
                                 render(name, "min-width:144px;max-width:64px"))

    def test_calc_argument(self):
        for name in ("padding-auto", "padding-fixed"):
            with self.subTest(template=name):
                self.assertEqual(render(name, "max-width:fit-content(calc(32px + 32px))"),
                                 render(name, "max-width:80px"))

    def test_measured_values(self):
        # 着手時の実測（padding:8px）。ViewerError にはならない。
        self.assertEqual(fingerprint(render("padding-auto", "max-width:fit-content(64px)")), (12, (8, 96)))
        self.assertEqual(fingerprint(render("padding-auto", "max-width:64px")), (15, (8, 80)))
        self.assertEqual(fingerprint(render("padding-fixed", "max-width:fit-content(64px)")), (12, (8, 96)))
        self.assertEqual(fingerprint(render("padding-auto", "min-width:fit-content(128px);max-width:64px")),
                         (8, (8, 160)))

    def test_border_box_argument_is_the_outer_width(self):
        # border-box では引数が外寸なので、同じ数値の長さ指定と一致する。
        for name, template in BORDER_BOX.items():
            with self.subTest(layout=name):
                self.assertEqual(rows(template.replace("{w}", "max-width:fit-content(64px)")),
                                 rows(template.replace("{w}", "max-width:64px")))
                self.assertEqual(rows(template.replace("{w}", "min-width:fit-content(128px);max-width:64px")),
                                 rows(template.replace("{w}", "min-width:128px;max-width:64px")))

    def test_no_padding_or_border_matches_the_same_length(self):
        self.assertEqual(rows(PLAIN.replace("{w}", "max-width:fit-content(64px)")),
                         rows(PLAIN.replace("{w}", "max-width:64px")))

    def test_min_content_floor_is_kept(self):
        # 引数が最小内容幅より小さいときは、式どおり最小内容幅で止まる（長さ指定のような切り詰めはしない）。
        for name in ("padding-auto", "padding-fixed"):
            with self.subTest(template=name):
                self.assertEqual(render(name, "max-width:fit-content(32px)"),
                                 render(name, "max-width:min-content"))
                self.assertNotEqual(render(name, "max-width:fit-content(32px)"),
                                    render(name, "max-width:32px"))


class UnchangedTests(unittest.TestCase):
    def test_width_side_is_unchanged(self):
        # width の fit-content(<長さ>) は段6dx で長さ指定と一致済み。固定配置では従来どおり無視される。
        for name in ("padding-auto",):
            self.assertEqual(render(name, "width:fit-content(64px)"), render(name, "width:64px"))
        self.assertEqual(render("padding-fixed", "width:fit-content(64px)"), render("padding-fixed", ""))

    def test_non_cell_boxes_keep_the_spec_basis(self):
        # セル以外の箱は仕様どおり: content-box では引数も長さも内容幅、border-box では外寸。
        for box in ("padding:8px;", "padding:8px;box-sizing:border-box;"):
            with self.subTest(box=box):
                div = '<div style="%s{w}">%s</div>' % (box, LONG)
                self.assertEqual(rows(div.replace("{w}", "max-width:fit-content(64px)")),
                                 rows(div.replace("{w}", "max-width:64px")))
                self.assertEqual(rows(div.replace("{w}", "min-width:fit-content(128px);max-width:64px")),
                                 rows(div.replace("{w}", "min-width:128px;max-width:64px")))

    def test_caption_colspan_and_second_row_are_unchanged(self):
        caption = ('<table><caption>cap</caption><tr><td style="padding:8px;{w}">%s</td>'
                   '<td>%s</td></tr></table>' % (LONG, SHORT))
        self.assertEqual(rows(caption.replace("{w}", "max-width:fit-content(64px)")),
                         rows(caption.replace("{w}", "max-width:80px")))
        # colspan セルは列幅の上下限の対象外（従来どおり）。
        span = ('<table><tr><td colspan="2" style="padding:8px;{w}">%s</td></tr>'
                '<tr><td>x</td><td>y</td></tr></table>' % LONG)
        self.assertEqual(fingerprint(rows(span.replace("{w}", "max-width:fit-content(64px)"))),
                         (13, (0, 8, 32)))
        # 固定配置の2行目のセルは列幅を決めず、中身の折り返しだけが上限で決まる（従来どおり）。
        second = ('<table style="table-layout:fixed;width:320px"><tr><td>%s</td><td>x</td></tr>'
                  '<tr><td style="padding:8px;{w}">%s</td><td>y</td></tr></table>' % (LONG, LONG))
        self.assertEqual(rows(second.replace("{w}", "max-width:fit-content(64px)")),
                         rows(second.replace("{w}", "max-width:64px")))


if __name__ == "__main__":
    unittest.main()
