"""段6m。参照先には接続せず、本文中の説明だけを読む。"""

import unittest
from unittest.mock import patch

import fetch
from kagami import MAX_BYTES, ViewerError, layout
from test_fetch import URL
from test_stage6g import receive


class MediaTests(unittest.TestCase):
    def check_page(self, page, expected):
        data = page.encode()
        for body in (data, receive(data)):
            links, controls = [], []
            rows = layout(body, 320, links=links, controls=controls)
            self.assertEqual("".join(row["text"] for row in rows), expected)
            self.assertEqual((links, controls), ([], []))

    def test_nested(self):
        self.check_page(
            '<audio src="/a" title="声">音声</audio><video poster="/v" aria-label="海">'
            '<source src="/clip"><track label="字幕" src="/sub"></video>'
            '<canvas>図</canvas><object data="/o"><embed src="/e">代替</object>'
            '<picture><source srcset="/p 2x"><img src="/i" alt="絵"></picture>'
            '<map><area href="/link" alt="東"></map>',
            '[audio title=声]音声[video aria-label=海][source][track label=字幕]'
            '[canvas]図[object][embed]代替[picture][source]絵[map][area alt=東]')

    def test_embedded(self):
        self.check_page(
            '<iframe title="枠" src="/f" srcdoc="秘密"><a href="/x">非表示</a></iframe>'
            '<svg><title>A&amp;B</title><desc>図形</desc><text>隠す</text>'
            '<script>秘密</script><foreignObject><h1>見出し</h1></foreignObject>'
            '<svg><a href="/y">秘密</a></svg></svg><p>後</p>',
            '[iframe title=枠][svg][title]A&B[desc]図形後')

    def test_attributes(self):
        self.check_page(
            '<area alt aria-label=" " title=""><embed src=":::" title=" 一 " title="二">'
            '<track label><video alt="A" title="C" aria-label="B"/>',
            '[area][embed title=一][track][video alt=A aria-label=B title=C]')

    def test_document_only(self):
        page = (b'<video autoplay src="/v" poster="/p"><track src="/s"></video>'
                b'<iframe src="https://example.invalid/frame"></iframe>')
        with patch("fetch._receive", return_value=[URL, page.hex()]) as request:
            layout(page, 320)
            request.assert_not_called()
            layout(fetch.fetch(URL)[1], 320)
            request.assert_called_once_with(URL)
        with self.assertRaises(ViewerError):
            receive(b'<svg><style>p{background:url(http://host/x)}</style></svg>')

    def test_colors_and_heading(self):
        tags = 'audio video iframe canvas svg embed object picture source track map area'.split()
        rules = ''.join(f'{tag}{{color:#{i:06x}}}' for i, tag in enumerate(tags, 1))
        content = ''.join(f'<{tag}/>' for tag in tags)
        page = f'<style>{rules}</style><h2><a href="#x">{content}</a></h2>'.encode()
        headings, links = [], []
        rows = layout(page, 4096, headings=headings, links=links)
        self.assertEqual([r["color"] for r in rows], [f"#{i:06x}" for i in range(1, 13)])
        self.assertEqual(headings[0][1], ''.join(f'[{tag}]' for tag in tags))
        self.assertEqual(links, ["#x"])

    def test_limits(self):
        for unit in (b'<map>', b'<area>', b'<audio>', b'<svg/>', b'<source>'):
            body = (unit * (MAX_BYTES // len(unit))).ljust(MAX_BYTES, b'x')
            self.assertTrue(layout(body, 320))
