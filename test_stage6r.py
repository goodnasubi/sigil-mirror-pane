"""段6r。実際の Tk にキーイベントを送り、通信のみ置き換える。"""

import os
import unittest
from unittest.mock import patch

import test_viewer
from kagami import ViewerError


PAGE = (b'<p><a href="next">first</a></p>' + b'<p>x</p>' * 40
        + b'<p><a href="http://example.com/">last</a></p>')
URL = "https://example.com/"


@unittest.skipUnless(os.environ.get("DISPLAY"), "X ディスプレイが必要")
class BodyTests(unittest.TestCase):
    setUp = test_viewer.CanvasTests.setUp

    def key(self, name):
        self.root.focus_get().event_generate(f"<{name}>")
        self.root.update()

    def load(self, page=PAGE):
        self.path.write_bytes(page)
        self.view.load(self.path)
        self.canvas.focus_force()
        self.root.update()

    def check_clear(self):
        self.assertIsNone(self.view.selected_link)
        self.assertFalse(self.canvas.find_withtag("link_focus"))

    def test_scroll(self):
        self.load()
        page = self.canvas.winfo_height()
        end = self.view.height - page
        for key, y in [("Prior", 0), ("Down", 60), ("Next", 60 + page),
                       ("Prior", 60), ("Up", 0), ("Up", 0), ("End", end),
                       ("Down", end), ("Next", end), ("Home", 0)]:
            self.key(key)
            self.assertEqual(self.canvas.canvasy(0), y, key)

    def test_selection(self):
        self.load()
        for key, index in [("Tab", 0), ("Tab", 1), ("Tab", 0),
                           ("ISO_Left_Tab", 1), ("Shift-Tab", 0)]:
            self.key(key)
            self.assertEqual(self.view.selected_link, index)
            frame, = self.canvas.find_withtag("link_focus")
            x, y, right, bottom = self.canvas.coords(frame)
            self.assertEqual(right - x, (5 - index) * 16)
            top = self.canvas.canvasy(0)
            self.assertTrue(top <= y < bottom <= top + self.canvas.winfo_height())

    def test_enter_history_and_failure(self):
        v = self.view
        with patch("fetch._receive", return_value=(URL, PAGE.hex())) as receive:
            v.navigate(URL)
            self.canvas.focus_force()
            self.root.update()
            self.key("Tab")
            self.key("Return")
            receive.assert_called_with(URL + "next")
            self.check_clear()
            for action in (v.back, v.forward, v.reload):
                self.key("Tab")
                self.assertEqual(v.selected_link, 0)
                action()
                self.check_clear()
            self.key("ISO_Left_Tab")
        self.key("Return")
        self.assertIsNone(v.data)
        self.assertIn("HTTPSのみ", v.message["text"])
        self.check_clear()
        with patch("fetch._receive", side_effect=ViewerError("取得失敗")):
            v.navigate(URL)
            self.key("Return")
            self.key("Next")
            self.key("Tab")
            self.check_clear()

    def test_empty_switch_and_zoom(self):
        self.canvas.focus_force()
        self.root.update()
        for key in ("Down", "Return", "Tab"):
            self.key(key)
        self.check_clear()
        self.load()
        self.key("Tab")
        self.view.zoom.set(200)
        self.view.reflow()
        self.check_clear()
        self.key("Down")
        self.assertEqual(self.canvas.canvasy(0), 120)
        self.key("Tab")
        self.load(b"<p>plain</p>")
        for key in ("End", "Return", "Tab"):
            self.key(key)
        self.check_clear()

    def test_entries(self):
        self.load()
        v = self.view
        self.key("Tab")
        self.key("Escape")
        self.assertIs(self.root.focus_get(), v.entry)
        for field in (v.entry, v.find_entry):
            if field is v.find_entry:
                self.key("Control-f")
            self.assertIs(self.root.focus_get(), field)
            self.key("Next")
            self.key("End")
            self.key("Tab")
            self.assertEqual(self.canvas.canvasy(0), 0)
            self.assertEqual(v.selected_link, 0)

    def test_wrapped_local_link(self):
        self.load(b'<p><a href="../outside">' + b'x' * 40 + b'</a></p>')
        self.key("Tab")
        self.assertGreater(len(self.canvas.find_withtag("link_focus")), 1)
        self.key("Return")
        reason = self.view.message["text"]
        self.assertIn("リンクを開けません", reason)
        self.check_clear()
        self.view.message.configure(text="")
        self.canvas.event_generate("<Motion>", x=8, y=8)
        self.canvas.event_generate("<Button-1>", x=8, y=8)
        self.canvas.event_generate("<ButtonRelease-1>", x=8, y=8)
        self.assertEqual(self.view.message["text"], reason)
