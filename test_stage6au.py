"""段6au　数式と既存の宣言・配置との組み合わせ。"""

import unittest

from kagami import declarations, layout, pixels, supports_matches
from viewer import document_text, find_matches


class CalculationTests(unittest.TestCase):
    def test_units_and_precedence(self):
        for expr, expected in [
            ("calc(1rem + 12pt * 2 - (2em + 8px) / 4)", 38),
            ("calc(2 * min(1em, 30%) + max(12pt, 1px))", 48),
            ("clamp(12px, 50% - 4px, 100px)", 76),
            ("clamp(40px, 2px, 20px)", 40),
            ("calc(100px / 2 / 5)", 10),
            ("calc(0.4px + 0.4px)", 1),
        ]:
            with self.subTest(expr=expr):
                self.assertTrue(supports_matches(f"(width:{expr})"))
                self.assertEqual(pixels(declarations("width:" + expr)["width"], 160, 1), expected)

    def test_zoom_and_cascade(self):
        page = b"""<style>div{width:75%;--unit:12pt}
            @media screen{@supports (width:calc(var(--unit) * 2)){
            #a{max-width:calc(50% + 16px);width:calc(1px);color:red}
            p{width:calc(2px);color:blue}}}
            .gone{display:none}.invisible{visibility:hidden}</style>
            <div><p id=a style="width:calc(var(--unit) * 8);text-indent:calc(25% - 4px)">abcdefghi</p>
            <p class=gone style="width:calc(20px)">X</p>
            <p hidden style="font-size:max(10px,20px)">X</p>
            <p class=invisible style="margin:calc(5px)">X</p></div>"""
        for z in (1, 2):
            rows = layout(page, 256*z, 100*z)
            self.assertEqual(rows[0]["color"], "#ff0000")
            self.assertEqual(rows[0]["x"], 44*z)
            self.assertEqual(document_text(rows), "abcd\nefghi")
            self.assertTrue(find_matches(rows, "efg"))

    def test_supports_variable_types(self):
        self.assertTrue(supports_matches("(width:calc(var(--n) * var(--length)))"))
        self.assertFalse(supports_matches("(width:calc(var(--n) * 2px * 2em))"))
        self.assertFalse(supports_matches("(width:calc(var(--n) / 0))"))
        self.assertFalse(supports_matches("(opacity:calc(var(--n) + 1px))"))
        self.assertFalse(supports_matches("(width:calc(var(--n) + 1))"))

    def test_box_and_type(self):
        for z in (1, 2):
            def render(css):
                return layout(f'<p style="{css}">a b<br>c d</p>'.encode(), 160*z, 100*z)
            self.assertEqual(render("margin:0 calc(10% - 2px);padding:calc(1px + 2px) 4px;"
                                    "font-size:clamp(8px,150%,48px);line-height:calc(100% + 8px);"
                                    "letter-spacing:calc(3px - 1px);word-spacing:max(1px,3px);"
                                    "opacity:calc(25% * 2);font-weight:calc(700)"),
                             render("margin:0 14px;padding:3px 4px;font-size:24px;line-height:32px;"
                                    "letter-spacing:2px;word-spacing:3px;opacity:50%;font-weight:700"))

    def test_bad_declarations(self):
        for expr in ("calc(1px * 2em)", "calc(2px / (2 - 2))", "calc(2px / 1px)",
                     "min(2px, 1)", "calc(1 + 2px)", "calc(1vh)", "calc(foo(1px))",
                     "calc(2px+3px)", "calc(1px,2px)", "max()", "clamp(2px,3px)",
                     "calc(1px) garbage", "calc(1px", "calc((2px", "calc(" + "9"*400 + "px)"):
            with self.subTest(expr=expr):
                self.assertFalse(supports_matches(f"(width:{expr})"))
                css = f"width:32px;width:{expr};color:red"
                self.assertEqual(declarations(css), {"width": (32, False), "color": "#ff0000"})
        self.assertFalse(supports_matches("(height:calc(1px))"))
        self.assertFalse(supports_matches("(letter-spacing:calc(10%))"))
        rows = layout(b"<style>p{width:calc((2px;color:red}div{color:blue}</style><p>a</p><div>b", 160)
        self.assertEqual([r["color"] for r in rows], ["#ff0000", "#0000ff"])

    def test_variables_and_bounds(self):
        page = b"""<style>p{--a:var(--a);width:calc(var(--a) * 2);
            padding:calc(var(--missing) + 2px);font-size:calc(var(--x,12pt) * 1000);
            margin-left:calc(999999999999px)}</style><p>abc"""
        rows = layout(page, 240)
        self.assertEqual((rows[0]["size"], rows[0]["x"], rows[0]["text"]), (48, 32, "abc"))
        for n in (32, 33, 5000):
            css = "width:" + "calc("*n + "1px" + ")"*n
            self.assertEqual(bool(declarations(css)), n <= 32)
        nested = "<p style='" + css + ";color:red'>ok"
        self.assertEqual(layout(nested.encode(), 160)[0]["color"], "#ff0000")
        long_sum = "min-width:calc(" + "1px + "*650 + "1px)"
        self.assertEqual(declarations(long_sum)["min-width"], (651, False))
        for n in (4096, 4097):
            css = "width:calc(" + " "*(n-9) + "1px)"
            self.assertEqual(bool(declarations(css)), n == 4096)
        self.assertEqual(document_text(layout(("<p style='" + css + "'>ok").encode(), 160)), "ok")
