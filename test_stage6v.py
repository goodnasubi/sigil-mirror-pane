"""段6v。実際の Canvas の座標・キー操作とクリップボードを照合する。"""

import os
import tkinter as tk
import unittest
from unittest.mock import patch

import test_viewer
from kagami import ViewerError


@unittest.skipUnless(os.environ.get("DISPLAY"), "X ディスプレイが必要")
class SelectionTests(unittest.TestCase):
    setUp = test_viewer.CanvasTests.setUp

    def load(self, page):
        self.root.geometry("400x420")
        self.root.update()
        self.path.write_bytes(page)
        self.view.load(self.path)
        self.canvas.focus_force()
        self.root.update()

    def send(self, event, **kw):
        self.canvas.event_generate("<" + event + ">", **kw)
        self.root.update()

    def test_drag(self):
        self.load(b'<a href="next">abc</a><span hidden>secret</span>'
                  b'<span style="visibility:hidden">hide</span><p>' + b'x' * 32 +
                  b'</p><table><tr><td>A<td>B</table><p>end</p>')
        rows = self.view.rows
        lines = [r["text"] for r in rows if r["text"].startswith("x")]
        self.assertGreater(len(lines), 1)
        expected = "bc\n" + "\n".join(lines) + "\nA│B"
        bottom = next(r["y"] for r in rows if r["text"] == "B") + 5
        with patch("viewer.fetch") as fetch, patch("viewer.layout") as layout, \
                patch("viewer.read_link") as read, patch("socket.getaddrinfo") as dns:
            self.send("Motion", x=17, y=5)
            self.send("Button-1", x=17, y=5)
            self.send("B1-Motion", x=48, y=bottom)
            c = self.canvas
            boxes = {tuple(c.coords(i)[:2]) for i in c.find_withtag("selection")}
            marked = sorted((y, x, c.itemcget(i, "text")) for i in c.find_all()
                            if c.type(i) == "text" and c.itemcget(i, "fill") == "white"
                            for x, y in [c.coords(i)])
            self.assertEqual(boxes, {(x, y) for y, x, _ in marked})
            self.assertEqual("".join(t for _, _, t in marked), expected.replace("\n", ""))
            self.send("ButtonRelease-1", x=48, y=bottom)
            self.send("Control-c")
            self.assertEqual(self.root.clipboard_get(), expected)
            self.assertEqual(self.view.copy_status["text"], "コピーしました")
            self.send("F8")
            self.assertEqual(self.root.clipboard_get(), "a" + expected + "\nend")
            for operation in fetch, layout, read, dns:
                operation.assert_not_called()

    def test_keys_and_link(self):
        self.load(b'<a href="dest">abc</a><p>def</p>')
        self.send("Tab")
        self.send("Control-c")
        self.assertEqual(self.root.clipboard_get(), "dest")
        self.send("Shift-Right")
        self.send("Shift-Down")
        self.send("Shift-Left")
        self.assertEqual(len(self.canvas.find_withtag("caret")), 2)
        self.send("Control-c")
        self.assertEqual(self.root.clipboard_get(), "abc\n")
        with patch.object(self.root, "clipboard_append", side_effect=tk.TclError):
            self.send("Control-c")
        self.assertEqual(self.view.copy_status["text"], "コピーできませんでした")
        self.send("Shift-Up")
        self.send("Control-c")
        self.assertEqual(self.root.clipboard_get(), "dest")

    def check_clear(self):
        self.assertFalse(self.canvas.find_withtag("selection"))
        self.canvas.focus_force()
        self.root.update()
        with patch.object(self.root, "clipboard_clear") as clear:
            self.send("Control-c")
            clear.assert_not_called()

    def test_clear(self):
        self.load(b"<p>abcd</p>")
        v = self.view
        for action in (lambda: self.send("Escape"), v.reflow, v.reload,
                       lambda: self.load(b"<p>new</p>")):
            self.send("Shift-Right")
            self.assertTrue(self.canvas.find_withtag("selection"))
            action()
            self.check_clear()
        self.send("Button-1", x=47, y=5)
        self.send("B1-Motion", x=16, y=5)
        self.send("ButtonRelease-1", x=16, y=5)
        self.send("Control-c")
        self.assertEqual(self.root.clipboard_get(), "ew")
        self.send("Button-1", x=200, y=50)
        self.send("ButtonRelease-1", x=200, y=50)
        self.check_clear()

    def test_history_zoom_failure(self):
        v = self.view
        with patch("viewer.fetch", side_effect=lambda url: (url, b"<p>page</p>")) as fetch:
            v.navigate("https://example.com/")
            v.navigate("https://example.com/b")
            self.canvas.focus_force()
            self.root.update()
            v.zoom.set(200)
            for action in (v.reflow, v.back, v.forward, v.reload):
                self.send("Shift-Right")
                self.assertTrue(self.canvas.find_withtag("selection"))
                action()
                self.check_clear()
            self.send("Shift-Right")
            fetch.side_effect = ViewerError("取得失敗")
            v.navigate("https://example.com/c")
            self.check_clear()

    def test_scrolled_drag_back_over_anchor(self):
        self.load(b"<p>first</p>" * 30 + b"<p>abcdef</p>")
        self.send("End")
        top = int(self.canvas.canvasy(0))
        self.assertGreater(top, 0)
        y = self.view.rows[-1]["y"] - top + 5
        self.send("Button-1", x=48, y=y)
        self.send("B1-Motion", x=96, y=y)
        self.send("B1-Motion", x=16, y=y)
        self.send("ButtonRelease-1", x=16, y=y)
        self.assertEqual(len(self.canvas.find_withtag("selection")), 2)
        self.send("Control-c")
        self.assertEqual(self.root.clipboard_get(), "bc")
