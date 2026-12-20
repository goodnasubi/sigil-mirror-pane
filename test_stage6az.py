"""段6az　@container 規則（コンテナクエリ）。"""

import time
import unittest
from unittest.mock import Mock

import fetch
import kagami
import test_stage6h
from kagami import MAX_BYTES, layout, supports_matches
from viewer import document_text, find_matches


def red(css, body, width=320, zoom=100):
    rows = layout(f'<style>{css}</style>{body}'.encode(), width, zoom)
    return ''.join(r['text'] for r in rows if r['color'] == '#ff0000')


class RegistrationTests(unittest.TestCase):
    def test_containers(self):
        body = ('<div class=a><p>A</p><div class=b><p>B</p><span class=s><em>S</em></span></div></div>'
                '<p>N</p>')
        cases = {
            # 名前なしは最も近い祖先、名前付きはその名前を持つ最も近い祖先。
            '.a{container-type:inline-size}.b{container-type:inline-size;width:100px}'
            '@container (min-width:300px){p,em{color:red}}': 'A',
            '.a{container:outer / inline-size}.b{container-type:inline-size;width:100px}'
            '@container outer (min-width:300px){p,em{color:red}}': 'ABS',
            '.a{container-name:x y;container-type:inline-size}.b{container:z/inline-size;width:9px}'
            '@container y (width>=320px){p,em{color:red}}': 'ABS',
            # 名前は英字の大小を区別する。該当するコンテナがなければ一致しない。
            '.a{container:Card/inline-size}@container card (width>0px){p{color:red}}': '',
            '.a{container:Card/inline-size}@container Card (width>0px){p{color:red}}': 'AB',
            '@container (width>0px){p{color:red}}': '',
            '.a{container-type:normal}@container (width>0px){p{color:red}}': '',
            '.a{container:none}@container (width>0px){p{color:red}}': '',
            '.a{container-name:none;container-type:inline-size}'
            '@container (width>0px){p{color:red}}': 'AB',
            # 行内要素は寸法が定まらず、名前で選ばれても一致しない。
            '.a{container:x/inline-size}.s{container:x/inline-size}'
            '@container x (width>0px){p,em{color:red}}': 'AB',
            # 変数経由の登録と、カスケードで後から外した登録。
            '.a{--t:inline-size;container-type:var(--t)}@container (width>0px){p{color:red}}': 'AB',
            '.a{--c:k / inline-size;container:var(--c)}@container k (width>0px){p{color:red}}': 'AB',
            '.a{container-type:inline-size}div.a{container-type:normal}'
            '@container (width>0px){p{color:red}}': '',
            '.a{container-type:bogus}@container (width>0px){p{color:red}}': '',
            '.a{container:and/inline-size}@container (width>0px){p{color:red}}': '',
            # -- で始まる名前はカスタムプロパティ名の形で、名前にも @container の名前にも使えない。
            '.a{container:--x/inline-size}@container (width>0px){p{color:red}}': '',
            '.a{container-name:--x;container-type:inline-size}'
            '@container --x (width>0px){p{color:red}}': '',
            '.a{container:\\2d\\2dx/inline-size}@container (width>0px){p{color:red}}': '',
        }
        for css, expected in cases.items():
            with self.subTest(css=css):
                self.assertEqual(red(css, body), expected)

    def test_supports(self):
        yes = ['(container-type:inline-size)', '(container-type: SIZE)', '(container-type:normal)',
               '(container-name:a b)', '(container-name:none)', '(container:a/size)',
               '(container:none)', '(container-type:var(--t))', '(container:var(--c))']
        no = ['(container-type:block-size)', '(container-type:a)', '(container-name:none a)',
              '(container-name:and)', '(container-name:1a)', '(container:a/size/b)',
              '(container:/size)', '(container-name:)', '(container-name:--x)',
              '(container-name:a --x)', '(container:--x/size)']
        for query in yes:
            self.assertTrue(supports_matches(query), query)
        for query in no:
            self.assertFalse(supports_matches(query), query)


class ConditionTests(unittest.TestCase):
    def test_conditions(self):
        yes = ['(width:200px)', '(min-width:200px)', '(max-width:12.5em)', '(width >= 200px)',
               '(200px = width)', '(100px < width <= 200px)', '(300px > width > 199px)',
               '(inline-size:200px)', '(height:50px)', '(max-height:50px)', '(50px <= height)',
               '(block-size < 51px)', '(MIN-WIDTH:200PX)',
               '(width:200px) and (height:50px)', '(width:1px) or (height:50px)',
               'not (width:1px)', '((width>1px) and (not (height>99px)))',
               '(width>1px) and ((height:1px) or (height:50px))',
               'style(--x: 1) or (width > 1px)', 'not style(--x: 1)', '(unknown: 1px) or (width > 1px)']
        no = ['(width:201px)', '(min-width:201px)', '(width < 200px)', '(width > 200px)',
              '(200px < width < 300px)', '(height:0px)', '(min-height:51px)',
              '(width:1px) and (height:50px)', '(width:1px) or (height:1px)',
              'not (width:200px)', 'style(--x: 1)', 'unknown(--x: 1)', 'not unknown(--x: 1)',
              '(unknown: 1px)', 'not (unknown: 1px)', '(width: 1)', 'not (width: 1)',
              '(width: abc)', '(min-width > 1px)', '(width: -1px)', '(100px < width > 1px)',
              '(width = 1px = width)']
        css = ''.join(f'@container {q}{{#i{i}{{color:red}}}}' for i, q in enumerate(yes + no))
        css += '.c{container-type:size;width:200px;height:50px}'
        page = ''.join(f'<p id=i{i}>{i}</p>' for i in range(len(yes + no)))
        rows = layout(f'<style>{css}</style><div class=c>{page}</div>'.encode(), 480)
        self.assertEqual([int(r['text']) for r in rows if r.get('color') == '#ff0000'],
                         list(range(len(yes))))

    def test_axes(self):
        # 高さの条件は size 型のコンテナだけが答え、inline-size 型は飛ばして外側を選ぶ。
        body = '<div class=o><div class=i><p>A</p></div></div>'
        css = '.o{container-type:size;height:30px}.i{container-type:inline-size;width:100px}'
        self.assertEqual(red(css + '@container (height:30px){p{color:red}}', body), 'A')
        self.assertEqual(red(css + '@container (width:100px){p{color:red}}', body), 'A')
        self.assertEqual(red(css + '@container (width:100px) and (height:30px){p{color:red}}',
                             body), '')
        self.assertEqual(red(css + '@container (width:320px) and (height:30px){p{color:red}}',
                             body), 'A')
        # size 型で高さの指定がなければ内容によらず0として判定する。
        sized = '.o{container-type:size}'
        self.assertEqual(red(sized + '@container (height:0px){p{color:red}}', body), 'A')
        self.assertEqual(red(sized + '.o{min-height:2em;max-height:9px}'
                             '@container (height:32px){p{color:red}}', body), 'A')
        self.assertEqual(red('.x{height:100px}' + sized + '.o{height:50%}'
                             '@container (height:50px){p{color:red}}',
                             '<div class=x>' + body + '</div>'), 'A')

    def test_sizes(self):
        # 幅は既存の幅計算（余白・枠線・パディング・%・calc()・上下限）による内容の幅。
        body = '<div class=w><div class=c><p>A</p></div></div>'
        cases = {
            '.c{padding:0 10px;border-left:5px solid;margin-right:5px}': 290,
            '.c{width:50%}': 160, '.c{width:calc(50% + 2em)}': 192,
            '.c{width:500px}': 320, '.c{max-width:90px;min-width:7.5em}': 120,
            '.w{padding-left:20px}.c{width:auto}': 300,
        }
        for css, size in cases.items():
            for z in (1, 2):
                with self.subTest(css=css, zoom=z):
                    page = ('.c{container-type:inline-size}' + css +
                            f'@container (width:{size}px){{p{{color:red}}}}')
                    self.assertEqual(red(page, body, 320 * z, 100 * z), 'A')
                    page = page.replace(f'{size}px', f'{size + 1}px')
                    self.assertEqual(red(page, body, 320 * z, 100 * z), '')

    def test_feedback(self):
        # 自身の寸法を変える規則は祖先のコンテナで判定し、自身の判定結果には戻らない。
        body = '<div class=o><div class=c><p>A</p></div></div>'
        css = ('.c{container-type:inline-size}'
               '@container (min-width:300px){.c{width:100px}}'
               '@container (max-width:100px){.c{width:400px}p{color:red}}')
        self.assertEqual(red(css, body), '')
        self.assertEqual(red('.o{container-type:inline-size}' + css, body), 'A')
        rows = layout(f'<style>.o{{container-type:inline-size}}{css}</style>{body}'.encode(), 320)
        self.assertEqual(rows[0]['x'], 0)


class CascadeTests(unittest.TestCase):
    def test_cascade(self):
        page = b"""<style>.c{container-type:inline-size}
            @container (width>1px){p{color:red}#b{color:green}p.d{color:red!important}}
            p{color:blue}#a{color:navy}
            @container (width>1px){p.e{color:red}}p.e{color:green}
            </style><div class=c><p id=a>A</p><p id=b>B</p><p class=c>C</p>
            <p class=d style="color:blue">D</p><p class=e>E</p><p style="color:green">F</p></div>"""
        rows = layout(page, 320)
        self.assertEqual([r['color'] for r in rows],
                         ['#000080', '#008000', '#0000ff', '#ff0000', '#008000', '#008000'])

    def test_nesting(self):
        body = '<div class=c><p>abc</p><p class=x>d</p></div>'
        css = """.c{container:main/inline-size}
            @media (min-width:300px){@container main (width>200px){
              @supports (color:red){p{--k:red;color:var(--k)}}}}
            @container (width>200px){@media screen{@container main (width<400px){
              p{text-transform:uppercase;width:calc(2em + 1px)}}}}
            @container (width>9999px){p{display:none}}
            @supports selector(:has(p)){@container (width>1px){.c:has(.x) p.x{display:none}}}"""
        for z in (1, 2):
            rows = layout(f'<style>{css}</style>{body}'.encode(), 320 * z, 100 * z)
            self.assertEqual(document_text(rows), "AB\nC")
            self.assertEqual({r['color'] for r in rows}, {'#ff0000'})
            self.assertTrue(list(find_matches(rows, "AB")))
            self.assertEqual(document_text(layout(f'<style>{css}</style>{body}'.encode(),
                                                  200 * z, 100 * z)), "abc")

    def test_pseudo_and_has(self):
        # 疑似要素は対象要素自身もコンテナとして判定できる。
        page = b"""<style>p{container-type:inline-size}
            @container (width>1px){p::before{content:"A"}p:has(b)::after{content:attr(title)}}
            @container (width>9999px){p::before{content:"X"}}
            </style><p title=Z>B<b></b></p><div><p>C</p></div>"""
        for z in (1, 2):
            self.assertEqual(document_text(layout(page, 320 * z, 100 * z)), "ABZ\nAC")

    def test_invalid(self):
        bad = ['', 'card', '(width>1px), (width>1px)', 'none (width>1px)', 'and (width>1px)',
               'or (width>1px)', 'not', 'width>1px', '(width>1px) and', '(width>1px) and or (x)',
               '(width>1px) and (width>1px) or (width>1px)', 'not (width>1px) and (width>1px)',
               '(width>1px) garbage', 'a b (width>1px)', 'not(width>1px)', '(width>1px',
               '--a (width>1px)', '\\2d-a (width>1px)',
               '((width>1px)', '(width>1px))', 'initial (width>1px)', '"a" (width>1px)']
        for prelude in bad:
            with self.subTest(prelude=prelude):
                css = (f'.c{{container:a/inline-size}}@container {prelude}{{p{{display:none}}}}'
                       'p{text-transform:uppercase}')
                self.assertEqual(document_text(layout(
                    f'<style>{css}</style><div class=c><p>ok'.encode(), 320)), "OK")
        for css in ['@container (width>1px){p{display:none}',
                    '@container (width>1px{p{display:none}}',
                    '@container (width>1px){' * 9 + 'p{display:none}' + '}' * 9,
                    '@container ' + '(' * 33 + 'width>1px' + ')' * 33 + '{p{display:none}}']:
            page = f'<style>.c{{container-type:inline-size}}{css}p{{text-transform:uppercase}}</style>'
            self.assertEqual(document_text(layout(f'{page}<div class=c><p>ok'.encode(), 320)),
                             "OK", css)
        # 入れ子の上限（@media・@supports と合わせて8段）までは適用する。
        css = '@container (width>1px){' * 8 + 'p{color:red}' + '}' * 8
        self.assertEqual(red('.c{container-type:inline-size}' + css, '<div class=c><p>A'), 'A')

    def test_tables_and_regression(self):
        # 表の内部は列幅が内容で決まるため、寸法は定まらない扱い。
        css = '.c{container-type:inline-size}@container (width>0px){p,td{color:red}}'
        self.assertEqual(red(css, '<table class=c><tr><td>T<div class=c><p>P</p></div></td></table>'
                             '<div class=c><p>A</p></div>'), 'A')
        # @container がなければ登録だけでは配置を変えない。
        page = b'<div style="container:a/size"><p style="height:9px">A</p></div><p>B</p>'
        self.assertEqual(layout(page, 320),
                         layout(page.replace(b' style="container:a/size"', b''), 320))

    def test_limits(self):
        self.assertEqual((fetch.SECONDS, fetch.REDIRECTS, kagami.MAX_BYTES, kagami.SECONDS),
                         (10, 5, 65536, 2))
        rules = ''.join(f'@container (min-width:{i}px){{em{{color:red}}}}' for i in range(400))
        page = (f'<style>.c{{container-type:inline-size}}{rules}</style>'
                + '<div class=c>' * 300 + '<em>A</em>' * 2000 + '</div>' * 300)
        self.assertLess(len(page), MAX_BYTES)
        start = time.monotonic()
        self.assertEqual(layout(page.encode(), 320)[0]['color'], '#ff0000')
        self.assertLess(time.monotonic() - start, kagami.SECONDS)

    def test_limits_named(self):
        # 名前付きで見つからない条件と深い入れ子。探索の記録が増え続けず、
        # メモリ上限（128 MiB）と配置2秒の上限内で配置できる。
        missing = ''.join(f'@container n{i} (width>0px){{p{{color:red}}}}' for i in range(800))
        for depth in (3000, 6000):
            page = '<style>div{container-type:inline-size}' + missing + '</style>' + '<div>' * depth + '<p>A</p>'
            self.assertLess(len(page), MAX_BYTES)
            self.assertEqual(layout(page.encode(), 320)[0]['color'], '#000000')
        # 祖先が名前を持つ形（自身の近くでは見つからず、外側で見つかる）。
        names = ' '.join(f'n{i}' for i in range(32))
        found = ''.join(f'@container n{i % 32} (min-width:{i}px){{p{{color:red}}}}' for i in range(600))
        page = (f'<style>body{{container:{names}/inline-size}}div{{container:x/inline-size}}{found}</style>'
                + '<div><p>A</p>' * 1500)
        self.assertLess(len(page), MAX_BYTES)
        rows = layout(page.encode(), 320)
        self.assertEqual(len(rows), 1500)
        self.assertEqual({r['color'] for r in rows}, {'#ff0000'})
        # 寸法の等しい兄弟コンテナは判定結果を共有する。
        siblings = ''.join(f'@container (min-width:{i}px){{p{{color:red}}}}' for i in range(400))
        page = '<style>div{container-type:inline-size}' + siblings + '</style>' + '<div><p>A</p></div>' * 2000
        self.assertLess(len(page), MAX_BYTES)
        start = time.monotonic()
        self.assertEqual(layout(page.encode(), 320)[0]['color'], '#ff0000')
        self.assertLess(time.monotonic() - start, 1)


class ViewerTests(unittest.TestCase):
    setUp = test_stage6h.FragmentTests.setUp

    def test_targets(self):
        v = self.view
        v.directory, v.fragment, v.copy_status = [], "", Mock()
        v.data = b"""<style>.c{container-type:inline-size}
            @container (max-width:400px){.wide{display:none}a.x{visibility:hidden}}
            @container (min-width:401px){.narrow{display:none}h2[hidden]{display:block}}
            </style><div class=c><h2 class=wide><a href="#w">Wide</a></h2>
            <h2 class=narrow><a href="#n">Narrow</a></h2><a class=x href="#x">Gone</a>
            <h2 hidden>Back</h2></div>"""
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
