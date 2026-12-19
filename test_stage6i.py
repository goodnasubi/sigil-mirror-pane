import tempfile
import tkinter as tk
import unittest
from collections import deque
from pathlib import Path
from unittest.mock import Mock, patch

from viewer import Viewer


PAGE = (b'<p>Hit</p><p><a href="#a">hit</a>hit</p><p id="a"><img alt="hit"></p>'
        + b'<p>x</p>' * 30)


class FindTests(unittest.TestCase):
    def setUp(self):
        v = self.view = Viewer.__new__(Viewer)
        v.history = deque(maxlen=32)
        v.links, v.controls = [], []
        v.canvas_links, v.anchors = {}, {}
        v.width = 320
        v.data = v.url = v.root_fd = None
        v.page = v.wasm_page = v.webmcp_page = None
        for name in ("root", "canvas", "address", "message", "go", "zoom",
                     "back_button", "reload_button", "reset_page", "find_bar", "find_status"):
            setattr(v, name, Mock())
        v.go.instate.return_value = False
        v.zoom.get.return_value = 100
        v.find_query = tk.StringVar(tk.Tcl())
        trace = v.find_query.trace_add("write", v.clear_matches)
        self.addCleanup(v.find_query.trace_remove, "write", trace)
        self.addCleanup(v.close_folder)

    def check_search(self):
        v = self.view
        v.find_query.set("hit")
        for step, number, x, y in [(1, 1, 0, 20), (1, 2, 48, 20), (-1, 1, 0, 20),
                                   (-1, 3, 0, 40), (1, 1, 0, 20)]:
            v.find(step)
            v.find_status.configure.assert_called_with(text=f"3件中{number}件目")
            v.canvas.yview_moveto.assert_called_with(y / v.height)
            self.assertEqual(v.canvas.create_rectangle.call_args.args, (x, y, x + 48, y + 20))
        v.canvas.yview_moveto.reset_mock()
        for query in ("missing", "", "ｈｉｔ", "Hithit"):
            v.find_query.set(query)
            v.find(1)
            v.find_status.configure.assert_called_with(text="0件")
        v.end_find()
        v.canvas.yview_moveto.assert_not_called()
        self.assertFalse(v.history)
        self.assertEqual(v.data, PAGE)
        v.find_query.set("hit")
        v.find(1)
        v.canvas.yview.return_value = (20 / v.height, .5)
        v.jump("#a", remember=True)
        self.assertEqual(v.find_query.get(), "")
        v.back()
        v.canvas.yview_moveto.assert_called_with(20 / v.height)

    def test_local(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "page.html"
            path.write_bytes(PAGE)
            self.view.load(path)
            with patch("builtins.open") as read, patch("viewer.read_link") as link:
                self.check_search()
                read.assert_not_called()
                link.assert_not_called()

    def test_https(self):
        url = "https://example.org/page"
        with patch("viewer.fetch", return_value=(url, PAGE)) as fetch:
            self.view.navigate(url)
            self.check_search()
            fetch.assert_called_once_with(url)
