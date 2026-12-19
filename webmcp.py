"""段5a。WebMCPの読み取り専用操作の列挙と一回許可の呼出の核。

ページの実行許可（段3・段4の文書ごとの明示許可）と、WebMCP操作の
呼出許可は分ける。列挙はページ実行を許可した文書についてだけ行い、
呼出は提供元・操作名・引数・結果の送付先を示したうえで利用者が
一回許可した場合にだけ行う。許可は永続保存しない。
"""

import json
import os
from pathlib import Path
import subprocess
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from kagami import DISABLED, HOST, MAX_BYTES, MixedContent, SECONDS, ViewerError, isolate
from javascript import CounterDocument, engine

NAME_MAX = 128
ARGS_MAX = 4 * 1024
RESULT_MAX = 16 * 1024
MEMORY = 256 * 1024 * 1024
DESTINATION = "閲覧器の利用者画面"
SIZE = "JS ソースの合計が64 KiBを超えています"


class Page:
    def __init__(self, origin: str, document: bytes, sources=()):
        self.call_count = 0
        self.navigate(origin, document, sources)

    def navigate(self, origin: str, document: bytes, sources=()):
        self.origin = origin
        self._execution_allowed = False
        self._tools = None
        self.rejected = []
        self._pending = None
        self._input = None
        if len(document) > MAX_BYTES:
            raise ViewerError("入力が64 KiBを超えています")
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
        return self._execution_allowed

    def reload(self):
        self._execution_allowed = False
        self._tools = None
        self.rejected = []
        self._pending = None

    def back(self, origin: str, document: bytes, sources=()):
        self.navigate(origin, document, sources)

    def allow_page_execution(self):
        """段3・段4と同じ文書ごとの実行許可。WebMCP呼出の許可にはならない。"""
        if self._input is None or sys.platform != HOST[0]:
            raise ViewerError(DISABLED)
        self._execution_allowed = True

    def enumerate_tools(self):
        """読み取り専用操作を一つだけ列挙する。操作自体は呼び出さない。"""
        if not self._execution_allowed:
            raise ViewerError("ページの実行が許可されていません")
        output = self._run("enumerate", b"")
        try:
            found = json.loads(output)
        except (ValueError, UnicodeDecodeError):
            raise ViewerError("操作の列挙結果が対象外です") from None
        if not isinstance(found, list):
            raise ViewerError("操作の列挙結果が対象外です")
        tools, self.rejected = [], []
        for item in found:
            if not isinstance(item, dict) or not isinstance(item.get("name"), str):
                self.rejected.append("名前のない操作は列挙しません")
                continue
            name = item["name"]
            if len(name.encode()) > NAME_MAX:
                self.rejected.append("操作名が128バイトを超えるため列挙しません")
            elif item.get("readOnly") is not True:
                self.rejected.append(f"{name}: 読み取り専用でないため列挙しません")
            elif tools:
                self.rejected.append(f"{name}: 列挙は読み取り専用操作一つに限ります")
            else:
                tools.append({"name": name,
                              "description": item.get("description")
                              if isinstance(item.get("description"), str) else ""})
        self._tools = tools
        return [dict(tool) for tool in tools]

    def request(self, name: str, arguments: dict):
        """許可画面に示す内容を返す。ここでは呼び出さない。"""
        if self._tools is None:
            raise ViewerError("先に操作を列挙してください")
        if name not in [tool["name"] for tool in self._tools]:
            raise ViewerError("列挙されていない操作は呼び出せません")
        if not isinstance(arguments, dict):
            raise ViewerError("引数は対象外です")
        encoded = json.dumps(arguments, ensure_ascii=False,
                             separators=(",", ":")).encode()
        if len(encoded) > ARGS_MAX:
            raise ViewerError("引数の合計が4 KiBを超えています")
        self._pending = (name, encoded)
        return {"provider": self.origin, "name": name,
                "arguments": arguments, "destination": DESTINATION}

    def deny(self):
        self._pending = None

    def allow_once(self):
        """一回だけ許可して呼び出す。許可は消費され、次回は再要求が要る。"""
        if self._pending is None:
            raise ViewerError("WebMCP操作の一回許可が必要です")
        name, encoded = self._pending
        self._pending = None
        request = json.dumps({"name": name}, ensure_ascii=False).encode()
        self.call_count += 1
        result = self._run("call", request + b"\n" + encoded)
        if len(result) > RESULT_MAX:
            raise ViewerError("結果文字列が16 KiBを超えています")
        try:
            return result.decode()
        except UnicodeDecodeError:
            raise ViewerError("結果がUTF-8の文字列ではありません") from None

    def _run(self, mode, extra):
        payload = self._input + len(extra).to_bytes(4) + extra
        try:
            result = subprocess.run(
                [sys.executable, "-I", "-S", str(Path(__file__).resolve()), mode],
                input=payload, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                timeout=SECONDS, env={}, cwd="/", start_new_session=True,
            )
        except subprocess.TimeoutExpired:
            raise ViewerError("WebMCP操作の実行時間が2秒を超えました") from None
        except OSError:
            raise ViewerError(DISABLED) from None
        if result.returncode:
            raise ViewerError({
                2: "メモリ上限256 MiBに達しました", 3: "UTF-8を指定してください",
                4: DISABLED, 5: SIZE, 6: "混在コンテンツを遮断しました",
                7: "対象外の文書または操作です",
                8: "操作を実行できません（インポートは禁止です）",
                9: "結果文字列が16 KiBを超えています",
            }.get(result.returncode, "WebMCP操作を中止しました"))
        return result.stdout


BRIDGE = b"""
(function () {
    var tools = [];
    var registrar = {registerTool: function (tool) { tools.push(tool); }};
    this.navigator = {modelContext: registrar};
    this.document = {modelContext: registrar,
                     getElementById: function () { return null; }};
    return function (mode, name, argsJson) {
        if (mode === 'enumerate') {
            return JSON.stringify(tools.map(function (tool) {
                return {name: tool && tool.name,
                        description: tool && tool.description,
                        readOnly: !!(tool && tool.annotations &&
                                     tool.annotations.readOnlyHint === true)};
            }));
        }
        for (var i = 0; i < tools.length; i++) {
            var tool = tools[i];
            if (tool && tool.name === name) {
                if (!(tool.annotations && tool.annotations.readOnlyHint === true)) {
                    throw Error('not read-only');
                }
                var result = tool.execute(JSON.parse(argsJson));
                if (typeof result !== 'string') throw Error('not a string');
                return result;
            }
        }
        throw Error('not found');
    };
})
"""


def utf8_from_cesu8(raw):
    """Duktapeの文字列（CESU-8）を標準UTF-8へ変換する。

    非BMP文字はサロゲート対の3バイト列×2で返るため、そのままでは
    親側のUTF-8復号に失敗する。対にならないサロゲートは置換文字にする。
    """
    # 隔離後はコーデックの追加読み込みができないため、バイト列で変換する。
    units, index = [], 0
    while index < len(raw):
        first = raw[index]
        if first < 0x80:
            units.append(first)
            index += 1
            continue
        size = 2 if first < 0xE0 else 3 if first < 0xF0 else 4
        chunk = raw[index:index + size]
        if len(chunk) < size or any(byte & 0xC0 != 0x80 for byte in chunk[1:]):
            raise UnicodeDecodeError("cesu-8", raw, index, index + size, "invalid")
        value = first & (0x7F >> size)
        for byte in chunk[1:]:
            value = value << 6 | byte & 0x3F
        units.append(value)
        index += size
    converted, index = bytearray(), 0
    while index < len(units):
        value = units[index]
        if 0xD800 <= value < 0xDC00 and index + 1 < len(units) \
                and 0xDC00 <= units[index + 1] < 0xE000:
            value = 0x10000 + ((value - 0xD800) << 10) + units[index + 1] - 0xDC00
            index += 1
        elif 0xD800 <= value < 0xE000:
            value = 0xFFFD
        index += 1
        if value < 0x80:
            converted.append(value)
        elif value < 0x800:
            converted += bytes((0xC0 | value >> 6, 0x80 | value & 0x3F))
        elif value < 0x10000:
            converted += bytes((0xE0 | value >> 12, 0x80 | value >> 6 & 0x3F,
                                0x80 | value & 0x3F))
        else:
            converted += bytes((0xF0 | value >> 18, 0x80 | value >> 12 & 0x3F,
                                0x80 | value >> 6 & 0x3F, 0x80 | value & 0x3F))
    return bytes(converted)


def cesu8_from_utf8(value):
    """文字列をDuktapeの文字列（CESU-8）へ符号化する。

    非BMP文字を4バイトUTF-8のまま渡すと、JavaScript側でサロゲート対
    として保持された操作名と一致しないため、対に分けて3バイトずつ書く。
    """
    encoded = bytearray()
    for character in value:
        code = ord(character)
        units = (code,) if code < 0x10000 else (
            0xD800 + (code - 0x10000 >> 10), 0xDC00 + (code - 0x10000 & 0x3FF))
        for unit in units:
            if unit < 0x80:
                encoded.append(unit)
            elif unit < 0x800:
                encoded += bytes((0xC0 | unit >> 6, 0x80 | unit & 0x3F))
            else:
                encoded += bytes((0xE0 | unit >> 12, 0x80 | unit >> 6 & 0x3F,
                                  0x80 | unit & 0x3F))
    return bytes(encoded)


def run(lib, callbacks, scripts, mode, extra):
    ctx = lib.duk_create_heap(*callbacks, None, None)
    if not ctx:
        return 4
    ctx = c.c_void_p(ctx)
    lib.duk_get_global_string(ctx, b"eval")
    lib.duk_push_string(ctx, BRIDGE)
    if lib.duk_pcall(ctx, 1):
        return 4
    if lib.duk_pcall(ctx, 0):
        return 4
    lib.duk_get_global_string(ctx, b"eval")
    for script in scripts:
        lib.duk_dup(ctx, -1)
        lib.duk_push_lstring(ctx, script, len(script))
        if lib.duk_pcall(ctx, 1):
            return 8
        lib.duk_pop(ctx)
    lib.duk_pop(ctx)
    name, args = "", "{}"
    if mode == "call":
        head, _, args = extra.partition(b"\n")
        name = json.loads(head)["name"]
        args = args.decode()
    for value in (mode, name, args):
        encoded = cesu8_from_utf8(value)
        lib.duk_push_lstring(ctx, encoded, len(encoded))
    if lib.duk_pcall(ctx, 3):
        return 8
    length = c.c_size_t()
    result = lib.duk_safe_to_lstring(ctx, -1, c.byref(length))
    try:
        converted = utf8_from_cesu8(c.string_at(result, length.value))
    except UnicodeDecodeError:
        return 8
    limit = RESULT_MAX if mode == "call" else MAX_BYTES
    if len(converted) > limit:
        return 9 if mode == "call" else 7
    os.write(1, converted)
    return 0


def main():
    try:
        lib, callbacks = engine()
        isolate(MEMORY)
    except (ImportError, OSError, ValueError, AttributeError, MemoryError):
        return 4
    try:
        stream = sys.stdin.buffer
        parts = []
        while header := stream.read(4):
            size = int.from_bytes(header)
            if size > MAX_BYTES and len(parts) < 1:
                return 5
            parts.append(stream.read(size))
        # 末尾は要求（列挙時は空）。それ以外は文書と外部ソース。
        extra = parts.pop() if len(parts) > 1 else b""
        doc = CounterDocument(parts[1:])
        doc.feed(parts[0].decode())
        doc.close()
        if None in doc.scripts or next(doc.sources, None) is not None:
            return 7
        if sum(map(len, doc.scripts)) > MAX_BYTES:
            return 5
        for script in doc.scripts:
            script.decode()
        return run(lib, callbacks, doc.scripts, sys.argv[1], extra)
    except MixedContent:
        return 6
    except MemoryError:
        return 2
    except UnicodeDecodeError:
        return 3


if __name__ == "__main__":
    try:
        import ctypes as c

        import javascript

        javascript.c = c
    except ImportError:
        os._exit(4)
    os._exit(main())
