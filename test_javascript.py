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

    def test_script_types_and_sources(self):
        for kind in (b"", b" Text/JavaScript ", b"application/javascript"):
            page = Page(DOM + b'<script type="' + kind + b'">' + ADD + b'</script>')
            page.allow()
            self.assertEqual(page.click(), 1)
        for kind in (b"application/json", b"application/ld+json", b"module",
                     b"text/javascript;charset=utf-8", b"unknown"):
            tag = b'<script type="' + kind + b'"'
            ignored = tag + b'>throw Error()</script>' + tag + b' src="data"></script>'
            page = Page(DOM + ignored + EXTERNAL, [ADD])
            page.allow()
            self.assertEqual(page.click(), 1)
        for src in (b'src', b'src=""', b'src="  "'):
            page = Page(PAGE + b'<script ' + src + b'>throw Error()</script>')
            page.allow()
            self.assertEqual(page.click(), 1)

    def test_inert_and_nonvoid_script(self):
        for container in (b"textarea", b"template"):
            page = Page(PAGE + b"<" + container + b">" + EXTERNAL +
                        b"<script>throw Error()</script></" + container + b">")
            page.allow()
            self.assertEqual(page.click(), 1)
        # 最初の </script> までは外部 script の本文。次の要素は評価する。
        page = Page(DOM + b'<script src="a"/><script>throw Error()</script>'
                    b'<script>' + ADD + b'</script>', [b""])
        page.allow()
        self.assertEqual(page.click(), 1)

    def test_source_count_and_non_numeric(self):
        for sources in ([], [ADD, ADD]):
            page = Page(DOM + EXTERNAL, sources)
            page.allow()
            with self.assertRaisesRegex(ViewerError, "外部"):
                page.click()
            self.assertEqual(page.click(), 0)
        self.check_failure(ADD.replace(b"String(Number(count.textContent) + 1)", b"'abc'"),
                           "対象外")

    def test_missing_library(self):
        import javascript
        with patch("javascript.engine", side_effect=OSError):
            self.assertEqual(javascript.main(), 4)
        page = Page(PAGE)
        page.allow()
        with patch("javascript.subprocess.run") as worker:
            worker.return_value.returncode = 4
            with self.assertRaisesRegex(ViewerError, "無効化"):
                page.click()
            self.assertEqual(page.click(), 0)
            worker.assert_called_once()
