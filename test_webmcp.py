import unittest
from unittest.mock import patch

from kagami import MAX_BYTES, ViewerError, layout
from webmcp import Page


ORIGIN = "https://example.org"
TOOL = b"""
navigator.modelContext.registerTool({
    name: "greet",
    description: "greeting",
    annotations: {readOnlyHint: true},
    execute: function (args) { return "hello " + args.name; }
});
"""
PAGE = b"<p>test</p><script>" + TOOL + b"</script>"


def ready(document=PAGE, sources=()):
    page = Page(ORIGIN, document, sources)
    page.allow_page_execution()
    return page


class WebMcpTests(unittest.TestCase):
    def test_enumerate_and_one_time_call(self):
        page = ready()
        self.assertEqual(page.enumerate_tools(),
                         [{"name": "greet", "description": "greeting"}])
        self.assertEqual(page.call_count, 0)
        prompt = page.request("greet", {"name": "ann"})
        self.assertEqual(prompt, {"provider": ORIGIN, "name": "greet",
                                  "arguments": {"name": "ann"},
                                  "destination": "閲覧器の利用者画面"})
        self.assertEqual(page.call_count, 0)
        self.assertEqual(page.allow_once(), "hello ann")
        self.assertEqual(page.call_count, 1)
        # 一回許可は消費される。再要求なしでは呼出回数が増えない。
        with self.assertRaisesRegex(ViewerError, "一回許可"):
            page.allow_once()
        self.assertEqual(page.call_count, 1)

    def test_non_bmp_result_is_utf8(self):
        # Duktapeは非BMP文字をCESU-8で返す。標準UTF-8へ変換して返すこと。
        for returned in ('"😀"', '"\\ud83d\\ude00"'):
            script = TOOL.replace(
                b'description: "greeting"',
                'description: "😀"'.encode()).replace(
                b'return "hello " + args.name;',
                f"return {returned};".encode())
            page = ready(b"<script>" + script + b"</script>")
            self.assertEqual(page.enumerate_tools(),
                             [{"name": "greet", "description": "😀"}])
            page.request("greet", {})
            self.assertEqual(page.allow_once(), "😀")

    def test_non_bmp_tool_name_can_be_called(self):
        # 列挙で返る非BMPの操作名は、呼出時もDuktape側の名前と一致すること。
        for registered in ('"😀"', '"\\ud83d\\ude00"'):
            script = TOOL.replace(b'name: "greet"',
                                  f"name: {registered}".encode())
            page = ready(b"<script>" + script + b"</script>")
            self.assertEqual(page.enumerate_tools(),
                             [{"name": "😀", "description": "greeting"}])
            page.request("😀", {"name": "😀"})
            self.assertEqual(page.allow_once(), "hello 😀")

    def test_deny_and_navigation_do_not_call(self):
        page = ready()
        page.enumerate_tools()
        page.request("greet", {"name": "ann"})
        page.deny()
        with self.assertRaisesRegex(ViewerError, "一回許可"):
            page.allow_once()
        self.assertEqual(page.call_count, 0)
        page.request("greet", {"name": "ann"})
        self.assertEqual(page.allow_once(), "hello ann")
        page.request("greet", {"name": "ann"})
        page.navigate(ORIGIN + "/next", PAGE)
        with self.assertRaisesRegex(ViewerError, "一回許可"):
            page.allow_once()
        self.assertEqual(page.call_count, 1)
        # 遷移後は列挙と許可をやり直すまで呼び出せない。
        page.allow_page_execution()
        with self.assertRaisesRegex(ViewerError, "列挙"):
            page.request("greet", {"name": "ann"})
        page.enumerate_tools()
        page.request("greet", {"name": "bob"})
        page.reload()
        with self.assertRaisesRegex(ViewerError, "一回許可"):
            page.allow_once()
        self.assertEqual(page.call_count, 1)

    def test_page_execution_permission_is_separate(self):
        page = Page(ORIGIN, PAGE)
        with self.assertRaisesRegex(ViewerError, "実行が許可"):
            page.enumerate_tools()
        page.allow_page_execution()
        page.enumerate_tools()
        # ページ実行許可だけでは呼び出せない。
        with self.assertRaisesRegex(ViewerError, "一回許可"):
            page.allow_once()
        self.assertEqual(page.call_count, 0)

    def test_write_tool_is_not_enumerated(self):
        script = TOOL + b"""
        navigator.modelContext.registerTool({
            name: "delete", annotations: {readOnlyHint: false},
            execute: function () { return "deleted"; }});
        navigator.modelContext.registerTool({
            name: "save", execute: function () { return "saved"; }});
        """
        page = ready(b"<script>" + script + b"</script>")
        self.assertEqual([t["name"] for t in page.enumerate_tools()], ["greet"])
        self.assertEqual(len(page.rejected), 2)
        for name in ("delete", "save"):
            with self.assertRaisesRegex(ViewerError, "列挙されていない"):
                page.request(name, {})
        self.assertEqual(page.call_count, 0)

    def test_only_one_read_only_tool(self):
        script = TOOL + TOOL.replace(b"greet", b"second")
        page = ready(b"<script>" + script + b"</script>")
        self.assertEqual([t["name"] for t in page.enumerate_tools()], ["greet"])
        self.assertTrue(any("一つに限" in reason for reason in page.rejected))

    def test_limits(self):
        page = ready()
        page.enumerate_tools()
        with self.assertRaisesRegex(ViewerError, "4 KiB"):
            page.request("greet", {"name": "x" * 4096})
        self.assertEqual(page.call_count, 0)
        long_name = b"x" * 129
        script = TOOL.replace(b"greet", long_name)
        page = ready(b"<script>" + script + b"</script>")
        self.assertEqual(page.enumerate_tools(), [])
        self.assertTrue(any("128バイト" in reason for reason in page.rejected))
        with self.assertRaisesRegex(ViewerError, "64 KiB"):
            Page(ORIGIN, b" " * (MAX_BYTES + 1))

    def test_result_limit(self):
        script = TOOL.replace(
            b'return "hello " + args.name;',
            b'var s = ""; for (var i = 0; i < 16385; i++) s += "x"; return s;')
        page = ready(b"<script>" + script + b"</script>")
        page.enumerate_tools()
        page.request("greet", {"name": "ann"})
        with self.assertRaisesRegex(ViewerError, "16 KiB"):
            page.allow_once()

    def test_time_and_memory_limits(self):
        script = TOOL.replace(b'return "hello " + args.name;',
                              b'for (;;) {}')
        page = ready(b"<script>" + script + b"</script>")
        page.enumerate_tools()
        page.request("greet", {"name": "ann"})
        with self.assertRaisesRegex(ViewerError, "2秒"):
            page.allow_once()
        # 上限で止めた後も別の文書を開ける。
        self.assertEqual(layout(b"<p>next</p>", 100)[0]["text"], "next")
        script = TOOL.replace(
            b'return "hello " + args.name;',
            b'try { new ArrayBuffer(268435456); } catch (e) {} return "ok";')
        page = ready(b"<script>" + script + b"</script>")
        page.enumerate_tools()
        page.request("greet", {"name": "ann"})
        with self.assertRaisesRegex(ViewerError, "256 MiB"):
            page.allow_once()

    def test_mixed_content_and_disabled(self):
        page = ready(PAGE + b'<img src="http://example.org/x">')
        with self.assertRaisesRegex(ViewerError, "混在"):
            page.enumerate_tools()
        page = Page(ORIGIN, PAGE)
        with patch("webmcp.sys.platform", "unsupported"):
            with self.assertRaisesRegex(ViewerError, "無効化"):
                page.allow_page_execution()
        page = ready()
        with patch("webmcp.subprocess.run") as worker:
            worker.return_value.returncode = 4
            with self.assertRaisesRegex(ViewerError, "無効化"):
                page.enumerate_tools()

    def test_no_host_bindings(self):
        script = b"""
        if (typeof require !== "undefined" || typeof process !== "undefined" ||
            typeof fetch !== "undefined" || typeof readFile !== "undefined") {
            throw Error();
        }
        """ + TOOL
        page = ready(b"<script>" + script + b"</script>")
        self.assertEqual([t["name"] for t in page.enumerate_tools()], ["greet"])


if __name__ == "__main__":
    unittest.main()
