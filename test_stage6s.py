"""段6s。隔離した配置と Tk の描画順を確認する。"""

import os
import unittest

import test_viewer
from kagami import layout


class StyleTests(unittest.TestCase):
    def test_cascade(self):
        rows = layout(b"""
            <p class="b a">A<span class="b a">B</span></p>
            <p class="B">C</p><p>D</p>
            <p class="b" style="color:orange;color:red;color:bad;font-size:10px">E</p>
            <style>P.b, em {color:navy} .a {color:lime;font-size:20px}
            .b {color:#abc} .b {color:#F3a;color:teal!important}
            p {color:gray} p {color:blue;bad;color:broken}</style>""", 500)
        self.assertEqual([(r["text"], r["color"], r["size"]) for r in rows], [
            ("A", "#000080", 20), ("B", "#ff33aa", 20), ("C", "#0000ff", 16),
            ("D", "#0000ff", 16), ("E", "#ff0000", 10)])

    def test_background(self):
        rows = layout(b"""
            <div style="color:ORANGE;font-size:30px;background-color:#456">
            <p>A<span style="background-color:lime">B</span>
            <em style="background-color:transparent;color:transparent">C</em></p></div>
            <p style="background-color:transparent">D</p>
            <style>em,p {background-color:yellow} div p {color:red}</style>""", 400)
        self.assertEqual([r.get("background") for r in rows],
                         ["#ffff00", "#00ff00", "#ffff00", None])
        for row in rows[:3]:
            self.assertEqual((row["color"], row["size"]), ("#ffa500", 30))

    def test_names(self):
        names = "black silver gray white maroon red purple fuchsia green lime olive yellow navy blue teal aqua orange"
        html = "".join(f'<p style="color:{name}">x</p>' for name in names.split())
        self.assertEqual([r["color"] for r in layout(html.encode(), 50)], [
            "#000000", "#c0c0c0", "#808080", "#ffffff", "#800000", "#ff0000",
            "#800080", "#ff00ff", "#008000", "#00ff00", "#808000", "#ffff00",
            "#000080", "#0000ff", "#008080", "#00ffff", "#ffa500"])

    def test_sizes(self):
        html = b'''<h1 style="font-size:8px">A<span style="font-size:48px">B</span>CD</h1>
                   <p style="font-size:7px;font-size:49px;font-size:2em;font-size:12pt;font-size:20%">E</p>'''
        for factor in (1, 2):
            rows = layout(html, 64 * factor, 100 * factor)
            self.assertEqual([(r["text"], r["x"], r["y"], r["size"]) for r in rows],
                             [(text, x * factor, y * factor, size * factor)
                              for text, x, y, size in [
                                  ("A", 0, 0, 8), ("B", 8, 0, 48), ("C", 56, 0, 8),
                                  ("D", 0, 60, 8), ("E", 0, 70, 16)]])

    def test_unsupported(self):
        rows = layout(b'''<link rel="stylesheet" href="https://example.invalid/a.css">
            <style>@import "x"; p {color:green}
            #x, p {color:red} p .x {color:red} div>p {color:red}
            p+p {color:red} p:hover {color:red} .x.y {color:red}
            @media all {p {color:red} @supports (a:b) {p {color:red}} p {color:red}}
            p {color:red !important;display:none;content:";color:red;";margin:2px}
            </style><div><p id="x" class="x y">ok</p></div>''', 100)
        self.assertEqual(rows, [dict(tag="p", text="ok", color="#008000", x=0, y=0, size=16)])

    def test_many_rules(self):
        rules = "".join(f".c{i}{{color:red}}" for i in range(1800))
        html = f"<style>{rules}</style>" + '<p class="c1799 c1">X</p>' * 1200
        self.assertLessEqual(len(html), 65536)
        rows = layout(html.encode(), 200)
        self.assertEqual(len(rows), 1200)
        self.assertTrue(all(r["color"] == "#ff0000" for r in rows))


@unittest.skipUnless(os.environ.get("DISPLAY"), "X ディスプレイが必要")
class BackgroundTests(unittest.TestCase):
    setUp = test_viewer.CanvasTests.setUp

    def test_layers(self):
        self.path.write_bytes(b'<p><a href="next" style="background-color:red;font-size:20px">ab</a></p>')
        self.view.load(self.path)
        self.view.select_link(1)
        self.view.find_query.set("ab")
        self.view.find(1)
        canvas = self.canvas
        background, = canvas.find_withtag("background")
        self.assertEqual(canvas.coords(background), [0, 0, 40, 25])
        self.assertEqual(canvas.itemcget(background, "fill"), "#ff0000")
        match, = canvas.find_withtag("match")
        focus, = canvas.find_withtag("link_focus")
        items = canvas.find_all()
        self.assertLess(items.index(background), items.index(match))
        self.assertEqual(len(self.view.canvas_links), 2)
        for item in self.view.canvas_links:
            self.assertIn("underline", canvas.itemcget(item, "font"))
            self.assertLess(items.index(match), items.index(item))
            self.assertLess(items.index(item), items.index(focus))
        self.view.copy_document()
        self.assertEqual(self.root.clipboard_get(), "ab")
