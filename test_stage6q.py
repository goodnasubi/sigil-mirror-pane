"""段6q。画面と通信を置き換え、隔離検査・配置・許可管理は実物を使う。"""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import javascript
import test_stage6i
import wasm
import webmcp
from kagami import ViewerError


class PageInfoTests(unittest.TestCase):
    setUp = test_stage6i.FindTests.setUp

    def test_local(self):
        v = self.view
        self.assertEqual(v.page_info(), "表示中の文書はありません")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "local.html"
            source = "<meta charset=shift_jis><title> 日本 &amp;\n 本 </title><p>本文</p>"
            path.write_bytes(source.encode("cp932"))
            v.zoom.get.return_value = 200
            v.load(path)
            with patch("viewer.tk.Toplevel"), patch("viewer.ttk") as widgets, \
                    patch("viewer.layout") as layout, patch("viewer.fetch") as fetch:
                v.show_page_info()
                info = widgets.Label.call_args.kwargs["text"]
                layout.assert_not_called()
                fetch.assert_not_called()
            for line in ("タイトル 日本 & 本", "ローカル local.html", "文字コード cp932",
                         f"本文（UTF-8換算） {len(source.encode())} バイト", "拡大率 200%",
                         "HTTPS取得上限 全体10秒・転送5回", "本文上限 64 KiB・配置上限 2秒",
                         "文書取得時のサブリソース取得なし・Cookieなし"):
                self.assertIn(line, info.splitlines())
            path.write_bytes(b"<title>  </title>")
            v.reload()
            self.assertIn("（タイトルなし）", v.page_info())
            other = path.with_name("other.html")
            other.write_bytes(b"<svg><title>SVG</title></svg>")
            v.open_link([], "other.html")
            self.assertIn("ローカル other.html", v.page_info())
            self.assertIn("（タイトルなし）", v.page_info())

    def test_https(self):
        v = self.view
        v.canvas.yview.return_value = (0, .5)
        url = "https://example.org/final"
        source = "<title>転送先</title><p>本文</p>"
        long_url = url + "x" * 100
        replies = [(url, source.encode("euc_jp").hex(), "euc-jp"),
                   (long_url, ("<title>" + "長" * 100 + "</title>").encode().hex()),
                   ViewerError("取得失敗")]
        with patch("fetch._receive", side_effect=replies) as receive:
            v.navigate("https://example.org/start")
            first = v.page_info()
            for line in ("タイトル 転送先", "最終URL " + url, "文字コード euc_jp",
                         f"本文（UTF-8換算） {len(source.encode())} バイト", "拡大率 100%"):
                self.assertIn(line, first.splitlines())
            v.navigate(long_url)
            second = v.page_info()
            self.assertEqual(second.splitlines()[:2], ["タイトル " + "長" * 79 + "…",
                                                       "最終URL " + long_url[:79] + "…"])
            v.back()
            self.assertEqual(v.page_info(), first)
            v.forward()
            self.assertEqual(v.page_info(), second)
            v.reload()
            self.assertEqual(v.page_info(), "表示中の文書はありません")
            self.assertEqual(receive.call_count, 3)

    def test_permissions(self):
        v = self.view
        url = "https://example.org/"
        with patch("viewer.fetch", return_value=(url, b"<p>test</p>")):
            v.navigate(url)
        v.page = javascript.Page(v.data)
        v.webmcp_page = webmcp.Page(url, v.data)
        initial = v.page_info()
        self.assertIn("JS 無効・Wasm 無効", initial)
        self.assertIn("WebMCP ページ実行 無効", initial)
        v.page.allow()
        self.assertIn("JS 許可中・Wasm 無効", v.page_info())
        v.page.reload()
        v.webmcp_page.allow_page_execution()
        self.assertIn("WebMCP ページ実行 許可中", v.page_info())
        v.webmcp_page.reload()
        v.page = None
        v.wasm_page = wasm.Page(url, document=v.data)
        v.wasm_page.allow()
        self.assertIn("JS 許可中・Wasm 許可中", v.page_info())
        v.wasm_page.reload()
        self.assertEqual(v.page_info(), initial)
