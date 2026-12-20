"""段6ax　宣言ごとの重要度と表示対象。"""

import unittest
from unittest.mock import Mock

import fetch
import kagami
import test_stage6h
from kagami import layout, supports_matches
from viewer import document_text, find_matches


class ImportantTests(unittest.TestCase):
    def test_cascade(self):
        rows = layout(b"""<style>
            p {color:blue ! \tImPoRtAnT  ;color:red}
            #a {color:red} p {color:red}
            .b {color:green!important} p {color:navy ! iMpOrTaNt}
            .c {color:red!important;color:green!important}
            .c {color:blue!important}
            </style><p id=a style="color:red">A</p><p class=b>B</p>
            <p class=c>C</p><p class=c style="color:lime!important;color:red">D</p>""", 320)
        self.assertEqual([r["color"] for r in rows],
                         ["#000080", "#008000", "#0000ff", "#00ff00"])

    def test_invalid_and_quoted(self):
        rows = layout(b"""<style>
            p{color:green;color:red!wrong;color:red!important!important;
              color:red!important blue;color:!red;--x:red!bad;font-size:18px}
            p:before{content:"a!important";content:"b"}
            p:after{content:"!important"!important;content:"c"}
            span{color:var(--x,blue)}
            </style><p>A<span>B</span></p>""", 320)
        self.assertEqual(document_text(rows), "bAB!important")
        self.assertEqual(rows[0]["size"], 18)
        self.assertEqual(rows[0]["color"], "#008000")
        self.assertIn("#0000ff", [r["color"] for r in rows])

    def test_conditions_and_boxes(self):
        for decl in ("color:red", "width:var(--w)", "height:calc(2px + 1em)"):
            self.assertTrue(supports_matches(f"({decl} ! IMPORTANT)"))
        for decl in ("display:ruby-base-container", "color:bad", "height:-1px", "unknown:x"):
            self.assertFalse(supports_matches(f"({decl}!important)"))
        page = b"""<style>@media(min-width:300px){@supports (height:40px !important){
            p{--h:40px!important;height:calc(var(--h) + 2px)!important;
              padding:3px!important;padding-left:5px!important;width:80px!important;
              background-color:red!important}
            p:before{content:"A"!important}
            #x:before{content:"X"}
            }}</style><p id=x style="--h:90px;height:70px;padding:0;width:10px">B</p>C"""
        for z in (1, 2):
            rows = layout(page, 320*z, 100*z)
            self.assertEqual(document_text(rows), "AB\nC")
            self.assertEqual(rows[0]["x"], 5*z)
            self.assertEqual(rows[-1]["y"], 48*z)
            self.assertEqual(rows[0]["fills"][0][2], 88*z)

    def test_limits(self):
        self.assertEqual((fetch.SECONDS, fetch.REDIRECTS, kagami.MAX_BYTES, kagami.SECONDS),
                         (10, 5, 65536, 2))


class ViewerTests(unittest.TestCase):
    setUp = test_stage6h.FragmentTests.setUp

    def test_targets(self):
        v = self.view
        v.directory, v.fragment, v.copy_status = [], "", Mock()
        v.data = b"""<style>.off{display:none!important}.hide{visibility:hidden!important}
            .on{display:block!important;visibility:visible!important}</style>
            <h2 class=off style="display:block">X</h2><a class=hide href="#y">Y</a>
            <h2 hidden>Z</h2><h2 hidden class=on>Head</h2>
            <a class=on style="display:none;visibility:hidden" href="#x">Go</a>"""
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
