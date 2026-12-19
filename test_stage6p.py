"""段6p。画面と HTTPS 応答を置き換え、履歴移動時も実際に配置する。"""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import test_stage6i
from kagami import ViewerError


class HistoryTests(unittest.TestCase):
    setUp = test_stage6i.FindTests.setUp

    def select(self, index):
        with patch("viewer.tk.Toplevel"), patch("viewer.tk.Listbox") as box, \
                patch("viewer.ttk") as widgets:
            self.view.show_list("履歴")
            box.return_value.curselection.return_value = (index,)
            widgets.Button.call_args_list[0].kwargs["command"]()

    def test_empty(self):
        v = self.view
        v.rows = []
        v.update_history_buttons()
        v.forward_button.state.assert_called_with(["disabled"])
        v.back_button.state.assert_called_with(["disabled"])
        v.forward()
        v.back()
        v.reset_page.assert_not_called()
        with patch("viewer.tk.Toplevel"), patch("viewer.ttk") as widgets:
            v.show_list("履歴")
            self.assertEqual(widgets.Label.call_args.kwargs["text"], "履歴はありません")

    def test_local(self):
        v = self.view
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "local.html"
            path.write_bytes(test_stage6i.PAGE)
            v.load(path)
            v.canvas.yview.return_value = (.1, .2)
            v.jump("#a", remember=True)
            v.canvas.yview.return_value = (.5, .6)
            v.jump("#", remember=True)
            with patch("viewer.read_link") as read, patch("viewer.fetch") as fetch:
                self.select(0)
                v.canvas.yview_moveto.assert_called_with(.1)
                v.forward()
                v.canvas.yview_moveto.assert_called_with(.5)
                self.assertEqual(v.list_entries("履歴")[1], ("2 （現在）ローカル local.html#a", 1))
                v.jump("#missing", remember=True)
                v.forward()
                self.assertEqual(v.fragment, "#")
                v.back()
                v.jump("#a", remember=True)
                v.forward_button.state.assert_called_with(["disabled"])
                v.forward()
                self.assertEqual(v.fragment, "#a")
                read.assert_not_called()
                fetch.assert_not_called()
            v.back()
            v.load(path)
            self.assertEqual(len(v.timeline()), 1)

    def test_https(self):
        v = self.view
        urls = ["https://example.org/" + letter for letter in "abcd"]
        v.canvas.yview.return_value = (.2, .4)
        with patch("fetch._receive", side_effect=lambda url: (url, url.encode().hex())) as receive:
            for url in urls[:3]:
                v.navigate(url)
            self.select(0)
            v.forward_button.state.assert_called_with(["!disabled"])
            self.assertEqual(v.data, urls[0].encode())
            self.select(2)
            v.address.set.assert_called_with(urls[2])
            v.back()
            v.forward()
            self.assertEqual(v.url, urls[2])
            self.assertEqual(receive.call_count, 3)
            v.back()
            v.navigate(urls[3])
            v.forward()
            self.assertEqual([item[0] for item in v.timeline()], [urls[0], urls[1], urls[3]])
            v.forward_button.state.assert_called_with(["disabled"])
            receive.side_effect = ViewerError("取得失敗")
            v.navigate(urls[2])
            self.assertIsNone(v.data)
            self.select(2)
            self.assertEqual(v.url, urls[3])
            self.assertEqual(receive.call_count, 5)

    def test_limit(self):
        v = self.view
        v.canvas.yview.return_value = (0, .5)
        with patch("viewer.fetch", side_effect=lambda url: (url, b"<p>ok</p>")):
            for i in range(35):
                v.navigate(f"https://example.org/{i}")
        self.assertEqual(len(v.timeline()), 32)
        self.select(0)
        v.back()
        self.assertEqual(v.url, "https://example.org/3")
        self.assertEqual(len(v.timeline()), 32)
        self.select(31)
        self.assertEqual(v.url, "https://example.org/34")
