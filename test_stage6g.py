"""段6g。取得子の応答処理と隔離下の検査・配置を通す。"""

import gzip
import http.client
import unittest
from unittest.mock import patch

import fetch
from kagami import MAX_BYTES, ViewerError, layout
from test_fetch import FakeSocket, URL


def receive(body, charset=None):
    header = b"HTTP/1.1 200 OK\r\nContent-Encoding: gzip\r\nContent-Type: text/html"
    if charset is not None:
        header += f'; Charset="{charset}"'.encode()
    response = http.client.HTTPResponse(FakeSocket(header + b"\r\n\r\n" + gzip.compress(body)))
    response.begin()
    with patch("fetch.http.client.HTTPSConnection") as connection:
        connection.return_value.getresponse.return_value = response
        reply = fetch.worker(URL, MAX_BYTES)
    with patch("fetch._receive", return_value=reply):
        return fetch.fetch(URL)[1]


class CharsetTests(unittest.TestCase):
    def test_local_and_https(self):
        for label, codec in [("Shift_JIS", "cp932"), ("CP932", "cp932"),
                             ("EUC-JP", "euc_jp"), ("ISO-2022-JP", "iso2022_jp"),
                             ("UTF-8", "utf8")]:
            title = "日本語①" if codec == "cp932" else "日本語"
            for meta in [f"<META CHARSET='{label}'>",
                         f'<meta content="text/html; charset={label}" http-equiv="Content-Type">']:
                with self.subTest(label=label, meta=meta):
                    page = f"<!--<meta charset=x>-->{meta}<p>{title}</p>"
                    data = page.encode(codec)
                    self.assertEqual(layout(data, 320)[0]["text"], title)
                    checked = receive(data)
                    self.assertEqual(checked, page.encode())
                    self.assertEqual(layout(checked, 320)[0]["text"], title)

    def test_priority(self):
        page = "<meta charset=unknown><p>日本</p>"
        for charset in ["UTF-8", "EUC-JP"]:
            checked = receive(page.encode(charset), charset)
            self.assertEqual(layout(checked, 320)[0]["text"], "日本")
        with self.assertRaisesRegex(ViewerError, "charset"):
            receive(b"<meta charset=utf-8>", "unknown")
        self.assertEqual(layout(b"<meta charset=utf8><meta charset=x><p>A</p>", 320)[0]["text"], "A")

    def test_undeclared_and_invalid(self):
        page = "<p>日本語</p>"
        self.assertEqual(receive(page.encode()), page.encode())
        for codec in ["shift_jis", "euc_jp", "iso2022_jp"]:
            with self.assertRaises(ViewerError):
                layout(page.encode(codec), 320)
        for charset, suffix in [("unknown", b""), ("utf8", b"\xff"), ("sjis", b"\x82"),
                                ("euc-jp", b"\xa4"), ("iso-2022-jp", b"\x1b$B$")]:
            with self.subTest(charset=charset), self.assertRaises(ViewerError):
                layout(f"<meta charset={charset}><p>partial</p>".encode() + suffix, 320)
        with self.assertRaisesRegex(ViewerError, "バイト列"):
            receive(page.encode("shift_jis"), "utf-8")

    def test_limits_and_mixed_content(self):
        data = b"<meta charset=sjis>" + "ｱ".encode("cp932") * 21000
        exact = data.ljust(MAX_BYTES - 42000)
        self.assertEqual(len(receive(exact)), MAX_BYTES)
        for read in [receive, lambda b: layout(b, 320)]:
            with self.assertRaisesRegex(ViewerError, "変換後"):
                read(exact + b"x")
        with self.assertRaisesRegex(ViewerError, "混在"):
            receive('<p>日本</p><img src="http://example.invalid/">'.encode("euc_jp"), "EUC-JP")

    def test_legacy_read_only(self):
        data = b"<meta charset=sjis><p>ASCII</p>"
        for page in [data, receive(data)]:
            controls = []
            layout(page, 320, controls=controls)
            self.assertEqual(controls, ["legacy"])
