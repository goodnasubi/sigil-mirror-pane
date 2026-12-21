"""段6cc　リスト・テキスト残り補完（white-space・overflow-wrap / word-break・text-overflow: ellipsis・list-style 系）。"""

import unittest

from kagami import layout, supports_matches


def rows(html, width=160, zoom=100):
    return [(r["text"], r["x"], r["y"]) for r in layout(html.encode(), width, zoom) if r["text"]]


def texts(html, **kw):
    return [t for t, _, _ in rows(html, **kw)]


BOX = '<div style="width:128px;%s">%s</div>'
LONG = "abcd efghijkl mn"


class WhiteSpaceTests(unittest.TestCase):
    def test_default_wraps_at_the_box_width(self):
        self.assertEqual(texts(BOX % ("", LONG)), ["abcd efg", "hijkl mn"])
        self.assertEqual(texts(BOX % ("white-space:normal", LONG)), ["abcd efg", "hijkl mn"])

    def test_nowrap_and_pre_do_not_wrap(self):
        self.assertEqual(texts(BOX % ("white-space:nowrap", LONG)), [LONG])
        self.assertEqual(texts(BOX % ("white-space:pre", LONG)), [LONG])

    def test_nowrap_collapses_spaces_but_pre_keeps_them(self):
        html = '<div style="white-space:%s">a   b\n  c</div>'
        self.assertEqual(texts(html % "nowrap"), ["a b c"])
        self.assertEqual(texts(html % "pre"), ["a   b", "  c"])

    def test_pre_wrap_keeps_spaces_and_newlines_and_wraps(self):
        html = '<div style="white-space:pre-wrap;width:128px">a   b\n  cdefghijklm</div>'
        self.assertEqual(texts(html), ["a   b", "  cdefgh", "ijklm"])

    def test_pre_line_keeps_newlines_and_collapses_spaces(self):
        html = '<div style="white-space:pre-line;width:200px">a   b\n  c\nd</div>'
        self.assertEqual(texts(html), ["a b", "c", "d"])

    def test_pre_element_is_unchanged_without_css(self):
        self.assertEqual(texts("<pre>a   b\n  c</pre>"), ["a   b", "  c"])
        self.assertEqual(texts('<pre style="width:128px">abcdefghijklmnopqrst</pre>'), ["abcdefgh", "ijklmnop", "qrst"])

    def test_css_overrides_the_pre_element_and_is_inherited(self):
        self.assertEqual(texts('<pre style="white-space:normal">a   b\n  c</pre>'), ["a b c"])
        self.assertEqual(texts('<div style="white-space:nowrap;width:128px"><span>abcdefghij</span><span>klmnopqrstu</span></div>'),
                         ["abcdefghijklmnopqrstu"])
        # 子要素で上書きできる。
        self.assertEqual(texts('<div style="white-space:pre"><span style="white-space:normal">a   b</span></div>'), ["a b"])

    def test_br_still_breaks_a_nowrap_line(self):
        self.assertEqual(texts('<div style="white-space:nowrap">a<br>b</div>'), ["a", "b"])

    def test_unsupported_and_invalid_values_are_ignored(self):
        # 段6cd で break-spaces に対応したため、未対応の例は不正な語に差し替えた。
        self.assertEqual(texts(BOX % ("white-space:bogus-spaces", LONG)), ["abcd efg", "hijkl mn"])
        self.assertEqual(texts(BOX % ("white-space:nowrap;white-space:bogus", LONG)), [LONG])

    def test_zoom_200(self):
        got = rows('<div style="width:128px;white-space:nowrap">abcd efghijkl mn</div>', width=320, zoom=200)
        self.assertEqual([t for t, _, _ in got], [LONG])


class WrapTests(unittest.TestCase):
    def test_break_word_break_all_and_anywhere_break_inside_a_long_word(self):
        for decl in ("overflow-wrap:break-word", "overflow-wrap:anywhere", "word-break:break-all"):
            self.assertEqual(texts(BOX % (decl, LONG)), ["abcd efg", "hijkl mn"], decl)

    def test_normal_wraps_after_spaces_and_lets_a_long_word_overflow(self):
        self.assertEqual(texts(BOX % ("overflow-wrap:normal", LONG)), ["abcd ", "efghijkl ", "mn"])
        self.assertEqual(texts(BOX % ("word-break:normal", LONG)), ["abcd ", "efghijkl ", "mn"])
        self.assertEqual(texts(BOX % ("word-break:keep-all", LONG)), ["abcd ", "efghijkl ", "mn"])

    def test_japanese_breaks_between_characters_unless_keep_all(self):
        jp = "日本語のテキストが長く続きます ほげ"
        self.assertEqual(texts(BOX % ("overflow-wrap:normal", jp)), ["日本語のテキスト", "が長く続きます ", "ほげ"])
        self.assertEqual(texts(BOX % ("word-break:keep-all", jp)), ["日本語のテキストが長く続きます ", "ほげ"])

    def test_break_all_wins_over_normal_and_nowrap_wins_over_both(self):
        self.assertEqual(texts(BOX % ("word-break:break-all;overflow-wrap:normal", LONG)), ["abcd efg", "hijkl mn"])
        self.assertEqual(texts(BOX % ("white-space:nowrap;overflow-wrap:break-word", LONG)), [LONG])
        self.assertEqual(texts(BOX % ("white-space:pre;word-break:break-all", LONG)), [LONG])

    def test_pages_that_do_not_use_them_are_unchanged(self):
        self.assertEqual(texts(BOX % ("", LONG)), ["abcd efg", "hijkl mn"])
        self.assertEqual(texts('<p>' + "あ" * 30 + '</p>', width=160), ["あ" * 10, "あ" * 10, "あ" * 10])

    def test_invalid_values_are_ignored(self):
        self.assertEqual(texts(BOX % ("overflow-wrap:bogus;word-break:bogus", LONG)), ["abcd efg", "hijkl mn"])


ELL = "white-space:nowrap;overflow:hidden;text-overflow:ellipsis"


class EllipsisTests(unittest.TestCase):
    def test_overflowing_nowrap_hidden_box_is_cut_with_an_ellipsis(self):
        self.assertEqual(texts(BOX % (ELL, LONG)), ["abcd ef…"])
        self.assertEqual(texts(BOX % (ELL.replace("hidden", "clip"), LONG)), ["abcd ef…"])

    def test_text_that_fits_is_unchanged(self):
        self.assertEqual(texts(BOX % (ELL, "abcd efg")), ["abcd efg"])

    def test_missing_conditions_leave_the_text_as_before(self):
        self.assertEqual(texts(BOX % ("overflow:hidden;text-overflow:ellipsis", LONG)), ["abcd efg", "hijkl mn"])
        self.assertEqual(texts(BOX % ("white-space:nowrap;text-overflow:ellipsis", LONG)), [LONG])
        self.assertEqual(texts(BOX % ("white-space:nowrap;overflow:hidden", LONG)), [LONG])
        self.assertEqual(texts(BOX % ("white-space:nowrap;overflow:hidden;text-overflow:clip", LONG)), [LONG])

    def test_each_line_is_cut_separately(self):
        self.assertEqual(texts(BOX % (ELL, "abcd efghijkl<br>mnopqrstuvwxyz1234")), ["abcd ef…", "mnopqrs…"])

    def test_the_omitted_characters_are_not_kept_in_the_text(self):
        got = "".join(texts(BOX % (ELL, LONG)))
        self.assertNotIn("m", got)
        self.assertNotIn("l", got)

    def test_inline_children_inherit_and_nested_blocks_do_not(self):
        got = texts(BOX % (ELL, "abcd <b>efghijkl</b> mn"))
        self.assertEqual("".join(got), "abcd ef…")
        nested = texts(BOX % (ELL, '<div style="white-space:normal">abcd efghijkl mn</div>'))
        self.assertEqual(nested, ["abcd efg", "hijkl mn"])

    def test_zoom_200(self):
        got = texts(BOX % (ELL, LONG), width=320, zoom=200)
        self.assertEqual("".join(got), "abcd ef…")


class ListTests(unittest.TestCase):
    def test_default_markers_are_unchanged(self):
        self.assertEqual(texts("<ul><li>a<li>b</ul>"), ["・a", "・b"])
        self.assertEqual(texts("<ol><li>a<li>b</ol>"), ["1. a", "2. b"])

    def test_none_removes_the_marker(self):
        self.assertEqual(texts('<ul style="list-style-type:none"><li>a</ul>'), ["a"])
        self.assertEqual(texts('<ul style="list-style:none"><li>a<li>b</ul>'), ["a", "b"])
        self.assertEqual(texts('<ol style="list-style:none"><li>a</ol>'), ["a"])

    def test_bullet_types(self):
        for kind, marker in (("disc", "・"), ("circle", "◦ "), ("square", "▪ ")):
            self.assertEqual(texts(f'<ul style="list-style-type:{kind}"><li>a</ul>'), [marker + "a"], kind)
        self.assertEqual(texts('<ul style="list-style:square"><li>a<li>b</ul>'), ["▪ a", "▪ b"])

    def test_numbering_types(self):
        cases = (("decimal", ["1. a", "2. b"]), ("decimal-leading-zero", ["01. a", "02. b"]),
                 ("lower-alpha", ["a. a", "b. b"]), ("upper-latin", ["A. a", "B. b"]),
                 ("lower-roman", ["i. a", "ii. b"]), ("upper-roman", ["I. a", "II. b"]))
        for kind, expected in cases:
            self.assertEqual(texts(f'<ol style="list-style-type:{kind}"><li>a<li>b</ol>'), expected, kind)
        self.assertEqual(texts('<ul style="list-style-type:decimal"><li>a<li>b</ul>'), ["1. a", "2. b"])
        self.assertEqual(texts('<ol style="list-style-type:disc"><li>a<li>b</ol>'), ["・a", "・b"])

    def test_alpha_continues_after_z_and_out_of_range_falls_back_to_decimal(self):
        html = '<ol start="27" style="list-style-type:lower-alpha"><li>a</ol>'
        self.assertEqual(texts(html), ["aa. a"])
        self.assertEqual(texts('<ol start="0" style="list-style-type:lower-roman"><li>a</ol>'), ["0. a"])
        self.assertEqual(texts('<ol start="4000" style="list-style-type:upper-roman"><li>a</ol>'), ["4000. a"])

    def test_start_value_and_reversed(self):
        self.assertEqual(texts('<ol start="5"><li>a<li>b</ol>'), ["5. a", "6. b"])
        self.assertEqual(texts('<ol start="-1"><li>a<li>b</ol>'), ["-1. a", "0. b"])
        self.assertEqual(texts('<ol><li>a<li value="9">b<li>c</ol>'), ["1. a", "9. b", "10. c"])
        self.assertEqual(texts("<ol reversed><li>a<li>b<li>c</ol>"), ["3. a", "2. b", "1. c"])
        self.assertEqual(texts('<ol reversed start="5"><li>a<li value="2">b<li>c</ol>'), ["5. a", "2. b", "1. c"])
        self.assertEqual(texts('<ol start="bogus"><li>a</ol>'), ["1. a"])

    def test_reversed_with_none_items_counts_them_and_leaves_no_placeholder(self):
        self.assertEqual(texts('<ol reversed style="list-style-type:none"><li>a<li>b</ol>'), ["a", "b"])
        self.assertEqual(texts('<ol reversed><li>a<li style="list-style-type:none">b<li>c</ol>'), ["3. a", "b", "1. c"])
        self.assertEqual(texts('<ol reversed><li>a<li style="list-style-type:none" value="7">b<li>c</ol>'), ["3. a", "b", "6. c"])

    def test_unclosed_reversed_lists_are_settled_at_the_end(self):
        self.assertEqual(texts("<ol reversed><li>a<li>b"), ["2. a", "1. b"])
        self.assertEqual(texts("<ol reversed><li>a</li><li>b</li>"), ["2. a", "1. b"])
        self.assertEqual(texts("<div><ol reversed><li>a<li>b</div>"), ["2. a", "1. b"])
        self.assertEqual(texts("<ol><li>a<li>b"), ["1. a", "2. b"])

    def test_the_placeholder_never_reaches_the_output(self):
        for html in ("<ol reversed><li>a<li>b", '<ol reversed style="list-style-type:none"><li>a</ol>',
                     "<ol reversed><li>a<ol reversed><li>b"):
            self.assertFalse(any("\x00" in t for t in texts(html)), html)

    def test_nested_lists_and_hidden_items_are_counted_separately(self):
        html = '<ol><li>a<li style="display:none">x<li>b<ol><li>n<li>m</ol><li>c</ol>'
        self.assertEqual(texts(html), ["1. a", "2. b", "1. n", "2. m", "3. c"])

    def test_type_is_inherited_by_nested_lists_and_li_can_override(self):
        html = '<ul style="list-style-type:square"><li>a<ul><li>b</ul><li style="list-style-type:none">c</ul>'
        self.assertEqual(texts(html), ["▪ a", "▪ b", "c"])

    def test_inside_and_outside_are_accepted_and_look_the_same(self):
        self.assertEqual(texts('<ul style="list-style-position:inside"><li>a</ul>'), ["・a"])
        self.assertEqual(texts('<ul style="list-style:square inside"><li>a</ul>'), ["▪ a"])
        # 省略形は省略した種類を disc に戻す（CSS の初期値）。
        self.assertEqual(texts('<ol style="list-style:inside"><li>a</ol>'), ["・a"])

    def test_invalid_declarations_are_ignored(self):
        self.assertEqual(texts('<ul style="list-style-type:bogus"><li>a</ul>'), ["・a"])
        self.assertEqual(texts('<ul style="list-style:url(a.png) square"><li>a</ul>'), ["・a"])
        self.assertEqual(texts('<ul style="list-style-type:square;list-style-type:bogus"><li>a</ul>'), ["▪ a"])


class SupportsTests(unittest.TestCase):
    def test_supported_forms_are_true(self):
        for decl in ("white-space:nowrap", "white-space:pre-line", "overflow-wrap:anywhere", "word-break:keep-all",
                     "text-overflow:ellipsis", "list-style-type:lower-roman", "list-style:none",
                     "list-style-position:inside", "list-style:square inside", "white-space:break-spaces"):
            self.assertTrue(supports_matches(f"({decl})"), decl)

    def test_unsupported_forms_are_false(self):
        for decl in ("white-space:bogus-spaces", "overflow-wrap:bogus", "word-break:break-word", "text-overflow:fade",
                     "list-style-type:hiragana", "list-style:url(a.png)", "list-style-position:middle"):
            self.assertFalse(supports_matches(f"({decl})"), decl)

    def test_supports_selects_the_rule(self):
        css = ("@supports (white-space:nowrap){div{white-space:nowrap}} "
               "@supports (white-space:bogus-spaces){div{white-space:pre}}")
        self.assertEqual(texts(f'<style>{css}</style>' + BOX % ("", LONG)), [LONG])

    def test_container_style_query(self):
        css = ("div.o{container-type:inline-size;white-space:nowrap} "
               "@container style(white-space:nowrap){p{list-style-type:none}}")
        html = f'<style>{css}</style><div class="o"><ul><li>a</ul></div>'
        # 条件は p にだけ作用する。ul の表示は変わらない。
        self.assertEqual(texts(html), ["・a"])
        css = css.replace("p{", "ul{")
        self.assertEqual(texts(f'<style>{css}</style><div class="o"><ul><li>a</ul></div>'), ["a"])


if __name__ == "__main__":
    unittest.main()
