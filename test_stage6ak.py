"""段6ak。裸テキストの配置と本文操作。"""

import unittest
from unittest.mock import Mock

import test_stage6h
from kagami import MAX_BYTES, layout
from viewer import document_text, find_matches


class BareTextTests(unittest.TestCase):
    def test_order_and_inheritance(self):
        for prefix in (b'', b'<html>', b'<head></head>', b'<html><head></head><body>'):
            page = (prefix + b' A <div>B<p>C</p>D</div>\n  <p>E</p> F'
                    b'<style>html{font-size:20px} head+body{color:red;font-family:serif}'
                    b'html>body>div{color:blue}</style>')
            for k in (1, 2):
                rows = layout(page, 320*k, 100*k)
                self.assertEqual(document_text(rows), "A\nB\nC\nD\nE\nF")
                self.assertEqual([r["color"] for r in rows],
                                 ["#ff0000"] + ["#0000ff"]*3 + ["#ff0000"]*2)
                for row in rows:
                    self.assertEqual((row["family"], row["size"]), ("serif", 20*k))

    def test_html_text_after_body(self):
        page = b'<html style="color:blue"><body style="color:red">A</body>B</html>'
        for k in (1, 2):
            rows = layout(page, 320*k, 100*k)
            self.assertEqual([(r["text"], r["color"]) for r in rows],
                             [("A", "#ff0000"), ("B", "#0000ff")])

    def test_exclusions(self):
        page = (b'<head><title>X</title><title>X</title><script>X</script>'
                b'<style>.off{display:none}</style><template>X</template></head>'
                b'A<div hidden>X</div><div class=off>X</div>'
                b'<div style="visibility:hidden">X</div><details><summary>S</summary>'
                b'X<div>X</div></details>B')
        for k in (1, 2):
            rows = layout(page, 320*k, 100*k)
            self.assertEqual(document_text(rows), "A\nS\nB")
            self.assertFalse(list(find_matches(rows, "X")))
            for empty in (b'<body> \n ', b'<body hidden>X', b'<frameset>X</frameset>',
                          b'<head><title>X</title></head>'):
                self.assertEqual(layout(empty, 320*k, 100*k), [])

    def test_limit(self):
        for prefix in (b'', b'<div>'*5000):
            text = b'A' * (MAX_BYTES - len(prefix))
            rows = layout(prefix + text, 640)
            self.assertEqual("".join(r["text"] for r in rows), text.decode())


class ViewerTests(unittest.TestCase):
    setUp = test_stage6h.FragmentTests.setUp

    def test_body(self):
        v = self.view
        v.directory, v.fragment = [], ""
        v.copy_status = Mock()
        v.data = (b'<body>A<h2 style="padding:3px;border:1px solid red">H</h2>'
                  b'B <a href="#end">C</a> D<p id=end>E</p>F')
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
