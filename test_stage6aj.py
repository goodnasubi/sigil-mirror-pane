"""段6aj。head の兄弟履歴と暗黙の body を確認する。"""

import unittest

import test_stage6ah
from kagami import Document, Stylesheet, layout
from test_stage6ai import RED, BLUE


class TreeTests(unittest.TestCase):
    colors = test_stage6ah.SelectorTests.colors

    def test_after_head(self):
        for body in (b'<body>', b''):
            with self.subTest(body=body):
                self.colors(b"""<html><head></head>
                    <title>T</title><base><link><style>
                    title~body, style~body, link~body, base~body, meta+body,
                    head+p, body body {display:none}
                    head+body>p {color:red} head~body>div {color:blue}
                    </style><meta>""" + body + b'<p>A</p><div>B</div>', [RED, BLUE])

    def test_head_children(self):
        # 描画されない style に対する照合結果を直接確認する。
        class Sheet(Stylesheet):
            def match(self, tag, attributes, parent, position=None):
                props, state = super().match(tag, attributes, parent, position)
                if tag == "style":
                    self.result = props
                return props, state

        css = Sheet()
        css.add("html>head#h>title+meta+style {color:red}")
        doc = Document(css=css)
        doc.feed('<head id=h><title>T</title></head><meta><style></style>')
        doc.close()
        self.assertEqual(css.result["color"], RED)

    def test_omissions(self):
        for head in (b'', b'<head></head>', b'<head><meta>', b'<meta>', b'<meta></head>'):
            with self.subTest(head=head):
                self.colors(head + b"""<p>A</p><div>B</div><style>
                    head+p, html>p, body body {display:none}
                    html>body>p {color:red} head+body>div {color:blue}
                    </style>""", [RED, BLUE])

    def test_body_content(self):
        self.colors(b"""<head></head>text<meta><p>A</p><style>
            body>meta+p {color:red} body>style+div {color:blue}
            </style><div>B</div>""", ["#000000", RED, BLUE])
        self.colors(b"""<body id=b><meta><p>A</p><style>
            head+body#b>meta+p {color:red}</style>""", [RED])
        self.colors(b"""<style>body p{display:none}</style>
            <frameset><noframes><p>A</p></noframes></frameset>""", ["#000000"])

    def test_inheritance(self):
        for k in (1, 2):
            rows = layout(b"""<style>head+body{color:red;font-family:serif}</style>
                <section><p>A</p></section>""", 320*k, 100*k)
            self.assertEqual([(r["text"], r["color"], r["family"]) for r in rows],
                             [("A", RED, "serif")])
