"""段6eb　自動レイアウトの表のセルで、内在寸法キーワードの min-width が長さの max-width より優先されることを固定する試験。

着手時の実測で、段6dw（表自身）・段6dy（列幅）・段6dz のままで、セルの中身の折り返し・列幅・次のセルの位置はすでに CSS どおり
（キーワードの解決値が上限より大きいとき min-width が勝ち、上限は下限と同じ値として扱う）だった。実装は変えず、
等価な長さ指定（min-width:<解決値>; max-width:<同じ上限>）の対照例との一致と、段6eaの向き・その他の現行維持を試験で固定する。
"""

import unittest

from test_stage6du import rows
from test_stage6dz import LONG, SHORT, TEMPLATES

NAMES = ("plain", "th", "css-table", "border-box", "padding", "nested", "inline-table", "table-width-100", "margin-auto")
# 各雛形（幅320、41字の長い列と12字の短い列）で、max-width:<キーワード> と同じ配置になる長さ（px）。着手時に実測。
RESOLVED = {
    "min-content": {"border-box": 64, "default": 56},
    "fit-content": {"border-box": 96, "nested": 56, "default": 88},
}
SMALLER = ("20px", "calc(10px + 10px)", "5%")    # 解決値より小さい上限


def resolved(name, keyword):
    table = RESOLVED[keyword]
    return "%dpx" % table.get(name, table["default"])


def render(name, style):
    return rows(TEMPLATES[name].replace("{w}", style))


def fingerprint(result):
    return len(result), tuple(sorted({x for _, x, _ in result}))


class KeywordMinimumTests(unittest.TestCase):
    def test_the_minimum_wins_over_a_smaller_maximum(self):
        # 最小例: キーワードの解決値が上限より大きい。等価な長さの min-width と長さの max-width の対照例と一致する。
        for name in NAMES:
            for keyword in ("min-content", "fit-content"):
                for upper in SMALLER:
                    with self.subTest(template=name, keyword=keyword, upper=upper):
                        self.assertEqual(render(name, "min-width:%s;max-width:%s" % (keyword, upper)),
                                         render(name, "min-width:%s;max-width:%s" % (resolved(name, keyword), upper)))

    def test_the_maximum_alone_is_smaller(self):
        # 対照例の前提: 上限だけでは中身はさらに狭く折り返す（競合している）。
        for name in NAMES:
            with self.subTest(template=name):
                self.assertNotEqual(render(name, "min-width:fit-content;max-width:20px"), render(name, "max-width:20px"))

    def test_fit_content_with_a_length(self):
        for name in NAMES:
            with self.subTest(template=name):
                self.assertEqual(render(name, "min-width:fit-content(120px);max-width:60px"),
                                 render(name, "min-width:120px;max-width:60px"))

    def test_the_resolved_value_equal_to_or_below_the_maximum(self):
        # 解決値が上限と等しい・上限以下のときは、従来どおり上限が効く（等価な長さの対照例と一致）。
        for name in NAMES:
            for keyword in ("min-content", "fit-content"):
                for upper in (resolved(name, keyword), "300px"):
                    with self.subTest(template=name, keyword=keyword, upper=upper):
                        self.assertEqual(render(name, "min-width:%s;max-width:%s" % (keyword, upper)),
                                         render(name, "min-width:%s;max-width:%s" % (resolved(name, keyword), upper)))

    def test_max_content(self):
        # max-content は解決値が下限（全文の幅）なので、より小さい上限があっても全文の幅のまま。
        for upper in SMALLER:
            with self.subTest(upper=upper):
                self.assertEqual(render("plain", "min-width:max-content;max-width:" + upper), render("plain", "min-width:max-content"))
        self.assertEqual(fingerprint(render("plain", "min-width:max-content;max-width:80px")), (13, (2, 688)))

    def test_max_content_with_a_short_text(self):
        def table(style):
            return ('<table><tr><td style="border:2px solid;%s">aa bb cc</td><td style="border:2px solid">%s</td></tr></table>'
                    % (style, SHORT))
        for upper in SMALLER:
            with self.subTest(upper=upper):
                self.assertEqual(rows(table("min-width:max-content;max-width:" + upper)), rows(table("min-width:max-content")))

    def test_declaration_order_width_and_percent(self):
        for name in ("plain", "th", "border-box", "padding"):
            with self.subTest(template=name):
                control = render(name, "min-width:%s;max-width:20px" % resolved(name, "fit-content"))
                self.assertEqual(render(name, "max-width:20px;min-width:fit-content"), control)
                self.assertEqual(render(name, "min-width:fit-content;max-width:20px;width:60px"),
                                 render(name, "min-width:%s;max-width:20px;width:60px" % resolved(name, "fit-content")))
                self.assertEqual(render(name, "min-width:fit-content;max-width:calc(1px + 1%)"),
                                 render(name, "min-width:%s;max-width:calc(1px + 1%%)" % resolved(name, "fit-content")))


class UnchangedTests(unittest.TestCase):
    def test_length_minimum_with_a_keyword_maximum(self):
        # 段6ea の向き（長さの min-width とキーワードの max-width）。
        self.assertEqual(render("plain", "min-width:160px;max-width:fit-content"), render("plain", "min-width:160px;max-width:160px"))

    def test_length_pairs_and_keyword_pairs(self):
        self.assertEqual(fingerprint(render("plain", "min-width:40px;max-width:60px")), (15, (2, 82)))
        self.assertEqual(fingerprint(render("plain", "min-width:60px;max-width:40px")), (15, (2, 82)))
        self.assertEqual(fingerprint(render("plain", "min-width:min-content;max-width:fit-content")), (10, (2, 114)))
        self.assertEqual(fingerprint(render("plain", "min-width:fit-content;max-width:min-content")), (10, (2, 114)))

    def test_width_keyword_with_a_length_minimum(self):
        self.assertEqual(fingerprint(render("plain", "width:fit-content;min-width:160px")), (8, (2, 226)))

    def test_fixed_layout_own_table_and_caption(self):
        style = "min-width:fit-content;max-width:40px"
        fixed = rows('<table style="table-layout:fixed;width:300px"><tr><td style="border:2px solid;%s">%s</td><td>x</td></tr></table>'
                     % (style, LONG))
        own = rows('<table style="%s"><tr><td>%s</td><td>x</td></tr></table>' % (style, LONG))
        caption = rows('<table><caption style="%s">%s</caption><tr><td>x</td></tr></table>' % (style, LONG))
        # 段6ec: 期待値の差し替え。固定配置でも先頭行のセルのキーワードが反映され（fit-content は固定配置の列幅 137px 相当）、
        # 等価な長さ指定 min-width:137px; max-width:40px と一致する（従来は 42 行 / x48 でキーワードの下限が無視されていた）。
        self.assertEqual(fingerprint(fixed), (7, (2, 160)))
        self.assertEqual(fingerprint(own), (4, (0, 304)))
        self.assertEqual(fingerprint(caption), (22, (0,)))


if __name__ == "__main__":
    unittest.main()
