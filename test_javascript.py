import unittest
from unittest.mock import patch

from javascript import Page
from kagami import MAX_BYTES, ViewerError, layout


DOM = b'<button id="add">+</button><span id="count">0</span>'
ADD = b"""
var count = document.getElementById('count');
document.getElementById('add').onclick = function () {
    count.textContent = String(Number(count.textContent) + 1);
};
"""
PAGE = DOM + b"<script>" + ADD + b"</script>"
EXTERNAL = b'<script src="https://example.org/add.js"></script>'


class JavascriptTests(unittest.TestCase):
    def test_permission(self):
        page = Page(PAGE)
        for action in (lambda: None, page.reload, lambda: page.navigate(PAGE + b" ")):
            action()
            with patch("javascript.subprocess.run") as worker:
                self.assertEqual(page.click(), 0)
                worker.assert_not_called()
            page.allow()
            self.assertEqual(page.click(), 1)
            self.assertEqual(page.click(), 2)

    def check_failure(self, script, reason):
        page = Page(DOM + b"<script>" + script + b"</script>")
        page.allow()
        with self.assertRaisesRegex(ViewerError, reason):
            page.click()
        self.assertEqual(page.click(), 0)
        return page

    def test_time_limit(self):
        for script in (b"while (true) {}",
                       b"document.getElementById('add').onclick=function(){for(;;){}}"):
            page = self.check_failure(script, "2秒")
            self.assertEqual(layout(b"<p>next</p>", 100)[0]["text"], "next")
            page.navigate(PAGE)
            page.allow()
            self.assertEqual(page.click(), 1)

    def test_memory_limit(self):
        self.check_failure(b"try {new ArrayBuffer(134217728)} catch(e) {}" + ADD,
                           "128 MiB")

    def test_imports(self):
        for script in (b'import x from "x";', b'import("x");', b'require("x");'):
            self.check_failure(script + ADD, "インポートは禁止")

    def test_no_host_bindings(self):
        page = Page(DOM + b"""<script>
            if (typeof require !== "undefined" || typeof process !== "undefined" ||
                typeof fetch !== "undefined" || typeof readFile !== "undefined" ||
                typeof print !== "undefined") throw Error();
            </script>""" + EXTERNAL, [ADD])
        page.allow()
        self.assertEqual(page.click(), 1)

    def test_limits(self):
        page = Page(PAGE.ljust(MAX_BYTES))
        page.allow()
        self.assertEqual(page.click(), 1)
        with self.assertRaisesRegex(ViewerError, "64 KiB"):
            page.navigate(b" " * (MAX_BYTES + 1))
        self.assertEqual(page.click(), 0)
        doc = PAGE + EXTERNAL + EXTERNAL
        padding = b" " * (MAX_BYTES - len(ADD) - 1)
        page.navigate(doc, [padding, b" "])
        page.allow()
        self.assertEqual(page.click(), 1)
        page.navigate(doc, [padding, b"  "])
        page.allow()
        with self.assertRaisesRegex(ViewerError, "JS.*64 KiB"):
            page.click()

    def test_mixed_content(self):
        page = Page(PAGE + b'<img src="http://example.org/x">')
        page.allow()
        with self.assertRaisesRegex(ViewerError, "混在"):
            page.click()

    def test_disabled(self):
        page = Page(PAGE)
        with patch("javascript.sys.platform", "unsupported"):
            with self.assertRaisesRegex(ViewerError, "無効化"):
                page.allow()
        self.assertEqual(page.click(), 0)
