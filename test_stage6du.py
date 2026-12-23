"""段6du　表要素自体の width: min-content / max-content / fit-content が自動レイアウトの列幅合計へ反映される。"""

import unittest

from test_stage6ck import spots


def rows(html):
    return [(text, x, y) for text, x, y in spots(html) if text != "│"]


def table(width="", first="aaaa bbbb", second="dd ee", extra=""):
    return (f'<table style="{width}{extra}"><tr><td style="border:2px solid">{first}</td>'
            f'<td style="border:2px solid">{second}</td></tr></table>')


def second_x(html, text="dd ee"):
    return next(x for t, x, _ in rows(html) if t.startswith(text[:2]))


class KeywordTests(unittest.TestCase):
    def test_min_content_shrinks_the_columns_to_the_longest_words(self):
        auto = rows(table(""))
        mini = rows(table("width:min-content"))
        self.assertEqual(auto[0][0], "aaaa bbbb")            # 無指定は 1 行
        self.assertEqual(mini[0][0], "aaaa")                  # 最長語の幅まで縮めて折り返す
        self.assertLess(second_x(table("width:min-content")), second_x(table("")))
        # 列幅の合計は、各列の最小内容幅（空白を含む）の合計と一致する。等価な長さ指定と同じ配置になる。
        self.assertEqual(mini, rows(table("width:176px")))

    def test_issue_example(self):
        html = lambda w: ('<table style="%s"><tr><td style="border:2px solid">aaaa bbbb cccc</td>'
                          '<td style="border:2px solid">dd ee</td></tr></table>' % w)
        first = {w: rows(html(w)) for w in ("", "width:min-content", "width:max-content", "width:fit-content")}
        self.assertEqual(first[""], first["width:max-content"])      # 収まらない max-content は div と同じく幅で抑える
        self.assertEqual(first[""], first["width:fit-content"])
        self.assertEqual(second_x(html("width:min-content")), 98)
        self.assertLess(98, second_x(html("")))

    def test_max_content_keeps_single_lines_when_it_fits(self):
        html = table("width:max-content")
        self.assertEqual([t for t, _, _ in rows(html)], ["aaaa bbbb", "dd ee"])
        self.assertEqual(second_x(table("width:max-content")), 178)
        self.assertGreater(second_x(table("width:max-content")), second_x(table("width:min-content")))
        # 幅 300px の中でも折り返さず、列幅の合計は各列の最大内容幅の合計になる。
        wide = f'<div style="width:300px">{html}</div>'
        self.assertEqual([t for t, _, _ in rows(wide)], ["aaaa bbbb", "dd ee"])

    def test_fit_content_is_min_of_max_content_and_available(self):
        wide = '<div style="width:300px">%s</div>'
        self.assertEqual(rows(wide % table("width:fit-content")), rows(wide % table("width:max-content")))
        narrow = '<div style="width:160px">%s</div>'
        # 狭い利用可能幅では抑えられるが、最小内容幅（min-content）より狭くならない。
        self.assertEqual(rows(narrow % table("width:fit-content")), rows(narrow % table("width:min-content")))
        self.assertEqual(second_x(narrow % table("width:fit-content")), 98)

    def test_div_and_table_agree_on_the_keyword_family(self):
        div = lambda w: rows(f'<div style="width:{w};border:2px solid">aaaa bbbb cccc</div>')
        self.assertEqual([t for t, _, _ in div("min-content")], ["aaaa ", "bbbb ", "cccc"])
        self.assertEqual([t for t, _, _ in div("max-content")], ["aaaa bbbb cccc"])


class StructureTests(unittest.TestCase):
    def test_colspan(self):
        html = lambda w: (f'<table style="{w}"><tr><td colspan="2" style="border:2px solid">aaaa bbbb cccc</td></tr>'
                          '<tr><td>x</td><td>yy zz</td></tr></table>')
        self.assertEqual([t for t, _, _ in rows(html("width:max-content"))], ["aaaa bbbb cccc", "x", "yy zz"])
        self.assertEqual(rows(html("width:max-content")), rows(html("")))
        self.assertEqual([t for t, _, _ in rows(html("width:min-content"))][:3], ["aaaa ", "bbbb ", "cccc"])

    def test_cell_width_and_nested_table(self):
        cell = lambda w: (f'<table style="{w}"><tr><td style="border:2px solid;width:100px">aaaa bbbb</td>'
                          '<td>dd ee</td></tr></table>')
        self.assertEqual(rows(cell("width:max-content")), rows(cell("")))   # セルの指定幅（段6dr）と矛盾しない
        nest = lambda w: f'<table style="{w}"><tr><td>{table(w)}</td><td>zz</td></tr></table>'
        got = rows(nest("width:max-content"))
        self.assertEqual([t for t, _, _ in got], ["aaaa bbbb", "dd ee", "zz"])
        self.assertLess(rows(nest("width:min-content"))[-1][1], got[-1][1])      # 入れ子でも最小内容幅で縮む

    def test_display_table(self):
        html = ('<div style="display:table;width:max-content"><div style="display:table-row">'
                '<div style="display:table-cell">aaaa bbbb</div><div style="display:table-cell">dd ee</div></div></div>')
        self.assertEqual([t for t, _, _ in rows(html)], ["aaaa bbbb", "dd ee"])


class OtherPathsTests(unittest.TestCase):
    # Codex P2: display:table / inline-table / 左右 margin:auto の経路でも、表自身の内在幅を解決する。
    def test_each_placement_path_matches_the_length_equivalent(self):
        for extra in ("display:inline-table;", "margin:0 auto;"):
            with self.subTest(extra=extra):
                self.assertEqual(rows(table(extra + "width:min-content")), rows(table(extra + "width:176px")))
                self.assertEqual(rows(table(extra + "width:max-content")), rows(table(extra)))
        html = lambda w: ('<div style="display:table;%s"><div style="display:table-row">'
                          '<div style="display:table-cell;border:2px solid">aaaa bbbb</div>'
                          '<div style="display:table-cell;border:2px solid">dd ee</div></div></div>' % w)
        self.assertEqual(rows(html("width:min-content")), rows(html("width:176px")))
        self.assertNotEqual(rows(html("width:min-content")), rows(html("")))

    def test_fixed_layout_keeps_the_keyword_as_auto(self):
        # Codex P2: table-layout:fixed は min-content でも従来どおり（キーワードを使わない）。
        for keyword in ("min-content", "max-content", "fit-content"):
            with self.subTest(keyword=keyword):
                self.assertEqual(rows(table(f"table-layout:fixed;width:{keyword}")), rows(table("table-layout:fixed")))


class InlineBoxTests(unittest.TestCase):
    def test_inline_block_in_a_cell_is_measured_at_its_minimum(self):
        # Codex P2: セル内の display:inline-block も最小内容幅で測る（長さ指定と同じ配置）。
        # 行内の箱の最小幅（語）は折り返せないので、列はその幅を下限に保つ（箱は語で折り返し、2列目と重ならない）。
        box = '<span style="display:inline-block">aaaa bbbb</span>'
        got = rows(table("width:min-content", first=box))
        self.assertEqual([t for t, _, _ in got[:2]], ["aaaa ", "bbbb"])
        self.assertLess(second_x(table("width:min-content", first=box)), second_x(table("", first=box)))
        self.assertGreaterEqual(second_x(table("width:min-content", first=box)), got[0][1] + 5 * 16)


class NowrapTests(unittest.TestCase):
    def test_nowrap_text_is_not_split_at_spaces(self):
        # Codex P2: white-space:nowrap の文字列は空白で折り返せないので、最小内容幅を過小評価しない（重ならない）。
        box = '<span style="white-space:nowrap">aaaa bbbb</span>'
        got = rows(table("width:min-content", first=box))
        self.assertEqual(got[0][0], "aaaa bbbb")
        self.assertGreaterEqual(second_x(table("width:min-content", first=box)), got[0][1] + 9 * 16)


class KeepAllTests(unittest.TestCase):
    def test_keep_all_japanese_is_not_split_between_characters(self):
        # Codex P2: word-break:keep-all の日本語は文字の間で折り返せないので、最小内容幅の途中で区切らない（重ならない）。
        box = '<span style="word-break:keep-all">あいうえお</span>'
        got = rows(table("width:min-content", first=box))
        self.assertEqual(got[0][0], "あいうえお")
        self.assertGreaterEqual(second_x(table("width:min-content", first=box)), got[0][1] + 5 * 16)


class RedistributionTests(unittest.TestCase):
    def test_columns_keep_their_minimum_when_shrunk(self):
        # Codex P2: 列幅の再配分でも列ごとの最小内容幅を下限にする（折り返せない内容が隣の列と重ならない）。
        box = '<span style="word-break:keep-all">あいうえおかきくけこ</span>'
        html = table("width:min-content", first=box, second="dd ee ff gg hh ii")
        got = rows(html)
        self.assertEqual(got[0][0], "あいうえおかきくけこ")
        self.assertGreaterEqual(second_x(html, "dd"), got[0][1] + 10 * 16)


class SpanRedistributionTests(unittest.TestCase):
    def test_colspan_cell_keeps_its_minimum_when_shrunk(self):
        # Codex P2: 折り返せない colspan セルの最小内容幅も、再配分の下限に含める（隣のセルの罫線と重ならない）。
        html = ('<table style="width:min-content"><tr><td colspan="2" style="border:2px solid;white-space:nowrap">abcdefghij</td>'
                '<td style="border:2px solid">dd ee ff gg hh ii</td></tr><tr><td>x</td><td>y</td><td>z</td></tr></table>')
        got = rows(html)
        self.assertEqual(got[0][0], "abcdefghij")
        self.assertGreaterEqual(second_x(html, "dd"), got[0][1] + 10 * 16 + 2)


    def test_crossing_colspan_cells_share_the_columns(self):
        # Codex P2: 列を共有する交差した colspan セルでも、下限の合計が過大にならず、どちらも重ならない。
        html = ('<table style="width:min-content"><tr><td>x</td><td colspan="2" style="border:2px solid;white-space:nowrap">abcdefghijk</td></tr>'
                '<tr><td colspan="2" style="border:2px solid;white-space:nowrap">klmnopqrstu</td>'
                '<td style="border:2px solid">dd ee ff gg hh ii</td></tr>'
                '<tr><td>x</td><td>aaaaaaaaaa</td><td>z</td></tr></table>')
        got = rows(html)
        first = next(x for t, x, _ in got if t == "klmnopqrstu")
        self.assertGreaterEqual(second_x(html, "dd"), first + 11 * 16 + 2)


class UnchangedTests(unittest.TestCase):
    def test_other_widths_and_layouts(self):
        base = rows(table(""))
        self.assertEqual(rows(table("width:auto")), base)
        self.assertEqual(rows(table("table-layout:fixed;width:max-content")), rows(table("table-layout:fixed")))
        self.assertEqual(rows(table("width:fit-content(100px)")), rows(table("width:min-content")))
        self.assertEqual(rows(table("width:176px")), rows(table("width:min-content")))

    def test_cell_keywords_caption_and_min_max_keywords_are_unchanged(self):
        cell = ('<table><tr><td style="border:2px solid;width:min-content">aaaa bbbb</td><td>dd ee</td></tr></table>')
        # 段6dx: セルの width の内在寸法キーワードは対応した（期待値の差し替え。test_stage6dx.py で固定）。
        self.assertNotEqual(rows(cell), rows(cell.replace("width:min-content", "")))
        self.assertEqual(rows(cell), rows(cell.replace("width:min-content", "width:80px")))
        caption = '<table style="width:max-content"><caption>caption text long</caption><tr><td>a</td><td>b</td></tr></table>'
        self.assertEqual(rows(caption)[0], ("caption text long", 0, 0))
        limit = table("min-width:min-content;max-width:max-content")
        self.assertEqual(rows(limit), rows(table("")))

    def test_invalid_declaration_keeps_the_next_rule(self):
        self.assertEqual(rows(table("width:bogus;width:min-content")), rows(table("width:min-content")))
        self.assertEqual(rows(table("width:min-content;width:bogus")), rows(table("width:min-content")))


if __name__ == "__main__":
    unittest.main()
