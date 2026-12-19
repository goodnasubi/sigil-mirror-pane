"""段3a。閲覧器が検査済みの文書と取得済みのソースだけを渡す。"""

import os
from pathlib import Path
import subprocess
import sys

if __name__ == "__main__":
    # -I -S で起動した子から同梱の隔離処理を使う。
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from kagami import DISABLED, Document, HOST, MAX_BYTES, MixedContent, SECONDS, ViewerError, isolate

SIZE = "JS ソースの合計が64 KiBを超えています"
MEMORY_ERROR = "メモリ上限128 MiBに達しました"


class Page:
    def __init__(self, document: bytes, sources=()):
        self.navigate(document, sources)

    def navigate(self, document: bytes, sources=()):
        self._allowed = False
        self._input = None
        self.value = 0
        if len(document) > MAX_BYTES:
            raise ViewerError("入力が64 KiBを超えています")
        # 外部 script の順に長さ付きで渡す。空のソースも個数を制限する。
        payload = bytearray(len(document).to_bytes(4) + document)
        total = 0
        for index, source in enumerate(sources):
            total += len(source)
            if total > MAX_BYTES:
                raise ViewerError(SIZE)
            if index >= MAX_BYTES // len(b"<script>"):
                raise ViewerError("外部スクリプトが多すぎます")
            payload.extend(len(source).to_bytes(4))
            payload.extend(source)
        self._input = bytes(payload)

    @property
    def allowed(self):
        return self._allowed

    def reload(self):
        self._allowed = False
        self.value = 0

    def allow(self):
        if self._input is None or sys.platform != HOST[0]:
            raise ViewerError(DISABLED)
        self._allowed = True

    def click(self):
        if not self._allowed:
            return self.value
        self._allowed = False
        try:
            result = subprocess.run(
                [sys.executable, "-I", "-S", str(Path(__file__).resolve()), str(self.value)],
                input=self._input, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                timeout=SECONDS, env={}, cwd="/", start_new_session=True,
            )
        except subprocess.TimeoutExpired:
            raise ViewerError("JS 処理時間が2秒を超えました") from None
        except OSError:
            raise ViewerError(DISABLED) from None
        if result.returncode:
            raise ViewerError({
                2: MEMORY_ERROR, 3: "UTF-8を指定してください", 4: DISABLED,
                5: SIZE, 6: "混在コンテンツを遮断しました",
                7: "対象外の文書または外部スクリプトです",
                8: "JS を実行できません（インポートは禁止です）",
            }.get(result.returncode, "JS 処理を中止しました"))
        if not (1 <= len(result.stdout) <= 10 and result.stdout.isdigit()):
            raise ViewerError("対象外の表示値です")
        self.value = int(result.stdout)
        self._allowed = True
        return self.value


class CounterDocument(Document):
    def __init__(self, sources):
        super().__init__(https=True)
        self.sources = iter(sources)
        self.scripts = []
        self.inline = False

    def handle_starttag(self, tag, attrs):
        super().handle_starttag(tag, attrs)
        if tag != "script":
            return
        attributes = dict(attrs)
        kind = (attributes.get("type") or "").strip(" \t\n\r\f").lower()
        self.inline = False
        if self.templates or kind not in ("", "text/javascript", "application/javascript"):
            return
        if "src" not in attributes:
            self.inline = True
        elif (attributes["src"] or "").strip():
            self.scripts.append(next(self.sources, None))

    def handle_data(self, data):
        if self.raw == "script" and self.inline:
            self.scripts.append(data.encode())
        else:
            super().handle_data(data)


BRIDGE = b"""
(function (initial) {
    var count = {textContent: String(initial)}, add = {};
    this.document = {getElementById: function (id) {
        return id === 'count' ? count : id === 'add' ? add : null;
    }};
    return function () {
        add.onclick();
        return count.textContent;
    };
})
"""


def engine():
    lib = c.CDLL("libduktape.so.207")
    ptr = c.c_void_p
    lib.duk_create_heap.restype = ptr
    lib.duk_push_number.argtypes = [ptr, c.c_double]
    lib.duk_push_number.restype = None
    lib.duk_push_string.restype = lib.duk_push_lstring.restype = ptr
    lib.duk_dup.restype = lib.duk_pop.restype = None
    lib.duk_safe_to_lstring.restype = ptr
    lib.duk_push_lstring.argtypes = [ptr, c.c_char_p, c.c_size_t]
    # ヒープ確保失敗は JS 側で捕捉されても処理を続けさせない。
    libc = c.CDLL(None)
    libc.realloc.argtypes = [ptr, c.c_size_t]
    libc.realloc.restype = ptr
    libc.free.argtypes = [ptr]
    libc.free.restype = None

    def checked_realloc(address, size):
        block = libc.realloc(address, size)
        if size and not block:
            os._exit(2)
        return block

    @c.CFUNCTYPE(ptr, ptr, ptr, c.c_size_t)
    def resize(_, address, size):
        return checked_realloc(address, size)

    @c.CFUNCTYPE(ptr, ptr, c.c_size_t)
    def allocate(_, size):
        return checked_realloc(None, size)

    @c.CFUNCTYPE(None, ptr, ptr)
    def release(_, address):
        libc.free(address)

    return lib, (allocate, resize, release)


def run(lib, callbacks, scripts, value):
    ctx = lib.duk_create_heap(*callbacks, None, None)
    if not ctx:
        return 4
    ctx = c.c_void_p(ctx)
    # スタックにイベント関数と元の eval を保持する。ソースは個別に評価する。
    lib.duk_get_global_string(ctx, b"eval")
    lib.duk_push_string(ctx, BRIDGE)
    if lib.duk_pcall(ctx, 1):
        return 4
    lib.duk_push_number(ctx, value)
    if lib.duk_pcall(ctx, 1):
        return 4
    lib.duk_get_global_string(ctx, b"eval")
    for script in scripts:
        lib.duk_dup(ctx, -1)
        lib.duk_push_lstring(ctx, script, len(script))
        if lib.duk_pcall(ctx, 1):
            return 8
        lib.duk_pop(ctx)
    lib.duk_pop(ctx)
    if lib.duk_pcall(ctx, 0):
        return 8
    length = c.c_size_t()
    result = lib.duk_safe_to_lstring(ctx, -1, c.byref(length))
    if not 1 <= length.value <= 10:
        return 7
    result = c.string_at(result, length.value)
    if not result.isdigit():
        return 7
    os.write(1, result)
    return 0


def main():
    try:
        lib, callbacks = engine()
        isolate()
    except (ImportError, OSError, ValueError, AttributeError, MemoryError):
        return 4
    try:
        stream = sys.stdin.buffer
        parts = []
        while header := stream.read(4):
            size = int.from_bytes(header)
            if size > MAX_BYTES:
                return 5
            parts.append(stream.read(size))
        doc = CounterDocument(parts[1:])
        doc.feed(parts[0].decode())
        doc.close()
        if (not doc.counter or not doc.button or None in doc.scripts
                or next(doc.sources, None) is not None):
            return 7
        if sum(map(len, doc.scripts)) > MAX_BYTES:
            return 5
        for script in doc.scripts:
            script.decode()
        return run(lib, callbacks, doc.scripts, int(sys.argv[1]))
    except MixedContent:
        return 6
    except MemoryError:
        return 2
    except UnicodeDecodeError:
        return 3


if __name__ == "__main__":
    try:
        import ctypes as c
    except ImportError:
        os._exit(4)
    os._exit(main())
