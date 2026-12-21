"""段6cd　リスト・テキスト残り補完2（break-spaces・禁則/ハイフン折り返し・インライン箱を含む行・type 属性・::marker・outside ぶら下げ）。"""

import unittest

from kagami import layout, supports_matches


def full(html, width=160, zoom=100):
    return [r for r in layout(html.encode(), width, zoom) if r["text"]]


def rows(html, **kw):
    return [(r["text"], r["x"], r["y"]) for r in full(html, **kw)]


def texts(html, **kw):
    return [t for t, _, _ in rows(html, **kw)]


WORD = '<div style="width:128px;overflow-wrap:normal;%s">%s</div>'
ELLIPSIS = '<div style="width:128px;overflow:hidden;white-space:nowrap;text-overflow:ellipsis">%s</div>'
BOX = "border:1px solid red;padding:0 2px"


class BreakSpacesTests(unittest.TestCase):
    TEXT = "ab cd          efgh"

    def test_pre_wrap_hangs_spaces_but_break_spaces_wraps_after_them(self):
        self.assertEqual(texts(WORD % ("white-space:pre-wrap", self.TEXT)), ["ab cd          ", "efgh"])
        self.assertEqual(texts(WORD % ("white-space:break-spaces", self.TEXT)), ["ab cd   ", "       ", "efgh"])

    def test_break_spaces_keeps_spaces_and_newlines(self):
        html = '<div style="white-space:break-spaces;width:400px">a   b\n  c</div>'
        self.assertEqual(texts(html), ["a   b", "  c"])

    def test_default_wrapping_is_the_same_as_pre_wrap(self):
        html = '<div style="white-space:%s;width:128px">ab cd          efgh</div>'
        self.assertEqual(texts(html % "break-spaces"), texts(html % "pre-wrap"))

    def test_other_values_are_unchanged(self):
        self.assertEqual(texts(WORD % ("", self.TEXT)), ["ab cd ", "efgh"])
        self.assertEqual(texts(WORD % ("white-space:nowrap", self.TEXT)), ["ab cd efgh"])


class KinsokuTests(unittest.TestCase):
    def test_closing_punctuation_does_not_start_a_line(self):
        self.assertEqual(texts(WORD % ("", "あいうえおかきく。けこ")), ["あいうえおかき", "く。けこ"])

    def test_small_kana_and_closing_brackets_do_not_start_a_line(self):
        self.assertEqual(texts(WORD % ("", "あいうえおかきくゃけこ")), ["あいうえおかき", "くゃけこ"])
        self.assertEqual(texts(WORD % ("", "あいうえおかきく」けこ")), ["あいうえおかき", "く」けこ"])

    def test_opening_bracket_does_not_end_a_line(self):
        self.assertEqual(texts(WORD % ("", "あいうえおかきく（けこさし")), ["あいうえおかきく", "（けこさし"])

    def test_break_after_a_hyphen(self):
        self.assertEqual(texts(WORD % ("", "well-known-wordy-thing x")), ["well-", "known-", "wordy-", "thing x"])

    def test_no_kinsoku_without_word_wrapping(self):
        # 指定のないページは従来どおり、行の幅に達した文字で折り返す。
        self.assertEqual(texts('<div style="width:128px">あいうえおかきく。けこ</div>'), ["あいうえおかきく", "。けこ"])

    def test_nowrap_and_pre_do_not_wrap(self):
        for value in ("nowrap", "pre"):
            self.assertEqual(texts(WORD % (f"white-space:{value}", "あいうえおかきく。けこ")), ["あいうえおかきく。けこ"])

    def test_forced_break_when_kinsoku_leaves_no_position(self):
        # 行頭禁則の文字ばかりが続くときは、文字単位で強制的に折り返す。
        self.assertEqual(texts(WORD % ("", "あいうえおかき。。。。。。。。。")), ["あいうえおか", "き。。。。。。", "。。。"])


class InlineBoxLineTests(unittest.TestCase):
    def test_word_wrap_on_a_line_with_a_framed_span(self):
        got = texts(WORD % ("", f'ab cd <span style="{BOX}">efgh ijkl</span> mn op'))
        self.assertEqual("".join(got).replace(" ", ""), "abcdefghijklmnop")
        self.assertTrue(all(not line.startswith("ef") or line.rstrip() == "efgh" for line in got))
        self.assertEqual(got[0], "ab cd ")

    def test_word_wrap_with_bold_and_link(self):
        got = texts(WORD % ("", 'ab <b>cd efgh</b> <a href="#">ijkl mnop</a> qr'))
        self.assertEqual(got[:3], ["ab ", "cd ", "efgh"])
        self.assertEqual("".join(got).replace(" ", ""), "abcdefghijklmnopqr")

    def test_word_wrap_with_an_inline_block(self):
        got = texts(WORD % ("", 'ab <span style="display:inline-block;width:20px">x</span> cdef ghij klmn'))
        self.assertEqual(got, ["ab ", "x", " ", "cdef ", "ghij ", "klmn"])

    def test_ellipsis_on_a_line_with_a_framed_span(self):
        got = texts(ELLIPSIS % f'abc <span style="{BOX}">efghijkl mnopqrst</span> uvw')
        self.assertEqual(got, ["abc ", "ef…"])

    def test_ellipsis_drops_what_follows_an_inline_grid(self):
        got = texts(ELLIPSIS % 'abc <span style="display:inline-grid">x</span> efghijkl mnopqrst uvw')
        self.assertEqual(got, ["abc ", "x", " e…"])

    def test_no_overflow_means_no_ellipsis(self):
        self.assertEqual(texts(ELLIPSIS % f'ab <span style="{BOX}">cd</span>'), ["ab ", "cd"])


class TypeAttributeTests(unittest.TestCase):
    def test_ol_type(self):
        for kind, first, second in (("1", "1. a", "2. b"), ("a", "a. a", "b. b"), ("A", "A. a", "B. b"),
                                    ("i", "i. a", "ii. b"), ("I", "I. a", "II. b")):
            self.assertEqual(texts(f'<ol type="{kind}"><li>a<li>b</ol>'), [first, second], kind)

    def test_ul_type(self):
        for kind, mark in (("disc", "・"), ("circle", "◦ "), ("square", "▪ "), ("SQUARE", "▪ ")):
            self.assertEqual(texts(f'<ul type="{kind}"><li>a</ul>'), [mark + "a"], kind)

    def test_li_type_applies_to_that_item_only(self):
        self.assertEqual(texts('<ol><li>a<li type="I">b<li>c</ol>'), ["1. a", "II. b", "3. c"])
        self.assertEqual(texts('<ul><li type="square">a<li>b</ul>'), ["▪ a", "・b"])

    def test_css_wins_over_the_attribute(self):
        self.assertEqual(texts('<ul type="square" style="list-style-type:circle"><li>a</ul>'), ["◦ a"])
        self.assertEqual(texts('<style>ol{list-style-type:upper-roman}</style><ol type="a"><li>a</ol>'), ["I. a"])
        self.assertEqual(texts('<ol type="a"><li style="list-style-type:none">a</ol>'), ["a"])

    def test_invalid_type_is_unspecified(self):
        self.assertEqual(texts('<ol type="x"><li>a</ol>'), ["1. a"])
        self.assertEqual(texts('<ol type="A "><li>a</ol>'), ["1. a"])
        self.assertEqual(texts('<ul type="decimal"><li>a</ul>'), ["・a"])
        # 数字の type を ul に付けても、ol の値を ul に付けても無視する。
        self.assertEqual(texts('<ul type="a"><li>a</ul>'), ["・a"])

    def test_type_is_not_inherited_by_nested_lists(self):
        self.assertEqual(texts('<ol type="a"><li>a<ul><li>b</ul></ol>'), ["a. a", "・b"])

    def test_unspecified_lists_are_unchanged(self):
        self.assertEqual(texts("<ol><li>a<li>b</ol><ul><li>c</ul>"), ["1. a", "2. b", "・c"])


class MarkerTests(unittest.TestCase):
    def test_marker_color_applies_to_the_marker_only(self):
        got = full("<style>li::marker{color:#ff0000}</style><ul><li>abc</ul>")
        self.assertEqual([(r["text"], r["color"]) for r in got], [("・", "#ff0000"), ("abc", "#000000")])

    def test_marker_color_on_ordered_lists(self):
        got = full('<style>ol li::marker{color:#0000ff}</style><ol><li style="color:#008000">abc</ol>')
        self.assertEqual([(r["text"], r["color"]) for r in got], [("1. ", "#0000ff"), ("abc", "#008000")])

    def test_marker_font_weight(self):
        got = full("<style>li::marker{font-weight:bold}</style><ul><li>abc</ul>")
        self.assertEqual([(r["text"], r.get("bold", False)) for r in got], [("・", True), ("abc", False)])

    def test_unsupported_marker_properties_are_ignored(self):
        base = rows("<ul><li>abc</ul>")
        self.assertEqual(rows("<style>li::marker{font-size:40px;display:none;margin-left:30px}</style><ul><li>abc</ul>"), base)

    def test_marker_content_is_not_supported(self):
        self.assertEqual(texts('<style>li::marker{content:"x"}</style><ul><li>abc</ul>'), ["・abc"])

    def test_other_pseudo_elements_are_still_invalid(self):
        self.assertEqual(texts("<style>li::bogus{color:red}</style><ul><li>abc</ul>"), ["・abc"])

    def test_pages_without_marker_rules_are_unchanged(self):
        self.assertEqual(texts("<ul><li>abc<li>def</ul>"), ["・abc", "・def"])
        # 一致しない ::marker の規則は、マーカーを分割しない。
        self.assertEqual(texts("<style>p::marker{color:red}</style><ul><li>abc</ul>"), ["・abc"])


class OutsideTests(unittest.TestCase):
    LONG = "abcdefghijklmnopqrstuvwxyz"

    def test_outside_aligns_wrapped_lines_with_the_body(self):
        got = rows(f'<ol style="list-style-position:outside"><li>{self.LONG}</ol>')
        self.assertEqual(got[0][:2], ("1. ", 0))
        body = got[1][1]
        self.assertGreater(body, 0)
        self.assertEqual({x for _, x, _ in got[1:]}, {body})
        self.assertEqual("".join(t for t, _, _ in got[1:]), self.LONG)

    def test_inside_and_unspecified_are_unchanged(self):
        plain = rows(f"<ol><li>{self.LONG}</ol>")
        self.assertEqual(rows(f'<ol style="list-style-position:inside"><li>{self.LONG}</ol>'), plain)
        self.assertEqual(rows(f'<ol style="list-style:decimal"><li>{self.LONG}</ol>'), plain)
        self.assertEqual({x for _, x, _ in plain}, {0})

    def test_outside_marker_width_follows_large_numbers(self):
        narrow = rows(f'<ol style="list-style-position:outside"><li>{self.LONG}</ol>')[1][1]
        wide = rows(f'<ol start="100" style="list-style-position:outside"><li>{self.LONG}</ol>')[1][1]
        self.assertGreater(wide, narrow)

    def test_nested_lists_hang_separately(self):
        html = (f'<ul style="list-style-position:outside"><li>{self.LONG}'
                f'<ul><li>{self.LONG}</ul></ul>')
        got = rows(html)
        xs = {x for _, x, _ in got}
        self.assertTrue(len(xs) >= 2)
        self.assertEqual(max(x for t, x, _ in got if t == "・"), 0)

    def test_short_items_are_unchanged(self):
        self.assertEqual(rows('<ul style="list-style-position:outside"><li>a</ul>')[-1][0], "a")
        self.assertEqual("".join(texts('<ul style="list-style-position:outside"><li>a</ul>')), "・a")

    def test_outside_with_none_marker_is_unchanged(self):
        self.assertEqual(rows(f'<ul style="list-style:none outside"><li>{self.LONG}</ul>'), rows(f"<ul style='list-style:none'><li>{self.LONG}</ul>"))


class SupportsTests(unittest.TestCase):
    def test_new_forms_are_true(self):
        for decl in ("white-space:break-spaces", "list-style-position:outside", "list-style:square outside"):
            self.assertTrue(supports_matches(f"({decl})"), decl)

    def test_unsupported_forms_are_false(self):
        for decl in ("white-space:break-lines", "list-style-image:url(a.png)", "list-style-position:middle"):
            self.assertFalse(supports_matches(f"({decl})"), decl)

    def test_marker_selector_support(self):
        self.assertTrue(supports_matches("selector(li::marker)"))

    def test_supports_selects_the_rule(self):
        css = ("@supports (white-space:break-spaces){div{white-space:break-spaces}} "
               "@supports (white-space:break-lines){div{white-space:nowrap}}")
        self.assertEqual(texts(f"<style>{css}</style>" + WORD % ("", "ab cd          efgh")), ["ab cd   ", "       ", "efgh"])

    def test_container_style_query(self):
        css = ("div.o{container-type:inline-size;white-space:break-spaces} "
               "@container style(white-space:break-spaces){ul{list-style-type:none}} "
               "@container style(white-space:pre-wrap){ol{list-style-type:none}}")
        html = f'<style>{css}</style><div class="o"><ul><li>a</ul><ol><li>b</ol></div>'
        self.assertEqual(texts(html), ["a", "1. b"])

    def test_container_style_query_for_list_style(self):
        css = ("div.o{container-type:inline-size;list-style-position:outside} "
               "@container style(list-style-position:outside){ul{list-style-type:square}} "
               "@container style(list-style-position:inside){ol{list-style-type:square}}")
        html = f'<style>{css}</style><div class="o"><ul><li>a</ul><ol><li>b</ol></div>'
        self.assertEqual("".join(texts(html)), "▪ a1. b")
        self.assertNotIn("▪ ", texts(html)[2:])


if __name__ == "__main__":
    unittest.main()
