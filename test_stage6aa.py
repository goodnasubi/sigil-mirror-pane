"""段6aa。行内の表示と本文操作を分けて確認する。"""

import unittest
from unittest.mock import Mock

import test_stage6h
from kagami import MAX_BYTES, layout
from viewer import document_text, find_matches


class InlineTests(unittest.TestCase):
    def test_notes(self):
        page = (b'<abbr title=" Alpha ">A</abbr><abbr>B</abbr><abbr title=" ">C</abbr>'
                b'<time datetime="2026">D</time><time>E</time><time datetime>F</time>'
                b'<time datetime="??">G</time><time datetime="HI"> H<cite>I</cite> </time>')
        rows = layout(page, 1200)
        self.assertEqual(document_text(rows), "ABCDEFG HI")
        self.assertEqual([r["decoration"] for r in rows if "decoration" in r],
                         ["（Alpha）", "（2026）", "（??）"])
        self.assertFalse(list(find_matches(rows, "Alpha")))
        self.assertFalse(list(find_matches(rows, "2026")))
        self.assertEqual(len(list(find_matches(rows, "ABCDEFG HI"))), 1)

    def test_faces_and_wrap(self):
        for factor in (1, 2):
            rows = layout(b'<cite>A</cite><var>B</var><samp>C</samp><kbd>D</kbd>'
                          b'<abbr title="X">E</abbr>', 64 * factor, 100 * factor)
            self.assertEqual(document_text(rows), "ABCD\nE")
            self.assertEqual([(r["x"], r["y"]) for r in rows],
                             [(x * factor, y * factor) for x, y in
                              [(0, 0), (32, 0), (48, 0), (0, 20), (16, 20)]])
            self.assertEqual(rows[-1]["decoration"], "（X）")
            self.assertEqual([r["text"] for r in rows if r.get("italic")], ["AB"])
            self.assertEqual(list(rows[0]["code"]), [False, True])
            self.assertTrue(rows[1]["code"][0] and rows[2]["code"][0])
            self.assertTrue(rows[2]["bold"])

    def test_deep(self):
        tags = b'<time datetime="X"><ins><del><var>'
        page = (tags * ((MAX_BYTES - 1) // len(tags)) + b'X').ljust(MAX_BYTES)
        for zoom in (100, 200):
            row, = layout(page, 64, zoom)
            self.assertEqual(row["text"], "X")
            self.assertTrue(row["strike"] and row["underline"] and row["italic"])


class ViewerTests(unittest.TestCase):
    setUp = test_stage6h.FragmentTests.setUp

    def test_display_and_body(self):
        v = self.view
        v.directory, v.fragment = [], ""
        v.find_bar, v.find_query, v.find_status, v.copy_status = Mock(), Mock(), Mock(), Mock()
        hidden = b'<h2><a href="bad"><abbr title="secret">X</abbr><time datetime="Y">Z</time></a></h2>'
        v.data = (b'<h2><a href="#end"><del><ins style="color:red;background-color:blue;font-size:20px">'
                  b'A</ins></del><s><u>B</u></s><abbr title="L">C</abbr><time datetime="T">D</time>'
                  b'</a></h2><p id="end">E</p>' +
                  b''.join(b'<div ' + attr + b'>' + hidden + b'</div>' for attr in
                           (b'hidden', b'style="display:none"', b'style="visibility:hidden"')) +
                  b'<details><summary>S</summary>' + hidden + b'</details>')
        for factor in (1, 2):
            v.width = 640 * factor
            v.zoom.get.return_value = 100 * factor
            v.canvas.reset_mock()
            v.reflow()
            self.assertEqual(v.links, ["#end"])
            self.assertEqual(v.list_entries("見出し"), [("h2  ABCD", 0)])
            self.assertEqual(v.list_entries("リンク"), [("ABCD → #end", 0)])
            self.assertEqual([r["decoration"] for r in v.rows if r.get("decoration")],
                             ["（L）", "（T）", "▶"])
            self.assertEqual([v.rows[0][k] for k in ("color", "background", "size")],
                             ["#ff0000", "#0000ff", 20 * factor])
            for call in v.canvas.create_text.call_args_list[:2]:
                self.assertIn("overstrike", call.kwargs["font"])
                self.assertIn("underline", call.kwargs["font"])
            lines = v.canvas.create_line.call_args_list
            self.assertEqual(len(lines), 2)
            self.assertEqual(lines[0].args, (0, 23 * factor, 20 * factor, 23 * factor))
            self.assertIn("dash", lines[0].kwargs)
            v.copy_document()
            v.root.clipboard_append.assert_called_with("ABCD\nE\nS")
            v.selection.anchor, v.selection.cursor = 1, 4
            v.copy_body(None)
            v.root.clipboard_append.assert_called_with("BCD")
            v.matches = None
            v.find_query.get.return_value = "ABCD"
            v.find(1)
            self.assertEqual([r["text"] for r, _, _ in v.matches[0]], ["A", "B", "C", "D"])
            self.assertFalse(list(find_matches(v.rows, "X")))
            v.canvas.canvasy.return_value = 0
            v.canvas.winfo_height.return_value = 200
            v.select_link(1)
            self.assertEqual(v.selected_link, 0)
            v.canvas.yview.return_value = (0, 1)
            v.canvas.find_withtag.return_value = (v.canvas.create_line.return_value,)
            v.click(None)
            self.assertEqual(v.fragment, "#end")
