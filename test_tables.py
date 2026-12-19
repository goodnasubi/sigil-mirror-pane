"""段6d: HTML 表要素の固定試験。配置は隔離した子プロセスで行う（tkinter 不要）。"""

import time
import unittest
from pathlib import Path

import kagami
from kagami import ViewerError, check_https_document, layout


def cells(rows):
    return [(r["text"], r["x"], r["y"]) for r in rows]


class TableTests(unittest.TestCase):
    def test_stage6d_page(self):
        # caption は表の上、thead・本体・tfoot の順。tfoot は文書中の位置に関係なく最後。
        page = Path(__file__).with_name("fixtures") / "stage6d.html"
        rows = layout(page.read_bytes(), 320)
        self.assertEqual(
            [(r["text"], r["x"], r["y"], r["color"], r["tag"], r.get("bold", False))
             for r in rows], [
                ("前", 0, 0, "#000000", "p", False),
                ("果物の値段", 0, 20, "#334455", "caption", False),
                ("名前", 0, 40, "#aa0000", "th", True),
                ("値", 64, 40, "#aa0000", "th", True),
                ("│", 48, 40, "#112233", "table", False),
                ("りんご", 0, 60, "#005500", "td", False),
                ("100", 64, 60, "#005500", "td", False),
                ("│", 48, 60, "#112233", "table", False),
                ("みかん", 0, 80, "#005500", "td", False),
                ("200", 64, 80, "#005500", "td", False),
                ("│", 48, 80, "#112233", "table", False),
                ("計", 0, 100, "#aa0000", "th", True),
                ("300", 64, 100, "#005500", "td", False),
                ("│", 48, 100, "#112233", "table", False),
                ("後", 0, 120, "#000000", "p", False),
            ])
        self.assertTrue(all(r["size"] == 16 for r in rows))

    def test_zoom_doubles_cells(self):
        page = (Path(__file__).with_name("fixtures") / "stage6d.html").read_bytes()
        normal, zoomed = layout(page, 320), layout(page, 640, 200)
        self.assertEqual([(r["text"], r["x"] * 2, r["y"] * 2) for r in normal],
                         [(r["text"], r["x"], r["y"]) for r in zoomed])

    def test_inline_elements_in_cells(self):
        links = []
        rows = layout(
            b'<table><tr><th><a href="https://a.example/">A</a><em>b</em></th>'
            b'<td><strong>s</strong><code>c</code><br>d</td>'
            b'<td><ul><li>x<li>y</ul><ol><li>z</ol></td></tr></table>'
            b'<style>strong{color:#cc0000}</style>', 320, links=links)
        self.assertEqual(links, ["https://a.example/"])
        self.assertEqual([(r["text"], r["x"], r["y"], r.get("links"), r.get("bold", False))
                          for r in rows], [
            ("Ab", 0, 0, [0, None], True),
            ("s", 48, 0, None, False), ("c", 64, 0, None, False),
            ("d", 48, 20, None, False),
            ("・x", 96, 0, None, False), ("・y", 96, 20, None, False),
            ("1. z", 96, 40, None, False),
            ("│", 32, 0, None, False), ("│", 80, 0, None, False),
            ("│", 32, 20, None, False), ("│", 80, 20, None, False),
            ("│", 32, 40, None, False), ("│", 80, 40, None, False),
        ])
        self.assertEqual(rows[1]["color"], "#cc0000")

    def test_omitted_end_tags(self):
        # </td>・</th>・</tr>・thead/tbody の省略は、明示した表と同じ配置になる。
        explicit = layout(b"<table><thead><tr><th>H</th><th>I</th></tr></thead>"
                          b"<tbody><tr><td>a</td><td>b</td></tr>"
                          b"<tr><td>c</td><td>d</td></tr></tbody></table><p>e</p>", 320)
        omitted = layout(b"<table><tr><th>H<th>I<tr><td>a<td>b<tr><td>c<td>d</table>"
                         b"<p>e</p>", 320)
        no_tr = layout(b"<table><th>H<th>I<tr><td>a<td>b<tr><td>c<td>d</table><p>e</p>", 320)
        self.assertEqual(omitted, explicit)
        self.assertEqual(no_tr, explicit)
        self.assertEqual(cells(explicit)[:3], [("H", 0, 0), ("I", 32, 0), ("│", 16, 0)])
        self.assertEqual(cells(explicit)[-1], ("e", 0, 60))

    def test_end_tags_stay_inside_table(self):
        # 表の外で開いた要素の終了タグはセルを越えて閉じない。表の後の本文も残る。
        rows = layout(b"<div>A<table><tr><td>b</div>c<td>d</table>E</div>"
                      b"<ul><li>F<table><tr><td><li>g</td></tr></table><li>H</ul>", 320)
        self.assertEqual([(r["text"], r["x"], r["y"], r["tag"]) for r in rows], [
            ("A", 0, 0, "div"), ("bc", 0, 20, "td"), ("d", 48, 20, "td"),
            ("│", 32, 20, "table"), ("E", 0, 40, "div"), ("・F", 0, 60, "li"),
            ("・g", 0, 80, "li"), ("・H", 0, 100, "li"),
        ])

    def test_empty_and_ragged_rows(self):
        rows = layout(b"<table><tr><td>a<td><td>c<tr><td><tr><td>d<td>e<td>f<td>g"
                      b"<tr><td><td><td></table><p>z</p>", 320)
        self.assertEqual(cells(rows), [
            ("a", 0, 0), ("c", 64, 0), ("│", 16, 0), ("│", 48, 0),
            ("d", 0, 20), ("e", 32, 20), ("f", 64, 20), ("g", 96, 20),
            ("│", 16, 20), ("│", 48, 20), ("│", 80, 20),
            ("z", 0, 40),
        ])

    def test_nested_tables(self):
        rows = layout(b"<table><tr><td>a<table><tr><td>x<td>y</table><td>b</table>", 320)
        self.assertEqual(cells(rows), [
            ("a", 0, 0), ("x", 0, 20), ("y", 32, 20), ("│", 16, 20),
            ("b", 64, 0), ("│", 48, 0), ("│", 48, 20),
        ])

    def test_deep_nesting_keeps_text(self):
        # 入れ子は MAX_TABLE_DEPTH まで。それより内側は構造を作らず文字だけ残す。
        depth = kagami.MAX_TABLE_DEPTH
        page = b"<table><tr><td>" * (depth + 3) + b"in<td>ner<tr><td>last" + b"</table>" * 3
        rows = layout(page, 2000)
        self.assertEqual("".join(r["text"] for r in rows if r["tag"] != "table"),
                         "in nerlast")
        self.assertEqual([r["y"] for r in rows if r["tag"] != "table"], [0, 20])
        many = layout(b"<table><tr><td>a" * 4000, 900)
        text = "".join(r["text"] for r in many if r["tag"] != "table")
        self.assertEqual(text.replace(" ", ""), "a" * 4000)

    def test_colspan_and_rowspan(self):
        rows = layout(b"<table><tr><td colspan=2>wide<td>c<tr><td>a<td>b<td>d</table>", 320)
        self.assertEqual(cells(rows), [
            ("wide", 0, 0), ("c", 80, 0), ("│", 64, 0),
            ("a", 0, 20), ("b", 32, 20), ("d", 80, 20), ("│", 16, 20), ("│", 64, 20),
        ])
        # 巨大な colspan は表の最大セル数で打ち切る。0・不正値は 1。
        huge = layout(b"<table><tr><td colspan=100000>wide<tr><td>a<td>b<td>c</table>", 320)
        span = layout(b"<table><tr><td colspan=3>wide<tr><td>a<td>b<td>c</table>", 320)
        self.assertEqual(huge, span)
        self.assertEqual(cells(huge)[0], ("wide", 0, 0))
        for value in (b"0", b"x", b"-2", b""):
            page = b"<table><tr><td colspan='" + value + b"'>p<td>q</table>"
            self.assertEqual(cells(layout(page, 320))[:2], [("p", 0, 0), ("q", 32, 0)])
        self.assertEqual(kagami.colspan(" +12"), 12)
        self.assertEqual(kagami.colspan("9" * 5000), kagami.MAX_SPAN)
        # 過大な rowspan も表末で打ち切る。
        rowspan = layout(b"<table><tr><td rowspan=100000>r<td>s<tr><td>t</table>", 320)
        self.assertEqual(cells(rowspan), [("r", 0, 0), ("s", 32, 0), ("│", 16, 0), ("t", 32, 20), ("│", 16, 20)])

    def test_huge_colspan_rows_stay_bounded(self):
        page = b"<table>" + b"<tr><td colspan=100000>x<td colspan=99999>y" * 3000
        start = time.monotonic()
        rows = layout(page[:kagami.MAX_BYTES], 900)
        self.assertLess(time.monotonic() - start, kagami.SECONDS)
        self.assertEqual(rows[:3], [
            dict(tag="td", text="x", x=0, y=0, size=16, color="#000000"),
            dict(tag="td", text="y", x=64, y=0, size=16, color="#000000"),
            dict(tag="table", text="│", x=48, y=0, size=16, color="#000000"),
        ])

    def test_colors(self):
        rows = layout(b"<style>TABLE{color:#123456} th{color:#ABCDEF} td{color:#0f0f0f}"
                      b"tr{color:#999999}</style>"
                      b"<table><caption>t</caption><tr><th>h<td>d<span>s</span></table>"
                      b"<style>td{color:#00aa00}</style>", 320)
        self.assertEqual([(r["text"], r["color"]) for r in rows], [
            ("t", "#123456"), ("h", "#abcdef"), ("ds", "#00aa00"), ("│", "#123456"),
        ])
        inherited = layout(b"<style>table{color:#445566}</style>"
                           b"<table><tr><th>h<td>d</table>", 320)
        self.assertEqual({r["color"] for r in inherited}, {"#445566"})

    def test_narrow_width_stacks_cells(self):
        # 列と区切りが幅に収まらない表は、セルを順に縦へ並べる。
        rows = layout(b"<table><tr><th>a<td>b<td>c<tr><td>d</table>", 64)
        self.assertEqual([(r["text"], r["x"], r["y"], r.get("bold", False)) for r in rows], [
            ("a", 0, 0, True), ("b", 0, 20, False), ("c", 0, 40, False), ("d", 0, 60, False),
        ])

    def test_wraps_long_cells_and_shares_width(self):
        rows = layout(b"<table><tr><td>" + "長い文章です".encode() * 5
                      + b"<td>x</table>", 160)
        self.assertEqual(cells(rows), [
            ("長い文章です長い", 0, 0), ("文章です長い文章", 0, 20),
            ("です長い文章です", 0, 40), ("長い文章です", 0, 60),
            ("x", 144, 0), ("│", 128, 0), ("│", 128, 20), ("│", 128, 40), ("│", 128, 60),
        ])

    def test_large_table_within_limits(self):
        page = (b"<table>" + b"<tr><th>k<td>v<td>w" * 10000)[:kagami.MAX_BYTES]
        start = time.monotonic()
        rows = layout(page, 900)
        self.assertLess(time.monotonic() - start, kagami.SECONDS)
        count = page.count(b"<tr>")
        self.assertEqual([r["text"] for r in rows if r["tag"] == "th"], ["k"] * count)
        self.assertEqual(rows[-1]["y"], (count - 1) * 20)
        wide = layout((b"<table><tr>" + b"<td>x" * 20000)[:kagami.MAX_BYTES], 900)
        self.assertEqual(len(wide), (kagami.MAX_BYTES - 11) // 5)

    def test_template_and_stray_table_parts(self):
        rows = layout(b"<p>a<template><table><tr><td>t</table></template>b</p>"
                      b"<div><tr><td>c</td>d</div>", 320)
        self.assertEqual(cells(rows), [("ab", 0, 0), ("cd", 0, 20)])

    def test_mixed_content_in_table(self):
        for page in (b"<table background='http://a.example/x.png'><tr><td>a</table>",
                     b"<table><tr><td style='background:url(http://a.example/x)'>a</table>",
                     b"<table><tr><th><img src='http://a.example/x.png'></table>"):
            with self.assertRaisesRegex(ViewerError, "混在"):
                check_https_document(page)
        check_https_document(b"<table><tr><td><a href='http://a.example/'>a</a></table>")


if __name__ == "__main__":
    unittest.main()
