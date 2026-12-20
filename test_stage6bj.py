"""段6bj　grid残り補完（minmax・repeat(auto-fill/auto-fit)・grid-template-areas/grid-area・justify/align-content）。"""

import time
import unittest

from kagami import MAX_GRID_ITEMS, MAX_GRID_TRACKS, MAX_STICKY, layout, supports_matches
from viewer import document_text, find_matches

ABCD = "<div>A</div><div>B</div><div>C</div><div>D</div>"


def render(html, zoom=100, width=320, **kwargs):
    return layout(html.encode(), width * zoom // 100, zoom, **kwargs)


def spots(html, zoom=100, width=320, **kwargs):
    """(文字, x, y, 描画の下げ量 dy) の並び。"""
    return [(r["text"], r["x"], r["y"], r.get("dy", 0))
            for r in render(html, zoom, width, **kwargs) if r["text"]]


def at(html, **kwargs):
    """(文字, x, 見える y) の並び。"""
    return [(t, x, y + dy) for t, x, y, dy in spots(html, **kwargs)]


def grid(style, inner=ABCD):
    return f'<div style="display:grid;{style}">{inner}</div>'


def first_row_xs(html, **kwargs):
    return [x for _, x, y, _ in spots(html, **kwargs) if y == 0]


class MinmaxTests(unittest.TestCase):
    def test_minmax_column_combinations(self):
        xs = lambda style, inner=ABCD, width=320: first_row_xs(grid(style, inner), width=width)
        # minmax(長さ, fr): 下限を守りつつ余りを分配する。
        self.assertEqual(xs("grid-template-columns:minmax(100px,1fr) 1fr"), [0, 160])
        self.assertEqual(xs("grid-template-columns:minmax(200px,1fr) 1fr"), [0, 200])
        # minmax(0, 1fr): 最小内容幅で押し広げられず、均等に割れる。
        wide = "<div>WWWWWWWWWW</div><div>B</div>"
        self.assertEqual(xs("grid-template-columns:minmax(0,1fr) minmax(0,1fr)", wide, width=100), [0, 50])
        # minmax(長さ, 長さ): 空きがあれば上限まで伸び、狭ければ下限に留まる。
        self.assertEqual(xs("grid-template-columns:minmax(80px,150px) 1fr"), [0, 150])
        self.assertEqual(xs("grid-template-columns:minmax(80px,150px) 150px", width=250), [0, 100])
        # 下限 > 上限 のときは下限が勝つ。
        self.assertEqual(xs("grid-template-columns:minmax(180px,100px) 1fr"), [0, 180])
        # %・auto との組み合わせ。
        self.assertEqual(xs("grid-template-columns:minmax(25%,50%) 1fr"), [0, 160])
        self.assertEqual(xs("grid-template-columns:minmax(100px,auto) 1fr"), [0, 100])
        self.assertEqual(xs("grid-template-columns:minmax(auto,120px) 1fr"), [0, 120])
        self.assertEqual(xs("grid-template-columns:minmax(auto,auto) minmax(auto,auto)"), [0, 160])
        # repeat(回数, minmax(...))
        self.assertEqual(xs("grid-template-columns:repeat(3,minmax(80px,1fr))"), [0, 107, 213])

    def test_minmax_rows_with_and_without_height(self):
        got = at(grid("grid-template-columns:1fr;grid-template-rows:minmax(30px,60px) 1fr;height:120px",
                      "<div>A</div><div>B</div>"))
        self.assertEqual(got, [("A", 0, 0), ("B", 0, 60)])
        got = at(grid("grid-template-columns:1fr;grid-template-rows:minmax(40px,1fr) 40px;height:120px",
                      "<div>A</div><div>B</div>"))
        self.assertEqual(got, [("A", 0, 0), ("B", 0, 80)])
        # height 未確定では fr/auto 上限は中身または下限に収まる。
        got = at(grid("grid-template-columns:1fr;grid-template-rows:minmax(40px,1fr) minmax(30px,auto)",
                      "<div>A</div><div>B</div>") + "<p>x</p>")
        self.assertEqual(got, [("A", 0, 0), ("B", 0, 40), ("x", 0, 70)])

    def test_invalid_minmax_ignored(self):
        plain = at(grid(""))
        for bad in ("grid-template-columns:minmax(1fr,100px)", "grid-template-columns:minmax(10px)",
                    "grid-template-columns:minmax(10px,20px,30px)", "grid-template-columns:minmax(-10px,1fr)",
                    "grid-template-columns:minmax(10px,minmax(20px,1fr))",
                    "grid-template-columns:minmax(calc(10px),1fr)"):
            with self.subTest(bad=bad):
                self.assertEqual(at(grid(bad)), plain)


class AutoRepeatTests(unittest.TestCase):
    def test_auto_fill_and_auto_fit_column_counts(self):
        two = "<div>A</div><div>B</div>"
        # 320px に 100px は 3 列入る。auto-fill は空の 3 列目を残す（各 ~107px）。
        self.assertEqual(first_row_xs(grid("grid-template-columns:repeat(auto-fill,minmax(100px,1fr))", two)),
                         [0, 107])
        # auto-fit は空の 3 列目を畳み、2 列で 320px を分け合う（各 160px）。
        self.assertEqual(first_row_xs(grid("grid-template-columns:repeat(auto-fit,minmax(100px,1fr))", two)),
                         [0, 160])
        # 4 要素なら 3 列目も埋まり、auto-fill と auto-fit は一致する。
        self.assertEqual(at(grid("grid-template-columns:repeat(auto-fill,minmax(100px,1fr))")),
                         at(grid("grid-template-columns:repeat(auto-fit,minmax(100px,1fr))")))
        # gap を含めて列数を決める: 320px で 100px + gap 20px は 2 列（2*100 + 20 = 220 <= 320, 3列は340 > 320）。
        self.assertEqual(first_row_xs(grid("grid-template-columns:repeat(auto-fill,100px);column-gap:20px")),
                         [0, 120])
        # 固定トラックとの併用。
        self.assertEqual(first_row_xs(grid("grid-template-columns:100px repeat(auto-fill,100px)")),
                         [0, 100, 200])

    def test_auto_fit_with_justify_content(self):
        two = "<div>A</div><div>B</div>"
        # 3 列作られるが 3 列目は空で畳まれ、2 列（計 200px）が中央寄せされる。
        self.assertEqual(first_row_xs(grid("grid-template-columns:repeat(auto-fit,100px);justify-content:center", two)),
                         [60, 160])
        # auto-fill では空の 3 列目も残るため、3 列（計 300px）が中央寄せされる。
        self.assertEqual(first_row_xs(grid("grid-template-columns:repeat(auto-fill,100px);justify-content:center", two)),
                         [10, 110])

    def test_auto_repeat_truncates_at_max_grid_tracks(self):
        # 320px に 5px は 64 本入るが、MAX_GRID_TRACKS (=32) で切り詰め（宣言全体は無視しない）。
        items = "<div>A</div>" * (MAX_GRID_TRACKS + 2)
        rows = spots(grid("grid-template-columns:repeat(auto-fill,5px)", items))
        first_row = [r for r in rows if r[2] == 0]
        self.assertEqual(len(first_row), MAX_GRID_TRACKS)
        # 33 個目は 2 行目へ送られる。
        self.assertEqual(rows[MAX_GRID_TRACKS][2], 20)

    def test_auto_repeat_rows(self):
        # height 確定時は高さに応じて展開、未確定時は 1 回。
        got = at(grid("grid-template-columns:1fr;grid-template-rows:repeat(auto-fill,30px);height:100px",
                      "<div>A</div><div>B</div><div>C</div>"))
        self.assertEqual(got, [("A", 0, 0), ("B", 0, 30), ("C", 0, 60)])
        got = at(grid("grid-template-columns:1fr;grid-template-rows:repeat(auto-fill,30px)",
                      "<div>A</div><div>B</div>") + "<p>x</p>")
        self.assertEqual(got, [("A", 0, 0), ("B", 0, 30), ("x", 0, 50)])

    def test_invalid_auto_repeat_ignored(self):
        plain = at(grid(""))
        for bad in ("grid-template-columns:repeat(auto-fill,1fr)",
                    "grid-template-columns:repeat(auto-fit,auto)",
                    "grid-template-columns:repeat(auto-fill,minmax(auto,1fr))",
                    "grid-template-columns:repeat(auto-fill,100px) repeat(auto-fit,100px)",
                    "grid-template-columns:1fr repeat(auto-fill,100px)",
                    "grid-template-columns:auto repeat(auto-fill,100px)",
                    "grid-template-columns:repeat(auto-fill,repeat(2,50px))"):
            with self.subTest(bad=bad):
                self.assertEqual(at(grid(bad)), plain)


class TemplateAreasTests(unittest.TestCase):
    def test_named_areas_and_empty_dot_cells(self):
        html = grid(
            "grid-template-columns:100px 1fr;grid-template-areas:'header header' 'nav main' 'footer footer'",
            '<div style="grid-area:footer">F</div>'
            '<div style="grid-area:main">M</div>'
            '<div style="grid-area:header">H</div>'
            '<div style="grid-area:nav">N</div>',
        )
        self.assertEqual(at(html), [("H", 0, 0), ("N", 0, 20), ("M", 100, 20), ("F", 0, 40)])
        # 空セル（. と ...）を挟んで配置する。
        dotted = grid(
            "grid-template-columns:100px 100px 100px;grid-template-areas:'a . b' 'c ... d'",
            '<div style="grid-area:b">B</div><div style="grid-area:a">A</div>'
            '<div style="grid-area:d">D</div><div style="grid-area:c">C</div>',
        )
        self.assertEqual(at(dotted), [("A", 0, 0), ("B", 200, 0), ("C", 0, 20), ("D", 200, 20)])

    def test_areas_define_columns_and_unknown_area_falls_back(self):
        # grid-template-columns 省略でも grid-template-areas の列数から列を作る。
        html = grid("grid-template-areas:'a b'", '<div style="grid-area:b">B</div><div style="grid-area:a">A</div>')
        self.assertEqual(at(html), [("A", 0, 0), ("B", 160, 0)])
        # 大文字小文字を区別し、未定義の領域名は自動配置にフォールバックする。
        case_html = grid("grid-template-columns:100px 100px;grid-template-areas:'Head Body'",
                         '<div style="grid-area:Body">B</div><div style="grid-area:head">H</div>')
        self.assertEqual(at(case_html), [("H", 0, 0), ("B", 100, 0)])

    def test_grid_area_numeric_shorthand_and_override(self):
        html = grid("grid-template-columns:100px 100px 100px",
                    '<div style="grid-area:1 / 2 / 2 / 4">A</div><div style="grid-area:2 / 1">B</div>')
        self.assertEqual(at(html), [("A", 100, 0), ("B", 0, 20)])
        # 後続の grid-column が grid-area の列側だけを上書きできる。
        html2 = grid("grid-template-columns:100px 100px;grid-template-areas:'a b' 'c d'",
                     '<div style="grid-area:d;grid-column:1">X</div><div style="grid-area:a">A</div>')
        self.assertEqual(at(html2), [("A", 0, 0), ("X", 0, 20)])

    def test_invalid_areas_and_grid_area_ignored(self):
        plain = at(grid("grid-template-columns:100px 100px",
                        '<div style="grid-area:b">B</div><div style="grid-area:a">A</div>'))
        for bad in (
            "grid-template-areas:'a a' 'a b'",       # L 字（非矩形）
            "grid-template-areas:'a b a'",           # 分離領域
            "grid-template-areas:'a b' 'c'",         # 列数不一致
            "grid-template-areas:''",                # 空行
            "grid-template-areas:'a 1'",             # 不正文字
            "grid-template-areas:a b",               # 引用符なし
            "grid-template-areas:'" + " ".join(f"a{i}" for i in range(MAX_GRID_TRACKS + 1)) + "'",
        ):
            with self.subTest(bad=bad):
                html = grid("grid-template-columns:100px 100px;" + bad,
                            '<div style="grid-area:b">B</div><div style="grid-area:a">A</div>')
                self.assertEqual(at(html), plain)
        plain2 = at(grid("grid-template-columns:100px 100px"))
        for bad_area in ("grid-area:a b", "grid-area:0 / 1", "grid-area:.", "grid-area:1 / 2 / 3 / 4 / 5"):
            with self.subTest(bad_area=bad_area):
                html = grid("grid-template-columns:100px 100px",
                            f"<div style='{bad_area}'>A</div><div>B</div><div>C</div><div>D</div>")
                self.assertEqual(at(html), plain2)


class ContentAlignmentTests(unittest.TestCase):
    def test_justify_content_values(self):
        two = "<div>A</div><div>B</div>"
        base = "grid-template-columns:100px 100px;"
        cases = [
            ("start", [0, 100]),
            ("flex-start", [0, 100]),
            ("left", [0, 100]),
            ("normal", [0, 100]),
            ("stretch", [0, 100]),
            ("end", [120, 220]),
            ("flex-end", [120, 220]),
            ("right", [120, 220]),
            ("center", [60, 160]),
            ("space-between", [0, 220]),
            ("space-around", [30, 190]),
            ("space-evenly", [40, 180]),
        ]
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(first_row_xs(grid(base + f"justify-content:{value}", two)), expected)
        # auto トラック: normal/stretch は伸び、start は自然幅のまま左寄せ。
        self.assertEqual(first_row_xs(grid("grid-template-columns:auto auto;justify-content:stretch", two)), [0, 160])
        self.assertEqual(first_row_xs(grid("grid-template-columns:auto auto;justify-content:start", two)), [0, 16])

    def test_align_content_values(self):
        two = "<div>A</div><div>B</div>"
        base = "grid-template-columns:1fr;grid-template-rows:20px 20px;height:100px;"
        cases = [
            ("start", [0, 20]),
            ("flex-start", [0, 20]),
            ("normal", [0, 20]),
            ("stretch", [0, 20]),
            ("end", [60, 80]),
            ("flex-end", [60, 80]),
            ("center", [30, 50]),
            ("space-between", [0, 80]),
            ("space-around", [15, 65]),
            ("space-evenly", [20, 60]),
        ]
        for value, expected in cases:
            with self.subTest(value=value):
                ys = [y for _, _, y in at(grid(base + f"align-content:{value}", two))]
                self.assertEqual(ys, expected)
        # height 未確定では余りがなく上詰め。
        self.assertEqual([y for _, _, y in at(grid("grid-template-columns:1fr;align-content:end", two))], [0, 20])
        # auto 行: stretch は伸び、end は伸びず下寄せ。
        self.assertEqual([y for _, _, y in at(grid("grid-template-columns:1fr;height:100px;align-content:stretch", two))],
                         [0, 50])
        self.assertEqual([y for _, _, y in at(grid("grid-template-columns:1fr;height:100px;align-content:end", two))],
                         [60, 80])

    def test_invalid_content_alignment_ignored(self):
        two = "<div>A</div><div>B</div>"
        base = "grid-template-columns:100px 100px;height:100px;"
        plain = at(grid(base, two))
        for bad in ("justify-content:bogus", "align-content:bogus", "align-content:left", "align-content:right"):
            with self.subTest(bad=bad):
                self.assertEqual(at(grid(base + bad, two)), plain)


class CascadeSupportsAndCompatTests(unittest.TestCase):
    def test_supports_and_container_style_match_implementation(self):
        for cond, expected in [
            ("(grid-template-columns: minmax(100px, 1fr))", True),
            ("(grid-template-columns: minmax(0, 1fr))", True),
            ("(grid-template-columns: minmax(auto, 200px))", True),
            ("(grid-template-columns: minmax(1fr, 100px))", False),
            ("(grid-template-columns: repeat(auto-fill, minmax(100px, 1fr)))", True),
            ("(grid-template-columns: repeat(auto-fit, 100px))", True),
            ("(grid-template-columns: repeat(auto-fill, 1fr))", False),
            ("(grid-template-columns: repeat(auto-fill, 100px) repeat(auto-fit, 100px))", False),
            ('(grid-template-areas: "a b" "c .")', True),
            ("(grid-template-areas: none)", True),
            ('(grid-template-areas: "a a" "a b")', False),
            ("(grid-area: header)", True),
            ("(grid-area: 1 / 1 / 2 / 3)", True),
            ("(grid-area: 0 / 1)", False),
            ("(justify-content: stretch)", True),
            ("(align-content: center)", True),
            ("(align-content: space-evenly)", True),
            ("(align-content: stretch)", True),
            ("(align-content: left)", False),
            ("(align-content: bogus)", False),
            ("(display: ruby-base-container)", False),
            ("(grid-template-columns: masonry)", False),
            ("(grid-template-columns: fit-content(2fr))", False),
        ]:
            with self.subTest(cond=cond):
                self.assertIs(supports_matches(cond), expected)

        css = (
            '<style>.c{container-type:inline-size;display:grid;'
            'grid-template-columns:repeat(auto-fit,minmax(100px,1fr));'
            'grid-template-areas:"h h" "a b";align-content:center}'
            '@container style(grid-template-columns: repeat(auto-fit, minmax(100px, 1fr))){.k{color:#ff0000}}'
            '@container style(grid-template-areas: "h h" "a b"){.k{background-color:#0000ff}}'
            '@container style(align-content: center){.k{font-weight:bold}}</style>'
        )
        row = next(r for r in render(css + '<div class="c"><p class="k">A</p></div>') if r["text"] == "A")
        self.assertEqual((row["color"], row["background"], row["bold"]), ("#ff0000", "#0000ff", True))

    def test_cascade_specificity_var_media_and_non_inheritance(self):
        css = (
            '<style>.g{display:grid;grid-template-columns:var(--cols);--cols:repeat(auto-fit,minmax(100px,1fr));'
            'justify-content:start}div.g{justify-content:center}'
            '@media (max-width:350px){.g{grid-template-columns:100px 100px}}</style>'
        )
        self.assertEqual(first_row_xs(css + '<div class="g"><div>A</div><div>B</div></div>', width=320), [60, 160])
        self.assertEqual(first_row_xs(css + '<div class="g"><div>A</div><div>B</div></div>', width=400), [0, 200])
        # grid-template-areas / align-content は継承しない。
        nested = ('<div style=\'display:grid;grid-template-areas:"a b";align-content:end;height:100px\'>'
                  '<div style="grid-area:a"><div>X</div><div>Y</div></div></div>')
        self.assertEqual([(t, x) for t, x, _ in at(nested)], [("X", 0), ("Y", 0)])

    def test_combinations_with_flex_float_position_hidden_links_and_zoom(self):
        # flex・float・position・後続フローとの共存。
        html = (
            '<div style="float:left;width:40px">F</div>'
            '<div style=\'display:grid;grid-template-columns:repeat(auto-fit,minmax(100px,1fr));'
            'grid-template-areas:"top top" "left right";justify-content:center\'>'
            '<div style="grid-area:top;display:flex;gap:10px"><span>T1</span><span>T2</span></div>'
            '<div style="grid-area:left;position:relative;left:5px">L</div>'
            '<div style="grid-area:right"><a href="https://example.test/r">R</a></div>'
            '<div style="display:none">HIDE1</div><div hidden>HIDE2</div>'
            '<div style="visibility:hidden">HIDE3</div>'
            '</div><p>After</p>'
        )
        links = []
        rows = render(html, links=links)
        texts = [r["text"] for r in rows if r["text"]]
        self.assertNotIn("HIDE1", texts)
        self.assertNotIn("HIDE2", texts)
        self.assertEqual(links, ["https://example.test/r"])
        self.assertEqual(len(list(find_matches(rows, "R"))), 1)
        self.assertIn("After", document_text(rows))

        # 拡大率 100% と 200% で比例する。
        sample = grid('grid-template-columns:repeat(auto-fill,minmax(100px,1fr));column-gap:10px;'
                      'justify-content:center;align-content:center;height:100px',
                      "<div>A</div><div>B</div>")
        r1 = at(sample, zoom=100)
        r2 = at(sample, zoom=200)
        self.assertEqual([(t, x * 2, y * 2) for t, x, y in r1], r2)

    def test_limits_and_performance_preserved(self):
        self.assertEqual(MAX_GRID_ITEMS, 64)
        self.assertEqual(MAX_GRID_TRACKS, 32)
        self.assertEqual(MAX_STICKY, 64)
        many = "<div>A</div>" * (MAX_GRID_ITEMS + 10)
        start = time.monotonic()
        rows = render(grid("grid-template-columns:repeat(auto-fit,minmax(10px,1fr))", many))
        self.assertLess(time.monotonic() - start, 2.0)
        self.assertEqual(len([r for r in rows if r["text"]]), MAX_GRID_ITEMS + 10)


if __name__ == "__main__":
    unittest.main()
