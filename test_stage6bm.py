"""段6bm　flex残り補完（inline-flex・align-content・wrap-reverse・margin:auto の余り吸収）。"""

import unittest

from kagami import MAX_FLEX_ITEMS, MAX_GRID_ITEMS, MAX_GRID_TRACKS, MAX_STICKY, layout, supports_matches
from viewer import document_text, find_matches


def render(html, width=320, zoom=100, **kwargs):
    return layout(html.encode(), width * zoom // 100, zoom, **kwargs)


def spots(html, width=320, zoom=100):
    return [(r["text"], r["x"], r["y"] + r.get("dy", 0)) for r in render(html, width, zoom) if r["text"]]


ABC = "<div>A</div><div>B</div><div>C</div>"
WIDE = "".join(f'<div style="width:150px">{c}</div>' for c in "ABC")


def flex(style, inner=ABC, width=320, zoom=100):
    return spots(f'<div style="display:flex;{style}">{inner}</div>', width, zoom)


class InlineFlexTests(unittest.TestCase):
    def test_inline_flex_flows_with_text_and_sets_the_line_height(self):
        html = ('<div>P<span style="display:inline-flex;gap:4px"><div>A</div><div>B</div></span>Q</div>'
                '<p>N</p>')
        self.assertEqual(spots(html), [("P", 0, 0), ("A", 16, 0), ("B", 36, 0), ("Q", 52, 0), ("N", 0, 20)])
        # 縦に長いとき（列方向）は行がその高さまで広がり、後続は下へ。
        col = ('<div>P<span style="display:inline-flex;flex-direction:column"><div>A</div><div>B</div></span>Q</div>'
               '<p>N</p>')
        got = {t: (x, y) for t, x, y in spots(col)}
        self.assertEqual(got["N"][1], 40)

    def test_inline_flex_shrinks_to_content_unlike_block_flex(self):
        two = '<div style="display:inline-flex;width:100px"><div>A</div><div>B</div></div>' * 2
        self.assertEqual(spots(two), [("A", 0, 0), ("B", 16, 0), ("A", 100, 0), ("B", 116, 0)])
        # 幅が足りなければ 2 つ目は次の行へ折り返す。
        self.assertEqual(spots(two, width=150), [("A", 0, 0), ("B", 16, 0), ("A", 0, 20), ("B", 16, 20)])
        block = '<div style="display:flex;width:100px"><div>A</div><div>B</div></div>' * 2
        self.assertEqual(spots(block), [("A", 0, 0), ("B", 16, 0), ("A", 0, 20), ("B", 16, 20)])

    def test_two_word_syntax_wrap_and_height(self):
        self.assertEqual(spots('<div style="display:inline flex"><div>A</div><div>B</div></div>'),
                         [("A", 0, 0), ("B", 16, 0)])
        self.assertEqual(spots('<div style="display:inline-flex;flex-wrap:wrap;width:20px"><div>A</div><div>B</div></div><p>N</p>'),
                         [("A", 0, 0), ("B", 0, 20), ("N", 0, 40)])
        self.assertEqual(spots('<div style="display:inline-flex;height:60px;align-items:center">'
                               '<div>A</div><div>B</div></div><p>N</p>'),
                         [("A", 0, 20), ("B", 16, 20), ("N", 0, 60)])

    def test_inline_flex_as_flex_item_and_in_link(self):
        got = spots('<div style="display:flex"><div style="display:inline-flex"><div>A</div><div>B</div></div><div>C</div></div>')
        self.assertEqual(got, [("A", 0, 0), ("B", 16, 0), ("C", 32, 0)])
        links = []
        rows = render('<a href="https://example.test/x"><span style="display:inline-flex"><div>A</div><div>B</div></span></a>',
                      links=links)
        self.assertEqual(links, ["https://example.test/x"])
        self.assertEqual([r["text"] for r in rows if r["text"]], ["A", "B"])

    def test_zoom_scales_inline_flex(self):
        html = '<div>P<span style="display:inline-flex;gap:4px"><div>A</div><div>B</div></span>Q</div><p>N</p>'
        self.assertEqual(spots(html, zoom=200), [("P", 0, 0), ("A", 32, 0), ("B", 72, 0), ("Q", 104, 0), ("N", 0, 40)])


class AlignContentTests(unittest.TestCase):
    def test_values_distribute_free_cross_space_between_lines(self):
        # 2 行（AB / C）、各 20px、height:100px → 余り 60px。
        expected = {
            "normal": [("A", 0, 0), ("B", 150, 0), ("C", 0, 50)],
            "stretch": [("A", 0, 0), ("B", 150, 0), ("C", 0, 50)],
            "flex-start": [("A", 0, 0), ("B", 150, 0), ("C", 0, 20)],
            "start": [("A", 0, 0), ("B", 150, 0), ("C", 0, 20)],
            "flex-end": [("A", 0, 60), ("B", 150, 60), ("C", 0, 80)],
            "end": [("A", 0, 60), ("B", 150, 60), ("C", 0, 80)],
            "center": [("A", 0, 30), ("B", 150, 30), ("C", 0, 50)],
            "space-between": [("A", 0, 0), ("B", 150, 0), ("C", 0, 80)],
            "space-around": [("A", 0, 15), ("B", 150, 15), ("C", 0, 65)],
            "space-evenly": [("A", 0, 20), ("B", 150, 20), ("C", 0, 60)],
        }
        for value, want in expected.items():
            with self.subTest(value=value):
                self.assertEqual(flex(f"flex-wrap:wrap;height:100px;align-content:{value}", WIDE), want)

    def test_only_applies_to_wrapping_containers_with_a_definite_height(self):
        one = "<div>A</div>"
        self.assertEqual(flex("height:100px;align-content:center", one), [("A", 0, 0)])        # nowrap は無視
        self.assertEqual(flex("flex-wrap:wrap;height:100px;align-content:center", one), [("A", 0, 40)])
        self.assertEqual(flex("flex-wrap:wrap;align-content:end", WIDE),                      # height 未確定
                         [("A", 0, 0), ("B", 150, 0), ("C", 0, 20)])
        # 余りがない（内容が height 以上）なら動かさず、後続も内容の下に続く。
        self.assertEqual(spots(f'<div style="display:flex;flex-wrap:wrap;height:30px;align-content:center">{WIDE}</div><p>x</p>')[-1],
                         ("x", 0, 40))

    def test_container_height_is_kept_for_following_content(self):
        got = spots(f'<div style="display:flex;flex-wrap:wrap;height:100px;align-content:end">{WIDE}</div><p>x</p>')
        self.assertEqual(got[-1], ("x", 0, 100))
        # 200% 拡大で行の配分も 2 倍に追従する。
        got = flex("flex-wrap:wrap;height:100px;align-content:center", WIDE, zoom=200)
        self.assertEqual(got, [("A", 0, 60), ("B", 300, 60), ("C", 0, 100)])

    def test_invalid_values_are_ignored(self):
        base = flex("flex-wrap:wrap;height:100px", WIDE)
        for bad in ("bogus", "left", "right", "1px"):
            with self.subTest(bad=bad):
                self.assertEqual(flex(f"flex-wrap:wrap;height:100px;align-content:{bad}", WIDE), base)
        # 不正な値は宣言だけを無視し、先の有効な指定が残る。
        self.assertEqual(flex("flex-wrap:wrap;height:100px;align-content:end;align-content:bogus", WIDE),
                         flex("flex-wrap:wrap;height:100px;align-content:end", WIDE))

    def test_stretch_lines_stretch_item_backgrounds(self):
        box = 'width:148px;border:1px solid #000000'
        rows = render('<div style="display:flex;flex-wrap:wrap;height:100px">'
                      f'<div style="{box}">A</div><div style="{box}">B</div><div style="{box}">C</div></div>')
        bottoms = sorted({b[3] for r in rows for b in r.get("borders", [])})
        self.assertEqual(bottoms, [50, 100])


class WrapReverseTests(unittest.TestCase):
    def test_lines_stack_from_the_cross_end(self):
        self.assertEqual(flex("flex-wrap:wrap", WIDE), [("A", 0, 0), ("B", 150, 0), ("C", 0, 20)])
        self.assertEqual(flex("flex-wrap:wrap-reverse", WIDE), [("C", 0, 0), ("A", 0, 20), ("B", 150, 20)])

    def test_align_items_and_align_content_start_end_swap(self):
        two = '<div style="width:150px">A</div><div style="width:150px">B</div>'
        self.assertEqual(flex("flex-wrap:wrap-reverse;height:60px;align-items:flex-start", two),
                         [("A", 0, 40), ("B", 150, 40)])
        self.assertEqual(flex("flex-wrap:wrap-reverse;height:60px;align-items:flex-end", two),
                         [("A", 0, 0), ("B", 150, 0)])
        self.assertEqual(flex("flex-wrap:wrap-reverse;height:100px;align-content:flex-start", WIDE),
                         [("C", 0, 60), ("A", 0, 80), ("B", 150, 80)])
        self.assertEqual(flex("flex-wrap:wrap-reverse;height:100px;align-content:flex-end", WIDE),
                         [("C", 0, 0), ("A", 0, 20), ("B", 150, 20)])

    def test_with_row_reverse_and_column(self):
        got = flex("flex-direction:row-reverse;flex-wrap:wrap-reverse", WIDE)
        self.assertEqual(got, [("C", 170, 0), ("A", 170, 20), ("B", 20, 20)])
        # 列方向は折り返さないが、交差軸（横）の始端が右になる。
        self.assertEqual(flex("flex-direction:column;flex-wrap:wrap-reverse;align-items:flex-start", "<div>A</div><div>B</div>"),
                         [("A", 304, 0), ("B", 304, 20)])

    def test_invalid_wrap_value_is_ignored(self):
        self.assertEqual(flex("flex-wrap:wrap-bogus;gap:5px"), flex("gap:5px"))


class MarginAutoTests(unittest.TestCase):
    def test_main_axis_auto_absorbs_free_space(self):
        self.assertEqual(flex("", '<div>A</div><div style="margin-left:auto">B</div>'), [("A", 0, 0), ("B", 304, 0)])
        self.assertEqual(flex("", '<div>A</div><div style="margin:0 auto">B</div><div>C</div>'),
                         [("A", 0, 0), ("B", 152, 0), ("C", 304, 0)])
        self.assertEqual(flex("", '<div style="margin-right:auto">A</div><div style="margin-left:auto">B</div><div>C</div>'),
                         [("A", 0, 0), ("B", 288, 0), ("C", 304, 0)])

    def test_auto_wins_over_justify_content_and_follows_flex_grow(self):
        self.assertEqual(flex("justify-content:center", '<div>A</div><div style="margin-left:auto">B</div>'),
                         [("A", 0, 0), ("B", 304, 0)])
        # flex-grow が余りを使い切るので、auto の吸収は起きない（A が伸びて B は右端）。
        self.assertEqual(flex("", '<div style="flex-grow:1">A</div><div style="margin-left:auto">B</div>'),
                         [("A", 0, 0), ("B", 304, 0)])
        # 余りがない（縮めて収める）ときは動かない。
        self.assertEqual(flex("", '<div style="width:200px">A</div><div style="width:200px;margin-left:auto">B</div>'),
                         [("A", 0, 0), ("B", 160, 0)])

    def test_row_reverse_swaps_physical_sides(self):
        # row-reverse の主軸始端は右。A の右の auto は、A の右（始端側）の余りを吸収して A と B を左へ寄せる。
        self.assertEqual(flex("flex-direction:row-reverse", '<div style="margin-right:auto">A</div><div>B</div>'),
                         [("A", 16, 0), ("B", 0, 0)])
        self.assertEqual(flex("flex-direction:row-reverse", '<div>A</div><div style="margin-left:auto">B</div>'),
                         [("A", 304, 0), ("B", 288, 0)])

    def test_cross_axis_auto_overrides_align_items_and_stretch(self):
        inner = '<div>A</div><div style="margin-top:auto">B</div><div style="margin:auto 0">C</div>'
        self.assertEqual(flex("height:60px;align-items:flex-start", inner), [("A", 0, 0), ("B", 16, 40), ("C", 32, 20)])
        self.assertEqual(flex("height:60px", inner), [("A", 0, 0), ("B", 16, 40), ("C", 32, 20)])

    def test_column_direction(self):
        self.assertEqual(flex("flex-direction:column;height:100px", '<div>A</div><div style="margin-top:auto">B</div>'),
                         [("A", 0, 0), ("B", 0, 80)])
        self.assertEqual(flex("flex-direction:column", '<div>A</div><div style="margin-left:auto">B</div>'),
                         [("A", 0, 0), ("B", 304, 20)])
        self.assertEqual(flex("flex-direction:column", '<div style="margin:0 auto">A</div><div>B</div>'),
                         [("A", 152, 0), ("B", 0, 20)])

    def test_zoom_follows(self):
        self.assertEqual(flex("", '<div>A</div><div style="margin-left:auto">B</div>', zoom=200),
                         [("A", 0, 0), ("B", 608, 0)])

    def test_cascade_shorthand_and_var(self):
        css = '<style>.b{margin-left:auto}.b{margin-left:5px}</style>'
        self.assertEqual(spots(css + '<div style="display:flex"><div>A</div><div class="b">B</div></div>'),
                         [("A", 0, 0), ("B", 21, 0)])
        css = '<style>.b{margin-left:auto}.b{margin:0}</style>'
        self.assertEqual(spots(css + '<div style="display:flex"><div>A</div><div class="b">B</div></div>'),
                         [("A", 0, 0), ("B", 16, 0)])
        css = '<style>.b{--m:auto;margin-left:var(--m)}</style>'
        self.assertEqual(spots(css + '<div style="display:flex"><div>A</div><div class="b">B</div></div>'),
                         [("A", 0, 0), ("B", 304, 0)])

    def test_invalid_auto_declarations_are_ignored(self):
        plain = flex("", ABC)
        self.assertEqual(flex("", '<div>A</div><div style="margin-left:auto bogus">B</div><div>C</div>'), plain)
        self.assertEqual(flex("", '<div>A</div><div style="margin:auto auto auto auto auto">B</div><div>C</div>'), plain)

    def test_outside_flex_items_auto_margin_stays_zero(self):
        # flex アイテム以外では今までどおり余りを吸収しない（ブロックの左右中央寄せは未対応）。
        self.assertEqual(spots('<div style="margin:0 auto;width:100px">A</div><p>x</p>'), [("A", 0, 0), ("x", 0, 20)])
        self.assertEqual(spots('<div style="display:grid"><div style="margin-left:auto">A</div></div>'), [("A", 0, 0)])


class CompatibilityTests(unittest.TestCase):
    def test_existing_flex_unchanged(self):
        self.assertEqual(flex(""), [("A", 0, 0), ("B", 16, 0), ("C", 32, 0)])
        self.assertEqual(flex("justify-content:space-between", ABC), [("A", 0, 0), ("B", 152, 0), ("C", 304, 0)])
        self.assertEqual(flex("flex-wrap:wrap;row-gap:4px;column-gap:20px", WIDE),
                         [("A", 0, 0), ("B", 170, 0), ("C", 0, 24)])
        self.assertEqual(flex("flex-direction:column") , [("A", 0, 0), ("B", 0, 20), ("C", 0, 40)])
        self.assertEqual(flex("height:60px;align-items:center", ABC), [("A", 0, 20), ("B", 16, 20), ("C", 32, 20)])

    def test_follows_float_grid_and_position(self):
        self.assertEqual(spots('<div style="display:inline-flex"><div>A</div></div><div style="display:grid"><div>G</div></div>'),
                         [("A", 0, 0), ("G", 0, 20)])
        got = spots('<div style="position:relative;top:5px;display:inline-flex"><div>A</div><div>B</div></div>')
        self.assertEqual([t for t, _, _ in got], ["A", "B"])

    def test_hidden_links_and_copy_order(self):
        html = ('<h2>H</h2><div style="display:inline-flex;flex-wrap:wrap-reverse;align-content:center;height:80px;width:20px">'
                '<div><a href="https://example.test/k">L</a></div><div style="display:none">X</div>'
                '<div hidden>Y</div><div style="visibility:hidden">Z</div><div>B</div></div>')
        for zoom in (100, 200):
            with self.subTest(zoom=zoom):
                links, heads = [], []
                rows = render(html, zoom=zoom, links=links, headings=heads)
                text = document_text(rows)
                for word in ("H", "L", "B"):
                    self.assertIn(word, text)
                self.assertNotIn("X", text)
                self.assertNotIn("Y", text)
                self.assertEqual(links, ["https://example.test/k"])
                self.assertEqual(len(list(find_matches(rows, "L"))), 1)

    def test_limits_unchanged(self):
        self.assertEqual(MAX_FLEX_ITEMS, 64)
        self.assertEqual(MAX_GRID_ITEMS, 64)
        self.assertEqual(MAX_GRID_TRACKS, 32)
        self.assertEqual(MAX_STICKY, 64)
        got = flex("flex-wrap:wrap-reverse;height:600px;align-content:space-between", "<div>A</div>" * 80, width=320)
        self.assertEqual(len(got), 80)


class SupportsAndContainerTests(unittest.TestCase):
    def test_supports(self):
        for cond, expected in [
            ("(display: inline-flex)", True), ("(display: inline flex)", True),
            ("(display: inline-block)", False),
            ("(align-content: center)", True), ("(align-content: space-evenly)", True),
            ("(align-content: bogus)", False), ("(align-content: left)", False),
            ("(flex-wrap: wrap-reverse)", True), ("(flex-wrap: wrap-bogus)", False),
            ("(margin: auto)", True), ("(margin-left: auto)", True), ("(margin: 1px auto 2px)", True),
            ("(margin: auto bogus)", False), ("(margin: auto auto auto auto auto)", False),
            ("not (display: inline-flex)", False), ("not (display: inline-block)", True),
        ]:
            with self.subTest(cond=cond):
                self.assertIs(supports_matches(cond), expected)
        css = ('<style>@supports (display: inline-flex) and (flex-wrap: wrap-reverse){.s{display:flex;flex-wrap:wrap-reverse}}'
               '@supports (display: inline-block){.t{display:flex;gap:8px}}</style>')
        self.assertEqual(spots(css + f'<div class="s">{WIDE}</div>'), [("C", 0, 0), ("A", 0, 20), ("B", 150, 20)])
        self.assertEqual(spots(css + f'<div class="t">{ABC}</div>'), [("A", 0, 0), ("B", 0, 20), ("C", 0, 40)])

    def test_container_style_queries(self):
        css = ('<style>.c{container-type:inline-size;display:flex;flex-wrap:wrap-reverse;align-content:center}'
               '@container style(flex-wrap: wrap-reverse){.k{font-weight:bold}}'
               '@container style(align-content: center){.k{color:#ff0000}}'
               '@container style(align-content: end){.k{background-color:#0000ff}}'
               '@container style(flex-wrap: wrap){.k{color:#00ff00}}</style>')
        row = next(r for r in render(css + '<div class="c"><p class="k">K</p></div>') if r["text"] == "K")
        self.assertEqual((row["color"], row.get("background"), row["bold"]), ("#ff0000", None, True))

    def test_flex_properties_do_not_inherit(self):
        html = ('<div style="display:flex;flex-wrap:wrap-reverse;align-content:end;height:100px">'
                '<div style="display:flex;flex-wrap:wrap;height:60px">'
                '<div style="width:150px">A</div><div style="width:150px">B</div><div style="width:150px">C</div></div></div>')
        got = spots(html)
        # 内側は継承した wrap-reverse・end ではなく、自分の wrap・既定（stretch。2 行が 30px ずつ）で並ぶ。
        self.assertEqual(got, [("A", 0, 0), ("B", 150, 0), ("C", 0, 30)])


if __name__ == "__main__":
    unittest.main()
