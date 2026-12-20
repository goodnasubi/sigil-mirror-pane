"""段6ae。余白・枠・書体と本文操作。"""

import unittest
from unittest.mock import Mock

import test_stage6h
from kagami import DEFAULT_STYLE, MAX_BYTES, Stylesheet, layout
from viewer import document_text, find_matches


class BoxTests(unittest.TestCase):
    def test_cascade(self):
        page = b"""<style>section{margin:8px;padding:2px 4px 6px}
            .box{margin:1px 2px 3px 4px;border:2px dashed red}
            section.box{padding-left:8px;border-right:none}</style>
            <section class="box" style="margin-left:5px;border-bottom-color:#abc">
            <p>A</p><p>B</p></section><p>C</p>"""
        for k in (1, 2):
            a, b, c = layout(page, 160*k, 100*k)
            self.assertEqual((a["x"], a["y"], b["y"], c["y"]), (15*k, 5*k, 25*k, 64*k))
            left, top, right, bottom, lines = a["borders"][0]
            self.assertEqual((left, top, right, bottom), (5*k, k, 158*k, 53*k))
            self.assertEqual(lines, [[0, 2*k, "dashed", "#ff0000"],
                                     [2, 2*k, "dashed", "#aabbcc"],
                                     [3, 2*k, "dashed", "#ff0000"]])

    def test_invalid_and_reset(self):
        plain = layout(b'<p>A</p>', 160)
        for css in (b'border:none', b'border:0 solid red', b'border-width:0',
                    b'border-style:none'):
            self.assertEqual(layout(b'<p style="border:solid;' + css + b'">A</p>', 160), plain)
        self.assertEqual(layout(b'<p style="margin:1px bogus;padding:-2px;border:bad solid;'
                                b'font-family:unknown">A</p>', 160), plain)

    def test_code_family(self):
        css = Stylesheet()
        css.add("body{font-family:sans-serif}")
        body = css.resolve("body", {}, DEFAULT_STYLE)
        self.assertEqual(body.family, "sans-serif")
        for tag in ("code", "pre", "kbd", "samp"):
            with self.subTest(tag=tag):
                self.assertEqual(css.resolve(tag, {}, body).family, "monospace")
                attrs = {"style": "font-family:serif"}
                self.assertEqual(css.resolve(tag, attrs, body).family, "serif")

    def test_table_and_inline(self):
        page = b'<table><tr><td style="padding:3px;border:2px solid">A</td><td>B</td></tr></table>'
        for k in (1, 2):
            rows = layout(page, 160*k, 100*k)
            self.assertEqual(rows[0]["x"], 5*k)
            self.assertEqual(document_text(rows), "A│B")
            rows = layout(b'<p>A<span style="padding:2px;border:1px dotted">BC</span>D</p>',
                          160*k, 100*k)
            self.assertEqual([r["x"] for r in rows], [0, 19*k, 54*k])
            self.assertEqual(len(list(find_matches(rows, "ABCD"))), 1)
            self.assertEqual(document_text(rows), "ABCD")

    def test_inline_wrap(self):
        page = (b'<p><a href="#x" style="margin-right:2px;padding-left:3px;'
                b'border-left:1px solid green">ABCDE</a></p>')
        for k in (1, 2):
            links = []
            rows = layout(page, 48*k, 100*k, links=links)
            self.assertEqual(links, ["#x"])
            self.assertEqual([r["text"] for r in rows], ["AB", "CD", "E"])
            for row in rows:
                self.assertEqual(row["x"], 4*k)
                self.assertEqual(row["borders"][0][-1], [[3, k, "solid", "#008000"]])
                self.assertEqual(row["links"], [0]*len(row["text"]))

    def test_deep(self):
        css = b'<style>div{margin:' + b'9'*5000 + b'px;padding:999px;border:solid}</style>'
        page = css + b'<div>'*((MAX_BYTES-len(css)-1)//5) + b'A'
        for k in (1, 2):
            row, = layout(page.ljust(MAX_BYTES), 96*k, 100*k)
            self.assertLessEqual(row["x"] + row["size"], 96*k)
            self.assertEqual(row["y"], 8*67*k)
            self.assertEqual(len(row["borders"]), 8)


class ViewerTests(unittest.TestCase):
    setUp = test_stage6h.FragmentTests.setUp

    def test_body(self):
        v = self.view
        v.directory, v.fragment = [], ""
        v.copy_status = Mock()
        v.code_family = "Fixed"
        hidden = b'<h2 style="border:solid"><a href="bad">X</a></h2>'
        v.data = (b'<main style="font-family:Local,serif;padding:3px;border:1px dotted blue">'
                  b'<h2>A</h2><a href="#end" style="font-family:monospace">BC</a>'
                  b'<p id="end" style="font-family:sans-serif">D</p>' +
                  b''.join(b'<section ' + attr + b'>' + hidden + b'</section>' for attr in
                           (b'hidden', b'style="display:none"', b'style="visibility:hidden"')) +
                  b'<details><summary>S</summary>' + hidden + b'</details></main>')
        for k in (1, 2):
            v.width = 320*k
            v.zoom.get.return_value = 100*k
            v.reflow()
            self.assertEqual(v.list_entries("見出し"), [("h2  A", 4*k)])
            self.assertEqual(v.list_entries("リンク"), [("BC → #end", 34*k)])
            faces = {c.kwargs["text"]: c.kwargs["font"][0]
                     for c in v.canvas.create_text.call_args_list}
            self.assertEqual((faces["A"], faces["B"], faces["D"]),
                             ("Noto Serif CJK JP", "Fixed", "Noto Sans CJK JP"))
            self.assertTrue(any(c.kwargs.get("dash") == (k, k)
                                for c in v.canvas.create_line.call_args_list))
            self.assertFalse(list(find_matches(v.rows, "X")))
            self.assertEqual(len(list(find_matches(v.rows, "BC"))), 1)
            v.copy_document()
            v.root.clipboard_append.assert_called_with("A\nBC\nD\nS")
            v.selection.anchor, v.selection.cursor = 2, 6
            v.copy_body(None)
            v.root.clipboard_append.assert_called_with("BC\nD")
            v.canvas.canvasy.return_value = 0
            v.canvas.winfo_height.return_value = 200
            v.select_link(1)
            self.assertEqual(v.selected_link, 0)
            v.canvas.yview.return_value = (0, 1)
            item = next(item for item, target in v.canvas_links.items() if target == 0)
            v.canvas.find_withtag.return_value = (item,)
            v.click(None)
            self.assertEqual(v.fragment, "#end")
