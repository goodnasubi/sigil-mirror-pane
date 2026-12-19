"""段6av　疑似要素の生成文字と本文の一致。"""

import unittest
from unittest.mock import Mock

import test_stage6h
from kagami import MAX_BYTES, MAX_VAR_LENGTH, layout, selectors
from viewer import document_text, find_matches


def render(css, html="<p>X", zoom=100):
    return layout(f"<style>{css}</style>{html}".encode(), 800, zoom)


class GeneratedTests(unittest.TestCase):
    def test_content(self):
        css = r"""div > p:first-child::BEFORE{content:'A' "\42 " attr(DATA-id) attr(missing)}
                  p:after{content:'\21 ' "\""}"""
        rows = render(css, '<div><p data-id="cD">X<span>y</span>')
        self.assertEqual(document_text(rows), 'ABcDXy!"')
        self.assertEqual(document_text(render('p:before{content:";{}"}p::after{content:"Z"}')),
                         ";{}XZ")

    def test_table_generated_content(self):
        html = """<table><caption>C</caption>
                  <thead><tr><th>H</th></tr></thead>
                  <tbody><tr><td>X</td></tr></tbody>
                  <tfoot><tr><td>F</td></tr></tfoot></table>"""
        css = "table::before,table *::before{content:'['}table::after,table *::after{content:']'}"
        rows = render(css, html)
        self.assertEqual(document_text(rows), "[C]\n[H]\n[X]\n[F]")
        self.assertEqual(len(list(find_matches(rows, "["))), 4)

    def test_invalid(self):
        for invalid in ("url(x)", "counter(n)", "attr(a b)", "attr(", "'unclosed", "none 'Y'", "42"):
            with self.subTest(invalid=invalid):
                css = 'p:before{content:"A";content:' + invalid + ';color:red}p:after{content:"B"}'
                rows = render(css)
                self.assertEqual(document_text(rows), "AXB")
                self.assertEqual(rows[0]["color"], "#ff0000")
        for value in ("none", "normal"):
            self.assertEqual(document_text(render(
                'p:before{content:"A";content:' + value + '}p:after{color:red}')), "X")

    def test_selectors(self):
        self.assertEqual(selectors("p.x:before")[0][0], (0, 1, 2))
        css = """@media screen{@supports selector(p::before) and selector(p:after){
                 .x::before{content:"A"}p::before{content:"B"}
                 p:after{content:"C"}p::after{content:"D"}}}"""
        for invalid in ("p::before span", "p:after:before", "p::after.x", "p::first-line"):
            css += f'@supports selector({invalid}){{p{{display:none}}}} p,{invalid}{{display:none}}'
        self.assertEqual(document_text(render(css, '<p class=x>X')), "AXD")
        self.assertEqual(document_text(render(
            'span:empty:before{content:"A"} span+p:after{content:"B"}',
            '<span></span><p>X')), "A\nXB")

    def test_style(self):
        css = """p::before{content:var(--label);font-size:calc(10px + 10px);
                 display:block;margin-left:5px;background-color:blue;font-weight:bold}
                 p::after{content:'z';text-transform:uppercase;opacity:.5}"""
        for z in (1, 2):
            rows = render(css, """<p style="color:red;--label:'Ab'">X""", 100*z)
            self.assertEqual(document_text(rows), "Ab\nXZ")
            first = rows[0]
            self.assertEqual((first["x"], first["size"]), (5*z, 20*z))
            self.assertEqual((first["color"], first["background"]), ("#ff0000", "#0000ff"))
            self.assertTrue(first["bold"])
            self.assertNotEqual(rows[-1]["color"], "#ff0000")

    def test_hidden_and_replaced(self):
        css = """div>*::before,div>*:after{content:'!';visibility:visible}
                 .a:before{visibility:hidden}.a:after{display:none}"""
        html = """<div><span hidden>H</span><span style="visibility:hidden">H</span>
                  <span style="display:none">H</span><span class=a>X</span>
                  <img alt=A><br><input><hr><video></video><textarea>T</textarea></div>"""
        text = document_text(render(css, html))
        self.assertIn("X", text)
        self.assertNotIn("!", text)
        self.assertNotIn("H", text)

    def test_limits(self):
        rows = render('p:before{content:"' + 'A'*10000 + '"}', '<p>X</p>'*100)
        text = document_text(rows)
        self.assertEqual(text.count("A"), MAX_BYTES // 4)
        self.assertEqual(text.replace("\n", "").index("X"), MAX_VAR_LENGTH)
        self.assertEqual(text.count("X"), 100)


class ViewerTests(unittest.TestCase):
    setUp = test_stage6h.FragmentTests.setUp

    def test_viewer(self):
        v = self.view
        v.directory, v.fragment, v.copy_status = [], "", Mock()
        v.data = (b'<style>h2::before,a:before{content:"["}h2:after,a::after{content:"]"}</style>'
                  b'<h2>Head</h2><a href="#a">Go</a>')
        for z in (100, 200):
            v.width = 480
            v.zoom.get.return_value = z
            v.reflow()
            expected = "[Head]\n[Go]"
            self.assertEqual(document_text(v.rows), expected)
            self.assertEqual(len(list(find_matches(v.rows, "[Go]"))), 1)
            self.assertEqual([e[0] for e in v.list_entries("見出し")], ["h2  [Head]"])
            self.assertEqual([e[0] for e in v.list_entries("リンク")], ["[Go] → #a"])
            v.copy_document()
            v.root.clipboard_append.assert_called_with(expected)
            v.selection.anchor, v.selection.cursor = 7, len(expected)
            v.copy_body(None)
            v.root.clipboard_append.assert_called_with("[Go]")
