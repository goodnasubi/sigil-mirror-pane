"""段6u。仮想画面で実際のマウス・キーイベントを送る。"""

import os
import tkinter as tk
import unittest
from unittest.mock import patch

import test_viewer
from kagami import ViewerError
from viewer import Viewer


class NumericHostTests(unittest.TestCase):
    def test_encoded_ipv4(self):
        view = Viewer.__new__(Viewer)
        view.url = "https://example.com/"
        with patch("socket.getaddrinfo") as dns:
            for host in ("2130706433", "0x7f000001", "0177.0.0.1", "127.1",
                         "127.0.0.1.", "0"):
                with self.subTest(host=host):
                    href = f"https://{host}/"
                    self.assertEqual(view.link_target(href), (href, False))
            public = "https://134744072/"  # 8.8.8.8
            self.assertEqual(view.link_target(public), (public, True))
            dns.assert_not_called()


@unittest.skipUnless(os.environ.get("DISPLAY"), "X ディスプレイが必要")
class LinkStatusTests(unittest.TestCase):
    setUp = test_viewer.CanvasTests.setUp

    def load(self, page):
        self.path.write_bytes(page)
        self.view.load(self.path)
        self.focus()

    def focus(self):
        self.canvas.focus_force()
        self.root.update()

    def send(self, event, **kw):
        self.canvas.event_generate("<" + event + ">", **kw)
        self.root.update()

    def point(self, box):
        x, y = box[:2]
        self.send("Motion", x=x + 3, y=y + 5 - int(self.canvas.canvasy(0)))

    def status(self):
        return self.view.link_status["text"]

    def test_wrapped_and_priority(self):
        self.root.geometry("400x360")
        self.root.update()
        self.load(b'<a hidden href="secret">bad</a><a href="one#x">A</a>'
                  b'<p><a href="sub/two#y">' + b'B' * 64 + b'</a></p>')
        v = self.view
        self.assertEqual(len(v.link_boxes), 2)
        self.assertGreater(len(v.link_boxes[1]), 1)
        with patch("viewer.fetch") as fetch, patch("viewer.layout") as layout, \
                patch.object(self.root, "clipboard_append") as append, \
                patch.object(self.root, "clipboard_clear") as clear:
            self.point(v.link_boxes[0][0])
            self.assertEqual(self.status(), "one#x")
            self.send("Motion", x=200, y=5)
            self.assertEqual(self.status(), "")
            self.send("Control-c")
            clear.assert_not_called()
            self.send("Tab")
            self.assertEqual(self.status(), "one#x")
            for box in v.link_boxes[1]:
                self.point(box)
                self.assertEqual(self.status(), "sub/two#y")
            self.send("Control-c")
            append.assert_called_once_with("sub/two#y")
            self.assertEqual(v.copy_status["text"], "コピーしました")
            self.send("Leave")
            self.assertEqual(self.status(), "one#x")
            append.side_effect = tk.TclError()
            self.send("Control-c")
            append.assert_called_with("one#x")
            self.assertEqual(v.copy_status["text"], "コピーできませんでした")
            fetch.assert_not_called()
            layout.assert_not_called()
        v.reflow()
        self.assertEqual(self.status(), "")

    def test_https(self):
        v = self.view
        page = (b'<a href="../a#b">A</a><a href="http://x/">B</a>'
                b'<a href="mailto:a">C</a><a href="https://127.0.0.1/">D</a>')
        with patch("fetch._receive", return_value=("https://e.org/d/p", page.hex())) as receive:
            v.navigate("https://example.com/")
            self.focus()
            with patch("socket.getaddrinfo") as dns:
                self.send("Tab")
                self.assertEqual(self.status(), "https://e.org/a#b")
                for href in ("http://x/", "mailto:a", "https://127.0.0.1/"):
                    self.send("Tab")
                    self.assertEqual(self.status(), "開けません: " + href)
                dns.assert_not_called()
            receive.assert_called_once()
            v.reload()
            self.assertEqual(self.status(), "")
            self.send("Shift-Tab")
            self.assertIn("127.0.0.1", self.status())
            receive.side_effect = ViewerError("取得失敗")
            v.navigate("https://e.org/")
            self.assertEqual(self.status(), "")

    def test_full_copy(self):
        href = "a\nb" + "x" * 300 + "#end"
        self.load(f'<a href="{href}">go</a>'.encode())
        self.send("Tab")
        self.assertTrue(self.status().startswith("a b"))
        self.assertTrue(self.status().endswith("…"))
        with patch.object(self.root, "clipboard_clear"), \
                patch.object(self.root, "clipboard_append") as append:
            self.send("Control-c")
            append.assert_called_once_with(href)

    def test_scroll_and_fragment(self):
        self.load(b'<a href="#here">A</a>' + b'<p>text</p>' * 30)
        self.point(self.view.link_boxes[0][0])
        self.assertEqual(self.status(), "page.html#here")
        self.send("Down")
        self.assertEqual(self.status(), "")
        self.send("Home")
        self.assertEqual(self.status(), "page.html#here")

    def test_clear_and_hidden(self):
        v = self.view
        self.load(b'<a href="next">next</a>')
        self.send("Tab")
        v.zoom.set(200)
        v.reflow()
        self.assertEqual(self.status(), "")
        self.send("Tab")
        self.assertEqual(self.status(), "next")
        self.load(b'<a style="display:none" href="hidden">link</a>plain')
        self.send("Motion", x=3, y=5)
        self.send("Tab")
        self.assertEqual(self.status(), "")
        with patch.object(self.root, "clipboard_clear") as clear:
            self.send("Control-c")
            clear.assert_not_called()
