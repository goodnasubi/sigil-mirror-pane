"""段6an。明示 html・body の属性を文書全体に適用する。"""

import unittest
from unittest.mock import Mock

import test_stage6h
from kagami import Document, MAX_BYTES, RootAttributes, layout
from viewer import document_text, find_matches


class RootTests(unittest.TestCase):
    def test_first_values(self):
        first = b'<html id=r ID=bad><body class=c data-x="" style="color:red">'
        later = (b'<HTML id=bad lang=ja><BODY class=bad data-x=no style="color:blue">'
                 b'<style>html#r[lang=ja]>head+body.c[data-x=""]'
                 b'{font-family:serif;font-size:20px;color:green}'
                 b'body body,html html{display:none}</style>')
        for page in (first + b'<p>A</p>', b'<p>A</p>' + first):
            for k in (1, 2):
                rows = layout(page + later + b'<p>B</p>', 480*k, 100*k)
                self.assertEqual(document_text(rows), "A\nB")
                for row in rows:
                    self.assertEqual((row["family"], row["size"], row["color"]),
                                     ("serif", 20*k, "#ff0000"))

    def test_language(self):
        source = '<p>A<html lang=ja><body lang=en><span>B'
        roots = RootAttributes()
        roots.feed(source)
        roots.close()
        doc = Document(roots=roots.values)
        doc.feed(source)
        self.assertEqual([style.lang for _, style, _ in doc.stack], ["ja", "en", "en", "en"])

    def test_hidden(self):
        for tag in (b'html', b'body'):
            for attr in (b'hidden', b'style="display:none"', b'style="visibility:hidden"'):
                page = (b'A<table><tbody>B<tr><td>C</td></tr></tbody></table>'
                        b'<' + tag + b' ' + attr + b'>D')
                for k in (1, 2):
                    self.assertEqual(document_text(layout(page, 480*k, 100*k)), "")

    def test_opaque(self):
        page = (b'<title>T</title><template><html hidden></template>'
                b'<script>"<body hidden>"</script>A<body style="color:red">')
        rows = layout(page, 480)
        self.assertEqual(document_text(rows), "A")
        self.assertEqual(rows[0]["color"], "#ff0000")

    def test_many_attributes(self):
        attrs = b"".join(b" a%d" % i for i in range(9000))
        page = b'A<body' + attrs + b'><style>body[a8999]{color:red}</style>'
        self.assertEqual(layout(page, 480)[0]["color"], "#ff0000")
        unit = b'<body id=x>'
        page = b'A' + unit*((MAX_BYTES - 32)//len(unit)) + b'<body style="color:red">'
        self.assertEqual(layout(page, 480)[0]["color"], "#ff0000")


class ViewerTests(unittest.TestCase):
    setUp = test_stage6h.FragmentTests.setUp

    def test_body(self):
        v = self.view
        v.directory, v.fragment = [], ""
        v.copy_status = Mock()
        v.data = (b'A<h2 style="padding:3px;border:1px solid red">H</h2>'
                  b'B <a href="#end">C</a> D<p id=end>E</p>F'
                  b'<html lang=ja><body class=page><style>body.page p{display:none}</style>')
        expected = "A\nH\nB C DF"
        for k in (1, 2):
            v.width = 320*k
            v.zoom.get.return_value = 100*k
            v.reflow()
            self.assertEqual(document_text(v.rows), expected)
            self.assertEqual(len(list(find_matches(v.rows, "B C D"))), 1)
            self.assertEqual(v.list_entries("見出し"), [("h2  H", 24*k)])
            self.assertEqual(v.list_entries("リンク"), [("C → #end", 58*k)])
            v.copy_document()
            v.root.clipboard_append.assert_called_with(expected)
            v.selection.anchor, v.selection.cursor = 4, 9
            v.copy_body(None)
            v.root.clipboard_append.assert_called_with("B C D")
