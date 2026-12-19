"""段6am。表内部の本文の移動と、表直下で始まる次の表。"""

import unittest
from unittest.mock import Mock

import test_stage6h
from kagami import MAX_BYTES, layout
from viewer import document_text, find_matches


class TreeTests(unittest.TestCase):
    def test_next_table(self):
        cases = [
            (b'<table><table>X<tr><td>Y</td></tr></table><tr><td>Z</td></tr></table>',
             "X\nY\nZ"),
            (b'<p>A</p><table>B<tr><td>C</td></tr><table><div>D</div>'
             b'<tr><td>E</td></tr></table><p>F</p></table><p>G</p>',
             "A\nB\nC\nD\nE\nF\nG"),
            (b'<table><caption>K</caption><tbody><tr><th><table>X<tr><td>Y</td>'
             b'</tr></table></th>Z</tr></tbody></table>', "Z\nK\nX\nY"),
        ]
        for page, expected in cases:
            for k in (1, 2):
                self.assertEqual(document_text(layout(page, 480*k, 100*k)), expected)

    def test_wrapper_boundary(self):
        for tag in (b'div', b'p', b'li', b'a'):
            page = (b'<table><' + tag + b'>A<tr><td>B</td></tr>'
                    b'<table><tr><td>C</td></tr></table>')
            with self.subTest(tag=tag):
                self.assertEqual(document_text(layout(page, 480)), "A\nB\nC")
        page = (b'<table><tr><div>A<table><tr><td>Y</td></tr></table>'
                b'</div><td>B</td></tr></table>')
        self.assertEqual(document_text(layout(page, 480)), "A\nY\nB")

    def test_hidden_siblings(self):
        cases = [
            (b'<style>caption+tbody{display:none}</style>'
             b'<table><caption>K</caption><tbody>X<tr><td>B</td></tr></tbody></table>', "K"),
            (b'<style>caption~thead{display:none}</style>'
             b'<table><caption>K</caption><thead>X<tr><td>B</td></tr></thead></table>', "K"),
            (b'<style>tr+tr{display:none}</style>'
             b'<table><td>A</td><tr>X<td>B</td></tr></table>', "A"),
        ]
        for page, expected in cases:
            with self.subTest(page=page):
                self.assertEqual(document_text(layout(page, 480)), expected)

    def test_parts(self):
        for tag in (b"thead", b"tbody", b"tfoot", b"tr", b"colgroup"):
            part = b'<' + tag + b'>B<div>D</div>E</div></' + tag + b'>'
            page = (b'<div id=outer><p>A</p><table>' + part +
                    b'<tr><td>C</td></tr></table><p>F</p></div>'
                    b'<style>#outer{font-family:serif;color:red;font-size:20px}'
                    b'table div{display:none} #outer>p+div{color:blue}'
                    b'div+table{color:green}</style>')
            for k in (1, 2):
                rows = layout(page, 480*k, 100*k)
                self.assertEqual(document_text(rows), "A\nB\nD\nE\nC\nF")
                self.assertEqual([r["color"] for r in rows],
                                 ["#ff0000", "#ff0000", "#0000ff", "#ff0000",
                                  "#008000", "#ff0000"])
                for row in rows:
                    self.assertEqual((row["family"], row["size"]), ("serif", 20*k))

    def test_outer_link(self):
        page = (b'<a href="#end"><table><tbody><tr>X</a><td>C</td></tr>'
                b'</tbody></table><p>F</p></a>')
        for k in (1, 2):
            links = []
            rows = layout(page, 480*k, 100*k, links=links)
            self.assertEqual(document_text(rows), "X\nC\nF")
            self.assertEqual(links, ["#end"])
            self.assertEqual([r["links"] for r in rows], [[0]] * 3)

    def test_exclusions(self):
        page = (b'<style>table>tbody.off tr{display:none}</style>'
                b'<table><colgroup hidden>X</colgroup><thead style="visibility:hidden">'
                b'X</thead><tbody class=off><tr>X<div>X</div></tr></tbody>'
                b'<tbody><tr><title>X</title><script>X</script><template>X</template>'
                b'<div hidden><table>X<tr><td>X</td></tr></table></div>'
                b'<span hidden>X</span><div style="display:none">X</div>'
                b'<p style="visibility:hidden">X</p><details><summary>S</summary>X</details>'
                b'<td>C</td></tr></tbody></table>')
        for k in (1, 2):
            self.assertEqual(document_text(layout(page, 480*k, 100*k)), "S\nC")

    def test_order_and_whitespace(self):
        page = (b'<table><caption>K</caption><colgroup><col><p>A</p></colgroup>'
                b'<thead><tr><th>H</th><p>B</p></tr></thead><tbody><p>C</p>'
                b'<tr><td>D</td><p>E</p></tr><p>F</p></tbody></table>')
        for k in (1, 2):
            rows = layout(page, 480*k, 100*k)
            self.assertEqual(document_text(rows), "A\nB\nC\nE\nF\nK\nH\nD")
            self.assertEqual(layout(page.replace(b'><', b'>  \n  <'), 480*k, 100*k), rows)

    def test_limits(self):
        page = b'<table><div>'*2000 + b'X' + b'</div></table>'*2000
        self.assertEqual(document_text(layout(page, 640)), "X")
        for unit in (b'<table>X', b'<tr>X'):
            count = (MAX_BYTES - 7) // len(unit)
            rows = layout(b'<table>' + unit*count, 640)
            self.assertEqual("".join(r["text"] for r in rows), "X"*count)


class ViewerTests(unittest.TestCase):
    setUp = test_stage6h.FragmentTests.setUp

    def test_table(self):
        v = self.view
        v.directory, v.fragment = [], ""
        v.copy_status = Mock()
        v.data = (b'<body>A<table><tbody><tr><td>E</td><h2 style="padding:3px;border:1px solid red">H</h2>'
                  b'B <a href="#end">C</a> D</tr></tbody></table><p id=end>F</p>')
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
