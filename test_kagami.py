import subprocess
import unittest
from unittest.mock import patch

import kagami
from kagami import layout, ViewerError


PAGE = """<style>h1 { color: #AA1122 } p {color:#234567;}</style>
<h1>鏡</h1><p>春夏<a href="next.html">秋冬</a></p><p>次</p>""".encode()


class LayoutTests(unittest.TestCase):
    def test_coordinates(self):
        self.assertEqual(layout(PAGE, 64), [
            dict(tag="h1", text="鏡", color="#aa1122", x=0, y=0, size=24),
            dict(tag="p", text="春夏秋冬", color="#234567", x=0, y=30, size=16),
            dict(tag="p", text="次", color="#234567", x=0, y=50, size=16),
        ])

    def test_wrap_and_zoom(self):
        for width, zoom, scale in [(32, 100, 1), (64, 200, 2)]:
            rows = layout(PAGE, width, zoom)
            self.assertEqual([r["text"] for r in rows], ["鏡", "春夏", "秋冬", "次"])
            self.assertEqual([r["y"] for r in rows], [0, 30*scale, 50*scale, 70*scale])
            self.assertEqual(rows[1]["size"], 16*scale)

    def test_css_subset(self):
        rows = layout(b"""<h6>H</h6><p style="color:#ff0000">A &amp; B</p>
            <style>h6{color:#112233} h6{color:#445566;color:red}
            .x{color:#bbbbbb} p{color:#fff;font-size:50px}</style>""", 200)
        self.assertEqual([(r["color"], r["size"], r["text"]) for r in rows],
                         [("#445566", 24, "H"), ("#000000", 16, "A & B")])

    def test_no_requests_or_script_changes(self):
        # socket を含む許可外の呼び出しはワーカーを終了させ、比較に失敗する。
        active = b"""<link rel="stylesheet" href="https://example.invalid/a.css">
        <img src="https://example.invalid/a.png" onerror="document.body.remove()">
        <script src="https://example.invalid/a.js"></script>
        <script>document.body.innerHTML = '<p>changed</p>'</script>"""
        self.assertEqual(layout(PAGE + active, 64), layout(PAGE, 64))

    def test_boundaries(self):
        self.assertEqual(kagami.HOST, ("linux", "Tk Canvas", "Noto Sans CJK JP"))
        self.assertEqual((kagami.SECONDS, kagami.MEMORY), (2, 134217728))
        self.assertEqual(layout(b" " * 65536, 1), [])
        with self.assertRaisesRegex(ViewerError, "64 KiB"):
            layout(b" " * 65537, 1)
        with self.assertRaisesRegex(ViewerError, "UTF-8"):
            layout(b"\xff", 1)
        with self.assertRaisesRegex(ViewerError, "拡大率"):
            layout(PAGE, 64, 150)

    def test_worker_failures(self):
        with patch("kagami.subprocess.run") as run:
            for code, reason in [(2, "128 MiB"), (4, "無効化")]:
                run.return_value.returncode = code
                with self.assertRaisesRegex(ViewerError, reason):
                    layout(PAGE, 64)
            run.side_effect = subprocess.TimeoutExpired("worker", 2)
            with self.assertRaisesRegex(ViewerError, "2秒"):
                layout(PAGE, 64)
            self.assertEqual(run.call_args.kwargs["timeout"], 2)
        self.assertEqual(len(layout(PAGE, 64)), 3)

    def test_memory_limit_in_child(self):
        probe = """
import os
from kagami import isolate
isolate()
try:
    bytearray(128 * 1024 * 1024)
except MemoryError:
    os._exit(0)
os._exit(1)
"""
        subprocess.run([kagami.sys.executable, "-B", "-c", probe], check=True,
                       capture_output=True, timeout=2)
