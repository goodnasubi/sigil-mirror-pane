import os
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import mock_open, patch

import kagami
from viewer import Viewer


class ReadTests(unittest.TestCase):
    def test_read_limit(self):
        stream = mock_open(read_data=b"x" * 65537)
        with patch("builtins.open", stream), patch.object(Viewer, "reflow"):
            Viewer.load(Viewer.__new__(Viewer), "page.html")
        stream().read.assert_called_once_with(65537)


@unittest.skipUnless(os.environ.get("DISPLAY"), "X ディスプレイが必要")
class CanvasTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.addCleanup(self.root.destroy)
        self.view = Viewer(self.root)
        self.root.geometry("400x160")
        self.root.update()
        self.canvas = self.view.canvas
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "page.html"

    def test_missing_font(self):
        with patch("viewer.font.Font") as face:
            face.return_value.actual.return_value = "fixed"
            view = Viewer(self.root)
        self.assertTrue(view.open_button.instate(["disabled"]))
        self.assertIn(kagami.HOST[2], view.message["text"])

    def require_font(self):
        if self.view.open_button.instate(["disabled"]):
            self.skipTest(self.view.message["text"])

    def test_open_resize_zoom(self):
        self.require_font()
        self.path.write_text("""
            <style>h1{color:#AA1122}p{color:#234567}</style>
            <h1>鏡</h1><p>春夏秋冬春夏秋冬春夏秋冬春夏秋冬</p>
            <img src="https://example.invalid/a.png">
            <script>document.body.innerHTML='changed'</script>""", encoding="utf8")
        with patch("viewer.filedialog.askopenfilename", return_value=self.path):
            self.view.open_button.invoke()
        c = self.canvas
        _, heading, first, second, *rest = c.find_all()
        self.assertEqual(c.itemcget(heading, "fill"), "#aa1122")
        self.assertEqual(c.itemcget(first, "fill"), "#234567")
        self.assertEqual(c.itemcget(first, "anchor"), "nw")
        self.assertEqual(c.coords(second), [16, 30])
        self.assertEqual(c.coords(rest[-1]), [240, 30])
        self.root.geometry("230x160")
        self.root.update()
        self.assertEqual(c.coords(c.find_all()[-1])[1], 50)
        self.view.zoom.set(200)
        self.view.reflow()
        _, heading, first, second, *rest = c.find_all()
        self.assertEqual(c.coords(second), [32, 60])
        self.assertTrue(c.itemcget(heading, "font").endswith("-48"))
        self.assertEqual("".join(c.itemcget(i, "text") for i in c.find_all()[1:]),
                         "鏡" + "春夏秋冬" * 4)
        c.yview_moveto(1)
        self.assertGreater(c.canvasy(0), 0)

    def test_errors_clear_document(self):
        self.require_font()
        self.path.write_bytes(b"<p>old</p>")
        self.view.load(self.path)
        self.assertTrue(self.canvas.find_all())
        self.path.write_bytes(b"x" * 65537)
        self.view.load(self.path)
        self.root.update()
        self.assertFalse(self.canvas.find_all())
        self.assertTrue(self.view.message.winfo_ismapped())
        self.assertIn("64 KiB", self.view.message["text"])
        self.path.write_bytes(b"<p>new</p>")
        with patch("viewer.layout", side_effect=kagami.ViewerError(kagami.DISABLED)) as run:
            self.view.load(self.path)
            self.view.reflow()
            run.assert_called_once()
        self.assertEqual(self.view.message["text"], kagami.DISABLED)
        self.assertTrue(self.view.open_button.instate(["disabled"]))

    def test_follow_links(self):
        self.require_font()
        sub = self.path.parent / "sub"
        sub.mkdir()
        self.path.write_text('<p>前<a href="sub/next.html">次</a></p>', encoding="utf8")
        (sub / "next.html").write_text(
            '<h1><a href="../../outside">外</a><a href="../page.html">戻</a></h1>',
            encoding="utf8")
        self.view.load(self.path)
        self.view.zoom.set(200)
        self.view.reflow()

        def click(x):
            self.root.update()
            self.canvas.event_generate("<Motion>", x=x, y=10)
            self.canvas.event_generate("<Button-1>", x=x, y=10)
            self.canvas.event_generate("<ButtonRelease-1>", x=x, y=10)
            self.root.update()
            return self.view.rows[0]["text"]

        self.assertEqual(click(10), "前次")
        self.assertEqual(click(40), "外戻")
        self.assertEqual(click(10), "外戻")
        self.assertIn("フォルダ外", self.view.message["text"])
        self.assertEqual(click(60), "前次")
        self.assertFalse(self.view.message.winfo_ismapped())
