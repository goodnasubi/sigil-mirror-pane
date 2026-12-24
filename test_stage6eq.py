"""段6eq　表の height の扱いを display:table と display:inline-table で揃える（縦並び・通常グリッド）。

表の height / min-height は下限で、内容が高いときは内容に合わせる（CSS Tables 3 / CSS 2.1 の表の高さ。max-height は表では効かない）。
従来の inline-table は、指定の高さ（height・max-height）で枠を打ち切っていた。内容（行・セル）は枠の外へはみ出し、後続の要素と重なった
（縦並びの height:300px は 304px、max-height:100px は 104px。display:table は内容の高さの 484px）。
inline-table の包み（place_inline_grid）の高さの決定を、表では下限（height・min-height）と内容の大きいほうにして、display:table と揃える。
比べるのは、同じ指定・同じ内容の display:table と inline-table の、枠の高さ・上端・後続要素の位置・各セルの y 座標。
inline-table は収縮幅の行内の箱なので、通常グリッドの横幅は比べない（仕様上の差）。縦並び（幅不足）は幅も同じになるので x も比べる。
"""

import unittest

from kagami import layout

RED = "#ff0000"


def measure(html, width=320):
    runs = layout(html.encode(), width, 100)
    boxes = [(l, t, r, b) for run in runs for l, t, r, b, lines in run.get("borders", ()) if any(ln[3] == RED for ln in lines)]
    frame = (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)) if boxes else None
    texts = {run["text"]: (run["x"], run["y"] + run.get("dy", 0)) for run in runs if run["text"]}
    return frame, texts


def page(disp, style, count, rows=2, caption="", cell="", before="", after=""):
    cells = "".join(f'<td style="{cell}">c{i}</td>' for i in range(count))
    return (f'<p>before</p>{before}<table style="display:{disp};border-collapse:collapse;border:2px solid #f00;{style}">'
            f'{caption}<tr>{cells}</tr>' + f"<tr>{cells}</tr>" * (rows - 1) + f'</table>{after}<p>after</p>')


def same(testcase, style, count, **kw):
    """同じ指定・同じ内容の display:table と inline-table で、枠の上端と高さ・後続の要素・各セルの y が一致するか。"""
    a, b = (measure(page(d, style, count, **kw)) for d in ("table", "inline-table"))
    testcase.assertIsNotNone(a[0])
    testcase.assertEqual((a[0][1], a[0][3]), (b[0][1], b[0][3]), (style, count, a[0], b[0]))
    testcase.assertEqual({k: v[1] for k, v in a[1].items()}, {k: v[1] for k, v in b[1].items()}, (style, count))
    if count > 2:
        # 縦並びは幅も同じ（行内の箱でも表の幅いっぱい）なので、x も一致する。
        testcase.assertEqual(a, b, (style, count))
    return a[0][3] - a[0][1], a[1]["after"][1]


def clear_of_content(testcase, style, count, **kw):
    """内容（最後のセル）が枠の外にはみ出さず、後続の要素が枠の下に来る。"""
    frame, texts = measure(page("inline-table", style, count, **kw))
    last = f"c{count - 1}"
    testcase.assertLessEqual(texts[last][1], frame[3], (style, count))
    testcase.assertGreaterEqual(texts["after"][1], frame[3], (style, count))


STACKED = 12   # 幅不足で縦並びになる列の数
GRID = 2       # 通常グリッド

LENGTHS = (("auto", ""), ("h300", "height:300px"), ("h100", "height:100px"), ("h700", "height:700px"),
           ("min700", "min-height:700px"), ("max100", "max-height:100px"), ("calc200", "height:calc(100px + 100px)"),
           ("bb300", "height:300px;box-sizing:border-box"), ("bb700", "height:700px;box-sizing:border-box"))


class HeightTests(unittest.TestCase):
    def test_stacked_height_lengths_match_display_table(self):
        got = {}
        for name, style in LENGTHS:
            with self.subTest(name=name):
                got[name] = same(self, style, STACKED)
                clear_of_content(self, style, STACKED)
        # 実測: 内容の高さ 484 が下限より高いときは内容に合わせ、max-height は効かない。
        for name in ("auto", "h300", "h100", "max100", "calc200", "bb300"):
            self.assertEqual(got[name][0], 484, name)
        self.assertEqual(got["h700"][0], 704)
        self.assertEqual(got["min700"][0], 704)
        self.assertEqual(got["bb700"][0], 700)

    def test_grid_height_matches_display_table(self):
        got = {}
        for name, style in LENGTHS:
            with self.subTest(name=name):
                got[name] = same(self, style, GRID)
        self.assertEqual(got["h300"][0], 304)
        self.assertEqual(got["bb300"][0], 300)
        self.assertEqual(got["auto"][0], 44)
        self.assertEqual(got["max100"][0], 44)

    def test_grid_content_taller_than_the_height(self):
        # 通常グリッドでも、内容が指定より高いときは内容に合わせる（従来は inline-table だけ指定の高さで打ち切った）。
        for name, style in (("h50", "height:50px"), ("bb50", "height:50px;box-sizing:border-box"),
                            ("max50", "max-height:50px"), ("calc50", "height:calc(20px + 30px)"), ("min50", "min-height:50px")):
            with self.subTest(name=name):
                size, _ = same(self, style, GRID, rows=8)
                self.assertEqual(size, 164)
                clear_of_content(self, style, GRID, rows=8)

    def test_spacing_caption_cells_and_layouts(self):
        for count in (STACKED, GRID):
            for name, style, kw in (
                    ("padding+margin", "height:300px;padding:6px;margin:10px", {}),
                    ("border-box padding", "height:300px;padding:6px;box-sizing:border-box", {}),
                    ("separate", "height:300px;border-collapse:separate", {}),
                    ("fixed", "height:300px;table-layout:fixed", {}),
                    ("caption", "height:300px", {"caption": "<caption>cap</caption>"}),
                    ("cell border+padding", "height:300px", {"cell": "border:1px solid #000;padding:3px"}),
                    ("collapse padding ignored", "height:300px;padding:8px", {})):
                with self.subTest(count=count, name=name):
                    same(self, style, count, **kw)

    def test_percent_height_with_definite_and_indefinite_container(self):
        for count in (STACKED, GRID):
            # 包含ブロックの高さが未確定: % は auto として扱う。
            with self.subTest(count=count, container="indefinite"):
                same(self, "height:50%", count)
            # 確定: 400px の 50% = 200px（内容が低いとき）、または内容に合わせる。
            for pct in ("50%", "90%"):
                with self.subTest(count=count, container="definite", pct=pct):
                    a, b = (measure(page(d, f"height:{pct}", count, before='<div style="height:400px">', after="</div>"))
                            for d in ("table", "inline-table"))
                    self.assertEqual((a[0][1], a[0][3]), (b[0][1], b[0][3]))
                    self.assertEqual({k: v[1] for k, v in a[1].items()}, {k: v[1] for k, v in b[1].items()})

    def test_nested_table(self):
        for count in (STACKED, GRID):
            inner = lambda d: page(d, "height:200px", count)
            a, b = (measure(f"<table><tr><td>{inner(d)}</td></tr></table>") for d in ("table", "inline-table"))
            with self.subTest(count=count):
                self.assertEqual((a[0][1], a[0][3]), (b[0][1], b[0][3]))
                self.assertEqual({k: v[1] for k, v in a[1].items()}, {k: v[1] for k, v in b[1].items()})


class UnchangedTests(unittest.TestCase):
    def test_non_table_inline_boxes_keep_their_fixed_height(self):
        # inline-block は従来どおり、指定の高さで枠を決める（内容がはみ出しても高さは変えない）。
        frame, texts = measure('<p>before</p><div style="display:inline-block;height:30px;border:2px solid #f00">'
                               'a<br>b<br>c<br>d<br>e<br>f</div><p>after</p>')
        self.assertEqual(frame[3] - frame[1], 34)

    def test_display_table_grid_is_unchanged(self):
        self.assertEqual(same(self, "height:300px", GRID)[0], 304)
        self.assertEqual(same(self, "height:300px", STACKED)[0], 484)


if __name__ == "__main__":
    unittest.main()
