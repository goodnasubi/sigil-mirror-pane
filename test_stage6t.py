"""段6t。隔離した配置と、描画先だけを置き換えた閲覧器で確認する。"""

import unittest
from unittest.mock import Mock

import test_stage6h
from kagami import MAX_BYTES, layout
from viewer import document_text


class HiddenTests(unittest.TestCase):
    def test_hidden(self):
        page = b"""<p>A<span hidden>x</span><span hidden="">x</span>
            <span hidden="hidden">x</span><span hidden="until-found">x</span>
            <span hidden="false" style="display:bad">x</span>
            <span hidden class="show">B</span><em hidden style="display:FLEX">C</em>
            <span aria-hidden="true">D</span></p><style>.show{display:block}</style>"""
        self.assertEqual(document_text(layout(page.replace(b'\n            ', b''), 320)), "ABCD")

    def test_ancestors(self):
        page = (b'<body><custom-box hidden><span style="display:inline">X</span></custom-box>'
                b'<p hidden style="display:inline grid">A</p><p hidden style="display:block inline">X</p>'
                b'<ol><li hidden>X<li>B</ol><p>C<div hidden><p>X</p></div>D</p></body>')
        self.assertEqual(document_text(layout(page, 320)), "A\n1. B\nCD")

    def test_cascade(self):
        page = b"""<p>A</p><p class="on">B</p><p class="off on">C</p>
            <p class="on off" style="display:inline;display:bad">D</p>
            <div><p style="display:grid">E</p></div>
            <p class="later">F</p><style>
            p.off {display:none} .off {display:block} .on {display:flex}
            .later {display:inline} .later, div {display:none;display:wrong}
            p {display:none}</style>"""
        self.assertEqual(document_text(layout(page, 320)), "B\nD")

    def test_visibility(self):
        meta = {}
        page = b"""<p>A<span class="hide"><em>xx</em><b style="visibility:visible">B</b></span>C</p>
            <p style="visibility:collapse">xx</p><p>D</p><p class="hide">x</p>
            <style>span.hide,p.hide{visibility:hidden;visibility:bad;background-color:red}
            .hide{visibility:visible}</style>"""
        rows = layout(page, 64, metadata=meta)
        self.assertEqual([(r["text"], r["x"], r["y"]) for r in rows],
                         [("A", 0, 0), ("B", 48, 0), ("C", 0, 20), ("D", 0, 60)])
        self.assertEqual(meta["height"], 100)
        self.assertEqual(document_text(rows), "AB\nC\nD")

    def test_visible_descendant(self):
        links, anchors = [], {}
        page = (b'<div id="x" style="visibility:hidden"><p>secret</p>'
                b'<a href="ok" style="visibility:hidden">xx<span style="visibility:visible">'
                b'go</span></a></div><p>A</p>')
        rows = layout(page, 320, links=links, anchors=anchors)
        self.assertEqual(document_text(rows), "go\nA")
        self.assertEqual(links, ["ok"])
        self.assertEqual(rows[0]["links"], [0, 0])
        self.assertEqual(anchors, {"x": 20})

    def test_pending_ids_expire(self):
        links, anchors = [], {}
        page = (b'<div id="outer"><div id="x"><p style="visibility:hidden">secret</p></div>'
                b'<p><a id="y" href="bad" style="visibility:hidden">secret</a>A</p></div>')
        rows = layout(page, 320, links=links, anchors=anchors)
        self.assertEqual(document_text(rows), "A")
        self.assertEqual(links, [])
        self.assertEqual(anchors, {"outer": 20})

    def test_template_style(self):
        template = b'<template><style>p{display:none}</style></template>'
        for page in (template + b'<p>A</p>', b'<p>A</p>' + template):
            with self.subTest(page=page):
                self.assertEqual(document_text(layout(page, 320)), "A")

    def test_structure(self):
        page = b"""<table><tr hidden><td>X<tr><td>A<td class="off" colspan="2">X<td>B
            <tr><td style="visibility:collapse">Y<td>C</table><style>.off{display:none}</style>"""
        rows = layout(page, 320)
        self.assertEqual(document_text(rows), "A\u2502B\n\u2502C")
        self.assertEqual([r["x"] for r in rows if r["text"] in ("B", "C")], [32, 32])
        page = (b'<p>A<br hidden><input hidden value="X"><select hidden><option>X</select>'
                b'<img hidden alt="X"><video hidden><source>X</video><iframe hidden></iframe>'
                b'<ruby>B<rt hidden>X</rt></ruby><svg hidden><title>X</title></svg>C</p>')
        self.assertEqual(document_text(layout(page, 320)), "ABC")

    def test_unsupported(self):
        page = b"""<style>#a,p:hover{display:none} div p{display:none} div>p{display:none}
            p+p{display:none} @media all{p{display:none}} p,#x{visibility:hidden}
            p{display:none!important;opacity:0;position:absolute;clip:auto}</style>
            <div><p id="a">A</p><p>B</p></div><template><p>X</p></template>
            <script>Y</script>"""
        self.assertEqual(document_text(layout(page, 320)), "A\nB")

    def test_controls(self):
        controls = []
        page = b'<div hidden><span id="count">0</span><button id="add">+</button></div>'
        self.assertEqual(layout(page, 320, controls=controls), [])
        self.assertEqual(controls, ["counter"])

    def test_many(self):
        page = (b'<p class="x">x</p>' * 2000 + b'<style>' + b'.x{display:none}' * 1800
                + b'</style><p>ok</p>')
        self.assertLessEqual(len(page), MAX_BYTES)
        self.assertEqual(document_text(layout(page, 320)), "ok")


class ViewerTests(unittest.TestCase):
    setUp = test_stage6h.FragmentTests.setUp

    def test_visible_link_to_hidden_parent(self):
        v = self.view
        v.directory = []
        v.fragment = ""
        v.data = (b'<p><a href="#x" style="visibility:hidden">secret'
                  b'<span style="visibility:visible">go</span></a></p>'
                  b'<div id="x" style="visibility:hidden"><span style="visibility:visible">'
                  b'target</span></div>')
        v.reflow()
        self.assertEqual(v.list_entries("リンク"), [("go → #x", 0)])
        v.canvas.canvasy.return_value = 0
        v.canvas.winfo_height.return_value = 200
        v.select_link(1)
        self.assertEqual(v.selected_link, 0)
        self.assertEqual(len(v.canvas_links), 2)
        v.canvas.yview.return_value = (0, 1)
        v.canvas.find_withtag.return_value = (next(iter(v.canvas_links)),)
        v.click(None)
        self.assertEqual(v.fragment, "#x")
        self.assertEqual(len(v.history), 1)
        v.canvas.yview_moveto.assert_called_with(20 / v.height)

    def test_actions(self):
        v = self.view
        v.data = (b'<h1 hidden id="a"><a href="bad">secret</a></h1>'
                  b'<h2 id="b" style="visibility:hidden"><a href="bad">secret</a></h2>'
                  b'<h2 id="c"><a href="ok">go</a></h2>')
        v.reflow()
        self.assertEqual(v.links, ["ok"])
        self.assertEqual(v.list_entries("見出し"), [("h2  go", 30)])
        self.assertEqual(v.list_entries("リンク"), [("go → ok", 30)])
        self.assertEqual(v.anchors, {"c": 30})
        for fragment in ("#a", "#b"):
            v.jump(fragment, remember=True)
        self.assertFalse(v.history)
        v.copy_status = Mock()
        v.copy_document()
        v.root.clipboard_append.assert_called_once_with("go")
        v.find_query, v.find_status, v.matches = Mock(), Mock(), None
        v.find_query.get.return_value = "secret"
        v.find(1)
        self.assertEqual(v.matches, [])
        v.canvas.canvasy.return_value = 0
        v.canvas.winfo_height.return_value = 200
        v.select_link(1)
        self.assertEqual(v.link_boxes, {0: [[0, 30, 48, 60]]})
        self.assertEqual(v.selected_link, 0)
        self.assertEqual(len(v.canvas_links), 2)
        self.assertEqual([call.kwargs["text"] for call in v.canvas.create_text.call_args_list], ["g", "o"])
        v.activate_link = Mock()
        v.canvas.find_withtag.return_value = ()
        v.click(None)
        v.activate_link.assert_not_called()
