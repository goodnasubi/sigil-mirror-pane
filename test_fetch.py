from pathlib import Path
import gzip
import http.client
import io
import random
from contextlib import nullcontext
from email.message import Message
import socket
import ssl
import subprocess
import tempfile
import threading
import unittest
import zlib
from unittest.mock import Mock, patch

import fetch
from kagami import DISABLED, MAX_BYTES, ViewerError

URL = "https://example.invalid/dir/page"
PAGE = b"<h1>private</h1>"


class FetchTests(unittest.TestCase):
    def test_urls(self):
        for url in ("http://example.invalid", "file:///tmp/a", "https:///a",
                    "https://user:pass@host/", "https://host:65536", "https://host:0",
                    "https://host\\path", URL + "\n"):
            with self.subTest(url=url), self.assertRaises(ViewerError):
                fetch.fetch(url)

    def test_internal_addresses_before_connect(self):
        public = (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", 443))
        for ip in ("10.1.2.3", "172.16.0.1", "192.168.0.1", "127.0.0.2",
                   "169.254.1.2", "0.0.0.0", "::1", "fd00::1", "fe80::1",
                   "64:ff9b::7f00:1", "64:ff9b::a9fe:a9fe", "fec0::1", "::127.0.0.1",
                   "::ffff:127.0.0.1", "::ffff:192.168.1.1"):
            answers = socket.getaddrinfo(ip, 443, type=socket.SOCK_STREAM,
                                         flags=socket.AI_NUMERICHOST)
            for redirected in (False, True):
                def send(parts, limit):
                    if redirected and parts.hostname == "example.invalid":
                        return "//next.invalid/path", None
                    return fetch.request(parts, limit)

                with (
                    self.subTest(ip=ip, redirected=redirected),
                    patch("fetch.socket.getaddrinfo", return_value=[public, *answers]) as resolve,
                    patch("fetch.socket.socket") as sock,
                    self.assertRaisesRegex(fetch.Rejected, "内部IP"),
                ):
                    fetch.download(URL, MAX_BYTES, send)
                host = "next.invalid" if redirected else "example.invalid"
                resolve.assert_called_once_with(host, 443, type=socket.SOCK_STREAM)
                sock.assert_not_called()

    def test_connect_uses_checked_address(self):
        target = ("2606:4700:4700::1111", 8443, 0, 0)
        answers = [(socket.AF_INET6, socket.SOCK_STREAM, 6, "", target)]
        with patch("fetch.socket.getaddrinfo", return_value=answers) as resolve, \
                patch("fetch.socket.socket") as sock:
            fetch.public_connect(("example.invalid", 8443), 10, None)
            resolve.assert_called_once()
            sock.return_value.connect.assert_called_once_with(target)

    def test_redirects(self):
        calls = []

        def send(parts, limit):
            calls.append(parts.geturl())
            return ("../next", None) if len(calls) <= 5 else (None, PAGE)

        final = "https://example.invalid/next"
        self.assertEqual(fetch.download(URL, MAX_BYTES, send), (final, PAGE))
        self.assertEqual(calls, [URL] + [final] * 5)
        with self.assertRaisesRegex(fetch.Rejected, "5回"):
            fetch.download(URL, MAX_BYTES, lambda *_: ("/loop", None))

    def test_rejected_responses(self):
        for outcome, reason in [(("hTtP://other", PAGE), "降格"),
                                ((None, b"x" * 65537), "64 KiB"),
                                (ssl.SSLCertVerificationError(), "証明書")]:
            send = Mock()
            if isinstance(outcome, Exception):
                send.side_effect = outcome
            else:
                send.return_value = outcome
            reason_only = fetch.worker(URL, MAX_BYTES, send)
            self.assertIsInstance(reason_only, str)
            self.assertIn(reason, reason_only)
            self.assertNotIn("private", reason_only)
            send.assert_called_once()

    def test_redirect_headers(self):
        with patch("fetch.http.client.HTTPSConnection") as connection:
            first, second = Mock(), Mock()
            connection.side_effect = [first, second]
            redirect = Mock(status=302)
            redirect.headers = Message()
            redirect.headers["Location"] = "https://other.invalid/next"
            redirect.headers["Set-Cookie"] = "id=value"
            redirect.getheader.return_value = "id=value"
            first.getresponse.return_value = nullcontext(redirect)
            response = Mock(status=200, length=None)
            response.getheader.return_value = "identity"
            response.read.return_value = PAGE
            second.getresponse.return_value = nullcontext(response)
            self.assertEqual(fetch.download(URL, MAX_BYTES), ("https://other.invalid/next", PAGE))
            second.request.assert_called_once_with("GET", "/next")
            redirect.read.assert_not_called()
            first.close.assert_called_once()
            second.close.assert_called_once()

        send = Mock(return_value=("//user@other.invalid", None))
        with self.assertRaisesRegex(fetch.Rejected, "URL"):
            fetch.download(URL, MAX_BYTES, send)
        send.assert_called_once()

    def test_no_state_and_size_boundary(self):
        with patch("fetch.http.client.HTTPSConnection") as connection:
            response = connection.return_value.getresponse.return_value.__enter__.return_value
            response.status = 200
            response.getheader.return_value = "identity"
            response.headers["Set-Cookie"] = "name=value"
            response.length = None
            response.read.return_value = b"x" * 65536
            for _ in range(2):
                self.assertEqual(len(fetch.download(URL + "?q#f", MAX_BYTES)[1]), 65536)
            self.assertEqual(connection.call_count, 2)
            for call in connection.return_value.request.call_args_list:
                self.assertEqual(call.args, ("GET", "/dir/page?q"))
                self.assertFalse(call.kwargs)
            response.read.assert_called_with(65537)

    def test_total_deadline_and_disabled(self):
        for error, reason in [(subprocess.TimeoutExpired("fetch", 10), "10秒"),
                              (OSError(), DISABLED)]:
            with patch("fetch.subprocess.run", side_effect=error) as run:
                with self.assertRaisesRegex(ViewerError, reason):
                    fetch.fetch(URL)
                run.assert_called_once()
                self.assertEqual(run.call_args.kwargs["timeout"], 10)
                self.assertEqual(run.call_args.kwargs["env"], {})

    def inspect(self, body):
        # 通信の応答だけを固定し、文書検査は実際の隔離プロセスに渡す。
        with patch("fetch._receive", return_value=(URL, body.hex())):
            return fetch.fetch(URL)

    def test_mixed_c0(self):
        self.assert_mixed(
            b'<img src="\x00\x01 http://host/">',
            b'<link href="\x02http://host/x">',
            b'<base href="\x01http://host/"><img src="/x">',
            b'<img srcset="\x01http://host/x 1x">',
            b'<img srcset="one 1x,\x1bhttp://host/x 2x">',
            b'<link imagesrcset="one 1x,\t\x03http://host/x 2x">',
            b'<style>p{background:url("\x01http://host/x")}</style>',
            b'<style>@import "\x01http://host/x";</style>',
            b"""<p style="background:url('\x01http://host/x')">""",
        )

    def test_mixed_css_and_svg(self):
        self.assert_mixed(
            b'<style>p{background:image-set("http://host/x" 1x)}</style>',
            b"""<p style="background:image-set(url(x) 1x, '\x01http://host/x' 2x)">""",
            b'<svg><script href="http://host/x.js"/></svg>',
            b'<svg><mpath href="http://host/x"/></svg>',
            b'<svg><rect fill="url(http://host/x)"/></svg>',
        )
        safe = (PAGE + b'<area href="http://host"><svg><rect fill="url(#paint)"/></svg>'
                b'<style>p{background:image-set("https://host/x" 1x, "x" 2x)}</style>')
        self.assertEqual(self.inspect(safe), (URL, safe))

    def test_mixed(self):
        self.assert_mixed(
            b'<img src="hTTp&#58;//host/">', b'<script src="http://host">',
            b'<link href="http://host">', b'<video poster="http://host">',
            b'<img srcset="one 1x, http://host 2x">',
            b'<style>@import "http://host";</style>',
            b'<p style="background:url(http://host)">')
        safe = PAGE + b'<a href="http://host">link</a><img src="https://host">'
        self.assertEqual(self.inspect(safe), (URL, safe))

    def assert_mixed(self, *resources):
        for resource in resources:
            with self.subTest(resource=resource):
                with self.assertRaisesRegex(ViewerError, "混在") as err:
                    self.inspect(PAGE + resource)
                self.assertNotIn("private", str(err.exception))

    def test_real_untrusted_certificate(self):
        # TCP/DNS は使わず、socketpair の両端で本物の TLS ハンドシェイクを行う。
        server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        with tempfile.TemporaryDirectory() as folder:
            key, cert = Path(folder, "key"), Path(folder, "cert")
            subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                            "-subj", "/CN=example.invalid", "-keyout", key, "-out", cert],
                           check=True, capture_output=True, timeout=5)
            server.load_cert_chain(cert, key)

        client, peer = socket.socketpair()
        client.settimeout(3)
        peer.settimeout(3)

        def serve():
            try:
                server.wrap_socket(peer, server_side=True).close()
            except ssl.SSLError:
                pass

        def connect(conn):
            conn.sock = client

        with client, peer, patch("http.client.HTTPConnection.connect", connect):
            thread = threading.Thread(target=serve)
            thread.start()
            try:
                with self.assertRaises(ssl.SSLCertVerificationError):
                    fetch.request(fetch.validate(URL), MAX_BYTES)
            finally:
                thread.join()


class FakeSocket:
    def __init__(self, raw):
        self.raw = raw

    def makefile(self, mode):
        return io.BytesIO(self.raw)


def gz(data, level=9):
    return gzip.compress(data, compresslevel=level, mtime=0)


def stored(size):
    # 無圧縮ブロックで圧縮後の長さがちょうど size になる gzip を作る。展開後は size 未満。
    noise = random.Random(24).randbytes(size)
    for n in range(size, 0, -1):
        data = gz(noise[:n], 0)
        if len(data) == size:
            return data
    raise AssertionError(size)


class GzipTests(unittest.TestCase):
    """段6c。Content-Encoding: gzip の本文を上限付きで展開する。"""

    def receive(self, body, encoding="gzip", length=True):
        # 実際の http.client.HTTPResponse で応答を解釈し、取得子の worker を通す。
        headers = b"HTTP/1.1 200 OK\r\n"
        if encoding is not None:
            headers += b"Content-Encoding: " + encoding.encode() + b"\r\n"
        if length is True:
            headers += b"Content-Length: %d\r\n" % len(body)
        elif length is not False:
            headers += b"Content-Length: %d\r\n" % length
        response = http.client.HTTPResponse(FakeSocket(headers + b"\r\n" + body), method="GET")
        response.begin()
        with patch("fetch.http.client.HTTPSConnection") as connection:
            connection.return_value.getresponse.return_value = response
            return fetch.worker(URL, MAX_BYTES)

    def assert_body(self, body, expected, **kwargs):
        self.assertEqual(self.receive(body, **kwargs), [URL, expected.hex()])

    def assert_rejected(self, body, reason, **kwargs):
        result = self.receive(body, **kwargs)
        # 理由の文字列だけを返し、部分的に展開した本文を含めない。
        self.assertIsInstance(result, str)
        self.assertIn(reason, result)
        self.assertNotIn("private", result)
        self.assertNotIn(PAGE.hex(), result)

    def test_expands(self):
        for encoding in ("gzip", "GZip"):
            for length in (True, False):
                with self.subTest(encoding=encoding, length=length):
                    self.assert_body(gz(PAGE), PAGE, encoding=encoding, length=length)
        self.assert_body(gz(PAGE[:4]) + gz(PAGE[4:]), PAGE)
        self.assert_body(b"", b"", encoding=None)
        self.assert_body(PAGE, PAGE, encoding="identity")

    def test_compressed_limit(self):
        for length in (True, False):
            with self.subTest(length=length):
                exact = stored(65536)
                self.assertEqual(len(gzip.decompress(exact)), len(exact) - 23)
                self.assert_body(exact, gzip.decompress(exact), length=length)
                over = stored(65537)
                self.assertLess(len(gzip.decompress(over)), 65536)
                self.assert_rejected(over, "圧縮された本文が64 KiBを超えています", length=length)

    def test_expanded_limit(self):
        for length in (True, False):
            with self.subTest(length=length):
                self.assert_body(gz(b"x" * 65536), b"x" * 65536, length=length)
                self.assert_rejected(gz(b"x" * 65537), "展開後の本文が64 KiBを超えています",
                                     length=length)
                # 連結した複数メンバーの合計でも判定する。
                self.assert_rejected(gz(b"x" * 65536) + gz(b"x"), "展開後の本文が64 KiBを超えています",
                                     length=length)

    def test_bomb(self):
        bomb = gz(b"\0" * (64 * 1024 * 1024))
        self.assertLess(len(bomb), MAX_BYTES)
        produced = []
        make = zlib.decompressobj

        class Recording:
            def __init__(self, wbits):
                self.inflater = make(wbits)

            def decompress(self, data, max_length):
                out = self.inflater.decompress(data, max_length)
                produced.append((max_length, len(out)))
                return out

            def __getattr__(self, name):
                return getattr(self.inflater, name)

        with patch("fetch.zlib.decompressobj", Recording):
            self.assert_rejected(bomb, "展開後の本文が64 KiBを超えています")
        # 展開は上限 + 1 バイトで打ち切り、64 MiB 全体を展開しない。
        self.assertEqual(produced, [(MAX_BYTES + 1, MAX_BYTES + 1)])

    def test_broken(self):
        data = gz(PAGE)
        crc = data[:-8] + bytes([data[-8] ^ 1]) + data[-7:]
        size = data[:-4] + (len(PAGE) + 1).to_bytes(4, "little")
        body = bytearray(data)
        body[12] ^= 0xFF
        for broken in (b"<h1>private</h1>", b"\x1f\x8c" + data[2:], crc, size,
                       bytes(body), data + b"<h1>private</h1>", data + b"\0" * 8):
            with self.subTest(broken=broken):
                self.assert_rejected(broken, "gzip本文が壊れています")

    def test_truncated(self):
        data = gz(PAGE)
        for cut in (b"", data[:2], data[:10], data[:-9], data[:-4], data[:-1],
                    data + gz(PAGE)[:-1]):
            with self.subTest(cut=cut):
                self.assert_rejected(cut, "gzip本文が途中で切れています")
        # 宣言した長さより早く接続が切れた場合も本文を返さない。
        self.assert_rejected(data[:-1], "本文の受信が中断されました", length=len(data))

    def test_other_encodings(self):
        for encoding in ("br", "deflate", "compress", "zstd", "x-gzip", "gzip, br",
                         "gzip, gzip", "identity, gzip", ""):
            with self.subTest(encoding=encoding):
                self.assert_rejected(gz(PAGE), "gzip以外の圧縮符号化には対応していません",
                                     encoding=encoding)

    def test_resources_stay_identity(self):
        # 段4の起動資源と API は従来どおり符号化を受け付けない。
        response = Mock(status=200, length=None)
        response.getheader.return_value = "gzip"
        with patch("fetch.http.client.HTTPSConnection") as connection:
            connection.return_value.getresponse.return_value = nullcontext(response)
            with self.assertRaisesRegex(fetch.Rejected, "未対応の符号化"):
                fetch.request(fetch.validate(URL), MAX_BYTES, resource=True)
        response.read.assert_not_called()
