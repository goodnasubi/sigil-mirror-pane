"""段6ay　相対セレクターの照合と表示対象。"""

import unittest
from unittest.mock import Mock

import fetch
import kagami
import test_stage6h
from kagami import layout, supports_matches
from viewer import document_text, find_matches


class HasTests(unittest.TestCase):
    def test_relations(self):
        page = (b'<div><p>A<span><b class=x id=i title="a,b"></b></span></p>'
                b'<p>B<b></b></p>text<h2>C</h2><p>D</p></div>')
        cases = {
            'p:has(b)': 'AB', 'p:has( b )': 'AB', 'p:has(>b)': 'B',
            'p:has(+ h2)': 'B', 'p:has(~ h2)': 'AB',
            'p:has(+ p > b:empty)': 'A', 'p:has(> span b, +h2)': 'AB',
            'p:HAS(b.x#i[title^="a,"]:first-child:is(.x,.y))': 'A',
            'p:not(:has(b))': 'D', 'div:has(>p + p ~ h2) > p:last-child': 'D',
            'p:has(b):has(+p)': 'A',
        }
        for selector, expected in cases.items():
            with self.subTest(selector=selector):
                rows = layout(f'<style>{selector}{{color:red}}</style>'.encode() + page, 480)
                self.assertEqual(''.join(r['text'] for r in rows if r['color'] == '#ff0000'),
                                 expected)

    def test_cascade(self):
        rows = layout(b"""<style>
            p:has(b,#absent){color:red} p.x.x{color:blue}
            p:has(#other,b){color:green}
            p:has(i){color:navy!important}
            </style><p class=x>A<b></b></p><p style="color:red">B<b></b></p>
            <p style="color:red">C<i></i></p>
            <p style="color:red!important">D<i></i></p>""", 320)
        self.assertEqual([r['color'] for r in rows],
                         ['#008000', '#ff0000', '#000080', '#ff0000'])

    def test_invalid(self):
        for bad in ('', ' ', 'b,', ',b', 'b, >', '>+b', 'b ~ ~ i', ':has(b)',
                    ':is(b,:has(i))', 'b::after', ':where(b,::before)', 'b,:hover'):
            selector = f'p:has({bad})'
            self.assertFalse(supports_matches(f'selector({selector})'), selector)
            self.assert_following(selector)
        self.assert_following('p:has(b')

    def assert_following(self, selector):
        page = f'<style>p,{selector}{{display:none}}p{{color:red}}</style><p>A<b></b>'
        rows = layout(page.encode(), 320)
        self.assertEqual(rows[0]['color'], '#ff0000', selector)

    def test_conditions_and_boxes(self):
        page = b"""<style>@media(min-width:300px){@supports selector(p:has(>b)){
            p:has(b){--h:40px;height:calc(var(--h) + 2px)!important;
                     padding:3px;width:80px;background-color:red}
            p:has(b)::before{content:"A"}
            }}</style><p style="height:70px">B<b></b></p>C"""
        for z in (1, 2):
            rows = layout(page, 320*z, 100*z)
            self.assertEqual(document_text(rows), "AB\nC")
            self.assertEqual(rows[0]["x"], 3*z)
            self.assertEqual(rows[-1]["y"], 48*z)
            self.assertEqual(rows[0]["fills"][0][2], 86*z)

    def test_table_relocation(self):
        body = '<table><p>X<b></b></p><tr><td>Y</td></tr></table><p>Z</p>'
        cases = {
            'table:has(td){display:none}': 'Z',
            'table{display:none}table:has(td){display:block}': 'Y\nZ',
            'div{display:none}div:has(td){display:block}': 'Y\nZ',
            'div:has(td){visibility:hidden}': 'Z',
        }
        for rule, expected in cases.items():
            html = '<style>' + rule + 'p:has(b){display:none}</style>'
            if rule.startswith('div'):
                html += '<div>' + body.replace('<p>Z', '<p style="visibility:visible">Z') + '</div>'
            else:
                html += body
            for zoom in (100, 200):
                with self.subTest(rule=rule, zoom=zoom):
                    self.assertEqual(document_text(layout(html.encode(), 480, zoom)), expected)

    def test_limits(self):
        self.assertEqual((fetch.SECONDS, fetch.REDIRECTS, kagami.MAX_BYTES, kagami.SECONDS),
                         (10, 5, 65536, 2))
        css = b'<style>div:has(i),b:has(~i){color:red}</style>'
        page = css + b'<div>'*1200 + b'A<i></i>' + b'</div>'*1200 + b'<b></b>'*7000
        self.assertLess(len(page), kagami.MAX_BYTES)
        self.assertEqual(layout(page, 320)[0]['color'], '#ff0000')


class ViewerTests(unittest.TestCase):
    setUp = test_stage6h.FragmentTests.setUp

    def test_table_targets(self):
        v = self.view
        v.directory, v.fragment, v.copy_status = [], "", Mock()
        for rule, expected in ((b'table:has(td){display:none}', 'Z'),
                               (b'table{display:none}table:has(td){display:block}', 'Y\nZ')):
            v.data = (b'<style>' + rule + b'h2:has(b){display:none}</style>'
                      b'<table><h2><a href="#x">X</a><b></b></h2><tr><td>Y</td></tr></table>'
                      b'<h2><a href="#z">Z</a></h2>')
            for zoom in (100, 200):
                with self.subTest(rule=rule, zoom=zoom):
                    v.zoom.get.return_value = zoom
                    v.reflow()
                    self.assertEqual(document_text(v.rows), expected)
                    for letter in "XYZ":
                        self.assertEqual(len(list(find_matches(v.rows, letter))), expected.count(letter))
                    self.assertEqual([e[0] for e in v.list_entries("見出し")], ["h2  Z"])
                    self.assertEqual([e[0] for e in v.list_entries("リンク")], ["Z → #z"])
                    v.copy_document()
                    v.root.clipboard_append.assert_called_with(expected)

    def test_targets(self):
        v = self.view
        v.directory, v.fragment, v.copy_status = [], "", Mock()
        v.data = b"""<style>h2:has([hidden]){display:none!important}
            a:has(i){visibility:hidden!important}
            :has(>b){display:block!important;visibility:visible!important}</style>
            <h2>X<i hidden></i></h2><a href="#y">Y<i></i></a>
            <h2 hidden>Z</h2><h2 hidden>Head<b></b></h2>
            <a style="display:none;visibility:hidden" href="#x">Go<b></b></a>"""
        for z in (100, 200):
            v.zoom.get.return_value = z
            v.reflow()
            self.assertFalse(list(find_matches(v.rows, "Y")))
            self.assertEqual(len(list(find_matches(v.rows, "Go"))), 1)
            self.assertEqual([e[0] for e in v.list_entries("見出し")], ["h2  Head"])
            self.assertEqual([e[0] for e in v.list_entries("リンク")], ["Go → #x"])
            v.copy_document()
            v.root.clipboard_append.assert_called_with("Head\nGo")
            v.selection.anchor, v.selection.cursor = 5, 7
            v.copy_body(None)
            v.root.clipboard_append.assert_called_with("Go")
