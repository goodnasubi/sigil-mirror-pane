import tempfile
import unittest
from pathlib import Path
from unittest.mock import call, patch

import test_stage6i


PAGE = (b'<p>top</p><h1>Title</h1><h6>Title</h6>'
        b'<p><a href="#a">one</a></p>'
        b'<p><a href="https://example.org/">two<img alt="2"></a></p>'
        b'<p><a href="#a">one</a></p>' + b'<p>x</p>' * 30)
EMPTY = b'<p>text</p><template><h2>hidden</h2></template><a href="#a"></a>'


class ListTests(unittest.TestCase):
    setUp = test_stage6i.FindTests.setUp

    def check_lists(self, data):
        v = self.view
        for kind, labels, y in [
            ("見出し", ["h1 Title", "h6 Title"], 50),
            ("リンク", ["one → #a", "two2 → https://example.org/", "one → #a"], 100),
        ]:
            with patch("viewer.tk.Toplevel"), patch("viewer.tk.Listbox") as box, \
                    patch("viewer.ttk") as widgets:
                v.canvas.yview_moveto.reset_mock()
                v.show_list(kind)
                v.canvas.yview_moveto.assert_not_called()
                if data == EMPTY:
                    box.assert_not_called()
                    self.assertEqual(widgets.Label.call_args.kwargs["text"], kind + "はありません")
                else:
                    items = box.return_value
                    self.assertEqual(items.insert.call_args_list,
                                     [call("end", label) for label in labels])
                    items.curselection.return_value = (1,)
                    v.find_query.set("top")
                    widgets.Button.call_args_list[0].kwargs["command"]()
                    v.canvas.yview_moveto.assert_called_once_with(y / v.height)
                    self.assertEqual(v.find_query.get(), "")
                self.assertFalse(v.history)
                self.assertEqual(v.data, data)

    def test_local(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "page.html"
            for data in (PAGE, EMPTY):
                path.write_bytes(data)
                self.view.load(path)
                with patch("builtins.open") as read, patch("viewer.read_link") as link:
                    self.check_lists(data)
                    read.assert_not_called()
                    link.assert_not_called()

    def test_https(self):
        url = "https://example.org/page"
        for data in (PAGE, EMPTY):
            with patch("viewer.fetch", return_value=(url, data)) as fetch:
                self.view.navigate(url, reload=True)
                self.check_lists(data)
                fetch.assert_called_once_with(url)
