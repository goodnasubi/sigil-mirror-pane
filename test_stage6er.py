"""段6er　表の max-height と、指定の height が内容より高いときの行高配分（display:table と inline-table、通常グリッドと縦並び）。

仕様の整理（CSS 2.1 §17.5.3 / CSS Tables 3。この環境ではネットワーク制限で仕様本文を直接参照できず、docs/spec の段6bw・6bx・6eq の記録に依拠）:
- 表の height は最小の高さで、内容が高ければ内容に合わせる（定義あり。段6eq で inline-table も合わせた）。
- 表の min-height / max-height の効果、および余った高さを行へどう配るかは CSS 2.1 が未定義。現行（段6bw・6bx）は、
  height を max-height で抑え、min-height を優先し、余りを行へ等しく配る（端数は最後の行）。これを根拠つきで固定する。
- 段6eq の inline-table は max-height を見ていなかった（height:100px;max-height:60px で table 64、inline-table 104）。
  段6bx の display:table と同じ規則（目標 = height（なければ min-height）、max-height で抑え、min-height を優先）に揃えた。
比べるのは、同じ指定・同じ内容の display:table と inline-table の、枠の高さ・行の上端・後続要素の位置。
"""

import unittest

from kagami import layout

BLUE = "#0000ff"
RED = "#ff0000"


def run(html):
    return layout(html.encode(), 320, 100)


def page(disp, style, rows, cols=2, caption="", cell="border:1px solid #00f;vertical-align:top", span=""):
    body = "".join("<tr>" + "".join(
        f'<td style="{cell}"{span if (i, j) == (0, 0) else ""}>{"<br>".join(["x"] * k)}</td>' for j in range(cols)) + "</tr>"
        for i, k in enumerate(rows))
    return (f'<p>before</p><table style="display:{disp};border-collapse:separate;border-spacing:0;border:2px solid #f00;{style}">'
            f'{caption}{body}</table><p>after</p>')


def measure(html):
    """(枠の高さ, 最初の列の行の上端のリスト, 後続要素の y)。"""
    runs = run(html)
    frame = [(t, b) for r in runs for l, t, r_, b, lines in r.get("borders", ()) if any(ln[3] == RED for ln in lines)]
    cells = sorted({(l, t, r_, b) for r in runs for l, t, r_, b, lines in r.get("borders", ()) if any(ln[3] == BLUE for ln in lines)})
    left = min(c[0] for c in cells)
    after = next(r["y"] + r.get("dy", 0) for r in runs if r["text"] == "after")
    return (max(f[1] for f in frame) - min(f[0] for f in frame), [c[1] for c in cells if c[0] == left], after)


def both(testcase, style, rows, cols=2, **kw):
    a = measure(page("table", style, rows, cols, **kw))
    b = measure(page("inline-table", style, rows, cols, **kw))
    testcase.assertEqual(a, b, (style, rows, cols))
    return a


GRID, STACKED = 2, 12


class MaxHeightTests(unittest.TestCase):
    def test_max_height_caps_the_specified_height_like_display_table(self):
        # 実測（段6eq まで）: height:100px;max-height:60px は table 64・inline-table 104。両方 64 になる。
        height, tops, after = both(self, "height:100px;max-height:60px", [1, 1, 1])
        self.assertEqual(height, 70)
        self.assertEqual(tops, [22, 44, 66])

    def test_max_height_never_cuts_the_content(self):
        for style in ("max-height:60px", "height:100px;max-height:30px", "max-height:10px"):
            with self.subTest(style=style):
                self.assertEqual(both(self, style, [1, 1, 1])[0], 70)
        self.assertEqual(both(self, "max-height:60px", [1, 3, 1])[0], 110)

    def test_max_height_above_the_height_changes_nothing(self):
        self.assertEqual(both(self, "height:100px;max-height:200px", [1, 1, 1])[0], 104)
        self.assertEqual(both(self, "height:100px;max-height:200px", [1, 1, 1]), both(self, "height:100px", [1, 1, 1]))

    def test_min_height_wins_over_max_height(self):
        self.assertEqual(both(self, "min-height:300px;max-height:100px", [1, 1, 1])[0], 304)
        self.assertEqual(both(self, "height:300px;max-height:100px;min-height:50px", [1, 1, 1])[0], 104)
        self.assertEqual(both(self, "height:50px;max-height:30px;min-height:200px", [1, 1, 1])[0], 204)

    def test_max_height_with_percent_and_calc(self):
        self.assertEqual(both(self, "height:50%;max-height:60px", [1, 1, 1])[0], 70)      # % は未確定で auto
        self.assertEqual(both(self, "height:calc(100px + 100px);max-height:120px", [1, 1, 1])[0], 124)

    def test_max_height_with_box_sizing_and_spacing(self):
        for style in ("height:200px;max-height:120px;box-sizing:border-box",
                      "height:200px;max-height:120px;padding:6px;margin:10px",
                      "height:200px;max-height:120px;table-layout:fixed"):
            with self.subTest(style=style):
                both(self, style, [1, 1, 1])
        # border-box は max-height も外寸（枠 2px ×2 を含む）で数える（120 のまま）。
        self.assertEqual(both(self, "height:200px;max-height:120px;box-sizing:border-box", [1, 1, 1])[0], 120)

    def test_max_height_with_caption_and_rowspan(self):
        both(self, "height:200px;max-height:120px", [1, 1, 1], caption="<caption>cap</caption>")
        both(self, "height:200px;max-height:120px", [1, 1, 1], span=' rowspan="2"')
        both(self, "height:300px", [1, 1, 1], span=' rowspan="2"')

    def test_stacked_max_height(self):
        # 縦並び（12 列）は内容が指定より高いので、height も max-height も内容に合わせる。
        for style in ("height:100px;max-height:60px", "max-height:60px", "height:300px;max-height:100px"):
            with self.subTest(style=style):
                self.assertEqual(both(self, style, [1, 1, 1], STACKED)[0], 796)
        self.assertEqual(both(self, "min-height:900px;max-height:100px", [1, 1, 1], STACKED)[0], 904)


class RowDistributionTests(unittest.TestCase):
    """指定の高さが内容より高いとき、余りは行へ等しく配る（端数は最後の行）。CSS 2.1 は配り方を定めない（未定義）ので、現行の扱いを固定する。"""

    def test_equal_rows_share_the_extra_equally(self):
        height, tops, after = both(self, "height:300px", [1, 1, 1])
        self.assertEqual((height, tops), (304, [22, 122, 222]))

    def test_unequal_rows_each_get_the_same_share(self):
        # 行の内容 20・60・20 → 各行に同じ 64 を足す（20+64、60+64）。
        height, tops, after = both(self, "height:300px", [1, 3, 1])
        self.assertEqual(tops, [22, 108, 234])
        self.assertEqual(tops[1] - tops[0], 22 + 64)
        self.assertEqual(tops[2] - tops[1], 62 + 64)

    def test_remainder_goes_to_the_last_row(self):
        _, a, _ = both(self, "height:300px", [1, 3, 1])
        _, b, _ = both(self, "height:301px", [1, 3, 1])
        self.assertEqual([y2 - y1 for y1, y2 in zip(a, b)], [0, 1, 2])   # 余り 1 は最後の行の下へ（上の行は share が 1 増える）

    def test_height_equal_to_or_below_the_content_distributes_nothing(self):
        auto = both(self, "", [1, 3, 1])
        self.assertEqual(both(self, "height:100px", [1, 3, 1]), auto)
        self.assertEqual(both(self, "height:%dpx" % (auto[0] - 4), [1, 3, 1]), auto)

    def test_box_sizing_border_box_subtracts_the_frame(self):
        self.assertEqual(both(self, "height:300px;box-sizing:border-box", [1, 1, 1])[1], [22, 120, 218])

    def test_min_height_distributes_like_height(self):
        self.assertEqual(both(self, "min-height:300px", [1, 3, 1]), both(self, "height:300px", [1, 3, 1]))

    def test_caption_cells_collapse_and_layout(self):
        for kw in ({"caption": "<caption>cap</caption>"}, {"cell": "border:1px solid #00f;vertical-align:top;padding:3px"},
                   {"span": ' rowspan="2"'}):
            with self.subTest(kw=kw):
                both(self, "height:300px", [1, 3, 1], **kw)
        both(self, "height:300px;table-layout:fixed", [1, 3, 1])
        both(self, "height:300px;padding:6px;margin:10px", [1, 3, 1])
        both(self, "height:300px;border-collapse:collapse", [1, 3, 1])

    def test_nested_table_matches(self):
        inner = lambda d: page(d, "height:200px;max-height:120px", [1, 1])
        a, b = (run(f"<table><tr><td>{inner(d)}</td></tr></table>") for d in ("table", "inline-table"))
        ys = lambda rs: {r["text"]: r["y"] + r.get("dy", 0) for r in rs if r["text"]}
        self.assertEqual(ys(a), ys(b))


class UnchangedTests(unittest.TestCase):
    def test_段6eq_height_is_unchanged(self):
        self.assertEqual(both(self, "height:300px", [1, 1, 1], STACKED)[0], 796)
        self.assertEqual(both(self, "height:300px", [1, 1, 1])[0], 304)
        self.assertEqual(both(self, "height:900px", [1, 1, 1], STACKED)[0], 904)

    def test_inline_block_keeps_max_height_cut(self):
        runs = run('<p>b</p><div style="display:inline-block;height:100px;max-height:30px;border:2px solid #f00">a</div>')
        frame = [(t, b) for r in runs for l, t, r_, b, lines in r.get("borders", ()) if any(ln[3] == RED for ln in lines)]
        self.assertEqual(frame[0][1] - frame[0][0], 34)


if __name__ == "__main__":
    unittest.main()
