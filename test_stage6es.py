"""段6es　指定の height / min-height が内容より高いとき、セルの枠・縦の区切りを行の高さまで伸ばす（行高配分・文字の位置は変えない）。

仕様の整理（この環境ではネットワーク制限で仕様本文を直接参照できず、README 段6bw・6bx・6er の記録と CSS 2.1 §17.5.3 の記憶に依拠）:
- CSS Tables 3 / CSS 2.1 §17.5.3: セルの箱は行の高さいっぱいに広がり、枠・背景も行の高さまで描かれる（定義あり）。
  表の height が内容より高いときに余りを各行へどう配るかは CSS 2.1 が未定義（段6er で等分・端数は最後の行を現行維持として固定済み）。
- 段6bw 以来、本ビューアは余りを行の間隔として配り、セル自身の枠は元の内容の高さのまま、区切りの縦線（│）も元の行の高さまでだった。
  本段は描画範囲だけを行の高さまで伸ばす。配分・行の高さ・表の外寸・文字の位置（行の上端）・後続要素の位置は変えない。
  足す区切り（│）は検索・コピーの対象外の装飾（decoration）にする。セルの背景（td の background）はこのビューアが描かない
  （段6bw の記録。列要素の背景は段6bz から行の高さまで描かれている）ので、本段の対象は枠と区切り。
比べるのは、同じ指定・同じ内容の display:table と inline-table の、セルの枠の矩形・区切りの y・枠の高さ・後続要素の y。
"""

import unittest

import kagami

from kagami import layout

BLUE = "#0000ff"
RED = "#ff0000"


def run(html, width=320):
    return layout(html.encode(), width, 100)


def page(disp, style, rows=(1, 3), cols=2, coll="separate", span="", cell="border:1px solid #00f", caption="", spacing=0, before="", after=""):
    body = "".join("<tr>" + "".join(
        f'<td{span if (i, j) == (0, 0) else ""} style="{cell}">{"<br>".join([f"x{i}{j}"] * k)}</td>' for j in range(cols)) + "</tr>"
        for i, k in enumerate(rows))
    return (f'<p>before</p>{before}<table style="display:{disp};border-collapse:{coll};border-spacing:{spacing}px;'
            f'border:2px solid #f00;{style}">{caption}{body}</table>{after}<p>after</p>')


def measure(html):
    runs = run(html)
    cells = sorted({(l, t, r, b) for rn in runs for l, t, r, b, lines in rn.get("borders", ()) if any(ln[3] == BLUE for ln in lines)})
    frame = [(t, b) for rn in runs for l, t, r, b, lines in rn.get("borders", ()) if any(ln[3] == RED for ln in lines)]
    seps = sorted((rn["x"], rn["y"] + rn.get("dy", 0)) for rn in runs if rn.get("decoration") == "│" or rn["text"] == "│")
    decor = [rn for rn in runs if rn.get("decoration")]
    texts = {rn["text"]: (rn["x"], rn["y"] + rn.get("dy", 0)) for rn in runs if rn["text"] and rn["text"] != "│"}
    return dict(cells=cells, frame=(min(f[0] for f in frame), max(f[1] for f in frame)), seps=seps, decor=decor, texts=texts,
                after=texts["after"][1])


def both(testcase, style="", **kw):
    a, b = (measure(page(d, style, **kw)) for d in ("table", "inline-table"))
    testcase.assertEqual(a["cells"], b["cells"], (style, kw))
    testcase.assertEqual(a["seps"], b["seps"], (style, kw))
    testcase.assertEqual(a["frame"], b["frame"], (style, kw))
    testcase.assertEqual(a["texts"], b["texts"], (style, kw))
    return a


def column(m, left=2):
    return [c for c in m["cells"] if c[0] == left]


def touch(testcase, cells, top, bottom):
    """上から順に接し、最初の上端と最後の下端が与えられた範囲になる。"""
    testcase.assertEqual(cells[0][1], top, cells)
    for upper, lower in zip(cells, cells[1:]):
        testcase.assertEqual(upper[3], lower[1], cells)
    testcase.assertEqual(cells[-1][3], bottom, cells)


class StretchTests(unittest.TestCase):
    def test_cell_frames_reach_the_row_bottoms(self):
        m = both(self, "height:300px")
        col = column(m)
        # 枠の高さ 300 + 枠 2×2。行は 22..152・152..322（余りを各行へ等しく配った段6er の配分のまま）。
        self.assertEqual(m["frame"], (20, 324))
        touch(self, col, 22, m["frame"][1] - 2)
        self.assertEqual([(c[1], c[3]) for c in col], [(22, 152), (152, 322)])
        # 右の列も同じ高さ。
        self.assertEqual([(c[1], c[3]) for c in column(m, 82)], [(22, 152), (152, 322)])

    def test_text_positions_and_the_row_split_are_unchanged(self):
        m = both(self, "height:300px")
        # 文字は行の上端（段6bw の方針）、行の位置・後続要素は段6er のまま。
        self.assertEqual(m["texts"]["x00"], (3, 23))
        runs = [(rn["x"], rn["y"] + rn.get("dy", 0)) for rn in run(page("table", "height:300px")) if rn["text"] == "x10"]
        self.assertEqual(runs, [(3, 153), (3, 173), (3, 193)])
        self.assertEqual(m["after"], 324)

    def test_separators_continue_to_the_row_bottoms(self):
        m = both(self, "height:300px")
        ys = [y for x, y in m["seps"] if x == 66]
        self.assertEqual(ys[0], 22)
        for a, b in zip(ys, ys[1:]):
            self.assertIn(b - a, (20, 21, 11, 10), ys)          # 行内は等間隔（行の切れ目だけ別）
        row0 = [y for y in ys if y < 152]
        row1 = [y for y in ys if y >= 152]
        self.assertGreaterEqual(row0[-1] + 20, 152 - 1)
        self.assertLess(row0[-1], 152)
        self.assertLess(row1[-1], 322)
        self.assertGreaterEqual(row1[-1] + 20, 322 - 1)
        # 区切りは検索・コピーの対象外の装飾（text は空）。
        self.assertTrue(m["decor"])
        self.assertTrue(all(rn["text"] == "" for rn in m["decor"]))

    def test_without_extra_nothing_changes(self):
        # 指定なし・内容以下の height は、枠も区切りも従来どおり（装飾の区切りは足さない）。
        auto = both(self)
        for style in ("height:50px", "height:%dpx" % (auto["frame"][1] - auto["frame"][0] - 4), "min-height:20px"):
            with self.subTest(style=style):
                m = both(self, style)
                self.assertEqual(m["cells"], auto["cells"])
                self.assertEqual(m["seps"], auto["seps"])
                self.assertEqual(m["decor"], [])
        self.assertEqual([(c[1], c[3]) for c in column(auto)], [(22, 44), (44, 106)])

    def test_min_height_alone_stretches(self):
        self.assertEqual(both(self, "min-height:300px")["cells"], both(self, "height:300px")["cells"])
        m = both(self, "min-height:300px")
        touch(self, column(m), 22, m["frame"][1] - 2)

    def test_height_forms_and_box_sizing(self):
        for style, bottom in (("height:calc(100px + 200px)", 322), ("height:300px;box-sizing:border-box", 318),
                              ("height:300px;max-height:500px", 322), ("height:200px;min-height:300px", 322),
                              ("height:500px;max-height:300px", 322)):
            with self.subTest(style=style):
                m = both(self, style)
                touch(self, column(m), 22, bottom)

    def test_percent_height_with_definite_and_indefinite_containers(self):
        # 包含ブロックの高さが未確定の % は auto（従来どおり伸びない）。確定していれば伸びる。
        indefinite = both(self, "height:90%")
        self.assertEqual(indefinite["cells"], both(self)["cells"])
        definite = [measure(page(d, "height:90%", before='<div style="height:500px">', after="</div>")) for d in ("table", "inline-table")]
        self.assertEqual(definite[0]["cells"], definite[1]["cells"])
        self.assertEqual(definite[0]["frame"], definite[1]["frame"])
        col = column(definite[0])
        self.assertGreater(col[-1][3], 200)
        touch(self, col, 22, definite[0]["frame"][1] - 2)

    def test_padding_margin_border_and_spacing(self):
        m = both(self, "height:300px;padding:6px;margin:10px")
        col = column(m, min(c[0] for c in m["cells"]))
        self.assertEqual(col[-1][3], m["frame"][1] - 2 - 6)
        s = both(self, "height:300px", spacing=20)
        col = column(s, min(c[0] for c in s["cells"]))
        self.assertEqual((col[0][3], col[1][1]), (142, 162))     # 行の間隔（border-spacing の 20px）は伸ばさない
        self.assertEqual(col[-1][3], s["frame"][1] - 2)

    def test_caption_and_layouts(self):
        for kw in ({"caption": "<caption>cap</caption>"}, {"caption": '<caption style="caption-side:bottom">cap</caption>'}):
            with self.subTest(kw=kw):
                m = both(self, "height:300px", **kw)
                self.assertEqual([c[1] for c in column(m)][1], column(m)[0][3])
        both(self, "height:300px;table-layout:fixed")
        both(self, "height:300px", cell="border:3px dashed #00f;padding:4px")
        both(self, "height:300px", rows=(1, 3, 2, 1))

    def test_collapse_stretches_like_separate(self):
        m = both(self, "height:300px", coll="collapse")
        col = column(m)
        touch(self, col, 22, m["frame"][1] - 2)
        self.assertEqual([(c[1], c[3]) for c in col], [(22, 152), (152, 322)])
        # 縦線（各セルの右辺・左辺）は行の高さの全体に及ぶ（枠の矩形の高さがそのまま線の長さ）。
        both(self, "height:300px;border-collapse:collapse", coll="collapse", cell="border:1px solid #00f;border-left:3px solid #00f")

    def test_rowspan_cell_reaches_the_last_spanned_row(self):
        m = both(self, "height:300px", span=' rowspan="2"')
        spanning = [c for c in m["cells"] if c[0] == 2][0]
        self.assertEqual((spanning[1], spanning[3]), (22, 322))
        others = sorted(c for c in m["cells"] if c[0] > 2 and c[0] < 100)
        self.assertEqual([(c[1], c[3]) for c in others][:2], [(22, 152), (152, 322)])

    def test_rowspan_with_vertical_align_never_passes_the_last_row(self):
        # 縦位置揃え（middle / bottom）の枠は文字と一緒に動く（段6br 以来の現行）。伸ばした下端がさらに動いて、
        # 表の外（後続要素）へはみ出さない。
        for align in ("top", "middle", "bottom"):
            for disp in ("table", "inline-table"):
                with self.subTest(align=align, disp=disp):
                    html = (f'<p>before</p><table style="display:{disp};border-collapse:separate;border-spacing:0;border:2px solid #f00;'
                            f'height:300px"><tr><td rowspan="2" style="border:1px solid #00f;vertical-align:{align}">a</td><td>b</td></tr>'
                            '<tr><td>c</td></tr></table><p>after</p>')
                    m = measure(html)
                    box = [c for c in m["cells"]][0]
                    self.assertEqual(box[3], m["frame"][1] - 2, (align, box, m["frame"]))
                    self.assertLessEqual(box[3], m["after"])
                    self.assertEqual(m["after"], 324)

    def test_collapse_split_border_fragments_stretch_with_the_cell(self):
        # collapse の競合で枠が分かれ、残りの断片が別の枠として足されるとき、断片の下端も行の下端まで伸びる。
        for disp in ("table", "inline-table"):
            with self.subTest(disp=disp):
                html = (f'<p>top</p><table style="display:{disp};border-collapse:collapse;border:0;height:300px"><tr>'
                        '<td colspan="2" style="border:1px solid #00f">a</td></tr><tr><td style="border:1px solid #00f">b</td>'
                        '<td style="border:3px solid #f0f">c</td></tr></table><p>after</p>')
                runs = run(html)
                first = next(r for r in runs if r["text"] == "a")["borders"]
                self.assertEqual(len(first), 2)                      # 本体と、下辺の残りの断片
                self.assertEqual(first[0][3], first[1][3])
                self.assertEqual(first[1][4][0][0], 2)
                below = next(r for r in runs if r["text"] == "b")["borders"][0]
                self.assertEqual(first[0][3], below[1])               # 次の行の上端に接する

    def test_bottom_caption_and_nested_content_do_not_hide_the_separators(self):
        # 下のキャプションや入れ子の表の中の「│」を、行の区切りと取り違えない（同じ本数の区切りを足す）。
        counts = set()
        for cap in ('<caption style="caption-side:bottom">cap</caption>',
                    '<caption style="caption-side:bottom">│</caption>',
                    '<caption style="caption-side:bottom"><table><tr><td>a</td><td>b</td></tr></table></caption>'):
            runs = run(f'<table style="border-collapse:separate;height:300px">{cap}<tr><td>x</td><td>y</td></tr></table>')
            counts.add(sum(1 for r in runs if r.get("decoration") == "│"))
        self.assertEqual(counts, {13})
        runs = run('<table style="height:300px"><tr><td><table><tr><td>a</td><td>b</td></tr></table></td><td>y</td></tr></table>')
        self.assertGreater(sum(1 for r in runs if r.get("decoration") == "│"), 5)

    def test_rowspan_cell_keeps_its_height_next_to_a_hidden_edge(self):
        # collapse で隣のセルが hidden の辺を持つとき、競合解決は元の高さで行うため、行を跨ぐセルの枠は伸ばさない
        # （伸ばすと、hidden が隠すはずの辺を跨ぐ先の行まで描いてしまう）。hidden がなければ伸ばす（対照）。
        for disp in ("table", "inline-table"):
            for hidden, bottom in (("border-left:hidden", 82), ("", 320)):
                with self.subTest(disp=disp, hidden=hidden):
                    html = (f'<p>top</p><table style="display:{disp};border-collapse:collapse;border:0;height:300px"><tr>'
                            '<td rowspan="2" style="border:1px solid #00f">a<br>a<br>a</td><td>b</td></tr>'
                            f'<tr><td style="{hidden}">c</td></tr></table><p>after</p>')
                    runs = run(html)
                    box = next(r for r in runs if r["text"] == "a")["borders"][0]
                    self.assertEqual((box[1], box[3]), (20, bottom), box)
                    self.assertEqual(next(r for r in runs if r["text"] == "after")["y"], 320)

    def test_added_separators_are_bounded_for_the_whole_document(self):
        # 背の高い表を並べても、足す区切りの装飾は文書全体で上限（MAX_STRETCH_SEPARATORS）までで、実行数が膨らまない。
        html = ('<table style="height:16384px"><tr>' + '<td>x</td>' * 32 + '</tr></table>') * 10
        runs = layout(html.encode(), 16384)
        self.assertLessEqual(sum(1 for r in runs if r.get("decoration")), kagami.MAX_STRETCH_SEPARATORS)
        self.assertLess(len(runs), 2000)
        # 上限に収まる小さな表は、これまでどおり伸ばす。
        small = layout(('<table style="height:300px"><tr><td>x</td><td>y</td></tr></table>').encode(), 320)
        self.assertEqual(sum(1 for r in small if r.get("decoration")), 14)

    def test_nested_table(self):
        inner = lambda d: page(d, "height:200px", rows=(1, 2))
        a, b = (measure(f"<table><tr><td>{inner(d)}</td></tr></table>") for d in ("table", "inline-table"))
        self.assertEqual(a["cells"], b["cells"])
        self.assertEqual(a["texts"], b["texts"])


class StackedTests(unittest.TestCase):
    """幅不足の縦並びでも、内容が指定より低ければ各セルの枠を行の高さまで伸ばす（区切りは縦並びには無い）。"""

    def test_stacked_cells_stretch(self):
        m = both(self, "height:900px", cols=12, rows=(1, 1))
        cells = [c for c in m["cells"] if c[0] == 2]
        self.assertEqual(len(cells), 24)
        touch(self, cells, 22, m["frame"][1] - 2)
        self.assertEqual(m["decor"], [])

    def test_stacked_content_higher_than_height_is_unchanged(self):
        auto = both(self, "", cols=12, rows=(1, 1))
        self.assertEqual(both(self, "height:100px", cols=12, rows=(1, 1))["cells"], auto["cells"])


if __name__ == "__main__":
    unittest.main()
