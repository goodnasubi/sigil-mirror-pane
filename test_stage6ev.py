"""段6ev　top / baseline の内容位置を保ち、セル自身の枠を背景と同じ区画に描く。"""

import unittest

from test_stage6eu import SEP, after, both, cell, fills, render, row


class CellBoxTests(unittest.TestCase):
    def test_grid_and_stack(self):
        for display in ("table", "inline-table"):
            for align, y in (("top", 1), ("baseline", 1), ("middle", 20), ("bottom", 39)):
                with self.subTest(display=display, align=align):
                    runs = render(row(align), SEP, 320, display)
                    height = 61 if align == "baseline" else 60
                    box = [(0, 0, 32, height)]
                    self.assertEqual(cell(runs, "A"), ((1, y), box))
                    self.assertEqual(fills(runs), box)
                    self.assertEqual(cell(runs, "B")[0], (48, height - 60))
                    self.assertEqual(after(runs), height)
                    stack = render(row(align), SEP, 32, display, after="")
                    self.assertEqual(cell(stack, "A"), ((1, 1), [(0, 0, 32, 22)]))
                    self.assertEqual(fills(stack), [(0, 0, 32, 22)])
                    self.assertEqual(cell(stack, "B")[0], (0, 22))

    def test_baseline_shift_and_extra(self):
        body = row("baseline", others='<span style="font-size:32px">B</span><br>C')
        for style, height in (("", 60), (";height:180px", 180),
                              (";width:160px;table-layout:fixed;min-height:200px", 200)):
            with self.subTest(style=style):
                runs = both(self, body, SEP + style)
                text, frames = cell(runs, "A")
                self.assertEqual(text, (1, 16))
                self.assertEqual(frames, fills(runs))
                self.assertEqual(frames[0][1::2], (0, height))
                self.assertEqual(after(runs), height)

    def test_rowspan(self):
        body = row("top", "<tr><td>E</td></tr>").replace("<td style", '<td rowspan="2" style')
        for style in (SEP, "border-collapse:collapse"):
            with self.subTest(style=style):
                runs = both(self, body, style)
                self.assertEqual(cell(runs, "A"), ((1, 1), [(0, 0, 32, 80)]))
                self.assertEqual(fills(runs), [(0, 0, 32, 80)])
                self.assertEqual(after(runs), 80)

    def test_caption_padding_spacing_colspan(self):
        body = ('<caption>cap</caption><tr><td colspan="2" style="vertical-align:top;'
                'padding:4px;border:2px solid;background-color:red">A</td><td>B<br>C<br>D</td></tr>')
        runs = both(self, body, "border-collapse:separate;border-spacing:20px")
        top = cell(runs, "B")[0][1]
        self.assertGreater(top, 0)
        self.assertEqual(cell(runs, "A"), ((6, top + 6), fills(runs)))
        self.assertEqual(fills(runs)[0][1::2], (top, top + 60))

    def test_nested_frame(self):
        inner = f'<table style="{SEP}"><tr><td style="border:1px solid">A</td></tr></table>'
        runs = both(self, row("top", content=inner), SEP)
        self.assertEqual(cell(runs, "A"), ((2, 2), [(1, 1, 33, 23), (0, 0, 48, 60)]))

    def test_collapse(self):
        for suffix, frame, height in (("", 60, 60), (";height:300px", 300, 300)):
            with self.subTest(suffix=suffix):
                runs = both(self, row("top"), "border-collapse:collapse" + suffix)
                self.assertEqual(cell(runs, "A"), ((1, 1), [(0, 0, 32, frame)]))
                self.assertEqual(fills(runs), [(0, 0, 32, height)])
                self.assertEqual(after(runs), height)

    def test_collapse_hidden_segment(self):
        body = ('<tr><td rowspan="2" style="vertical-align:top;border:1px solid red">A</td>'
                '<td>B<br>C<br>D</td></tr><tr><td style="border-left:hidden">E</td></tr>')
        runs = both(self, body, "border-collapse:collapse")
        borders = next(r["borders"] for r in runs if r["text"] == "A")
        # 右辺だけは下段の hidden が勝つので、上段の下端で止まる。
        self.assertEqual(sorted((line[0], b[1], b[3]) for b in borders for line in b[4]),
                         [(0, 0, 80), (1, 0, 60), (2, 0, 80), (3, 0, 80)])


if __name__ == "__main__":
    unittest.main()
