"""段6x。引用とコードの表示、本文と操作の独立性。"""

import os
import unittest

import test_viewer
from kagami import layout
from viewer import document_text


class QuoteTests(unittest.TestCase):
    def test_blocks(self):
        html = b"""<blockquote><h2>H</h2><p>P</p><ul><li>L</li></ul>
            <blockquote>N</blockquote><table><tr><td>A</td><td>B</td></tr></table>
            </blockquote><p>Z</p>"""
        for scale in (1, 2):
            rows = layout(html, 320 * scale, 100 * scale)
            self.assertEqual([(r["text"], r["x"]) for r in rows],
                             [(t, x * scale) for t, x in [
                                 ("H", 16), ("P", 16), ("・L", 16), ("N", 32),
                                 ("A", 16), ("B", 48), ("│", 32), ("Z", 0)]])
            self.assertEqual(rows[0]["quotes"], [[0, 0, 30 * scale, 2 * scale]])
            self.assertNotIn("quotes", rows[-1])
            narrow = layout(b"<blockquote>" * 50 + b"abc", 48 * scale, 100 * scale)
            self.assertEqual([(r["x"], r["text"]) for r in narrow],
                             [(16 * scale, "ab"), (16 * scale, "c")])

    def test_pre(self):
        rows = layout(b"<pre>  a\n<code>b  cd</code></pre><p>x<code>y</code></p>", 64)
        self.assertEqual(document_text(rows), "  a\nb  c\nd\nxy")
        self.assertTrue(all(all(r["code"]) for r in rows[:-1]))
        self.assertEqual(rows[-1]["code"], [False, True])


@unittest.skipUnless(os.environ.get("DISPLAY"), "X ディスプレイが必要")
class CanvasTests(unittest.TestCase):
    setUp = test_viewer.CanvasTests.setUp

    def test_interaction(self):
        self.path.write_bytes(b"""<blockquote hidden><h1><a href="bad">hidden</a></h1></blockquote>
            <pre style="display:none">none</pre>
            <blockquote style="color:red"><h2>a<code><a href="next">bc</a></code></h2></blockquote><code style="visibility:hidden">secret</code>""")
        v, c = self.view, self.canvas
        v.load(self.path)
        for scale in (1, 2):
            v.zoom.set(100 * scale)
            v.reflow()
            line, = c.find_withtag("quote")
            self.assertEqual(c.coords(line), [0, 0, 2 * scale, 30 * scale])
            self.assertEqual(v.list_entries("見出し"), [("h2  abc", 0)])
            self.assertEqual(v.list_entries("リンク"), [("bc → next", 0)])
            v.copy_document()
            self.assertEqual(self.root.clipboard_get(), "abc")
            v.select_link(1)
            v.find_query.set("abc")
            v.find(1)
            match, = c.find_withtag("match")
            focus, = c.find_withtag("link_focus")
            self.assertEqual(c.coords(match), [16 * scale, 0, 88 * scale, 30 * scale])
            sel = v.selection
            sel.move(c, sel.position(40 * scale, 0))
            sel.move(c, sel.position(88 * scale, 0))
            v.copy_body(None)
            self.assertEqual(self.root.clipboard_get(), "bc")
            items = c.find_all()
            self.assertEqual(len(v.canvas_links), 2)
            for i, item in enumerate(v.canvas_links, 1):
                face = c.itemcget(item, "font")
                self.assertIn("underline", face)
                if v.code_family:
                    self.assertIn(v.code_family, face)
                layers = [line, match, sel.marks[i], item, focus]
                self.assertEqual(sorted(layers, key=items.index), layers)

    def test_fallback_and_css(self):
        self.view.code_family = None
        self.path.write_bytes(b"""<blockquote style="color:red"><code>x</code>
            <pre style="background-color:#123;font-size:20px">y</pre></blockquote>""")
        self.view.load(self.path)
        self.assertEqual([r["color"] for r in self.view.rows], ["#ff0000"] * 2)
        self.assertEqual(self.view.rows[-1]["size"], 20)
        backgrounds = self.canvas.find_withtag("background")
        self.assertEqual([self.canvas.itemcget(i, "fill") for i in backgrounds],
                         ["#e8eef5", "#112233"])
