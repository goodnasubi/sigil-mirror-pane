"""段6z。隔離配置と、表示位置に依存する本文操作を確認する。"""

import unittest
from unittest.mock import Mock

import test_stage6h
from kagami import MAX_BYTES, layout
from viewer import document_text, draw_y, find_matches


class SemanticTests(unittest.TestCase):
    def test_definitions_and_address(self):
        page = (b"<div><dl><div>X</div><dt>A<dt>B<dd>C<dd>D</dl>"
                b"<dt>E</dt><dd>F</dd>G<address>H</address>I</div>")
        for factor in (1, 2):
            rows = layout(page, 320, 100 * factor)
            self.assertEqual(document_text(rows), "\n".join("XABCDEFGHI"))
            self.assertEqual([r["x"] for r in rows],
                             [16 * factor if c in "CDF" else 0 for c in "XABCDEFGHI"])
            self.assertEqual([r["text"] for r in rows if r.get("bold")], list("ABE"))

    def test_deep(self):
        page = (b"<dl><dd>" * (MAX_BYTES // 8 - 1) + b"X").ljust(MAX_BYTES)
        for zoom in (100, 200):
            row, = layout(page, 64, zoom)
            self.assertEqual((row["text"], row["x"] + row["size"]), ("X", 64))

    def test_mark(self):
        rows = layout(b'<mark>A</mark><mark class="custom">B</mark>'
                      b'<mark style="background-color:transparent">C</mark>'
                      b'<style>.custom{color:red;background-color:blue;font-size:20px}</style>', 320)
        self.assertEqual(rows[0]["background"], "#ffff00")
        self.assertEqual([rows[1][k] for k in ("color", "background", "size")],
                         ["#ff0000", "#0000ff", 20])
        self.assertNotIn("background", rows[2])

    def test_scripts_and_wrap(self):
        for factor in (1, 2):
            rows = layout(b'<p>A<sub>B</sub><sup>C</sup><small>D</small>E</p>',
                          52 * factor, 100 * factor)
            self.assertEqual(document_text(rows), "ABCD\nE")
            self.assertEqual([r["size"] for r in rows], [n * factor for n in (16, 12, 12, 12, 16)])
            self.assertLess(draw_y(rows[2]), draw_y(rows[0]))
            self.assertGreater(draw_y(rows[1]), draw_y(rows[0]))
            for r in rows[:-1]:
                self.assertLessEqual(draw_y(r) + r["size"] * 5 // 4, rows[-1]["y"])
            self.assertFalse(list(find_matches(rows, "DE")))


class ViewerTests(unittest.TestCase):
    setUp = test_stage6h.FragmentTests.setUp

    def test_text_and_links(self):
        v = self.view
        v.directory, v.fragment = [], ""
        v.find_bar = Mock()
        v.copy_status, v.find_query, v.find_status = Mock(), Mock(), Mock()
        hidden = b'<dl><dt><h1><a href="bad">secret</a></h1><dd><mark>X</mark></dl>'
        v.data = (b'<dl><dt><h2><a href="#end">A<mark>B</mark></a></h2>'
                  b'<dd><a href="#end"><mark>H<sub>2</sub>O</mark></a></dl>'
                  b'<address id="end">Z</address>' +
                  b''.join(b'<div ' + attr + b'>' + hidden + b'</div>' for attr in
                           (b'hidden', b'style="display:none"', b'style="visibility:hidden"')) +
                  b'<details><summary>S</summary>' + hidden + b'</details>')
        v.reflow()
        self.assertEqual(v.links, ["#end", "#end"])
        self.assertEqual(v.list_entries("見出し"), [("h2  AB", 0)])
        self.assertEqual(v.list_entries("リンク"), [("AB → #end", 0), ("H2O → #end", 30)])
        v.copy_document()
        v.root.clipboard_append.assert_called_with("AB\nH2O\nZ\nS")
        v.selection.anchor, v.selection.cursor = 3, 6
        v.copy_body(None)
        v.root.clipboard_append.assert_called_with("H2O")
        for query, count in (("secret", 0), (" H2O", 0), ("H2O", 1)):
            v.matches = None
            v.find_query.get.return_value = query
            v.canvas.create_rectangle.reset_mock()
            v.find(1)
            self.assertEqual(len(v.matches), count)
        self.assertEqual([call.args for call in v.canvas.create_rectangle.call_args_list],
                         [(16, 30, 32, 50), (32, 34, 44, 49), (44, 30, 60, 50)])
        v.canvas.canvasy.return_value = 0
        v.canvas.winfo_height.return_value = 200
        v.select_link(1)
        v.select_link(1)
        self.assertEqual(v.selected_link, 1)
        v.canvas.yview.return_value = (0, 1)
        v.canvas.find_withtag.return_value = (v.selection.cells[4].item,)
        v.click(None)
        self.assertEqual(v.fragment, "#end")
