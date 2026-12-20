"""段6bp　表示形式残り補完（display:flow-root・display:table / inline-table・表の margin:auto 左右中央寄せ）。"""

import time
import unittest

from kagami import layout, supports_matches
from viewer import document_text, find_matches


def render(html, width=320, zoom=100, **kwargs):
    return layout(html.encode(), width, zoom, **kwargs)


def spots(html, width=320, zoom=100):
    return [(r["text"], r["x"], r["y"] + r.get("dy", 0)) for r in render(html, width, zoom) if r["text"]]


def at(got, text):
    return next((x, y) for t, x, y in got if t == text)


FL = '<div style="float:left;width:50px;height:80px">F</div>'
FR = '<div style="float:right;width:50px;height:40px">R</div>'


class FlowRootTests(unittest.TestCase):
    def test_contains_floats(self):
        # 通常のブロックは浮動要素を内包せず、後続が回り込む。flow-root は高さに含め、後続は下から始まる。
        plain = spots(f'<div style="border:1px solid #000">{FL}</div><p>after</p>')
        self.assertEqual(at(plain, "after"), (51, 2))
        got = spots(f'<div style="display:flow-root;border:1px solid #000">{FL}</div><p>after</p>')
        self.assertEqual(at(got, "after"), (0, 82))
        self.assertEqual(at(got, "F"), (1, 1))

    def test_left_and_right_floats_and_nesting(self):
        got = spots(f'<div style="display:flow-root">{FL}{FR}</div><p>after</p>')
        self.assertEqual([at(got, t) for t in ("F", "R", "after")], [(0, 0), (270, 0), (0, 80)])
        got = spots(f'<div style="display:flow-root"><div style="display:flow-root;border:1px solid #000">{FL}</div>'
                    '<p>mid</p></div><p>after</p>')
        self.assertEqual([at(got, t)[1] for t in ("mid", "after")], [82, 102])

    def test_outer_flow_does_not_wrap_around_inside_floats(self):
        got = spots(f'<div style="display:flow-root">{FL}</div><div style="clear:both">cl</div>')
        self.assertEqual(at(got, "cl"), (0, 80))

    def test_block_margin_is_kept_and_not_collapsed_through(self):
        # このエンジンは親子の margin を相殺しない（flow-root でも同じ）。余白は変えず、高さだけが内包で変わる。
        plain = spots(f'<p>top</p><div style="margin:10px 0">{FL}<p>in</p></div><p>after</p>')
        root = spots(f'<p>top</p><div style="display:flow-root;margin:10px 0">{FL}<p>in</p></div><p>after</p>')
        self.assertEqual(at(plain, "F"), at(root, "F"))
        self.assertEqual(at(root, "after"), (0, 120))

    def test_width_margin_auto_and_two_word_form(self):
        self.assertEqual(at(spots('<div style="display:flow-root;width:100px;margin:0 auto">C</div>'), "C"), (110, 0))
        self.assertEqual(spots(f'<div style="display:block flow-root">{FL}</div><p>after</p>'),
                         spots(f'<div style="display:flow-root">{FL}</div><p>after</p>'))

    def test_not_applied_to_flex_children_hidden_or_inline(self):
        got = spots(f'<div style="display:flex"><div style="display:flow-root">{FL}</div><div>B</div></div>')
        self.assertEqual(at(got, "B"), (16, 0))
        self.assertEqual(spots(f'<div style="display:flow-root;display:none">{FL}</div><p>after</p>'),
                         [("after", 0, 0)])
        # span など非ブロックの要素の flow-root は、これまでどおり行内のまま。
        self.assertEqual(spots('<p>a<span style="display:flow-root">S</span>b</p>'), [("aSb", 0, 0)])

    def test_search_copy_and_hidden(self):
        rows = render(f'<div style="display:flow-root">{FL}<p>alpha</p><p hidden>secret</p></div>')
        text = document_text(rows)
        self.assertIn("alpha", text)
        self.assertNotIn("secret", text)
        self.assertEqual(len(list(find_matches(rows, "alpha"))), 1)


class FlowRootOuterFloatTests(unittest.TestCase):
    OUT = '<div style="float:left;width:50px;height:80px">F</div>'

    def test_outer_float_is_not_absorbed(self):
        # 外側の浮動要素は flow-root に内包されず、枠線の有無でも後続の配置は変わらない。
        plain = spots(f'{self.OUT}<div>in</div><p>after</p>')
        bare = spots(f'{self.OUT}<div style="display:flow-root">in</div><p>after</p>')
        bordered = spots(f'{self.OUT}<div style="display:flow-root;border:1px solid #000">in</div><p>after</p>')
        self.assertEqual(at(plain, "after")[0], 50)
        self.assertEqual(at(bare, "after")[0], 50)
        self.assertEqual(at(bordered, "after")[0], 50)
        self.assertEqual(at(bare, "after")[1], at(plain, "after")[1])

    def test_inner_clear_ignores_outer_float(self):
        got = spots(f'{self.OUT}<div style="display:flow-root"><div style="clear:both">cl</div></div>')
        self.assertEqual(at(got, "cl")[1], 0)

    def test_inner_float_still_contained_with_outer_float(self):
        inner = '<div style="float:left;width:30px;height:40px">I</div>'
        got = spots(f'{self.OUT}<div style="display:flow-root">{inner}</div><p>after</p>')
        self.assertEqual(at(got, "F"), (0, 0))
        self.assertGreaterEqual(at(got, "after")[1], 0)
        self.assertEqual(at(got, "after")[0], 50)


class TableInlineBlockIgnoredTests(unittest.TestCase):
    def test_table_with_inline_block_is_not_inline(self):
        # <table> の display は inline-table 以外は従来どおり無視する。
        for disp in ("inline-block", "inline flow-root"):
            got = spots(f'<p>a</p><table style="display:{disp}"><tr><td>T</td></tr></table><p>b</p>')
            self.assertGreater(at(got, "b")[1], at(got, "T")[1], disp)
            self.assertEqual(at(got, "T")[0], at(got, "a")[0], disp)


class DisplayTableTests(unittest.TestCase):
    def test_shrink_to_fit_block(self):
        # display:table の div は幅を中身に合わせて収縮し、margin:auto で中央に寄る。
        self.assertEqual(spots('<div style="display:table;margin:0 auto">shrink</div><p>n</p>'),
                         [("shrink", 112, 0), ("n", 0, 20)])
        got = spots('<div style="display:table;margin:0 auto"><p>one</p><p>twotwo</p></div><p>n</p>')
        self.assertEqual([at(got, t) for t in ("one", "twotwo", "n")], [(112, 0), (112, 20), (0, 40)])
        self.assertEqual(spots('<div style="display:table;width:100px;margin:0 auto">A</div><p>n</p>'),
                         [("A", 110, 0), ("n", 0, 20)])
        self.assertEqual(at(spots('<div style="display:block table;margin-left:auto">A</div>'), "A"), (304, 0))

    def test_without_auto_margins_stays_left(self):
        self.assertEqual(spots('<div style="display:table">shrink</div><p>n</p>'), [("shrink", 0, 0), ("n", 0, 20)])

    def test_table_parts_on_other_elements_are_unsupported(self):
        # ruby-base-container / ruby-text-container などは未対応（table-row/table-cell等は段6bsで対応）。
        got = spots('<div style="display:ruby-base-container">A</div><div style="display:ruby-base-container">B</div>')
        self.assertEqual([at(got, t) for t in "AB"], [(0, 0), (0, 20)])
        for value in ("ruby-base-container", "ruby-text-container", "inline block"):
            with self.subTest(value=value):
                self.assertIs(supports_matches(f"(display: {value})"), False)

    def test_blockified_in_flex_and_inline_elements(self):
        self.assertEqual(spots('<p>a<span style="display:table">S</span>b</p>'), [("aSb", 0, 0)])
        got = spots('<div style="display:flex"><div style="display:table;margin:0 auto">A</div></div>')
        self.assertEqual(spots('<div style="display:flex"><div style="margin:0 auto">A</div></div>'), got)

    def test_zoom_200(self):
        got = spots('<div style="display:table;width:100px;margin:0 auto">A</div>', zoom=200)
        self.assertEqual(at(got, "A")[0], 60)


class InlineTableTests(unittest.TestCase):
    def test_div_inline_table_flows_inline(self):
        got = spots('<p>a<span style="display:inline-table;border:1px solid red">XY</span>b</p>')
        self.assertEqual(got, [("a", 0, 0), ("XY", 17, 1), ("b", 50, 0)])
        got = spots('<p>a<span style="display:inline table;width:60px">X</span>b</p>')
        self.assertEqual([at(got, t) for t in "aXb"], [(0, 0), (16, 0), (76, 0)])

    def test_table_element_inline_table(self):
        got = spots('<div>a<table style="display:inline-table"><tr><td>cell</td></tr></table>b</div><p>n</p>')
        self.assertEqual([at(got, t) for t in ("a", "cell", "b")], [(0, 0), (16, 0), (80, 0)])
        self.assertEqual(at(got, "n"), (0, 20))
        got = spots('<div>a<table style="display:inline-table"><tr><td>c1</td><td>c2</td></tr></table>'
                    '<table style="display:inline-table"><tr><td>d</td></tr></table>e</div>')
        self.assertEqual(len({y for _, _, y in got}), 1)             # 2 つの表と前後の文字が同じ行に並ぶ

    def test_text_align_and_zoom(self):
        got = spots('<div style="text-align:center"><table style="display:inline-table"><tr><td>mid</td></tr></table></div>')
        self.assertEqual(at(got, "mid"), (136, 0))
        got = spots('<p>a<span style="display:inline-table;padding:5px">X</span>b</p>', zoom=200)
        self.assertEqual([at(got, t) for t in "aXb"], [(0, 0), (42, 10), (84, 0)])

    def test_links_and_hidden(self):
        links = []
        render('<div>a<table style="display:inline-table"><tr><td><a href="https://example.com/t">lnk</a></td></tr></table></div>',
               links=links)
        self.assertEqual(links, ["https://example.com/t"])
        self.assertEqual(spots('<div>a<table style="display:inline-table;display:none"><tr><td>c</td></tr></table>b</div>'),
                         spots('<div>a<table hidden><tr><td>c</td></tr></table>b</div>'))

    def test_many_inline_tables_stay_fast(self):
        html = "<div>" + "".join(f'<span style="display:inline-table;width:10px">{i}</span>' for i in range(200)) + "</div>"
        start = time.monotonic()
        render(html)
        self.assertLess(time.monotonic() - start, 5)


class TableMarginAutoTests(unittest.TestCase):
    def test_center_shrink_to_fit_table(self):
        self.assertEqual(spots('<table style="margin:0 auto"><tr><td>cell</td></tr></table><p>n</p>'),
                         [("cell", 128, 0), ("n", 0, 20)])
        self.assertEqual(spots('<table style="width:100px;margin:0 auto"><tr><td>cell</td></tr></table>'), [("cell", 110, 0)])

    def test_one_side_and_no_auto(self):
        self.assertEqual(spots('<table style="margin-left:auto"><tr><td>cell</td></tr></table>'), [("cell", 256, 0)])
        self.assertEqual(spots('<table style="margin-right:auto"><tr><td>cell</td></tr></table>'), [("cell", 0, 0)])
        self.assertEqual(spots('<table><tr><td>cell</td></tr></table>'), [("cell", 0, 0)])

    def test_negative_spare_and_zoom(self):
        self.assertEqual(spots('<table style="width:500px;margin:0 auto"><tr><td>c</td></tr></table>'), [("c", 0, 0)])
        self.assertEqual(spots('<table style="width:100px;margin:0 auto"><tr><td>c</td></tr></table>', zoom=200), [("c", 60, 0)])

    def test_cascade_and_invalid(self):
        got = spots('<table style="margin:0 auto;margin-left:10px"><tr><td>cell</td></tr></table>')
        self.assertEqual(at(got, "cell")[0], 10)
        got = spots('<table style="margin:0 auto bogus"><tr><td>cell</td></tr></table>')
        self.assertEqual(at(got, "cell")[0], 0)
        html = '<style>@media (max-width:400px){table{margin:0 auto}}</style><table><tr><td>cell</td></tr></table>'
        self.assertEqual(at(spots(html), "cell")[0], 128)

    def test_flex_item_float_and_hidden(self):
        # flex アイテムの表は段6bm、浮動する表は従来どおり。
        self.assertEqual(spots('<div style="display:flex"><table style="margin:0 auto"><tr><td>c</td></tr></table></div>'),
                         [("c", 152, 0)])
        self.assertEqual(at(spots('<table style="margin:0 auto;float:left"><tr><td>c</td></tr></table>'), "c")[0], 0)
        self.assertEqual(spots('<table style="margin:0 auto" hidden><tr><td>c</td></tr></table><p>n</p>'), [("n", 0, 0)])

    def test_links_and_search_in_centered_table(self):
        links = []
        rows = render('<table style="margin:0 auto"><tr><td><a href="https://example.com/t">lnk</a></td></tr></table>',
                      links=links)
        self.assertEqual(links, ["https://example.com/t"])
        self.assertEqual(len(list(find_matches(rows, "lnk"))), 1)


class SupportsTests(unittest.TestCase):
    def test_supports_matches_implementation(self):
        for cond, expected in [
            ("(display: flow-root)", True), ("(display: block flow-root)", True),
            ("(display: table)", True), ("(display: block table)", True),
            ("(display: inline-table)", True), ("(display: inline table)", True),
            ("(display: ruby-base-container)", False), ("(display: ruby-text-container)", False),
            ("(display: flow)", False), ("(display: inline block)", False),
            ("not (display: flow-root)", False), ("not (display: ruby-base-container)", True),
        ]:
            with self.subTest(cond=cond):
                self.assertIs(supports_matches(cond), expected)

    def test_supports_rule_applies_and_container_style_query(self):
        html = (f'<style>@supports (display: flow-root){{.r{{display:flow-root}}}}</style>'
                f'<div class="r">{FL}</div><p>after</p>')
        self.assertEqual(at(spots(html), "after"), (0, 80))
        html = ('<style>.w{container-name:q;display:flow-root}'
                '@container style(display: flow-root) {i{margin-left:0}}</style><div class="w"><i>x</i></div>')
        self.assertTrue(any(t == "x" for t, _, _ in spots(html)))


class ExistingBehaviourTests(unittest.TestCase):
    def test_plain_tables_and_blocks_unchanged(self):
        self.assertEqual(spots('<table><tr><td>a</td><td>b</td></tr></table><p>n</p>'),
                         spots('<table style="display:table"><tr><td>a</td><td>b</td></tr></table><p>n</p>'))
        self.assertEqual(spots(f'<div>{FL}</div><p>after</p>')[-1], ("after", 50, 0))
        got = spots('<p>x<span style="display:inline-block;width:100px">AB</span>y</p>')
        self.assertEqual([at(got, t) for t in ("x", "AB", "y")], [(0, 0), (16, 0), (116, 0)])


if __name__ == "__main__":
    unittest.main()
