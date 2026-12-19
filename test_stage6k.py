"""段6k。ローカルと模擬 HTTPS の文書を隔離下で配置する。"""

import unittest

from kagami import MAX_BYTES, layout
from test_stage6g import receive


class ElementTests(unittest.TestCase):
    def documents(self, page):
        body = page.encode()
        yield body
        yield receive(body)

    def test_inline_and_lists(self):
        page = ('<hgroup><h2><a href="#x"><ruby>鏡<rp>(<rt>かがみ<rp>)</ruby>'
                '<bdi>A</bdi><bdo dir="rtl">BC</bdo><data value="9">D</data>'
                '</a></h2></hgroup><dialog>閉</dialog><dialog open>開</dialog>'
                '<search>検索</search><menu><li>甲<li>乙</menu>')
        for body in self.documents(page):
            links, headings = [], []
            rows = layout(body, 640, links=links, headings=headings)
            title = "鏡（かがみ）ABCD"
            self.assertEqual(headings, [["h2", title, 0]])
            self.assertEqual(links, ["#x"])
            self.assertEqual(rows[0]["links"], [0] * len(title))
            self.assertEqual([r["text"] for r in rows], [title, "閉", "開", "検索", "・甲", "・乙"])

    def test_unclosed_ruby_annotations_before_block(self):
        cases = [
            ("<div><ruby>a<rp>(<p>after</p><p>more</p></div>", ["a", "after", "more"]),
            ("<p>before<rp>(<p>after</p>", ["before", "after"]),
            ("<div><ruby>a<rt>b<p>after</p></div>", ["a（b）", "after"]),
        ]
        for page, expected in cases:
            for body in self.documents(page):
                with self.subTest(page=page):
                    self.assertEqual([r["text"] for r in layout(body, 640)], expected)

    def test_values(self):
        page = ('<meter min="-1" max="2" value=".5">量</meter><progress value="3" max="4"/>'
                '<meter/><progress/><meter min="x" max="NaN" value="1e999"/>'
                '<progress max="0" value="bad"/><meter min="5" max="2" value="8"/>'
                '<progress value="-2"/><progress value="8" max="2"/>')
        for body in self.documents(page):
            self.assertEqual("".join(r["text"] for r in layout(body, 640)),
                             "[0.5 (-1〜2)]量[3/4][0 (0〜1)][?/1][0 (0〜1)][?/1][5 (5〜5)][0/1][2/2]")

    def test_colors_and_caption(self):
        tags = "ruby rt bdi bdo data meter progress dialog menu search hgroup caption".split()
        css = "".join(f"{tag}{{color:#{i:06x}}}" for i, tag in enumerate(tags, 1))
        page = ('<ruby>字<rt>じ</rt></ruby><bdi>A</bdi><bdo>B</bdo><data>C</data>'
                '<meter/><progress/><dialog>D</dialog><menu>E</menu><search>F</search>'
                '<hgroup>G</hgroup><table><tr><td>H</td></tr><caption>I</caption></table>'
                f'<style>{css}</style>')
        for body in self.documents(page):
            rows = layout(body, 640)
            self.assertEqual([r["color"] for r in rows[:12]], [f"#{i:06x}" for i in range(1, 13)])
            self.assertEqual(rows[11]["text"], "I")
            self.assertLess(rows[11]["y"], rows[12]["y"])

    def test_wrap_and_limits(self):
        page = b"<p>ab<wbr>cd</p>"
        self.assertEqual([r["text"] for r in layout(page, 64)], ["abcd"])
        self.assertEqual([r["text"] for r in layout(page, 32)], ["ab", "cd"])
        for unit in (b"<ruby>", b"<progress/>", b"<meter/>", b"<ruby>x<rt>y</ruby>"):
            body = (unit * (MAX_BYTES // len(unit))).ljust(MAX_BYTES, b"x")
            self.assertTrue(layout(body, 320))
