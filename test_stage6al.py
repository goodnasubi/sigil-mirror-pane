"""段6al。表直下の本文と frameset の表示範囲。"""

import unittest
from unittest.mock import Mock

import test_stage6h
from kagami import MAX_BYTES, layout
from viewer import document_text, find_matches


class TreeTests(unittest.TestCase):
    def test_order_and_selectors(self):
        for body in (b"", b"<body>"):
            page = body + (b'<section><p>A</p><table>B<tr><td>C</td></tr>'
                           b'<div>D</div>E</table><p>F</p></section>'
                           b'<style>section{font-family:serif;font-size:20px;color:red}'
                           b'table>div{display:none} body>section>p+div{color:blue}'
                           b'div+table{color:green} div~p{color:blue}</style>')
            for k in (1, 2):
                rows = layout(page, 480*k, 100*k)
                self.assertEqual(document_text(rows), "A\nB\nD\nE\nC\nF")
                self.assertEqual([r["color"] for r in rows],
                                 ["#ff0000", "#ff0000", "#0000ff", "#ff0000",
                                  "#008000", "#0000ff"])
                for row in rows:
                    self.assertEqual((row["family"], row["size"]), ("serif", 20*k))

    def test_table_end_tags_preserve_outer_elements(self):
        div = (b'<style>div{color:red}</style><div><table>X</div>'
               b'<tr><td>C</td></tr></table><p>F</p>')
        anchor = (b'<a href="#x"><table>X</a><tr><td>C</td></tr></table><p>F</p>')
        for k in (1, 2):
            rows = layout(div, 480*k, 100*k)
            self.assertEqual(document_text(rows), "X\nC\nF")
            self.assertEqual([r["color"] for r in rows], ["#ff0000"] * 3)

            links = []
            rows = layout(anchor, 480*k, 100*k, links=links)
            self.assertEqual(document_text(rows), "X\nC\nF")
            self.assertEqual(links, ["#x"])
            self.assertEqual([r.get("links") for r in rows], [[0]] * 3)

    def test_exclusions(self):
        page = (b'<head><title>X</title><style>.off{display:none}</style></head>'
                b'<table>X1<div hidden>X</div><span class=off>X</span>'
                b'<p style="visibility:hidden">X</p><template>X</template>'
                b'<script>X</script><details><summary>S</summary>X</details>'
                b'<tr><td>C</td></tr></table><table hidden>X<div>X</div></table>'
                b'<details><summary>T</summary><table>X</table></details>')
        for k in (1, 2):
            rows = layout(page, 400*k, 100*k)
            self.assertEqual(document_text(rows), "X1\nS\nC\nT")
            self.assertEqual(len(list(find_matches(rows, "X"))), 1)

    def test_frameset(self):
        page = (b'<frameset>X<div><h1>X</h1><a href="#x">X</a></div>'
                b'<frameset><p>X</p><noframes>A<p>B</p></noframes></frameset>'
                b'<p>X</p><noframes>C</noframes></frameset>')
        for k in (1, 2):
            links, headings = [], []
            rows = layout(page, 320*k, 100*k, links=links, headings=headings)
            self.assertEqual(document_text(rows), "A\nB\nC")
            self.assertEqual((links, headings), ([], []))

    def test_structure_and_whitespace(self):
        page = (b'<p>A</p><table><caption>B</caption><colgroup><col></colgroup>'
                b'<tbody><tr><td><table>D<tr><td>E</td></tr></table></td></tr>'
                b'</tbody></table><p>F</p>')
        for k in (1, 2):
            rows = layout(page, 400*k, 100*k)
            self.assertEqual(document_text(rows), "A\nB\nD\nE\nF")
            self.assertEqual(layout(page.replace(b'><', b'>  \n  <'), 400*k, 100*k), rows)

    def test_limits(self):
        for prefix in (b'<table>', b'<div>'*5000 + b'<table>'):
            suffix = b'<tr><td>C</table>'
            text = b'A' * (MAX_BYTES - len(prefix) - len(suffix))
            rows = layout(prefix + text + suffix, 640)
            self.assertEqual("".join(r["text"] for r in rows), text.decode() + "C")


class ViewerTests(unittest.TestCase):
    setUp = test_stage6h.FragmentTests.setUp

    def test_table(self):
        v = self.view
        v.directory, v.fragment = [], ""
        v.copy_status = Mock()
        v.data = (b'<body>A<table><tr><td>E</td></tr><h2 style="padding:3px;border:1px solid red">H</h2>'
                  b'B <a href="#end">C</a> D</table><p id=end>F</p>')
        expected = "A\nH\nB C D\nE\nF"
        for k in (1, 2):
            v.width = 320*k
            v.zoom.get.return_value = 100*k
            v.reflow()
            self.assertEqual(document_text(v.rows), expected)
            self.assertEqual(len(list(find_matches(v.rows, "B C D"))), 1)
            self.assertEqual(v.list_entries("見出し"), [("h2  H", 24*k)])
            self.assertEqual(v.list_entries("リンク"), [("C → #end", 58*k)])
            v.copy_document()
            v.root.clipboard_append.assert_called_with(expected)
            v.selection.anchor, v.selection.cursor = 4, 9
            v.copy_body(None)
            v.root.clipboard_append.assert_called_with("B C D")
            v.canvas.canvasy.return_value = 0
            v.canvas.winfo_height.return_value = 200
            v.select_link(1)
            self.assertEqual(v.selected_link, 0)
            v.canvas.yview.return_value = (0, 1)
            item = next(item for item, target in v.canvas_links.items() if target == 0)
            v.canvas.find_withtag.return_value = (item,)
            v.click(None)
            self.assertEqual(v.fragment, "#end")
