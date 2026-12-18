"""段4b。試験用の信頼設定は HTTPS 取得子だけに渡す。"""

from functools import partial
import os
import shutil
import ssl
import subprocess
import tempfile
import threading
import tkinter as tk
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch

import fetch
import wasm
from test_wasm import ROOT, transport
from test_viewer import collect_tk
from viewer import Viewer


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.server.requests.append((self.path, self.headers.get("Cookie")))
        if self.path not in self.server.files:
            self.send_error(404)
            return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(self.server.files[self.path])

    def do_POST(self):
        if self.path != "/api/greet":
            self.send_error(404)
            return
        body = self.rfile.read(int(self.headers["Content-Length"]))
        status, response = transport(self.path, body, 65536)
        self.send_response(status)
        self.send_header("Set-Cookie", "marker=private")
        self.end_headers()
        self.wfile.write(response)


@unittest.skipUnless(os.environ.get("DISPLAY") and shutil.which("openssl") and
                     (ROOT.parent.parent / "isolate.node").exists(),
                     "X ディスプレイ、openssl、isolate.node が必要")
class WasmScreen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cert = str(Path(folder.name) / "test.pem")
        key = str(Path(folder.name) / "key.pem")
        subprocess.run(["openssl", "req", "-x509", "-newkey", "ec",
                        "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes",
                        "-subj", "/CN=localhost", "-addext", "subjectAltName=IP:127.0.0.1",
                        "-keyout", key, "-out", cert], check=True, capture_output=True)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(cert, key)
        cls.servers = []
        for _ in range(2):
            server = HTTPServer(("127.0.0.1", 0), Handler)
            cls.addClassCleanup(server.server_close)
            server.socket = context.wrap_socket(server.socket, server_side=True)
            server.url = f"https://127.0.0.1:{server.server_port}/index.html"
            threading.Thread(target=server.serve_forever, daemon=True).start()
            cls.addClassCleanup(server.shutdown)
            cls.servers.append(server)

        run = subprocess.run

        # 試験子だけで接続先をこの二つのサーバーに限定し、実際の TLS 検証は残す。
        addresses = [server.server_address for server in cls.servers]
        bootstrap = f"""
import socket, sys
sys.path.insert(0, {str(Path(fetch.__file__).resolve().parent)!r})
import fetch
def local_connect(address, timeout, source_address):
    assert address in {addresses!r}
    return socket.create_connection(address, timeout, source_address)
fetch.public_connect = local_connect
fetch.main()
"""

        def test_run(args, *, trust=True, **kwargs):
            if args[1:4] == ["-I", "-S", str(Path(fetch.__file__).resolve())]:
                assert kwargs["env"] == {} and kwargs["cwd"] == "/"
                if trust:
                    kwargs["env"] = {"SSL_CERT_FILE": cert}
                args = [*args[:3], "-c", bootstrap, *args[4:]]
            return run(args, **kwargs)

        cls.untrusted_run = staticmethod(partial(test_run, trust=False))
        cls.enterClassContext(patch("subprocess.run", test_run))

    def setUp(self):
        for server in self.servers:
            server.requests = []
            server.files = {"/" + name: (ROOT / name).read_bytes()
                            for name in ("index.html", "boot.mjs", "app.mjs", "app.wasm")}
        self.first, self.second = self.servers
        self.root = tk.Tk()
        self.addCleanup(collect_tk, self)
        self.addCleanup(self.root.destroy)
        self.root.geometry("800x480")
        self.view = Viewer(self.root)
        self.root.update()
        self.view.address.set(self.first.url)
        self.view.go.invoke()
        self.root.update()
        self.assertTrue(self.view.toggle.winfo_ismapped(), self.view.message["text"])
        self.assertFalse(self.view.permission.get())
        self.assertEqual(self.first.requests, [("/index.html", None)])

    def result(self, out, n):
        self.root.update()
        v = self.view
        self.assertTrue(v.permission.get(), v.message["text"])
        for key, expected in (("#out", out), ("#n", n)):
            self.assertTrue(v.results[key].winfo_ismapped())
            self.assertEqual(str(v.results[key]["text"]), expected)

    def failed(self, reason):
        self.root.update()
        v = self.view
        self.assertFalse(v.permission.get())
        self.assertIsNone(v.wasm_page.child)
        self.assertIsNone(v.form)
        self.assertTrue(v.message.winfo_ismapped())
        self.assertIn(reason, v.message["text"])

    def test_p2_screen(self):
        v = self.view
        v.toggle.invoke()
        self.result("", "0")
        v.fields["name"].insert(0, "ann")
        age = v.fields["age"]
        age.insert(0, "42")
        v.send.invoke()
        self.result("hi ann", "42")
        age.delete(0, "end")
        age.insert(0, "200")
        v.send.invoke()
        self.result("422", "42")
        child = v.wasm_page.child
        v.toggle.invoke()
        self.assertIsNotNone(child.poll())
        self.assertIsNone(v.form)

    def test_changed_document(self):
        self.first.files["/index.html"] += b"<p>changed</p>"
        self.view.toggle.invoke()
        self.failed("再読込")
        self.assertEqual(self.first.requests, [("/index.html", None)] * 2)
        self.view.reload_button.invoke()
        self.assertFalse(self.view.permission.get())
        self.view.toggle.invoke()
        self.result("", "0")

    def test_untrusted_certificate(self):
        with patch("subprocess.run", self.untrusted_run):
            self.view.toggle.invoke()
        self.failed("HTTPS 取得失敗")
        self.assertEqual(self.first.requests, [("/index.html", None)])

    def test_missing(self):
        del self.first.files["/app.wasm"]
        self.view.toggle.invoke()
        self.failed("Wasm 起動失敗")
        self.assertIn("欠落", self.view.message["text"])
        self.assertIsNone(self.view.page)

    def test_input_limit(self):
        self.view.toggle.invoke()
        self.result("", "0")
        self.view.fields["name"].insert(0, "あ" * (wasm.INPUT_BYTES // 3 + 1))
        self.view.send.invoke()
        self.failed("4096")

    def test_origins(self):
        v = self.view
        v.toggle.invoke()
        self.result("", "0")
        v.fields["name"].insert(0, "private")
        v.fields["age"].insert(0, "42")
        v.send.invoke()
        self.result("hi private", "42")
        first_child = v.wasm_page.child
        # 別オリジンには生成物とは別の、状態を検査する試験専用モジュールを置く。
        self.second.files["/boot.mjs"] = b"""
            import {load} from "./app.mjs";
            const host = {log(){}, traceDrop(){}, fetch};
            (await load(host)).mount(document.getElementById("root"), host);
            if (document.cookie !== undefined || typeof localStorage !== 'undefined' ||
                typeof sessionStorage !== 'undefined' || typeof indexedDB !== 'undefined' ||
                document.getElementById('name').value === 'private') throw Error('state');
        """
        v.navigate(self.second.url)
        self.assertIsNotNone(first_child.poll())
        self.assertFalse(v.permission.get())
        v.toggle.invoke()
        self.result("", "0")
        self.assertEqual(v.fields["name"].get(), "")
        self.assertTrue(all(cookie is None for _, cookie in self.second.requests))
        child = v.wasm_page.child
        v.back_button.invoke()
        self.assertIsNotNone(child.poll())
        self.assertFalse(v.permission.get())
        v.toggle.invoke()
        self.result("", "0")
        child = v.wasm_page.child
        v.reload_button.invoke()
        self.assertIsNotNone(child.poll())
        self.assertFalse(v.permission.get())
