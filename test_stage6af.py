"""段6af。隔離配置後の行と枠を両倍率で確認する。"""

import unittest

from kagami import layout
from viewer import document_text, find_matches


class LayoutTests(unittest.TestCase):
    def pages(self, html):
        for k in (1, 2):
            yield k, layout(html, 320*k, 100*k)

    def test_inline(self):
        for k, rows in self.pages(
                b'<p>A<span style="margin:8px;padding:3px;border:2px solid">B</span>C</p><p>D</p>'):
            a, b, c, d = rows
            self.assertEqual([r["y"] for r in rows], [0, 0, 0, 20*k])
            self.assertFalse(any("dy" in r for r in rows))
            self.assertEqual((b["x"], c["x"]), (29*k, 58*k))
            self.assertEqual(b["borders"][0][:4], [24*k, -5*k, 50*k, 25*k])
            self.assertEqual(document_text(rows), "ABC\nD")
            self.assertEqual(len(list(find_matches(rows, "ABC"))), 1)

    def test_visibility(self):
        for k, rows in self.pages(
                b'<style>div{visibility:hidden;margin:3px;padding:4px;border:2px solid}</style>'
                b'<div hidden>X</div><div style="display:none">X</div>'
                b'<div>H</div><div><span style="visibility:visible">A</span></div><p>B</p>'):
            a, b = rows
            self.assertEqual(document_text(rows), "A\nB")
            self.assertEqual((a["x"], a["y"], b["y"]), (9*k, 47*k, 76*k))
            self.assertNotIn("borders", a)

    def test_transparent(self):
        for k, rows in self.pages(
                b'<p style="border:2px solid transparent">A</p>'
                b'<p style="border:2px solid red;border-color:transparent">B</p>'
                b'<p style="border:2px solid transparent;border-left-color:red">C</p>'):
            a, b, c = rows
            self.assertEqual([r["x"] for r in rows], [2*k]*3)
            self.assertEqual([r["y"] for r in rows], [2*k, 26*k, 50*k])
            self.assertNotIn("borders", a)
            self.assertNotIn("borders", b)
            self.assertEqual(c["borders"][0][-1], [[3, 2*k, "solid", "#ff0000"]])

    def test_empty_section(self):
        empty = b'<section style="padding:5px;border:solid"><table></table></section>'
        for prefix in (b"", b"<p>A</p>"):
            for k, rows in self.pages(prefix + empty + b"<p>B</p>"):
                self.assertEqual(rows[-1]["y"], 20*k if prefix else 0)
                self.assertNotIn("borders", rows[-1])

    def test_family(self):
        for k, rows in self.pages(
                b'<body style="font-family:serif"><p>A<code>B</code></p><pre>C</pre>'
                b'<p><var>D</var><var style="font-family:sans-serif">E</var>'
                b'<code style="font-family:serif">F</code></p></body>'):
            self.assertEqual([r["text"] for r in rows], list("ABCDEF"))
            self.assertEqual([r.get("family") for r in rows],
                             ["serif", None, None, None, "sans-serif", "serif"])
            for row in rows[1:4]:
                self.assertEqual(row["code"], [True])
