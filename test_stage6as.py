"""段6as　幅・字下げ・間隔・透明度・大文字小文字の変換。"""

import unittest
from unittest.mock import Mock

import test_stage6h
from kagami import layout
from viewer import document_text, find_matches


def paragraph(css, text="abcdefghij", width=160, zoom=100):
    return layout(f'<p style="{css}">{text}</p>'.encode(), width, zoom)


class LayoutTests(unittest.TestCase):
    def test_width(self):
        for css, count in [
            ("width:3em", 3), ("width:2rem", 2), ("width:64px", 4),
            ("width:50%", 5), ("width:20%;width:auto", 10),
            ("max-width:20%;max-width:none", 10), ("max-width:31px", 1),
            ("width:0;min-width:60%;max-width:30%", 6),
            ("min-width:120%", 10), ("width:0", 1), ("width:200%", 10),
            ("width:48px;width:-1px;width:4;width:calc(1px + 2)", 3),
        ]:
            with self.subTest(css=css):
                self.assertEqual(len(paragraph(css)[0]["text"]), count)
        rows = layout(b'<div style="width:50%"><p style="width:50%">'
                      b'<span style="width:1px">abcd</span>', 192)
        self.assertEqual(document_text(rows), "abc\nd")

    def test_indent_and_zoom(self):
        for z in (1, 2):
            rows = layout(b'<div style="width:6em;text-indent:25%"><p>abcdefghijk',
                          192*z, 100*z)
            self.assertEqual([(r["x"], r["text"]) for r in rows],
                             [(24*z, "abcd"), (0, "efghij"), (0, "k")])
            rows = paragraph("padding-left:12px;text-indent:-8px;width:32px",
                             "abcd", 160*z, 100*z)
            self.assertEqual([r["x"] for r in rows], [4*z, 12*z])
            self.assertEqual(paragraph("text-indent:-500%")[0]["x"], 0)

    def test_spacing(self):
        for z in (1, 2):
            for sign in (1, -1):
                css = f"letter-spacing:{sign*2}px;word-spacing:{sign*4}px"
                rows = paragraph(css, "a b", 160*z, 100*z)
                self.assertEqual([r["x"] for r in rows], [0, (16+sign*2)*z, (32+sign*8)*z])
                self.assertEqual(document_text(rows), "a b")
                self.assertEqual(len(list(find_matches(rows, "a b"))), 1)
        self.assertEqual(document_text(paragraph("letter-spacing:4px", "abcd", 56)), "abc\nd")
        self.assertEqual(document_text(paragraph("letter-spacing:-4px", "abcd", 52)), "abcd")
        self.assertEqual(paragraph("letter-spacing:2px;letter-spacing:normal;word-spacing:5%"),
                         paragraph(""))

    def test_opacity(self):
        for value, color, bg in [("-1", "#ffffff", "#ffffff"), ("0%", "#ffffff", "#ffffff"),
                                 (".5", "#808080", "#ff8080"), ("50%", "#808080", "#ff8080"),
                                 ("1", "#000000", "#ff0000"), ("200%", "#000000", "#ff0000")]:
            row = paragraph(f"background-color:red;opacity:{value};opacity:4px")[0]
            self.assertEqual((row["color"], row["background"]), (color, bg))
        rows = paragraph("opacity:0", 'A<b hidden>X</b><span style="display:none">Y</span>'
                         '<span style="visibility:hidden">Z</span>B')
        self.assertEqual(document_text(rows), "AB")
        self.assertEqual(paragraph("opacity:.5", '<span style="opacity:.5">A</span>')[0]["color"],
                         "#bfbfbf")

    def test_border_opacity(self):
        for html in ('<p style="border:2px solid red;opacity:0">abc</p>',
                     '<div style="opacity:0"><p style="border:2px solid red">abc</p></div>',
                     '<span style="border:2px solid red;opacity:0">abc</span>'):
            with self.subTest(html=html):
                row, = layout(html.encode(), 160)
                self.assertEqual(row["text"], "abc")
                self.assertEqual(row["borders"][0][-1],
                                 [[i, 2, "solid", "#ffffff"] for i in range(4)])
        row, = paragraph("opacity:.5;color:red;border:2px solid red;"
                         "border-top-color:currentcolor;border-left-color:transparent", "abc")
        self.assertEqual(row["borders"][0][-1],
                         [[i, 2, "solid", "#ff8080"] for i in range(3)])

    def test_cascade(self):
        page = b'''<style>div{--w:3em;--case:uppercase}
            #x{width:var(--w);text-transform:var(--case)}
            @media(min-width:150px){p{width:2px}#x{letter-spacing:1px}}
            </style><div><p id=x style="text-transform:lowercase;text-transform:bad;
            width:16px!important;letter-spacing:normal">AbCd'''
        self.assertEqual(document_text(layout(page, 160)), "abc\nd")
        self.assertEqual(document_text(paragraph("text-transform:capitalize",
                         "heLLo wo<span>rld</span> test", 400)), "HeLLo World Test")
        self.assertEqual(document_text(paragraph("text-transform:uppercase",
                         'a<span style="text-transform:none">bC</span>d')), "AbCD")

    def test_media_and_variables(self):
        page = b"""<style>div{--space:2px;--alpha:50%;--indent:10%}
            @media (min-width:150px){p{letter-spacing:var(--space);opacity:var(--alpha);
            text-indent:var(--indent);text-transform:uppercase}}
            </style><div><p>abc"""
        self.assertEqual(layout(page, 160)[0],
                         dict(tag="p", text="ABC", x=16, y=0, color="#808080", advance=18, size=16))
        self.assertEqual(layout(page, 160, 200), paragraph("", "abc", 160, 200))

    def test_extreme(self):
        page = b'<p style="width:0;letter-spacing:999999px">'.ljust(65536, b"a")
        self.assertEqual(len(layout(page, 160, 200)), len(page.split(b">")[1]))
        huge = "9"*1000
        rows = paragraph(f"width:{huge}em;min-width:{huge}%;text-indent:{huge}px;"
                         f"letter-spacing:{huge}px;word-spacing:-{huge}rem", "a b", 160, 200)
        self.assertEqual("".join(r["text"] for r in rows), "a b")
        self.assertTrue(all(0 <= r["x"] <= 128 for r in rows))


class ViewerTests(unittest.TestCase):
    setUp = test_stage6h.FragmentTests.setUp

    def test_decoration_opacity(self):
        v = self.view
        v.directory, v.fragment, v.code_family = [], "", None
        v.data = (b'<blockquote style="opacity:.5"><code>x</code></blockquote>'
                  b'<div style="opacity:0"><blockquote><code>y</code></blockquote></div>'
                  b'<blockquote><span style="opacity:0">z</span></blockquote>')
        v.reflow()
        fills = [(call.kwargs["tags"][-1], call.kwargs["fill"])
                 for call in v.canvas.create_rectangle.call_args_list
                 if call.kwargs.get("tags", (None,))[-1] in ("quote", "background")]
        self.assertEqual(fills, [("quote", "#b2bac4"), ("background", "#f4f6fa"),
                                 ("quote", "#ffffff"), ("background", "#ffffff"),
                                 ("quote", "#657589")])

    def test_transformed_text(self):
        v = self.view
        v.directory, v.fragment = [], ""
        v.copy_status = Mock()
        v.data = (b'<style>@media screen{div{opacity:0;text-transform:uppercase;'
                  b'letter-spacing:2px;word-spacing:3px}}</style>'
                  b'<div><h2>Head</h2><a href="#a">go now</a><p hidden>secret</p></div>')
        for z in (1, 2):
            v.width = 480
            v.zoom.get.return_value = 100*z
            v.reflow()
            expected = "HEAD\nGO NOW"
            self.assertEqual(document_text(v.rows), expected)
            self.assertEqual(v.selection.cells[8].x, 57*z)
            self.assertEqual(len(list(find_matches(v.rows, "GO NOW"))), 1)
            self.assertFalse(list(find_matches(v.rows, "go now")))
            self.assertEqual([e[0] for e in v.list_entries("見出し")], ["h2  HEAD"])
            self.assertEqual([e[0] for e in v.list_entries("リンク")], ["GO NOW → #a"])
            v.copy_document()
            v.root.clipboard_append.assert_called_with(expected)
            v.selection.anchor, v.selection.cursor = 5, len(expected)
            v.copy_body(None)
            v.root.clipboard_append.assert_called_with("GO NOW")
