"""段6ac。セクション間の余白と本文操作。"""

import unittest
from unittest.mock import Mock

import test_stage6h
from kagami import MAX_BYTES, layout
from viewer import document_text, find_matches


class SectionTests(unittest.TestCase):
    def test_boundaries(self):
        tags = "main article section nav header footer aside hgroup search".split()
        page = "".join(f"<{t}><p>A</p><p>B</p></{t}>" for t in tags + ["search"])
        for scale in (1, 2):
            rows = layout(page.encode(), 320, 100 * scale)
            self.assertEqual([(r["text"], r["y"]) for r in rows],
                             [(text, (48 * i + offset) * scale) for i in range(10)
                              for text, offset in (("A", 0), ("B", 20))])

    def test_nested_and_empty(self):
        page = (b"<main>A<article> <section><ul><li>L</ul><table><tr><td>T</table>"
                b"<figure>F</figure></section> </article>B<header><hgroup> </hgroup></header>"
                b"<aside></aside><p>C</p></main>")
        rows = layout(page, 320)
        self.assertEqual(document_text(rows), "A\n・L\nT\nF\nB\nC")
        self.assertEqual([r["y"] for r in rows], [0, 28, 48, 68, 96, 116])
        self.assertEqual(rows[3]["x"], 16)

    def test_deep(self):
        start, end = b"<p>A</p>", b"<p>B</p>"
        page = start + b"<nav>" * ((MAX_BYTES - len(start + end)) // 5) + end
        for scale in (1, 2):
            rows = layout(page.ljust(MAX_BYTES), 96, 100 * scale)
            self.assertEqual([(r["text"], r["y"]) for r in rows], [("A", 0), ("B", 28 * scale)])


class ViewerTests(unittest.TestCase):
    setUp = test_stage6h.FragmentTests.setUp

    def test_body_and_links(self):
        v = self.view
        v.directory, v.fragment = [], ""
        v.copy_status = Mock()
        hidden = b'<section><h2><a href="bad">X</a></h2></section>'
        v.data = (b'<header><hgroup><h2>A</h2></hgroup></header>'
                  b'<nav><a href="#end">B</a></nav><article id="end">C</article>' +
                  b''.join(b'<aside ' + attr + b'>' + hidden + b'</aside>' for attr in
                           (b'hidden', b'style="display:none"', b'style="visibility:hidden"')) +
                  b'<details><summary>S</summary>' + hidden + b'</details>')
        for scale in (1, 2):
            v.width = 320 * scale
            v.zoom.get.return_value = 100 * scale
            v.reflow()
            self.assertEqual(v.list_entries("見出し"), [("h2  A", 0)])
            self.assertEqual(v.list_entries("リンク"), [("B → #end", 38 * scale)])
            self.assertEqual(v.rows[1]["y"], 38 * scale)
            for query in ("B", "X", " "):
                self.assertEqual(len(list(find_matches(v.rows, query))), int(query == "B"))
            v.copy_document()
            v.root.clipboard_append.assert_called_with("A\nB\nC\nS")
            v.selection.anchor, v.selection.cursor = 2, 5
            v.copy_body(None)
            v.root.clipboard_append.assert_called_with("B\nC")
            v.canvas.canvasy.return_value = 0
            v.canvas.winfo_height.return_value = 200
            v.select_link(1)
            self.assertEqual(v.selected_link, 0)
            v.canvas.yview.return_value = (0, 1)
            item = next(item for item, target in v.canvas_links.items() if target == 0)
            v.canvas.find_withtag.return_value = (item,)
            v.click(None)
            self.assertEqual(v.fragment, "#end")
