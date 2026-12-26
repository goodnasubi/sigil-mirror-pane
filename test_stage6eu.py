"""段6eu　vertical-align: middle / bottom で、セルの枠・背景はセル箱全体に固定し、内容だけを揃える。

仕様の整理（この環境ではネットワーク制限で仕様本文を直接参照できず、docs/spec の段6br・6bx・6es・6et の記録と
CSS 2.1 §17.5.3 の記憶に依拠）:
- CSS 2.1 §17.5.3 / CSS Tables 3: セルの箱は行の高さいっぱいに広がり、枠・背景もその箱に描かれる。
  vertical-align（baseline / top / middle / bottom）が決めるのは、セルの箱の中での内容の位置だけ（定義あり）。
- 本ビューアは段6br 以来、middle / bottom のセルの枠を文字と一緒に動かしていた（セル箱ではなく内容の高さの枠が寄る）。
  段6et でセルの背景が行全体に塗られるようになり、背景は行全体・枠と文字は寄った位置という食い違いが残っていた。
  本段は middle / bottom の枠をセル箱（行の高さ全体、rowspan なら跨ぐ行全体）に固定し、内容（文字）だけを揃える。
- top / baseline の枠は現行（内容の高さ）のまま。表の外寸・行の高さ・後続要素の位置は変えない。
比べるのは、同じ指定・同じ内容の display:table と inline-table の、セルの枠の矩形・文字の位置・背景・後続要素の y。
"""

import unittest

from kagami import layout

RED = "#ff0000"
SEP = "border-collapse:separate;border-spacing:0"


def render(body, style="", width=320, display="table", before="", after="<p>after</p>"):
    return layout(f'{before}<table style="display:{display};{style}">{body}</table>{after}'.encode(), width, 100)


def cell(runs, text):
    """そのセルの文字の位置 (x, y) と、枠（セル自身の枠の矩形）の一覧。"""
    run = next(r for r in runs if r["text"] == text)
    return (run["x"], run["y"] + run.get("dy", 0)), [tuple(b[:4]) for b in run.get("borders", ())]


def after(runs):
    return next(r for r in runs if r["text"] == "after")["y"]


def fills(runs):
    return [tuple(f[:4]) for r in runs for f in r.get("fills", ())]


def both(testcase, body, style="", width=320, **kw):
    a, b = (render(body, style, width, d, **kw) for d in ("table", "inline-table"))
    for name in ("A", "B", "after"):
        testcase.assertEqual(cell(a, name) if name != "after" else after(a),
                             cell(b, name) if name != "after" else after(b), (name, style))
    testcase.assertEqual(fills(a), fills(b), style)
    return a


def row(align, extra="", content="A", others="B<br>C<br>D", style_td="border:1px solid #000;background-color:red"):
    return (f'<tr><td style="vertical-align:{align};{style_td}">{content}</td><td>{others}</td></tr>'
            f'{extra}')


class CellBoxTests(unittest.TestCase):
    def test_frame_and_background_cover_the_row_and_only_the_content_aligns(self):
        # 行は 3 行分（60）、A は 1 行分（枠込み 22）。middle / bottom の枠・背景は行の高さ全体（0〜60）で、文字だけが寄る。
        for align, text_y in (("middle", 20), ("bottom", 39)):
            with self.subTest(align=align):
                runs = both(self, row(align), SEP)
                text, frames = cell(runs, "A")
                self.assertEqual(text, (1, text_y))
                self.assertEqual(frames, [(0, 0, 32, 60)])
                self.assertEqual(fills(runs), [(0, 0, 32, 60)])
                self.assertEqual(after(runs), 60)

    def test_top_and_baseline_cover_the_row(self):
        # 段6ev: top / baseline の枠も背景と同じ行全体。
        for align, rows_h in (("top", 60), ("baseline", 61)):
            with self.subTest(align=align):
                runs = both(self, row(align), SEP)
                text, frames = cell(runs, "A")
                self.assertEqual((text, frames), ((1, 1), [(0, 0, 32, rows_h)]))
                self.assertEqual(fills(runs), [(0, 0, 32, rows_h)])
                self.assertEqual(after(runs), rows_h)

    def test_outer_geometry_does_not_depend_on_vertical_align(self):
        # 表の外寸・行の高さ・後続要素の位置・文字（A 以外）の位置は、vertical-align の値で変わらない。
        base = render(row("top"), SEP)
        for align in ("middle", "bottom"):
            runs = render(row(align), SEP)
            self.assertEqual(after(runs), after(base))
            self.assertEqual(cell(runs, "B"), cell(base, "B"))
            self.assertEqual(fills(runs), fills(base))

    def test_padding_and_thick_borders(self):
        for align in ("middle", "bottom"):
            with self.subTest(align=align):
                runs = both(self, row(align, style_td="border:3px solid #000;padding:4px;background-color:red"), SEP)
                _, frames = cell(runs, "A")
                self.assertEqual(frames[0][1], 0)
                self.assertEqual(frames[0][3], after(runs))              # 行の下端まで（後続要素に接する）
                self.assertEqual(fills(runs), [(0, 0, 32, after(runs))])

    def test_border_spacing_keeps_the_box_within_its_row(self):
        for align in ("middle", "bottom"):
            with self.subTest(align=align):
                spaced = both(self, row(align), "border-collapse:separate;border-spacing:20px")
                top = both(self, row("top"), "border-collapse:separate;border-spacing:20px")
                _, frames = cell(spaced, "A")
                _, plain = cell(top, "A")
                self.assertEqual(frames[0][1], plain[0][1])              # 上端は行の上端（間隔の内側）
                self.assertEqual(frames[0][3] - frames[0][1], 60)       # 行の高さ全体
                self.assertEqual(after(spaced), after(top))

    def test_missing_border_has_no_frame_to_fix(self):
        # 枠のないセルは何も描かない（背景だけ行全体）。文字の揃えは変わらない。
        runs = both(self, row("bottom", style_td="background-color:red"), SEP)
        text, frames = cell(runs, "A")
        self.assertEqual((text, frames), ((0, 40), []))
        self.assertEqual(fills(runs), [(0, 0, 16, 60)])


class SpanAndStretchTests(unittest.TestCase):
    def test_rowspan_box_is_the_whole_spanned_rows(self):
        body = lambda align: ('<tr><td rowspan="2" style="vertical-align:%s;border:1px solid #000;background-color:red">A</td>'
                              '<td>B<br>C<br>D</td></tr><tr><td>E</td></tr>' % align)
        for align, text_y in (("middle", 30), ("bottom", 59)):
            with self.subTest(align=align):
                runs = both(self, body(align), SEP)
                text, frames = cell(runs, "A")
                self.assertEqual(text, (1, text_y))
                self.assertEqual(frames, [(0, 0, 32, 80)])
                self.assertEqual(fills(runs), [(0, 0, 32, 80)])
                self.assertEqual(after(runs), 80)

    def test_stretched_rows_align_the_content_inside_the_stretched_cell_box(self):
        # height の余りで行が高くなったとき、セル箱は伸びた行（0〜170）。枠・背景はそこまで、文字もその中で揃う。
        body = lambda align: row(align, '<tr><td>E</td><td>E</td></tr>')
        for align, text_y in (("middle", 75), ("bottom", 149)):
            with self.subTest(align=align):
                runs = both(self, body(align), SEP + ";height:300px")
                text, frames = cell(runs, "A")
                self.assertEqual(text, (1, text_y))
                self.assertEqual(frames, [(0, 0, 32, 170)])
                self.assertEqual(fills(runs), [(0, 0, 32, 170)])
                self.assertEqual(after(runs), 300)
        # 上寄せの文字の位置は変わらない（段6bw・6es の現行）。
        top = both(self, body("top"), SEP + ";height:300px")
        self.assertEqual(cell(top, "A")[0], (1, 1))

    def test_rowspan_with_extra_keeps_the_box_to_the_last_row(self):
        body = lambda align: ('<tr><td rowspan="2" style="vertical-align:%s;border:1px solid #000">A</td><td>B</td></tr>'
                              '<tr><td>E</td></tr>' % align)
        for align, text_y in (("middle", 140), ("bottom", 279)):
            with self.subTest(align=align):
                runs = both(self, body(align), SEP + ";height:300px")
                text, frames = cell(runs, "A")
                self.assertEqual(text, (1, text_y))
                self.assertEqual(frames, [(0, 0, 32, 300)])
                self.assertEqual(after(runs), 300)

    def test_min_height_and_fixed_layout(self):
        for style in ("min-height:300px", "width:160px;table-layout:fixed;height:300px"):
            with self.subTest(style=style):
                runs = both(self, row("bottom", '<tr><td>E</td><td>E</td></tr>'), SEP + ";" + style)
                _, frames = cell(runs, "A")
                self.assertEqual(frames[0][1], 0)
                self.assertEqual(frames[0][3], 170)
                self.assertEqual(after(runs), 300)


class CollapseAndOtherTests(unittest.TestCase):
    def test_collapse_frame_is_the_row_box_without_extra(self):
        body = lambda align: ('<tr><td style="vertical-align:%s;border:1px solid #00f">A</td>'
                              '<td style="border:3px solid #f00">B<br>C<br>D</td></tr>' % align)
        for align, text_y in (("middle", 23), ("bottom", 45)):
            with self.subTest(align=align):
                runs = both(self, body(align), "border-collapse:collapse")
                text, frames = cell(runs, "A")
                self.assertEqual(text, (1, text_y))
                self.assertEqual(frames, [(0, 0, 32, 66)])               # 行の高さ全体（B の枠と同じ高さ）
                self.assertEqual(cell(runs, "B")[1], [(48, 0, 80, 66)])
                self.assertEqual(after(runs), 66)

    def test_collapse_with_extra_frames_the_whole_cell_box(self):
        # 段6ew で差し替え: collapse でも、余りがあるときは枠が余りを配ったセル箱全体（0〜300）に描かれ、
        # 文字は伸びたセル箱の中で揃う（段6eu では枠・文字とも元の行の高さのままだった）。
        body = '<tr><td style="vertical-align:middle;border:1px solid #00f">A</td><td style="border:3px solid #f00">B<br>C<br>D</td></tr>'
        runs = both(self, body, "border-collapse:collapse;height:300px")
        text, frames = cell(runs, "A")
        self.assertEqual((text, frames), ((1, 140), [(0, 0, 32, 300)]))
        self.assertEqual(after(runs), 300)

    def test_collapse_rowspan_frame_is_resolved_at_the_final_cell_box(self):
        # collapse の rowspan セルの枠も、最終のセル箱（跨ぐ行全体）で競合解決する。下段の border-left:hidden が隠す区間
        # （右辺の下段 60〜80）には線を出さず、残る区間（0〜60）だけを別の線として描く。余りの有無で同じ。
        for extra, bottom in (("", 80), (";height:300px", 300)):
            for align in ("middle", "bottom"):
                with self.subTest(align=align, extra=extra):
                    body = ('<tr><td rowspan="2" style="vertical-align:%s;border:1px solid red">A</td><td>B<br>C<br>D</td></tr>'
                            '<tr><td style="border-left:hidden">E</td></tr>' % align)
                    runs = both(self, body, "border-collapse:collapse" + extra)
                    borders = next(r["borders"] for r in runs if r["text"] == "A")
                    got = sorted((line[0], b[1], b[3]) for b in borders for line in b[4])
                    right = [g for g in got if g[0] == 1]
                    self.assertEqual(len(right), 1)
                    self.assertEqual(right[0][1], 0)
                    self.assertLess(right[0][2], bottom)               # 右辺は下段の hidden 区間まで届かない
                    self.assertEqual([g for g in got if g[0] != 1], [(0, 0, bottom), (2, 0, bottom), (3, 0, bottom)])
                    self.assertEqual(after(runs), bottom)

    def test_stacked_layout_does_not_move_anything(self):
        # 幅不足の縦並び: 各セルは自分の区画の高さ（内容の高さ）なので、vertical-align で動くものはない。
        base = render(row("top"), SEP, 32)
        for align in ("middle", "bottom"):
            with self.subTest(align=align):
                runs = render(row(align), SEP, 32, after="")
                self.assertEqual(cell(runs, "A"), cell(render(row("top"), SEP, 32, after=""), "A"))
        self.assertTrue(base)

    def test_nested_table_and_caption(self):
        nested = ('<tr><td style="vertical-align:bottom;border:1px solid #000">'
                  '<table style="border-collapse:separate;border-spacing:0"><tr><td style="border:1px solid #00f">N</td></tr></table>'
                  '</td><td>B<br>C<br>D</td></tr>')
        runs, other = (render(nested, SEP, display=d) for d in ("table", "inline-table"))
        self.assertEqual((cell(runs, "N"), after(runs)), (cell(other, "N"), after(other)))
        _, frames = cell(runs, "N")
        # 内側の表の枠は内容（外側のセルの中身）として一緒に揃う。外側のセルの枠は行の高さ全体（0〜60）に固定される。
        self.assertEqual(sorted(frames), [(0, 0, 48, 60), (1, 37, 33, 59)])
        self.assertEqual(cell(runs, "N")[0], (2, 38))
        for caption in ("<caption>cap</caption>", '<caption style="caption-side:bottom">cap</caption>'):
            with self.subTest(caption=caption):
                runs = both(self, caption + row("bottom"), SEP)
                _, frames = cell(runs, "A")
                self.assertEqual(frames[0][3] - frames[0][1], 60)


if __name__ == "__main__":
    unittest.main()
