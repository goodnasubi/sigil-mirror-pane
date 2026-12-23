"""段6ea　自動レイアウトの表のセルで、長さの min-width と内在寸法キーワードの max-width が競合するとき、CSS どおり min-width を勝たせる試験。

段6dy でセルの内在寸法キーワードの上下限を列幅へ反映し、段6dw で表自身の同じ競合を直した。セルの中身は、列幅は下限に従うのに、
キーワードの上限の幅で折り返していた。ここでは、等価な長さ指定（min-width:<長さ>; max-width:<同じ長さ>）の対照例と、列幅・折り返し・
次のセルの位置が一致することを確かめる。
"""

import unittest

from test_stage6du import rows
from test_stage6dz import EQUIVALENT, TEMPLATES, LONG, SHORT

KEYWORDS = ("min-content", "fit-content", "fit-content(40px)", "fit-content(calc(10px + 20px))")
NAMES = ("plain", "th", "css-table", "border-box", "padding", "nested", "inline-table", "table-width-100", "margin-auto")


def render(name, style):
    return rows(TEMPLATES[name].replace("{w}", style))


def fingerprint(result):
    return len(result), tuple(sorted({x for _, x, _ in result}))


class ConflictTests(unittest.TestCase):
    def test_minimal_example_matches_the_equivalent_length(self):
        # 長い文のセル（キーワードの解決値が下限 160px より小さい）で、min-width が勝ち、等価な長さ指定と一致する。
        for name in NAMES:
            for keyword in KEYWORDS:
                with self.subTest(template=name, keyword=keyword):
                    self.assertEqual(render(name, "min-width:160px;max-width:" + keyword),
                                     render(name, "min-width:160px;max-width:160px"))

    def test_the_keyword_is_below_the_minimum(self):
        # 対照例の前提: キーワード単独の上限は下限 160px より小さい（競合している）。
        for name in NAMES:
            with self.subTest(template=name):
                self.assertNotEqual(render(name, "max-width:fit-content"), render(name, "max-width:160px"))

    def test_declaration_order_does_not_matter(self):
        for name in ("plain", "th", "border-box"):
            for keyword in ("fit-content", "min-content"):
                with self.subTest(template=name, keyword=keyword):
                    self.assertEqual(render(name, "max-width:%s;min-width:160px" % keyword),
                                     render(name, "min-width:160px;max-width:160px"))

    def test_width_does_not_override_the_minimum(self):
        for name in ("plain", "border-box", "nested"):
            for style in ("width:120px;min-width:160px;max-width:fit-content",
                          "min-width:160px;max-width:fit-content;width:60px"):
                with self.subTest(template=name, style=style):
                    self.assertEqual(render(name, style), render(name, style.replace("fit-content", "160px")))

    def test_a_percentage_minimum(self):
        for name in ("plain", "th", "padding"):
            with self.subTest(template=name):
                self.assertEqual(render(name, "min-width:60%;max-width:fit-content"),
                                 render(name, "min-width:60%;max-width:60%"))

    def test_max_content_below_the_minimum(self):
        # 内容が短く max-content が下限より小さいとき、中身は下限の幅を使う（右寄せの文字の位置で確かめる）。
        def table(style):
            return ('<table><tr><td style="border:2px solid;text-align:right;%s">aa bb cc</td>'
                    '<td style="border:2px solid">%s</td></tr></table>' % (style, SHORT))
        self.assertEqual(rows(table("min-width:160px;max-width:max-content")), rows(table("min-width:160px;max-width:160px")))
        self.assertNotEqual(rows(table("min-width:160px;max-width:max-content")), rows(table("max-width:max-content")))


class UpperBoundTests(unittest.TestCase):
    def test_the_keyword_above_the_minimum_still_limits(self):
        # 下限以下に収まらない（解決値が下限より大きい）ときは、従来どおりキーワードの上限が効く。
        for name in NAMES:
            length = EQUIVALENT["max-width"][name]
            with self.subTest(template=name):
                self.assertEqual(render(name, "min-width:24px;max-width:fit-content"),
                                 render(name, "min-width:24px;max-width:" + length))

    def test_the_keyword_equal_to_the_minimum(self):
        for name in NAMES:
            length = EQUIVALENT["max-width"][name]
            with self.subTest(template=name):
                self.assertEqual(render(name, "min-width:%s;max-width:fit-content" % length),
                                 render(name, "min-width:%s;max-width:%s" % (length, length)))

    def test_max_content_above_the_minimum(self):
        # 全文が 1 行に収まらない幅（下限 160px より広い）の max-content は上限として効く。
        self.assertEqual(fingerprint(render("plain", "min-width:160px;max-width:max-content")), (7, (2, 226)))
        self.assertEqual(fingerprint(render("plain", "min-width:160px;max-width:fit-content(300px)")), (6, (2, 210)))


class UnchangedTests(unittest.TestCase):
    def test_keyword_minimum_with_a_length_maximum(self):
        # 逆向き（キーワードの min-width と長さの max-width）は従来どおり。
        self.assertEqual(fingerprint(render("plain", "min-width:fit-content;max-width:40px")), (10, (2, 114)))
        self.assertEqual(fingerprint(render("plain", "min-width:min-content;max-width:40px")), (15, (2, 82)))

    def test_length_pairs_and_keyword_pairs(self):
        self.assertEqual(fingerprint(render("plain", "min-width:40px;max-width:60px")), (15, (2, 82)))
        self.assertEqual(fingerprint(render("plain", "min-width:60px;max-width:40px")), (15, (2, 82)))
        self.assertEqual(fingerprint(render("plain", "min-width:min-content;max-width:fit-content")), (10, (2, 114)))
        self.assertEqual(fingerprint(render("plain", "min-width:fit-content;max-width:min-content")), (10, (2, 114)))

    def test_width_keyword_with_a_length_minimum(self):
        self.assertEqual(fingerprint(render("plain", "width:fit-content;min-width:160px")), (8, (2, 226)))

    def test_fixed_layout_own_table_and_caption(self):
        text = LONG
        style = "min-width:160px;max-width:fit-content"
        fixed = rows('<table style="table-layout:fixed;width:300px"><tr><td style="border:2px solid;%s">%s</td><td>x</td></tr></table>'
                     % (style, text))
        own = rows('<table style="%s"><tr><td>%s</td><td>x</td></tr></table>' % (style, text))
        caption = rows('<table><caption style="%s">%s</caption><tr><td>x</td></tr></table>' % (style, text))
        self.assertEqual(fingerprint(fixed), (6, (2, 176)))
        self.assertEqual(fingerprint(own), (4, (0, 304)))
        self.assertEqual(fingerprint(caption), (4, (0,)))


if __name__ == "__main__":
    unittest.main()
