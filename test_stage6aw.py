"""段6aw　内容高さと切り捨て後の本文操作。"""

import unittest
from unittest.mock import Mock

import test_stage6h
from kagami import layout, supports_matches
from viewer import document_text, find_matches


def render(html, scale=1):
    return layout(html.encode(), 320 * scale, 100 * scale)


class HeightTests(unittest.TestCase):
    def test_sizes(self):
        for css, height in [
            ("height:3em", 48), ("min-height:3rem", 48),
            ("height:60px;max-height:40px", 40),
            ("height:60px;max-height:40px;min-height:50px", 50),
            ("height:40px;max-height:40px;min-height:40px", 40),
            ("height:50px;height:auto;min-height:40px;min-height:auto", 20),
            ("height:50px;max-height:25px;max-height:none", 50),
            ("height:50px;height:-1px;height:7;height:none;height:bad", 50),
            ("height:50%;min-height:80%;max-height:1%;overflow:clip", 20),
            ("height:99999999999999999999999px", 16384),
        ]:
            with self.subTest(css=css):
                rows = render(f'<p style="{css}"><span style="height:99px">A</span></p>B')
                self.assertEqual(rows[-1]["y"], height)

    def test_container(self):
        for z in (1, 2):
            rows = render('<div style="height:120px;max-height:100px">'
                          '<p style="height:calc(50% + 2px)">A</p>B</div>C', z)
            self.assertEqual([r["y"] for r in rows], [0, 52*z, 100*z])
            rows = render('<div style="height:100px"><div><p style="height:80%">A</p>B</div></div>', z)
            self.assertEqual(rows[-1]["y"], 20*z)
            rows = render('<div style="min-height:30px"></div>B', z)
            self.assertEqual(rows[-1]["y"], 30*z)

    def test_paint(self):
        for z in (1, 2):
            a, b = render('<p style="height:40px;padding:3px;border:2px solid blue;'
                          'margin:1px;background-color:red">A</p>B', z)
            self.assertEqual((a["y"], b["y"]), (6*z, 52*z))
            self.assertEqual(a["fills"][0], [z, z, 319*z, 51*z, "#ff0000"])
            self.assertEqual(a["borders"][0][:4], a["fills"][0][:4])

    def test_empty_box(self):
        for css in ("height:0", "max-height:50px"):
            for border in (0, 2):
                with self.subTest(css=css, border=border):
                    box, b = render(f'<div style="{css};padding:10px;background-color:red;'
                                    f'border:{border}px solid blue"></div>B')
                    bottom = 20 + 2 * border
                    self.assertEqual(b["y"], bottom)
                    self.assertEqual(box["fills"][0], [0, 0, 320, bottom, "#ff0000"])
                    if border:
                        self.assertEqual(box["borders"][0][:4], [0, 0, 320, bottom])

    def test_clipped_table_copy(self):
        for body, expected in (("A<br>B", "A│C\nB│\nD"),
                               ("A<br>B<br>E", "A│C\nB│\nE│\nD")):
            rows = render('<table><tr><td><div style="height:20px;overflow:hidden">'
                          f'{body}</div></td><td>C</td></tr></table>D')
            self.assertEqual(document_text(rows), expected)
            self.assertEqual(rows[-1]["y"], 20)

    def test_clipped_table_cells(self):
        rows = render('<table><tr><td><div style="height:20px;overflow:clip">A<br>B</div></td>'
                      '<td><div style="height:20px;overflow:hidden">C<br>E</div></td></tr></table>D')
        self.assertEqual(document_text(rows), "A│C\nB│E\nD")
        self.assertEqual([r["y"] for r in rows if r["text"] == "│" and not r.get("clipped")], [0])

    def test_overflow(self):
        for value in ("visible", "auto", "scroll", "hidden", "clip"):
            clip = value in ("hidden", "clip")
            rows = render(f'<div style="max-height:20px;overflow:{value};overflow:bad">'
                          'A<br>B<br>C</div>D')
            self.assertEqual(rows[-1]["y"], 20 if clip else 60)
            self.assertEqual(document_text(rows), "A\nB\nC\nD")
            self.assertEqual("".join(r["text"] for r in rows if not r.get("clipped")),
                             "AD" if clip else "ABCD")

    def test_nested_clip(self):
        anchors, headings = {}, []
        rows = layout(b'<div style="height:20px;overflow:clip"><div style="height:100px;'
                      b'background-color:red;border:1px solid blue">A<br>B<h2 id=x>C</h2>'
                      b'</div></div>D', 320, anchors=anchors, headings=headings)
        self.assertEqual(rows[0]["fills"][0][3], 20)
        self.assertEqual(rows[0]["borders"][0][3], 20)
        self.assertNotIn(2, [line[0] for line in rows[0]["borders"][0][4]])
        self.assertEqual(anchors["x"], 20)
        self.assertEqual(headings, [["h2", "C", 20]])
        self.assertEqual(document_text(rows), "A\nB\nC\nD")

    def test_conditions(self):
        for value in ("height:calc(1px)", "min-height:50%", "max-height:none",
                      "height:auto", "overflow:var(--o)", "overflow:clip"):
            self.assertTrue(supports_matches(f"({value})"))
        for value in ("height:none", "max-height:auto", "height:-1px", "overflow:overlay"):
            self.assertFalse(supports_matches(f"({value})"))
        rows = render("""<style>
            @media (min-width:300px){@supports (height:3em) and (overflow:hidden){
              #x:before{content:'A';display:block;height:calc(var(--h) + 2px)}
              p:before{height:90px} #x{height:100px}
            }}</style><p id=x style="--h:40px;height:80px">B</p>C""")
        self.assertEqual([r["y"] for r in rows], [0, 42, 80])


class ViewerTests(unittest.TestCase):
    setUp = test_stage6h.FragmentTests.setUp

    def test_clipped_text(self):
        v = self.view
        v.directory, v.fragment, v.copy_status = [], "", Mock()
        for z, overflow in ((100, "hidden"), (200, "clip")):
            v.data = (f'<div style="height:0;overflow:{overflow}"><h2>Head</h2>'
                      '<a href="#x">Go</a><span hidden>X</span><span style="display:none">Y</span>'
                      '<span style="visibility:hidden">Z</span></div>End').encode()
            v.zoom.get.return_value = z
            v.canvas.reset_mock()
            v.reflow()
            expected = "Head\nGo\nEnd"
            self.assertEqual(v.canvas.create_text.call_count, 3)
            self.assertEqual(len(list(find_matches(v.rows, "Go"))), 1)
            self.assertEqual(v.list_entries("見出し")[0][0], "h2  Head")
            self.assertEqual(v.list_entries("リンク")[0][0], "Go → #x")
            v.copy_document()
            v.root.clipboard_append.assert_called_with(expected)
            v.selection.anchor, v.selection.cursor = 5, 7
            v.copy_body(None)
            v.root.clipboard_append.assert_called_with("Go")
