import os
import tkinter as tk
import unittest
from unittest.mock import patch

from test_viewer import collect_tk
from viewer import Viewer


PAGE = b"""<h1>WebMCP</h1><script>
var marker = "secret";
navigator.modelContext.registerTool({
    name: "greet", description: "greeting",
    annotations: {readOnlyHint: true},
    execute: function (args) { return "hello " + args.name; }});
navigator.modelContext.registerTool({
    name: "delete", annotations: {readOnlyHint: false},
    execute: function () { return "deleted"; }});
</script>"""

OTHER = b"""<h1>Other</h1><script>
navigator.modelContext.registerTool({
    name: "check", annotations: {readOnlyHint: true},
    execute: function () {
        if (typeof marker !== "undefined" ||
            typeof localStorage !== "undefined" ||
            typeof sessionStorage !== "undefined" ||
            typeof indexedDB !== "undefined" ||
            document.cookie !== undefined ||
            document.getElementById("private")) return "leaked";
        return "isolated";
    }});
</script>"""


@unittest.skipUnless(os.environ.get("DISPLAY"), "X ディスプレイが必要")
class WebMcpViewerTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.addCleanup(collect_tk, self)
        self.addCleanup(self.root.destroy)
        self.view = Viewer(self.root)
        self.root.geometry("800x500")
        self.root.update()
        if self.view.open_button.instate(["disabled"]):
            self.skipTest(self.view.message["text"])

    def open(self, url, data):
        with patch("viewer.fetch", return_value=(url, data)):
            self.view.address.set(url)
            self.view.go.invoke()
        self.root.update()

    def enumerate(self):
        self.view.webmcp_toggle.invoke()
        self.view.webmcp_enumerate.invoke()
        self.root.update()

    def test_permission_screen_allow_and_deny(self):
        v = self.view
        self.open("https://a.example/", PAGE)
        self.assertTrue(v.webmcp_panel.winfo_ismapped())
        # ページ実行許可なしでは列挙も呼出もできない。
        v.webmcp_enumerate.invoke()
        self.assertIn("実行が許可", v.webmcp_status["text"])
        self.assertEqual(v.webmcp_page.call_count, 0)
        self.enumerate()
        self.assertIn("操作: greet", v.webmcp_status["text"])
        self.assertIn("delete: 読み取り専用でないため列挙しません",
                      v.webmcp_status["text"])
        self.assertEqual(v.webmcp_page.call_count, 0)
        # 要求では許可画面の内容を示すだけで、まだ呼ばない。
        v.webmcp_args.set('{"name": "ann"}')
        v.webmcp_request.invoke()
        for text in ("提供元: https://a.example/", "操作: greet",
                     '"name": "ann"', "結果の送付先: 閲覧器の利用者画面"):
            self.assertIn(text, v.webmcp_status["text"])
        self.assertEqual(v.webmcp_page.call_count, 0)
        # 再列挙で保留中の要求と許可・拒否ボタンは無効になる。
        v.webmcp_enumerate.invoke()
        self.assertIn("操作: greet", v.webmcp_status["text"])
        self.assertTrue(v.webmcp_allow.instate(["disabled"]))
        self.assertTrue(v.webmcp_deny.instate(["disabled"]))
        v.webmcp_allow.invoke()
        self.assertEqual(v.webmcp_page.call_count, 0)
        # 拒否では呼出回数が増えない。
        v.webmcp_request.invoke()
        v.webmcp_deny.invoke()
        self.assertIn("拒否しました", v.webmcp_status["text"])
        self.assertTrue(v.webmcp_allow.instate(["disabled"]))
        self.assertEqual(v.webmcp_page.call_count, 0)
        # 一回許可でだけ結果が返る。
        v.webmcp_request.invoke()
        v.webmcp_allow.invoke()
        self.assertEqual(v.webmcp_result["text"], "結果: hello ann")
        self.assertEqual(v.webmcp_page.call_count, 1)
        self.assertTrue(v.webmcp_allow.instate(["disabled"]))

    def test_navigation_discards_permission_and_isolates_origin(self):
        v = self.view
        self.open("https://a.example/", PAGE + b'<p id="private">A</p>')
        self.enumerate()
        v.webmcp_args.set('{"name": "ann"}')
        v.webmcp_request.invoke()
        # 遷移で未使用の一回許可は破棄され、結果も消える。
        self.open("https://b.example/", OTHER)
        self.assertFalse(v.webmcp_permission.get())
        self.assertTrue(v.webmcp_allow.instate(["disabled"]))
        self.assertEqual(v.webmcp_result["text"], "")
        self.assertEqual(v.webmcp_page.call_count, 0)
        # 別オリジンから元の文書・保存状態は読めない。
        self.enumerate()
        v.webmcp_args.set("{}")
        v.webmcp_request.invoke()
        v.webmcp_allow.invoke()
        self.assertEqual(v.webmcp_result["text"], "結果: isolated")
        # 戻る操作でも許可と結果は破棄される。
        v.back_button.invoke()
        self.root.update()
        self.assertFalse(v.webmcp_permission.get())
        self.assertEqual(v.webmcp_result["text"], "")
        self.assertEqual(v.webmcp_page.call_count, 0)


if __name__ == "__main__":
    unittest.main()
