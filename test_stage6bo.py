"""段6bo　ブロック残り補完（display:inline-block の行内配置・収縮幅、ブロックの margin:auto 左右中央寄せ）。"""

import time
import unittest

from kagami import layout, supports_matches
from viewer import document_text, find_matches


def render(html, width=320, zoom=100):
    return layout(html.encode(), width, zoom)


def spots(html, width=320, zoom=100):
    return [(r["text"], r["x"], r["y"] + r.get("dy", 0)) for r in render(html, width, zoom) if r["text"]]


def at(got, text):
    return next((x, y) for t, x, y in got if t == text)


IB = "display:inline-block"


def block(style, text="A", width=320, zoom=100):
    return spots(f'<div style="{style}">{text}</div><p>n</p>', width, zoom)


class InlineBlockTests(unittest.TestCase):
    def test_shrink_to_fit_between_inline_text(self):
        got = spots(f'<p>before <span style="{IB};border:1px solid red;padding:2px">AB</span> after</p>')
        # 幅は中身（2 文字）に border・padding を足した幅に収縮し、前後の文字が続く。
        self.assertEqual(got, [("before ", 0, 0), ("AB", 115, 3), (" after", 150, 0)])

    def test_two_word_form_is_inline_flow_root(self):
        # `inline-block` の二語指定は CSS では `inline flow-root`（`inline block` は不正で宣言を無視する）。
        got = spots('<p>a<span style="display:inline flow-root">X</span>b</p>')
        self.assertEqual(got, [("a", 0, 0), ("X", 16, 0), ("b", 32, 0)])
        self.assertEqual(spots('<p>a<span style="display:inline block;border:1px solid red">X</span>b</p>'),
                         spots('<p>a<span style="border:1px solid red">X</span>b</p>'))

    def test_width_height_and_neighbours(self):
        got = spots(f'<p>x<span style="{IB};width:100px">AB</span><span style="{IB};width:100px">CD</span>y</p>')
        self.assertEqual([at(got, t) for t in ("x", "AB", "CD", "y")], [(0, 0), (16, 0), (116, 0), (216, 0)])
        got = spots(f'<p>x<span style="{IB};height:60px;border:1px solid #000">H</span>y</p><p>next</p>')
        self.assertEqual(at(got, "H")[0], 17)
        self.assertGreaterEqual(at(got, "next")[1], 60)        # 高さが後続を押し下げる

    def test_wraps_whole_box_to_next_line(self):
        got = spots(f'<p>aaaa <span style="{IB}">bbbbbbbbbbbbbbbb</span> <span style="{IB}">cccccccccccccccc</span> d</p>')
        self.assertEqual(at(got, "bbbbbbbbbbbbbbbb"), (0, 20))
        self.assertEqual(at(got, "cccccccccccccccc"), (0, 40))

    def test_text_align_follows_parent(self):
        self.assertEqual(at(spots(f'<div style="text-align:center"><span style="{IB}">AB</span></div>'), "AB"), (144, 0))
        self.assertEqual(at(spots(f'<p style="text-align:right"><span style="{IB};width:50px">B</span></p>'), "B"), (304, 0))
        # 箱の中の text-align は箱の幅の中で効く。
        self.assertEqual(at(spots(f'<span style="{IB};width:100px;text-align:center">B</span>'), "B"), (42, 0))

    def test_block_children_stack_inside(self):
        got = spots(f'<span style="{IB};width:100px"><p>one</p><p>two</p></span><b>after</b>')
        self.assertEqual([at(got, t) for t in ("one", "two", "after")], [(0, 0), (0, 20), (100, 0)])

    def test_margin_is_reflected_and_auto_is_zero(self):
        got = spots(f'<p>a<span style="{IB};margin:0 10px">B</span>c</p>')
        self.assertEqual([at(got, t) for t in "aBc"], [(0, 0), (26, 0), (52, 0)])
        got = spots(f'<p>a<span style="{IB};margin:0 auto;width:20px">B</span>c</p>')
        self.assertEqual([at(got, t) for t in "aBc"], [(0, 0), (16, 0), (36, 0)])

    def test_empty_sized_box_takes_space(self):
        got = spots(f'<p>a<span style="{IB};width:20px;height:10px;background:#f00"></span>b</p>')
        self.assertEqual([at(got, t) for t in "ab"], [(0, 0), (36, 0)])

    def test_nested_inline_block(self):
        got = spots(f'<span style="{IB}"><span style="{IB}">in</span>out</span>')
        self.assertEqual(got, [("in", 0, 0), ("out", 32, 0)])

    def test_blockified_in_flex_float_and_absolute(self):
        # flex・grid の子、浮動、絶対・固定配置では行内の箱にしない（これまでと同じ表示）。
        for style in ("float:right", "position:absolute;left:10px;top:5px"):
            with self.subTest(style=style):
                self.assertEqual(spots(f'<div style="position:relative"><div style="{IB};{style}">Z</div>q</div>'),
                                 spots(f'<div style="position:relative"><div style="{style}">Z</div>q</div>'))
        self.assertEqual(spots(f'<div style="display:flex"><div style="{IB};width:50px">A</div><div>B</div></div>'),
                         spots('<div style="display:flex"><div style="width:50px">A</div><div>B</div></div>'))
        self.assertEqual(spots(f'<div style="display:grid"><div style="{IB}">A</div><div>B</div></div>'),
                         spots('<div style="display:grid"><div>A</div><div>B</div></div>'))

    def test_div_inline_block_flows_inline(self):
        got = spots(f'<div style="{IB}">A</div><div style="{IB}">B</div>')
        self.assertEqual([at(got, t) for t in "AB"], [(0, 0), (16, 0)])

    def test_zoom_200(self):
        got = spots(f'<p>a<span style="{IB};padding:5px">X</span>b</p>', zoom=200)
        self.assertEqual([at(got, t) for t in "aXb"], [(0, 0), (42, 10), (84, 0)])

    def test_hidden_and_none_are_not_shown(self):
        self.assertEqual(spots(f'<p>a<span style="{IB};visibility:hidden">H</span>b</p>'), [("a", 0, 0), ("b", 32, 0)])
        self.assertEqual(spots(f'<p>a<span style="{IB};display:none">H</span>b</p>'),
                         spots('<p>a<span style="display:none">H</span>b</p>'))
        rows = render(f'<p>a<span style="{IB}">alpha</span><span hidden>secret</span></p>')
        text = document_text(rows)
        self.assertIn("alpha", text)
        self.assertNotIn("secret", text)
        self.assertEqual(len(list(find_matches(rows, "alpha"))), 1)

    def test_links_inside_stay_links(self):
        links = []
        rows = layout(f'<p>go <a href="https://example.com/x" style="{IB};padding:2px">link</a> <a href="https://example.com/y">z</a></p>'.encode(),
                      320, 100, links=links)
        self.assertEqual(links, ["https://example.com/x", "https://example.com/y"])
        self.assertTrue(any(r.get("links") for r in rows))

    def test_many_boxes_stay_fast(self):
        html = "<p>" + "".join(f'<span style="{IB};width:10px">{i}</span>' for i in range(300)) + "</p>"
        start = time.monotonic()
        render(html)
        self.assertLess(time.monotonic() - start, 5)

    def test_supports_and_container_style(self):
        for cond, expected in [("(display: inline-block)", True), ("(display: inline flow-root)", True),
                               ("(display: inline block)", False), ("(display: ruby-text-container)", False),
                               ("(display: ruby-base-container)", False), ("not (display: inline-block)", False)]:
            with self.subTest(cond=cond):
                self.assertIs(supports_matches(cond), expected)
        html = ('<style>@supports (display: inline-block){.t{display:inline-block;border:1px solid red}}'
                '@supports not (display: inline-block){.t{display:none}}</style><p>a<span class="t">X</span></p>')
        self.assertEqual(at(spots(html), "X")[0], 17)
        html = ('<style>.w{container-name:q;display:inline-block}'
                '@container style(display: inline-block){i{margin-left:0}}</style><span class="w"><i>x</i></span>')
        self.assertTrue(any(t == "x" for t, _, _ in spots(html)))


class BlockMarginAutoTests(unittest.TestCase):
    def test_both_sides_center(self):
        self.assertEqual(block("width:100px;margin:0 auto"), [("A", 110, 0), ("n", 0, 20)])
        self.assertEqual(block("width:100px;margin:auto"), [("A", 110, 0), ("n", 0, 20)])
        self.assertEqual(block("width:100px;margin-left:auto;margin-right:auto"), [("A", 110, 0), ("n", 0, 20)])
        # 上下の auto は 0 のまま。
        self.assertEqual(block("width:100px;margin:10px auto"), [("A", 110, 10), ("n", 0, 40)])

    def test_one_side(self):
        self.assertEqual(block("width:100px;margin-left:auto"), [("A", 220, 0), ("n", 0, 20)])
        self.assertEqual(block("width:100px;margin-right:auto"), [("A", 0, 0), ("n", 0, 20)])
        self.assertEqual(block("width:100px;margin-left:auto;margin-right:20px"), [("A", 200, 0), ("n", 0, 20)])

    def test_width_forms(self):
        self.assertEqual(at(block("width:50%;margin:0 auto"), "A"), (80, 0))
        self.assertEqual(at(block("max-width:100px;margin:0 auto"), "A"), (110, 0))     # 幅が上限で決まる
        self.assertEqual(at(block("margin:0 auto"), "A"), (0, 0))                       # width:auto は全幅（余りなし）
        self.assertEqual(at(block("width:100px;margin:0 auto;padding:0 10px"), "A"), (110, 0))
        self.assertEqual(at(block("width:100px;margin:0 auto;border:5px solid #000"), "A"), (110, 5))

    def test_negative_spare_is_zero(self):
        self.assertEqual(at(block("width:400px;margin:0 auto"), "A"), (0, 0))
        self.assertEqual(at(block("width:400px;margin-left:auto"), "A"), (0, 0))

    def test_cascade_and_invalid(self):
        self.assertEqual(at(block("width:100px;margin:0 auto;margin-left:10px"), "A"), (10, 0))
        self.assertEqual(at(block("width:100px;margin-left:10px;margin:0 auto"), "A"), (110, 0))
        self.assertEqual(at(block("width:100px;margin:0 auto bogus"), "A"), (0, 0))
        self.assertEqual(at(block("width:100px;margin-left:auto;margin-right:auto !important;margin-right:5px"), "A"), (110, 0))
        html = '<style>@media (max-width:400px){.c{width:100px;margin:0 auto}}</style><div class="c">A</div>'
        self.assertEqual(at(spots(html), "A"), (110, 0))

    def test_nested_and_inside_inline_block(self):
        got = spots('<div style="width:200px;margin:0 auto"><div style="width:100px;margin:0 auto">N</div></div>')
        self.assertEqual(at(got, "N"), (110, 0))
        got = spots(f'<span style="{IB};width:200px"><div style="width:100px;margin:0 auto">N</div></span>')
        self.assertEqual(at(got, "N"), (50, 0))

    def test_body_and_list_item(self):
        self.assertEqual(at(spots('<body style="max-width:100px;margin:0 auto"><p>B</p></body>'), "B"), (110, 0))
        self.assertEqual(at(spots('<ul><li style="width:100px;margin:0 auto">L</li></ul>'), "・L"), (110, 0))

    def test_zoom_200(self):
        self.assertEqual(at(block("width:100px;margin:0 auto", zoom=200), "A")[0], 60)

    def test_unchanged_outside_normal_blocks(self):
        # 浮動・絶対配置・grid アイテムは、これまでどおり auto を 0 として扱う。
        self.assertEqual(block("width:100px;margin:0 auto;float:left"), [("A", 0, 0), ("n", 100, 0)])
        self.assertEqual(at(block("width:100px;margin:0 auto;position:absolute;left:0"), "A"), (0, 0))
        self.assertEqual(spots('<div style="display:grid"><div style="width:100px;margin-left:auto">A</div></div>'),
                         [("A", 0, 0)])
        # 表は段6bp で中央寄せに対応した。
        self.assertEqual(spots('<table style="width:100px;margin:0 auto"><tr><td>T</td></tr></table>'), [("T", 110, 0)])
        # flex アイテムは段6bm のとおり余りを吸収する。
        self.assertEqual(spots('<div style="display:flex"><div style="width:100px;margin:0 auto">F</div></div>'),
                         [("F", 110, 0)])

    def test_hidden_copy_and_search_unchanged(self):
        rows = render('<div style="width:100px;margin:0 auto">alpha</div><div hidden>secret</div>')
        text = document_text(rows)
        self.assertIn("alpha", text)
        self.assertNotIn("secret", text)
        self.assertEqual(len(list(find_matches(rows, "alpha"))), 1)


if __name__ == "__main__":
    unittest.main()
