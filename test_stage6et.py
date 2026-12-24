"""段6et　表のセルの塗り範囲・下地・ほかの描画位置の回帰。"""

import unittest

from kagami import layout


RED, BLUE = "#ff0000", "#0000ff"


def render(body, style="", width=320, display="table"):
    html = f'<table style="display:{display};{style}">{body}</table><p>after</p>'
    return layout(html.encode(), width, 100)


def fills(runs):
    return [f for r in runs for f in r.get("fills", ())]


def geometry(runs):
    return ([(r["text"], r.get("decoration"), r["x"], r["y"] + r.get("dy", 0))
             for r in runs if r["text"] or r.get("decoration")],
            [b for r in runs for b in r.get("borders", ())])


class CellBackgroundTests(unittest.TestCase):
    def test_padding_height_and_geometry(self):
        body = ('<tr><td style="background-color:red;padding:3px;border:1px solid black">A</td>'
                '<th style="background-color:#00F">B</th></tr>')
        plain = body.replace("background-color:red;", "").replace("background-color:#00F", "")
        for width, expected in [(320, [[0, 0, 32, 120, RED], [48, 0, 64, 120, BLUE]]),
                                (32, [[0, 0, 32, 64, RED], [0, 64, 32, 120, BLUE]])]:
            for mode in ("separate", "collapse"):
                style = f"border-collapse:{mode};height:120px;border-spacing:0"
                for display in ("table", "inline-table"):
                    with self.subTest(width=width, mode=mode, display=display):
                        runs = render(body, style, width, display)
                        self.assertEqual(fills(runs), expected)
                        self.assertEqual(geometry(runs), geometry(render(plain, style, width, display)))

    def test_span_spacing_caption_and_fixed_layout(self):
        body = ('<caption>C</caption><tr><td colspan="2" style="background-color:#ff0000">A</td></tr>'
                '<tr><td rowspan="2" style="background-color:blue">B</td><td>X</td></tr><tr><td>Y</td></tr>')
        for display in ("table", "inline-table"):
            runs = render(body, "width:160px;table-layout:fixed;min-height:180px;border-spacing:32px 20px", 320, display)
            self.assertEqual(fills(runs), [[0, 20, 160, 60, RED], [0, 80, 64, 180, BLUE]])

    def test_vertical_alignment_moves_content_not_border(self):
        # 段6eu: middle / bottom の枠は、背景と同じセル箱（行の高さ全体）に固定される（段6et では枠が文字と一緒に動いていた）。
        for align in ("middle", "bottom"):
            runs = render(f'<tr><td style="vertical-align:{align};border:1px solid;background-color:red">A</td>'
                          '<td>B<br>C<br>D</td></tr>')
            self.assertEqual(fills(runs), [[0, 0, 32, 60, RED]])
            self.assertEqual(geometry(runs)[1][0][:4], [0, 0, 32, 60])

    def test_transparent_cell_reveals_nearest_layer(self):
        for layers, expected in [
                ("", "#ffff00"),
                ('<colgroup style="background-color:purple"><col></colgroup>', "#800080"),
                ('<colgroup style="background-color:purple"><col style="background-color:blue"></colgroup>', BLUE),
                ('<col style="background-color:blue"><tbody style="background-color:green">', "#008000"),
                ('<col style="background-color:blue"><tbody style="background-color:green"><tr style="background-color:red">', RED)]:
            body = layers + ("" if "<tr" in layers else "<tr>") + '<td style="background-color:transparent">A</td></tr>'
            if "<tbody" in body:
                body += "</tbody>"
            runs = render(body, "background-color:yellow")
            self.assertTrue(fills(runs), layers)
            self.assertEqual(fills(runs)[-1], [0, 0, 16, 20, expected])
            self.assertFalse(next(r for r in runs if r["text"] == "A").get("background"))

    def test_opacity_uses_column_row_or_table(self):
        for layers, expected in [("<tr>", "#ff8000"), ('<col style="background-color:blue"><tr>', "#800080"),
                                 ('<col style="background-color:blue"><tr style="background-color:green">', "#804000")]:
            body = layers + '<td style="opacity:0.5;background-color:red">A</td><td>B</td></tr>'
            for width in (32, 320):
                runs = render(body, "height:100px;background-color:yellow", width)
                self.assertEqual([c for l, t, r, b, c in fills(runs) if l == t == 0][-1], expected)
                self.assertFalse(next(r for r in runs if r["text"] == "A").get("background"))

    def test_inner_table_on_top(self):
        runs = render('<tr><td style="background-color:red"><table><tr><td style="background-color:blue">'
                      'B</td></tr></table></td></tr>')
        self.assertEqual(fills(runs), [[0, 0, 16, 20, RED], [0, 0, 16, 20, BLUE]])

    def test_empty_and_hidden_cells(self):
        body = '<tr><td style="background-color:red"></td><td style="visibility:hidden;background-color:blue">B</td><td>C</td></tr>'
        self.assertEqual(fills(render(body)), [[0, 0, 16, 20, RED]])
        self.assertEqual(fills(render(body, "empty-cells:hide")), [])
