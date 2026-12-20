"""段6bb　style() スタイルクエリ（@container style(...)）。"""

import time
import unittest
from unittest.mock import Mock

import fetch
import kagami
import test_stage6h
from kagami import MAX_BYTES, layout
from viewer import document_text, find_matches


def red(css, body, width=320, zoom=100):
    rows = layout(f'<style>{css}</style>{body}'.encode(), width, zoom)
    return ''.join(r['text'] for r in rows if r['color'] == '#ff0000')


class CustomPropertyTests(unittest.TestCase):
    def test_value_match_and_boolean(self):
        body = '<div class=c><p>A</p></div>'
        yes = [
            '.c{container-type:inline-size;--theme:dark}@container style(--theme: dark){p{color:red}}',
            '.c{container-type:inline-size;--theme:  "a   b"  }@container style(--theme: "a   b"){p{color:red}}',
            '.c{container-type:inline-size;--val:1px   solid  red}@container style(--val: 1px solid red){p{color:red}}',
            '.c{container-type:inline-size;--flag:0}@container style(--flag){p{color:red}}',
            '.c{container-type:inline-size;--flag:false}@container style(--flag){p{color:red}}',
            '.c{container-type:inline-size;--\\66 oo:bar}@container style(--foo: bar){p{color:red}}',
            '.c{container-type:inline-size;--a:1}@container style(--a: 1){p{color:red}}',
        ]
        no = [
            '.c{container-type:inline-size;--theme:light}@container style(--theme: dark){p{color:red}}',
            '.c{container-type:inline-size;--Theme:dark}@container style(--theme: dark){p{color:red}}',
            '.c{container-type:inline-size}@container style(--theme){p{color:red}}',
            '.c{container-type:inline-size;--empty: ;}@container style(--empty){p{color:red}}',
            '.c{container-type:inline-size;--a:var(--missing)}@container style(--a){p{color:red}}',
            '.c{container-type:inline-size;--a:var(--b);--b:var(--a)}@container style(--a){p{color:red}}',
            '.c{container-type:normal;--theme:dark}@container style(--theme: dark){p{color:red}}',
            '@container style(--theme: dark){p{color:red}}',
        ]
        for css in yes:
            with self.subTest(yes=css):
                self.assertEqual(red(css, body), 'A')
        for css in no:
            with self.subTest(no=css):
                self.assertEqual(red(css, body), '')

    def test_inheritance_cascade_important_inline_var(self):
        # 継承・カスケード・!important・インライン指定・var() の一貫性。
        css = ('.parent{--theme:dark;--a:1px;--b:var(--a);--imp:base}'
               '.c{container-type:inline-size;--theme:light;--imp:over!important}'
               '.c.win{--imp:later}'
               '@container style(--b: 1px){.t1{color:red}}'
               '@container style(--theme: light){.t2{color:red}}'
               '@container style(--theme: dark){.t3{color:red}}'
               '@container style(--imp: over){.t4{color:red}}'
               '@container style(--inl: yes){.t5{color:red}}'
               '@container style(--theme: var(--target)){.t6{color:red}}')
        body = ('<div class=parent><div class="c win" style="--inl: yes; --target: light">'
                '<p class=t1>1</p><p class=t2>2</p><p class=t3>3</p>'
                '<p class=t4>4</p><p class=t5>5</p><p class=t6>6</p>'
                '</div></div>')
        self.assertEqual(red(css, body), '12456')

        # 兄弟コンテナでスタイル状態が異なってもキャッシュが誤共有されないこと。
        sib = ('<div class=c style="--v:1"><p>A</p></div>'
               '<div class=c style="--v:2"><p>B</p></div>'
               '<div class=c style="--v:1"><p>C</p></div>')
        self.assertEqual(red('.c{container-type:inline-size}@container style(--v: 1){p{color:red}}', sib), 'AC')


class NormalPropertyTests(unittest.TestCase):
    def test_normal_properties(self):
        body = '<div class=c><p>A</p></div>'
        yes = [
            '.c{container-type:inline-size;color:red}@container style(color: #ff0000){p{color:red}}',
            '.c{container-type:inline-size;color:#f00}@container style(color: red){p{color:red}}',
            '.c{container-type:inline-size;font-weight:700}@container style(font-weight: bold){p{color:red}}',
            '.c{container-type:inline-size;font-size:calc(1em)}@container style(font-size: 16px){p{color:red}}',
            '.c{container-type:inline-size;opacity:50%}@container style(opacity: 0.5){p{font-weight:bold;color:#ff0000}}',
            '.c{container-type:inline-size;display:block}@container style(display: block){p{color:red}}',
            '.c{container-type:inline-size}@container style(display: block){p{color:red}}',
            '.c{container-type:inline-size;margin:10px}@container style(margin-top: 10px){p{color:red}}',
            '.c{container-type:inline-size;margin:10px}@container style(margin: 10px){p{color:red}}',
            '.c{container-type:inline-size;color:blue;border-top:1px solid}@container style(border-top-color: blue){p{color:red}}',
            '.c{container-type:inline-size;color:blue;border-top:1px solid}@container style(border-top-color: currentcolor){p{color:red}}',
            '.c{container-type:inline-size;--c:green;color:var(--c)}@container style(color: var(--c)){p{color:red}}',
            '.c{container-type:inline-size}@container style(background-color: transparent){p{color:red}}',
        ]
        no = [
            '.c{container-type:inline-size;color:blue}@container style(color: red){p{color:red}}',
            '.c{container-type:inline-size;margin:10px 20px}@container style(margin: 10px){p{color:red}}',
            '.c{container-type:inline-size;display:inline}@container style(display: block){p{color:red}}',
            '.c{container-type:inline-size}@container style(display: inline){p{color:red}}',
        ]
        for css in yes:
            with self.subTest(yes=css):
                if 'opacity:50%' in css:
                    rows = layout(f'<style>{css}</style>{body}'.encode(), 320)
                    self.assertTrue(rows[0]['bold'])
                else:
                    self.assertEqual(red(css, body), 'A')
        for css in no:
            with self.subTest(no=css):
                self.assertEqual(red(css, body), '')


class SelectionAndCombinationTests(unittest.TestCase):
    def test_nearest_and_named_containers(self):
        body = '<div class=outer><div class=inner><p>A</p></div></div>'
        css = ('.outer{container:outer/inline-size;--t:outer;--o:1}'
               '.inner{container:inner/inline-size;--t:inner}')
        self.assertEqual(red(css + '@container style(--t: inner){p{color:red}}', body), 'A')
        self.assertEqual(red(css + '@container style(--t: outer){p{color:red}}', body), '')
        self.assertEqual(red(css + '@container outer style(--t: outer){p{color:red}}', body), 'A')
        self.assertEqual(red(css + '@container Outer style(--t: outer){p{color:red}}', body), '')
        # --o は .outer から .inner へ継承されるため、名前なしでも .inner で一致する。
        self.assertEqual(red(css + '@container style(--o: 1){p{color:red}}', body), 'A')

    def test_size_and_style_combinations(self):
        body = '<div class=o><div class=i><p>A</p></div></div>'
        css = '.o{container-type:size;height:40px;--s:ok}.i{container-type:inline-size;width:200px;--w:ok}'
        self.assertEqual(red(css + '@container (width: 200px) and style(--w: ok){p{color:red}}', body), 'A')
        self.assertEqual(red(css + '@container (height: 40px) and style(--s: ok){p{color:red}}', body), 'A')
        self.assertEqual(red(css + '@container (height: 40px) and style(--w: ok){p{color:red}}', body), '')
        self.assertEqual(red(css + '@container (width: 999px) or style(--w: ok){p{color:red}}', body), 'A')
        self.assertEqual(red(css + '@container not style(--w: ng){p{color:red}}', body), 'A')
        self.assertEqual(red(css + '@container style((--w: ok) and (not (--ng: 1))){p{color:red}}', body), 'A')
        self.assertEqual(red(css + '@container style((--ng: 1) or (--w: ok)){p{color:red}}', body), 'A')

    def test_feedback_and_pseudo(self):
        # 自身の様式を変える規則は祖先で判定され、自身の判定結果へ戻って振動しない。
        body = '<div class=o><div class=c><p>A</p></div></div>'
        css = ('.c{container-type:inline-size;--x:1}'
               '@container style(--x: 1){.c{--x:2;color:blue}p{color:red}}'
               '@container style(--x: 2){p{color:green}}')
        # .o がコンテナでないときは .c の規則は発火せず、.c は --x:1 のまま子孫 p が赤くなる。
        self.assertEqual(red(css, body), 'A')
        # .o がコンテナで --x:1 なら .c は --x:2 になり、子孫 p には --x:2 が見える（振動しない）。
        self.assertEqual(red('.o{container-type:inline-size;--x:1}' + css, body), '')
        self.assertEqual(red('.o{container-type:inline-size;--x:1}' + css, body), '')
        # .o の --x:1 により .c は --x:2 になるため、子孫 p には --x:2 が見える。
        rows = layout(f'<style>.o{{container-type:inline-size;--x:1}}{css}</style>{body}'.encode(), 320)
        self.assertEqual(rows[0]['color'], '#008000')

        # ::before / ::after は対象要素自身もコンテナとして参照できる。
        page = b"""<style>p{container-type:inline-size;--tag:yes}
            @container style(--tag: yes){p::before{content:"B"}p::after{content:"A"}}
            @container style(--tag: no){p::before{content:"X"}}
            </style><p>M</p>"""
        for z in (1, 2):
            self.assertEqual(document_text(layout(page, 320 * z, 100 * z)), "BMA")

    def test_cascade_nesting_and_invalid(self):
        # 不正記法・未知プロパティは「不明」として扱い、not でも一致しない。後続規則は壊さない。
        bad = [
            'style()',
            'style(unknown-prop: 1)',
            'not style(unknown-prop: 1)',
            'style(not (unknown-prop: 1))',
            'style(display: inline-grid)',
            'style(content: "x")',
            'not style(content: "x")',
            'style(content: var(--c))',
            'style(color: bogus)',
            'style(color)',
            'style(--a: 1 !important)',
            'style(--a: 1; --b: 2)',
            'style(not --a: 1)',
            'style((--a: 1) and (--b: 2) or (--c: 3))',
            'style(--a: 1',
        ]
        for q in bad:
            with self.subTest(query=q):
                css = (f'.c{{container-type:inline-size;--a:1;--c:"x";content:"x";color:blue}}@container {q}{{p{{display:none}}}}'
                       'p{text-transform:uppercase}')
                self.assertEqual(document_text(layout(f'<style>{css}</style><div class=c><p>ok'.encode(), 320)), 'OK')

        # 未知は or の片側が真なら全体が真になる。
        self.assertEqual(red('.c{container-type:inline-size;--a:1}'
                             '@container style(unknown-prop: 1) or style(--a: 1){p{color:red}}',
                             '<div class=c><p>A</p></div>'), 'A')

        # @media / @supports との双方向入れ子と詳細度・!important。
        css = ('.c{container-type:inline-size;--mode:hi}'
               '@media (min-width: 200px){@container style(--mode: hi){@supports (color: red){'
               '#p1{color:red}p.imp{color:red!important}}}}'
               'p{color:blue}#p1{color:navy}')
        rows = layout(f'<style>{css}</style><div class=c><p id=p1>1</p><p class=imp style="color:green">2</p></div>'.encode(), 320)
        self.assertEqual([r['color'] for r in rows], ['#000080', '#ff0000'])

    def test_limits(self):
        self.assertEqual((fetch.SECONDS, fetch.REDIRECTS, kagami.MAX_BYTES, kagami.SECONDS),
                         (10, 5, 65536, 2))
        rules = ''.join(f'@container style(--k: {i}){{em{{color:red}}}}' for i in range(200))
        page = (f'<style>.c{{container-type:inline-size;--k:0}}{rules}</style>'
                + '<div class=c>' * 200 + '<em>A</em>' * 1000 + '</div>' * 200)
        self.assertLess(len(page), MAX_BYTES)
        start = time.monotonic()
        self.assertEqual(layout(page.encode(), 320)[0]['color'], '#ff0000')
        self.assertLess(time.monotonic() - start, kagami.SECONDS)


class ViewerTests(unittest.TestCase):
    setUp = test_stage6h.FragmentTests.setUp

    def test_targets_and_zoom(self):
        v = self.view
        v.directory, v.fragment, v.copy_status = [], "", Mock()
        v.data = b"""<style>.wrap,.c{container-type:inline-size}.c{--mode:compact}
            @container (min-width: 400px){.c{--mode:wide}}
            @container style(--mode: compact){.wide{display:none}a.x{visibility:hidden}}
            @container style(--mode: wide){.narrow{display:none}h2[hidden]{display:block}}
            </style><div class=wrap><div class=c><h2 class=wide><a href="#w">Wide</a></h2>
            <h2 class=narrow><a href="#n">Narrow</a></h2><a class=x href="#x">Gone</a>
            <h2 hidden>Back</h2></div></div>"""
        expected = {320: ("Narrow", ["h2  Narrow"], ["Narrow → #n"]),
                    640: ("Wide\nGone\nBack", ["h2  Wide", "h2  Back"], ["Wide → #w", "Gone → #x"])}
        for width, (text, headings, links) in expected.items():
            for zoom in (100, 200):
                with self.subTest(width=width, zoom=zoom):
                    v.zoom.get.return_value = zoom
                    v.width = width * zoom // 100
                    v.reflow()
                    self.assertEqual(document_text(v.rows), text)
                    for word in ("Wide", "Narrow", "Gone", "Back"):
                        self.assertEqual(len(list(find_matches(v.rows, word))), text.count(word))
                    self.assertEqual([e[0] for e in v.list_entries("見出し")], headings)
                    self.assertEqual([e[0] for e in v.list_entries("リンク")], links)
                    v.copy_document()
                    v.root.clipboard_append.assert_called_with(text)
