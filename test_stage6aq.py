"""段6aq。論理疑似クラスの照合、詳細度、上限と表示。"""

import unittest
from unittest.mock import Mock

import test_stage6h
from kagami import MAX_BYTES, layout
from viewer import document_text, find_matches


class LogicalTests(unittest.TestCase):
    def test_matching(self):
        page = (b'<div><p class=x>A</p><p id=b title="a,)">B</p>'
                b'<h2 class=x>C</h2><p>D</p></div>')
        cases = {
            'p:NoT(.x)': 'BD', 'p:not(.x, #b)': 'D', ':IS(#b)': 'B',
            'div > :WhErE(p.x, h2)': 'AC', 'p:where(*)': 'ABD',
            'div :is(:not(.x), h2.x)': 'BCD',
            'p:is(.x) + :where([title^="a,)"]:nth-child(2)) ~ p, h2': 'CD',
            'p:is(, :hover, div p, ::after, #b, )': 'B',
            'p:where(.x, p+p, :has(a))': 'A',
            'p:is(.x, :nth-child(, #b)': 'AB',
            'p:where(:is(.x, #b), :nth-child(, p:last-child)': 'ABD',
        }
        for selector, expected in cases.items():
            with self.subTest(selector=selector):
                css = f'<style>{selector}{{color:red}}</style>'.encode()
                rows = layout(css + page, 480)
                self.assertEqual(''.join(r['text'] for r in rows if r['color'] == '#ff0000'),
                                 expected)

    def test_cascade(self):
        css = (b'<style>div{--ok:green} :is(.a,#unused), .b:not(#unused,.x){color:var(--ok)}'
               b'p.a,p.b{color:red} h2{color:green} :where(#c){color:red}'
               b'p:is(.x,.d){color:red} p.d{color:green} :is(#e){color:red}</style>')
        page = (b'<div><p class=a>A</p><p class=b>B</p><h2 id=c>C</h2>'
                b'<p class=d>D</p><p id=e style="color:green">E</p></div>')
        self.assertEqual([r['color'] for r in layout(css + page, 480)], ['#008000']*5)

    def test_invalid_rules(self):
        invalid = ['not()', 'not(.a,)', 'not(div p)', 'not(:hover)', 'not(::before)',
                   'is()', 'where(:hover, p+p)', 'not(.x', 'is(.x, :not(:hover))']
        css = ''.join('p,div:' + expr + '{display:none}' for expr in invalid)
        page = f'<style>{css}p{{color:red}}</style><p>A'.encode()
        self.assertEqual(layout(page, 480)[0]['color'], '#ff0000')

    def test_limits(self):
        def nested(n):
            return ':is('*n + 'p' + ')'*n

        def many(n):
            return ':where(' + 'p,'*(n-1) + 'p)'

        for make, limit, large in [(nested, 8, 12000), (many, 128, 30000)]:
            with self.subTest(limit=limit):
                css = (make(limit) + '{color:red}p,' + make(limit+1) + '{display:none}'
                       + 'p,' + make(large) + '{display:none}')
                page = f'<style>{css}</style><p>A'.encode()
                self.assertLess(len(page), MAX_BYTES)
                self.assertEqual(layout(page, 480)[0]['color'], '#ff0000')

    def test_hidden_and_table(self):
        page = (b'<style>p:not(.show){display:none} :is(.hide){visibility:hidden}'
                b'body>:is(p:first-of-type)+table :where(td:last-child){color:red}</style>'
                b'<head><title>T</title></head><body><template>X</template>'
                b'<table><p>A</p><td>B<td>C</table><p class="show hide">D</p>'
                b'<p class=show hidden>E</p><details><p class=show>F</p></details>')
        rows = layout(page, 480)
        self.assertNotRegex(document_text(rows), '[ATXDEF]')
        self.assertEqual([r['text'] for r in rows if r.get('color') == '#ff0000'], ['C'])


class ViewerTests(unittest.TestCase):
    setUp = test_stage6h.FragmentTests.setUp

    def test_body(self):
        v = self.view
        v.directory, v.fragment = [], ""
        v.copy_status = Mock()
        v.data = (b'A<h2 style="padding:3px;border:1px solid red">H</h2>'
                  b'B <a href="#end">C</a> D<p id=end>E</p>F'
                  b'<html id=doc><body class=page><style>'
                  b':root#doc>head:first-child+body.page p:not(.show):is(:nth-last-child(2)){display:none}</style>')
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
