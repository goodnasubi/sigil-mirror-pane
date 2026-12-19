"""段6ad。文字装飾、行揃え、行高と本文操作。"""

import unittest
from unittest.mock import Mock

import test_stage6h
from kagami import MAX_BYTES, layout
from viewer import document_text, find_matches


class TypographyTests(unittest.TestCase):
    def test_cascade_and_inheritance(self):
        page = b"""<style>
            section {font-weight:normal;text-align:right}
            .a {font-weight:500;text-align:left}
            section.a {font-weight:600;font-style:italic;text-align:center;line-height:2}
            </style><section class="a"><p><strong>A</strong><em>B</em></p>
            <figure style="text-align:right"><span>C</span></figure></section>"""
        for k in (1, 2):
            rows = layout(page, 160 * k, 100 * k)
            self.assertEqual(document_text(rows), "AB\nC")
            self.assertTrue(all(r["bold"] and r["italic"] for r in rows))
            self.assertEqual(rows[0]["x"], 64 * k)
            self.assertEqual(rows[-1]["y"], 32 * k)
            self.assertEqual(rows[-1]["x"], 144 * k)

    def test_overrides(self):
        rows = layout(b'<p style="font-weight:bold;font-style:italic">'
                      b'<strong style="font-weight:normal">A</strong>'
                      b'<em style="font-style:normal">B</em>'
                      b'<ins style="text-decoration:none">C</ins>'
                      b'<del style="text-decoration:underline">D</del>'
                      b'<u style="text-decoration:line-through">E</u></p>'
                      b'<table><tr><th style="font-weight:500">F</th></tr></table>', 320)
        self.assertFalse(rows[0]["bold"])
        self.assertFalse(rows[1].get("italic"))
        self.assertFalse(rows[2].get("underline"))
        self.assertTrue(rows[3]["underline"])
        self.assertFalse(rows[3].get("strike"))
        self.assertTrue(rows[4]["strike"])
        self.assertFalse(rows[4].get("underline"))
        self.assertFalse(rows[5]["bold"])

    def test_invalid(self):
        page = b'<p><ins>A</ins><del>B</del></p><p>C</p>'
        css = b'''<style>p,ins,del{font-weight:950;font-style:reverse;text-align:middle;
                 text-decoration:blink;line-height:-2px}</style>'''
        self.assertEqual(layout(css + page, 120), layout(page, 120))

    def test_justify(self):
        for k in (1, 2):
            rows = layout(b'<p style="text-align:justify;line-height:150%">ABCDE</p>',
                          56 * k, 100 * k)
            self.assertEqual([(r["x"], r["y"]) for r in rows],
                             [(0, 0), (20 * k, 0), (40 * k, 0), (0, 24 * k)])
            self.assertEqual(document_text(rows), "ABC\nDE")
            self.assertEqual(len(list(find_matches(rows, "ABC"))), 1)

    def test_table_and_list(self):
        page = b'<ul><li>L</ul><table><tr><td>A<br>B</td><td>C</td></tr></table>'
        styled = b'<style>table,ul {line-height:40px;font-weight:bold}</style>' + page
        for k in (1, 2):
            rows = layout(styled, 320 * k, 100 * k)
            self.assertEqual(document_text(rows), document_text(layout(page, 320 * k, 100 * k)))
            self.assertEqual(rows[2]["y"], 80 * k)
            self.assertTrue(rows[0]["bold"])

    def test_deep_and_large(self):
        start = b'<div style="line-height:' + b'9' * 5000 + b'px;font-style:italic">'
        end = b'A<br>B'
        page = start + b'<div>' * ((MAX_BYTES - len(start + end)) // 5) + end
        for k in (1, 2):
            rows = layout(page.ljust(MAX_BYTES), 96 * k, 100 * k)
            self.assertEqual(rows[1]["y"], 64 * k)
            self.assertTrue(rows[1]["italic"])


class ViewerTests(unittest.TestCase):
    setUp = test_stage6h.FragmentTests.setUp

    def test_body(self):
        v = self.view
        v.directory, v.fragment = [], ""
        v.copy_status = Mock()
        hidden = b'<h2><a href="bad">X</a></h2>'
        v.data = (b'<main style="font-weight:bold;font-style:italic;text-align:right;line-height:2">'
                  b'<h2 style="text-decoration:underline line-through">A</h2>'
                  b'<a href="#end" style="text-decoration:none">BC</a><p id="end">D</p>' +
                  b''.join(b'<section ' + attr + b'>' + hidden + b'</section>' for attr in
                           (b'hidden', b'style="display:none"', b'style="visibility:hidden"')) +
                  b'<details><summary>S</summary>' + hidden + b'</details></main>')
        for k in (1, 2):
            v.width = 320 * k
            v.zoom.get.return_value = 100 * k
            v.reflow()
            self.assertEqual(v.list_entries("見出し"), [("h2  A", 0)])
            self.assertEqual(v.list_entries("リンク"), [("BC → #end", 48 * k)])
            self.assertTrue(v.rows[0]["strike"] and v.rows[0]["underline"])
            face = next(c.kwargs["font"] for c in v.canvas.create_text.call_args_list
                        if c.kwargs["text"] == "B")
            self.assertEqual(face[2:], ("bold", "italic"))
            self.assertFalse(list(find_matches(v.rows, "X")))
            self.assertEqual(len(list(find_matches(v.rows, "BC"))), 1)
            v.copy_document()
            v.root.clipboard_append.assert_called_with("A\nBC\nD\nS")
            v.selection.anchor, v.selection.cursor = 2, 6
            v.copy_body(None)
            v.root.clipboard_append.assert_called_with("BC\nD")
            v.canvas.canvasy.return_value = 0
            v.canvas.winfo_height.return_value = 200
            v.select_link(1)
            self.assertEqual(v.selected_link, 0)
            v.canvas.yview.return_value = (0, 1)
            item = next(item for item, target in v.canvas_links.items() if target == 0)
            v.canvas.find_withtag.return_value = (item,)
            v.click(None)
            self.assertEqual(v.fragment, "#end")
