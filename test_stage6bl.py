"""段6bl　grid 残り補完3（行名・calc() トラック・min-content / max-content / fit-content()）。"""

import time
import unittest

from kagami import MAX_GRID_TRACKS, MAX_LINE_NAMES, grid_line_edge, grid_tracks, layout, parse_calc, supports_matches
from viewer import document_text, find_matches


def render(html, width=320, zoom=100, **kwargs):
    return layout(html.encode(), width, zoom, **kwargs)


def spots(html, width=320, zoom=100):
    return [(r["text"], r["x"], r["y"] + r.get("dy", 0)) for r in render(html, width, zoom) if r["text"]]


def grid(style, body, width=320, zoom=100):
    return spots(f'<div style="display:grid;{style}">{body}</div>', width, zoom)


def at(got, text):
    return next((x, y) for t, x, y in got if t == text)


class LineNameTests(unittest.TestCase):
    def test_parse_line_names(self):
        tracks = grid_tracks("[a] 50px [b c] 1fr [d]")
        self.assertEqual(tuple(tracks), (("len", 50.0), ("fr", 1.0)))
        self.assertEqual(tracks.names, (("a",), ("b", "c"), ("d",)))
        # repeat() の中の名前は回数ぶん展開され、継ぎ目の名前は同じ線にまとまる。
        rep = grid_tracks("repeat(2, [x] 10px) [end]")
        self.assertEqual(rep.names, (("x",), ("x",), ("end",)))
        # 名前は大文字小文字を区別する。予約語・不正な名前・閉じない括弧・自動繰り返しの中の名前は宣言ごと無効。
        self.assertEqual(grid_tracks("[Main] 1fr [main]").names, (("Main",), ("main",)))
        for bad in ("[auto] 1fr", "[span] 1fr", "[1a] 1fr", "1fr [a", "[a [b]] 1fr", "[a] [b]",
                    "repeat(auto-fill, [a] 1fr)", "repeat(auto-fill, [a])"):
            with self.subTest(bad=bad):
                self.assertIsNone(grid_tracks(bad))

    def test_parse_line_edges(self):
        for text, expected in [
            ("main", ("name", "main", 1)), ("Main-Start", ("name", "Main-Start", 1)),
            ("2 x", ("name", "x", 2)), ("x 2", ("name", "x", 2)), ("-1 x", ("name", "x", -1)),
            ("span x", ("spanname", "x", 1)), ("span 2 x", ("spanname", "x", 2)), ("span x 2", ("spanname", "x", 2)),
            ("span 3", ("span", 3)), ("4", ("line", 4)), ("auto", None),
        ]:
            with self.subTest(text=text):
                self.assertEqual(grid_line_edge(text), expected)
        for bad in ("span", "span 2 3", "span x y", "x y", "0 x", "span 0 x", "span span", "1x"):
            with self.subTest(bad=bad):
                self.assertIs(grid_line_edge(bad), False)

    def test_named_lines_place_items_and_spans(self):
        cols = "grid-template-columns:[a] 50px [b] 100px [c] 30px [d]"
        got = grid(cols, "<div style='grid-column:b / c'>X</div><div style='grid-column:a / b'>Y</div>")
        self.assertEqual(at(got, "X"), (50, 0))
        # 行は進んだ位置から探す（列が戻るので次の行）。
        self.assertEqual(at(got, "Y"), (0, 20))
        # 名前で始端を決めて span で幅を決める／終端の span 名前
        got = grid(cols, "<div style='grid-column:b / span 2'>X</div>")
        self.assertEqual(at(got, "X"), (50, 0))
        got = grid("grid-template-columns:[a] 20px [b] 20px [c] 20px [d]",
                   "<div style='grid-column:span b / d'>X</div>")
        self.assertEqual(at(got, "X"), (20, 0))
        # 名前つき線への配置は、span で幅が変わることを中のセルの位置で確かめる。
        html = ("<div style='display:grid;grid-template-columns:[a] 40px [b] 40px [c] 40px [d] 40px'>"
                "<div style='grid-column:a / span c'>X</div><div>Y</div><div>Z</div></div>")
        got = spots(html)
        self.assertEqual((at(got, "X"), at(got, "Y"), at(got, "Z")), ((0, 0), (80, 0), (120, 0)))

    def test_ordinals_negative_and_multiple_names(self):
        cols = "grid-template-columns:[x] 20px [x] 20px [x] 20px"
        got = grid(cols, "<div style='grid-column:x 2'>A</div>"
                         "<div style='grid-column:-1 x'>B</div>")
        self.assertEqual(at(got, "A"), (20, 0))
        self.assertEqual(at(got, "B"), (40, 0))
        # 複数名 [a b] は同じ線を両方の名前で指せる。
        got = grid("grid-template-columns:[a b] 30px [c b] 30px", "<div style='grid-column:b 2'>A</div>")
        self.assertEqual(at(got, "A"), (30, 0))

    def test_missing_and_out_of_range_names_are_auto(self):
        # 存在しない名前・序数が線の数を超えるときは auto（空き位置へ自動配置）。
        for edge in ("nope", "x 5", "-5 x", "span nope"):
            with self.subTest(edge=edge):
                got = grid("grid-template-columns:[x] 20px 20px", f"<div style='grid-column:{edge}'>A</div><div>B</div>")
                self.assertEqual(got, [("A", 0, 0), ("B", 20, 0)])

    def test_area_name_wins_over_same_named_line(self):
        # grid-area の名前は、領域名（`<名>-start` / `<名>-end` の暗黙の線を含む）が先、同名の線は後。
        html = ("<div style=\"display:grid;grid-template-areas:'a b';grid-template-columns:[b] 30px 50px\">"
                "<div style='grid-area:b'>X</div></div>")
        self.assertEqual(spots(html), [("X", 30, 0)])
        # 領域がなければ同名の線に置く。
        html = "<div style='display:grid;grid-template-columns:30px [m] 50px [n]'><div style='grid-area:m'>X</div></div>"
        self.assertEqual(spots(html), [("X", 30, 0)])
        # 暗黙の線 `<領域名>-start` / `-end` を grid-column で指せる。
        got = grid("grid-template-areas:'a b';grid-template-columns:30px 50px",
                   "<div style='grid-column:b-start / b-end'>X</div>")
        self.assertEqual(spots(
            "<div style=\"display:grid;grid-template-areas:'a b';grid-template-columns:30px 50px\">"
            "<div style='grid-column:b-start / b-end'>X</div></div>"), [("X", 30, 0)])
        self.assertEqual(got, [("X", 30, 0)])

    def test_row_names_and_repeat_names(self):
        got = grid("grid-template-rows:[top] 30px [mid] 30px [bot]",
                   "<div style='grid-row:mid / bot'>X</div><div style='grid-row:top'>Y</div>")
        self.assertEqual((at(got, "Y"), at(got, "X")), ((0, 0), (0, 30)))
        got = grid("grid-template-columns:repeat(2,[c] 30px [d]) [e]",
                   "<div style='grid-column:d / e'>X</div>")
        self.assertEqual(at(got, "X"), (30, 0))
        # 名前は大文字小文字を区別する。
        got = grid("grid-template-columns:[Main] 30px [main] 50px",
                   "<div style='grid-column:main'>X</div><div style='grid-column:Main'>Y</div>")
        self.assertEqual((at(got, "X"), at(got, "Y")), ((30, 0), (0, 20)))


class CalcTrackTests(unittest.TestCase):
    def test_parse_calc(self):
        for text, expected in [
            ("100% - 20px", (-20.0, 100.0)), ("2 * (10px + 5px)", (30.0, 0.0)), ("(10px + 20px) / 3", (10.0, 0.0)),
            ("50% + 1em", (16.0, 50.0)), ("calc(10px + 2px) * 2", (24.0, 0.0)), ("-5px + 10px", (5.0, 0.0)),
        ]:
            with self.subTest(text=text):
                self.assertEqual(parse_calc(text), expected)
        for bad in ("1px / 0", "100%-20px", "10px * 2px", "10px + 2", "", "10px +", "((1px)", "1px 2px", "10px / 1px"):
            with self.subTest(bad=bad):
                self.assertIsNone(parse_calc(bad))

    def test_calc_tracks_resolve_against_container(self):
        got = grid("grid-template-columns:calc(100% - 100px) 100px", "<div>A</div><div>B</div>")
        self.assertEqual(at(got, "B"), (220, 0))
        got = grid("grid-template-columns:calc(50% + 10px) 1fr", "<div>A</div><div>B</div>")
        self.assertEqual(at(got, "B"), (170, 0))
        got = grid("grid-template-columns:calc((100px + 20px) * 2) 1fr", "<div>A</div><div>B</div>")
        self.assertEqual(at(got, "B"), (240, 0))
        # 幅が変わると % 部分が追従する。
        self.assertEqual(at(grid("grid-template-columns:calc(100% - 100px) 100px", "<div>A</div><div>B</div>", width=200), "B"),
                         (100, 0))
        # 結果が負になる calc() は 0 幅（レイアウト時に 0 へ切り上げ）。
        got = grid("grid-template-columns:calc(100% - 400px) 1fr", "<div>A</div><div>B</div>")
        self.assertEqual(at(got, "B"), (0, 0))

    def test_calc_in_minmax_auto_and_repeat(self):
        got = grid("grid-template-columns:minmax(calc(10% + 20px),calc(50% - 10px)) 1fr", "<div>A</div><div>B</div>")
        self.assertEqual(at(got, "B"), (150, 0))
        got = grid("grid-auto-columns:calc(25% + 10px);grid-auto-flow:column", "<div>A</div><div>B</div>")
        self.assertEqual(at(got, "B"), (90, 0))
        got = grid("grid-template-columns:repeat(auto-fill,calc(20% + 20px))", "".join(f"<div>{c}</div>" for c in "ABCDEF"))
        # 1 本 84px → 3 本入る（252px）。4 本目は次の行。
        self.assertEqual((at(got, "C"), at(got, "D")), ((168, 0), (0, 20)))

    def test_calc_rows_use_container_height(self):
        html = ("<div style='display:grid;height:100px;grid-template-rows:calc(50% - 10px) 1fr'>"
                "<div>A</div><div>B</div></div>")
        self.assertEqual(at(spots(html), "B"), (0, 40))
        # 高さが確定しないときの % つき calc() は auto 扱い（中身の高さ）。
        html = "<div style='display:grid;grid-template-rows:calc(50% - 10px) 1fr'><div>A</div><div>B</div></div>"
        self.assertEqual(at(spots(html), "B"), (0, 20))

    def test_invalid_calc_ignores_only_the_declaration(self):
        for bad in ("calc(1px/0) 50px", "calc(100%-20px) 50px", "calc(10px - 20px) 50px", "calc(10px * 2px) 50px",
                    "calc(10px + 1fr) 50px", "calc() 50px"):
            with self.subTest(bad=bad):
                self.assertEqual(grid(f"grid-template-columns:{bad}", "<div>A</div><div>B</div>"),
                                 [("A", 0, 0), ("B", 0, 20)])
        # 後続の有効な宣言は効く（カスケード）。
        self.assertEqual(at(grid("grid-template-columns:calc(1px/0) 50px;grid-template-columns:40px 1fr",
                                 "<div>A</div><div>B</div>"), "B"), (40, 0))


class IntrinsicTrackTests(unittest.TestCase):
    def test_parse_intrinsic_tracks(self):
        self.assertEqual(tuple(grid_tracks("min-content max-content fit-content(50px) fit-content(calc(10% + 5px))")),
                         (("min-content",), ("max-content",), ("fit-content", ("len", 50.0)),
                          ("fit-content", ("calc", 5.0, 10.0))))
        self.assertEqual(tuple(grid_tracks("minmax(min-content, max-content) minmax(10px, min-content)")),
                         (("minmax", ("min-content",), ("max-content",)), ("minmax", ("len", 10.0), ("min-content",))))
        for bad in ("fit-content(1fr)", "fit-content(auto)", "fit-content()", "minmax(fit-content(10px), 1fr)",
                    "minmax(1fr, 10px)", "repeat(auto-fill, min-content)", "min-content(1)", "masonry"):
            with self.subTest(bad=bad):
                self.assertIsNone(grid_tracks(bad))

    def test_min_content_max_content_and_fit_content_widths(self):
        body = "<div>aa bb</div><div>cc dd</div><div>E</div>"
        got = grid("grid-template-columns:min-content max-content 1fr", body)
        # min-content は最も長い語の幅、max-content は 1 行に並べた幅。
        self.assertEqual((at(got, "bb"), at(got, "cc dd"), at(got, "E")), ((0, 20), (48, 0), (128, 0)))
        # fit-content(上限) は max-content を上限で切る（ただし min-content は下回らない）。
        wide = "<div>aaaa bbbb cccc</div><div>E</div>"
        for limit, expected in (("100px", 100), ("20px", 80), ("1000px", 224)):
            with self.subTest(limit=limit):
                got = grid(f"grid-template-columns:fit-content({limit}) 1fr", wide)
                self.assertEqual(at(got, "E"), (expected, 0))
        # 伸びない: 余りは 1fr の側へ（max-content は auto と違い広がらない）。
        got = grid("grid-template-columns:max-content max-content", "<div>A</div><div>B</div>")
        self.assertEqual(at(got, "B"), (16, 0))

    def test_intrinsic_in_minmax(self):
        got = grid("grid-template-columns:minmax(min-content,100px) minmax(50px,max-content)", "<div>ab</div><div>cdefg</div>")
        self.assertEqual(at(got, "cdefg"), (100, 0))
        got = grid("grid-template-columns:minmax(min-content,1fr) 40px", "<div>ab cd</div><div>E</div>")
        self.assertEqual(at(got, "E"), (280, 0))

    def test_intrinsic_rows(self):
        # 行の min-content / max-content は中身の高さ、fit-content(上限) は上限で切る。
        got = grid("grid-template-rows:fit-content(30px) min-content 1fr", "<div>A<br>B<br>C</div><div>D<br>E</div><div>F</div>")
        self.assertEqual((at(got, "D"), at(got, "F")), ((0, 30), (0, 70)))
        got = grid("grid-template-rows:max-content", "<div>A<br>B</div><div>C</div>")
        self.assertEqual(at(got, "C"), (0, 40))

    def test_grid_auto_tracks_accept_new_syntax(self):
        got = grid("grid-auto-flow:column;grid-auto-columns:min-content max-content", "<div>aa bb</div><div>cc dd</div><div>E</div>")
        self.assertEqual((at(got, "cc dd"), at(got, "E")), ((48, 0), (48 + 80, 0)))
        got = grid("grid-auto-rows:fit-content(20px)", "<div>A<br>B</div><div>C</div>")
        self.assertEqual(at(got, "C"), (0, 20))


class CombinationTests(unittest.TestCase):
    def test_tracks_over_limit_are_truncated_not_ignored(self):
        names = " ".join(f"[n{i}] 20px" for i in range(MAX_GRID_TRACKS + 8))
        tracks = grid_tracks(names)
        self.assertEqual(len(tracks), MAX_GRID_TRACKS)
        self.assertEqual(len(tracks.names), MAX_GRID_TRACKS + 1)
        got = grid(f"grid-template-columns:{names}", "".join("<div>t</div>" for _ in range(MAX_GRID_TRACKS + 2)),
                   width=2000)
        self.assertEqual(len(got), MAX_GRID_TRACKS + 2)
        self.assertEqual(got[MAX_GRID_TRACKS - 1][1:], (20 * (MAX_GRID_TRACKS - 1), 0))
        self.assertEqual(got[MAX_GRID_TRACKS][1:], (0, 20))
        # 新しい書き方を含まない宣言は従来どおり、上限超過で宣言ごと無視。
        self.assertIsNone(grid_tracks(" ".join(["10px"] * (MAX_GRID_TRACKS + 1))))
        self.assertIsNone(grid_tracks(f"repeat({MAX_GRID_TRACKS + 1}, 10px)"))
        # 新しい書き方を含む repeat() は 32 本で切り詰め。
        self.assertEqual(len(grid_tracks("repeat(40, min-content)")), MAX_GRID_TRACKS)

    def test_auto_repeat_respects_track_limit_and_rejects_intrinsic(self):
        # repeat(auto-fill|auto-fit, ...) も MAX_GRID_TRACKS を超える宣言は従来どおり無視する（迂回しない）。
        self.assertIsNone(grid_tracks("repeat(auto-fill, " + " ".join(["50px"] * (MAX_GRID_TRACKS + 8)) + ")"))
        self.assertIsNone(grid_tracks(" ".join(["10px"] * MAX_GRID_TRACKS) + " repeat(auto-fill, 50px)"))
        self.assertIsNotNone(grid_tracks(" ".join(["10px"] * (MAX_GRID_TRACKS - 1)) + " repeat(auto-fill, 50px)"))
        # 自動繰り返しの中の、回数を決められない内在寸法（内在寸法だけのトラック）は対応外（段6bn で minmax() の片側が固定の形は対応）。
        for bad in ("repeat(auto-fill, min-content)", "repeat(auto-fit, minmax(min-content, max-content))",
                    "repeat(auto-fill, fit-content(10px))"):
            with self.subTest(bad=bad):
                self.assertIsNone(grid_tracks(bad))
                self.assertIs(supports_matches(f"(grid-template-columns: {bad})"), False)
        self.assertIsNotNone(grid_tracks("repeat(auto-fill, minmax(10px, 100px))"))

    def test_line_names_per_line_are_bounded(self):
        # 1 本の線へまとめた名前は 16 個まで。超える宣言は（括弧を分けても）無視する。計算量も上限で抑える。
        ok = " ".join(f"[a{i}]" for i in range(MAX_LINE_NAMES)) + " 1fr"
        self.assertEqual(len(grid_tracks(ok).names[0]), MAX_LINE_NAMES)
        self.assertIsNone(grid_tracks(" ".join(f"[a{i}]" for i in range(MAX_LINE_NAMES + 1)) + " 1fr"))
        self.assertIsNone(grid_tracks("1fr " + " ".join(f"[a{i}]" for i in range(MAX_LINE_NAMES + 1))))
        big = " ".join("[" + " ".join(f"n{i * 16 + j}" for j in range(16)) + "]" for i in range(3000)) + " 1fr"
        start = time.monotonic()
        self.assertIsNone(grid_tracks(big))
        self.assertLess(time.monotonic() - start, 0.5)
        # 同じ名前の重複は 1 つに数える。
        self.assertEqual(grid_tracks(" ".join(["[x]"] * 100) + " 1fr").names[0], ("x",))

    def test_inline_grid_fit_content_keeps_min_content_floor(self):
        body = "<span>aaaa bbbb</span><span>B</span>"
        block = grid("grid-template-columns:fit-content(20px) 10px", "<div>aaaa bbbb</div><div>B</div>")
        inline = spots(f"<p><span style='display:inline-grid;grid-template-columns:fit-content(20px) 10px'>{body}</span>Z</p>")
        # 外寸が下限（最小幅 80px）を守るので、B の位置はブロックの格子と同じで、後続テキストもその右に来る。
        self.assertEqual(at(inline, "B")[0], at(block, "B")[0])
        self.assertEqual(at(inline, "Z")[0], at(block, "B")[0] + 10)
        # minmax() の内在寸法も同じ下限・上限で外寸に反映される。
        for cols in ("minmax(min-content, 20px) 10px", "minmax(min-content, min-content) 10px", "min-content 10px"):
            with self.subTest(cols=cols):
                block = grid(f"grid-template-columns:{cols}", "<div>aaaa bbbb</div><div>B</div>")
                inline = spots(f"<p><span style='display:inline-grid;grid-template-columns:{cols}'>{body}</span>Z</p>")
                self.assertEqual(at(inline, "B")[0], at(block, "B")[0])

    def test_invalid_token_after_truncation_and_non_finite_calc_are_invalid(self):
        names = " ".join(f"[n{i}] 10px" for i in range(MAX_GRID_TRACKS + 1))
        self.assertIsNotNone(grid_tracks(names))
        self.assertIsNone(grid_tracks(names + " bogus"))
        self.assertIsNone(grid_tracks(names + " [auto]"))
        self.assertIsNone(grid_tracks(f"repeat({MAX_GRID_TRACKS + 4}, min-content) bogus"))
        huge = "9" * 400
        for expr in (f"{huge}px * 0", f"{huge}px", f"{huge}px - {huge}px", f"1e5px"):
            with self.subTest(expr=expr):
                self.assertIsNone(parse_calc(expr))
                self.assertIsNone(grid_tracks(f"calc({expr}) 1fr"))

    def test_existing_grid_features_unchanged_with_names(self):
        # 6bi〜6bk: areas・auto-fill・auto-flow・span・order と組み合わせても配置が崩れない。
        html = ("<div style=\"display:grid;grid-template-areas:'h h' 'a b';grid-template-columns:[l] 60px [m] 1fr [r];"
                "grid-auto-rows:20px\"><div style='grid-area:h'>H</div><div style='grid-area:a'>A</div>"
                "<div style='grid-column:m / r'>B</div></div>")
        got = spots(html)
        self.assertEqual((at(got, "H"), at(got, "A"), at(got, "B")), ((0, 0), (0, 20), (60, 20)))
        html = ("<div style='display:grid;grid-auto-flow:column dense;grid-template-rows:[a] 20px [b] 20px [c];"
                "grid-auto-columns:calc(10% + 8px)'>"
                "<div>A</div><div>B</div><div style='grid-row:b'>C</div></div>")
        got = spots(html)
        self.assertEqual((at(got, "A"), at(got, "B"), at(got, "C")), ((0, 0), (0, 20), (40, 20)))

    def test_inline_grid_with_new_tracks(self):
        html = ("<p>P<span style='display:inline-grid;grid-template-columns:calc(20px + 20px) fit-content(100px)'>"
                "<span>A</span><span>B</span></span>Q</p>")
        got = spots(html)
        self.assertEqual((at(got, "A"), at(got, "B")), ((16, 0), (56, 0)))
        self.assertEqual(at(got, "Q"), (72, 0))

    def test_existing_layouts_hidden_links_search_copy_and_zoom(self):
        html = (
            "<h2>H</h2><div style='float:left;width:40px'>F</div>"
            "<div style='clear:both;display:grid;grid-template-columns:[a] calc(50% - 10px) [b] min-content;"
            "grid-template-rows:fit-content(40px)'>"
            "<div style='grid-column:a'><a href='https://example.test/k'>L</a></div>"
            "<div style='display:none'>X</div><div hidden>Y</div><div style='visibility:hidden'>Z</div>"
            "<div style='grid-column:b;position:relative;top:5px'>R</div>"
            "<div style='display:flex'><div>F1</div><div>F2</div></div></div>"
        )
        for zoom in (100, 200):
            with self.subTest(zoom=zoom):
                links, heads = [], []
                rows = render(html, width=320 * zoom // 100, zoom=zoom, links=links, headings=heads)
                text = document_text(rows)
                for word in ("H", "F", "L", "R", "F1", "F2"):
                    self.assertIn(word, text)
                for hidden in ("X", "Y", "Z"):
                    self.assertNotIn(hidden, text)
                self.assertEqual(len(list(find_matches(rows, "L"))), 1)
                self.assertEqual(len(links), 1)
                self.assertEqual([h for h in heads if h], heads)
        # 拡大率 200% でも calc() は幅に追従する。
        got = spots("<div style='display:grid;grid-template-columns:calc(100% - 100px) 100px'><div>A</div><div>B</div></div>",
                    width=640, zoom=200)
        self.assertEqual(at(got, "B"), (440, 0))

    def test_supports_and_container_style_match_implementation(self):
        for cond, expected in [
            ("(grid-template-columns: [a] 1fr [b])", True),
            ("(grid-template-columns: repeat(2, [a] 10px))", True),
            ("(grid-template-columns: calc(100% - 20px) 1fr)", True),
            ("(grid-template-rows: fit-content(30px) min-content max-content)", True),
            ("(grid-template-columns: minmax(min-content, 1fr))", True),
            ("(grid-auto-columns: calc(10px + 5%))", True),
            ("(grid-auto-rows: fit-content(50%))", True),
            ("(grid-column: main / span other)", True),
            ("(grid-area: a / b / c / d)", True),
            ("(grid-column-start: 2 main)", True),
            ("(grid-template-columns: calc(1px / 0))", False),
            ("(grid-template-columns: calc(10px + 1fr))", False),
            ("(grid-template-columns: [auto] 1fr)", False),
            ("(grid-template-columns: repeat(auto-fill, [a 10px))", False),
            ("(grid-template-columns: fit-content(1fr))", False),
            ("(grid-template-columns: masonry)", False),
            ("(grid-template-rows: masonry)", False),
            ("(grid-column-start: span 0 main)", False),
            ("(grid-auto-columns: repeat(2, 10px))", False),
        ]:
            with self.subTest(cond=cond):
                self.assertIs(supports_matches(cond), expected)
        css = ("<style>.c{container-type:inline-size;display:grid;grid-template-columns:[a] calc(100% - 10px) [b];}"
               "@container style(grid-template-columns: [a] calc(100% - 10px) [b]){.k{color:#ff0000}}"
               "@container style(grid-template-columns: [a] 1fr [b]){.k{background-color:#0000ff}}</style>")
        row = next(r for r in render(css + '<div class="c"><span class="k">A</span></div>') if r["text"] == "A")
        self.assertEqual(row["color"], "#ff0000")
        self.assertNotEqual(row.get("background"), "#0000ff")

    def test_invalid_names_and_cascade(self):
        html = ("<style>.g{display:grid;grid-template-columns:[a] 30px [b] 50px;grid-template-columns:[auto] 1fr}"
                ".g>.x{grid-column:b;grid-column:span}</style>"
                "<div class='g'><div class='x'>A</div><div>B</div></div>")
        # 不正な 2 つ目の宣言は無視され、1 つ目の列が効く。不正な grid-column は無視されて自動配置。
        self.assertEqual(spots(html), [("A", 30, 0), ("B", 0, 20)])
        html = ("<style>.g{display:grid;grid-template-columns:[a] 30px [b] 50px}"
                "div.g .x{grid-column:a}.x{grid-column:b}</style>"
                "<div class='g'><div class='x'>A</div></div>")
        self.assertEqual(spots(html), [("A", 0, 0)])


if __name__ == "__main__":
    unittest.main()
