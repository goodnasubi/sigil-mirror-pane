"""段6ag。総称書体と非表示の背景を両倍率で確認する。"""

import unittest

from kagami import layout
from viewer import document_text, find_matches


class InheritanceTests(unittest.TestCase):
    def test_family(self):
        css = b'<style>html{font-family:serif}.root{font-family:sans-serif}</style>'
        for root, body, family in (
                (b'', b'', 'serif'),
                (b'<html>', b'<body>', 'serif'),
                (b'<html class="root">', b'<body>', 'sans-serif'),
                (b'<html class="root" style="font-family:monospace">', b'<body>', 'monospace'),
                (b'<html style="font-family:monospace">', b'<body style="font-family:serif">', 'serif')):
            page = (root + css + body + b'<p>A</p><p><code>B</code></p><p><kbd>C</kbd></p><p><samp>D</samp></p>'
                    b'<p><var>E</var></p><pre>F</pre><p><code style="font-family:sans-serif">G</code></p>')
            for k in (1, 2):
                with self.subTest(root=root, body=body, zoom=k):
                    rows = layout(page, 320*k, 100*k)
                    self.assertEqual([r["text"] for r in rows], list("ABCDEFG"))
                    self.assertEqual([r.get("family") for r in rows],
                                     [family] + [None]*5 + ["sans-serif"])
                    for row in rows[1:6]:
                        self.assertEqual(row["code"], [True])

    def test_hidden_background(self):
        page = (b'<div style="visibility:hidden;background-color:red;margin:3px;'
                b'padding:4px;border:2px solid"><span style="visibility:visible">A</span>'
                b'<span style="visibility:visible;background-color:blue">B</span></div>'
                b'<p>C</p>')
        for k in (1, 2):
            rows = layout(page, 320*k, 100*k)
            a, b, c = rows
            self.assertNotIn("background", a)
            self.assertEqual(b["background"], "#0000ff")
            self.assertEqual((a["x"], a["y"], c["y"]), (9*k, 9*k, 38*k))
            self.assertFalse(any("borders" in r for r in rows))
            self.assertEqual(document_text(rows), "AB\nC")
            self.assertEqual(len(list(find_matches(rows, "AB"))), 1)
