"""段6ex　vertical-align 未指定でもセル自身の枠を背景と同じ区画に描く。"""

import unittest
from itertools import product

from kagami import layout
from test_stage6ew import COLLAPSE, EXTRA, after, both, cell, fills, lines, render


class UnspecifiedCellTests(unittest.TestCase):
    def test_frame_background_and_text(self):
        for mode, extra, display, width, align in product(
                ("separate", "collapse"), ("", EXTRA), ("table", "inline-table"),
                (320, 32), (None, "top", "baseline", "middle", "bottom")):
            with self.subTest(mode=mode, extra=extra, display=display, width=width, align=align):
                va = f"vertical-align:{align};" if align else ""
                body = (f'<tr><td style="{va}border:1px solid #000;background-color:red">A</td>'
                        '<td>B<br>C<br>D</td></tr>')
                runs = render(body, f"border-spacing:0;border-collapse:{mode}{extra}", width, display, "<p>Z</p>")
                if width == 32:
                    bottom = 131 if extra else 22
                    text_y = 1
                    end = 300 if extra else 82
                    self.assertEqual(cell(runs, "B")[0], (0, bottom))
                else:
                    # baseline 指定時だけ隣の文字も 1px 下がる。
                    bottom = end = 300 if extra else (61 if align == "baseline" else 60)
                    text_y = {"middle": (bottom - 20) // 2, "bottom": bottom - 21}.get(align, 1)
                    self.assertEqual(cell(runs, "B")[0], (48, int(align == "baseline")))
                box = (0, 0, 32, bottom)
                self.assertEqual(cell(runs, "A"), ((1, text_y), [box]))
                self.assertEqual(fills(runs), [box])
                self.assertEqual(cell(runs, "Z")[0], (0, end))

    def test_rowspan_and_hidden(self):
        body = ('<tr><td rowspan="2" style="border:1px solid red;background-color:red">A</td>'
                '<td>B<br>C<br>D</td></tr><tr><td style="border-left:hidden">E</td></tr>')
        for mode in ("separate", "collapse"):
            with self.subTest(mode=mode):
                runs = both(self, body, "border-spacing:0;border-collapse:" + mode)
                self.assertEqual(lines(runs, "A"), [(0, 0, 80), (1, 0, 60 if mode == "collapse" else 80),
                                                     (2, 0, 80), (3, 0, 80)])
                self.assertEqual(fills(runs), [(0, 0, 32, 80)])
                self.assertEqual(after(runs), 80)

    def test_stronger_short_cell_wins_entire_edge(self):
        body = ('<tr><td style="border:1px solid blue">A<br>C<br>D</td>'
                '<td style="border:3px solid red">B</td></tr>')
        runs = both(self, body, COLLAPSE)
        self.assertNotIn(1, [side for side, _, _ in lines(runs, "A")])
        self.assertIn((3, 0, 62), lines(runs, "B"))

    def test_fixed_colspan_caption_and_padding(self):
        body = ('<caption>cap</caption><tr><td colspan="2" style="border:2px solid red;'
                'padding:4px;background-color:red">A</td><td>B<br>C<br>D</td></tr>')
        for extra in ("", ";min-height:300px"):
            with self.subTest(extra=extra):
                runs = both(self, body, "border-spacing:0;width:240px;table-layout:fixed" + extra)
                (x, y), frames = cell(runs, "A")
                self.assertEqual(frames, fills(runs))
                self.assertEqual((x, y), (6, frames[0][1] + 6))
                self.assertEqual((frames[0][1], frames[0][3]), (20, 300 if extra else 80))
                self.assertEqual(after(runs), frames[0][3])

    def test_nested_table(self):
        body = ('<tr><td><table style="border-spacing:0"><tr><td style="border:1px solid red">A</td>'
                '<td>B<br>C<br>D</td></tr></table></td></tr>')
        runs = both(self, body, "border-spacing:0")
        self.assertEqual(cell(runs, "A"), ((1, 1), [(0, 0, 32, 60)]))
        self.assertEqual(after(runs), 60)

    def test_css_table_cells(self):
        for display in ("table", "inline-table"):
            with self.subTest(display=display):
                html = (f'<div style="display:{display};border-spacing:0"><div style="display:table-row">'
                        '<div style="display:table-cell;border:1px solid red;background-color:red">A</div>'
                        '<div style="display:table-cell">B<br>C<br>D</div></div></div><p>after</p>')
                runs = layout(html.encode(), 320, 100)
                self.assertEqual(cell(runs, "A"), ((1, 1), [(0, 0, 32, 60)]))
                self.assertEqual(after(runs), 60)
