"""段6bc　float・clear と position:static / relative の配置。"""

import time
import unittest
from unittest.mock import Mock

import test_stage6h
from kagami import MAX_BYTES, MAX_FLOATS, layout, supports_matches
from viewer import document_text, find_matches


def render(html, zoom=100, width=320):
    return layout(html.encode(), width * zoom // 100, zoom)


def place(html, zoom=100, width=320):
    return [(r['text'], r['x'], r['y']) for r in render(html, zoom, width) if r['text']]


def at(rows, text):
    return next((x, y) for t, x, y in rows if t == text)


class FloatTests(unittest.TestCase):
    def test_left_right_and_wrap(self):
        for z in (1, 2):
            with self.subTest(zoom=z):
                rows = place('<div style="float:left;width:100px;height:30px">F</div>'
                             '<p>' + 'a' * 40 + '</p>', 100 * z)
                self.assertEqual(at(rows, 'F'), (0, 0))
                # 浮動要素の高さの範囲だけ行を縮め、下端を過ぎたら通常幅へ戻る。
                self.assertEqual(rows[1:], [('a' * 13, 100 * z, 0), ('a' * 13, 100 * z, 20 * z),
                                            ('a' * 14, 0, 40 * z)])
                rows = place('<div style="float:right;width:64px">R<br>R</div>'
                             '<p>' + 'a' * 30 + '</p>', 100 * z)
                self.assertEqual([r[1:] for r in rows if r[0] == 'R'], [(256 * z, 0), (256 * z, 20 * z)])
                self.assertEqual(rows[2:], [('a' * 16, 0, 0), ('a' * 14, 0, 20 * z)])

    def test_widths(self):
        for css, width in [('', 32), ('width:100px', 100), ('width:50%', 160),
                           ('min-width:80px', 80), ('max-width:16px', 16),
                           ('width:calc(10em + 4px)', 164), ('padding:0 4px;border:2px solid', 44)]:
            with self.subTest(css=css):
                rows = place(f'<div style="float:left;{css}">AB</div>T')
                self.assertEqual(at(rows, 'T'), (width, 0))
        # 内容幅は表示幅を上限にして折り返す。
        rows = place('<div style="float:left">' + 'a' * 30 + '</div>T')
        self.assertEqual(rows[:2], [('a' * 20, 0, 0), ('a' * 10, 0, 20)])
        self.assertEqual(at(rows, 'T'), (0, 40))

    def test_none_matches_normal_flow(self):
        page = ('<h2>H</h2><p style="width:50%;border:1px solid red">A <a href="#x">L</a></p>'
                '<ul><li>I</li></ul><table><tr><td>c</td><td>d</td></tr></table><p>B</p>')
        plain = render(page)
        for css in ('float:none', 'clear:none', 'position:static', 'position:relative',
                    'position:relative;top:auto;left:auto', 'float:none;clear:both;position:static'):
            with self.subTest(css=css):
                styled = render(f'<style>p,li,h2{{{css}}}</style>' + page)
                self.assertEqual(styled, plain)

    def test_multiple_floats(self):
        rows = place('<div style="float:left">A</div><div style="float:left">B</div>'
                     '<div style="float:right">C</div><div style="float:right">D</div>T')
        self.assertEqual(rows, [('A', 0, 0), ('B', 16, 0), ('C', 304, 0), ('D', 288, 0), ('T', 32, 0)])
        # 収まらない浮動要素は下へ回り、先に置いた浮動要素より上には置かない。
        rows = place('<div style="float:left;width:300px">F</div>'
                     '<div style="float:left;width:100px">G</div>'
                     '<div style="float:left;width:10px">H</div>X')
        self.assertEqual(rows, [('F', 0, 0), ('G', 0, 20), ('H', 100, 20), ('X', 300, 0)])
        rows = place('<div style="float:left">A<br>A<br>A</div>'
                     '<div style="float:left;width:310px">B</div>X<br>Y<br>Z<br>W')
        self.assertEqual(at(rows, 'B'), (0, 60))
        # 残りの幅が一字に満たない行は浮動要素の下端まで下げる。
        self.assertEqual([at(rows, t) for t in 'XYZW'], [(16, 0), (16, 20), (16, 40), (0, 80)])
        self.assertEqual(render('<div style="float:left">A<br>A</div>')[-1]['y'], 20)

    def test_clear(self):
        page = ('<div style="float:left">L<br>L<br>L</div><div style="float:right">R</div>'
                '<p style="clear:{}">X</p>')
        for value, pos in [('left', (0, 60)), ('right', (16, 20)), ('both', (0, 60)),
                           ('none', (16, 0)), ('bad', (16, 0))]:
            with self.subTest(value=value):
                self.assertEqual(at(place(page.format(value)), 'X'), pos)
        # 浮動要素自身の clear はその要素だけを下げる。
        rows = place('<div style="float:left">A<br>B</div><div style="float:left;clear:left">C</div>X')
        self.assertEqual((at(rows, 'C'), at(rows, 'X')), ((0, 40), (16, 0)))
        for z in (1, 2):
            rows = place('<div style="float:right;height:50px">R</div><p style="clear:both">X</p>', 100 * z)
            self.assertEqual(at(rows, 'X'), (0, 50 * z))

    def test_empty_clear(self):
        for z in (1, 2):
            with self.subTest(zoom=z):
                for page in ('<div style="float:left">F<br>F</div><div style="clear:both"></div><p>After</p>',
                             '<style>.cf::after{content:"";display:block;clear:left}</style>'
                             '<div class=cf><div style="float:left">F<br>F</div></div><p>After</p>'):
                    self.assertEqual(at(place(page, 100 * z), 'After'), (0, 40 * z))
                # 浮動要素がなければ空の clear 要素は隙間を作らない。
                for page in ('<p>A</p>{}<p>B</p>', '<header><p>A</p></header>{}<footer><p>B</p></footer>'):
                    plain = render(page.format(''), 100 * z)
                    self.assertEqual(render(page.format('<div style="clear:both"></div>'), 100 * z), plain)
                    self.assertEqual(render('<style>p::after{content:"";display:block;clear:both}</style>'
                                            + page.format(''), 100 * z), plain)
                self.assertEqual(at(place('<div style="float:right">R<br>R</div>'
                                          '<div style="clear:left"></div>X', 100 * z), 'X'), (0, 0))
                # 空白だけの中身や空の子要素だけを持つ clear 要素も効く。
                for inner in ('\n ', '<div></div>'):
                    page = f'<div style="float:left">F<br>F</div><div style="clear:both">{inner}</div><p>After</p>'
                    self.assertEqual(at(place(page, 100 * z), 'After'), (0, 40 * z))

    def test_empty_clear_all_blocks(self):
        # 空の blockquote 等、どのブロック要素の空の clear でも処理を止めずに効かせる。
        from kagami import BLOCKS, SECTIONS
        for tag in BLOCKS + SECTIONS:
            for inner in ('', ' \n '):
                with self.subTest(tag=tag, inner=inner):
                    rows = place(f'<div style="float:left">F<br>F</div><{tag} style="clear:both">{inner}</{tag}>'
                                 '<p>B</p>')
                    self.assertEqual(rows[-1][0], 'B')
                    if tag not in ('table', 'thead', 'tbody', 'tfoot', 'tr', 'td', 'th', 'caption', 'hr'):
                        # details の印や pre の空白は本文として残り、浮動要素の下から並ぶ。
                        x, y = at(rows, 'B')
                        self.assertEqual(x, 0)
                        self.assertGreaterEqual(y, 40)
                        if tag not in ('details', 'pre'):
                            self.assertEqual(y, 40)
        for z in (1, 2):
            self.assertEqual(place('<blockquote style="clear:both"></blockquote>', 100 * z), [])
            self.assertEqual(place('<blockquote><blockquote style="clear:both"></blockquote></blockquote>'
                                   '<p>B</p>', 100 * z), [('B', 0, 0)])
            # 空の表だけを持つ clear 要素も効く。
            self.assertEqual(at(place('<div style="float:left">F<br>F</div>'
                                      '<div style="clear:both"><table></table></div><p>B</p>', 100 * z), 'B'),
                             (0, 40 * z))

    def test_clear_after_section(self):
        # 節の境界直後の中身のある clear 要素では、節間の隙間を枠の外に置く。
        for z in (1, 2):
            with self.subTest(zoom=z):
                for page in ('<section><p>A</p></section><div style="float:left;{}">F</div><p>B</p>',
                             '<header><p>A</p></header><footer style="{}border:1px solid red"><p>B</p></footer>',
                             '<section><p>A</p></section><div style="{}border:1px solid red">B</div>',
                             '<section><p>A</p></section><div style="border:1px solid red">'
                             '<div style="{}"></div><p>B</p></div>'):
                    plain = render(page.format(''), 100 * z)
                    for css in ('clear:left;', 'clear:both;'):
                        self.assertEqual(render(page.format(css), 100 * z), plain)

    def test_indent_and_marker_beside_floats(self):
        nested = '<dl><dd><dl><dd><dl><dd>he</dd></dl></dd></dl></dd></dl>'
        for side, x in (('left', 0), ('right', 40)):
            for z in (1, 2):
                with self.subTest(side=side, zoom=z):
                    # 字下げに続けて一字置けない行は浮動要素の下端まで下げる。
                    rows = place(f'<div style="float:{side};width:280px">F</div>' + nested, 100 * z)
                    self.assertEqual(rows, [('F', x * z, 0), ('he', 48 * z, 20 * z)])
                    rows = render(f'<div style="float:{side};width:296px">F</div>'
                                  '<details><p>body</p></details>', 100 * z)
                    marker = next(r for r in rows if r.get('decoration'))
                    self.assertEqual((marker['x'], marker['y']), (0, 20 * z))
        rows = place('<div style="float:left;width:100px">F<br>F</div>' + nested)
        self.assertEqual(rows[-1], ('he', 148, 0))

    def test_nested_and_generated(self):
        rows = place('<div style="width:200px"><div style="float:right">R<br>R</div>A</div>'
                     + 'b' * 25)
        self.assertEqual(rows[:2], [('R', 184, 0), ('R', 184, 20)])
        # 親の外へはみ出した浮動要素も後続の本文を回り込ませる。
        self.assertEqual(rows[2:], [('A', 0, 0), ('b' * 11, 0, 20), ('b' * 14, 0, 40)])
        css = '<style>.n::before{content:"G";display:block;float:left;width:40px}</style>'
        rows = place(css + '<p class=n>T</p>')
        self.assertEqual(rows, [('G', 0, 0), ('T', 40, 0)])
        # 子へは継承しない。
        rows = place('<div style="float:left"><p>A</p><p>B</p></div>C')
        self.assertEqual(rows, [('A', 0, 0), ('B', 0, 20), ('C', 16, 0)])

    def test_tables_and_boxes(self):
        rows = place('<div style="float:left">L<br>L</div>'
                     '<table><tr><td>a</td><td>b</td></tr></table>Z')
        self.assertEqual((at(rows, 'a'), at(rows, 'Z')), ((16, 0), (16, 20)))
        # 表の内部の指定は無視し、セル内の浮動要素はセルの中だけで回り込む。
        plain = render('<table><tr><td>a</td><td>b</td></tr></table>')
        self.assertEqual(render('<table style="float:right"><tr style="float:left">'
                                '<td style="float:right;position:relative;left:9px;clear:both">a</td>'
                                '<td>b</td></tr></table>'), plain)
        rows = place('<table><tr><td><div style="float:right">R<br>R<br>R</div></td><td>B</td></tr>'
                     '</table>C')
        self.assertEqual(at(rows, 'C'), (0, 60))
        # 背景・枠線のある枠は浮動要素を避ける。
        rows = render('<div style="float:left;width:40px">F</div>'
                      '<div style="border:1px solid blue">B</div>')
        self.assertEqual(rows[1]['borders'][0][:4], [40, 0, 320, 22])

    def test_invalid_values(self):
        for css in ('float:center', 'float:left left', 'float:inline', 'float:1px',
                    'position:middle', 'position:relative relative', 'clear:up'):
            with self.subTest(css=css):
                self.assertEqual(render(f'<p style="{css}">A</p>B'), render('<p>A</p>B'))
        # 不正な宣言だけを無視し、前の宣言と後続の規則・要素は保つ。
        rows = render('<style>p{float:left;float:middle;width:40px}.x{color:red}</style>'
                      '<p>A</p>T<span class=x>Z</span>')
        self.assertEqual([(r['text'], r['x'], r['y'], r['color']) for r in rows],
                         [('A', 0, 0, '#000000'), ('T', 40, 0, '#000000'), ('Z', 56, 0, '#ff0000')])
        for css in ('top:10', 'top:10qq', 'left:calc(1px +)', 'right:"1px"'):
            with self.subTest(css=css):
                self.assertEqual(render(f'<p style="position:relative;left:3px;{css}">A</p>')[0]['x'], 3)


class PositionTests(unittest.TestCase):
    def test_offsets_and_flow(self):
        plain = place('<p>A</p><p>B</p>')
        for css, dx, dy in [('left:10px;top:5px', 10, 5), ('right:8px;bottom:4px', -8, -4),
                            ('left:10px;right:99px', 10, 0), ('top:3px;bottom:99px', 0, 3),
                            ('left:-1em;top:-0.5rem', -16, -8), ('left:10%', 32, 0),
                            ('left:calc(10% + 2px)', 34, 0), ('top:50%', 0, 0),
                            ('top:calc(50% + 2px)', 0, 0), ('left:0;top:0', 0, 0),
                            ('right:calc(10% - 2px)', -30, 0)]:
            for z in (1, 2):
                with self.subTest(css=css, zoom=z):
                    rows = render(f'<p style="position:relative;{css}">A</p><p>B</p>', 100 * z)
                    self.assertEqual((rows[0]['x'], rows[0].get('dy', 0)), (dx * z, dy * z))
                    # 通常フロー上の位置（y）と後続の配置は変えない。
                    self.assertEqual([(r['text'], r['y']) for r in rows],
                                     [(t, y * z) for t, _, y in plain])
                    self.assertEqual(rows[1]['x'], 0)

    def test_container_units(self):
        for css, dx, dy in [('left:10cqw;top:10cqw', 20, 20), ('bottom:10cqw', 0, -20),
                            ('top:calc(10px + 10cqw)', 0, 30), ('top:10cqw;bottom:5px', 0, 20),
                            ('right:5cqw;bottom:calc(5cqw - 1px)', -10, -9)]:
            for z in (1, 2):
                with self.subTest(css=css, zoom=z):
                    rows = render('<div style="container-type:inline-size;width:200px">'
                                  f'<p style="position:relative;{css}">A</p></div>B', 100 * z)
                    self.assertEqual((rows[0]['x'], rows[0].get('dy', 0)), (dx * z, dy * z))
                    self.assertEqual([r['y'] for r in rows], [0, 20 * z])

    def test_paint_moves(self):
        rows = render('<div style="position:relative;left:5px;top:7px;height:30px;'
                      'border:1px solid blue;background-color:red">A</div>B')
        self.assertEqual(rows[0]['fills'][0], [5, 7, 325, 39, '#ff0000'])
        self.assertEqual(rows[0]['borders'][0][:4], [5, 7, 325, 39])
        self.assertEqual(rows[-1]['y'], 32)
        rows = render('<blockquote style="position:relative;left:4px">Q</blockquote>')
        plain = render('<blockquote>Q</blockquote>')
        self.assertEqual(rows[0]['quotes'][0][0], plain[0]['quotes'][0][0] + 4)

    def test_unsupported_positions_ignored(self):
        plain = render('<p>A</p>B')
        for value in ('absolute', 'fixed', 'sticky', 'static'):
            with self.subTest(value=value):
                self.assertEqual(render(f'<p style="position:{value};left:9px;top:9px">A</p>B'), plain)
        # absolute もカスケードでは relative に勝つ。
        self.assertEqual(render('<style>p{position:relative;left:9px}</style>'
                                '<p style="position:absolute">A</p>B'), plain)

    def test_relative_float(self):
        rows = place('<div style="float:left;position:relative;left:100px">F</div>T')
        # ずらしは描画だけ。回り込みの範囲は元の位置で決まる。
        self.assertEqual(rows, [('F', 100, 0), ('T', 16, 0)])


class CascadeTests(unittest.TestCase):
    def test_cascade_important_inline_var(self):
        cases = [
            ('<style>.a{float:right}p{float:left}</style><p class=a>F</p>T', 304),
            ('<style>p{float:left}p{float:right}</style><p>F</p>T', 304),
            ('<style>p{float:right!important}</style><p style="float:left">F</p>T', 304),
            ('<style>p{float:right}</style><p style="float:left">F</p>T', 0),
            ('<style>:root{--f:right}p{float:var(--f)}</style><p>F</p>T', 304),
            ('<style>p{--f:left;float:var(--f,right)}</style><p>F</p>T', 0),
            ('<style>p{float:var(--missing)}</style><p>F</p>T', None),
            ('<style>@media (min-width:300px){p{float:right}}</style><p>F</p>T', 304),
            ('<style>@media (max-width:300px){p{float:right}}</style><p>F</p>T', None),
            ('<style>@supports (float:left){p{float:right}}</style><p>F</p>T', 304),
            ('<style>.c{container-type:inline-size}@container (width > 300px){p{float:right}}</style>'
             '<div class=c><p>F</p>T</div>', 304),
            ('<style>.c{container-type:inline-size;--s:r}@container style(--s: r){p{float:right}}</style>'
             '<div class=c><p>F</p>T</div>', 304),
        ]
        for page, x in cases:
            with self.subTest(page=page):
                rows = place(page)
                if x is None:
                    self.assertEqual(rows, [('F', 0, 0), ('T', 0, 20)])
                else:
                    self.assertEqual(rows, [('F', x, 0), ('T', 16 if x == 0 else 0, 0)])
        css = ('<style>.c{container-type:inline-size;float:left;width:200px}'
               '@container style(float: left){p{color:red}}'
               '@container style(position: static){p{font-size:20px}}'
               '@container style(clear: none){p{font-weight:bold}}</style>')
        rows = render(css + '<div class=c><p>A</p></div>')
        self.assertEqual((rows[0]['color'], rows[0]['size'], rows[0]['bold']), ('#ff0000', 20, True))
        rows = render('<style>p{position:relative;--d:6px;left:var(--d);top:calc(var(--d) * 2)}'
                      '</style><p>A</p>')
        self.assertEqual((rows[0]['x'], rows[0]['dy']), (6, 12))
        rows = render('<style>p{position:relative;left:2px!important}</style>'
                      '<p style="left:30px;position:relative">A</p>')
        self.assertEqual(rows[0]['x'], 2)

    def test_supports(self):
        for condition, expected in [('(float:left)', True), ('(float:none)', True),
                                    ('(clear:both)', True), ('(position:relative)', True),
                                    ('(position:static)', True), ('(position:absolute)', False),
                                    ('(position:fixed)', False), ('(position:sticky)', False),
                                    ('(top:-3px)', True), ('(left:auto)', True), ('(float:center)', False),
                                    ('(float:var(--x))', True), ('(right:calc(1px + 2%))', True)]:
            with self.subTest(condition=condition):
                self.assertIs(supports_matches(condition), expected)


class HiddenTests(unittest.TestCase):
    def test_hidden_not_floated(self):
        plain = place('<div>X</div>T')
        for css in ('display:none', 'visibility:hidden'):
            with self.subTest(css=css):
                rows = place(f'<div style="float:left;width:100px;{css}">H</div>T')
                self.assertEqual(rows, [('T', 0, 20 if css == 'visibility:hidden' else 0)])
        rows = place('<div style="float:left;width:100px" hidden>H</div>T')
        self.assertEqual(rows, [('T', 0, 0)])
        self.assertEqual(plain[-1], ('T', 0, 20))

    def test_targets(self):
        links, headings = [], []
        page = ('<div style="float:left;width:120px"><h2><a href="#a">Side</a></h2></div>'
                '<p style="position:relative;left:4px"><a href="#b">Body</a> text</p>'
                '<div style="float:right;display:none"><h2><a href="#c">Gone</a></h2></div>'
                '<div style="float:right;visibility:hidden"><a href="#d">Ghost</a></div>')
        for z in (100, 200):
            with self.subTest(zoom=z):
                rows = layout(page.encode(), 320 * z // 100, z, links=links, headings=headings)
                self.assertEqual(document_text(rows), "Side\nBody text")
                self.assertEqual(links, ["#a", "#b"])
                self.assertEqual([h[:2] for h in headings], [["h2", "Side"]])
                self.assertEqual(len(list(find_matches(rows, "Body"))), 1)
                self.assertEqual(len(list(find_matches(rows, "Gone"))), 0)
                self.assertEqual(len(list(find_matches(rows, "Ghost"))), 0)
                # 浮動要素と同じ高さの本文をつなげて一致させない。
                self.assertEqual(len(list(find_matches(rows, "SideBody"))), 0)


class LimitTests(unittest.TestCase):
    def test_float_limit(self):
        count = MAX_FLOATS + 6
        page = ''.join(f'<div style="float:left;width:1px">{i % 10}</div>' for i in range(count)) + 'T'
        rows = render(page)
        # 同時に回り込み対象となる数を超えた分は通常の流れで置く（浮動要素の行だけが
        # 別のコピー行を持つ）。通常の流れで下端を過ぎた後は再び浮動させる。
        self.assertEqual(['copy_line' in r for r in rows],
                         [True] * MAX_FLOATS + [False] + [True] * 5 + [False])
        self.assertEqual(rows[MAX_FLOATS]['y'], 20)

    def test_time(self):
        floats = ''.join(f'<div style="float:{"left" if i % 2 else "right"};width:2px;height:{i}px">'
                         f'x</div>' for i in range(MAX_FLOATS))
        page = floats + '<p>' + 'a ' * 12000 + '</p>'
        page += '<p style="position:relative;left:1px;top:1px">b</p>' * 500
        self.assertLess(len(page), MAX_BYTES)
        start = time.monotonic()
        rows = layout(page.encode(), 320)
        self.assertLess(time.monotonic() - start, 2)
        self.assertEqual(rows[-1]['text'], 'b')


class ViewerTests(unittest.TestCase):
    setUp = test_stage6h.FragmentTests.setUp

    def test_zoom_and_targets(self):
        v = self.view
        v.directory, v.fragment, v.copy_status = [], "", Mock()
        v.data = b"""<style>.f{float:left;width:6em}.r{position:relative;top:4px;left:2px}
            .hide{display:none;float:right}.vis{visibility:hidden;float:right}</style>
            <div class=f><h2><a href="#a">Show</a></h2></div>
            <p class=r>Body</p><p class=hide>Hide</p><p class=vis>Ghost</p>"""
        for zoom in (100, 200):
            with self.subTest(zoom=zoom):
                v.zoom.get.return_value = zoom
                v.width = 320 * zoom // 100
                v.reflow()
                scale = zoom // 100
                body = next(r for r in v.rows if r['text'] == 'Body')
                self.assertEqual((body['x'], body['y'], body.get('dy', 0)), (98 * scale, 0, 4 * scale))
                self.assertEqual(document_text(v.rows), "Show\nBody")
                self.assertEqual(len(list(find_matches(v.rows, "Body"))), 1)
                self.assertEqual(len(list(find_matches(v.rows, "Hide"))), 0)
                self.assertEqual(len(list(find_matches(v.rows, "Ghost"))), 0)
                self.assertEqual([e[0] for e in v.list_entries("見出し")], ["h2  Show"])
                self.assertEqual([e[0] for e in v.list_entries("リンク")], ["Show → #a"])
                v.copy_document()
                v.root.clipboard_append.assert_called_with("Show\nBody")


if __name__ == "__main__":
    unittest.main()
