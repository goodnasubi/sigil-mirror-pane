"""段6bn　grid 残り補完4（subgrid・grid-template 短縮形・repeat(auto-fill / auto-fit) の中の行名と内在寸法）。"""

import time
import unittest

from kagami import (MAX_GRID_ITEMS, MAX_GRID_TRACKS, MAX_LINE_NAMES, Subgrid, TrackList, expand_grid_tracks,
                    concrete_tracks, grid_template, grid_tracks, layout, supports_matches)
from viewer import document_text, find_matches


def render(html, width=320, zoom=100):
    return layout(html.encode(), width, zoom)


def spots(html, width=320, zoom=100):
    return [(r["text"], r["x"], r["y"] + r.get("dy", 0)) for r in render(html, width, zoom) if r["text"]]


def grid(style, body, width=320, zoom=100):
    return spots(f'<div style="display:grid;{style}">{body}</div>', width, zoom)


def at(got, text):
    return next((x, y) for t, x, y in got if t == text)


PARENT = "grid-template-columns:50px 100px 30px;column-gap:10px"


def nested(item_style, body, parent=PARENT, width=320, zoom=100):
    return grid(parent, f'<div style="display:grid;{item_style}">{body}</div>', width, zoom)


class SubgridParseTests(unittest.TestCase):
    def test_parse_subgrid(self):
        for text in ("subgrid", "SUBGRID", "subgrid [a b] [c]", "subgrid [] [x]"):
            with self.subTest(text=text):
                self.assertIsInstance(grid_tracks(text), Subgrid)
                self.assertEqual(len(grid_tracks(text)), 0)
        self.assertEqual(grid_tracks("subgrid [a b] [c]").names, (("a", "b"), ("c",)))
        self.assertEqual(grid_tracks("subgrid [A] [a]").names, (("A",), ("a",)))
        # トラックの大きさ・repeat()・閉じない名前・予約語・名前 16 個超・線 33 本超は宣言ごと無効。
        for bad in ("subgrid 1fr", "subgrid [a] 1fr", "subgrid repeat(2, [a])", "subgrid [a", "subgrid [auto]",
                    "subgrid [" + " ".join(f"n{i}" for i in range(MAX_LINE_NAMES + 1)) + "]",
                    "subgrid " + " ".join(["[a]"] * (MAX_GRID_TRACKS + 2)), "1fr subgrid", "subgrid subgrid"):
            with self.subTest(bad=bad):
                self.assertIsNone(grid_tracks(bad))
        self.assertIsNotNone(grid_tracks("subgrid " + " ".join(["[a]"] * (MAX_GRID_TRACKS + 1))))

    def test_subgrid_equality_includes_names(self):
        self.assertEqual(grid_tracks("subgrid [a]"), grid_tracks("subgrid [a]"))
        self.assertNotEqual(grid_tracks("subgrid [a]"), grid_tracks("subgrid [b]"))
        self.assertNotEqual(grid_tracks("subgrid"), grid_tracks("none"))

    def test_supports_matches_implementation(self):
        for cond, expected in [
            ("(grid-template-columns: subgrid)", True), ("(grid-template-rows: subgrid [a] [b])", True),
            ("(grid-template-columns: subgrid 1fr)", False), ("(grid-template-rows: subgrid [a)", False),
            ("(grid-auto-columns: subgrid)", False), ("(grid-template: subgrid / 1fr)", False),
        ]:
            with self.subTest(cond=cond):
                self.assertIs(supports_matches(cond), expected)
        got = spots('<style>@supports (grid-template-columns: subgrid) {p{margin-left:0}} '
                    '@supports not (grid-template-columns: subgrid 1fr) {div{color:red}}</style><p>ok</p>')
        self.assertTrue(any(t == "ok" for t, _, _ in got))


class SubgridLayoutTests(unittest.TestCase):
    def test_columns_follow_parent_tracks_and_gap(self):
        got = nested("grid-column:1 / 3;grid-template-columns:subgrid", "<p>A</p><p>B</p>")
        self.assertEqual(at(got, "A"), (0, 0))
        self.assertEqual(at(got, "B"), (60, 0))      # 50px + 親の間隔 10px
        # 親の 3 列目まで跨ぐと 3 本とも使う。
        got = nested("grid-column:1 / 4;grid-template-columns:subgrid", "<p>A</p><p>B</p><p>C</p>")
        self.assertEqual([at(got, t) for t in "ABC"], [(0, 0), (60, 0), (170, 0)])
        # 親の 2 列目から始めると、その列の位置から。
        got = nested("grid-column:2 / 4;grid-template-columns:subgrid", "<p>A</p><p>B</p>")
        self.assertEqual([at(got, t) for t in "AB"], [(60, 0), (170, 0)])

    def test_siblings_of_other_items_stay_aligned(self):
        body = ('<div style="grid-column:1 / 3;display:grid;grid-template-columns:subgrid"><p>A</p><p>B</p></div>'
                '<div style="grid-column:3">C</div>')
        got = grid(PARENT, body)
        self.assertEqual([at(got, t) for t in "ABC"], [(0, 0), (60, 0), (170, 0)])

    def test_zoom_200(self):
        got = nested("grid-column:1 / 3;grid-template-columns:subgrid", "<p>A</p><p>B</p>", zoom=200)
        self.assertEqual(at(got, "B")[0], 120)

    def test_line_names_are_inherited_and_added(self):
        parent = "grid-template-columns:[a] 50px [b] 100px [c] 30px [d]"
        got = nested("grid-column:2 / 4;grid-template-columns:subgrid [x] [y]",
                     "<div style='grid-column:y'>B</div><div style='grid-column:x'>Z</div>", parent=parent)
        self.assertEqual(at(got, "B"), (150, 0))      # y は部分格子の 2 本目＝親の c の線
        self.assertEqual(at(got, "Z"), (50, 20))     # 列が戻るので次の行（通常の自動配置と同じ）
        # 親の名前（c）も部分格子の中で使える。
        got = nested("grid-column:2 / 4;grid-template-columns:subgrid", "<div style='grid-column:c'>B</div>", parent=parent)
        self.assertEqual(at(got, "B"), (150, 0))
        # 親の領域名の暗黙の線（<名>-start / <名>-end）も引き継ぐ。
        parent = "grid-template-columns:50px 100px;grid-template-areas:'l r'"
        got = nested("grid-column:1 / 3;grid-template-columns:subgrid", "<div style='grid-column:r-start'>B</div>",
                     parent=parent)
        self.assertEqual(at(got, "B"), (50, 0))

    def test_span_end_and_implicit_items(self):
        # 跨ぐ本数（2）を超えるアイテムは、暗黙のトラック（auto）へ置かれる。
        got = nested("grid-column:1 / 3;grid-template-columns:subgrid", "<p>A</p><p>B</p><p>C</p>")
        self.assertEqual(at(got, "C")[1], 20)

    def test_rows_subgrid_inherits_count_and_names(self):
        parent = "grid-template-rows:[r1] 30px [r2] 30px [r3];grid-template-columns:100px"
        got = nested("grid-row:1 / 3;grid-template-rows:subgrid",
                     "<div style='grid-row:r2'>B</div><div style='grid-row:1'>A</div>", parent=parent)
        # 行名を引き継ぐので r2 は 2 行目。高さは中身で決まる（親の行の高さとは共有しない）。
        self.assertLess(at(got, "A")[1], at(got, "B")[1])

    def test_without_grid_parent_it_acts_like_none(self):
        got = spots('<div style="display:grid;grid-template-columns:subgrid;grid-template-rows:subgrid">'
                    '<p>A</p><p>B</p></div>')
        self.assertEqual([at(got, t) for t in "AB"], [(0, 0), (0, 20)])
        got = spots('<div style="display:flex"><div style="display:grid;grid-template-columns:subgrid">A</div></div>')
        self.assertEqual(at(got, "A"), (0, 0))

    def test_nested_subgrid(self):
        got = grid(PARENT, '<div style="grid-column:2 / 4;display:grid;grid-template-columns:subgrid">'
                           '<div style="display:grid;grid-template-columns:subgrid;grid-column:1 / 3">'
                           '<i>A</i><i>B</i></div></div>')
        self.assertEqual([at(got, t) for t in "AB"], [(60, 0), (170, 0)])

    def test_padding_shifts_tracks_inside(self):
        got = nested("grid-column:2 / 4;padding:0 10px;grid-template-columns:subgrid", "<p>A</p><p>B</p>")
        self.assertEqual(at(got, "A")[0], 70)

    def test_item_limit_applies_to_each_container(self):
        body = "".join(f"<p>i{n}</p>" for n in range(MAX_GRID_ITEMS + 8))
        start = time.monotonic()
        got = nested("grid-column:1 / 3;grid-template-columns:subgrid", body)
        self.assertLess(time.monotonic() - start, 2)
        texts = [t for t, _, _ in got]
        self.assertIn("i0", texts)
        self.assertIn(f"i{MAX_GRID_ITEMS + 7}", texts)       # 上限を超えた分も消えない（縦に積まれる）

    def test_text_search_and_copy_include_subgrid_items(self):
        rows = render('<div style="display:grid;grid-template-columns:100px 100px">'
                      '<div style="grid-column:1 / 3;display:grid;grid-template-columns:subgrid">'
                      '<p>alpha</p><p>beta</p></div><div hidden>secret</div></div>')
        text = document_text(rows)
        self.assertIn("alpha", text)
        self.assertIn("beta", text)
        self.assertNotIn("secret", text)
        self.assertEqual(len(list(find_matches(rows, "beta"))), 1)


class TemplateShorthandTests(unittest.TestCase):
    def test_parse_rows_and_columns(self):
        got = grid_template("auto 1fr / repeat(2, 50px)")
        self.assertEqual(got["grid-template-rows"], (("auto",), ("fr", 1.0)))
        self.assertEqual(got["grid-template-columns"], (("len", 50.0), ("len", 50.0)))
        self.assertEqual(got["grid-template-areas"], ())
        none = {"grid-template-columns": (), "grid-template-rows": (), "grid-template-areas": ()}
        self.assertEqual(grid_template("none"), none)
        self.assertEqual(grid_template("none / none"), none)
        self.assertEqual(grid_template("none / 1fr")["grid-template-columns"], (("fr", 1.0),))
        named = grid_template("[a] 20px [b] / [x] 1fr [y]")
        self.assertEqual(named["grid-template-rows"].names, (("a",), ("b",)))
        self.assertEqual(named["grid-template-columns"].names, (("x",), ("y",)))

    def test_parse_area_form(self):
        got = grid_template("'a a' 30px 'b c' / 1fr 2fr")
        self.assertEqual(got["grid-template-areas"], (2, 2, (("a", 1, 1, 1, 2), ("b", 2, 1, 1, 1), ("c", 2, 1, 2, 1))))
        self.assertEqual(got["grid-template-rows"], (("len", 30.0), ("auto",)))
        self.assertEqual(got["grid-template-columns"], (("fr", 1.0), ("fr", 2.0)))
        # 列は省略でき、省略すると none。行名は文字列の前後に置ける。
        got = grid_template('[t] "a" 10px [m] "b" [e]')
        self.assertEqual(got["grid-template-columns"], ())
        self.assertEqual(got["grid-template-rows"].names, (("t",), ("m",), ("e",)))
        self.assertEqual(got["grid-template-rows"][1], ("auto",))

    def test_parse_rejects_invalid(self):
        for bad in ("", "auto", "1fr", "auto-flow / 1fr", "auto / auto-flow", "subgrid / 1fr", "auto / subgrid",
                    "auto / 1fr / 2fr", "/ 1fr", "auto /", "'a b' 'c' / 1fr", "'a' 10px 20px / 1fr", "10px 'a'",
                    "'a' [x] 10px", "'a b' 'a a' 'b b'", "'a' / bogus", "[a 'x' / 1fr", "'a' repeat(2, 10px) / 1fr",
                    "auto auto / 1fr 1fr 1fr / 3"):
            with self.subTest(bad=bad):
                self.assertEqual(grid_template(bad), {})
        too_many = " ".join(["'a'"] * (MAX_GRID_TRACKS + 1))
        self.assertEqual(grid_template(too_many), {})

    def test_layout_rows_and_columns(self):
        got = grid("grid-template:repeat(2,20px) / repeat(2,40px)", "<div>A</div><div>B</div><div>C</div>")
        self.assertEqual([at(got, t) for t in "ABC"], [(0, 0), (40, 0), (0, 20)])

    def test_layout_area_form(self):
        got = grid("grid-template:[a] 'x x' 30px [b] 'y z' / [p] 1fr [q] 2fr",
                   "<div style='grid-area:y'>Y</div><div style='grid-area:z'>Z</div>"
                   "<div style='grid-column:q;grid-row:a'>Q</div>", width=300)
        self.assertEqual(at(got, "Q"), (100, 0))
        self.assertEqual(at(got, "Y"), (0, 30))
        self.assertEqual(at(got, "Z"), (100, 30))
        got = grid("grid-template:'a b' 30px 'c d'", "<div style='grid-area:d'>D</div>")
        self.assertEqual(at(got, "D")[1], 30)

    def test_zoom_200(self):
        got = grid("grid-template:20px / 40px 40px", "<div>A</div><div>B</div>", zoom=200)
        self.assertEqual(at(got, "B"), (80, 0))

    def test_cascade_order_with_longhands(self):
        body = "<div>A</div><div>B</div><div>C</div>"
        # 後ろの宣言が勝つ。短縮形は 3 つの長い名前をまとめて置き換える。
        got = grid("grid-template-columns:100px 100px;grid-template:auto auto / 50px 50px", body)
        self.assertEqual(at(got, "B"), (50, 0))
        got = grid("grid-template:auto auto / 50px 50px;grid-template-columns:100px 100px", body)
        self.assertEqual(at(got, "B"), (100, 0))
        # 不正な値は宣言だけを無視し、先の有効な指定が残る。
        got = grid("grid-template:auto auto / 50px 50px;grid-template:bogus", body)
        self.assertEqual(at(got, "B"), (50, 0))
        # none は先の指定を取り消す。
        got = grid("grid-template:auto auto / 50px 50px;grid-template:none", body)
        self.assertEqual(at(got, "B"), (0, 20))

    def test_supports_matches_implementation(self):
        for cond, expected in [
            ("(grid-template: none)", True), ("(grid-template: auto / 1fr)", True),
            ("(grid-template: 'a' / 1fr)", True), ("(grid-template: [a] 'x' 10px [b])", True),
            ("(grid-template: auto-flow / 1fr)", False), ("(grid-template: 1fr)", False),
            ("(grid-template: subgrid / 1fr)", False),
        ]:
            with self.subTest(cond=cond):
                self.assertIs(supports_matches(cond), expected)

    def test_container_style_query_sees_shorthand(self):
        html = ('<style>.w{container-name:q;grid-template:auto / 1fr}'
                '@container style(grid-template-columns: 1fr) {i{margin-left:0}}</style>'
                '<div class="w"><i>x</i></div>')
        self.assertTrue(any(t == "x" for t, _, _ in spots(html)))


class AutoRepeatNamesTests(unittest.TestCase):
    def test_parse_names_inside_auto_repeat(self):
        tracks = grid_tracks("[l] repeat(auto-fill, [a] minmax(min-content, 100px) [b]) [e]")
        self.assertIsInstance(tracks, TrackList)
        self.assertEqual(tracks.names, (("l",), ("e",)))
        self.assertEqual(tracks.auto_names, (("a",), ("b",)))
        plain = grid_tracks("repeat(auto-fill, 100px)")
        self.assertIsNone(getattr(plain, "auto_names", None))
        self.assertNotEqual(grid_tracks("repeat(auto-fill, [a] 100px)"), grid_tracks("repeat(auto-fill, [b] 100px)"))
        # 名前だけ（トラックなし）・固定でないトラック・内在寸法だけのトラック・自動繰り返し 2 つ・名前の個数超過は無効。
        for bad in ("repeat(auto-fill, [a])", "repeat(auto-fill, [a] 1fr)", "repeat(auto-fill, [a] auto)",
                    "repeat(auto-fill, min-content)", "repeat(auto-fit, [a] max-content)",
                    "repeat(auto-fill, fit-content(10px))", "repeat(auto-fill, minmax(min-content, max-content))",
                    "repeat(auto-fill, [a] 10px) repeat(auto-fit, 10px)", "repeat(auto-fill, [a 10px)",
                    "1fr repeat(auto-fill, [a] 10px)",
                    "repeat(auto-fill, [" + " ".join(f"n{i}" for i in range(MAX_LINE_NAMES + 1)) + "] 10px)"):
            with self.subTest(bad=bad):
                self.assertIsNone(grid_tracks(bad))

    def test_intrinsic_minmax_inside_auto_repeat(self):
        for ok in ("repeat(auto-fill, minmax(min-content, 100px))", "repeat(auto-fit, minmax(10px, max-content))",
                   "repeat(auto-fill, minmax(auto, 100px))"):
            with self.subTest(ok=ok):
                self.assertIsNotNone(grid_tracks(ok))
                self.assertIs(supports_matches(f"(grid-template-columns: {ok})"), True)

    def test_expansion_merges_names_at_boundaries(self):
        tracks = grid_tracks("[l] repeat(auto-fill, [a] 100px [b]) [e]")
        expanded, fit, names = expand_grid_tracks(concrete_tracks(tracks, 320, 1), 320, 0, 1)
        self.assertEqual(len(expanded), 3)
        self.assertEqual(names, (("l", "a"), ("b", "a"), ("b", "a"), ("b", "e")))
        self.assertEqual(fit, set())
        # 行名のない自動繰り返し・行名のない固定トラックは名前なしのまま。
        self.assertIsNone(expand_grid_tracks(concrete_tracks(grid_tracks("repeat(auto-fill, 100px)"), 320, 1),
                                             320, 0, 1)[2])

    def test_named_lines_place_items(self):
        got = grid("grid-template-columns:repeat(auto-fill,[c] 100px)",
                   "<div style='grid-column:c 2'>B</div><div>A</div>")
        self.assertEqual(at(got, "B"), (100, 0))
        self.assertEqual(at(got, "A"), (200, 0))
        # 前後の固定トラックの名前も位置が変わらない。
        got = grid("grid-template-columns:[s] 20px repeat(auto-fill,[c] 100px [d]) [t] 20px",
                   "<div style='grid-column:t'>T</div><div style='grid-column:d 1'>D</div>", width=250)
        self.assertEqual(at(got, "T")[0], 220)
        self.assertEqual(at(got, "D")[0], 120)

    def test_intrinsic_minmax_sizes_tracks(self):
        got = grid("grid-template-columns:repeat(auto-fill,minmax(min-content,100px))",
                   "<div>aaaa</div><div>b</div><div>c</div><div>d</div>")
        self.assertEqual([at(got, t) for t in ("aaaa", "b", "c", "d")], [(0, 0), (100, 0), (200, 0), (0, 20)])
        # 上限の固定側（100px）で列の数が決まる（3 列）。
        got = grid("grid-template-columns:repeat(auto-fit,minmax(10px,max-content))",
                   "<div>a</div><div>b</div>", width=100)
        self.assertEqual(len(got), 2)

    def test_auto_fit_collapses_empty_named_tracks(self):
        got = grid("grid-template-columns:repeat(auto-fit,[c] 100px [e])", "<div style='grid-column:e 2'>X</div>")
        self.assertEqual(at(got, "X"), (0, 0))   # 空の列は畳まれる（段6bj の auto-fit と同じ）

    def test_track_limit_stays(self):
        tracks = grid_tracks("repeat(auto-fill, [a] 1px)")
        expanded, _, names = expand_grid_tracks(concrete_tracks(tracks, 10000, 1), 10000, 0, 1)
        self.assertEqual(len(expanded), MAX_GRID_TRACKS)
        self.assertEqual(len(names), MAX_GRID_TRACKS + 1)


class ExistingBehaviourTests(unittest.TestCase):
    def test_previous_grid_features_unchanged(self):
        got = grid("grid-template-columns:[a] 50px [b] 100px [c]", "<div style='grid-column:b / c'>X</div>")
        self.assertEqual(at(got, "X"), (50, 0))
        got = grid("grid-template-columns:repeat(auto-fill,50px)", "<div>A</div><div>B</div>")
        self.assertEqual(at(got, "B"), (50, 0))
        got = grid("grid-template-areas:'a b';grid-template-columns:20px 30px", "<div style='grid-area:b'>B</div>")
        self.assertEqual(at(got, "B"), (20, 0))

    def test_unsupported_values_are_still_ignored(self):
        got = grid("grid-template-columns:masonry", "<div>A</div><div>B</div>")
        self.assertEqual(at(got, "B"), (0, 20))
        self.assertIs(supports_matches("(grid-template-columns: masonry)"), False)


if __name__ == "__main__":
    unittest.main()
