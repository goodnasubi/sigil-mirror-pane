"""段6bf。行内要素へのクラス指定等の適用一貫化と残り行内要素の整備。"""

import time
import unittest
from unittest.mock import Mock

import test_stage6h
from kagami import MAX_BYTES, layout
from viewer import document_text, find_matches


class InlineClassAndStyleTests(unittest.TestCase):
    def test_class_applies_consistently_across_inline_elements(self):
        tags = [
            "span", "em", "strong", "a", "code", "b", "i", "dfn", "tt", "strike",
            "acronym", "big", "font", "nobr", "rb", "rtc", "small", "sub", "sup",
            "mark", "time", "abbr", "cite", "q", "kbd", "samp", "var", "ins",
            "del", "s", "u", "bdi", "bdo", "data", "custom-inline",
        ]
        css = (
            ".hit { color: #cc1122; background-color: #eef5ff; "
            "font-weight: bold; font-style: italic; text-decoration: underline; }"
        )
        parts = []
        for idx, tag in enumerate(tags):
            extra = ' href="#x"' if tag == "a" else ""
            parts.append(f'<p><{tag} class="hit"{extra}>{chr(65 + (idx % 26))}</{tag}></p>')
        page = f"<style>{css}</style>{''.join(parts)}".encode()
        for factor in (1, 2):
            rows = layout(page, 1200 * factor, 100 * factor, links=[])
            self.assertEqual(len(rows), len(tags))
            for tag, row in zip(tags, rows):
                with self.subTest(tag=tag, zoom=100 * factor):
                    self.assertEqual(row["color"], "#cc1122")
                    self.assertEqual(row["background"], "#eef5ff")
                    self.assertTrue(row.get("bold"))
                    self.assertTrue(row.get("italic"))
                    self.assertTrue(row.get("underline"))

    def test_id_inline_important_and_css_variables(self):
        page = b"""<style>
            :root { --accent: #1166aa; --bg: #ffeedd; }
            .cls { color: #222222; background-color: #cccccc; font-weight: normal; font-style: normal; }
            #b1 { color: var(--accent); background-color: var(--bg); }
            #i1 { color: #008800 !important; font-style: normal !important; }
            #dfn1 { color: var(--accent); text-decoration: line-through; }
        </style>
        <p>
            <b id="b1" class="cls">A</b>
            <i id="i1" class="cls" style="color:#ff0000;font-style:italic">B</i>
            <dfn id="dfn1" style="background-color:var(--bg)">C</dfn>
            <b style="color:#aa00aa;font-weight:normal">D</b>
            <i style="color:#00aaaa;font-style:normal">E</i>
        </p>"""
        for factor in (1, 2):
            rows = layout(page, 640 * factor, 100 * factor)
            by_text = {r["text"].strip(): r for r in rows if r["text"].strip()}
            self.assertEqual(by_text["A"]["color"], "#1166aa")
            self.assertEqual(by_text["A"]["background"], "#ffeedd")
            self.assertFalse(by_text["A"].get("bold"))
            self.assertEqual(by_text["B"]["color"], "#008800")
            self.assertFalse(by_text["B"].get("italic"))
            self.assertEqual(by_text["C"]["color"], "#1166aa")
            self.assertEqual(by_text["C"]["background"], "#ffeedd")
            self.assertTrue(by_text["C"].get("strike"))
            self.assertTrue(by_text["C"].get("italic"))
            self.assertEqual(by_text["D"]["color"], "#aa00aa")
            self.assertFalse(by_text["D"].get("bold"))
            self.assertEqual(by_text["E"]["color"], "#00aaaa")
            self.assertFalse(by_text["E"].get("italic"))

    def test_cascade_specificity_order_inheritance_and_at_rules(self):
        page = b"""<style>
            .parent { color: #334455; font-family: serif; }
            b { color: #111111; }
            .x { color: #222222; }
            b.x { color: #333333; }
            @media (min-width: 200px) {
                i.m { color: #0055aa; }
            }
            @supports (color: red) {
                dfn.s { color: #007700; }
            }
            .box { container-type: inline-size; --tone: warm; }
            @container (min-width: 150px) and style(--tone: warm) {
                .box b.c { color: #bb4400; }
                .box i.c { background-color: #ffeeaa; }
            }
        </style>
        <div class="parent">
            <b class="x">A</b>
            <i class="m">B</i>
            <dfn class="s">C</dfn>
            <div class="box"><b class="c">D</b><i class="c">E</i></div>
            <b class="inh"><span>F</span></b>
        </div>"""
        for factor in (1, 2):
            rows = layout(page, 320 * factor, 100 * factor)
            by_text = {r["text"].strip(): r for r in rows if r["text"].strip()}
            self.assertEqual(by_text["A"]["color"], "#333333")
            self.assertEqual(by_text["A"]["family"], "serif")
            self.assertEqual(by_text["B"]["color"], "#0055aa")
            self.assertEqual(by_text["C"]["color"], "#007700")
            self.assertEqual(by_text["D"]["color"], "#bb4400")
            self.assertEqual(by_text["E"]["background"], "#ffeeaa")
            self.assertEqual(by_text["F"]["color"], "#111111")
            self.assertTrue(by_text["F"].get("bold"))

    def test_invalid_values_ignored_without_breaking_subsequent_rules(self):
        page = b"""<style>
            b.ok {
                color: not-a-color;
                font-weight: 999;
                font-style: sideways;
                text-decoration: wavy;
                background-color: #12345;
                unknown-prop: 123px;
                color: #123456;
            }
            i.after { color: #654321; }
        </style>
        <p><b class="ok">A</b><i class="after">B</i></p>"""
        rows = layout(page, 320)
        self.assertEqual(rows[0]["color"], "#123456")
        self.assertTrue(rows[0].get("bold"))
        self.assertEqual(rows[1]["color"], "#654321")
        self.assertTrue(rows[1].get("italic"))


class RemainingInlineElementsTests(unittest.TestCase):
    def test_default_rendering_and_overrides(self):
        page = (
            b'<p style="font-weight:normal;font-style:normal">'
            b'<b>B</b><i>I</i><dfn>D</dfn><tt>T</tt><strike>S</strike>'
            b'<big>G</big><small>M</small>'
            b'<acronym title=" HyperText ">H</acronym>'
            b'<font class="f">F</font><nobr>N</nobr>'
            b'<ruby><rb>R</rb><rtc>C</rtc></ruby></p>'
            b'<style>.f{color:#990000}</style>'
        )
        for factor in (1, 2):
            rows = layout(page, 640 * factor, 100 * factor)
            by_text = {r["text"]: r for r in rows if r["text"]}
            self.assertTrue(by_text["B"].get("bold"))
            self.assertTrue(by_text["ID"].get("italic"))
            self.assertTrue(all(by_text["T"]["code"]))
            self.assertTrue(by_text["S"].get("strike"))
            self.assertEqual(by_text["G"]["size"], 20 * factor)
            self.assertEqual(by_text["M"]["size"], 12 * factor)
            self.assertEqual(by_text["F"]["color"], "#990000")
            self.assertEqual([r["decoration"] for r in rows if r.get("decoration")], ["（HyperText）"])
            self.assertEqual(document_text(rows), "BIDTSGMHFNRC")

    def test_big_small_nesting_and_explicit_size(self):
        page = (
            b'<p><big>A<small>B</small></big>'
            b'<big style="font-size:14px">C</big>'
            b'<span style="font-size:44px"><big>D</big></span></p>'
        )
        for factor in (1, 2):
            rows = layout(page, 640 * factor, 100 * factor)
            self.assertEqual([r["size"] for r in rows], [20 * factor, 12 * factor, 14 * factor, 48 * factor])

    def test_strike_and_pseudo_elements(self):
        page = (
            b'<style>b.p::before{content:"["}i.p::after{content:"]"}'
            b'strike.none{text-decoration:none}</style>'
            b'<p><b class="p">A</b><i class="p">B</i>'
            b'<strike class="none">C</strike><strike><ins>D</ins></strike></p>'
        )
        rows = layout(page, 320)
        self.assertEqual(document_text(rows), "[AB]CD")
        by_text = {r["text"]: r for r in rows}
        self.assertFalse(by_text["C"].get("strike"))
        self.assertTrue(by_text["D"].get("strike"))
        self.assertTrue(by_text["D"].get("underline"))

    def test_inline_ignores_block_positioning_and_keeps_stage6be_layout(self):
        page = b"""<style>
            .box { position: relative; width: 200px; height: 80px; }
            .abs { position: absolute; top: 10px; left: 20px; z-index: 2; }
            b.bad, i.bad { position: fixed; top: 50px; float: right; z-index: 9; color: #cc0000; }
        </style>
        <div class="box"><p><b class="bad">A</b><i class="bad">B</i></p><div class="abs">C</div></div>"""
        rows = layout(page, 320, viewport_height=400)
        by_text = {r["text"]: r for r in rows}
        self.assertEqual(by_text["A"]["color"], "#cc0000")
        self.assertEqual(by_text["B"]["color"], "#cc0000")
        self.assertNotIn("fixed", by_text["A"])
        self.assertNotIn("fixed", by_text["B"])
        self.assertEqual((by_text["C"]["x"], by_text["C"]["y"]), (20, 10))
        self.assertEqual(by_text["C"].get("z"), 2)

    def test_link_existing_behavior_and_class_override(self):
        links = []
        page = (
            b'<style>.red{color:#cc0000}.plain{text-decoration:none}</style>'
            b'<p><a href="#one"><b>One</b></a> '
            b'<a href="#two" class="red plain"><i>Two</i></a></p>'
        )
        rows = layout(page, 320, links=links)
        self.assertEqual(links, ["#one", "#two"])
        self.assertEqual(document_text(rows), "One Two")
        self.assertTrue(rows[0].get("bold"))
        self.assertEqual(rows[0]["links"], [0, 0, 0])
        self.assertNotIn("link_decoration", rows[0])
        two = [r for r in rows if r["text"] == "Two"][0]
        self.assertEqual(two["color"], "#cc0000")
        self.assertTrue(two.get("italic"))
        self.assertFalse(two.get("link_decoration", True))
        self.assertEqual(two["links"], [1, 1, 1])

    def test_limits_deep_nesting_64kib(self):
        tags = b'<b class="x"><i class="y"><dfn><tt><strike>'
        page = (b'<style>.x{color:#112233}.y{background-color:#eeeeee}</style>'
                + tags * ((MAX_BYTES - 120) // len(tags)) + b'X').ljust(MAX_BYTES)
        for zoom in (100, 200):
            start = time.monotonic()
            row, = layout(page, 64 * (zoom // 100), zoom)
            self.assertLess(time.monotonic() - start, 2)
            self.assertEqual(row["text"], "X")
            self.assertEqual(row["color"], "#112233")
            self.assertEqual(row["background"], "#eeeeee")
            self.assertTrue(row.get("bold") and row.get("italic") and row.get("strike"))
            self.assertTrue(row["code"][0])


class ViewerTests(unittest.TestCase):
    setUp = test_stage6h.FragmentTests.setUp

    def test_hidden_search_copy_lists_and_zoom(self):
        v = self.view
        v.directory, v.fragment = [], ""
        v.find_bar, v.find_query, v.find_status, v.copy_status = Mock(), Mock(), Mock(), Mock()
        hidden = (
            b'<h2><a href="bad"><b class="c">secret</b>'
            b'<acronym title="no">X</acronym></a></h2>'
        )
        v.data = (
            b'<style>.c{color:#cc0000}.hide{display:none}.vis{visibility:hidden}</style>'
            b'<h2><a href="#end"><b class="c">A</b><i class="c">B</i>'
            b'<acronym title="Note">C</acronym></a></h2>'
            b'<p id="end"><dfn>D</dfn><strike>E</strike><big>F</big></p>'
            b'<p><b hidden>H1</b><i class="hide">H2</i><dfn class="vis">H3</dfn></p>'
            + b'<div hidden>' + hidden + b'</div>'
            + b'<div class="hide">' + hidden + b'</div>'
            + b'<div class="vis">' + hidden + b'</div>'
        )
        for factor in (1, 2):
            v.width = 640 * factor
            v.zoom.get.return_value = 100 * factor
            v.canvas.reset_mock()
            v.reflow()
            self.assertEqual(v.links, ["#end"])
            self.assertEqual(v.list_entries("見出し"), [("h2  ABC", 0)])
            self.assertEqual(v.list_entries("リンク"), [("ABC → #end", 0)])
            self.assertEqual([r["decoration"] for r in v.rows if r.get("decoration")], ["（Note）"])
            self.assertEqual(v.rows[0]["color"], "#cc0000")
            self.assertEqual(v.rows[1]["color"], "#cc0000")
            v.copy_document()
            v.root.clipboard_append.assert_called_with("ABC\nDEF")
            v.selection.anchor, v.selection.cursor = 1, 5
            v.copy_body(None)
            v.root.clipboard_append.assert_called_with("BC\nD")
            v.matches = None
            v.find_query.get.return_value = "ABC"
            v.find(1)
            self.assertEqual(len(v.matches), 1)
            for forbidden in ("Note", "secret", "H1", "H2", "H3"):
                self.assertFalse(list(find_matches(v.rows, forbidden)))


if __name__ == "__main__":
    unittest.main()
