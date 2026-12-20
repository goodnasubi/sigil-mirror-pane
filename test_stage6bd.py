"""段6bd　position:absolute 配置の一部対応。"""

import time
import unittest
from unittest.mock import Mock

import test_stage6h
from kagami import MAX_ABSOLUTES, MAX_BYTES, layout, supports_matches
from viewer import document_text, find_matches


def render(html, zoom=100, width=320, **kwargs):
    return layout(html.encode(), width * zoom // 100, zoom, **kwargs)


def place(html, zoom=100, width=320, **kwargs):
    return [(r["text"], r["x"], r["y"]) for r in render(html, zoom, width, **kwargs) if r["text"]]


def at(rows, text):
    return next((x, y) for t, x, y in rows if t == text)


class AbsoluteFlowTests(unittest.TestCase):
    def test_out_of_flow_and_siblings_unchanged(self):
        plain_doc = "<p>Before</p><p>After</p>"
        abs_doc = '<p>Before</p><div style="position:absolute;top:5px;left:100px">Badge</div><p>After</p>'
        for z in (1, 2):
            with self.subTest(zoom=z):
                plain = place(plain_doc, 100 * z)
                rows = place(abs_doc, 100 * z)
                self.assertEqual(at(rows, "Before"), at(plain, "Before"))
                self.assertEqual(at(rows, "After"), at(plain, "After"))
                self.assertEqual(at(rows, "Badge"), (100 * z, 5 * z))

    def test_does_not_expand_parent_height(self):
        # 絶対配置の子は親ボックスの高さを押し広げない。
        rows = place(
            '<div style="position:relative">'
            '<div style="position:absolute;top:0;left:0;height:200px">Tall</div>'
            '<p>One</p>'
            '</div><p>Next</p>'
        )
        plain = place('<div><p>One</p></div><p>Next</p>')
        self.assertEqual(at(rows, "Next"), at(plain, "Next"))

    def test_ignores_float_and_clear_on_absolute(self):
        # position:absolute では float・clear を無視する。
        rows = place(
            '<div style="float:left;height:60px">F</div>'
            '<div style="position:absolute;float:right;clear:both;top:4px;left:80px">A</div>'
            '<p>Body</p>'
        )
        self.assertEqual(at(rows, "A"), (80, 4))
        self.assertEqual(at(rows, "Body"), (16, 0))


class ContainingBlockTests(unittest.TestCase):
    def test_nearest_positioned_ancestor_padding_box(self):
        # 最も近い position:relative の祖先（パディングボックス基準、margin・border の内側）。
        html = (
            '<div style="position:relative;margin:10px;border:4px solid;padding:6px;width:200px;height:100px">'
            '<div style="margin:20px">'
            '<div style="position:absolute;top:0;left:0">TL</div>'
            '<div style="position:absolute;bottom:0;right:0">BR</div>'
            '</div>'
            '</div>'
        )
        for z in (1, 2):
            with self.subTest(zoom=z):
                rows = place(html, 100 * z)
                # パディングボックス左上 = margin(10) + border(4) = 14
                # パディングボックス幅 = content(200) + padding(12) = 212
                # パディングボックス高 = content(100) + padding(12) = 112
                # TL (幅32, 高20) → (14, 14)
                # BR (幅32, 高20) → (14 + 212 - 32, 14 + 112 - 20) = (194, 106)
                self.assertEqual(at(rows, "TL"), (14 * z, 14 * z))
                self.assertEqual(at(rows, "BR"), (194 * z, 106 * z))

    def test_relative_ancestor_without_offsets_is_containing_block(self):
        html = (
            '<p>Header</p>'
            '<div style="position:relative">'
            '<p>Line1</p><p>Line2</p>'
            '<div style="position:absolute;top:2px;right:4px">Tag</div>'
            '</div>'
        )
        rows = place(html)
        line1_y = at(rows, "Line1")[1]
        # Tag は幅 48 (3文字×16px)。right:4px → 320 - 48 - 4 = 268
        self.assertEqual(at(rows, "Tag"), (268, line1_y + 2))

    def test_nested_absolute_containing_block(self):
        html = (
            '<div style="position:relative;height:120px">'
            '<div style="position:absolute;top:20px;left:30px;width:100px;height:60px">'
            '<div style="position:absolute;bottom:5px;right:4px">In</div>'
            '</div>'
            '</div>'
        )
        rows = place(html)
        # 外側 abs: x=30, y=20, w=100, h=60
        # 内側 In (w=32, h=20): x = 30 + 100 - 32 - 4 = 94, y = 20 + 60 - 20 - 5 = 55
        self.assertEqual(at(rows, "In"), (94, 55))

    def test_no_positioned_ancestor_uses_document(self):
        html = (
            '<div style="margin:20px">'
            '<div style="position:absolute;top:5px;right:10px">TopR</div>'
            '<div style="position:absolute;bottom:0;left:0">BotL</div>'
            '<p>Line1</p><p>Line2</p>'
            '</div>'
        )
        meta = {}
        rows = place(html, metadata=meta)
        # TopR (w=64): x = 320 - 64 - 10 = 246, y = 5
        self.assertEqual(at(rows, "TopR"), (246, 5))
        # BotL (h=20): y = doc_height - 20
        self.assertEqual(at(rows, "BotL"), (0, meta["height"] - 20))

    def test_fixed_and_sticky_ancestors_not_containing_block(self):
        for pos in ("fixed", "sticky"):
            with self.subTest(pos=pos):
                html = (
                    f'<p>Lead</p><div style="position:{pos};margin:20px">'
                    '<div style="position:absolute;top:0;left:0">A</div>'
                    '<p>In</p></div>'
                )
                rows = place(html)
                # fixed/sticky は包含ブロックにならず文書全体基準 (0, 0)
                self.assertEqual(at(rows, "A"), (0, 0))

    def test_follows_relative_ancestor_offset(self):
        html = (
            '<div style="position:relative;top:15px;left:25px;height:80px">'
            '<div style="position:absolute;top:5px;left:10px">Child</div>'
            '</div>'
        )
        rows = render(html)
        child = next(r for r in rows if r["text"] == "Child")
        # abs 自身の x=10, y=5 に relative 祖先の left=25, dy=15 が加算される。
        self.assertEqual((child["x"], child["y"], child.get("dy", 0)), (35, 5, 15))


class OffsetAndSizingTests(unittest.TestCase):
    def test_offsets_units_and_negative(self):
        html = (
            '<style>.c{container-type:size;width:200px;height:100px;position:relative}</style>'
            '<div class=c>'
            '<div style="position:absolute;top:50%;left:25%">P</div>'
            '<div style="position:absolute;top:calc(1em + 4px);left:10cqw">C</div>'
            '<div style="position:absolute;top:-6px;left:-4px">N</div>'
            '</div>'
        )
        rows = place(html)
        self.assertEqual(at(rows, "P"), (50, 50))
        self.assertEqual(at(rows, "C"), (20, 20))
        self.assertEqual(at(rows, "N"), (-4, -6))

    def test_both_sides_stretch_and_overconstrained(self):
        # 左右両方指定 + width 未指定 → 引き伸ばし
        html = (
            '<div style="position:relative;width:200px;height:100px">'
            '<div style="position:absolute;left:20px;right:30px;background-color:#ff0000">X</div>'
            '</div>'
        )
        rows = render(html)
        x_row = next(r for r in rows if r["text"] == "X")
        self.assertEqual(x_row["x"], 20)
        # 幅 = 200 - 20 - 30 = 150 → fills 右端 20 + 150 = 170
        self.assertEqual(x_row["fills"][0][:4], [20, 0, 170, 20])

        # 左右両方指定 + width 指定 → left 優先
        html2 = (
            '<div style="position:relative;width:200px;height:100px">'
            '<div style="position:absolute;left:20px;right:30px;width:50px;background-color:#ff0000">X</div>'
            '</div>'
        )
        rows2 = render(html2)
        x_row2 = next(r for r in rows2 if r["text"] == "X")
        self.assertEqual(x_row2["fills"][0][:4], [20, 0, 70, 20])

        # 上下両方指定 + height 未指定 → 引き伸ばし（空要素も含む）
        html3 = (
            '<div style="position:relative;width:200px;height:100px">'
            '<div style="position:absolute;top:10px;bottom:20px;left:0;width:40px;background-color:#00ff00"></div>'
            '</div>'
        )
        rows3 = render(html3)
        fill_row = next(r for r in rows3 if "fills" in r)
        self.assertEqual(fill_row["fills"][0][:4], [0, 10, 40, 80])

        # 上下両方指定 + height 指定 → top 優先
        html4 = (
            '<div style="position:relative;width:200px;height:100px">'
            '<div style="position:absolute;top:10px;bottom:20px;height:30px;background-color:#0000ff">Y</div>'
            '</div>'
        )
        rows4 = render(html4)
        y_row = next(r for r in rows4 if r["text"] == "Y")
        self.assertEqual(y_row["fills"][0][:4], [0, 10, 16, 40])

    def test_all_auto_uses_static_position(self):
        html = '<p>First</p><div style="position:absolute">Auto</div><p>Second</p>'
        rows = place(html)
        # First は y=0 (h=20)。Auto は通常フローの静的開始位置 (0, 20) に置かれ、Second も (0, 20)。
        self.assertEqual(at(rows, "Auto"), (0, 20))
        self.assertEqual(at(rows, "Second"), (0, 20))

    def test_width_natural_and_constraints(self):
        # 幅未指定は内容幅（包含ブロック幅を上限として折り返し）
        html = '<div style="position:relative;width:80px"><div style="position:absolute">' + "a" * 10 + '</div></div>'
        rows = place(html)
        self.assertEqual(rows, [("a" * 5, 0, 0), ("a" * 5, 0, 20)])

        # min-width / max-width / width %
        for css, expected_w in [
            ("width:50%", 100),
            ("min-width:60px", 60),
            ("max-width:16px", 16),
            ("width:calc(5em + 10px)", 90),
        ]:
            with self.subTest(css=css):
                h = (f'<div style="position:relative;width:200px;height:40px">'
                     f'<div style="position:absolute;{css};background-color:#eeeeee">AB</div></div>')
                r = next(row for row in render(h) if row["text"] == "A" or row["text"] == "AB")
                l, _, right, _, _ = r["fills"][0]
                self.assertEqual(right - l, expected_w)

    def test_background_border_and_document_order(self):
        html = (
            '<div style="position:relative;height:60px">'
            '<div style="position:absolute;top:10px;left:15px;padding:4px;'
            'border:2px solid red;background-color:#ffee00;z-index:99">First</div>'
            '<div style="position:absolute;top:10px;left:15px;z-index:1">Second</div>'
            '</div>'
        )
        rows = render(html)
        texts = [r["text"] for r in rows if r["text"]]
        # z-index は未対応で文書順（First が先、Second が後に描画される）
        self.assertEqual(texts, ["First", "Second"])
        first = next(r for r in rows if r["text"] == "First")
        self.assertIn("fills", first)
        self.assertIn("borders", first)
        # padding 4 + border 2 = 6 → テキスト位置は (15+6, 10+6) = (21, 16)
        self.assertEqual((first["x"], first["y"]), (21, 16))
        # 背景・枠線は (15, 10) 起点で配置される
        self.assertEqual(first["fills"][0][:2], [15, 10])
        self.assertEqual(first["borders"][0][:2], [15, 10])


class ScopeAndCascadeTests(unittest.TestCase):
    def test_cascade_important_inline_var_media_supports_container(self):
        cases = [
            ('<style>.a{position:absolute;left:40px}p{position:static}</style><p class=a>X</p><div>Y</div>', 40),
            ('<style>p{position:static}p{position:absolute;left:50px}</style><p>X</p><div>Y</div>', 50),
            ('<style>p{position:absolute;left:60px!important}</style><p style="left:10px">X</p><div>Y</div>', 60),
            ('<style>p{position:absolute;left:60px}</style><p style="left:12px">X</p><div>Y</div>', 12),
            ('<style>:root{--p:absolute;--l:70px}p{position:var(--p);left:var(--l)}</style><p>X</p><div>Y</div>', 70),
            ('<style>@media (min-width:300px){p{position:absolute;left:80px}}</style><p>X</p><div>Y</div>', 80),
            ('<style>@supports (position:absolute){p{position:absolute;left:90px}}</style><p>X</p><div>Y</div>', 90),
            ('<style>.c{container-type:inline-size}@container (width > 300px){p{position:absolute;left:100px}}</style>'
             '<div class=c><p>X</p><div>Y</div></div>', 100),
        ]
        for page, expected_x in cases:
            with self.subTest(expected_x=expected_x):
                rows = place(page)
                self.assertEqual(at(rows, "X")[0], expected_x)
                self.assertEqual(at(rows, "Y"), (0, 0))

    def test_supports_and_container_style(self):
        self.assertIs(supports_matches("(position: absolute)"), True)
        self.assertIs(supports_matches("(position: fixed)"), False)
        self.assertIs(supports_matches("(position: sticky)"), False)
        css = (
            '<style>.c{container-type:inline-size;position:absolute;width:200px}'
            '@container style(position: absolute){p{color:red}}</style>'
        )
        rows = render(css + '<div class=c><p>Match</p></div>')
        self.assertEqual(rows[0]["color"], "#ff0000")

    def test_not_inherited_and_invalid_ignored(self):
        # position と offset は継承しない。
        rows = place('<div style="position:absolute;top:30px;left:40px"><p>A</p><p>B</p></div>')
        self.assertEqual(at(rows, "A"), (40, 30))
        self.assertEqual(at(rows, "B"), (40, 50))
        # 不正値・未知値は宣言だけ無視し、後続の規則・要素を壊さない。
        rows2 = place('<p style="position:bogus;left:bad;top:10px;color:red">A</p><p>B</p>')
        self.assertEqual(at(rows2, "A"), (0, 0))
        self.assertEqual(at(rows2, "B"), (0, 20))
        # fixed/sticky はカスケードで absolute に勝って無視される。
        for pos in ("fixed", "sticky"):
            with self.subTest(pos=pos):
                plain = place('<p>A</p><div>B</div>')
                over = place(f'<style>p{{position:absolute;left:50px}}</style><p style="position:{pos}">A</p><div>B</div>')
                self.assertEqual(over, plain)

    def test_table_inline_html_body_ignored(self):
        # html・body・行内要素・表要素の position:absolute は無視し、既存配置を壊さない。
        plain = place('<table><tr><td>A</td><td>B</td></tr></table><p><span>In</span>Text</p>')
        styled = place(
            '<style>html,body,table,tr,td,span{position:absolute;top:50px;left:50px}</style>'
            '<table><tr><td>A</td><td>B</td></tr></table><p><span>In</span>Text</p>'
        )
        self.assertEqual(styled, plain)

        # セル内のブロック要素の position:absolute はセルの中で配置され、セル高さを押し広げない。
        rows = place(
            '<table><tr><td>'
            '<div style="position:relative"><div style="position:absolute;top:0;right:0">X</div><p>Cell</p></div>'
            '</td></tr><tr><td>Row2</td></tr></table>'
        )
        self.assertEqual(at(rows, "Cell")[1], at(rows, "X")[1])
        self.assertGreater(at(rows, "Row2")[1], at(rows, "Cell")[1])

        # 表のセル内の絶対配置要素が行の下にはみ出しても、表の外に罫線 │ を描かずコピーにも混ぜない。
        overflow_rows = render(
            '<table><tr><td><div style="position:relative">A'
            '<div style="position:absolute;top:30px">B</div></div></td>'
            '<td>C</td></tr></table><p>N</p>'
        )
        self.assertFalse(any(r["text"] == "│" and r["y"] >= 20 for r in overflow_rows))
        self.assertEqual(document_text(overflow_rows), "A│C\nN\nB")

        # 表外に配置されたクリップ済み絶対配置要素にも、表の外の罫線 │ を描かずコピーにも混ぜない。
        clipped_overflow_rows = render(
            '<table><tr><td><div style="position:relative;height:20px">A'
            '<div style="position:absolute;top:30px;bottom:-10px;overflow:hidden">B1<br>B2</div>'
            '</div></td><td>C</td></tr></table><p>N</p>'
        )
        self.assertFalse(any(r["text"] == "│" and r["y"] >= 20 for r in clipped_overflow_rows))
        self.assertEqual(document_text(clipped_overflow_rows), "A│C\nN\nB1\nB2")

    def test_generated_block_absolute(self):
        html = (
            '<style>.b::before{content:"!";display:block;position:absolute;top:0;left:50px}</style>'
            '<div class=b style="position:relative"><p>Text</p></div>'
        )
        rows = place(html)
        self.assertEqual(at(rows, "!"), (50, 0))
        self.assertEqual(at(rows, "Text"), (0, 0))


class HiddenTargetsAndScrollTests(unittest.TestCase):
    def test_hidden_not_absolute_and_targets_consistent(self):
        links, headings, anchors = [], [], {}
        page = (
            '<div style="position:relative;height:60px">'
            '<div style="position:absolute;top:10px;left:120px"><h2 id="h1"><a href="#a">Badge</a></h2></div>'
            '<p><a href="#b">Body</a> text</p>'
            '<div style="position:absolute;display:none"><h2><a href="#c">Gone</a></h2></div>'
            '<div style="position:absolute;visibility:hidden"><a href="#d">Ghost</a></div>'
            '<div style="position:absolute" hidden><a href="#e">Attr</a></div>'
            '</div>'
        )
        for z in (100, 200):
            with self.subTest(zoom=z):
                links.clear()
                headings.clear()
                anchors.clear()
                rows = layout(page.encode(), 320 * z // 100, z,
                              links=links, headings=headings, anchors=anchors)
                self.assertEqual(links, ["#a", "#b"])
                self.assertEqual([h[:2] for h in headings], [["h2", "Badge"]])
                self.assertEqual(headings[0][2], 10 * z // 100)
                self.assertEqual(anchors["h1"], 10 * z // 100)
                self.assertEqual(len(list(find_matches(rows, "Badge"))), 1)
                self.assertEqual(len(list(find_matches(rows, "Body"))), 1)
                self.assertEqual(len(list(find_matches(rows, "Gone"))), 0)
                self.assertEqual(len(list(find_matches(rows, "Ghost"))), 0)
                self.assertEqual(len(list(find_matches(rows, "Attr"))), 0)
                # 絶対配置要素と本文行をまたいで一致させない。
                self.assertEqual(len(list(find_matches(rows, "BadgeBody"))), 0)
                self.assertEqual(len(list(find_matches(rows, "BodyBadge"))), 0)

    def test_copy_line_separate_at_same_y(self):
        rows = render('<div style="position:absolute;top:0;left:100px">Abs</div><p>Body</p>')
        # 同じ y=0 でもコピー時は別行になり、検索もまたがない。
        self.assertEqual(document_text(rows), "Abs\nBody")
        self.assertEqual(len(list(find_matches(rows, "AbsBody"))), 0)

    def test_scroll_height_includes_absolute_overflow(self):
        meta = {}
        render('<p>Top</p><div style="position:absolute;top:250px;height:40px">Low</div>', metadata=meta)
        self.assertGreaterEqual(meta["height"], 290)


class LimitTests(unittest.TestCase):
    def test_absolute_limit(self):
        count = MAX_ABSOLUTES + 4
        page = "".join(f'<div style="position:absolute;top:0;left:{i * 2}px">{i % 10}</div>'
                       for i in range(count)) + '<div style="position:absolute;top:30px;left:50px">Z</div><p>End</p>'
        rows = render(page)
        # 上限 64 個までは絶対配置（y=0, copy_line あり）、超えた分は通常フロー（copy_line なし、left/top によるずらしも無し）。
        self.assertEqual(["copy_line" in r for r in rows],
                         [True] * MAX_ABSOLUTES + [False] * 5 + [False])
        self.assertEqual(rows[MAX_ABSOLUTES]["x"], 0)
        self.assertEqual(rows[MAX_ABSOLUTES]["y"], 0)
        self.assertNotIn("dy", rows[MAX_ABSOLUTES])
        self.assertEqual(rows[MAX_ABSOLUTES + 1]["x"], 0)
        self.assertEqual(rows[MAX_ABSOLUTES + 1]["y"], 20)
        z_row = rows[MAX_ABSOLUTES + 4]
        self.assertEqual(z_row["text"], "Z")
        self.assertEqual((z_row["x"], z_row["y"]), (0, 80))
        self.assertNotIn("dy", z_row)
        self.assertEqual(rows[-1]["text"], "End")
        self.assertEqual(rows[-1]["y"], 100)

    def test_relative_only_does_not_consume_frame_depth(self):
        inner = '<div style="border:2px solid red;padding:10px;background:yellow">X</div><p>Y</p>'
        nested = '<div style="position:relative">' * 8 + inner + '</div>' * 8
        rel_placed = place(nested)
        self.assertEqual(at(rel_placed, "X"), (12, 12))
        self.assertEqual(at(rel_placed, "Y"), (0, 44))
        self.assertEqual(render(nested), render(inner))

    def test_time_within_limit(self):
        items = "".join(f'<div style="position:absolute;top:{i * 3}px;left:{i * 2}px">A{i}</div>'
                        for i in range(MAX_ABSOLUTES))
        page = '<div style="position:relative">' + items + '<p>' + 'a ' * 15000 + '</p></div>'
        self.assertLess(len(page), MAX_BYTES)
        start = time.monotonic()
        rows = layout(page.encode(), 320)
        self.assertLess(time.monotonic() - start, 2)
        self.assertTrue(any(r["text"] == "A0" for r in rows))


class ViewerTests(unittest.TestCase):
    setUp = test_stage6h.FragmentTests.setUp

    def test_zoom_and_targets(self):
        v = self.view
        v.directory, v.fragment, v.copy_status = [], "", Mock()
        v.data = b"""<style>.p{position:relative;height:80px}
            .a{position:absolute;top:12px;right:8px}
            .hide{display:none;position:absolute;top:0;left:0}
            .vis{visibility:hidden;position:absolute;top:0;left:0}</style>
            <div class=p>
              <div class=a><h2><a href="#a">Pop</a></h2></div>
              <p>Main</p><p class=hide>Hide</p><p class=vis>Ghost</p>
            </div>"""
        for zoom in (100, 200):
            with self.subTest(zoom=zoom):
                v.zoom.get.return_value = zoom
                v.width = 320 * zoom // 100
                v.reflow()
                scale = zoom // 100
                pop = next(r for r in v.rows if r["text"] == "Pop")
                # h2 (24px×3文字=72px), right:8px → 320 - 72 - 8 = 240
                self.assertEqual((pop["x"], pop["y"]), (240 * scale, 12 * scale))
                self.assertEqual(document_text(v.rows), "Main\nPop")
                self.assertEqual(len(list(find_matches(v.rows, "Pop"))), 1)
                self.assertEqual(len(list(find_matches(v.rows, "Hide"))), 0)
                self.assertEqual(len(list(find_matches(v.rows, "Ghost"))), 0)
                self.assertEqual([e[0] for e in v.list_entries("見出し")], ["h2  Pop"])
                self.assertEqual([e[0] for e in v.list_entries("リンク")], ["Pop → #a"])
                v.copy_document()
                v.root.clipboard_append.assert_called_with("Main\nPop")


if __name__ == "__main__":
    unittest.main()
