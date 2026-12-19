"""段6e の本文要素を実際の隔離・時間上限で配置する。"""

import unittest

from kagami import MAX_BYTES, ViewerError, check_https_document, layout


class BodyTests(unittest.TestCase):
    def test_alt(self):
        links = []
        rows = layout(b'<p>A<img><img alt=""><a href="/x"><img src="https://example.invalid/i" '
                      b'alt="B&amp;C"/></a>D<template><img alt="hidden"></template></p>',
                      320, links=links)
        self.assertEqual(links, ["/x"])
        self.assertEqual(rows[0]["text"], "AB&CD")
        self.assertEqual(rows[0]["links"], [None, 0, 0, 0, None])
        self.assertEqual(layout(b'<img alt="alone">', 320)[0]["text"], "alone")
        with self.assertRaises(ViewerError):
            check_https_document(b'<img src="http://example.invalid/i" alt="">')

    def test_structure_and_colors(self):
        page = """<details open><summary><span>概要</span></summary>本文
        <figure>図<img alt="猫"><figcaption>説明</figcaption></figure></details>
        <dl>一覧<dt>用語<dd>定義<dt>次</dl>"""
        tags = "summary details figure img figcaption dl dt dd".split()
        css = "".join(f"{tag}{{color:#{i:06x}}}" for i, tag in enumerate(tags, 1))
        rows = layout((page + "<style>" + css + "</style>").encode(), 320)
        rows = [r for r in rows if r["text"]]
        self.assertEqual([(r["text"], r["x"], r["y"], r.get("bold", False)) for r in rows], [
            ("概要", 16, 0, True), ("本文", 0, 20, False),
            ("図", 16, 40, False), ("猫", 32, 40, False), ("説明", 16, 60, True),
            ("一覧", 0, 80, False), ("用語", 0, 100, True),
            ("定義", 16, 120, False), ("次", 0, 140, True)])
        self.assertEqual([r["color"] for r in rows],
                         [f"#{i:06x}" for i in (1, 2, 3, 4, 5, 6, 7, 8, 7)])

    def test_nested_empty_and_mismatched(self):
        page = (b"<dl><dt><dd>A<dl></dd><dt>B<dd><p>CD</dl>E"
                b"<dd><figure/><details><summary/></details>F</dl><p>G")
        rows = layout(page, 48)
        self.assertEqual([(r["text"], r["x"]) for r in rows],
                         list(zip([*"ABCDE", "", "F", "G"], [16, 16, 32, 32, 16, 16, 16, 0])))
        self.assertEqual([r["y"] for r in rows], list(range(0, 160, 20)))
        self.assertEqual([r["x"] for r in layout(page, 16)], [0] * 8)

    def test_full_documents(self):
        for data, count in [(b"<dt>x<dd>y" * 6553, 13106),
                            (b"<dl>" * 8000 + b"</summary>" * 3300 + b"z", 1)]:
            rows = layout(data.ljust(MAX_BYTES), 320)
            self.assertEqual(len(rows), count)
