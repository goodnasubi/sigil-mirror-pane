"""段6ah。セレクター照合と装飾後の本文操作。"""

import unittest
from unittest.mock import Mock

import test_stage6h
from kagami import MAX_BYTES, layout
from viewer import document_text, find_matches


class SelectorTests(unittest.TestCase):
    def colors(self, page, expected):
        for k in (1, 2):
            rows = layout(page, 320*k, 100*k)
            self.assertEqual([r["color"] for r in rows], expected)

    def test_cascade(self):
        self.colors(b"""<style>
            #a.x{color:red} p#a{color:blue} #b{color:green} #c{color:red}
            main p.x.x.x{color:orange} p.x{color:navy}
            .x{color:blue} [data-x]{color:lime} p{color:gray}
            #unused, p{color:purple}
            </style><main><p id=a class=x>A</p><p id=b class=x>B</p>
            <p id=c class=x style="color:teal">C</p></main>
            <p class=x>D</p><div class=x data-x>E</div><p>F</p>""",
                    ["#ff0000", "#008000", "#008080", "#000080", "#00ff00", "#800080"])

    def test_structure(self):
        self.colors(b"""<div id=m class=x data-a><section><section><p>A</p></section>
            <p>B</p></section><p>C</p></div><section><p>D</p></section>
            <style>div.x#m[data-a] > section p{color:red}
            div.x#m[data-a]>section>p{color:blue}
            div#M p{color:orange} #m > p{color:green}</style>""",
                    ["#ff0000", "#0000ff", "#008000", "#000000"])

    def test_ancestor_alternatives(self):
        self.colors(b"""<style>main > div p{color:red} main > div > p{color:blue}</style>
            <main><div><div><p>A</p></div><p>B</p></div></main><p>C</p>""",
                    ["#ff0000", "#0000ff", "#000000"])

    def test_attributes(self):
        invalid = b''.join(b'[type' + op + b'=text]{display:none}' for op in
                           (b'!', b'?', b'=='))
        self.colors(b"""<style>[disabled]{color:red} [TYPE="text"]{color:blue}
            [type = other], [data-v='a, > b']{color:lime}""" + invalid + b"""</style>
            <p disabled>A</p><p type=text>B</p><p type=other>C</p>
            <p data-v="a, > b">D</p><p type=Text>E</p>""",
                    ["#ff0000", "#0000ff", "#00ff00", "#00ff00", "#000000"])

    def test_many(self):
        page = (b'<style>' + b'div ' * 1500 + b'p{color:red}' +
                b''.join(b'div .c%d{color:blue}' % i for i in range(1200)) +
                b'</style>' + b'<div>' * 5000 + b'<p>A</p>')
        self.assertLessEqual(len(page), MAX_BYTES)
        self.colors(page, ["#ff0000"])


class ViewerTests(unittest.TestCase):
    setUp = test_stage6h.FragmentTests.setUp

    def test_body(self):
        self.check_body(b'#m > h2, #m a[href]', b'#m [data-off]', b'main>section.hide')

    def test_stage6ai_body(self):
        self.check_body(br'#m > h2, h2 + a[href^="\23 "]', b'h2 ~ *[data-off]',
                        br'main>section.h\69 de')

    def test_stage6aj_body(self):
        self.check_body(b'head+body>main>h2, html>body #m a', b'body [data-off]',
                        b'head~body section.hide', b'<head></head><meta>')

    def check_body(self, decorated, removed, invisible, prefix=b''):
        v = self.view
        v.directory, v.fragment = [], ""
        v.copy_status = Mock()
        hidden = b'<h2><a href="bad">X</a></h2>'
        v.data = (prefix + b'<style>' + decorated + b'{padding:3px;border:1px solid red}' +
                  removed + b'{display:none}' + invisible + b'{visibility:hidden}</style>'
                  b'<main id=m><h2>A</h2><a href="#end">BC</a><p id=end>D</p>' +
                  b''.join(b'<section ' + attr + b'>' + hidden + b'</section>' for attr in
                           (b'hidden', b'data-off', b'class=hide')) +
                  b'<details><summary>S</summary>' + hidden + b'</details></main>')
        for k in (1, 2):
            v.width = 320*k
            v.zoom.get.return_value = 100*k
            v.reflow()
            self.assertEqual(v.list_entries("見出し"), [("h2  A", 4*k)])
            self.assertEqual(v.list_entries("リンク"), [("BC → #end", 38*k)])
            self.assertEqual(document_text(v.rows), "A\nBC\nD\nS")
            self.assertEqual(len(list(find_matches(v.rows, "BC"))), 1)
            v.copy_document()
            v.root.clipboard_append.assert_called_with("A\nBC\nD\nS")
            v.selection.anchor, v.selection.cursor = 2, 4
            v.copy_body(None)
            v.root.clipboard_append.assert_called_with("BC")
            v.canvas.canvasy.return_value = 0
            v.canvas.winfo_height.return_value = 200
            v.select_link(1)
            self.assertEqual(v.selected_link, 0)
            v.canvas.yview.return_value = (0, 1)
            item = next(item for item, target in v.canvas_links.items() if target == 0)
            v.canvas.find_withtag.return_value = (item,)
            v.click(None)
            self.assertEqual(v.fragment, "#end")
