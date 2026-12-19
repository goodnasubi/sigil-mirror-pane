"""段6ao。構造疑似クラスは表の移動と暗黙要素の補完後に照合する。"""

import unittest
from unittest.mock import Mock

import test_stage6h
from kagami import MAX_BYTES, layout
from viewer import document_text, find_matches


class StructureTests(unittest.TestCase):
    def test_positions(self):
        page = b'<div><p>A</p><h2>B</h2><p>C</p></div><div><p>D</p></div>'
        cases = {
            'first-child': 'AD', 'last-child': 'CD', 'only-child': 'D',
            'first-of-type': 'ABD', 'last-of-type': 'BCD', 'only-of-type': 'BD',
            'nth-child(odd)': 'ACD', 'nth-child(EVEN)': 'B',
            'nth-child(3)': 'C', 'nth-child(n)': 'ABCD', 'nth-child(-n+2)': 'ABD',
            'nth-last-child(2n + 1)': 'ACD', 'nth-last-child(1)': 'CD',
            'nth-of-type(+2n)': 'C', 'nth-last-of-type(2)': 'A',
            'nth-child(0n + 2)': 'B', 'nth-child(-2n + 3)': 'ACD',
            'nth-child(3n - 1)': 'B', 'nth-child(0)': '', 'root': '',
        }
        for pseudo, expected in cases.items():
            with self.subTest(pseudo=pseudo):
                css = f'<style>div > *:{pseudo}{{color:red}}</style>'.encode()
                rows = layout(css + page, 480)
                self.assertEqual(''.join(r['text'] for r in rows if r['color'] == '#ff0000'),
                                 expected)

    def test_invalid_list(self):
        expressions = ('', '2 n', 'n+', '2n3', 'n+-1', 'n 2', '1.5n', '--n', '2 of p')
        invalid = ['nth-child(' + expr + ')' for expr in expressions]
        invalid += ['nth-child', 'empty()', 'root(1)', 'hover', '::before', 'first']
        css = ''.join('p,div:' + pseudo + '{display:none}' for pseudo in invalid)
        self.assertEqual(document_text(layout(f'<style>{css}</style><p>A'.encode(), 480)), 'A')

    def test_empty(self):
        for content, expected in [(b'', 'R'), (b'<!-- -->', 'R'), (b' ', 'BR'),
                                  (b'\n', 'BR'), (b'<span hidden></span>', 'BR'), (b'X', 'XBR')]:
            page = (b'<style>div:empty+p{display:none}</style><div>' + content +
                    b'</div><p>B</p><p>R</p>')
            self.assertEqual(document_text(layout(page, 480)).replace('\n', ''), expected)

    def test_template(self):
        cases = [
            (b'p:nth-child(2)', b'<template><p>X</p></template><p>A</p><p>B</p>', 'AB'),
            (b'template:empty+p', b'<template></template><p>A</p>', 'A'),
            (b'template:first-child+p:only-of-type:nth-child(2)',
             b'<body><template><template>X</template><p>Y</p></template><p>A</p>', 'A'),
            (b'p:first-child', b'<head><template>X</template></head><p>A</p>', 'A'),
            (b'template:empty+p', b'<head></head><template></template><p>A</p>', 'A'),
        ]
        for selector, page, expected in cases:
            with self.subTest(page=page):
                css = b'<style>template{display:block}' + selector + b'{color:red}</style>'
                rows = layout(css + page, 480)
                self.assertEqual(''.join(r['text'] for r in rows), expected)
                self.assertEqual([r['text'] for r in rows if r['color'] == '#ff0000'], ['A'])

    def test_escaped_parity(self):
        page = (br'<style>p:nth-child(o\64 d){color:red}p:nth-child(\65 ven){color:blue}'
                br'p:nth-child(o\64d){display:none}</style><p>A</p><p>B</p>')
        self.assertEqual([r['color'] for r in layout(page, 480)], ['#ff0000', '#0000ff'])

    def test_unstacked(self):
        page = (b'<title>T</title><style>style:empty+p,'
                b'script:empty+p, title:empty+p{display:none}</style>'
                b'<body><style> </style><p>A</p><script>x</script><p>B</p>'
                b'<title>T</title><p>C</p><template><p>D</p></template>')
        self.assertEqual(document_text(layout(page, 480)), 'A\nB\nC')

    def test_cascade(self):
        page = (b'<style>p.x{color:red} p:first-child{color:green}'
                b'p:nth-child(2){color:red} p[data-x]{color:green}'
                b'#c{color:green} p.x:last-of-type{color:red}'
                b'h2:only-of-type{color:red}</style>'
                b'<p class=x>A</p><p data-x>B</p><p class=x id=c>C</p>'
                b'<h2 style="color:green">D</h2>')
        self.assertEqual([r['color'] for r in layout(page, 480)], ['#008000']*4)

    def test_hidden(self):
        page = (b'<style>p:first-child{display:none} p:nth-child(2){visibility:hidden}'
                b'p:nth-child(3)~p:nth-last-child(2){color:red}</style>'
                b'<p>A</p><p>B</p><p hidden>C</p><p>D</p><details><p>E</p></details>')
        rows = layout(page, 480)
        self.assertEqual([r['text'] for r in rows if r.get('color') == '#ff0000'], ['D'])
        self.assertNotRegex(document_text(rows), '[ABCE]')

    def test_table(self):
        page = (b'<style>body>p:first-child+table:last-child tr:only-child>td:last-child'
                b'{color:red}</style><table><p>A</p><td>B<td>C</table>')
        rows = layout(page, 480)
        self.assertEqual([r['text'] for r in rows if r.get('color') == '#ff0000'], ['C'])

    def test_many(self):
        prefix = b'<style>i:nth-child(odd):nth-last-of-type(n)+p:last-child{color:red}</style>'
        count = ((MAX_BYTES-len(prefix)-4)//7 - 1) | 1
        page = prefix + b'<i></i>'*count + b'<p>X'
        self.assertEqual(layout(page, 480)[0]['color'], '#ff0000')


class ViewerTests(unittest.TestCase):
    setUp = test_stage6h.FragmentTests.setUp

    def test_body(self):
        v = self.view
        v.directory, v.fragment = [], ""
        v.copy_status = Mock()
        v.data = (b'A<h2 style="padding:3px;border:1px solid red">H</h2>'
                  b'B <a href="#end">C</a> D<p id=end>E</p>F'
                  b'<html id=doc><body class=page><style>'
                  b':root#doc>head:first-child+body.page p:nth-last-child(2){display:none}</style>')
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
