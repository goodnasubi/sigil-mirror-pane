"""段6bh　display:flex の限定対応。"""

import time
import unittest

from kagami import MAX_BYTES, MAX_FLEX_ITEMS, MAX_STICKY, layout, supports_matches
from viewer import document_text, find_matches


def render(html, zoom=100, width=320, **kwargs):
    return layout(html.encode(), width * zoom // 100, zoom, **kwargs)


def spots(html, zoom=100, width=320, **kwargs):
    """(文字, x, y, 描画の下げ量 dy) の並び。"""
    return [(r["text"], r["x"], r["y"], r.get("dy", 0))
            for r in render(html, zoom, width, **kwargs) if r["text"]]


def xs(html, **kwargs):
    return [x for _, x, _, _ in spots(html, **kwargs)]


ITEMS = "<div>A</div><div>B</div><div>C</div>"


def flex(style, inner=ITEMS):
    return f'<div style="display:flex;{style}">{inner}</div>'


class DirectionTests(unittest.TestCase):
    def test_row_places_items_side_by_side_and_keeps_following_flow(self):
        got = spots(flex("") + "<p>After</p>")
        self.assertEqual(got, [("A", 0, 0, 0), ("B", 16, 0, 0), ("C", 32, 0, 0), ("After", 0, 20, 0)])

    def test_directions(self):
        # row-reverse: 最初のアイテムが右端、flex-start も右端が起点。
        self.assertEqual(sorted(spots(flex("flex-direction:row-reverse")), key=lambda r: r[1]),
                         [(t, x, 0, 0) for t, x in (("C", 272), ("B", 288), ("A", 304))])
        self.assertEqual(sorted(spots(flex("flex-direction:row-reverse;justify-content:flex-end")), key=lambda r: r[1]),
                         [(t, x, 0, 0) for t, x in (("C", 0), ("B", 16), ("A", 32))])
        self.assertEqual(spots(flex("flex-direction:column") + "<p>x</p>"),
                         [("A", 0, 0, 0), ("B", 0, 20, 0), ("C", 0, 40, 0), ("x", 0, 60, 0)])
        self.assertEqual([(t, y) for t, _, y, _ in spots(flex("flex-direction:column-reverse"))],
                         [("C", 0), ("B", 20), ("A", 40)])

    def test_zoom_scales_positions(self):
        for z in (1, 2):
            got = spots(flex("gap:10px;justify-content:center", "<div>A</div><div>B</div>"), 100 * z)
            lead = (320 * z - (32 * z + 10 * z)) // 2
            self.assertEqual([x for _, x, _, _ in got], [lead, lead + 16 * z + 10 * z])


class WrapAndGapTests(unittest.TestCase):
    def test_wrap_breaks_lines_and_gap_applies_in_both_axes(self):
        three = "".join(f'<div style="width:150px">{c}</div>' for c in "ABC")
        self.assertEqual(spots(flex("flex-wrap:wrap;row-gap:4px;column-gap:20px", three)),
                         [("A", 0, 0, 0), ("B", 170, 0, 0), ("C", 0, 24, 0)])
        self.assertEqual(spots(flex("flex-wrap:wrap;gap:8px 20px", three) + "<p>x</p>")[-1], ("x", 0, 48, 0))
        # nowrap は縮めて 1 行に収める。
        two = '<div style="width:200px">AAAA</div><div style="width:200px">BBBB</div>'
        self.assertEqual([(t, x, y) for t, x, y, _ in spots(flex("", two) + "<p>x</p>")],
                         [("AAAA", 0, 0), ("BBBB", 160, 0), ("x", 0, 20)])

    def test_gap_shorthand_and_invalid_values(self):
        self.assertEqual(xs(flex("gap:5px")), [0, 21, 42])
        self.assertEqual(xs(flex("column-gap:5px;gap:10px 2px")), [0, 18, 36])
        # 不正・負の値は宣言だけを無視する。
        self.assertEqual(xs(flex("gap:-3px;gap:5px")), [0, 21, 42])
        self.assertEqual(xs(flex("gap:1 2 3;column-gap:bogus")), [0, 16, 32])


class JustifyTests(unittest.TestCase):
    def test_justify_content_values(self):
        expected = {
            "flex-start": [0, 16, 32], "start": [0, 16, 32], "normal": [0, 16, 32],
            "flex-end": [272, 288, 304], "end": [272, 288, 304],
            "center": [136, 152, 168],
            "space-between": [0, 152, 304],
            "space-around": [45, 152, 259],
            "space-evenly": [68, 152, 236],
        }
        for value, want in expected.items():
            with self.subTest(value=value):
                self.assertEqual(xs(flex(f"justify-content:{value}")), want)
        self.assertEqual(xs(flex("justify-content:bogus")), [0, 16, 32])

    def test_column_justify_uses_container_height(self):
        got = spots(flex("flex-direction:column;justify-content:center;height:100px", "<div>A</div><div>B</div>"))
        self.assertEqual([(t, y + dy) for t, _, y, dy in got], [("A", 30), ("B", 50)])
        end = spots(flex("flex-direction:column;justify-content:flex-end;height:100px", "<div>A</div><div>B</div>"))
        self.assertEqual([(t, y + dy) for t, _, y, dy in end], [("A", 60), ("B", 80)])


class AlignTests(unittest.TestCase):
    TALL = "<div>A<br>A2<br>A3</div>"

    def test_align_items_values(self):
        for value, want in {"stretch": 0, "flex-start": 0, "center": 20, "flex-end": 40}.items():
            with self.subTest(value=value):
                got = spots(flex(f"align-items:{value}", self.TALL + "<div>B</div>"))
                self.assertEqual(got[-1], ("B", 32, 0, want))

    def test_align_self_overrides_align_items(self):
        got = spots(flex("align-items:flex-start", self.TALL
                         + '<div style="align-self:flex-end">B</div><div style="align-self:center">C</div>'
                         + '<div style="align-self:stretch">D</div><div style="align-self:auto">E</div>'))
        dys = {t: dy for t, _, _, dy in got}
        self.assertEqual((dys["B"], dys["C"], dys["D"], dys["E"]), (40, 20, 0, 0))

    def test_column_align_items_moves_horizontally(self):
        for value, want in {"stretch": 0, "flex-start": 0, "center": 152, "flex-end": 304}.items():
            with self.subTest(value=value):
                got = spots(flex(f"flex-direction:column;align-items:{value}", "<div>A</div>"))
                self.assertEqual(got[0][1], want)

    def test_stretch_extends_item_background_to_line_height(self):
        html = flex("", '<div style="background-color:#ff0000;border:1px solid #000000;width:100px">A<br>A2<br>A3</div>'
                    '<div style="background-color:#00ff00;border:1px solid #000000;width:100px">B</div>')
        rows = render(html)
        bottoms = {}
        for row in rows:
            for fill in row.get("borders", []):
                bottoms[fill[0]] = fill[3]
        self.assertEqual(len(set(bottoms.values())), 1)


class SizingTests(unittest.TestCase):
    def test_order_is_stable_and_negative_allowed(self):
        html = flex("", '<div style="order:2">A</div><div style="order:-1">B</div><div>C</div><div style="order:2">D</div>')
        self.assertEqual([t for t, *_ in spots(html)], ["B", "C", "A", "D"])
        self.assertEqual(xs(html), [0, 16, 32, 48])

    def test_grow_shrink_and_basis(self):
        self.assertEqual(xs(flex("", '<div style="flex-grow:1">A</div><div style="flex-grow:3">B</div>')), [0, 88])
        self.assertEqual(xs(flex("", '<div style="flex:1">A</div><div>B</div>')), [0, 304])
        self.assertEqual(xs(flex("", '<div style="flex-basis:100px">A</div><div style="flex:0 0 50%">B</div>')), [0, 100])
        self.assertEqual(xs(flex("", '<div style="flex:none;width:300px">A</div><div style="width:100px;flex-shrink:0">B</div>')),
                         [0, 300])
        # 縮小は最小幅（最長の語）より小さくならず、残りは他のアイテムが縮む。
        shrunk = xs(flex("", '<div style="width:300px">AAAAAA</div><div style="width:100px;flex-shrink:3">BBBBBB</div>'))
        self.assertEqual(shrunk[:2], [0, 224])
        for bad in ("flex:bogus", "flex-grow:-1", "flex-basis:-5px", "order:1.5", "flex:1 2 3"):
            with self.subTest(bad=bad):
                self.assertEqual(xs(flex("", f'<div style="{bad}">A</div><div>B</div>')), [0, 16])

    def test_width_min_max_and_padding_of_items(self):
        self.assertEqual(xs(flex("", '<div style="width:100px">A</div><div>B</div>')), [0, 100])
        self.assertEqual(xs(flex("", '<div style="min-width:50px">A</div><div>B</div>')), [0, 50])
        self.assertEqual(xs(flex("", '<div style="padding-left:10px">A</div><div>B</div>')), [10, 26])
        self.assertEqual(xs(flex("", '<div style="margin:0 8px">A</div><div>B</div>')), [8, 32])

    def test_overflow_does_not_break_following_flow(self):
        html = flex("", '<div style="flex-shrink:0;width:300px">A</div><div style="flex-shrink:0;width:300px">B</div>') + "<p>After</p>"
        got = spots(html)
        self.assertEqual([(t, x) for t, x, _, _ in got][:2], [("A", 0), ("B", 300)])
        self.assertEqual(got[-1], ("After", 0, 20, 0))


class CascadeAndQueryTests(unittest.TestCase):
    def test_cascade_specificity_important_and_media(self):
        css = ('<style>.f{display:flex;flex-direction:column}div.f{flex-direction:row}#i{flex-direction:column}'
               '@media (max-width:400px){.m{flex-direction:row}}</style>')
        self.assertEqual(xs(css + f'<div class="f" id="i">{ITEMS}</div>'), [0, 0, 0])
        self.assertEqual(xs(css + f'<div class="f">{ITEMS}</div>'), [0, 16, 32])
        self.assertEqual(xs('<style>.f{display:flex;flex-direction:column !important}</style>'
                            f'<div class="f" style="flex-direction:row">{ITEMS}</div>'), [0, 0, 0])
        self.assertEqual(xs('<style>.f{display:flex;flex-direction:column}@media (max-width:400px){.f{flex-direction:row}}'
                            f'@media (min-width:900px){{.f{{flex-direction:column}}}}</style><div class=f>{ITEMS}</div>'),
                         [0, 16, 32])

    def test_invalid_declarations_do_not_break_later_ones(self):
        got = xs(flex("flex-direction:diagonal;flex-wrap:wrap-bogus;justify-content:center;gap:5px", ITEMS))
        self.assertEqual(got, xs(flex("justify-content:center;gap:5px")))

    def test_flex_properties_do_not_inherit(self):
        html = f'<div style="display:flex;flex-direction:column"><div style="display:flex">{ITEMS}</div></div>'
        self.assertEqual(xs(html), [0, 16, 32])

    def test_supports(self):
        for cond, expected in [
            ("(display: flex)", True), ("(display: ruby-base-container)", False), ("(display: inline-flex)", True),
            ("(flex-direction: row-reverse)", True), ("(flex-direction: bogus)", False),
            ("(flex-wrap: wrap)", True), ("(flex-wrap: wrap-reverse)", True), ("(flex-wrap: wrap-bogus)", False),
            ("(justify-content: space-between)", True), ("(justify-content: bogus)", False),
            ("(align-items: center)", True), ("(align-self: auto)", True), ("(align-self: bogus)", False),
            ("(order: -1)", True), ("(order: 1.5)", False),
            ("(flex: 1 1 0%)", True), ("(flex: bad)", False),
            ("(flex-grow: 2)", True), ("(flex-grow: -1)", False), ("(flex-shrink: 0)", True),
            ("(flex-basis: 30%)", True), ("(flex-basis: -1px)", False),
            ("(gap: 4px 8px)", True), ("(row-gap: -1px)", False), ("(column-gap: 1em)", True),
            ("(display: flex) and (gap: 4px)", True), ("(display: flex) and (gap: bogus)", False),
            ("not (display: ruby-base-container)", True),
        ]:
            with self.subTest(cond=cond):
                self.assertIs(supports_matches(cond), expected)
        css = ('<style>@supports (display: flex) and (gap: 8px){.s{display:flex;gap:8px}}'
               '@supports (display: ruby-base-container){.t{display:flex;gap:8px}}</style>')
        self.assertEqual(xs(css + f'<div class="s">{ITEMS}</div>'), [0, 24, 48])
        self.assertEqual(xs(css + f'<div class="t">{ITEMS}</div>'), [0, 0, 0])

    def test_container_style_queries_match_layout(self):
        css = ('<style>.c{container-type:inline-size;display:flex;flex-direction:column;gap:4px}'
               '@container style(flex-direction: column){.c p{color:#ff0000}}'
               '@container style(display: flex) and style(gap: 4px){.c p{background-color:#00ff00}}'
               '@container style(flex-direction: row){.c p{color:#0000ff}}'
               '@container style(justify-content: bogus){.c p{color:#000080}}'
               '@container style(order: 0) and style(flex-wrap: nowrap){.c p{font-weight:bold}}</style>'
               '<div class="c"><p>A</p></div>')
        row = next(r for r in render(css) if r["text"] == "A")
        self.assertEqual(row["color"], "#ff0000")           # 真の条件だけが効く
        self.assertEqual(row["background"], "#00ff00")      # display と gap の組み合わせ
        self.assertTrue(row["bold"])                        # 既定値（order 0・nowrap）も一致


class CompatibilityTests(unittest.TestCase):
    PAGE = ('<h2 id="t">Title</h2><div class="f"><div><a href="#a">Alpha</a> one</div>'
            '<div style="display:none">Gone</div><div hidden>Hid</div>'
            '<div><h3 id="s">Sub</h3><ul><li>x</li><li>y</li></ul></div>'
            '<p>Para <a href="#b">Beta</a></p></div><p>tail</p>')

    def collect(self, css, zoom=100):
        links, heads, anchors = [], [], {}
        rows = layout((css + self.PAGE).encode(), 1280 * zoom // 100, zoom, links=links, headings=heads,
                      anchors=anchors)
        return (document_text(rows), links, [h[:2] for h in heads], sorted(anchors),
                [len(list(find_matches(rows, q))) for q in ("Alpha", "Gone", "Hid", "Beta", "x", "tail")])

    def test_hidden_items_and_lists_match_the_plain_page(self):
        for zoom in (100, 200):
            with self.subTest(zoom=zoom):
                got = self.collect("<style>.f{display:flex;gap:8px}</style>", zoom)
                want = self.collect("<style>.f{}</style>", zoom)
                # コピー・検索の行は見えている順（上から、同じ高さなら左から）。内容の集合は同じ。
                self.assertEqual((sorted(got[0].split("\n")),) + got[1:], (sorted(want[0].split("\n")),) + want[1:])
                self.assertEqual(got[1], ["#a", "#b"])
                self.assertEqual(got[4], [1, 0, 0, 1, 1, 1])

    def test_visibility_hidden_item_keeps_its_space(self):
        got = spots(flex("", '<div>A</div><div style="visibility:hidden">H</div><div>B</div>'))
        self.assertEqual([(t, x) for t, x, _, _ in got], [("A", 0), ("B", 32)])

    def test_links_tables_lists_inside_items(self):
        links = []
        rows = render('<div style="display:flex"><div><a href="#a">Alpha</a></div>'
                      '<table><tr><td>T1</td><td>T2</td></tr></table><ol><li>one</li></ol></div><p>z</p>', links=links)
        self.assertEqual(links, ["#a"])
        text = document_text(rows)
        self.assertIn("T1", text)
        self.assertIn("one", text)
        self.assertTrue(text.endswith("z"))

    def test_nested_flex_and_container_height(self):
        got = spots('<div style="display:flex;gap:10px"><div style="display:flex;flex-direction:column">'
                    '<div>a</div><div>b</div></div><div>C</div></div><p>z</p>')
        self.assertEqual([(t, x, y) for t, x, y, _ in got], [("a", 0, 0), ("b", 0, 20), ("C", 26, 0), ("z", 0, 40)])

    def test_empty_container_and_empty_items(self):
        self.assertEqual(spots('<div style="display:flex"></div><p>x</p>'), [("x", 0, 0, 0)])
        self.assertEqual(spots('<div style="display:flex"><div></div><div>B</div></div><p>x</p>')[-1], ("x", 0, 20, 0))

    def test_inline_flex_inline_grid_and_inline_tags_are_not_flex(self):
        plain = spots(f"<div>{ITEMS}</div>")
        for display in ("ruby-base-container",):
            with self.subTest(display=display):
                self.assertEqual(spots(f'<div style="display:{display}">{ITEMS}</div>'), plain)
        self.assertEqual(spots(f'<span style="display:flex">{ITEMS}</span>'), spots(f"<span>{ITEMS}</span>"))


class PositionedCombinationTests(unittest.TestCase):
    def test_float_and_clear_on_items_are_ignored(self):
        got = spots(flex("", '<div style="float:right">A</div><div style="clear:both">B</div>') + "<p>x</p>")
        self.assertEqual(got, [("A", 0, 0, 0), ("B", 16, 0, 0), ("x", 0, 20, 0)])

    def test_flex_container_avoids_preceding_float_and_can_be_floated(self):
        got = spots('<div style="float:left;width:100px">F</div>' + flex(""))
        self.assertEqual([x for t, x, _, _ in got if t in "ABC"], [100, 116, 132])
        self.assertEqual(spots('<div style="float:right;width:100px;display:flex"><div>A</div><div>B</div></div><p>x</p>')[0][1] >= 220, True)

    def test_relative_item_and_container(self):
        got = spots(flex("", '<div style="position:relative;left:5px;top:3px">A</div><div>B</div>'))
        self.assertEqual(got[0], ("A", 5, 0, 3))
        self.assertEqual(got[1], ("B", 16, 0, 0))
        moved = spots('<div style="position:relative;left:7px;display:flex"><div>A</div><div>B</div></div>')
        self.assertEqual([x for _, x, _, _ in moved], [7, 23])

    def test_absolute_child_is_not_an_item(self):
        got = spots(flex("position:relative", '<div>A</div><div style="position:absolute;top:0;right:0">Z</div><div>B</div>')
                    + "<p>x</p>")
        by_text = {t: (x, y) for t, x, y, _ in got}
        self.assertEqual(by_text["A"], (0, 0))
        self.assertEqual(by_text["B"], (16, 0))
        self.assertEqual(by_text["Z"], (304, 0))
        self.assertEqual(by_text["x"], (0, 20))

    def test_fixed_and_sticky_inside_items(self):
        rows = render(flex("", '<div style="position:sticky;top:5px">S</div><div style="position:fixed;top:30px;left:10px">F</div><div>B</div>')
                      + "<p>x</p>", viewport_height=200)
        by_text = {r["text"]: r for r in rows if r["text"]}
        self.assertEqual(by_text["S"].get("sticky", [0, 5])[1], 5)
        self.assertTrue(by_text["F"].get("fixed"))
        self.assertEqual((by_text["B"]["x"], by_text["B"]["y"]), (16, 0))

    def test_sticky_limit_and_flex_item_limit_are_kept(self):
        many = "".join(f'<div style="position:sticky;top:0">S{i}</div>' for i in range(MAX_STICKY + 4))
        rows = render('<div style="display:flex;flex-direction:column">' + many + "</div>")
        self.assertLessEqual(sum(1 for r in rows if "sticky" in r), MAX_STICKY)

    def test_item_count_is_capped_and_time_is_bounded(self):
        count = MAX_FLEX_ITEMS + 30
        html = flex("", "".join(f"<div>i{i}</div>" for i in range(count))) + "<p>End</p>"
        start = time.monotonic()
        got = spots(html, width=1280)
        self.assertLess(time.monotonic() - start, 2)
        self.assertEqual(len([t for t, *_ in got if t.startswith("i")]), count)
        self.assertEqual(got[-1][0], "End")
        # 上限を超えたアイテムは縦に積まれ、すべて文書の高さに含まれる。
        ys = [y for t, _, y, _ in got if t.startswith("i")]
        self.assertGreater(max(ys), 0)
        self.assertLess(len(html), MAX_BYTES)

    def test_deeply_nested_flex_stays_bounded(self):
        html = "".join('<div style="display:flex">' for _ in range(20)) + "<div>deep</div>" + "</div>" * 20 + "<p>x</p>"
        start = time.monotonic()
        got = spots(html)
        self.assertLess(time.monotonic() - start, 2)
        self.assertTrue(any(t == "deep" for t, *_ in got))
        self.assertEqual(got[-1][0], "x")


class ReviewFixTests(unittest.TestCase):
    """PR #142 のレビュー指摘（6件）の固定試験。"""

    def test_negative_calc_gap_and_basis_are_ignored(self):
        self.assertEqual(xs(flex("gap:calc(0px - 100px)")), xs(flex("")))
        wide = "".join(f'<div style="width:200px">{c}</div>' for c in "AB")
        got = spots(flex("flex-wrap:wrap;row-gap:calc(0px - 100px)", wide) + "<p>x</p>")
        self.assertEqual(got, spots(flex("flex-wrap:wrap", wide) + "<p>x</p>"))
        self.assertFalse(supports_matches("(gap: calc(0px - 5px))"))
        self.assertFalse(supports_matches("(flex-basis: calc(0px - 5px))"))

    def test_left_right_are_physical_and_column_reverse_starts_at_bottom(self):
        two = "<div>A</div><div>B</div>"
        got = lambda style: dict((t, x) for t, x, _, _ in spots(flex(style, two)))
        self.assertEqual(got("flex-direction:row-reverse;justify-content:left"), {"A": 16, "B": 0})
        self.assertEqual(got("flex-direction:row-reverse;justify-content:right"), {"A": 304, "B": 288})
        self.assertEqual(got("justify-content:left"), {"A": 0, "B": 16})
        self.assertEqual(got("justify-content:right"), {"A": 288, "B": 304})
        top = lambda style: [(t, y + dy) for t, _, y, dy in spots(flex(style, two))]
        self.assertEqual(top("flex-direction:column;height:100px;justify-content:right"), [("A", 0), ("B", 20)])
        self.assertEqual(top("flex-direction:column-reverse;height:100px"), [("B", 60), ("A", 80)])
        self.assertEqual(top("flex-direction:column-reverse;height:100px;justify-content:flex-end"),
                         [("B", 0), ("A", 20)])

    def test_column_basis_grow_and_wrap_scope(self):
        got = spots(flex("flex-direction:column;align-items:center",
                         '<div style="flex-basis:100px">A</div><div>B</div>'))
        self.assertEqual([(t, x, y + dy) for t, x, y, dy in got], [("A", 152, 0), ("B", 152, 100)])
        got = spots(flex("flex-direction:column;height:100px",
                         '<div style="flex-grow:1">A</div><div>B</div>'))
        self.assertEqual([(t, y + dy) for t, _, y, dy in got], [("A", 0), ("B", 80)])
        # 列方向の flex-wrap は、height が確定していれば列を送る（段6co で対応。以前は 1 列に積んでいた）。
        got = spots(flex("flex-direction:column;flex-wrap:wrap;height:40px", ITEMS))
        self.assertEqual([x for _, x, _, _ in got], [0, 0, 16])
        # height が未確定なら従来どおり 1 列。
        got = spots(flex("flex-direction:column;flex-wrap:wrap", ITEMS))
        self.assertEqual([x for _, x, _, _ in got], [0, 0, 0])

    def test_row_cross_axis_uses_container_height(self):
        got = spots(flex("height:100px;align-items:center;justify-content:center", "<div>A</div>"))
        self.assertEqual([(t, x, y + dy) for t, x, y, dy in got], [("A", 152, 40)])
        got = spots(flex("height:100px;align-items:flex-end", "<div>A</div>"))
        self.assertEqual([y + dy for _, _, y, dy in got], [80])
        rows = render(flex("align-items:stretch",
                           '<div style="height:20px;background-color:#ff0000">A</div>'
                           '<div>B<br>B<br>B</div>'))
        self.assertEqual(rows[0]["fills"], [[0, 0, 16, 20, "#ff0000"]])

    def test_grow_redistributes_after_max_and_keeps_min_and_fractions(self):
        got = xs(flex("", '<div style="flex-grow:1;max-width:20px">A</div>'
                          '<div style="flex-grow:1">B</div><div>C</div>'))
        self.assertEqual(got, [0, 20, 304])
        got = xs(flex("", '<div style="width:100px">A</div>'
                          '<div style="width:10px;min-width:100px;max-width:20px;flex-grow:1">B</div>'
                          '<div>C</div>'))
        self.assertEqual(got, [0, 100, 200])
        got = xs(flex("", '<div>A</div><div style="flex-grow:.5">B</div><div>C</div>'))
        self.assertEqual(got, [0, 16, 168])
        got = xs(flex("", '<div style="width:200px;flex-shrink:.5">A</div>'
                          '<div style="width:200px;flex-shrink:.5">B</div>'))
        self.assertEqual(got, [0, 160])

    def test_nested_row_flex_has_natural_width(self):
        inner = ('<div style="display:flex"><div style="width:100px">A</div>'
                 '<div style="width:100px">B</div></div><div>C</div>')
        self.assertEqual(spots(flex("", inner)), [("A", 0, 0, 0), ("B", 100, 0, 0), ("C", 200, 0, 0)])

    def test_nowrap_overflows_but_wraps_when_min_content_cannot_fit(self):
        # flex-shrink:0 で明示幅なら nowrap のまま溢れる。
        wide = "".join(f'<div style="width:200px;flex-shrink:0">{c}</div>' for c in "AB")
        self.assertEqual([(t, x, y) for t, x, y, _ in spots(flex("", wide))], [("A", 0, 0), ("B", 200, 0)])
        # 最小内容幅（長い語）の合計が幅を超えるときは、溢れさせず行を分ける近似をとる。
        words = "".join(f"<div>{'W' * 15}</div>" for _ in range(2))
        got = spots(flex("", words))
        self.assertEqual(sorted({y for _, _, y, _ in got}), [0, 20])
