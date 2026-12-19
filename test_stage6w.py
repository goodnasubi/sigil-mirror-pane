"""段6w。Tk の実イベントと固定文書でタブ境界を検査する。"""

import os
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

import test_javascript
import test_viewer
import test_webmcp_viewer
from kagami import ViewerError

URL = "https://example.com/"
PAGE = b'<title>First</title><a href="next">go</a>' + b'<p>line</p>' * 70


@unittest.skipUnless(os.environ.get("DISPLAY"), "X ディスプレイが必要")
class TabTests(unittest.TestCase):
    def setUp(self):
        test_viewer.CanvasTests.setUp(self)
        self.root.geometry("640x400")
        self.canvas.focus_force()
        self.root.update()

    def key(self, key):
        self.root.focus_get().event_generate(f"<Control-{key}>")
        self.root.update()

    def click(self):
        for event in ("Motion", "Control-Button-1", "Control-ButtonRelease-1"):
            self.canvas.event_generate(f"<{event}>", x=4, y=5)
            self.root.update()

    def test_navigation(self):
        v = self.view
        with patch("viewer.fetch", side_effect=lambda url: (url, PAGE)) as fetch:
            v.navigate(URL)
            v.navigate(URL + "a")
            v.scroll_to(240)
            self.key("t")
            self.assertEqual(v.current, 1)
            self.assertIsNone(v.data)
            self.assertFalse(v.history)
            v.navigate(URL + "b")
            v.navigate(URL + "c")
            v.back()
            v.reload()
            v.scroll_to(120)
            fetch.reset_mock()
            with patch("viewer.layout") as layout:
                self.key("Tab")
                self.assertEqual(v.url, URL + "a")
                self.assertEqual(v.history[0][0], URL)
                self.assertFalse(v.future)
                self.assertEqual(self.canvas.canvasy(0), 240)
                self.assertEqual(v.tab_buttons[0]["text"], "● First")
                self.assertEqual(v.tab_buttons[1]["text"], "First")
                v.tab_buttons[1].invoke()
                self.assertEqual(v.url, URL + "b")
                self.assertFalse(v.history)
                self.assertEqual(v.future[0][0], URL + "c")
                self.assertEqual(self.canvas.canvasy(0), 120)
                self.key("w")
                self.assertEqual(self.canvas.canvasy(0), 240)
                layout.assert_not_called()
                fetch.assert_not_called()

    def test_hidden_resize(self):
        v = self.view
        with patch("viewer.fetch", return_value=(URL, b"<p>" + b"abcdef " * 200 + b"</p>")) as fetch:
            v.navigate(URL)
            self.root.update()
            old_rows = len(v.rows)
            self.canvas.yview_moveto(0.35)
            position = self.canvas.yview()[0]
            self.assertGreater(position, 0)
            self.key("t")
            self.root.geometry("320x400")
            self.root.update()
            self.key("Tab")
            self.assertGreater(len(v.rows), old_rows)
            self.assertLessEqual(max(r["x"] + len(r["text"]) * r["size"] for r in v.rows),
                                 self.canvas.winfo_width())
            self.assertAlmostEqual(self.canvas.yview()[0], position, delta=0.002)
            with patch("viewer.layout") as layout:
                self.key("Tab")
                self.key("Tab")
                layout.assert_not_called()
            fetch.assert_called_once_with(URL)

    def test_hidden_resize_failure(self):
        v = self.view
        with patch("viewer.fetch", return_value=(URL, PAGE)):
            v.navigate(URL)
        self.key("t")
        self.root.geometry("320x400")
        self.root.update()
        with patch("viewer.layout", side_effect=ViewerError("配置失敗")):
            v.switch_tab(0)
        self.assertIsNone(v.data)
        self.assertEqual(v.message["text"], "配置失敗")
        self.key("Tab")
        self.assertEqual(v.current, 1)
        self.assertFalse(v.message.winfo_ismapped())

    def test_failed_tab(self):
        v = self.view
        with patch("viewer.fetch", side_effect=ViewerError("取得失敗")):
            v.navigate(URL)
        self.key("t")
        self.key("Tab")
        self.assertEqual(v.address.get(), URL)
        self.assertTrue(v.message.winfo_ismapped())
        self.assertEqual(v.message["text"], "取得失敗")
        self.assertEqual(v.tab_buttons[0]["text"], "● エラー")
        with patch("viewer.fetch", return_value=(URL, PAGE)):
            v.navigate(URL)
        self.key("Tab")
        self.key("Tab")
        self.assertFalse(v.message.winfo_ismapped())
        self.assertEqual(v.tab_buttons[0]["text"], "● First")

    def test_link(self):
        v = self.view
        with patch("viewer.fetch", return_value=(URL, PAGE)) as fetch:
            v.navigate(URL)
            fetch.return_value = URL + "final", b"second"
            self.click()
            fetch.assert_called_with(URL + "next")
            self.assertEqual(v.current, 1)
            self.assertEqual(v.data, b"second")
            self.assertIn(URL + "final", v.tab_buttons[1]["text"])
            self.key("Tab")
            self.assertEqual(v.data, PAGE)
            self.assertFalse(v.history)
            fetch.side_effect = ViewerError("内部IP")
            self.click()
            self.assertIn("内部IP", v.message["text"])
            fetch.reset_mock()
            for href in ("http://example.com/", "https://127.0.0.1/"):
                v.links[0] = href
                v.link_tab(0)
                self.assertIn("開けません", v.message["text"])
            fetch.assert_not_called()
            self.assertEqual(len(v.tabs), 2)
            self.assertEqual(v.current, 0)

    def test_local(self):
        v = self.view
        self.path.write_bytes(PAGE)
        other = self.path.with_name("next")
        other.write_bytes(b"x" * 65537)
        v.load(self.path)
        fd = v.root_fd
        v.link_tab(0)
        self.assertEqual(len(v.tabs), 1)
        self.assertIn("64 KiB", v.message["text"])
        other.write_bytes(b"other")
        v.link_tab(0)
        self.assertNotEqual(fd, v.root_fd)
        v.switch_tab(0)
        v.close_tab()
        with self.assertRaises(OSError):
            os.fstat(fd)
        v.reload()
        self.assertEqual(v.data, b"other")
        self.key("w")
        self.assertIsNone(v.data)
        self.assertIsNone(v.root_fd)
        self.assertFalse(self.canvas.find_all())
        with patch("viewer.fetch", return_value=(URL, PAGE)):
            v.entry.insert(0, URL)
            v.entry.event_generate("<Return>")
            self.assertEqual(v.data, PAGE)
        v.close_tab()
        self.assertFalse(v.history or v.future)
        with patch("viewer.filedialog.askopenfilename", return_value=self.path):
            v.open_button.invoke()
        self.assertEqual(v.data, PAGE)

    def test_limit(self):
        v = self.view
        self.path.write_bytes(PAGE)
        v.load(self.path)
        for _ in range(7):
            self.key("t")
        self.key("Tab")
        self.assertEqual(v.current, 0)
        self.key("t")
        with patch("viewer.read_link") as read:
            v.link_tab(0)
            read.assert_not_called()
        self.assertIn("最大8件", v.message["text"])
        self.assertEqual(len(v.tabs), 8)
        self.assertEqual(v.data, PAGE)

    def test_transient(self):
        v = self.view
        self.path.write_bytes(PAGE)
        v.load(self.path)
        v.find_query.set("line")
        v.find(1)
        v.select_link(1)
        v.selection.move(self.canvas, 0)
        v.selection.move(self.canvas, 2)
        self.key("t")
        self.key("Tab")
        self.assertIsNone(v.selected_link)
        self.assertFalse(v.selection.selected())
        self.assertFalse(v.find_query.get())
        self.assertIsNone(v.matches)
        self.assertIsNone(v.copy_target)

    def test_permissions(self):
        v = self.view
        wasm = Path(__file__).with_name("fixtures") / "p2" / "index.html"
        for page, attr in ((test_javascript.PAGE, "page"), (wasm.read_bytes(), "wasm_page"),
                           (test_webmcp_viewer.PAGE, "webmcp_page")):
            with self.subTest(attr=attr), patch("viewer.fetch", return_value=(URL, page)):
                v.navigate(URL)
                for action in (v.new_tab, v.close_tab):
                    old = getattr(v, attr)
                    if attr == "webmcp_page":
                        old.allow_page_execution()
                        v.webmcp_permission.set(True)
                        v.webmcp_result.configure(text="secret")
                    else:
                        old.allow()
                        v.permission.set(True)
                        v.count.configure(text="9")
                    if attr == "wasm_page":
                        child = old.child = Mock()
                    self.assertTrue(old.allowed)
                    action()
                    self.assertFalse(old.allowed)
                    if attr == "wasm_page":
                        child.kill.assert_called_once()
                        child.wait.assert_called_once()
                    self.assertFalse(v.permission.get() or v.webmcp_permission.get())
                    self.assertEqual(str(v.count["text"]), "0")
                    self.assertFalse(v.webmcp_result["text"])
                    if v.current:
                        v.switch_tab(0)
                        self.assertFalse(getattr(v, attr).allowed)

    def test_drag_and_mixed_content(self):
        v = self.view
        with patch("fetch._receive", return_value=(URL, PAGE.hex())) as receive:
            v.navigate(URL)
            receive.reset_mock()
            for event, x in (("Control-Button-1", 1), ("Control-B1-Motion", 29),
                             ("Control-ButtonRelease-1", 29)):
                self.canvas.event_generate(f"<{event}>", x=x, y=5)
                self.root.update()
            self.assertEqual(v.selection.selected(), "go")
            receive.assert_not_called()
            receive.return_value = URL + "next", b'<img src="http://example.com/x">'.hex()
            self.click()
            receive.assert_called_once_with(URL + "next")
            self.assertIn("混在コンテンツ", v.message["text"])
            self.assertEqual(len(v.tabs), 1)
            self.assertEqual(v.data, PAGE)
