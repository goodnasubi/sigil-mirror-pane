"""段6at　@supports の条件評価とカスケード。"""

import unittest

from kagami import MAX_BYTES, layout
from viewer import document_text, find_matches


class SupportsTests(unittest.TestCase):
    def test_conditions(self):
        yes = ['selector(:has(p))', 'selector(:is(p,:has(a)))',
               '(width:calc(1px))', '(color:var(--ink))', '(COLOR: Red)', '(width:2rem)', '(margin:1px 0)', '(opacity:50%)',
               '(display:block)', '(display:none)', '(--ink: red)', 'not (height:none)',
               '((color:red) AND (not (display:inline-flex))) or (height:auto)',
               'selector(div > p:is(.a,#b))', 'selector([title=")"])',
               'selector(p:nth-child(2)) and (font-style:italic)',
               'unknown(x) or (color:red)',
               'font-tech(color-COLRv1) or (visibility:hidden)',
               '(position:fixed)', '(display:flex)']
        no = ['(height:none)', '(display:inline-flex)', '(display:inline-block)', '(display:bad)',
              '(width:-1px)', '(color:unknown)',
              '(unknown:var(--x))', '(color:red) and (height:none)',
              'selector(p::first-line)', 'selector(a:hover)',
              'selector(a,b)', 'font-format(woff2)',
              '2(x) or (color:red)', '-(x) or (color:red)', 'not(color:red) or (display:block)',
              'and(x) or (color:red)', 'or(x) or (color:red)', '(color:red) or AND(x)',
              'not (bad)', 'not (width:)', '(color:red) or garbage',
              '(color:red) or (color:red) and (color:red)', '(color:red) trailing',
              'not (height:auto) and (color:red)', '(color:red; width:1px)', '']
        css = ''.join(f'@SuPpOrTs {q}{{#i{i}{{color:red}}}}' for i, q in enumerate(yes + no))
        page = ''.join(f'<p id=i{i}>{i}</p>' for i in range(len(yes + no)))
        rows = layout(f'<style>{css}</style>{page}'.encode(), 480)
        self.assertEqual([int(r['text']) for r in rows if r.get('color') == '#ff0000'],
                         list(range(len(yes))))

    def test_cascade(self):
        page = b"""<style>p{--c:blue}#b{color:blue}
            @media screen{@supports (width:1px){p{--c:red;color:var(--c)}
              @supports selector(p){@media (width:320px){p{text-transform:uppercase;width:2em}}}
              @supports (display:inline-flex){p{display:none}}}}
            .last{color:blue}</style><p>abc</p><p id=b>d</p>
            <p style="color:blue">e</p><p class=last>f</p>"""
        for z in (1, 2):
            rows = layout(page, 320*z, 100*z)
            self.assertEqual(document_text(rows), "AB\nC\nD\nE\nF")
            self.assertEqual([r['color'] for r in rows], ['#ff0000']*2 + ['#0000ff']*3)
            self.assertTrue(find_matches(rows, "AB"))

    def test_hidden(self):
        page = b"""<style>div{--d:none}.a{display:var(--d)}.b{visibility:hidden}
            @supports (color:red){div{--d:block}span{display:block;visibility:visible}
            .b{visibility:visible}.c{display:none}}</style>
            <div>A<span class=a>X</span><span hidden>X</span><span class=b>X</span><span
            class=c>X</span><em class=b><span>X</span></em>B</div>"""
        self.assertEqual(document_text(layout(page, 320)), "AB")

    def test_recovery_and_limits(self):
        for css in ['@supports selector([bad){p{display:none}}',
                    '@supports (color:red{p{display:none}}', '@unknown{p{display:none}}',
                    '@supports (color:red){'*1500 + 'p{display:none}' + '}'*1500,
                    '@supports ' + '('*29000 + 'color:red' + ')'*29000 + '{p{display:none}}',
                    '@supports ' + ' or '.join(['(color:red)']*4000) + '{p{display:none}}']:
            page = f'<style>{css}p{{text-transform:uppercase}}</style><p>ok'.encode()
            self.assertLess(len(page), MAX_BYTES)
            self.assertEqual(document_text(layout(page, 320)), "OK")
