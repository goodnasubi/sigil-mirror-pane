"""段6ap。変数の勝敗、計算値の継承、展開上限と表示の一致。"""

import unittest
from unittest.mock import Mock

import test_stage6h
from kagami import MAX_VAR_DEPTH, MAX_VAR_LENGTH, layout
from viewer import document_text, find_matches


class VariableTests(unittest.TestCase):
    def colors(self, css, body='<p>A'):
        return [row['color'] for row in layout(f'<style>{css}</style>{body}'.encode(), 480)]

    def test_cascade(self):
        css = (':root#doc{--C:red;--c:blue;--色:var(--C)}body.page{--C:orange}'
               'p{color:var(--C)} #x{--C:blue} .a{--C:red}.a{--C:green}'
               'p:last-child{color:var(--色)}')
        page = ('<p>A</p><p class=a>B</p><p id=x class=a>C</p><p class=a style="--C:var(--c)">D</p>'
                '<p>E</p><html id=doc><body class=page>')
        self.assertEqual(self.colors(css, page),
                         ['#ffa500', '#008000', '#0000ff', '#0000ff', '#ff0000'])

    def test_shorthand(self):
        page = (b'<style>p{--w:2px;--c:red;border:var(--w) solid var(--c);'
                b'border-left-color:blue;font-family:var(--missing,unknown,serif)}</style><p>A')
        row = layout(page, 480)[0]
        self.assertEqual(row['family'], 'serif')
        lines = row['borders'][0][-1]
        self.assertEqual([line[1:] for line in lines],
                         [[2, 'solid', '#ff0000']]*3 + [[2, 'solid', '#0000ff']])

    def test_missing(self):
        css = ('body{color:green}p{color:red;display:none;color:var(--x);'
               'display:var(--x);font-size:21px}')
        row = layout(f'<style>{css}</style><p>A'.encode(), 480)[0]
        self.assertEqual((row['color'], row['size']), ('#008000', 21))

    def test_cycles(self):
        css = ('p{--a:var(--b,red);--b:var(--a);--c:var(--c);'
               '--d:var(--missing,var(--a,var(--c,blue)));color:var(--d)}')
        self.assertEqual(self.colors(css), ['#0000ff'])
        self.assertEqual(self.colors('p{--a:var(--a);color:var(--a)}'), ['#000000'])

    def test_malformed(self):
        for bad in ('var(x)', 'var(--)', 'var(--x', 'var(--x))', 'var(--x, var(bad))'):
            with self.subTest(bad=bad):
                css = 'p{color:red;color:' + bad + ';--ok:blue}'
                body = '<p>A</p><p style="color:var(--ok)">B</p>'
                self.assertEqual(self.colors(css, body), ['#ff0000', '#0000ff'])

    def test_limits(self):
        for depth in (MAX_VAR_DEPTH-1, MAX_VAR_DEPTH, MAX_VAR_DEPTH+1, 5000):
            value = 'var(--x,'*depth + 'red' + ')'*depth
            self.assertEqual(self.colors('p{color:var(--v);--v:' + value + '}'),
                             ["#ff0000" if depth < MAX_VAR_DEPTH else "#000000"])
        for length in (MAX_VAR_LENGTH, MAX_VAR_LENGTH+1):
            css = 'p{--x:' + '0'*(length-1) + '1;color:var(--x,red)}'
            self.assertEqual(self.colors(css), ['#ff0000' if length > MAX_VAR_LENGTH else '#000000'])
        css = '--x0:a;' + ''.join(f'--x{i}:var(--x{i-1})var(--x{i-1});' for i in range(1, 1000))
        self.assertEqual(self.colors('p{' + css + 'color:var(--x999,red)}'), ['#ff0000'])

    def test_repeated_chain(self):
        css = '--x0:red;' + ''.join(f'--x{i}:var(--x{i-1});' for i in range(1, 1500))
        page = f'<style>span{{{css}color:var(--x1499,blue)}}</style>' + '<span></span>'*2500 + '<span>A'
        self.assertEqual(layout(page.encode(), 480)[0]['color'], '#0000ff')

    def test_inline_only(self):
        page = (b'<div style="--c:green"><p style="color:var(--c)">A</p></div>'
                b'<p style="color:var(--c,blue)">B</p>')
        self.assertEqual([r['color'] for r in layout(page, 480)], ['#008000', '#0000ff'])

    def test_table(self):
        page = (b'<style>:root{--d:none}table{display:var(--d)}</style>'
                b'<table><p>X</p><td>Y</table><p>A</p>')
        self.assertEqual(document_text(layout(page, 480)), 'A')

    def test_hidden(self):
        page = (b'<head><title>X</title><style>:root{--d:none;--v:hidden}'
                b'div{display:var(--d)}span{visibility:var(--v)}</style></head>'
                b'<div>X</div><span>X</span><p hidden>X</p><template>X</template>'
                b'<details><summary>A</summary>X</details>')
        text = document_text(layout(page, 480))
        self.assertIn('A', text)
        self.assertNotIn('X', text)


class ViewerTests(unittest.TestCase):
    setUp = test_stage6h.FragmentTests.setUp

    def test_body(self):
        v = self.view
        v.directory, v.fragment = [], ""
        v.copy_status = Mock()
        v.data = (b'A<h2 style="padding:var(--pad);border:1px solid var(--c)">H</h2>'
                  b'B <a href="#end">C</a> D<p id=end>E</p>F'
                  b'<html id=doc><body class=page><style>'
                  b':root{--pad:3px;--c:red;--d:none}'
                  b':root#doc>head:first-child+body.page p:nth-last-child(2){display:var(--d)}</style>')
        expected = "A\nH\nB C DF"
        for k in (1, 2):
            v.width = 320*k
            v.zoom.get.return_value = 100*k
            v.reflow()
            self.assertEqual(document_text(v.rows), expected)
            self.assertEqual(len(list(find_matches(v.rows, "B C D"))), 1)
            self.assertEqual(v.list_entries("見出し"), [("h2  H", 24*k)])
            self.assertEqual(v.list_entries("リンク"), [("C → #end", 58*k)])
            v.copy_document()
            v.root.clipboard_append.assert_called_with(expected)
            v.selection.anchor, v.selection.cursor = 4, 9
            v.copy_body(None)
            v.root.clipboard_append.assert_called_with("B C D")
