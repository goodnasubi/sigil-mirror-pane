"""段6y。隔離配置と Tk の開閉操作を確認する。"""

import os
import unittest
from unittest.mock import patch

import test_viewer
from kagami import MAX_BYTES, ViewerError, check_https_document, layout
from viewer import document_text


class DetailsTests(unittest.TestCase):
    def test_nested(self):
        page = (b"<details open=false><summary>A</summary><details><summary>B</summary>"
                b"C</details></details><details>D</details>")
        for toggled, text in [(set(), "A\nB"), ({1}, "A\nB\nC"), ({0, 1}, "A"),
                              ({0, 1, 2}, "A\nD"), ({1, 2}, "A\nB\nC\nD")]:
            rows = layout(page, 320, toggled=toggled)
            self.assertEqual(document_text(rows), text)
            self.assertEqual([r["detail"] for r in rows if "decoration" in r][-1], 2)

    def test_hidden(self):
        for attr in (b"hidden", b'style="display:none"', b'class="hide"'):
            page = (b"<details open " + attr + b"><summary>A</summary><a href='no'>X</a></details>"
                    b"<details><summary " + attr + b">B</summary>Y</details>"
                    b"<details open><summary " + attr + b">C</summary>Z</details>"
                    b"<style>.hide{visibility:hidden}</style>")
            links = []
            rows = layout(page, 320, links=links)
            self.assertEqual(document_text(rows), "Z")
            self.assertFalse(links)
            self.assertFalse(any("detail" in row for row in rows))
        with self.assertRaises(ViewerError):
            check_https_document(b'<details><img src="http://example.com/x"></details>')

    def test_empty_visible_summary(self):
        page = (b'<details style="visibility:hidden">'
                b'<summary style="visibility:visible"></summary></details>')
        rows = layout(page, 320)
        self.assertEqual([(r["decoration"], r["detail"]) for r in rows], [("▶", 0)])

    def test_deep(self):
        for tag, count in [(b"<details open>", MAX_BYTES // 14), (b"<details>", 1)]:
            rows = layout(tag * (MAX_BYTES // len(tag)), 320)
            self.assertEqual(len(rows), count)


@unittest.skipUnless(os.environ.get("DISPLAY"), "X ディスプレイが必要")
class InteractionTests(unittest.TestCase):
    setUp = test_viewer.CanvasTests.setUp

    def send(self, event, **kwargs):
        self.canvas.event_generate(event, **kwargs)
        self.root.update()

    def click(self, x, y):
        for event in ("<Motion>", "<Button-1>", "<ButtonRelease-1>"):
            self.send(event, x=x, y=y)

    def test_visible_summary(self):
        self.root.geometry("500x400")
        for start in (b'<div><details style="visibility:hidden">',
                      b'<div style="visibility:hidden"><details>'):
            with self.subTest(start=start):
                self.path.write_bytes(start + b'<summary style="visibility:visible">A</summary>'
                                      b'<div style="visibility:visible"><h2 id="h">Title</h2>'
                                      b'<a href="#h">go</a></div></details></div><p>Z</p>')
                self.view.load(self.path)
                self.canvas.focus_force()
                self.root.update()
                self.check_body(False)
                self.assertEqual(self.view.rows[0].get("decoration"), "▶")
                self.send("<Tab>")
                self.send("<Return>")
                self.check_body(True)
                self.click(25, 8)
                self.check_body(False)

    def test_link_click(self):
        self.path.write_bytes(b'<details><summary>A</summary><a href="#dest">go</a>'
                              b'</details><p id="dest">end</p>')
        v = self.view
        self.root.geometry("500x350")
        v.load(self.path)
        self.root.update()
        self.click(5, 26)
        self.assertEqual(v.fragment, "")
        self.click(5, 6)
        self.click(5, 26)
        self.assertEqual(v.fragment, "#dest")
        self.click(5, 6)
        self.assertNotIn(0, v.canvas_links.values())
        self.assertEqual(v.selection.text, "A\nend")

    def test_nested_scroll(self):
        self.path.write_bytes(b"<p>before</p>" * 10 +
                              b"<details open><summary>A</summary><details><summary>B</summary>"
                              b"C</details></details>" + b"<p>after</p>" * 20)
        v = self.view
        self.root.geometry("500x350")
        v.load(self.path)
        self.canvas.focus_force()
        self.root.update()
        v.scroll_to(180)
        self.send("<Tab>")
        self.send("<Tab>")
        self.send("<space>")
        self.assertIn("C", v.selection.text)
        self.send("<Shift-Tab>")
        self.send("<Return>")
        self.assertNotIn("B", v.selection.text)
        self.send("<Return>")
        self.assertIn("C", v.selection.text)
        self.assertEqual(self.canvas.canvasy(0), 180)

    def test_fallback(self):
        self.path.write_bytes(b"<details>body</details>")
        v = self.view
        v.load(self.path)
        self.root.update()
        self.assertEqual(v.rows[0]["decoration"], "▶詳細")
        self.assertEqual(v.selection.text, "")
        self.click(22, 8)
        self.assertEqual(v.selection.text, "body")
        self.assertEqual(v.rows[0]["decoration"], "▼詳細")
        v.new_tab()
        v.switch_tab(0)
        self.assertEqual(v.selection.text, "body")
        self.assertFalse(v.list_entries("見出し"))
        self.assertFalse(v.list_entries("リンク"))
        for query in ("詳細", "▼"):
            v.find_query.set(query)
            v.find(1)
            self.assertFalse(v.matches)

    @patch("viewer.fetch")
    def test_toggle(self, fetch):
        page = (b'<details><summary style="font-size:20px;color:red;background-color:blue">'
                b'A</summary><h2 id="h">Title</h2><a href="#h">go</a></details><p>Z</p>')
        fetch.return_value = "https://example.com/", page
        v, c = self.view, self.canvas
        v.navigate(fetch.return_value[0])
        self.root.geometry("500x400")
        c.focus_force()
        self.root.update()
        for scale in (1, 2):
            v.zoom.set(100 * scale)
            v.reflow()
            marker, title = v.rows[:2]
            self.assertEqual((marker["color"], marker["background"]), ("#ff0000", "#0000ff"))
            self.assertEqual(title["x"], 20 * scale)
            self.check_body(False)
            self.send("<Tab>")
            self.send("<Return>")
            self.check_body(True)
            self.send("<space>")
            self.check_body(False)
            self.click(25 * scale, 8 * scale)
            self.check_body(True)
            self.send("<Tab>")
            self.assertEqual(v.selected_link, 0)
            self.click(6, 8)
            self.check_body(False)
            self.assertEqual(v.zoom.get(), 100 * scale)
            self.assertFalse(v.history)
        fetch.assert_called_once()

    def check_body(self, opened):
        v = self.view
        text = "A\nTitle\ngo\nZ" if opened else "A\nZ"
        self.assertEqual(document_text(v.rows), text)
        v.copy_document()
        self.assertEqual(self.root.clipboard_get(), text)
        sel = v.selection
        sel.move(self.canvas, 0)
        sel.move(self.canvas, len(sel.cells) - 1)
        v.copy_body(None)
        self.assertEqual(self.root.clipboard_get(), text)
        for name in ("見出し", "リンク"):
            self.assertEqual(len(v.list_entries(name)), int(opened))
        self.assertEqual(v.links, ["#h"] if opened else [])
        self.assertEqual(0 in v.canvas_links.values(), opened)
        self.assertEqual("h" in v.anchors, opened)
        for query in ("▶", "▼", "Title"):
            v.find_query.set(query)
            v.find(1)
            self.assertEqual(bool(v.matches), opened and query == "Title")
