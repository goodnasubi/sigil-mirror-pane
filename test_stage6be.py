"""段6be　position:fixed/sticky の一部と z-index 対応。"""

import time
import tkinter as tk
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

import test_stage6h
from kagami import (
    DEFAULT_VIEWPORT_HEIGHT,
    MAX_BYTES,
    MAX_FIXED,
    MAX_STICKY,
    layout,
    supports_matches,
)
from viewer import Viewer, document_text, find_matches, scroll_draw_y


def render(html, zoom=100, width=320, **kwargs):
    return layout(html.encode(), width * zoom // 100, zoom, **kwargs)


def place(html, zoom=100, width=320, **kwargs):
    return [(r["text"], r["x"], r["y"]) for r in render(html, zoom, width, **kwargs) if r["text"]]


def at(rows, text):
    return next((x, y) for t, x, y in rows if t == text)


class ZIndexTests(unittest.TestCase):
    def test_z_index_values_negative_auto_and_static_ignored(self):
        html = (
            '<div style="position:static;z-index:99">Static</div>'
            '<div style="position:relative;z-index:-5">Neg</div>'
            '<div style="position:relative;z-index:auto">Auto</div>'
            '<div style="position:relative;z-index:0">Zero</div>'
            '<div style="position:absolute;top:0;left:0;z-index:10">Abs</div>'
            '<div style="position:fixed;top:0;left:0;z-index:20">Fix</div>'
            '<div style="position:sticky;top:0;z-index:15">Stk</div>'
        )
        rows = render(html)
        by_text = {r["text"]: r for r in rows if r["text"]}
        # static の z-index は無視、auto は既定（キーなし）。
        self.assertNotIn("z", by_text["Static"])
        self.assertNotIn("z", by_text["Auto"])
        self.assertEqual(by_text["Neg"]["z"], -5)
        self.assertEqual(by_text["Zero"]["z"], 0)
        self.assertEqual(by_text["Abs"]["z"], 10)
        self.assertEqual(by_text["Fix"]["z"], 20)
        self.assertEqual(by_text["Stk"]["z"], 15)
        # 文書順（検索・コピー順）は z-index で変わらない。
        self.assertEqual([r["text"] for r in rows if r["text"]],
                         ["Static", "Neg", "Auto", "Zero", "Abs", "Fix", "Stk"])

    def test_z_index_generated_block_and_descendant(self):
        html = (
            '<style>.g::before{content:"G";display:block;position:relative;z-index:7}</style>'
            '<div class=g style="position:relative;z-index:3"><p>Inner</p></div>'
        )
        rows = render(html)
        by_text = {r["text"]: r for r in rows if r["text"]}
        self.assertEqual(by_text["G"]["z"], 7)
        self.assertEqual(by_text["Inner"]["z"], 3)

    def test_z_index_invalid_and_not_inherited(self):
        # 不正値（小数・単位付き・未知語）は宣言だけ無視し、後続の宣言・要素を壊さない。
        html = (
            '<div style="position:relative;z-index:5;z-index:1.5;z-index:10px;z-index:top;color:red">Keep</div>'
            '<div style="position:relative;z-index:calc(3 + 4)">Calc</div>'
            '<div style="position:relative;z-index:2"><div style="position:relative">Child</div></div>'
        )
        rows = render(html)
        by_text = {r["text"]: r for r in rows if r["text"]}
        self.assertEqual(by_text["Keep"]["z"], 5)
        self.assertEqual(by_text["Keep"]["color"], "#ff0000")
        self.assertEqual(by_text["Calc"]["z"], 7)
        # 親の層 z=2 に含まれるが、z-index プロパティ自体は @container style() 等へ継承しない。
        self.assertEqual(by_text["Child"]["z"], 2)
        css = (
            '<style>.p{container-type:inline-size;position:relative;z-index:5}'
            '.c{container-type:inline-size}'
            '@container style(z-index: 5){span{color:red}}</style>'
            '<div class=p><div class=c><p><span>No</span></p></div></div>'
        )
        rows2 = render(css)
        self.assertNotEqual(rows2[0]["color"], "#ff0000")


class FixedPositionTests(unittest.TestCase):
    def test_fixed_out_of_flow_and_viewport_offsets(self):
        plain_doc = "<p>Before</p><p>After</p>"
        fixed_doc = (
            '<p>Before</p>'
            '<div style="position:fixed;top:10px;left:20px">TL</div>'
            '<div style="position:fixed;bottom:15px;right:10px">BR</div>'
            '<p>After</p>'
        )
        for z in (1, 2):
            with self.subTest(zoom=z):
                vh = 200 * z
                plain = place(plain_doc, 100 * z, viewport_height=vh)
                meta = {}
                rows = render(fixed_doc, 100 * z, viewport_height=vh, metadata=meta)
                placed = [(r["text"], r["x"], r["y"]) for r in rows if r["text"]]
                self.assertEqual(at(placed, "Before"), at(plain, "Before"))
                self.assertEqual(at(placed, "After"), at(plain, "After"))
                # TL: (20, 10)
                self.assertEqual(at(placed, "TL"), (20 * z, 10 * z))
                # BR: w=32, h=20 → x = 320 - 32 - 10 = 278, y = 200 - 20 - 15 = 165
                self.assertEqual(at(placed, "BR"), (278 * z, 165 * z))
                # 固定要素は文書高さ・スクロール範囲に含めない。
                plain_meta = {}
                render(plain_doc, 100 * z, viewport_height=vh, metadata=plain_meta)
                self.assertEqual(meta["height"], plain_meta["height"])
                # fixed フラグとスクロール追従座標。
                tl_row = next(r for r in rows if r["text"] == "TL")
                self.assertTrue(tl_row.get("fixed"))
                self.assertEqual(scroll_draw_y(tl_row, 0), 10 * z)
                self.assertEqual(scroll_draw_y(tl_row, 150 * z), 160 * z)

    def test_fixed_stretch_all_auto_and_ignores_float_clear(self):
        html = (
            '<div style="float:left;height:60px">F</div>'
            '<div style="position:fixed;float:right;clear:both;top:10px;bottom:20px;left:30px;right:40px;'
            'background-color:#ffee00">S</div>'
            '<div style="position:fixed">Auto</div>'
            '<p>Body</p>'
        )
        rows = render(html, viewport_height=200)
        s = next(r for r in rows if r["text"] == "S")
        l, t, r_x, b, _ = s["fills"][0]
        # 幅 = 320 - 30 - 40 = 250, 高さ = 200 - 10 - 20 = 170
        self.assertEqual((l, t, r_x - l, b - t), (30, 10, 250, 170))
        # 全 auto は通常フローの静的開始位置、float/clear は無視される。
        body = next(r for r in rows if r["text"] == "Body")
        self.assertEqual((body["x"], body["y"]), (16, 0))
        auto = next(r for r in rows if r["text"] == "Auto")
        self.assertTrue(auto.get("fixed"))
        self.assertEqual((auto["x"], auto["y"]), (0, 0))

    def test_fixed_not_shifted_by_relative_ancestor_and_is_cb_for_absolute(self):
        html = (
            '<div style="position:relative;top:50px;left:60px">'
            '<div style="position:fixed;top:10px;left:20px;width:100px;height:80px;padding:5px">'
            '<div style="position:absolute;bottom:4px;right:6px">In</div>'
            '</div>'
            '<p>Rel</p>'
            '</div>'
        )
        rows = render(html, viewport_height=300)
        in_row = next(r for r in rows if r["text"] == "In")
        # fixed は relative 祖先でずらされず (20, 10)、パディングボックス幅=110・高さ=90
        # In (w=32, h=20) → x = 20 + 110 - 32 - 6 = 92, y = 10 + 90 - 20 - 4 = 76
        self.assertEqual((in_row["x"], in_row["y"]), (92, 76))
        self.assertTrue(in_row.get("fixed"))
        self.assertEqual(scroll_draw_y(in_row, 100), 176)

    def test_fixed_default_viewport_height_scales_with_zoom(self):
        html = '<div style="position:fixed;bottom:10px;left:0">B</div>'
        for z in (1, 2):
            with self.subTest(zoom=z):
                rows = render(html, 100 * z)
                b = next(r for r in rows if r["text"] == "B")
                expected_y = (DEFAULT_VIEWPORT_HEIGHT - 20 - 10) * z
                self.assertEqual(b["y"], expected_y)


class StickyPositionTests(unittest.TestCase):
    def test_sticky_in_flow_and_clamped_within_parent_box(self):
        html = (
            '<p>Lead</p>'
            '<div style="padding:10px">'
            '<div style="position:sticky;top:12px">Stick</div>'
            '<p>A</p><p>B</p><p>C</p><p>D</p>'
            '</div>'
            '<p>After</p>'
        )
        plain = place(html.replace("position:sticky;top:12px", ""))
        for z in (1, 2):
            with self.subTest(zoom=z):
                rows = render(html, 100 * z, viewport_height=200 * z)
                placed = [(r["text"], r["x"], r["y"]) for r in rows if r["text"]]
                # 通常フロー上の位置は非粘着時と一致。
                if z == 1:
                    self.assertEqual(placed, plain)
                stk = next(r for r in rows if r["text"] == "Stick")
                self.assertIn("sticky", stk)
                base, top_px, max_shift = stk["sticky"]
                # Lead(20) + padding-top(10) = 30 が Stick の基準位置、top=12、後続 A..D(4行=80) が余地。
                self.assertEqual((base, top_px, max_shift), (30 * z, 12 * z, 80 * z))
                # scroll_y = 0 → 通常位置 (30)
                self.assertEqual(scroll_draw_y(stk, 0), 30 * z)
                # scroll_y = 50 → 50 + 12 = 62 に留まる
                self.assertEqual(scroll_draw_y(stk, 50 * z), 62 * z)
                # scroll_y = 200 → 親ボックス下端で止まる (30 + 80 = 110)
                self.assertEqual(scroll_draw_y(stk, 200 * z), 110 * z)

    def test_sticky_at_root_clamped_to_document_height(self):
        html = '<p>Top</p><div style="position:sticky;top:0">Bar</div>' + '<p>Line</p>' * 5
        meta = {}
        rows = render(html, viewport_height=200, metadata=meta)
        bar = next(r for r in rows if r["text"] == "Bar")
        base, top_px, max_shift = bar["sticky"]
        self.assertEqual((base, top_px), (20, 0))
        self.assertEqual(max_shift, meta["height"] - 40)
        self.assertEqual(scroll_draw_y(bar, 50), 50)
        self.assertEqual(scroll_draw_y(bar, 500), meta["height"] - 20)

    def test_sticky_is_containing_block_for_absolute_and_moves_together(self):
        html = (
            '<div style="padding:10px">'
            '<div style="position:sticky;top:5px;padding:4px">'
            '<p>Head</p>'
            '<div style="position:absolute;top:0;right:0">Tag</div>'
            '</div>'
            '<p>Body1</p><p>Body2</p>'
            '</div>'
        )
        rows = render(html, viewport_height=200)
        head = next(r for r in rows if r["text"] == "Head")
        tag = next(r for r in rows if r["text"] == "Tag")
        # Tag は sticky のパディングボックス基準（top=10, right=310 → x=310-48=262）。
        self.assertEqual((tag["x"], tag["y"]), (262, 10))
        self.assertEqual(tag["sticky"], head["sticky"])
        self.assertEqual(scroll_draw_y(tag, 30) - tag["y"], scroll_draw_y(head, 30) - head["y"])


class CascadeSupportsAndScopeTests(unittest.TestCase):
    def test_supports_and_container_style(self):
        for cond, expected in [
            ("(position: fixed)", True),
            ("(position: sticky)", True),
            ("(z-index: 10)", True),
            ("(z-index: -3)", True),
            ("(z-index: auto)", True),
            ("(z-index: var(--z))", True),
            ("(z-index: calc(1 + 2))", True),
            ("(z-index: 1.5)", False),
            ("(z-index: 10px)", False),
            ("(display: flex)", True),
            ("(display: table)", False),
            ("(display: grid)", True),
            ("(display: inline-table)", False),
        ]:
            with self.subTest(cond=cond):
                self.assertIs(supports_matches(cond), expected)

        css = (
            '<style>'
            '.f{container-type:inline-size;position:fixed;z-index:12;width:200px}'
            '.s{container-type:inline-size;position:sticky;z-index:-2;width:200px}'
            '@container style(position: fixed) and style(z-index: 12){p{color:red}}'
            '@container style(position: sticky) and style(z-index: -2){p{color:blue}}'
            '</style>'
            '<div class=f><p>F</p></div><div class=s><p>S</p></div>'
        )
        rows = render(css)
        by_text = {r["text"]: r for r in rows if r["text"]}
        self.assertEqual(by_text["F"]["color"], "#ff0000")
        self.assertEqual(by_text["S"]["color"], "#0000ff")

    def test_cascade_important_inline_var_media(self):
        cases = [
            ('<style>.a{position:fixed;left:40px;z-index:9}p{position:static;z-index:1}</style><p class=a>X</p>', 40, 9),
            ('<style>p{position:fixed;left:60px!important;z-index:8!important}</style>'
             '<p style="left:10px;z-index:2">X</p>', 60, 8),
            ('<style>p{position:fixed;left:60px;z-index:8}</style><p style="left:12px;z-index:3">X</p>', 12, 3),
            ('<style>:root{--p:fixed;--l:70px;--z:11}p{position:var(--p);left:var(--l);z-index:var(--z)}</style>'
             '<p>X</p>', 70, 11),
            ('<style>@media (min-width:300px){p{position:fixed;left:80px;z-index:4}}</style><p>X</p>', 80, 4),
        ]
        for html, expected_x, expected_z in cases:
            with self.subTest(expected_x=expected_x):
                row = next(r for r in render(html) if r["text"] == "X")
                self.assertTrue(row.get("fixed"))
                self.assertEqual(row["x"], expected_x)
                self.assertEqual(row["z"], expected_z)

    def test_table_inline_html_body_and_flex_grid_ignored(self):
        plain = place('<table><tr><td>A</td><td>B</td></tr></table><p><span>In</span>Text</p>')
        styled = place(
            '<style>html,body,table,tr,td,span{position:fixed;top:50px;left:50px;z-index:9}</style>'
            '<table><tr><td>A</td><td>B</td></tr></table><p><span>In</span>Text</p>'
        )
        self.assertEqual(styled, plain)
        # inline-table は未対応で無視される（flex は段6bh、grid は段6bi、inline-grid は段6bk、inline-flex は段6bm で対応）。
        self.assertEqual(
            place('<div style="display:inline-table"><p>A</p><p>B</p></div>'),
            place('<div><p>A</p><p>B</p></div>'),
        )
        # セル内のブロック要素の fixed は表罫線 │ を増やさずセル高さも広げない。
        trows = render(
            '<table><tr><td>A<div style="position:fixed;top:40px;left:5px">Fix</div></td>'
            '<td>B</td></tr></table><p>Next</p>',
            viewport_height=200,
        )
        self.assertFalse(any(r["text"] == "│" and r["y"] >= 20 for r in trows))
        self.assertEqual(document_text(trows), "A│B\nNext\nFix")

    def test_hidden_targets_search_and_copy(self):
        links, headings, anchors = [], [], {}
        page = (
            '<div style="position:fixed;top:5px;left:10px;z-index:10"><h2 id="fh"><a href="#f">FixedH</a></h2></div>'
            '<div style="position:sticky;top:0;z-index:5"><h3 id="sh"><a href="#s">StickyH</a></h3></div>'
            '<p><a href="#b">Body</a></p>'
            '<div style="position:fixed;display:none;z-index:99"><h2><a href="#n">Gone</a></h2></div>'
            '<div style="position:sticky;visibility:hidden;z-index:99"><a href="#v">Ghost</a></div>'
            '<div style="position:fixed;z-index:99" hidden><a href="#h">Attr</a></div>'
        )
        for z in (100, 200):
            with self.subTest(zoom=z):
                links.clear()
                headings.clear()
                anchors.clear()
                rows = layout(page.encode(), 320 * z // 100, z,
                              links=links, headings=headings, anchors=anchors,
                              viewport_height=200 * z // 100)
                self.assertEqual(links, ["#f", "#s", "#b"])
                self.assertEqual([h[:2] for h in headings], [["h2", "FixedH"], ["h3", "StickyH"]])
                self.assertEqual(anchors["fh"], 5 * z // 100)
                self.assertEqual(len(list(find_matches(rows, "FixedH"))), 1)
                self.assertEqual(len(list(find_matches(rows, "StickyH"))), 1)
                self.assertEqual(len(list(find_matches(rows, "Gone"))), 0)
                self.assertEqual(len(list(find_matches(rows, "Ghost"))), 0)
                self.assertEqual(len(list(find_matches(rows, "Attr"))), 0)
                self.assertEqual(len(list(find_matches(rows, "FixedHStickyH"))), 0)


class LimitTests(unittest.TestCase):
    def test_fixed_and_sticky_limits(self):
        fixed_page = "".join(
            f'<div style="position:fixed;top:0;left:{i * 2}px">{i % 10}</div>'
            for i in range(MAX_FIXED + 3)
        ) + '<p>End</p>'
        frows = render(fixed_page, viewport_height=200)
        self.assertEqual([bool(r.get("fixed")) for r in frows],
                         [True] * MAX_FIXED + [False] * 3 + [False])
        # 上限超過分は通常フロー。
        self.assertEqual((frows[MAX_FIXED]["x"], frows[MAX_FIXED]["y"]), (0, 0))
        self.assertEqual((frows[MAX_FIXED + 1]["x"], frows[MAX_FIXED + 1]["y"]), (0, 20))

        sticky_page = "".join(
            f'<div style="position:sticky;top:0">S{i}</div>'
            for i in range(MAX_STICKY + 3)
        ) + '<p>End</p>'
        srows = render(sticky_page, viewport_height=200)
        self.assertEqual(["sticky" in r for r in srows],
                         [True] * MAX_STICKY + [False] * 3 + [False])

    def test_time_within_limit(self):
        fixed = "".join(f'<div style="position:fixed;top:{i * 2}px;z-index:{i}">F{i}</div>'
                        for i in range(MAX_FIXED))
        sticky = "".join(f'<div style="position:sticky;top:0;z-index:{i}">S{i}</div>'
                         for i in range(MAX_STICKY))
        page = fixed + sticky + '<p>' + 'a ' * 15000 + '</p>'
        self.assertLess(len(page), MAX_BYTES)
        start = time.monotonic()
        rows = layout(page.encode(), 320, viewport_height=200)
        self.assertLess(time.monotonic() - start, 2)
        self.assertTrue(any(r.get("fixed") for r in rows))
        self.assertTrue(any("sticky" in r for r in rows))


class ViewerCanvasTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        self.root.geometry("360x260")
        self.view = Viewer(self.root)
        self.root.update()
        self.addCleanup(self.root.destroy)

    def _text_items(self, prefix):
        canvas = self.view.canvas
        return [i for i in canvas.find_all()
                if canvas.type(i) == "text" and canvas.itemcget(i, "text") == prefix]

    def test_z_index_paint_order_on_canvas(self):
        v = self.view
        v.url = "https://example.test/z"
        v.width = 320
        v.viewport_height = 200
        v.data = (
            b'<div style="position:absolute;top:10px;left:10px;background-color:#ff0000;z-index:10">H</div>'
            b'<div style="position:absolute;top:10px;left:10px;background-color:#00ff00;z-index:-1">L</div>'
            b'<div style="position:absolute;top:10px;left:10px;background-color:#0000ff">N</div>'
            b'<div style="position:absolute;top:10px;left:10px;background-color:#ffff00;z-index:10">T</div>'
        )
        v.reflow()
        self.root.update()
        order = list(v.canvas.find_all())
        idx_l = order.index(self._text_items("L")[0])
        idx_n = order.index(self._text_items("N")[0])
        idx_h = order.index(self._text_items("H")[0])
        idx_t = order.index(self._text_items("T")[0])
        # z=-1 (L) < z=0/auto (N) < z=10 先出 (H) < z=10 後出 (T)
        self.assertTrue(idx_l < idx_n < idx_h < idx_t)
        # z=10 の背景も z=0 の文字 (N) より上に描かれる。
        bg_h = [i for i in order if v.canvas.type(i) == "rectangle"
                and v.canvas.itemcget(i, "fill") == "#ff0000"][0]
        self.assertGreater(order.index(bg_h), idx_n)

    def test_fixed_and_sticky_scroll_tab_history_resize_zoom(self):
        v = self.view
        v.width = 320
        v.viewport_height = 120
        page1 = (
            '<div style="position:fixed;top:6px;right:8px;z-index:5">X</div>'
            '<div style="padding:10px">'
            '<div style="position:sticky;top:4px">S</div>'
            + '<p>P</p>' * 20
            + '</div>'
            + '<p>Tail</p>' * 10
        ).encode()
        page2 = b'<div style="position:fixed;top:2px;left:4px">Q</div>' + b'<p>Other</p>' * 20
        v.url = "https://example.test/1"
        v.data = page1
        v.reflow()
        self.root.update()

        # スクロール追従（fixed はビューポート上端+6、sticky は上端+4に留まる）。
        v.scroll_to(80)
        self.root.update()
        top_y = round(v.canvas.canvasy(0))
        self.assertGreater(top_y, 0)
        fx_item = self._text_items("X")[0]
        sk_item = self._text_items("S")[0]
        self.assertEqual(round(v.canvas.coords(fx_item)[1]), top_y + 6)
        self.assertEqual(round(v.canvas.coords(sk_item)[1]), top_y + 4)

        # 履歴移動（別文書へ移って戻る）で固定要素とスクロール位置が追従する。
        v.remember()
        v.url = "https://example.test/2"
        v.data = page2
        v.reflow()
        self.root.update()
        self.assertTrue(self._text_items("Q"))
        v.back()
        self.root.update()
        back_top = round(v.canvas.canvasy(0))
        self.assertEqual(round(v.canvas.coords(self._text_items("X")[0])[1]), back_top + 6)

        # タブ切り替えと幅変更・拡大率200%で追従する。
        v.new_tab()
        v.url = "https://example.test/2"
        v.data = page2
        v.reflow()
        self.root.update()
        v.switch_tab(0)
        self.root.update()
        tab_top = round(v.canvas.canvasy(0))
        self.assertEqual(round(v.canvas.coords(self._text_items("X")[0])[1]), tab_top + 6)

        # 幅変更で right:8px の固定要素が再配置される。
        v.resize(SimpleNamespace(width=400, height=120))
        self.root.update()
        fx_row = next(r for r in v.rows if r["text"] == "X")
        self.assertEqual(fx_row["x"], 400 - 16 - 8)

        # 拡大率 200% で追従する。
        v.zoom.set(200)
        v.reflow()
        self.root.update()
        fx_row2 = next(r for r in v.rows if r["text"] == "X")
        self.assertEqual((fx_row2["x"], fx_row2["y"]), (400 - 32 - 16, 12))

    def test_fixed_and_sticky_link_focus_and_selection_follow_scroll(self):
        v = self.view
        v.url = "https://example.test/focus"
        v.width = 320
        v.viewport_height = 120
        v.data = (
            '<div style="position:fixed;top:6px;left:10px;z-index:10"><a href="#f">NAV</a></div>'
            '<div style="padding:30px 0 0 0">'
            '<div style="position:sticky;top:26px;z-index:5"><a href="#s">STK</a></div>'
            + '<p>Body</p>' * 25
            + '</div>'
        ).encode()
        v.reflow()
        self.root.update()

        # 下へスクロールした状態で固定リンクを Tab 選択する。
        v.scroll_to(100)
        self.root.update()
        top_y = round(v.canvas.canvasy(0))
        self.assertGreater(top_y, 0)

        v.select_link(1)
        self.root.update()
        # 固定リンク選択で意図しないスクロールが起きないこと。
        self.assertEqual(round(v.canvas.canvasy(0)), top_y)
        focus_items = v.canvas.find_withtag("link_focus")
        self.assertEqual(len(focus_items), 1)
        self.assertEqual(round(v.canvas.coords(focus_items[0])[1]), top_y + 6)

        # 次のリンク（粘着要素内）もスクロール後の視覚座標にフォーカス枠が一致する。
        v.select_link(1)
        self.root.update()
        self.assertEqual(round(v.canvas.canvasy(0)), top_y)
        focus_items = v.canvas.find_withtag("link_focus")
        self.assertEqual(round(v.canvas.coords(focus_items[0])[1]), top_y + 26)

        # フォーカスしたまま更にスクロールすると、フォーカス枠も追従する。
        v.scroll_to(140)
        self.root.update()
        top_y2 = round(v.canvas.canvasy(0))
        self.assertGreater(top_y2, top_y)
        focus_items = v.canvas.find_withtag("link_focus")
        self.assertEqual(round(v.canvas.coords(focus_items[0])[1]), top_y2 + 26)

        # スクロール後の固定要素上でドラッグ選択すると、視覚位置どおりに選択・反転矩形・キャレットが追従する。
        v.press_body(SimpleNamespace(x=10, y=10))
        v.drag_body(SimpleNamespace(x=58, y=10, type=tk.EventType.Motion))
        self.root.update()
        self.assertEqual(v.selection.selected(), "NAV")
        sel_items = v.canvas.find_withtag("selection")
        self.assertEqual(len(sel_items), 3)
        self.assertEqual(round(v.canvas.coords(sel_items[0])[1]), top_y2 + 6)
        caret_items = v.canvas.find_withtag("caret")
        self.assertEqual(round(v.canvas.coords(caret_items[0])[1]), top_y2 + 6)

        # 選択したまま更にスクロールすると反転矩形・キャレットも固定要素に追従する。
        v.scroll_to(180)
        self.root.update()
        top_y3 = round(v.canvas.canvasy(0))
        self.assertGreater(top_y3, top_y2)
        self.assertEqual(round(v.canvas.coords(v.canvas.find_withtag("selection")[0])[1]), top_y3 + 6)
        self.assertEqual(round(v.canvas.coords(v.canvas.find_withtag("caret")[0])[1]), top_y3 + 6)


class MockViewerTests(unittest.TestCase):
    setUp = test_stage6h.FragmentTests.setUp

    def test_targets_and_copy_with_fixed_sticky_zindex(self):
        v = self.view
        v.directory, v.fragment, v.copy_status = [], "", Mock()
        v.data = (
            b'<div style="position:fixed;top:4px;left:8px;z-index:10"><h2><a href="#a">Fix</a></h2></div>'
            b'<div style="position:sticky;top:0;z-index:5"><p><a href="#b">Stk</a></p></div>'
            b'<p>Main</p>'
        )
        for zoom in (100, 200):
            with self.subTest(zoom=zoom):
                v.zoom.get.return_value = zoom
                v.width = 320 * zoom // 100
                v.reflow()
                self.assertEqual(document_text(v.rows), "Stk\nFix\nMain")
                self.assertEqual([e[0] for e in v.list_entries("見出し")], ["h2  Fix"])
                self.assertEqual([e[0] for e in v.list_entries("リンク")], ["Fix → #a", "Stk → #b"])


if __name__ == "__main__":
    unittest.main()
