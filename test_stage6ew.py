"""段6ew　border-collapse: collapse で表の height / min-height の余りがあるとき、セルの枠を余り配分後のセル箱全体に描き、
middle / bottom の内容を伸びたセル箱の中で揃える（罫線の競合解決は伸ばした後の高さで行う）。

仕様の整理（この環境ではネットワーク制限で仕様本文を直接参照できず、docs/spec の段6es・6eu・6ev の記録と
CSS 2.1 §17.5.3・CSS Tables 3 の記憶に依拠）:
- セルの箱は行の高さいっぱいで、枠・背景はその箱に描かれ、vertical-align が決めるのは箱の中の内容の位置だけ（定義あり）。
  collapse の枠の競合は、隣り合う辺どうしで太さ・線種・左上優先の順に解決し、hidden が最優先（定義あり）。
- 余りを各行へどう配るかは CSS 2.1 では未定義（段6er の等分・端数は最後の行を現行維持。本段は変えない）。
- 段6es〜6ev は collapse で余りがあるときの枠を伸ばさず（競合解決を元の高さで行うため）、文字も元の行の中で揃えていた。
  本段は余りを配って内容を揃えたあとに、最終のセル箱（rowspan は跨ぐ行全体）へ枠を置いてから競合解決する。
比べるのは、同じ指定・同じ内容の display:table と inline-table の、枠の矩形・文字の位置・背景・後続要素の y。
"""

import unittest

from kagami import layout

COLLAPSE = "border-collapse:collapse"
EXTRA = ";height:300px"


def render(body, style="", width=320, display="table", after="<p>after</p>"):
    return layout(f'<table style="display:{display};{style}">{body}</table>{after}'.encode(), width, 100)


def cell(runs, text):
    run = next(r for r in runs if r["text"] == text)
    return (run["x"], run["y"] + run.get("dy", 0)), [tuple(b[:4]) for b in run.get("borders", ())]


def lines(runs, text):
    """そのセルの枠の線: (辺, 上, 下) の一覧。"""
    run = next(r for r in runs if r["text"] == text)
    return sorted((line[0], b[1], b[3]) for b in run.get("borders", ()) for line in b[4])


def after(runs):
    return next(r for r in runs if r["text"] == "after")["y"]


def fills(runs):
    return [tuple(f[:4]) for r in runs for f in r.get("fills", ())]


def both(testcase, body, style="", width=320, **kw):
    a, b = (render(body, style, width, d, **kw) for d in ("table", "inline-table"))
    for name in ("A", "B"):
        testcase.assertEqual((cell(a, name), lines(a, name)), (cell(b, name), lines(b, name)), (name, style))
    if kw.get("after", "<p>after</p>"):
        testcase.assertEqual(after(a), after(b), style)
    testcase.assertEqual(fills(a), fills(b), style)
    return a


def row(align="top", td="border:1px solid #000;background-color:red", other="B<br>C<br>D", extra=""):
    return f'<tr><td style="vertical-align:{align};{td}">A</td><td>{other}</td></tr>{extra}'


class CollapseExtraTests(unittest.TestCase):
    def test_frame_covers_the_distributed_cell_box_and_content_aligns_inside_it(self):
        # 1 行の表（行は 60、height:300px で 300 に）。4 値すべて、枠・背景は 0〜300、文字は値に応じて伸びたセル箱の中。
        for align, text_y in (("top", 1), ("middle", 140), ("bottom", 279), ("baseline", 1)):
            with self.subTest(align=align):
                runs = both(self, row(align), COLLAPSE + EXTRA)
                text, frames = cell(runs, "A")
                self.assertEqual((text, frames), ((1, text_y), [(0, 0, 32, 300)]))
                self.assertEqual(fills(runs), [(0, 0, 32, 300)])
                self.assertEqual(after(runs), 300)

    def test_outer_geometry_does_not_depend_on_vertical_align(self):
        base = render(row("top"), COLLAPSE + EXTRA)
        for align in ("middle", "bottom"):
            runs = render(row(align), COLLAPSE + EXTRA)
            self.assertEqual(after(runs), after(base))
            self.assertEqual(cell(runs, "B"), cell(base, "B"))
            self.assertEqual(fills(runs), fills(base))

    def test_without_extra_nothing_changes(self):
        # 余りなしの対照（現行維持）: 枠は行の高さ（60。段6ev・6eu 以来）で、文字の位置も従来どおり。
        for align, text_y in (("top", 1), ("middle", 20), ("bottom", 39)):
            with self.subTest(align=align):
                runs = both(self, row(align), COLLAPSE)
                self.assertEqual(cell(runs, "A"), ((1, text_y), [(0, 0, 32, 60)]))
                self.assertEqual(after(runs), 60)

    def test_stacked_layout_is_unchanged(self):
        # 幅不足の縦並びは別経路で、各セルが自分の区画の高さ。vertical-align の値で結果が変わらず、余りの有無による差もない。
        results = {align: cell(both(self, row(align), COLLAPSE + EXTRA, width=32, after=""), "A") for align in
                   ("top", "middle", "bottom", "baseline")}
        self.assertEqual(len(set(map(str, results.values()))), 1)

    def test_min_height_and_fixed_layout(self):
        for style in (";min-height:300px", ";width:160px;table-layout:fixed;height:300px"):
            with self.subTest(style=style):
                runs = both(self, row("bottom", extra="<tr><td>E</td><td>E</td></tr>"), COLLAPSE + style)
                _, frames = cell(runs, "A")
                self.assertEqual((frames[0][1], frames[0][3]), (0, 170))
                self.assertEqual(after(runs), 300)

    def test_padding_and_thick_borders(self):
        for align in ("middle", "bottom"):
            with self.subTest(align=align):
                runs = both(self, row(align, td="border:3px solid #000;padding:4px;background-color:red"), COLLAPSE + EXTRA)
                _, frames = cell(runs, "A")
                self.assertEqual((frames[0][1], frames[0][3]), (0, 300))
                self.assertEqual(fills(runs)[0][3], 300)

    def test_missing_own_border_still_aligns_content(self):
        runs = both(self, row("bottom", td="background-color:red"), COLLAPSE + EXTRA)
        text, frames = cell(runs, "A")
        self.assertEqual((text[1] > 200, frames), (True, []))
        self.assertEqual(fills(runs), [(0, 0, 16, 300)])

    def test_colspan_and_caption(self):
        body = ('<tr><td colspan="2" style="vertical-align:bottom;border:1px solid #000">A</td></tr>'
                '<tr><td>B</td><td>C</td></tr>')
        for caption in ("<caption>cap</caption>", '<caption style="caption-side:bottom">cap</caption>'):
            with self.subTest(caption=caption):
                runs = both(self, caption + body, COLLAPSE + EXTRA)
                text, frames = cell(runs, "A")
                self.assertGreater(text[1], 20)                           # 伸びた 1 行目の下寄せ（元の行の中ではない）
                bottoms = {f[3] for f in frames}
                self.assertEqual(len(bottoms), 1)
                self.assertLess(bottoms.pop(), 300)                       # キャプションの分は箱に含めない


class ConflictTests(unittest.TestCase):
    def test_hidden_segment_is_resolved_at_the_final_box(self):
        # 下段の border-left:hidden が隠す区間（右辺の下段）には、伸ばした後も線を出さない。余りの有無・valign によらない。
        for extra, bottom, upper in (("", 80, 60), (EXTRA, 300, 170)):
            for align in ("top", "middle", "bottom"):
                with self.subTest(extra=bool(extra), align=align):
                    body = ('<tr><td rowspan="2" style="vertical-align:%s;border:1px solid red">A</td><td>B<br>C<br>D</td></tr>'
                            '<tr><td style="border-left:hidden">E</td></tr>' % align)
                    runs = both(self, body, COLLAPSE + extra)
                    got = lines(runs, "A")
                    right = [g for g in got if g[0] == 1]
                    self.assertEqual(len(right), 1)
                    self.assertEqual(right[0][1], 0)
                    self.assertLess(right[0][2], bottom)
                    if extra:
                        self.assertEqual(right[0][2], upper)              # 上段（余り配分後）の下端で止まる
                    self.assertEqual([g for g in got if g[0] != 1], [(0, 0, bottom), (2, 0, bottom), (3, 0, bottom)])
                    self.assertEqual(after(runs), bottom)

    def test_strong_neighbour_wins_over_the_whole_stretched_edge(self):
        # 高さの違う隣り合うセル: 左（1px）と右（3px）の境は、伸ばした全区間で右が勝ち、左の右辺は残らない。重なる区間もない。
        runs = render('<tr><td style="border:1px solid #00f">A<br>C<br>D</td><td style="border:3px solid #f00">B</td></tr>',
                      COLLAPSE + EXTRA)
        self.assertFalse([g for g in lines(runs, "A") if g[0] == 1])
        right = next(r for r in runs if r["text"] == "B")["borders"][0]
        self.assertEqual((right[1], right[3]), (0, 300))
        self.assertEqual(max(g[2] for g in lines(runs, "A")), 300)

    def test_weak_edge_is_kept_where_the_neighbour_has_none(self):
        # 左が太い（3px）・右が細い（1px）なら、左の右辺が全区間で勝つ。
        runs = both(self, '<tr><td style="border:3px solid #f00">A<br>C<br>D</td><td style="border:1px solid #00f">B</td></tr>',
                    COLLAPSE + EXTRA)
        self.assertEqual([g for g in lines(runs, "A") if g[0] == 1], [(1, 0, 300)])
        self.assertFalse([g for g in lines(runs, "B") if g[0] == 3])

    def test_rowspan_with_extra(self):
        body = ('<tr><td rowspan="2" style="vertical-align:%s;border:1px solid #000;background-color:red">A</td><td>B</td></tr>'
                '<tr><td>E</td></tr>')
        for align, text_y in (("middle", 140), ("bottom", 279)):
            with self.subTest(align=align):
                runs = both(self, body % align, COLLAPSE + EXTRA)
                text, frames = cell(runs, "A")
                self.assertEqual((text, frames), ((1, text_y), [(0, 0, 32, 300)]))
                self.assertEqual(fills(runs), [(0, 0, 32, 300)])
                self.assertEqual(after(runs), 300)

    def test_table_frame_and_row_borders_follow_the_final_rows(self):
        # 表自身の罫線・行の罫線も、最終の行の位置に合わせて描かれる（枠の下端が表の下端に届く）。
        runs = render(row("middle", td="border:1px solid #00f"), COLLAPSE + ";border:2px solid #f00" + EXTRA)
        frames = sorted(tuple(b[:4]) for r in runs for b in r.get("borders", ()))
        # 表自身の枠は表全体（0〜304）、セルの枠は表の罫線の内側のセル箱（2〜302）。
        self.assertEqual(frames, [(0, 0, 320, 304), (2, 2, 34, 302)])
        self.assertEqual(after(runs), 304)

    def test_nested_table_in_collapse_cell(self):
        nested = ('<tr><td style="vertical-align:bottom;border:1px solid #000">'
                  '<table style="border-collapse:collapse"><tr><td style="border:1px solid #00f">N</td></tr></table>'
                  '</td><td>B<br>C<br>D</td></tr>')
        a, b = (render(nested, COLLAPSE + EXTRA, display=d) for d in ("table", "inline-table"))
        self.assertEqual((cell(a, "N"), after(a)), (cell(b, "N"), after(b)))
        self.assertEqual(after(a), 300)


if __name__ == "__main__":
    unittest.main()
