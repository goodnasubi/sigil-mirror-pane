"""段6ba　コンテナ相対単位（cqw / cqh / cqi / cqb / cqmin / cqmax）。"""

import time
import unittest
from unittest.mock import Mock

import test_stage6h
from kagami import MAX_BYTES, layout, supports_matches
from viewer import document_text, find_matches


class UnitTests(unittest.TestCase):
    def test_all_units(self):
        # size コンテナ (200x100) で 6 単位を解決する。
        css = ('.c{container-type:size;width:200px;height:100px}'
               '.w{width:10cqw;height:20px;background-color:red}.h{width:10cqh;height:20px;background-color:red}'
               '.i{width:10cqi;height:20px;background-color:red}.b{width:10cqb;height:20px;background-color:red}'
               '.mn{width:10cqmin;height:20px;background-color:red}.mx{width:10CQMAX;height:20px;background-color:red}')
        body = ('<div class=c>'
                '<p class=w>w</p><p class=h>h</p>'
                '<p class=i>i</p><p class=b>b</p>'
                '<p class=mn>m</p><p class=mx>x</p></div>')
        rows = layout(f'<style>{css}</style>{body}'.encode(), 320)
        widths = {r['text']: r['fills'][0][2] - r['fills'][0][0] for r in rows}
        self.assertEqual(widths, {'w': 20, 'h': 10, 'i': 20, 'b': 10, 'm': 10, 'x': 20})

        # 縦長コンテナ (100x200) では cqmin/cqmax が入れ替わる。
        css2 = '.c{container-type:size;width:100px;height:200px}.mn{width:10cqmin;height:20px;background-color:red}.mx{width:10cqmax;height:20px;background-color:red}'
        rows2 = layout(f'<style>{css2}</style><div class=c><p class=mn>m</p><p class=mx>x</p></div>'.encode(), 320)
        widths2 = {r['text']: r['fills'][0][2] - r['fills'][0][0] for r in rows2}
        self.assertEqual(widths2, {'m': 10, 'x': 20})

    def test_nesting_and_nearest_ancestor(self):
        # 入れ子: 外側 size (400x100)、内側 inline-size (200px)。
        # cqw/cqi は内側 (200px)、cqh/cqb は inline-size を飛ばして外側 (100px) を使う。
        css = ('.outer{container-type:size;width:400px;height:100px}'
               '.inner{container-type:inline-size;width:200px}'
               '.w{width:10cqw;height:20px;background-color:red}.h{width:10cqh;height:20px;background-color:red}'
               '.mn{width:10cqmin;height:20px;background-color:red}.mx{width:10cqmax;height:20px;background-color:red}')
        body = ('<div class=outer><div class=inner>'
                '<p class=w>w</p><p class=h>h</p><p class=mn>m</p><p class=mx>x</p>'
                '</div></div>')
        rows = layout(f'<style>{css}</style>{body}'.encode(), 480)
        widths = {r['text']: r['fills'][0][2] - r['fills'][0][0] for r in rows}
        self.assertEqual(widths, {'w': 20, 'h': 10, 'm': 10, 'x': 20})

        # 要素自身の寸法には依存しない（祖先コンテナを使う）。
        self_css = ('.outer{container-type:size;width:200px;height:100px}'
                    '.self{container-type:size;width:50cqw;height:50cqh;background-color:red}'
                    '.child{width:10cqw;height:60cqh;background-color:blue}')
        rows3 = layout(f'<style>{self_css}</style><div class=outer><div class=self><p class=child>c</p></div></div>'.encode(), 320)
        # outer(200x100) -> self(100x50) -> child(10x30)
        self_fills = [f for f in rows3[0]['fills'] if f[4] == '#ff0000'][0]
        child_fills = [f for f in rows3[0]['fills'] if f[4] == '#0000ff'][0]
        self.assertEqual((self_fills[2] - self_fills[0], self_fills[3] - self_fills[1]), (100, 50))
        self.assertEqual((child_fills[2] - child_fills[0], child_fills[3] - child_fills[1]), (10, 30))

        # ::before / ::after は要素自身をコンテナとして解決できる。
        pseudo_css = '.box{container-type:inline-size;width:200px}.box::before{content:"B";font-size:10cqw}'
        rows4 = layout(f'<style>{pseudo_css}</style><div class=box></div>'.encode(), 320)
        self.assertEqual(rows4[0]['size'], 20)

    def test_fallback_without_container(self):
        # 祖先コンテナなし: cqw/cqi はビューポート幅 (320)、cqh/cqb は 0。
        css = ('.w{width:10cqw;height:20px;background-color:red}.i{width:10cqi;height:20px;background-color:red}'
               '.h{width:10cqh;height:20px;background-color:red}.b{width:10cqb;height:20px;background-color:red}'
               '.mn{width:10cqmin;height:20px;background-color:red}.mx{width:10cqmax;height:20px;background-color:red}')
        body = '<p class=w>w</p><p class=i>i</p><p class=h>h</p><p class=b>b</p><p class=mn>m</p><p class=mx>x</p>'
        rows = layout(f'<style>{css}</style>{body}'.encode(), 320)
        widths = {r['text']: r['fills'][0][2] - r['fills'][0][0] for r in rows}
        # width: 0px は max(1, 0) で 1px になる（既存の width: 0px と同じ）。
        self.assertEqual(widths, {'w': 32, 'i': 32, 'h': 1, 'b': 1, 'm': 1, 'x': 32})

        # inline-size コンテナのみ（size 祖先なし）: cqw は 200px の 1%、cqh は 0。
        css2 = '.c{container-type:inline-size;width:200px}.w{font-size:10cqw}.h{font-size:10cqh}'
        rows2 = layout(f'<style>{css2}</style><div class=c><p class=w>w</p><p class=h>h</p></div>'.encode(), 320)
        self.assertEqual([r['size'] for r in rows2], [20, 8])  # 0px -> font-size 下限 8px


class PropertyAndCascadeTests(unittest.TestCase):
    def test_properties_and_inheritance(self):
        # 幅・高さ・余白・文字サイズ・行間・字下げ・字間・語間への適用。
        css = ('.c{container-type:size;width:200px;height:100px}'
               '.p{font-size:10cqw;line-height:30cqh;text-indent:10cqw;'
               'letter-spacing:1cqw;word-spacing:2cqw;'
               'margin-left:5cqw;padding-left:5cqw;border-left:1cqw solid red}')
        rows = layout(f'<style>{css}</style><div class=c><p class=p>a b</p></div>'.encode(), 320)
        r = rows[0]
        self.assertEqual(r['size'], 20)
        # margin(10) + border(2) + padding(10) + text-indent(20) = 42
        self.assertEqual(r['x'], 42)
        self.assertEqual(r['borders'][0][4][0][:2], [3, 2])  # left border width = 2px

        # 親の height: auto (definite=None) でも height: 50cqh は解決する。
        h_css = '.c{container-type:size;width:200px;height:100px}.b{height:50cqh;background-color:red}'
        h_rows = layout(f'<style>{h_css}</style><div class=c><div><div class=b>x</div></div></div>'.encode(), 320)
        fill = h_rows[0]['fills'][0]
        self.assertEqual(fill[3] - fill[1], 50)

        # 継承される text-indent は宣言要素のコンテナ寸法を保持する。
        inh_css = ('.o{container-type:inline-size;width:400px}'
                   '.mid{text-indent:10cqw}'
                   '.i{container-type:inline-size;width:100px}')
        inh_rows = layout(f'<style>{inh_css}</style><div class=o><div class=mid><div class=i><p>X</p></div></div></div>'.encode(), 480)
        self.assertEqual(inh_rows[0]['x'], 40)

    def test_cascade_variables_math_and_at_rules(self):
        # カスケード・!important・インライン指定。
        css = ('.c{container-type:inline-size;width:200px}'
               'p{width:10cqw;height:20px;background-color:red}p.a{width:25cqw}'
               'p.b{width:30cqw !important}p.b{width:10cqw}')
        body = ('<div class=c><p class=a>a</p><p class=b style="width:5cqw">b</p>'
                '<p style="width:40cqw">c</p></div>')
        rows = layout(f'<style>{css}</style>{body}'.encode(), 320)
        widths = {r['text']: r['fills'][0][2] - r['fills'][0][0] for r in rows}
        self.assertEqual(widths, {'a': 50, 'b': 60, 'c': 80})

        # CSS変数と数式（% と cqw の混在を含む）。
        m_css = ('.c{container-type:size;width:200px;height:100px;--u:10cqw}'
                 '.parent{width:100px}'
                 '.v{width:var(--u);height:20px;background-color:red}'
                 '.mix{width:calc(50% + 10cqw - 5px);height:20px;background-color:red}'
                 '.fn{font-size:clamp(10px, 8cqw, 24px);padding-left:min(10px, 5cqh)}')
        m_body = '<div class=c><div class=parent><p class=v>v</p><p class=mix>mix</p><p class=fn>fn</p></div></div>'
        m_rows = layout(f'<style>{m_css}</style>{m_body}'.encode(), 320)
        self.assertEqual(m_rows[0]['fills'][0][2] - m_rows[0]['fills'][0][0], 20)
        self.assertEqual(m_rows[1]['fills'][0][2] - m_rows[1]['fills'][0][0], 65)  # 50 + 20 - 5
        self.assertEqual(m_rows[2]['size'], 16)
        self.assertEqual(m_rows[2]['x'], 5)

        # @media / @supports / @container 内での解決と @supports 判定。
        at_css = ('.c{container-type:inline-size;width:200px}'
                  '@media (min-width:300px){@container (width:200px){@supports (width:10cqw){p{font-size:10cqw}}}}')
        self.assertEqual(layout(f'<style>{at_css}</style><div class=c><p>A</p></div>'.encode(), 320)[0]['size'], 20)

        for q in ('(width:10cqw)', '(height:10cqh)', '(font-size:5cqi)', '(padding:2cqb)',
                  '(margin:2cqmin)', '(border-width:1cqmax)', '(width:calc(10px + 5cqw))',
                  '(width:calc(var(--x) + 5cqw))'):
            self.assertTrue(supports_matches(q), q)
        for q in ('(opacity:10cqw)', '(opacity:calc(0.5 + 1cqw))', '(font-weight:10cqw)',
                  '(font-weight:calc(100 + 1cqw))', '(width:10cqx)'):
            self.assertFalse(supports_matches(q), q)

    def test_invalid_ignored(self):
        css = ('.c{container-type:size;width:200px;height:100px}'
               'p{width:20cqw;font-size:20px;opacity:0.5;height:20px;background-color:red}'
               'p{width:10cqx;width:-10cqw;width:calc(10cqw * 2px);width:calc(10cqw + 2);'
               'font-size:-5cqw;line-height:0cqw;opacity:10cqw;font-weight:10cqw}'
               '@container (min-width:10cqw){p{color:red}}')
        rows = layout(f'<style>{css}</style><div class=c><p>A</p></div>'.encode(), 320)
        self.assertEqual(rows[0]['fills'][0][2] - rows[0]['fills'][0][0], 40)
        self.assertEqual(rows[0]['size'], 20)
        self.assertEqual(rows[0]['color'], '#808080')

    def test_limits(self):
        rule = '.c{container-type:inline-size;width:200px}p{font-size:10cqw;width:25cqw}'
        page = f'<style>{rule}</style><div class=c>' + '<p>A</p>' * 5000 + '</div>'
        self.assertLess(len(page), MAX_BYTES)
        start = time.monotonic()
        rows = layout(page.encode(), 320)
        self.assertLess(time.monotonic() - start, 2)
        self.assertEqual(len(rows), 5000)
        self.assertEqual(rows[0]['size'], 20)

    def test_inline_without_style_and_no_rules(self):
        # <style> がない場合でもビューポート幅を基準に cqw を解決し、空の <style> 有無で一致する。
        html = b'<p style="width:10cqw;height:20px;background-color:red">X</p>'
        rows_no_style = layout(html, 320)
        rows_empty_style = layout(b'<style></style>' + html, 320)
        self.assertEqual(rows_no_style[0]['fills'][0][2] - rows_no_style[0]['fills'][0][0], 32)
        self.assertEqual(rows_empty_style[0]['fills'][0][2] - rows_empty_style[0]['fills'][0][0], 32)

        # ルールがない場合も親のインラインコンテナを子孫へ伝播する。
        nested = (b'<div style="container-type:size;width:200px;height:100px">'
                  b'<p style="width:10cqw;height:50cqh;background-color:red">X</p></div>')
        for prefix in (b'', b'<style></style>'):
            with self.subTest(prefix=prefix):
                rows = layout(prefix + nested, 320)
                fill = rows[0]['fills'][0]
                self.assertEqual((fill[2] - fill[0], fill[3] - fill[1]), (20, 50))

    def test_deep_unmeasurable_containers(self):
        # 測定不能なコンテナが深く入れ子になっても再走査せず高速に処理し、外側の寸法を保つ。
        page = '<style>b{container-type:size}</style>' + '<b>' * 7000 + 'X' + '</b>' * 7000
        self.assertLess(len(page), MAX_BYTES)
        start = time.monotonic()
        rows = layout(page.encode(), 320)
        elapsed = time.monotonic() - start
        self.assertLess(elapsed, 2)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['text'], 'X')

        # 測定不能な b の外側にある測定可能コンテナの寸法が引き継がれる。
        nested = ('<style>.c{container-type:size;width:200px;height:100px}b{container-type:size}</style>'
                  '<div class=c>' + '<b>' * 20 + '<span style="font-size:10cqw">X</span>' + '</b>' * 20 + '</div>')
        rows2 = layout(nested.encode(), 320)
        self.assertEqual(rows2[0]['size'], 20)


class ViewerTests(unittest.TestCase):
    setUp = test_stage6h.FragmentTests.setUp

    def test_zoom_and_targets(self):
        v = self.view
        v.directory, v.fragment, v.copy_status = [], "", Mock()
        v.data = b"""<style>.c{container-type:inline-size}
            h2{font-size:10cqw}
            .hide{display:none}.vis{visibility:hidden}
            </style><div class=c><h2><a href="#a">Show</a></h2>
            <h2 class=hide><a href="#b">Hide</a></h2>
            <h2 class=vis><a href="#c">Ghost</a></h2>
            <h2 hidden>Hidden</h2></div>"""
        for width in (320, 480):
            for zoom in (100, 200):
                with self.subTest(width=width, zoom=zoom):
                    v.zoom.get.return_value = zoom
                    v.width = width * zoom // 100
                    v.reflow()
                    scale = zoom // 100
                    self.assertEqual(v.rows[0]['size'], round(min(48, width * 0.1)) * scale)
                    self.assertEqual(document_text(v.rows), "Show")
                    self.assertEqual(len(list(find_matches(v.rows, "Show"))), 1)
                    self.assertEqual(len(list(find_matches(v.rows, "Hide"))), 0)
                    self.assertEqual(len(list(find_matches(v.rows, "Ghost"))), 0)
                    self.assertEqual([e[0] for e in v.list_entries("見出し")], ["h2  Show"])
                    self.assertEqual([e[0] for e in v.list_entries("リンク")], ["Show → #a"])
                    v.copy_document()
                    v.root.clipboard_append.assert_called_with("Show")
