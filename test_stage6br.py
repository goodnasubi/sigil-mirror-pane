"""段6br　vertical-align 残り補完（行内要素・inline-block/inline-table/inline-flex/inline-grid の baseline 揃え・表セル内 vertical-align）。"""

import time
import unittest

import kagami
from kagami import layout, supports_matches
from viewer import document_text, find_matches


def render(html, width=320, zoom=100, **kwargs):
    return layout(html.encode(), width, zoom, **kwargs)


def spots(html, width=320, zoom=100):
    return [(r["text"], r["x"], r["y"] + r.get("dy", 0)) for r in render(html, width, zoom) if r["text"]]


def at(got, text):
    return next((x, y) for t, x, y in got if t == text)


IB = "display:inline-block"
IT = "display:inline-table"
IF = "display:inline-flex"
IG = "display:inline-grid"


class InlineVerticalAlignTests(unittest.TestCase):
    def test_baseline_top_bottom_and_line_height(self):
        # 32px 文字（行高 40、ベースライン 32）に対して baseline / top / bottom が揃い、次行は y=40 から始まる。
        html = ('<p>A<span style="vertical-align:top;font-size:12px">T</span>'
                '<span style="vertical-align:bottom;font-size:12px">B</span>'
                '<span style="font-size:32px">X</span></p><p>next</p>')
        got = spots(html)
        self.assertEqual(at(got, "X"), (40, 0))
        self.assertEqual(at(got, "A"), (0, 16))     # 16 + 16 = 32（X の下端 32 と一致）
        self.assertEqual(at(got, "T"), (16, 0))     # 行上端
        self.assertEqual(at(got, "B"), (28, 25))    # 25 + 15 = 40（行下端）
        self.assertEqual(at(got, "next"), (0, 40))  # 行高 40 の直下

    def test_middle_text_top_text_bottom(self):
        html = ('<p>A<span style="vertical-align:middle;font-size:8px">M</span>'
                '<span style="vertical-align:text-top;font-size:8px">U</span>'
                '<span style="vertical-align:text-bottom;font-size:8px">D</span></p>')
        got = spots(html)
        # 親 16px（上端 -16、中央 -8、行下端 +4）に対して 8px 文字（行高 10）。
        self.assertEqual(at(got, "A")[1], 0)
        self.assertEqual(at(got, "U")[1], 0)    # text-top: 親の上端と同じ
        self.assertEqual(at(got, "M")[1], 4)    # middle: [4, 12] の中央 8 == A[0, 16] の中央 8
        self.assertEqual(at(got, "D")[1], 10)   # text-bottom: 10 + 10 = 20 == 親の行下端 20

    def test_sub_super_and_override_sub_tag(self):
        got = spots('<p>A<span style="vertical-align:super">P</span>'
                    '<span style="vertical-align:sub">B</span></p>')
        self.assertLess(at(got, "P")[1], at(got, "A")[1])
        self.assertGreater(at(got, "B")[1], at(got, "A")[1])
        # <sub> に vertical-align:baseline を明示すると、下付きシフトを上書きしてベースラインに揃う。
        got = spots('<p>A<sub style="vertical-align:baseline">B</sub></p>')
        self.assertEqual(at(got, "A")[1] + 16, at(got, "B")[1] + 12)

    def test_length_percentage_and_calc(self):
        # 正の長さは上へ、負の長さは下へ移動し、0 は baseline と同じ。
        got = spots('<p>A<span style="vertical-align:6px">U</span>'
                    '<span style="vertical-align:-4px">D</span>'
                    '<span style="vertical-align:0">Z</span></p><p>next</p>')
        self.assertEqual(at(got, "U")[1], 0)
        self.assertEqual(at(got, "A")[1], 6)
        self.assertEqual(at(got, "Z")[1], 6)
        self.assertEqual(at(got, "D")[1], 10)
        self.assertEqual(at(got, "next")[1], 30)  # above=22, below=8 -> 30

        # em / rem（1em = 16px）と %（要素自身の line-height 基準）と calc()。
        got = spots('<p style="line-height:40px">A'
                    '<span style="vertical-align:50%">P</span>'
                    '<span style="vertical-align:calc(50% - 4px)">C</span>'
                    '<span style="vertical-align:0.5em">E</span></p>')
        ay = at(got, "A")[1]
        self.assertEqual(ay - at(got, "P")[1], 20)  # 40 * 50% = 20px 上
        self.assertEqual(ay - at(got, "C")[1], 16)  # 20 - 4 = 16px 上
        self.assertEqual(ay - at(got, "E")[1], 8)   # 0.5em = 8px 上

    def test_nested_inline_and_non_inheritance_on_block(self):
        # 行内要素の入れ子では外側の vertical-align に追従して動く。
        got = spots('<p><span style="font-size:32px">X</span>'
                    '<span style="vertical-align:top;font-size:12px">A<b>B</b></span></p>')
        self.assertEqual(at(got, "A")[1], 0)
        self.assertEqual(at(got, "B")[1], 0)
        # ブロック要素への vertical-align は無視され、子へ継承しない。
        self.assertEqual(spots('<div style="vertical-align:top"><p>A<span style="font-size:32px">X</span></p></div>'),
                         spots('<div><p>A<span style="font-size:32px">X</span></p></div>'))

    def test_zoom_200_proportional(self):
        html = ('<p>A<span style="vertical-align:6px">U</span>'
                '<span style="vertical-align:-4px">D</span></p><p>next</p>')
        g1 = spots(html, width=320, zoom=100)
        g2 = spots(html, width=640, zoom=200)
        for label in ("A", "U", "D", "next"):
            self.assertEqual(at(g2, label)[1], at(g1, label)[1] * 2)


class InlineBoxVerticalAlignTests(unittest.TestCase):
    def test_inline_block_baseline_with_border_and_multiline(self):
        # border+padding 付き inline-block の baseline 揃えで、中の文字と前後の文字が同じ y に揃う。
        got = spots(f'<p>before <span style="{IB};border:1px solid red;padding:2px;vertical-align:baseline">AB</span> after</p>')
        self.assertEqual(at(got, "before ")[1], 3)
        self.assertEqual(at(got, "AB")[1], 3)
        self.assertEqual(at(got, " after")[1], 3)
        # 複数行の inline-block は最終行のベースラインに揃う。
        got = spots(f'<span style="{IB};width:100px;vertical-align:baseline"><p>one</p><p>two</p></span><b>after</b>')
        self.assertEqual(at(got, "one")[1], 0)
        self.assertEqual(at(got, "two")[1], 20)
        self.assertEqual(at(got, "after")[1], 20)

    def test_inline_block_empty_and_overflow_hidden_baseline_is_bottom(self):
        # 空の inline-block は箱の下端がベースラインに乗る。
        rows = render(f'<p>A<span style="{IB};width:20px;height:10px;background-color:#f00;vertical-align:baseline"></span>B</p>')
        fill = next(f for r in rows for f in r.get("fills", []))
        self.assertEqual((fill[1], fill[3]), (6, 16))  # 文字下端 16 に箱下端が一致
        # overflow:hidden の箱もマージン下端がベースラインになる。
        got = spots(f'<p>A<span style="{IB};width:40px;height:40px;overflow:hidden;vertical-align:baseline">X</span>B</p>')
        self.assertEqual(at(got, "X")[1], 0)
        self.assertEqual(at(got, "A")[1], 24)  # 40 - 16 = 24（箱の下端 40 に A の下端 40 が一致）

    def test_inline_block_top_middle_bottom_and_length(self):
        html = f'<p>A<span style="{IB};width:30px;height:40px;vertical-align:middle">M</span></p><p>next</p>'
        got = spots(html)
        self.assertEqual(at(got, "M")[1], 0)
        self.assertEqual(at(got, "A")[1], 12)     # 40px 箱の中央 20 に 16px 文字 [12, 28] の中央 20 が一致
        self.assertEqual(at(got, "next")[1], 40)

        got = spots(f'<p>A<span style="{IB};width:30px;height:40px;vertical-align:top">T</span>'
                    f'<span style="{IB};width:30px;height:10px;vertical-align:bottom">B</span></p>')
        self.assertEqual(at(got, "T")[1], 0)
        self.assertEqual(at(got, "B")[1], 30)     # 行高 40 - 箱高 10 = 30

        got = spots(f'<p>A<span style="{IB};vertical-align:10px">U</span></p>')
        self.assertEqual(at(got, "A")[1] - at(got, "U")[1], 10)

    def test_inline_table_flex_grid_vertical_align(self):
        # inline-table は先頭行のベースラインに揃う。
        got = spots(f'<p>A<table style="{IT};vertical-align:baseline"><tr><td>R1</td></tr><tr><td>R2</td></tr></table>B</p>')
        self.assertEqual(at(got, "A")[1], at(got, "R1")[1])
        self.assertEqual(at(got, "B")[1], at(got, "R1")[1])
        self.assertGreater(at(got, "R2")[1], at(got, "R1")[1])

        # inline-flex と inline-grid でも middle / bottom / baseline が効く。
        got_f = spots(f'<p>A<span style="{IF};height:40px;vertical-align:middle"><div>F</div></span></p>')
        self.assertEqual(at(got_f, "A")[1], 12)
        self.assertEqual(at(got_f, "F")[1], 0)

        got_g = spots(f'<p>A<span style="{IG};height:40px;vertical-align:middle"><div>G</div></span></p>')
        self.assertEqual(at(got_g, "A")[1], 12)
        self.assertEqual(at(got_g, "G")[1], 0)

    def test_inline_box_zoom_200(self):
        html = f'<p>A<span style="{IB};width:30px;height:40px;vertical-align:middle">M</span></p><p>next</p>'
        g1 = spots(html, width=320, zoom=100)
        g2 = spots(html, width=640, zoom=200)
        for label in ("A", "M", "next"):
            self.assertEqual(at(g2, label)[1], at(g1, label)[1] * 2)


class TableCellVerticalAlignTests(unittest.TestCase):
    def test_top_middle_bottom_in_td_and_th(self):
        html = ('<table><tr>'
                '<th style="vertical-align:top">T</th>'
                '<td style="vertical-align:middle">M</td>'
                '<td style="vertical-align:bottom">B</td>'
                '<td>1<br>2<br>3</td>'
                '</tr></table><p>after</p>')
        got = spots(html)
        self.assertEqual(at(got, "T")[1], 0)
        self.assertEqual(at(got, "M")[1], 20)     # (60 - 20) // 2 = 20
        self.assertEqual(at(got, "B")[1], 40)     # 60 - 20 = 40
        self.assertEqual(at(got, "after")[1], 60)

        # 拡大率 200% でも比例追従。
        g2 = spots(html, width=640, zoom=200)
        self.assertEqual(at(g2, "T")[1], 0)
        self.assertEqual(at(g2, "M")[1], 40)
        self.assertEqual(at(g2, "B")[1], 80)
        self.assertEqual(at(g2, "after")[1], 120)

    def test_table_cell_baseline_and_row_expansion(self):
        # 32px セルと 16px セルの 1 行目ベースラインが揃う。
        html = ('<table><tr>'
                '<td style="vertical-align:baseline;font-size:32px">BIG</td>'
                '<td style="vertical-align:baseline">sm1<br>sm2</td>'
                '</tr><tr><td>row2</td><td>end</td></tr></table>')
        got = spots(html)
        self.assertEqual(at(got, "BIG")[1], 0)
        self.assertEqual(at(got, "sm1")[1], 16)       # 16 + 16 = 32 == BIG の下端 32
        self.assertEqual(at(got, "sm2")[1], 36)       # 2 行目は 36..56
        self.assertGreaterEqual(at(got, "row2")[1], 56)  # はみ出しを反映して次行と重ならない

        # 片方だけ baseline 明示でも未指定セルのベースラインに揃う。
        got2 = spots('<table><tr><td style="font-size:32px">BIG</td>'
                     '<td style="vertical-align:baseline">sm</td></tr></table>')
        self.assertEqual(at(got2, "sm")[1], 16)

    def test_table_cell_valign_does_not_leak_to_children_and_preserves_copy(self):
        html = ('<table><tr>'
                '<td style="vertical-align:bottom"><span>hi</span></td>'
                '<td>a<br>b<br>c</td>'
                '</tr></table>')
        rows = render(html)
        text = document_text(rows)
        self.assertIn("hi", text)
        self.assertEqual(len(list(find_matches(rows, "hi"))), 1)
        self.assertEqual(at([(r["text"], r["x"], r["y"] + r.get("dy", 0)) for r in rows if r["text"]], "hi")[1], 40)


class CascadeSupportsAndCompatTests(unittest.TestCase):
    def test_supports_matches_truth_table(self):
        valid = [
            "(vertical-align: baseline)",
            "(vertical-align: sub)",
            "(vertical-align: super)",
            "(vertical-align: text-top)",
            "(vertical-align: text-bottom)",
            "(vertical-align: middle)",
            "(vertical-align: top)",
            "(vertical-align: bottom)",
            "(vertical-align: 0)",
            "(vertical-align: 4px)",
            "(vertical-align: -4px)",
            "(vertical-align: 0.5em)",
            "(vertical-align: -1rem)",
            "(vertical-align: 50%)",
            "(vertical-align: -25%)",
            "(vertical-align: calc(4px + 2px))",
            "(vertical-align: calc(50% - 2px))",
            "(vertical-align: var(--va))",
        ]
        invalid = [
            "(vertical-align: center)",
            "(vertical-align: auto)",
            "(vertical-align: normal)",
            "(vertical-align: 10)",
            "(vertical-align: 10fr)",
            "(vertical-align: top bottom)",
            "(vertical-align: calc(10))",
            "(vertical-align: bogus)",
            "not (vertical-align: middle)",
        ]
        for cond in valid:
            with self.subTest(valid=cond):
                self.assertTrue(supports_matches(cond))
        for cond in invalid:
            with self.subTest(invalid=cond):
                self.assertFalse(supports_matches(cond))

    def test_container_style_queries(self):
        html = ('<style>'
                '.c{container-type:inline-size;vertical-align:middle}'
                '@container style(vertical-align: middle){.ok{color:#ff0000}}'
                '@container style(vertical-align: top){.ok{color:#00ff00}}'
                '@container style(vertical-align: center){.ok{color:#0000ff}}'
                '</style><div class="c"><p class="ok">X</p></div>')
        row = next(r for r in render(html) if r["text"] == "X")
        self.assertEqual(row["color"], "#ff0000")

        # 省略時は既定値 baseline として比較される。
        html2 = ('<style>.c{container-type:inline-size}'
                 '@container style(vertical-align: baseline){.ok{color:#ff0000}}'
                 '</style><div class="c"><p class="ok">Y</p></div>')
        row2 = next(r for r in render(html2) if r["text"] == "Y")
        self.assertEqual(row2["color"], "#ff0000")

        # 長さの等価比較（4px == 0.25em）。
        html3 = ('<style>.c{container-type:inline-size;vertical-align:4px}'
                 '@container style(vertical-align: 0.25em){.ok{color:#ff0000}}'
                 '</style><div class="c"><p class="ok">Z</p></div>')
        row3 = next(r for r in render(html3) if r["text"] == "Z")
        self.assertEqual(row3["color"], "#ff0000")

    def test_cascade_var_important_layer_and_invalid_ignored(self):
        html = ('<style>'
                '@layer base { .a { vertical-align: top; } }'
                '@layer over { .a { vertical-align: 10px; } }'
                '.a { --va: 8px; vertical-align: var(--va); vertical-align: center; color: #123456; }'
                '.imp { vertical-align: -6px !important; }'
                '</style>'
                '<p>R<span class="a">A</span><span class="a imp" style="vertical-align:top">B</span></p>')
        rows = render(html)
        got = [(r["text"], r["x"], r["y"] + r.get("dy", 0)) for r in rows if r["text"]]
        # 不正値 center は無視され直前の var(--va)=8px と後続の color:#123456 が生きる。
        self.assertEqual(at(got, "R")[1] - at(got, "A")[1], 8)
        self.assertEqual(next(r["color"] for r in rows if r["text"] == "A"), "#123456")
        # !important がインライン style に勝つ。
        self.assertEqual(at(got, "B")[1] - at(got, "R")[1], 6)

    def test_pages_without_vertical_align_unchanged(self):
        # 段6bo の inline-block（vertical-align なし）の表示が変わらない。
        got = spots(f'<p>before <span style="{IB};border:1px solid red;padding:2px">AB</span> after</p>')
        self.assertEqual(got, [("before ", 0, 0), ("AB", 115, 3), (" after", 150, 0)])
        # 表（vertical-align なし）の表示が変わらない。
        got_t = spots('<table><tr><td>A</td><td>1<br>2</td></tr></table>')
        self.assertEqual(at(got_t, "A")[1], 0)

    def test_hidden_elements_links_and_limits(self):
        links = []
        html = ('<p><a href="https://example.com/a" style="vertical-align:middle">go</a>'
                '<span style="vertical-align:top;display:none">no1</span>'
                '<span style="vertical-align:top;visibility:hidden">no2</span>'
                '<span style="vertical-align:top" hidden>no3</span></p>')
        rows = layout(html.encode(), 320, 100, links=links)
        text = document_text(rows)
        self.assertIn("go", text)
        for secret in ("no1", "no2", "no3"):
            self.assertNotIn(secret, text)
        self.assertEqual(links, ["https://example.com/a"])
        self.assertEqual(len(list(find_matches(rows, "go"))), 1)

        # 既存上限が変わっていないこと。
        self.assertEqual(kagami.MAX_GRID_ITEMS, 64)
        self.assertEqual(kagami.MAX_GRID_TRACKS, 32)
        self.assertEqual(kagami.MAX_FLEX_ITEMS, 64)
        self.assertEqual(kagami.MAX_STICKY, 64)
        self.assertEqual(kagami.MAX_LAYERS, 64)
        self.assertEqual(kagami.MAX_BYTES, 65536)

        # 多数の vertical-align 要素でも配置が 2 秒以内に終わる。
        many = "<p>" + "".join('<span style="vertical-align:middle">x</span>' for _ in range(300)) + "</p>"
        start = time.monotonic()
        render(many)
        self.assertLess(time.monotonic() - start, 2.0)


if __name__ == "__main__":
    unittest.main()
