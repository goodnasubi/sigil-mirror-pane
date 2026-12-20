"""段6bi　display:grid の限定対応。"""

import time
import unittest

from kagami import MAX_BYTES, MAX_GRID_ITEMS, MAX_GRID_TRACKS, MAX_STICKY, layout, supports_matches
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


class TrackTests(unittest.TestCase):
    def test_fr_px_percent_em_and_auto(self):
        xs = lambda style: first_row_xs(grid(style))
        self.assertEqual(xs("grid-template-columns:1fr 1fr"), [0, 160])
        self.assertEqual(xs("grid-template-columns:1fr 2fr"), [0, 107])
        self.assertEqual(xs("grid-template-columns:100px 1fr"), [0, 100])
        self.assertEqual(xs("grid-template-columns:25% 75%"), [0, 80])
        self.assertEqual(xs("grid-template-columns:2em 1fr"), [0, 32])
        self.assertEqual(xs("grid-template-columns:auto auto auto"), [0, 107, 213])
        # auto と fr の混在: fr が残りを取り、auto は中身の幅。
        self.assertEqual(xs("grid-template-columns:auto 1fr"), [0, 16])

    def test_repeat_and_none(self):
        xs = lambda style: first_row_xs(grid(style))
        self.assertEqual(xs("grid-template-columns:repeat(2,50px 1fr)"), [0, 50, 160, 210])
        self.assertEqual(xs("grid-template-columns:repeat(3, 1fr)"), [0, 107, 213])
        self.assertEqual([y for _, _, y, _ in spots(grid("grid-template-columns:none"))], [0, 20, 40, 60])
        self.assertEqual([y for _, _, y, _ in spots(grid(""))], [0, 20, 40, 60])

    def test_gap_in_both_axes_and_shorthand(self):
        self.assertEqual(at(grid("grid-template-columns:1fr 1fr 1fr;column-gap:10px")),
                         [("A", 0, 0), ("B", 110, 0), ("C", 220, 0), ("D", 0, 20)])
        self.assertEqual(at(grid("grid-template-columns:100px 1fr;gap:10px 20px") + "<p>x</p>")[-3:],
                         [("C", 0, 30), ("D", 120, 30), ("x", 0, 50)])
        self.assertEqual(at(grid("grid-template-columns:1fr 1fr;row-gap:8px"))[2], ("C", 0, 28))

    def test_rows_fixed_fr_and_container_height(self):
        got = at(grid("grid-template-columns:1fr;grid-template-rows:30px 1fr;height:100px"))
        self.assertEqual(got, [("A", 0, 0), ("B", 0, 30), ("C", 0, 60), ("D", 0, 80)])
        got = at(grid("grid-template-columns:1fr 1fr;grid-template-rows:40px 40px") + "<p>x</p>")
        self.assertEqual(got, [("A", 0, 0), ("B", 160, 0), ("C", 0, 40), ("D", 160, 40), ("x", 0, 80)])
        # height のないコンテナでは % と fr の行は中身の高さ（auto）になる。
        got = at(grid("grid-template-columns:1fr;grid-template-rows:50% 1fr") + "<p>x</p>")
        self.assertEqual(got[-1], ("x", 0, 80))

    def test_invalid_values_are_ignored_and_later_rules_kept(self):
        plain = at(grid(""))
        for bad in ("grid-template-columns:1fr bogus", "grid-template-columns:-1px 1fr",
                    "grid-template-columns:repeat(0,1fr)", "grid-template-columns:repeat(2)",
                    "grid-template-columns:calc(10px + 1fr)", "grid-template-columns:minmax(1fr,10px)",
                    "grid-template-columns:repeat(auto-fill,1fr)", "grid-template-columns:",
                    "grid-template-columns:10", "grid-template-rows:1fr junk"):
            with self.subTest(bad=bad):
                self.assertEqual(at(grid(bad)), plain)
        self.assertEqual(at(grid("grid-template-columns:1fr bogus;gap:5px", "<div>A</div><div>B</div>")),
                         [("A", 0, 0), ("B", 0, 25)])
        self.assertEqual(first_row_xs(grid("grid-template-columns:1fr bogus;grid-template-columns:1fr 1fr")), [0, 160])

    def test_track_count_limit(self):
        many = "grid-template-columns:repeat(%d,1px)" % (MAX_GRID_TRACKS + 1)
        self.assertEqual(at(grid(many)), at(grid("")))
        ok = "grid-template-columns:repeat(%d,1px)" % MAX_GRID_TRACKS
        self.assertEqual(first_row_xs(grid(ok, "".join(f"<div>{c}</div>" for c in "ABC"))), [0, 1, 2])


class PlacementTests(unittest.TestCase):
    def test_auto_placement_fills_rows(self):
        got = at(grid("grid-template-columns:repeat(3,1fr)", "".join(f"<div>{c}</div>" for c in "ABCDEFG")))
        self.assertEqual([(t, y) for t, _, y in got], list(zip("ABCDEFG", (0, 0, 0, 20, 20, 20, 40))))

    def test_explicit_lines_spans_and_order(self):
        three = "grid-template-columns:1fr 1fr 1fr"
        got = at(grid(three, "<div style='grid-column:3'>A</div><div>B</div>"
                             "<div style='grid-column:2/4;grid-row:2'>C</div><div style='grid-row:1;grid-column:1'>D</div>"))
        self.assertEqual(got, [("D", 0, 0), ("A", 213, 0), ("B", 0, 20), ("C", 107, 20)])
        got = at(grid(three, "<div style='grid-column:span 2'>A</div><div>B</div><div>C</div>"))
        self.assertEqual(got, [("A", 0, 0), ("B", 213, 0), ("C", 0, 20)])
        got = at(grid("grid-template-columns:1fr 1fr", "<div style='order:2'>A</div><div>B</div>"))
        self.assertEqual(got, [("B", 0, 0), ("A", 160, 0)])

    def test_row_span_extends_rows_and_following_flow(self):
        got = at(grid("grid-template-columns:1fr 1fr",
                      "<div style='grid-row:span 2'>A<br>A<br>A</div><div>B</div><div>C</div>") + "<p>x</p>")
        self.assertEqual(got, [("A", 0, 0), ("A", 0, 20), ("A", 0, 40), ("B", 160, 0), ("C", 160, 20), ("x", 0, 60)])

    def test_span_larger_than_columns_is_clamped(self):
        got = at(grid("grid-template-columns:1fr 1fr", "<div style='grid-column:span 5'>A</div><div>B</div>"))
        self.assertEqual(got, [("A", 0, 0), ("B", 0, 20)])
        got = at(grid("grid-template-columns:1fr 1fr", "<div style='grid-column:9'>A</div>"))
        self.assertEqual(got, [("A", 160, 0)])

    def test_invalid_lines_are_ignored(self):
        plain = at(grid("grid-template-columns:1fr 1fr"))
        for bad in ("grid-column:0", "grid-column:span -1", "grid-column:[name]", "grid-column:span 0",
                    "grid-column:a", "grid-column:1/2/3", "grid-row:span x", "grid-column:1 / 0"):
            with self.subTest(bad=bad):
                html = grid("grid-template-columns:1fr 1fr", f"<div style='{bad}'>A</div><div>B</div><div>C</div><div>D</div>")
                self.assertEqual(at(html), plain)


class AlignTests(unittest.TestCase):
    def test_justify_and_align_items(self):
        two = "<div>A</div><div>B<br>B</div>"
        base = "grid-template-columns:100px 100px;"
        self.assertEqual(at(grid(base + "justify-items:center;align-items:center", two)),
                         [("A", 42, 10), ("B", 142, 0), ("B", 142, 20)])
        self.assertEqual(at(grid(base + "justify-items:end;align-items:end", two)),
                         [("A", 84, 20), ("B", 184, 0), ("B", 184, 20)])
        self.assertEqual(at(grid(base + "justify-items:start;align-items:start", two)),
                         [("A", 0, 0), ("B", 100, 0), ("B", 100, 20)])
        self.assertEqual(at(grid(base + "justify-items:stretch;align-items:stretch", two)), at(grid(base, two)))

    def test_justify_self_and_align_self_override(self):
        got = at(grid("grid-template-columns:100px 100px;justify-items:center",
                      "<div style='justify-self:end;align-self:end'>A</div><div>B<br>B</div>"))
        self.assertEqual(got, [("A", 84, 20), ("B", 142, 0), ("B", 142, 20)])
        got = at(grid("grid-template-columns:100px 100px;justify-items:center", "<div style='justify-self:auto'>A</div>"))
        self.assertEqual(got, [("A", 42, 0)])

    def test_stretch_applies_only_to_auto_height_items(self):
        rows = render(grid("grid-template-columns:1fr 1fr",
                           "<div style='height:20px;background-color:#ff0000'>A</div><div>B<br>B<br>B</div>"))
        self.assertEqual(rows[0]["fills"], [[0, 0, 160, 20, "#ff0000"]])

    def test_copy_and_search_order_follows_visual_order(self):
        html = grid("grid-template-columns:1fr 1fr",
                    "<div style='order:2'>A</div><div>B</div><div style='grid-column:1;grid-row:1'>C</div>")
        self.assertEqual(document_text(render(html)).split("\n"), ["C", "B", "A"])
        html = grid("grid-template-columns:1fr 1fr 1fr",
                    "<div style='grid-column:3'>A</div><div style='grid-column:1'>B</div><div>C</div>")
        rows = render(html)
        visual = [r["text"] for r in sorted(rows, key=lambda r: (r["y"] + r.get("dy", 0), r["x"])) if r["text"]]
        self.assertEqual([line for line in document_text(rows).split("\n") if line], visual)

    def test_left_right_apply_to_the_horizontal_axis_only(self):
        base = "grid-template-columns:100px 100px;"
        self.assertEqual(at(grid(base + "justify-items:right", "<div>A</div>")), [("A", 84, 0)])
        self.assertEqual(at(grid(base + "justify-items:left", "<div>A</div>")), [("A", 0, 0)])
        self.assertFalse(supports_matches("(align-items: left)"))
        self.assertFalse(supports_matches("(align-self: right)"))
        self.assertEqual(at(grid(base + "align-items:right")), at(grid(base)))

    def test_invalid_alignment_values_are_ignored(self):
        plain = at(grid("grid-template-columns:100px 100px"))
        for bad in ("justify-items:bogus", "align-items:bogus", "justify-self:bogus", "align-self:bogus"):
            with self.subTest(bad=bad):
                self.assertEqual(at(grid("grid-template-columns:100px 100px;" + bad)), plain)


class CascadeAndQueryTests(unittest.TestCase):
    def test_cascade_specificity_and_inheritance(self):
        css = ("<style>.g{display:grid;grid-template-columns:1fr 1fr}"
               "div.g{grid-template-columns:100px 1fr}#x{grid-template-columns:1fr 1fr 1fr}</style>")
        self.assertEqual(first_row_xs(css + f'<div class="g">{ABCD}</div>'), [0, 100])
        self.assertEqual(first_row_xs(css + f'<div class="g" id="x">{ABCD}</div>'), [0, 107, 213])
        html = ('<style>.g{display:grid;grid-template-columns:50px 50px!important}'
                '#x{grid-template-columns:1fr 1fr}</style>' + f'<div class="g" id="x">{ABCD}</div>')
        self.assertEqual(first_row_xs(html), [0, 50])
        nested = '<div style="display:grid;grid-template-columns:1fr 1fr"><div><div>A</div><div>B</div></div></div>'
        self.assertEqual([(t, x) for t, x, _, _ in spots(nested)], [("A", 0), ("B", 0)])

    def test_media_and_var(self):
        css = ('<style>.g{display:grid;grid-template-columns:var(--c);--c:1fr 1fr}'
               '@media (max-width:400px){.g{grid-template-columns:100px 100px}}</style>')
        self.assertEqual(first_row_xs(css + f'<div class="g">{ABCD}</div>'), [0, 100])
        self.assertEqual(first_row_xs(css + f'<div class="g">{ABCD}</div>', width=500), [0, 250])

    def test_supports(self):
        for cond, expected in [
            ("(display: grid)", True), ("(display: ruby-base-container)", False),
            ("(grid-template-columns: 1fr 2fr)", True), ("(grid-template-columns: repeat(3, 100px))", True),
            ("(grid-template-columns: none)", True), ("(grid-template-rows: 30px auto 1fr)", True),
            ("(grid-template-columns: bogus)", False), ("(grid-template-columns: minmax(1fr, 1px))", False),
            ("(grid-template-columns: repeat(auto-fill, 1fr))", False),
            ("(grid-template-areas: 'a a' 'a b')", False), ("(grid-template-columns: masonry)", False),
            ("(grid-column: 1 / 3)", True), ("(grid-column: span 2)", True), ("(grid-row: 2)", True),
            ("(grid-column: 0)", False), ("(grid-column-start: 0)", False),
            ("(justify-items: center)", True), ("(justify-items: bogus)", False),
            ("(justify-self: end)", True), ("(justify-self: auto)", True), ("(align-items: center)", True),
            ("(gap: 4px)", True), ("(display: grid) and (gap: 4px)", True),
            ("(display: grid) and (gap: bogus)", False), ("not (display: ruby-base-container)", True),
        ]:
            with self.subTest(cond=cond):
                self.assertIs(supports_matches(cond), expected)
        css = ('<style>@supports (display: grid) and (grid-template-columns: 1fr 1fr){.s{display:grid;'
               'grid-template-columns:1fr 1fr}}@supports (display: ruby-base-container){.s{display:none}}</style>')
        self.assertEqual(first_row_xs(css + f'<div class="s">{ABCD}</div>'), [0, 160])

    def test_container_style_query(self):
        css = ('<style>.c{container-type:inline-size;display:grid;grid-template-columns:1fr 1fr}'
               '@container style(grid-template-columns: 1fr 1fr){.k{color:#ff0000}}'
               '@container style(grid-template-columns: none){.k{color:#00ff00}}'
               '@container style(display: grid){.k{background-color:#0000ff}}</style>')
        row = next(r for r in render(css + '<div class="c"><p class="k">A</p></div>') if r["text"] == "A")
        self.assertEqual((row["color"], row["background"]), ("#ff0000", "#0000ff"))
        css = css.replace(".c{", ".c,.d{")
        row = next(r for r in render(css + '<div class="d"><p class="k">A</p></div>') if r["text"] == "A")
        self.assertEqual(row["color"], "#ff0000")


class CompatibilityTests(unittest.TestCase):
    def test_following_flow_and_parent_height(self):
        got = at("<p>Before</p>" + grid("grid-template-columns:1fr 1fr") + "<p>After</p>")
        self.assertEqual(got, [("Before", 0, 0), ("A", 0, 20), ("B", 160, 20), ("C", 0, 40), ("D", 160, 40),
                               ("After", 0, 60)])

    def test_empty_and_inline_variants_are_not_grid(self):
        self.assertEqual(spots('<div style="display:grid"></div><p>x</p>'), [("x", 0, 0, 0)])
        plain = spots(f"<div>{ABCD}</div>")
        self.assertEqual(spots(f'<div style="display:ruby-base-container">{ABCD}</div>'), plain)
        self.assertEqual(spots(f'<span style="display:grid">{ABCD}</span>'), spots(f"<span>{ABCD}</span>"))

    def test_hidden_items_and_lists_match_the_plain_page(self):
        html = ('<h2>H</h2><div style="display:grid;grid-template-columns:1fr 1fr">'
                '<div>A</div><div style="display:none">X</div><div hidden>Y</div>'
                '<div style="visibility:hidden">Z</div><div><a href="https://example.test/p">L</a></div></div>')
        plain = html.replace("display:grid", "display:block")
        links = []
        rows = render(html, links=links)
        text = [r["text"] for r in rows if r["text"]]
        self.assertNotIn("X", text)
        self.assertNotIn("Y", text)
        self.assertEqual(sorted(document_text(rows).split("\n")), sorted(document_text(render(plain)).split("\n")))
        self.assertEqual(links, ["https://example.test/p"])
        self.assertEqual(len(list(find_matches(rows, "L"))), len(list(find_matches(render(plain), "L"))))

    def test_items_keep_inline_content_links_lists_and_tables(self):
        inner = ('<div><b>Bold</b> and <a href="https://example.test/a">link</a></div>'
                 '<ul><li>One</li><li>Two</li></ul>'
                 '<table><tr><td>T1</td><td>T2</td></tr></table><div>Z</div>')
        links = []
        rows = render(grid("grid-template-columns:1fr 1fr", inner), links=links)
        text = "".join(r["text"] for r in rows)
        for word in ("Bold", "link", "One", "Two", "T1", "T2", "Z"):
            self.assertIn(word, text)
        self.assertEqual(links, ["https://example.test/a"])

    def test_flex_and_grid_nest_each_other(self):
        got = at(grid("grid-template-columns:100px 1fr",
                      '<div style="display:flex"><div>A</div><div>B</div></div><div>C</div>'))
        self.assertEqual(got, [("A", 0, 0), ("B", 16, 0), ("C", 100, 0)])
        got = at('<div style="display:flex"><div style="display:grid;grid-template-columns:50px 50px">'
                 '<div>A</div><div>B</div></div><div>C</div></div>')
        self.assertEqual(got, [("A", 0, 0), ("B", 50, 0), ("C", 100, 0)])
        got = at(grid("grid-template-columns:1fr 1fr",
                      grid("grid-template-columns:1fr 1fr", "<div>A</div><div>B</div>") + "<div>C</div>"))
        self.assertEqual(got, [("A", 0, 0), ("B", 80, 0), ("C", 160, 0)])

    def test_zoom_scales_tracks_and_gaps(self):
        got = at(grid("grid-template-columns:1fr 1fr;gap:10px"), zoom=200)
        self.assertEqual(got, [("A", 0, 0), ("B", 330, 0), ("C", 0, 60), ("D", 330, 60)])
        self.assertEqual(first_row_xs(grid("grid-template-columns:100px 1fr"), zoom=200), [0, 200])


class PositionedCombinationTests(unittest.TestCase):
    def test_float_and_clear_on_items_are_ignored(self):
        got = at(grid("grid-template-columns:1fr 1fr", '<div style="float:right">A</div><div style="clear:both">B</div>')
                 + "<p>x</p>")
        self.assertEqual(got, [("A", 0, 0), ("B", 160, 0), ("x", 0, 20)])

    def test_grid_avoids_preceding_float(self):
        got = at('<div style="float:left;width:100px">F</div>' + grid("grid-template-columns:1fr 1fr"))
        self.assertGreaterEqual(min(x for t, x, y in got if t in ("A", "B")), 100)

    def test_relative_item_moves_only_drawing(self):
        got = spots(grid("grid-template-columns:1fr 1fr",
                         '<div style="position:relative;left:10px;top:5px">A</div><div>B</div>') + "<p>x</p>")
        self.assertEqual(got, [("A", 10, 0, 5), ("B", 160, 0, 0), ("x", 0, 20, 0)])

    def test_absolute_child_is_not_an_item(self):
        got = at('<div style="display:grid;grid-template-columns:1fr 1fr;position:relative">'
                 '<div>A</div><div style="position:absolute;left:100px;top:0">Z</div><div>B</div></div>')
        self.assertEqual(sorted(got), [("A", 0, 0), ("B", 160, 0), ("Z", 100, 0)])

    def test_sticky_items_keep_limit(self):
        sticky = "".join(f'<div style="position:sticky;top:0">{i}</div>' for i in range(MAX_STICKY + 10))
        rows = render(grid("grid-template-columns:repeat(4,1fr)", sticky))
        self.assertLessEqual(sum(1 for r in rows if r.get("sticky")), MAX_STICKY)


class LimitTests(unittest.TestCase):
    def test_items_beyond_limit_are_stacked_after_the_grid(self):
        count = MAX_GRID_ITEMS + 6
        got = spots(grid("grid-template-columns:repeat(8,1fr)",
                         "".join(f"<div>{chr(65 + i % 26)}</div>" for i in range(count))))
        self.assertEqual(len(got), count)
        grid_rows = (MAX_GRID_ITEMS + 7) // 8
        extra = got[MAX_GRID_ITEMS:]
        self.assertEqual([y for _, _, y, _ in extra], [grid_rows * 20 + 20 * i for i in range(count - MAX_GRID_ITEMS)])
        self.assertTrue(all(x == 0 for _, x, _, _ in extra))

    def test_layout_is_fast_for_many_items(self):
        html = grid("grid-template-columns:repeat(8,1fr)", "".join(f"<div>{i}</div>" for i in range(500)))
        started = time.perf_counter()
        render(html)
        self.assertLess(time.perf_counter() - started, 2.0)
        self.assertLess(len(html.encode()), MAX_BYTES)

    def test_nested_grids_stay_bounded(self):
        html = "x"
        for _ in range(12):
            html = grid("grid-template-columns:1fr 1fr", f"<div>{html}</div><div>y</div>")
        started = time.perf_counter()
        render(html)
        self.assertLess(time.perf_counter() - started, 2.0)


if __name__ == "__main__":
    unittest.main()
