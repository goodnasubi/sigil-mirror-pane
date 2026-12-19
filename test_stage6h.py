import tempfile
import unittest
from collections import deque
from pathlib import Path
from unittest.mock import Mock, patch

from kagami import layout
from viewer import Viewer


PAGE = ('''<p><a href="#%E7%AB%A0+1">go</a><a href="#missing">no</a>
<a href="#">top</a></p>''' + '<p>x</p>' * 10 +
        '<h2 id="章+1">first</h2><p id="章+1">second</p>' +
        '<p>x</p>' * 30).encode()


class FragmentTests(unittest.TestCase):
    def setUp(self):
        # Tk の描画先だけを置き換え、リンクの解決と配置は実際に行う。
        view = self.view = Viewer.__new__(Viewer)
        view.history = deque(maxlen=32)
        view.links, view.controls = [], []
        view.canvas_links, view.anchors = {}, {}
        view.width = 320
        view.data = view.url = view.root_fd = None
        view.page = view.wasm_page = view.webmcp_page = None
        for name in ("root", "canvas", "address", "message", "go", "zoom",
                     "back_button", "reload_button", "reset_page"):
            setattr(view, name, Mock())
        view.go.instate.return_value = False
        view.zoom.get.return_value = 100
        view.canvas.create_text.side_effect = iter(range(10000))
        self.addCleanup(view.close_folder)

    def click(self, index):
        v = self.view
        item = next(i for i, link in v.canvas_links.items() if link == index)
        v.canvas.find_withtag.return_value = (item,)
        v.click(None)

    def check_jumps(self):
        v = self.view
        v.canvas.yview.return_value = (.125, .25)
        self.click(0)
        self.assertEqual(v.fragment, "#%E7%AB%A0+1")
        v.canvas.yview_moveto.assert_called_with(220 / v.height)
        v.canvas.yview_moveto.reset_mock()
        self.click(1)
        v.jump("#%FF", remember=True)
        v.canvas.yview_moveto.assert_not_called()
        self.assertEqual(len(v.history), 1)
        v.canvas.yview.return_value = (220 / v.height, .5)
        self.click(2)
        v.canvas.yview_moveto.assert_called_with(0)
        v.back()
        v.canvas.yview_moveto.assert_called_with(220 / v.height)
        v.back()
        v.canvas.yview_moveto.assert_called_with(.125)
        self.assertFalse(v.history)

    def test_local(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "page.html"
            path.write_bytes(PAGE)
            self.view.load(path)
            with patch("viewer.read_link") as read:
                self.check_jumps()
                read.assert_not_called()
            self.view.open_link([], "page.html#章+1")
            self.view.canvas.yview_moveto.assert_called_with(220 / self.view.height)

    def test_https(self):
        start = "https://example.org/start"
        final = "https://example.org/sub/page"
        with patch("viewer.fetch", return_value=(final, PAGE)) as fetch:
            self.view.navigate(start + "#missing")
            self.check_jumps()
            self.view.navigate(final + "#章+1")
            self.view.address.set.assert_called_with(final + "#章+1")
            fetch.assert_called_once_with(start)

    def test_wrapped_inline_and_table(self):
        page = b'<p>ab <span id="s">c</span></p><table><tr><td id="t">z</td></tr></table>'
        anchors = {}
        rows = layout(page, 48, anchors=anchors)
        self.assertEqual(anchors, {"s": 20, "t": 40})
        self.assertEqual(rows, layout(page.replace(b' id="s"', b'').replace(b' id="t"', b''), 48))
