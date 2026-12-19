"""段6ab。構造要素の配置と本文操作。"""

import unittest
from unittest.mock import Mock

import test_stage6h
from kagami import MAX_BYTES, layout
from viewer import document_text, find_matches


class StructureTests(unittest.TestCase):
    def test_empty_or_missing(self):
        for empty in (False, True):
            fig = b"<figcaption> </figcaption>" if empty else b""
            title = b"<caption> </caption>" if empty else b""
            page = (b"<figure>A" + fig + b"<table>" + title +
                    b"<tr><td>B</table></figure><p>C")
            self.assertEqual([(r["text"], r["x"], r["y"]) for r in layout(page, 320)],
                             [("A", 16, 0), ("B", 16, 20), ("C", 0, 40)])

    def test_wrap_and_anchor(self):
        for scale in (1, 2):
            anchors = {}
            rows = layout(b'<figure>ABC<hr id="cut">DEF</figure><p>G', 48 * scale,
                          100 * scale, anchors=anchors)
            self.assertEqual(anchors["cut"], 40 * scale)
            self.assertEqual(rows[2]["rule"], 32 * scale)
            self.assertEqual([r["y"] for r in rows], list(range(0, 120 * scale, 20 * scale)))
            self.assertEqual(document_text(rows), "AB\nC\nDE\nF\nG")

    def test_deep(self):
        tags = b"<figure><figcaption>"
        end = b"<hr><table><caption>T</caption><tr><td>X"
        page = (tags * ((MAX_BYTES - len(end)) // len(tags)) + end).ljust(MAX_BYTES)
        for zoom in (100, 200):
            rows = layout(page, 96, zoom)
            self.assertEqual(document_text(rows), "T\nX")
            self.assertEqual(rows[0]["rule"], 64)


class ViewerTests(unittest.TestCase):
    setUp = test_stage6h.FragmentTests.setUp

    def test_structure_and_body(self):
        v = self.view
        v.directory, v.fragment = [], ""
        v.copy_status = Mock()
        hidden = (b'<figure><h2><a href="bad">X</a></h2><figcaption>X</figcaption>'
                  b'<hr><table><caption>X</caption><tr><td>X</table></figure>')
        v.data = (b'<figure><h2><a href="#end">A</a></h2><figcaption>B</figcaption>'
                  b'<hr><table><caption>C</caption><tr><td id="end">D</table></figure>' +
                  b''.join(b'<div ' + attr + b'>' + hidden + b'</div>' for attr in
                           (b'hidden', b'style="display:none"', b'style="visibility:hidden"')) +
                  b'<details><summary>S</summary>' + hidden + b'</details>')
        for scale in (1, 2):
            v.width = 320 * scale
            v.zoom.get.return_value = 100 * scale
            v.canvas.reset_mock()
            v.reflow()
            self.assertTrue(v.rows[1]["italic"])
            self.assertTrue(v.rows[3]["bold"])
            self.assertEqual([r["x"] for r in v.rows[:5]], [16 * scale] * 5)
            v.canvas.create_line.assert_called_once()
            self.assertEqual(v.canvas.create_line.call_args.args,
                             tuple(n * scale for n in (16, 60, 320, 60)))
            self.assertEqual(v.list_entries("見出し"), [("h2  A", 0)])
            self.assertEqual(v.list_entries("リンク"), [("A → #end", 0)])
            for query in ("B", "C", "─", "X"):
                self.assertEqual(len(list(find_matches(v.rows, query))), int(query in "BC"))
            v.copy_document()
            v.root.clipboard_append.assert_called_with("A\nB\nC\nD\nS")
            v.selection.anchor, v.selection.cursor = 2, 5
            v.copy_body(None)
            v.root.clipboard_append.assert_called_with("B\nC")
            v.canvas.canvasy.return_value = 0
            v.canvas.winfo_height.return_value = 200
            v.select_link(1)
            self.assertEqual(v.selected_link, 0)
            v.canvas.yview.return_value = (0, 1)
            v.canvas.find_withtag.return_value = (next(item for item, target in v.canvas_links.items() if target == 0),)
            v.click(None)
            self.assertEqual(v.fragment, "#end")
