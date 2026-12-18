import gc
import os
import ssl
import subprocess
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import Mock, mock_open, patch

import fetch
import kagami
from viewer import Viewer


def collect_tk(case):
    """Tk の変数と解釈系は作ったスレッドで破棄しないと Tcl が異常終了する。
    後の試験の別スレッドで循環参照の回収が走らないよう、主スレッドで回収しておく。"""
    for name in ("view", "canvas", "root"):
        case.__dict__.pop(name, None)
    gc.collect()


class DrawTests(unittest.TestCase):
    def test_stage6a_canvas(self):
        page = Path(__file__).with_name("fixtures") / "stage6a.html"
        view = Mock(width=64, rows=kagami.layout(page.read_bytes(), 64))
        Viewer.draw(view, 240)
        calls = view.canvas.create_text.call_args_list
        self.assertEqual("".join(c.kwargs["text"] for c in calls),
                         "先春夏秋冬次後・甲・乙1. 一・内2. 二引用  xy末")
        self.assertEqual([c.args for c in calls[3:7]],
                         [(48, 0), (0, 20), (16, 20), (0, 40)])
        self.assertEqual([c.kwargs["fill"] for c in calls[3:7]],
                         ["#cc0000", "#cc0000", "#008800", "#112233"])

    def test_stage6d_canvas(self):
        # th は太字、区切りは表の文字色で列の境に描く。
        page = Path(__file__).with_name("fixtures") / "stage6d.html"
        view = Mock(width=320, rows=kagami.layout(page.read_bytes(), 320))
        Viewer.draw(view, 140)
        calls = view.canvas.create_text.call_args_list
        fonts = {c.kwargs["text"]: c.kwargs["font"] for c in calls}
        self.assertEqual(fonts["名"], (kagami.HOST[2], -16, "bold"))
        self.assertEqual(fonts["計"], (kagami.HOST[2], -16, "bold"))
        self.assertEqual(fonts["り"], (kagami.HOST[2], -16))
        separators = [c for c in calls if c.kwargs["text"] == "│"]
        self.assertEqual([c.args for c in separators], [(48, 40), (48, 60), (48, 80), (48, 100)])
        self.assertEqual({c.kwargs["fill"] for c in separators}, {"#112233"})


class ReadTests(unittest.TestCase):
    def test_read_limit(self):
        stream = mock_open(read_data=b"x" * 65537)
        with patch("builtins.open", stream), patch.object(Viewer, "reflow"):
            Viewer.load(Mock(), "page.html")
        stream().read.assert_called_once_with(65537)


@unittest.skipUnless(os.environ.get("DISPLAY"), "X ディスプレイが必要")
class CanvasTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.addCleanup(collect_tk, self)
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

    def test_table_height_and_bold(self):
        self.require_font()
        self.path.write_text("<table><tr><th>見出し<td>" + "長" * 60 + "<td>x</table>",
                             encoding="utf8")
        self.view.load(self.path)
        self.root.update()
        rows = self.view.rows
        bottom = max(r["y"] + r["size"] * 5 // 4 for r in rows)
        self.assertGreater(bottom, 20)
        region = self.canvas.cget("scrollregion").split()
        self.assertEqual(int(float(region[3])), bottom)
        heading = next(i for i in self.canvas.find_all()
                       if self.canvas.type(i) == "text" and self.canvas.itemcget(i, "text") == "見")
        self.assertIn("bold", self.canvas.itemcget(heading, "font"))
        self.assertIn("見出し", self.screen_text())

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

    def click_first_link(self):
        self.root.update()
        item = next(iter(self.view.canvas_links))
        x, y = self.canvas.coords(item)
        for event in ("<Motion>", "<Button-1>", "<ButtonRelease-1>"):
            self.canvas.event_generate(event, x=int(x) + 3, y=int(y) + 5)
        self.root.update()

    def screen_text(self):
        return "".join(self.canvas.itemcget(i, "text") for i in self.canvas.find_all()
                       if self.canvas.type(i) == "text")

    def test_https_history_and_origin(self):
        self.require_font()
        start = "https://a.invalid/start"
        final = "https://a.invalid/docs/index"
        other = "https://b.invalid/page"
        pages = {
            start: ("/docs/index", None),
            final: (None, '<h1>元の見出し</h1><p><a href="next">次</a></p>'.encode()),
            "https://a.invalid/docs/next": (
                None, b'<h1>Next</h1><p><a href="https://b.invalid/page">B</a></p>'),
            other: (None, b'<h1>B</h1><script>document.body.innerHTML = '
                    b'history.state + localStorage.value + document.cookie</script>'),
        }
        calls = []

        def send(parts, limit):
            calls.append(parts.geturl())
            location, body = pages[parts.geturl()]
            if location:
                return location, None
            with patch("fetch.http.client.HTTPSConnection") as connection:
                conn = connection.return_value
                response = conn.getresponse.return_value.__enter__.return_value
                response.status = 200
                response.length = None
                response.getheader.return_value = "identity"
                response.headers["Set-Cookie"] = "private=value"
                response.read.return_value = body
                result = fetch.request(parts, limit)
                # 別オリジンにも Cookie、Referer、履歴を送らない。
                conn.request.assert_called_once_with("GET", parts.path)
                return result

        view = self.view
        def receive(url):
            return fetch.worker(url, kagami.MAX_BYTES, send)

        with patch("fetch._receive", side_effect=receive):
            view.address.set(start)
            view.go.invoke()
            self.assertEqual(view.address.get(), final)
            self.click_first_link()
            self.assertEqual(self.screen_text(), "NextB")
            with patch("kagami.subprocess.run", wraps=subprocess.run) as run:
                self.click_first_link()
            self.assertEqual(self.screen_text(), "B")
            self.assertFalse(view.links)
            # 混在検査と配置の各子に渡すのは B の本文だけ。
            self.assertEqual(run.call_count, 2)
            for call in run.call_args_list:
                self.assertEqual(call.kwargs["input"], pages[other][1])
                self.assertEqual(call.kwargs["env"], {})
            view.back_button.invoke()
            self.assertEqual(self.screen_text(), "NextB")
            view.back_button.invoke()
            self.assertEqual(self.screen_text(), "元の見出し次")
            self.assertEqual(view.address.get(), final)
            self.assertTrue(view.back_button.instate(["disabled"]))
            self.assertEqual(calls, list(pages))

    def test_https_failure_screen(self):
        self.require_font()
        view = self.view
        page = b'<h1>Old</h1><p><a href="/bad">go</a></p>'
        for outcome, reason in [
                (ssl.SSLCertVerificationError(), "証明書"),
                ((None, b'<p>secret</p><img src="http://a.invalid/">'), "混在"),
                (("http://a.invalid/", None), "降格")]:
            def receive(url):
                send = Mock(side_effect=[(None, page) if url.endswith("/ok") else outcome])
                reply = fetch.worker(url, kagami.MAX_BYTES, send)
                if isinstance(reply, str):
                    raise kagami.ViewerError(reply)
                return reply

            with self.subTest(reason=reason), patch("fetch._receive", side_effect=receive):
                view.address.set("https://a.invalid/ok")
                view.go.invoke()
                self.assertEqual(self.screen_text(), "Oldgo")
                self.click_first_link()
                view.reflow()
                self.assertFalse(self.canvas.find_all())
                self.assertIsNone(view.data)
                self.assertFalse(view.links)
                self.assertTrue(view.message.winfo_ismapped())
                self.assertIn(reason, view.message["text"])
                view.back_button.invoke()
                self.assertEqual(self.screen_text(), "Oldgo")

    def test_switch_local_and_https(self):
        self.require_font()
        view = self.view
        self.path.write_bytes(b"<p>local</p>")
        view.load(self.path)
        url = "https://a.invalid/"
        with patch("fetch._receive", return_value=(url, b"<p>web</p>".hex())):
            view.navigate(url)
            self.assertIsNone(view.root_fd)
            view.navigate(url)
            self.assertTrue(view.history)
        view.load(self.path)
        self.assertFalse(view.history)
        self.assertIsNone(view.url)
        self.assertEqual(self.screen_text(), "local")
        with patch("viewer.fetch", side_effect=kagami.ViewerError(kagami.DISABLED)):
            view.navigate(url)
        self.assertFalse(self.canvas.find_all())
        for widget in (view.entry, view.go, view.back_button, view.open_button):
            self.assertTrue(widget.instate(["disabled"]))

    def test_counter_screen(self):
        from test_javascript import PAGE
        self.require_font()
        self.root.geometry("620x300")
        self.path.write_bytes(PAGE)
        v = self.view
        v.load(self.path)
        self.root.update()
        self.assertTrue(v.toggle.winfo_ismapped())
        v.add.invoke()
        self.assertEqual(str(v.count["text"]), "0")
        v.toggle.invoke()
        v.add.invoke()
        self.assertEqual(str(v.count["text"]), "1")
        v.toggle.invoke()
        self.path.write_bytes(b"<p>updated</p>" + PAGE)
        v.reload_button.invoke()
        self.assertEqual(self.screen_text(), "updated")
        self.assertFalse(v.permission.get())
        v.add.invoke()
        self.assertEqual(str(v.count["text"]), "0")
        v.toggle.invoke()
        v.reload_button.invoke()
        v.add.invoke()
        self.assertFalse(v.permission.get())
        self.assertEqual(str(v.count["text"]), "0")

    def test_timeout_then_open(self):
        from test_javascript import DOM
        self.require_font()
        v = self.view
        self.path.write_bytes(DOM + b"<script>while(true){}</script>")
        v.load(self.path)
        v.toggle.invoke()
        v.add.invoke()
        self.root.update()
        self.assertIn("2秒", v.message["text"])
        self.assertTrue(v.message.winfo_ismapped())
        self.assertFalse(v.permission.get())
        self.path.write_bytes(b"<p>next</p>")
        with patch("viewer.filedialog.askopenfilename", return_value=self.path):
            v.open_button.invoke()
        self.root.update()
        self.assertEqual(self.screen_text(), "next")
        self.assertFalse(v.panel.winfo_ismapped())

    def test_counter_origins(self):
        from test_javascript import PAGE
        self.require_font()
        v = self.view
        first = PAGE + b'<p id="private">A</p><script>var marker=42;</script>'
        second = PAGE + b"""<script>
            if (typeof marker !== 'undefined' || document.getElementById('private') ||
                document.cookie !== undefined || typeof localStorage !== 'undefined' ||
                typeof sessionStorage !== 'undefined' || typeof indexedDB !== 'undefined' ||
                count.textContent !== '0') throw Error();
            </script>"""
        for url, data in (("https://a.example/", first), ("https://b.example/", second)):
            with patch("viewer.fetch", return_value=(url, data)):
                v.address.set(url)
                v.go.invoke()
            self.assertFalse(v.permission.get())
            v.add.invoke()
            self.assertEqual(str(v.count["text"]), "0")
            v.toggle.invoke()
            v.add.invoke()
            self.assertEqual(str(v.count["text"]), "1")
        v.back_button.invoke()
        self.assertFalse(v.permission.get())
        self.assertEqual(str(v.count["text"]), "0")
