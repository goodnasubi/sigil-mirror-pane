"""段6ar。画面幅に応じた規則の選択と再配置。"""

import unittest
from unittest.mock import Mock

import test_stage6h
from kagami import MAX_BYTES, layout
from viewer import document_text, find_matches


class MediaTests(unittest.TestCase):
    def test_queries(self):
        yes = ['all', 'SCREEN', 'not print', 'not speech', 'print, screen',
               'OnLy ScReEn AnD (MiN-WiDtH:30Em) and (max-width:30rem)',
               '(width:480px)', '(min-width:479px)', '(max-width:481px)',
               '(max-width:480px) and (min-width:480px)', 'not (width:481px)',
               'not (height:1px), (width:480px)', '(width:1px, all']
        no = ['print', 'speech', 'unknown', 'not all', 'only print', '',
              '(width:479px)', '(width:481px)', '(min-width:481px)',
              '(max-width:479px)', 'not screen and (width:480px)',
              'not (height:1px)', 'not (orientation:landscape)',
              'not (prefers-color-scheme:dark)', 'not print and (width:bad)',
              'not (width:-1px)', 'not (width:1%)', 'not (width:12)',
              'not (width:1.px)', 'not (width:1px', 'not screen and',
              'not only screen', 'not (width:1px) and (unknown:1px)']
        cases = yes + no
        css = ''.join(f'@MeDiA {q}{{#i{i}{{color:red}}}}' for i, q in enumerate(cases))
        page = ''.join(f'<p id=i{i}>{i}</p>' for i in range(len(cases)))
        rows = layout(f'<style>{css}</style>{page}'.encode(), 480)
        self.assertEqual([int(r['text']) for r in rows if r.get('color') == '#ff0000'],
                         list(range(len(yes))))

    def test_nested_fractional_width(self):
        page = (b'<style>@media (min-width:15rem){@media (width:240.5px){p{color:red}}}'
                b'@media (min-width:241px){@media all{p{display:none}}}</style><p>A')
        self.assertEqual(layout(page, 481, 200)[0]['color'], '#ff0000')

    def test_limits(self):
        def nested(n):
            return '@media all{'*n + 'p{color:red}' + '}'*n

        def queries(n):
            return '@media all' + ',x'*(n-1) + '{p{color:red}}'

        def conditions(n):
            return '@media print,' + ' and '.join(['(width:480px)']*n) + ',all{p{color:red}}'

        for make, limit, large in [(nested, 8, 5000), (queries, 128, 30000),
                                   (conditions, 32, 3000)]:
            for n in (limit, limit+1, large):
                with self.subTest(make=make.__name__, n=n):
                    page = f'<style>p{{color:green}}{make(n)}</style><p>A'.encode()
                    self.assertLess(len(page), MAX_BYTES)
                    self.assertEqual(layout(page, 480)[0]['color'],
                                     '#ff0000' if n == limit else '#008000')

    def test_cascade_and_recovery(self):
        css = b'''@import "https://example.com/a.css";
            @font-face{p{display:none}} @keyframes a{to{display:none}}
            @supports (display:block){p{display:none}}
            @media (width:1px{p{display:none}}
            @media print{@media screen{p{display:none}}}
            p{color:red} #c{color:green}
            @media screen{@media (width:480px){p{color:green} #d{color:red}}
                @media (width:1px){p{display:none}} p{color:red}}
            @media all{p{color:green} #b{color:red} p.c{color:red}}
            @media print{p{display:none}
            #b{color:green}'''
        page = b'<p>A<p id=b>B<p class=c id=c>C<p id=d style="color:green">D'
        self.assertEqual([r['color'] for r in layout(b'<style>'+css+b'</style>'+page, 480)],
                         ['#008000']*4)

    def test_hidden_and_table(self):
        page = (b'<style>@media screen{p:not(.show){display:none}.hide{visibility:hidden}'
                b'body>p+table :where(td:last-child){color:red}}</style>'
                b'<head><title>T</title></head><body><template>X</template>'
                b'<table><p>A</p><td>B<td>C</table><p class="show hide">D</p>'
                b'<p class=show hidden>E</p><details><p class=show>F</p></details>')
        rows = layout(page, 480)
        self.assertNotRegex(document_text(rows), '[ATXDEF]')
        self.assertEqual([r['text'] for r in rows if r.get('color') == '#ff0000'], ['C'])


class ViewerTests(unittest.TestCase):
    setUp = test_stage6h.FragmentTests.setUp

    def test_reflow(self):
        v = self.view
        v.directory, v.fragment = [], ""
        v.copy_status = Mock()
        v.data = (b'<div class=wide><h2>W</h2><a href="#w">Wide</a></div>'
                  b'<div class=narrow><h2>N</h2><a href="#n">Narrow</a></div>'
                  b'<style>@media(min-width:320px){.narrow{display:none}}'
                  b'@media(max-width:319px){.wide{display:none}}</style>')
        for zoom, width, word in [(100, 320, 'Wide'), (200, 320, 'Narrow'),
                                  (200, 640, 'Wide'), (100, 320, 'Wide')]:
            v.width = width
            v.zoom.get.return_value = zoom
            v.reflow()
            expected = word[0] + '\n' + word
            self.assertEqual(document_text(v.rows), expected)
            for term in ('Wide', 'Narrow'):
                self.assertEqual(len(list(find_matches(v.rows, term))), int(term == word))
            self.assertEqual([e[0] for e in v.list_entries("見出し")], ['h2  '+word[0]])
            self.assertEqual([e[0] for e in v.list_entries("リンク")],
                             [word+' → #'+word[0].lower()])
            v.copy_document()
            v.root.clipboard_append.assert_called_with(expected)
            v.selection.anchor, v.selection.cursor = 2, len(expected)
            v.copy_body(None)
            v.root.clipboard_append.assert_called_with(word)
