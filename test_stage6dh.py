"""段6dh　行方向 flex の基準の大きさと縮小後の外寸。"""

import unittest

from kagami import supports_matches
from test_stage6ck import outer, spots
from test_stage6dg import COLUMN, ROW, cell, one, row


class FlexBaseTests(unittest.TestCase):
    def test_shrink_and_bounds(self):
        for css, width in (("flex-shrink:0", 404), ("flex:none", 404), ("flex-shrink:0.5", 352),
                           ("flex-shrink:1", 300), ("min-width:350px", 354),
                           ("flex-shrink:0;min-width:350px", 404),
                           ("flex-shrink:0;max-width:350px", 354),
                           ("flex-shrink:0;min-width:375px;max-width:350px", 379),
                           ("flex-shrink:0;box-sizing:border-box", 400)):
            with self.subTest(css=css):
                self.assertEqual(outer(one("width:400px;" + css))[2], width)

    def test_units_and_basis(self):
        for prop in ("width", "flex-basis"):
            for value, px in (("400px", 400), ("25em", 400), ("25rem", 400),
                              ("calc(100% + 100px)", 400), ("150%", 450), ("150cqw", 450)):
                css = f"{prop}:{value}"
                with self.subTest(css=css):
                    self.assertTrue(supports_matches(f"({css})"))
                    page = '<div style="container-type:inline-size;width:300px">' + one(css + ";flex-shrink:0") + "</div>"
                    self.assertEqual(outer(page), [0, 0, px + 4, 24])

    def test_intrinsic_width(self):
        text = "a" * 25
        expected = outer(one("width:400px;flex:none", text))
        self.assertEqual(expected[2], 404)
        for value in ("min-content", "max-content", "fit-content", "fit-content(400px)"):
            self.assertEqual(outer(one(f"width:{value};flex:none", text)), expected, value)

    def test_gap_and_wrap(self):
        items = [("width:400px;flex:none", "A"), ("width:50px;flex:none", "B")]
        ctx = ROW + ";column-gap:10px"
        self.assertEqual(spots(row(items, ctx))[:2], [("A", 2, 2), ("B", 416, 2)])
        wrapped = row(items, ctx + ";flex-wrap:wrap")
        self.assertEqual(outer(wrapped)[2], 404)
        self.assertEqual(spots(wrapped)[1], ("B", 2, 26))

    def test_distribution(self):
        # 余りを等分し、先頭が上限に達したら残りを後続へ渡す。
        grow = "width:50px;flex-grow:1"
        for limit, width in (("", 150), (";max-width:90px", 94)):
            page = row([(grow + limit, "A"), (grow, "B"), ("width:16px;flex:none", "C")], "display:flex;width:320px")
            self.assertEqual(spots(page)[:3], [("A", 2, 2), ("B", width + 2, 2), ("C", 302, 2)])

    def test_ratio_and_column(self):
        for shrink, size in ((0, 404), (0.5, 352), (1, 300)):
            self.assertEqual(outer(one(f"width:400px;flex-shrink:{shrink};aspect-ratio:1")), [0, 0, size, size])
        self.assertEqual(outer(one("width:400px;flex-shrink:0", ctx=COLUMN)), [0, 0, 300, 24])

    def test_supports_and_invalid_declarations(self):
        for css in ("flex:none", "flex-shrink:0", "flex-shrink:0.5", "width:max-content"):
            self.assertTrue(supports_matches(f"({css})"), css)
        for css in ("flex-shrink:-1", "flex-basis:-1px", "flex:none none"):
            self.assertFalse(supports_matches(f"({css})"), css)
        page = ('<style>.a{width:400px;flex-shrink:0;flex-shrink:-1}.a{aspect-ratio:1}</style>'
                f'<div style="{ROW}"><div class="a" style="border:2px solid">x</div></div>')
        self.assertEqual(outer(page), [0, 0, 404, 404])


class UnchangedTests(unittest.TestCase):
    def test_grid(self):
        page = cell("width:max-content", 60, "center", "hello world foo bar baz qux quux corge grault garply")
        # 段6di: 負の位置の文字行も正の位置と同じ折り返しになった（期待値の差し替え。2 行以上に割れる → 1 行）。
        self.assertEqual(len(spots(page)[:-1]), 1)
        # 段6dj: safe / unsafe 揃えを受理するようになった（期待値の差し替え。偽 → 真。不正な形は偽のまま）。
        self.assertTrue(supports_matches("(justify-items:safe center)"))
        self.assertFalse(supports_matches("(justify-items:safe)"))
        for tracks in ("auto auto", "1fr 1fr"):
            grid = f'<div style="display:grid;grid-template-columns:{tracks};width:300px">'
            item = '<div style="min-width:{}">A</div><div>B</div></div>'
            # 段6dp・6dq: auto 列・fr 列とも min-width に合わせて広がる（期待値の差し替え。B は 150 → 400）。
            self.assertEqual(spots(grid + item.format("400px"))[1], ("B", 400, 0))

    def test_table_parts(self):
        page = '<table><tbody><tr><td style="border:2px solid">hello world foo</td></tr></tbody></table>'
        expected = outer(page)
        for tag in ("tbody", "tr"):
            styled = f"<style>{tag}{{width:min-content}}</style>" + page
            self.assertEqual(outer(styled), expected, tag)
        # 段6du・6dx: 表要素自体・セルの width の内在寸法は対応した（期待値の差し替え。test_stage6du.py・test_stage6dx.py で固定）。
        # 行・行グループは従来どおり。
        self.assertNotEqual(outer("<style>td{width:min-content}</style>" + page), expected)
        self.assertNotEqual(outer("<style>table{width:min-content}</style>" + page), expected)


if __name__ == "__main__":
    unittest.main()
