"""段4a。検査済み資源の取得を仲介し、文書ごとに一つの子を管理する。"""

import base64
import json
import multiprocessing
import os
from pathlib import Path
import select
import shutil
import signal
import subprocess
import sys
import time
from urllib.parse import urljoin

import fetch
from kagami import DISABLED, MAX_BYTES, P2_SCRIPT, ViewerError, check_https_document

INPUT_BYTES = 4096
JS = 256 * 1024
WASM = 1024 * 1024
TOTAL = 1536 * 1024
EXECUTION = 2
TRANSFER = 10
WORKER = Path(__file__).with_name("wasm_worker.cjs").resolve()


def _receive(pipe, transport, url, body, limit):
    # 閲覧器側の試験用取得経路。転送なし、検査済みの応答だけを注入する。
    status, data = transport(url, body, limit + 1)
    pipe.send_bytes(status.to_bytes(2, "big") + data[:limit + 1])


def _remaining(deadline, reason="実行時間上限 2 秒"):
    left = deadline - time.monotonic()
    if left <= 0:
        raise ViewerError(reason)
    return left


class Page:
    def __init__(self, url, transport=None, *, document=None):
        self.displayed = (url, document) if document is not None else None
        self.url = url
        self.transport = transport
        self.child = None
        self.reload()

    def reload(self):
        if self.child:
            self.child.kill()
            self.child.wait()
            self.child.stdin.close()
            self.child.stdout.close()
        self.child = None
        self.allowed = False
        self.result = None

    def navigate(self, url):
        self.reload()
        self.url = url
        self.displayed = None

    def back(self, url):
        self.navigate(url)

    def allow(self):
        if self.transport is None and self.displayed is None:
            raise ViewerError("表示中文書なし")
        self.allowed = True

    def _get(self, url, limit, name, body=None):
        parts = fetch.validate(url)
        if parts.netloc != self.origin or parts.fragment:
            raise ViewerError("同一オリジン以外の取得を遮断")
        limit = min(limit, self.left)
        deadline = time.monotonic() + self.wait
        reason = "取得時間上限 10 秒"
        response = self._transfer(url, body, limit, deadline, reason, name)
        self.wait = _remaining(deadline, reason)
        status, data = int.from_bytes(response[:2], "big"), response[2:]
        self.left -= len(data)
        if self.left < 0:
            raise ViewerError("取得合計上限 1.5 MiB")
        if len(data) > limit:
            raise ViewerError(name + " 容量上限")
        if body is None:
            if status != 200 or not data:
                raise ViewerError(name + " 欠落")
            return data
        if status not in (200, 422):
            raise ViewerError("未対応の応答")
        return dict(status=status, text=data.decode())

    def _transfer(self, url, body, limit, deadline, reason, name):
        if self.transport is None:
            # 実通信は段2と同じく空の環境・独立した Python で行う。
            payload = json.dumps([url, None if body is None else body.hex()]).encode()
            try:
                return subprocess.run(
                    [sys.executable, "-I", "-S", str(Path(fetch.__file__).resolve()),
                     str(limit), "resource"], input=payload, capture_output=True,
                    env={}, cwd="/", timeout=_remaining(deadline, reason), check=True,
                ).stdout
            except subprocess.TimeoutExpired:
                raise ViewerError(reason) from None
            except subprocess.CalledProcessError:
                raise ViewerError(name + " HTTPS 取得失敗") from None

        ctx = multiprocessing.get_context("fork")
        reader, writer = ctx.Pipe(False)
        with reader, writer:
            worker = ctx.Process(target=_receive, args=(
                writer, self.transport, url, body, limit))
            worker.start()
            writer.close()
            try:
                if not reader.poll(_remaining(deadline, reason)):
                    raise ViewerError(reason)
                return reader.recv_bytes(limit + 3)
            except EOFError:
                raise ViewerError(name + " 取得失敗") from None
            finally:
                worker.kill()
                worker.join()

    def _start(self):
        if sys.platform != "linux":
            raise ViewerError(DISABLED)
        self.left, self.wait = TOTAL, TRANSFER
        self.origin = fetch.validate(self.url).netloc
        document = self._get(self.url, MAX_BYTES, "文書 64 KiB")
        deadline = time.monotonic() + EXECUTION
        if self.displayed is not None and (self.url, document) != self.displayed:
            raise ViewerError("文書が変わりました。再読込して再許可してください")
        check_https_document(document)
        if (P2_SCRIPT + "</script>").encode() not in document:
            raise ViewerError("P2 起動要素なし")
        remaining = _remaining(deadline)
        boot = self._get(urljoin(self.url, "boot.mjs"), JS, "JS 256 KiB")
        app = self._get(urljoin(self.url, "app.mjs"), JS - len(boot), "JS 256 KiB")
        wasm = self._get(urljoin(self.url, "app.wasm"), WASM, ".wasm 1 MiB")
        deadline = time.monotonic() + remaining
        node = shutil.which("node")
        if not node or not WORKER.with_name("isolate.node").is_file():
            raise ViewerError(DISABLED)
        self.child = subprocess.Popen([
            os.path.abspath(node), "--v8-pool-size=1", "--disable-wasm-trap-handler",
            "--single-threaded", "--wasm-max-mem-pages=2047",
            "--wasm-max-code-space-size-mb=16", "--experimental-vm-modules",
            "--no-warnings", str(WORKER)
        ], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            env={}, cwd="/", start_new_session=True)
        os.set_blocking(self.child.stdin.fileno(), False)
        os.set_blocking(self.child.stdout.fileno(), False)
        return self._exchange(dict(url=self.url, boot=boot.decode(), app=app.decode(),
                                   wasm=base64.b64encode(wasm).decode()), deadline)

    def _exchange(self, message, deadline):
        src, dst = self.child.stdout, self.child.stdin
        while True:
            self.child.send_signal(signal.SIGCONT)
            data = memoryview(json.dumps(message).encode() + b"\n")
            while data:
                if select.select([], [dst], [], _remaining(deadline))[1]:
                    data = data[os.write(dst.fileno(), data):]
            reply = bytearray()
            while not reply.endswith(b"\n"):
                if select.select([src], [], [], _remaining(deadline))[0]:
                    chunk = os.read(src.fileno(), 8192)
                    if not chunk:
                        raise EOFError
                    reply.extend(chunk)
                    if len(reply) > MAX_BYTES:
                        raise ViewerError("橋渡し応答の容量上限")
            # 応答後と通信待ちの間は補助スレッドも含め停止する。
            self.child.send_signal(signal.SIGSTOP)
            while not os.waitid(os.P_PID, self.child.pid, os.WSTOPPED | os.WNOHANG):
                if self.child.poll() is not None:
                    raise EOFError
                time.sleep(min(0.001, _remaining(deadline)))
            frame = json.loads(reply)
            left = _remaining(deadline)
            if "fetch" not in frame:
                if "error" in frame:
                    raise ViewerError("Wasm 実行失敗 " + frame["error"])
                result = frame["result"]
                if not isinstance(result, list) or len(result) != 2 or not all(
                        isinstance(x, str) for x in result):
                    raise ViewerError("結果欄の形式が不正")
                return tuple(result)
            if (frame["method"] != "POST" or
                    frame["fetch"] != urljoin(self.url, "/api/greet")):
                raise ViewerError("許可外の client.fetch")
            message = self._get(frame["fetch"], self.left, "応答", frame["body"].encode())
            deadline = time.monotonic() + left

    def _run(self, op=None):
        if not self.allowed:
            return None
        try:
            if op is None and self.child is None:
                self.result = self._start()
            elif op is not None and self.child:
                self.result = self._exchange(op, time.monotonic() + EXECUTION)
            else:
                raise ViewerError("起動順序が不正")
            return self.result
        except ViewerError:
            self.reload()
            raise
        except (EOFError, BrokenPipeError):
            try:
                code = self.child.wait(timeout=0.05) if self.child else None
            except subprocess.TimeoutExpired:
                code = None
            self.reload()
            raise ViewerError(DISABLED if code in (1, 4) else
                              "メモリ上限 256 MiB または隔離違反で終了") from None
        except (OSError, ValueError, TypeError, KeyError, AttributeError,
                RecursionError, fetch.Rejected):
            self.reload()
            raise ViewerError("HTTPS 取得または隔離実行に失敗") from None

    def start(self):
        return self._run()

    def input(self, field, value):
        if not self.allowed:
            return None
        if (field not in ("name", "age") or not isinstance(value, str)
                or len(value) > INPUT_BYTES or len(value.encode()) > INPUT_BYTES):
            self.reload()
            raise ViewerError("入力欄または入力長が不正です（上限 4096 バイト）")
        return self._run(dict(id=field, value=value))

    def submit(self):
        return self._run(dict(submit=True))
