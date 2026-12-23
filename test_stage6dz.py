"""段6dz　自動レイアウトの表のセルの fit-content（引数なし）の利用できる幅を、表の幅から他の列の優先幅を引いた残りにする。"""

import unittest

from test_stage6du import rows

LONG = "aa bb cc dd ee ff gg hh ii jj kk ll mm nn"    # 最小内容幅 3 字、最大内容幅 41 字
SHORT = "iiii jjjj kk"                                  # 最小内容幅 5 字、最大内容幅 12 字（枠線を含めて 13 字）
CELL = '<td style="border:2px solid;{w}">%s</td>' % LONG
OTHER = '<td style="border:2px solid">%s</td>' % SHORT

TEMPLATES = {
    "plain": '<table><tr>%s%s</tr></table>' % (CELL, OTHER),
    "table-width-100": '<table style="width:100%%"><tr>%s%s</tr></table>' % (CELL, OTHER),
    "table-width-px": '<table style="width:300px"><tr>%s%s</tr></table>' % (CELL, OTHER),
    "margin-auto": '<table style="margin:0 auto"><tr>%s%s</tr></table>' % (CELL, OTHER),
    "inline-table": '<table style="display:inline-table"><tr>%s%s</tr></table>' % (CELL, OTHER),
    "th": '<table><tr>%s%s</tr></table>' % (CELL.replace("td", "th"), OTHER),
    "css-table": ('<div style="display:table"><div style="display:table-row">'
                  '<div style="display:table-cell;border:2px solid;{w}">%s</div>'
                  '<div style="display:table-cell;border:2px solid">%s</div></div></div>' % (LONG, SHORT)),
    "col": '<table><col><col style="width:120px"><tr>%s%s</tr></table>' % (CELL, OTHER),
    "other-width": '<table><tr>%s%s</tr></table>' % (CELL, OTHER.replace("border", "width:160px;border")),
    "other-percent": '<table style="width:300px"><tr>%s%s</tr></table>' % (CELL, OTHER.replace("border", "width:50%;border")),
    "other-min-width": '<table><tr>%s%s</tr></table>' % (CELL, OTHER.replace("border", "min-width:160px;border")),
    "border-box": '<table><tr>%s%s</tr></table>' % (CELL.replace("{w}", "box-sizing:border-box;padding:6px;{w}"), OTHER),
    "padding": '<table><tr>%s%s</tr></table>' % (CELL.replace("{w}", "padding:6px;{w}"), OTHER),
    "second-row": ('<table><tr>%s%s</tr><tr><td style="border:2px solid">x</td>'
                   '<td style="border:2px solid">yy zz yy ww</td></tr></table>' % (CELL, OTHER)),
    "nested": '<table><tr><td>' + '<table><tr>%s%s</tr></table>' % (CELL, OTHER) + '</td><td>q</td></tr></table>',
    "three": '<table><tr>%s%s<td style="border:2px solid">mm nn oo</td></tr></table>' % (CELL, OTHER),
}

# 等価な長さ指定（利用できる幅から決まる幅。width は内容幅、max-width / min-width も段6ee で内容寸法として換算する。
# padding 雛形は余白・枠線 16px を引いた 80px）。
NARROW = ("table-width-px", "other-percent", "nested", "three")
EQUIVALENT = {
    "width": {name: ("52px" if name in NARROW else "100px" if name == "border-box" else "84px") for name in TEMPLATES},
    "max-width": {name: ("64px" if name in NARROW else "100px" if name == "border-box" else "80px" if name == "padding" else "96px") for name in TEMPLATES},
}
EQUIVALENT["min-width"] = EQUIVALENT["max-width"]


def render(name, style):
    return rows(TEMPLATES[name].replace("{w}", style))


class MinimalExampleTests(unittest.TestCase):
    def test_the_target_column_wraps_at_the_width_left_by_the_other_column(self):
        none = render("plain", "")
        fit = render("plain", "width:fit-content")
        # 着手前は fit-content が列幅（縮小配分の取り分）を基準にしていて、無指定と同じだった。
        self.assertNotEqual(fit, none)
        self.assertEqual(fit, render("plain", "width:84px"))
        # 短い列の位置は変わらない。対象のセルは 1 行ずつ短く折り返される。
        self.assertEqual([r for r in fit if r[0].startswith("iiii")], [r for r in none if r[0].startswith("iiii")])
        self.assertGreater(len(fit), len(none))

    def test_it_stays_within_the_min_and_max_content_widths(self):
        # 利用できる幅が最大内容幅以上なら最大内容幅、最小内容幅以下なら最小内容幅。
        fits = '<table><tr>%s<td style="border:2px solid">x</td></tr></table>' % CELL.replace(LONG, "aa bb cc")
        self.assertEqual(rows(fits.replace("{w}", "width:fit-content")), rows(fits.replace("{w}", "")))
        wide = '<table><tr>%s<td style="border:2px solid;width:288px">x</td></tr></table>' % CELL
        self.assertEqual(rows(wide.replace("{w}", "width:fit-content")), rows(wide.replace("{w}", "width:48px")))


class EquivalentLengthTests(unittest.TestCase):
    def test_width(self):
        for name in TEMPLATES:
            with self.subTest(template=name):
                length = EQUIVALENT["width"][name]
                self.assertEqual(render(name, "width:fit-content"), render(name, "width:" + length))
                self.assertNotEqual(render(name, "width:fit-content"), render(name, ""))

    def test_max_width(self):
        for name in TEMPLATES:
            with self.subTest(template=name):
                length = EQUIVALENT["max-width"][name]
                self.assertEqual(render(name, "max-width:fit-content"), render(name, "max-width:" + length))
                self.assertNotEqual(render(name, "max-width:fit-content"), render(name, ""))

    def test_min_width(self):
        # 下限は max-width で縮めた分を押し戻す。
        for name in TEMPLATES:
            with self.subTest(template=name):
                length = EQUIVALENT["min-width"][name]
                self.assertEqual(render(name, "max-width:40px;min-width:fit-content"),
                                 render(name, "max-width:40px;min-width:" + length))
                self.assertNotEqual(render(name, "max-width:40px;min-width:fit-content"), render(name, "max-width:40px"))

    def test_min_width_wins_over_max_width(self):
        for name in ("plain", "th"):
            with self.subTest(template=name):
                # min-width が勝つ（上限が下限より小さいとき、下限の幅になる）。宣言の順序には依らない。
                self.assertNotEqual(render(name, "max-width:min-content;min-width:fit-content"),
                                    render(name, "max-width:min-content"))
                self.assertEqual(render(name, "min-width:fit-content;max-width:min-content"),
                                 render(name, "max-width:min-content;min-width:fit-content"))

    def test_width_with_bounds(self):
        for name in ("plain", "table-width-px"):
            with self.subTest(template=name):
                self.assertEqual(render(name, "width:fit-content;max-width:60px"), render(name, "width:60px;max-width:60px"))
                # 同じ利用できる幅から決まるので、width と min-width は同じ長さになる。
                self.assertEqual(render(name, "width:fit-content;min-width:fit-content"),
                                 render(name, "width:{0};min-width:{0}".format("88px" if name == "plain" else "56px")))


class FallbackTests(unittest.TestCase):
    def test_negative_calc_falls_back_to_the_previous_fit_content(self):
        # Codex 指摘: 配置時に負になる calc() の引数は、直前の fit-content（引数なし）へ戻る。戻った先にも利用できる幅を適用する。
        bad = "fit-content(calc(1% - 100px))"
        for name in ("plain", "table-width-px"):
            for prefix, own in (("width:", "width:fit-content"), ("max-width:", "max-width:fit-content"),
                                ("width:20px;min-width:", "width:20px;min-width:fit-content")):
                with self.subTest(template=name, style=own):
                    self.assertEqual(render(name, "%sfit-content;%s%s" % (prefix, prefix.split(";")[-1], bad)), render(name, own))
                    self.assertNotEqual(render(name, own), render(name, ""))


    def test_an_overridden_fit_content_is_not_counted(self):
        # Codex 指摘: calc() が正でフォールバックしないとき、後勝ちで上書きされた過去の fit-content は、実際に有効な指定ではない。
        # 別の列にあっても複数列の循環と判定せず、過去の宣言があるかないかで配置を変えない。
        for prefix in ("width:", "max-width:"):
            with self.subTest(prefix=prefix):
                other = OTHER.replace("border", "{o}border")
                html = '<table><tr>%s%s</tr></table>' % (CELL.replace("{w}", prefix + "fit-content"), other)
                good = prefix + "fit-content(calc(1% + 100px))"
                with_old = rows(html.replace("{o}", "%sfit-content;%s;" % (prefix, good)))
                without = rows(html.replace("{o}", good + ";"))
                self.assertEqual(with_old, without)
                self.assertNotEqual(without, rows(html.replace("{o}", "").replace("{w}", "")))


    def test_the_sign_of_calc_may_depend_on_the_width_it_is_resolved_against(self):
        # Codex 指摘: 表の幅では正、配置される列の幅では負になる calc()（calc(100% - 200px)）は、配置時に fit-content（引数なし）へ戻る。
        # 利用できる幅は、配置で有効になる指定に合わせて適用する。
        for name in ("plain", "th"):
            with self.subTest(template=name):
                self.assertEqual(render(name, "width:fit-content;width:fit-content(calc(100% - 200px))"),
                                 render(name, "width:fit-content"))
                self.assertNotEqual(render(name, "width:fit-content"), render(name, ""))

    def test_a_fallback_in_another_column_counts_as_circular(self):
        # Codex 指摘: 別の列のセルが配置時に fit-content（引数なし）へ戻るなら、複数の列で fit-content が有効なので循環として現行維持。
        def table(second, tag="td"):
            first = CELL.replace("{w}", "width:fit-content").replace("td", tag)
            other = OTHER.replace("border", second + ";border").replace("td", tag)
            return "<table><tr>%s%s</tr></table>" % (first, other)
        for tag in ("td", "th"):
            with self.subTest(tag=tag):
                self.assertEqual(rows(table("width:fit-content;width:fit-content(calc(100% - 200px))", tag)),
                                 rows(table("width:fit-content", tag)))
                # 配置時の列の幅でも正のままなら、上書きされた過去の宣言は数えない（単一の列として新しい解決を適用する）。
                self.assertEqual(rows(table("width:fit-content;width:fit-content(calc(1% + 100px))", tag)),
                                 rows(table("width:fit-content(calc(1% + 100px))", tag)))

    def test_many_fallbacks_do_not_recurse(self):
        # Codex 指摘: 負になる指定が多数連続しても、再帰せずに（ループで）解く。入力の上限内の文書で表示できなくなってはならない。
        chain = "max-width:fit-content;" + "max-width:fit-content(calc(1% - 100px));" * 1100
        self.assertEqual(render("plain", chain), render("plain", "max-width:fit-content"))


class OtherColumnsTests(unittest.TestCase):
    def test_wider_other_columns_leave_less(self):
        # 他の列に width を与えて優先幅を広げると、残りが減る（最小内容幅で下げ止まる）。
        narrow = render("plain", "width:fit-content")
        html = TEMPLATES["plain"].replace(OTHER, OTHER.replace("border", "width:224px;border"))
        wide = rows(html.replace("{w}", "width:fit-content"))
        self.assertEqual(wide, rows(html.replace("{w}", "width:72px")))
        self.assertNotEqual(wide, narrow)

    def test_other_cells_in_the_column_do_not_matter(self):
        # 同じ列の他の行のセルは、列の優先幅に含まれるだけ（対象列以外の列の幅だけを引く）。
        html = ('<table><tr>%s%s</tr><tr><td style="border:2px solid">x y z</td>'
                '<td style="border:2px solid">w</td></tr></table>' % (CELL, OTHER))
        self.assertEqual(rows(html.replace("{w}", "width:fit-content")), rows(html.replace("{w}", "width:84px")))


class CircularCasesTests(unittest.TestCase):
    def test_unchanged(self):
        # 基準が循環する配置は従来どおり（fit-content は列幅を基準にして、無指定と同じ）。
        both = '<table><tr>%s%s</tr></table>' % (CELL, OTHER.replace("border", "width:fit-content;border"))
        self.assertEqual(rows(both.replace("{w}", "width:fit-content")), render("plain", ""))
        span = ('<table><tr><td colspan="2" style="border:2px solid;{w}">%s</td></tr><tr>%s%s</tr></table>'
                % (LONG, OTHER, OTHER))
        for style in ("width:fit-content", "min-width:fit-content", "max-width:fit-content"):
            with self.subTest(style=style):
                self.assertEqual(rows(span.replace("{w}", style)), rows(span.replace("{w}", "")))
        for width in ("min-content", "max-content", "fit-content", "fit-content(200px)"):
            with self.subTest(table=width):
                html = '<table style="width:%s"><tr>%s%s</tr></table>' % (width, CELL, OTHER)
                self.assertEqual(rows(html.replace("{w}", "width:fit-content")), rows(html.replace("{w}", "")))
                self.assertEqual(rows(html.replace("{w}", "max-width:fit-content")), rows(html.replace("{w}", "")))

    def test_two_columns_with_the_keyword_in_different_rows(self):
        html = ('<table><tr><td style="border:2px solid;width:fit-content">%s</td><td style="border:2px solid">%s</td></tr>'
                '<tr><td style="border:2px solid">aa bb</td><td style="border:2px solid;width:fit-content">%s</td></tr></table>'
                % (LONG, SHORT, SHORT))
        self.assertEqual(rows(html), rows(html.replace(";width:fit-content", "")))

    def test_fixed_layout_and_caption(self):
        html = '<table style="table-layout:fixed"><tr>%s%s</tr></table>' % (CELL, OTHER)
        self.assertEqual(rows(html.replace("{w}", "width:fit-content")), rows(html.replace("{w}", "")))
        # 段6ec: 期待値の差し替え。固定配置（width が auto の表は自動配置と同じ）でも min-width / max-width のキーワードは反映され、
        # 自動配置と同じ配置になる（従来は fit-content の上下限を無視していた）。
        auto = '<table><tr>%s%s</tr></table>' % (CELL, OTHER)
        for style in ("min-width:fit-content", "max-width:fit-content"):
            with self.subTest(style=style):
                self.assertEqual(rows(html.replace("{w}", style)), rows(auto.replace("{w}", style)))
        cap = '<table><caption style="{c}">%s</caption><tr>%s%s</tr></table>' % (LONG, CELL.replace("{w}", ""), OTHER)
        for style in ("width:fit-content", "max-width:fit-content"):
            with self.subTest(caption=style):
                self.assertEqual(rows(cap.replace("{c}", style)), rows(cap.replace("{c}", "")))


class UnchangedTests(unittest.TestCase):
    def test_other_keywords_and_lengths(self):
        # fit-content(<長さ>)・min-content・max-content、長さ・% の指定は、他の列の幅に影響されない（従来どおり）。
        plain = TEMPLATES["plain"]
        wide = plain.replace(OTHER, OTHER.replace("border", "width:224px;border"))
        for style in ("width:fit-content(100px)", "width:min-content", "width:max-content", "width:100px",
                      "max-width:fit-content(100px)", "max-width:min-content", "max-width:100px"):
            with self.subTest(style=style):
                self.assertEqual([r for r in rows(plain.replace("{w}", style)) if not r[0].startswith(("iiii", "j", "kk"))],
                                 [r for r in rows(wide.replace("{w}", style)) if not r[0].startswith(("iiii", "j", "kk"))])

    def test_no_shrinking_needed(self):
        # 表が幅に収まるときは従来どおり（最大内容幅のまま）。
        html = '<table><tr><td style="border:2px solid;{w}">aa bb cc</td><td style="border:2px solid">dd ee</td></tr></table>'
        for style in ("width:fit-content", "min-width:fit-content", "max-width:fit-content"):
            with self.subTest(style=style):
                self.assertEqual(rows(html.replace("{w}", style)), rows(html.replace("{w}", "")))


if __name__ == "__main__":
    unittest.main()
