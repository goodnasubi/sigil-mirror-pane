import hashlib
import json
import time
import signal
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

import wasm
from kagami import DISABLED, ViewerError, layout
from wasm import Page

URL = "https://test.example/index.html"
ROOT = Path(__file__).with_name("fixtures") / "p2"


def transport(url, body, limit):
    path = url.split("/")[-1]
    if body is None:
        return 200, (ROOT / path).read_bytes()[:limit]
    data = json.loads(body)
    if data["age"] > 150:
        return 422, b""
    return 200, json.dumps(dict(greeting="hi " + data["name"], count=data["age"])).encode()


def inject(files):
    def get(url, body, limit):
        for name, data in files.items():
            if url.endswith("/" + name):
                return (404, b"") if data is None else (200, data[:limit])
        return transport(url, body, limit)
    return get


def sample(name=b"memory", initial=1):
    # 拒否試験専用に組み立てる最小モジュール。P2 生成物は変更しない。
    def sized(value):
        return bytes([len(value)]) + value
    imports = b"\x01" + sized(b"sigil_host") + sized(name) + b"\x02\x00\x01"
    section = sized(b"sigil.memory") + json.dumps({"initial": initial}).encode()
    module = (b"\0asm\x01\0\0\0\x02" + sized(imports) + b"\0" + sized(section))
    digest = hashlib.sha256(module).hexdigest()
    return {"app.wasm": module, "app.mjs": f'const WASM_SHA256 = "{digest}";'.encode()}


class PageCase(unittest.TestCase):
    def setUp(self):
        self.page = Page(URL, transport)
        self.addCleanup(self.page.reload)

    def reject(self, reason, operation=None):
        self.page.allow()
        with self.assertRaisesRegex(ViewerError, reason):
            (operation or self.page.start)()
        self.assertFalse(self.page.allowed)
        self.assertIsNone(self.page.child)
        self.assertIsNone(self.page.start())


class BoundaryTests(PageCase):
    def test_disabled(self):
        with patch("wasm.shutil.which", return_value=None):
            self.reject(DISABLED)

    def test_default(self):
        self.page.transport = None
        self.assertIsNone(self.page.start())
        self.assertIsNone(self.page.submit())

    def test_resources(self):
        for name, data, reason in [
            ("index.html", b"x" * 65537, "64 KiB"),
            ("app.mjs", b"x" * wasm.JS, "256 KiB"),
            ("app.wasm", b"x" * (wasm.WASM + 1), "1 MiB"),
            ("app.wasm", None, "欠落"),
            ("index.html", b'<img src="http://other/">', "混在"),
        ]:
            with self.subTest(name=name, reason=reason):
                self.page.transport = inject({name: data})
                self.reject(reason)

    def test_https(self):
        self.page.navigate("http://test.example/index.html")
        self.reject("HTTPS")

    def test_acquisition_timeout(self):
        def delayed(url, body, limit):
            time.sleep(30)
        self.page.transport = delayed
        self.assertEqual(wasm.TRANSFER, 10)
        self.reject("取得時間上限")


@unittest.skipUnless((ROOT.parent.parent / "isolate.node").exists(),
                     "段4a の isolate.node が未ビルド")
class WasmTests(PageCase):

    def test_seccomp(self):
        # 信頼する試験コードから、隔離後のファイルオープンが禁止されることを確認。
        script = 'const fs = require("fs"); require("./isolate.node"); fs.openSync("/dev/null", "r")'
        # 隔離後は SIGSYS で即座に終わるため、上限は検査の厳しさではなく node の起動待ちの余裕（Issue #309:
        # 負荷の高い CI で 2 秒の TimeoutExpired になった）。
        result = subprocess.run(
            [wasm.shutil.which("node"), "--v8-pool-size=1", "--single-threaded",
             "-e", script], env={}, timeout=20, cwd=wasm.WORKER.parent,
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(result.returncode, -signal.SIGSYS)

    def test_isolation(self):
        self.page.allow()
        self.page.start()
        proc = Path("/proc") / str(self.page.child.pid)
        self.assertEqual((proc / "environ").read_bytes(), b"")
        for thread in (proc / "task").iterdir():
            self.assertIn("Seccomp:\t2", (thread / "status").read_text())
        # 実際に mseal されたアクセス不能領域以外は全て上限に含める。
        sealed = 0
        for line in (proc / "smaps").read_text().splitlines():
            if "-" in line.split()[0] and line[0] in "0123456789abcdef":
                perms = line.split()[1]
            elif line.startswith("Size:"):
                size = int(line.split()[1]) * 1024
            elif line.startswith("VmFlags:") and "sl" in line.split() and perms == "---p":
                sealed += size
        limits = (proc / "limits").read_text().splitlines()
        cap = next(x for x in limits if x.startswith("Max address space"))
        self.assertEqual(int(cap.split()[4]) - sealed, 256 * 1024**2)

    def test_permission(self):
        p = self.page
        for move in (p.reload, lambda: p.navigate(URL), lambda: p.back(URL)):
            p.allow()
            p.start()
            move()
            self.assertIsNone(p.start())
            self.assertIsNone(p.child)
            self.assertIsNone(p.result)

    def test_validation(self):
        for files, reason in [
            ({"app.wasm": b"invalid"}, "SHA-256"),
            (sample(b"foreign"), "許可外"),
            (sample(initial=2048), "初期ページ"),
            ({"app.wasm": b"\0asm\x01\0\0\0",
              "app.mjs": b'const WASM_SHA256 = "' +
              hashlib.sha256(b"\0asm\x01\0\0\0").hexdigest().encode() + b'";'}, "必須"),
        ]:
            with self.subTest(reason=reason):
                self.page.transport = inject(files)
                self.reject(reason)

    def test_total(self):
        def oversized(url, body, limit):
            if body:
                return 200, b"x" * limit
            return transport(url, body, limit)
        p = self.page
        p.transport = oversized
        p.allow()
        p.start()
        p.input("age", "42")
        self.reject("取得合計", p.submit)

    def test_start_timeout_and_recovery(self):
        self.page.transport = inject({"boot.mjs": b"while (true) {}"})
        self.reject("実行時間上限")
        self.assertEqual(layout(b"<p>next</p>", 300)[0]["text"], "next")

    def test_event_timeout(self):
        self.boot('document.getElementById("age").addEventListener("input", () => {for (;;) {}})')
        self.reject("実行時間上限", lambda: self.page.input("age", "42"))

    def boot(self, extra):
        script = """import {load} from "./app.mjs";
            const host = {log(){}, traceDrop(){}, fetch};
            (await load(host)).mount(document.getElementById("root"), host);
        """
        self.page.transport = inject({"boot.mjs": (script + extra).encode()})
        self.page.allow()
        self.page.start()

    def test_cross_origin(self):
        self.page.transport = inject({"boot.mjs": b'await fetch("https://other.example/api/greet", {method:"POST"})'})
        self.reject("許可外")

    def test_communication_wait(self):
        def delayed(url, body, limit):
            if body:
                time.sleep(2.1)
            return transport(url, body, limit)
        p = self.page
        p.transport = delayed
        p.allow()
        p.start()
        p.input("name", "ann")
        p.input("age", "42")
        self.assertEqual(p.submit(), ("hi ann", "42"))
        self.assertLess(p.wait, 8)

    def test_response_timeout(self):
        self.boot("""
            document.getElementById("age").addEventListener("input", async () => {
                await fetch("https://test.example/api/greet",
                            {method:"POST", body:JSON.stringify({age:42, name:"ann"})});
                for (;;) {}
            });
        """)
        self.reject("実行時間上限", lambda: self.page.input("age", "42"))

    def test_growth(self):
        self.page.transport = inject({"boot.mjs": b"""
            const m = new WebAssembly.Memory({initial:1, maximum:16384});
            m.grow(2046);
        """})
        self.reject("メモリ上限")

    def test_memory(self):
        self.page.transport = inject({"boot.mjs": b"new ArrayBuffer(256*1024*1024)"})
        self.reject("メモリ上限")

    def test_p2(self):
        p = self.page
        p.allow()
        self.assertEqual(p.start(), ("", "0"))
        p.input("name", "ann")
        p.input("age", "42")
        self.assertEqual(p.submit(), ("hi ann", "42"))
        p.input("age", "200")
        self.assertEqual(p.submit(), ("422", "42"))
