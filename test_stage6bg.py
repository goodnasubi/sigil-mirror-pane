"""段6bg　position:sticky の bottom / left / right 方向への拡張。"""

import time
import tkinter as tk
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

import test_stage6h
from kagami import MAX_BYTES, MAX_STICKY, layout, supports_matches
from viewer import (
    Viewer,
    document_text,
    find_matches,
    scroll_draw_x,
    scroll_draw_y,
)


def render(html, zoom=100, width=320, **kwargs):
    return layout(html.encode(), width * zoom // 100, zoom, **kwargs)


def place(html, zoom=100, width=320, **kwargs):
    return [(r["text"], r["x"], r["y"]) for r in render(html, zoom, width, **kwargs) if r["text"]]


class StickyDirectionTests(unittest.TestCase):
    def test_sticky_bottom_in_flow_and_clamped_within_parent_box(self):
        html = (
            '<p>Lead</p>'
            '<div style="padding:10px">'
            '<p>A</p><p>B</p><p>C</p><p>D</p>'
            '<div style="position:sticky;bottom:12px">Foot</div>'
            '</div>'
            '<p>After</p>'
        )
        plain = place(html.replace("position:sticky;bottom:12px", ""))
        for z in (1, 2):
            with self.subTest(zoom=z):
                vh = 100 * z
                rows = render(html, 100 * z, viewport_height=vh)
                if z == 1:
                    self.assertEqual([(r["text"], r["x"], r["y"]) for r in rows if r["text"]], plain)
                foot = next(r for r in rows if r["text"] == "Foot")
                self.assertIn("sticky", foot)
                # Lead(20) + padding-top(10) + A..D(80) = 110 が Foot の通常上端、下端は 130。
                # 親ボックス上端は 30 → 上方向の移動上限 max_up = 110 - 30 = 80。
                # vh=100, bottom=12 → 粘着下端目標 = scroll_y + 88、よって上端目標 = scroll_y + 68。
                self.assertEqual(foot["y"], 110 * z)
                # scroll_y = 0: 目標上端 68（shift = -42）→ 親上端(30)の内側なので 68 に粘着。
                self.assertEqual(scroll_draw_y(foot, 0), 68 * z)
                # scroll_y = 20: 目標上端 88（shift = -22）。
                self.assertEqual(scroll_draw_y(foot, 20 * z), 88 * z)
                # scroll_y = 50: 目標上端 118 > 通常 110 → 通常位置 110 に戻る。
                self.assertEqual(scroll_draw_y(foot, 50 * z), 110 * z)

        # 親上端で止まる（クランプ）確認: vh=60, bottom=10 → 目標上端 = 30、さらに上には行かない。
        rows_small = render(html, viewport_height=40)
        foot_small = next(r for r in rows_small if r["text"] == "Foot")
        # 目標上端 = 40 - 12 - 20 = 8 だが、親ボックス上端 30 で止まる。
        self.assertEqual(scroll_draw_y(foot_small, 0), 30)

    def test_sticky_bottom_at_root_clamped_to_document_top(self):
        html = '<p>P</p>' * 8 + '<div style="position:sticky;bottom:10px">Bar</div>'
        rows = render(html, viewport_height=100)
        bar = next(r for r in rows if r["text"] == "Bar")
        # 通常位置 y = 160, 下端 180, root cb_top = 0 → max_up = 160。
        self.assertEqual(bar["y"], 160)
        self.assertEqual(scroll_draw_y(bar, 0), 70)
        self.assertEqual(scroll_draw_y(bar, 90), 160)
        # 極めて小さい viewport_height=10, bottom=10 でも文書上端 0 より上へ行かない。
        rows_tiny = render(html, viewport_height=10)
        bar_tiny = next(r for r in rows_tiny if r["text"] == "Bar")
        self.assertEqual(scroll_draw_y(bar_tiny, 0), 0)

    def test_sticky_left_in_flow_and_clamped_within_parent_box(self):
        html = (
            '<div style="padding:10px;width:300px">'
            '<div style="position:sticky;left:40px;width:80px">Left</div>'
            '</div>'
        )
        plain = place(html.replace("position:sticky;left:40px;", ""))
        for z in (1, 2):
            with self.subTest(zoom=z):
                rows = render(html, 100 * z, width=320, viewport_height=200 * z)
                if z == 1:
                    self.assertEqual([(r["text"], r["x"], r["y"]) for r in rows if r["text"]], plain)
                left_row = next(r for r in rows if r["text"] == "Left")
                # 親コンテンツ領域 [10, 310]、粘着要素 [10, 90] → max_right = 220。
                self.assertEqual(left_row["x"], 10 * z)
                # scroll_x = 0: left:40 → x = 40
                self.assertEqual(scroll_draw_x(left_row, 0), 40 * z)
                # scroll_x = 100: x = 140
                self.assertEqual(scroll_draw_x(left_row, 100 * z), 140 * z)
                # scroll_x = 300: 親右端 310 に収まるよう x = 230 で止まる。
                self.assertEqual(scroll_draw_x(left_row, 300 * z), 230 * z)

    def test_sticky_right_in_flow_and_clamped_within_parent_box(self):
        html = (
            '<div style="padding:10px;width:300px">'
            '<div style="float:right;position:sticky;right:60px;width:80px">Right</div>'
            '<p>Body</p>'
            '</div>'
        )
        plain = place(html.replace("position:sticky;right:60px;", ""))
        for z in (1, 2):
            with self.subTest(zoom=z):
                rows = render(html, 100 * z, width=320, viewport_height=200 * z)
                if z == 1:
                    self.assertEqual([(r["text"], r["x"], r["y"]) for r in rows if r["text"]], plain)
                right_row = next(r for r in rows if r["text"] == "Right")
                # 親コンテンツ領域 [10, 310]、float:right 幅80 → [230, 310]、max_left = 220。
                # viewport_width = 320, right = 60 → 目標右端 = scroll_x + 260、目標左端 = scroll_x + 180。
                self.assertEqual(right_row["x"], 230 * z)
                self.assertEqual(scroll_draw_x(right_row, 0), 180 * z)
                # scroll_x = 60: 目標左端 240 > 通常 230 → 通常位置 230 に戻る。
                self.assertEqual(scroll_draw_x(right_row, 60 * z), 230 * z)

        # right が大きい場合は親左端 10 で止まる。
        html_clamp = (
            '<div style="padding:10px;width:300px">'
            '<div style="float:right;position:sticky;right:300px;width:80px">Clamp</div>'
            '<p>Body</p>'
            '</div>'
        )
        clamp_row = next(r for r in render(html_clamp, width=320) if r["text"] == "Clamp")
        self.assertEqual(scroll_draw_x(clamp_row, 0), 10)

    def test_sticky_multi_direction_orthogonal(self):
        html = (
            '<div style="padding:10px;width:300px">'
            '<div style="position:sticky;top:15px;left:50px;width:80px">TL</div>'
            '<p>A</p><p>B</p><p>C</p>'
            '</div>'
        )
        rows = render(html, width=320, viewport_height=200)
        tl = next(r for r in rows if r["text"] == "TL")
        # y: base=10, top=15, max_down=60。x: base=10, left=50, max_right=220。
        self.assertEqual(scroll_draw_y(tl, 0), 15)
        self.assertEqual(scroll_draw_y(tl, 30), 45)
        self.assertEqual(scroll_draw_y(tl, 100), 70)
        self.assertEqual(scroll_draw_x(tl, 0), 50)
        self.assertEqual(scroll_draw_x(tl, 80), 130)
        self.assertEqual(scroll_draw_x(tl, 300), 230)

    def test_sticky_opposing_directions_priority(self):
        # top + bottom: 余裕がある場合は上端でも下端でも粘着し、過拘束時は top 優先。
        html_tb = (
            '<div style="padding:10px">'
            '<p>1</p><p>2</p><p>3</p><p>4</p>'
            '<div style="position:sticky;top:10px;bottom:10px">Mid</div>'
            '<p>5</p><p>6</p><p>7</p><p>8</p>'
            '</div>'
        )
        # Mid は y=90..110、親は 10..190 → max_up=80, max_down=80。
        rows = render(html_tb, viewport_height=80)
        mid = next(r for r in rows if r["text"] == "Mid")
        # scroll_y=0: viewport [0, 80], bottom 目標 y=50 → 下端粘着で 50。
        self.assertEqual(scroll_draw_y(mid, 0), 50)
        # scroll_y=60: viewport [60, 140], 内側 [70, 130] に Mid [90, 110] が収まる → 通常位置 90。
        self.assertEqual(scroll_draw_y(mid, 60), 90)
        # scroll_y=120: viewport [120, 200], top 目標 y=130 → 上端粘着で 130。
        self.assertEqual(scroll_draw_y(mid, 120), 130)
        # 過拘束（vh=30, top=10, bottom=10 → 内側高さ 10 < 要素高さ 20）時は top 優先。
        rows_over = render(html_tb, viewport_height=30)
        mid_over = next(r for r in rows_over if r["text"] == "Mid")
        # scroll_y=90: top 目標 y=100、bottom 目標 y=90 → top が勝ち 100。
        self.assertEqual(scroll_draw_y(mid_over, 90), 100)

        # left + right: 過拘束時は left 優先。
        html_lr = (
            '<div style="padding:10px;width:300px">'
            '<div style="float:left;width:100px">F</div>'
            '<div style="float:left;position:sticky;left:40px;right:200px;width:80px">LR</div>'
            '</div>'
        )
        # viewport_width=320, left=40, right=200 → 内側幅 80。LR は x=110..190。
        # scroll_x=100: left 目標 x=140, right 目標右端 220 (x=140)。
        # さらに right:250px にして過拘束（内側幅 30 < 80）にすると left が勝つ。
        html_lr_over = html_lr.replace("right:200px", "right:250px")
        lr = next(r for r in render(html_lr_over, width=320) if r["text"] == "LR")
        # scroll_x=100: left 目標 x=140、right 目標 x=90 → left 優先で 140。
        self.assertEqual(scroll_draw_x(lr, 100), 140)

    def test_sticky_percent_calc_negative_and_top_compatibility(self):
        # 既存 top 単独は互換リスト [base, top_px, max_shift] を維持。
        top_only = next(
            r for r in render('<div style="position:sticky;top:10px">T</div><p>A</p>')
            if r["text"] == "T"
        )
        self.assertIsInstance(top_only["sticky"], list)
        self.assertEqual(top_only["sticky"], [0, 10, 20])

        # %・calc()・負の値（bottom は viewport_height 基準、left/right は viewport_width 基準）。
        html = (
            '<p>1</p><p>2</p><p>3</p><p>4</p><p>5</p>'
            '<div style="position:sticky;bottom:10%;left:calc(25% - 10px);width:80px">PC</div>'
        )
        rows = render(html, width=320, viewport_height=200)
        pc = next(r for r in rows if r["text"] == "PC")
        # bottom: 10% of 200 = 20 → 目標下端 180、目標上端 160。通常 y=100 なので scroll_y=0 では通常位置 100。
        self.assertEqual(scroll_draw_y(pc, 0), 100)
        # left: 25% of 320 - 10 = 70。
        self.assertEqual(scroll_draw_x(pc, 0), 70)

        # 負の bottom (-10px): viewport 下端より 10px 下に粘着。
        html_neg = '<p>1</p><p>2</p><p>3</p><p>4</p><p>5</p><div style="position:sticky;bottom:-10px">N</div>'
        neg = next(r for r in render(html_neg, viewport_height=60) if r["text"] == "N")
        # vh=60, bottom=-10 → 目標下端 70、目標上端 50。通常 y=100 → scroll_y=0 で 50。
        self.assertEqual(scroll_draw_y(neg, 0), 50)

    def test_sticky_with_absolute_child_and_relative_or_absolute_ancestor(self):
        # sticky (bottom + left) 内の absolute 子孫が一緒に追従する。
        html = (
            '<div style="padding:10px;width:300px">'
            '<p>A</p><p>B</p><p>C</p><p>D</p>'
            '<div style="position:sticky;bottom:10px;left:40px;width:120px;padding:4px">'
            '<p>Head</p>'
            '<div style="position:absolute;top:0;right:0">Tag</div>'
            '</div>'
            '</div>'
        )
        rows = render(html, width=320, viewport_height=80)
        head = next(r for r in rows if r["text"] == "Head")
        tag = next(r for r in rows if r["text"] == "Tag")
        self.assertEqual(tag["sticky"], head["sticky"])
        self.assertEqual(scroll_draw_y(tag, 0) - tag["y"], scroll_draw_y(head, 0) - head["y"])
        self.assertEqual(scroll_draw_x(tag, 0) - tag["x"], scroll_draw_x(head, 0) - head["x"])

        # position:relative 親の移動が sticky の基準座標に反映される。
        html_rel = (
            '<div style="position:relative;top:20px;left:30px;width:200px">'
            '<p>1</p><p>2</p>'
            '<div style="position:sticky;bottom:10px;left:50px;width:60px">R</div>'
            '</div>'
        )
        rel = next(r for r in render(html_rel, width=320, viewport_height=50) if r["text"] == "R")
        # 元の sticky 位置: x=0, y=40 → relative(+30, +20) で x=30, y=60。
        # bottom:10, vh=50 → 目標上端 20、max_up=40 → 60 - 40 = 20。
        self.assertEqual(scroll_draw_y(rel, 0), 20)
        # left:50 → x=50。
        self.assertEqual(scroll_draw_x(rel, 0), 50)


class CascadeSupportsAndInvalidTests(unittest.TestCase):
    def test_invalid_values_ignored_without_breaking_following(self):
        html = (
            '<p>1</p><p>2</p><p>3</p>'
            '<div style="position:sticky;bottom:10px;bottom:10;bottom:foo;left:25px;left:bad;width:100px;color:red">Keep</div>'
            '<p>Next</p>'
        )
        rows = render(html, width=320, viewport_height=50)
        keep = next(r for r in rows if r["text"] == "Keep")
        self.assertEqual(keep["color"], "#ff0000")
        self.assertEqual(scroll_draw_y(keep, 0), 20)
        self.assertEqual(scroll_draw_x(keep, 0), 25)
        self.assertTrue(any(r["text"] == "Next" for r in rows))

    def test_cascade_specificity_important_var_media_supports_container(self):
        # @supports
        for cond, expected in [
            ("(position: sticky)", True),
            ("(bottom: 10px)", True),
            ("(left: 20%)", True),
            ("(right: calc(10px + 5%))", True),
            ("(bottom: auto)", True),
            ("(bottom: var(--b))", True),
            ("(bottom: foo)", False),
            ("(left: 10)", False),
            ("(display: flex)", False),
            ("(display: grid)", False),
        ]:
            with self.subTest(cond=cond):
                self.assertIs(supports_matches(cond), expected)

        # カスケード・詳細度・!important・var()・@media・@container style()・非継承
        css = (
            '<style>'
            ':root{--b:12px;--l:30px}'
            '.box{container-type:inline-size;position:sticky;bottom:4px;left:10px;width:200px}'
            'div.box{bottom:var(--b)}'
            '@media (min-width:300px){.box{left:var(--l)!important}}'
            '@container style(position: sticky) and style(bottom: 12px) and style(left: 30px){p{color:blue}}'
            '.child{container-type:inline-size}'
            '@container style(bottom: 12px){span{color:red}}'
            '</style>'
            '<p>1</p><p>2</p><p>3</p>'
            '<div class=box style="left:5px"><p>In</p><div class=child><span>NoInherit</span></div></div>'
        )
        rows = render(css, width=320, viewport_height=60)
        by_text = {r["text"]: r for r in rows if r["text"]}
        self.assertEqual(by_text["In"]["color"], "#0000ff")
        # bottom は継承しないため .child の @container style(bottom: 12px) は偽。
        self.assertNotEqual(by_text["NoInherit"]["color"], "#ff0000")
        self.assertEqual(scroll_draw_x(by_text["In"], 0), 30)


class HiddenSearchAndLimitTests(unittest.TestCase):
    def test_hidden_targets_search_copy_and_links(self):
        links, headings, anchors = [], [], {}
        page = (
            '<p>Lead</p><p>Mid</p>'
            '<div style="position:sticky;bottom:8px;left:20px;width:240px">'
            '<h2 id="sh"><a href="#s">StickyB</a></h2></div>'
            '<div style="position:sticky;bottom:0;display:none"><a href="#n">Gone</a></div>'
            '<div style="position:sticky;left:10px;visibility:hidden"><a href="#v">Ghost</a></div>'
            '<div style="position:sticky;right:10px" hidden><a href="#h">Attr</a></div>'
        )
        for z in (100, 200):
            with self.subTest(zoom=z):
                links.clear()
                headings.clear()
                anchors.clear()
                rows = layout(page.encode(), 320 * z // 100, z,
                              links=links, headings=headings, anchors=anchors,
                              viewport_height=60 * z // 100)
                self.assertEqual(links, ["#s"])
                self.assertEqual([h[:2] for h in headings], [["h2", "StickyB"]])
                self.assertIn("sh", anchors)
                self.assertEqual(len(list(find_matches(rows, "StickyB"))), 1)
                self.assertEqual(len(list(find_matches(rows, "Gone"))), 0)
                self.assertEqual(len(list(find_matches(rows, "Ghost"))), 0)
                self.assertEqual(len(list(find_matches(rows, "Attr"))), 0)
                self.assertEqual(document_text(rows), "Lead\nMid\nStickyB")

    def test_max_sticky_limit_shared_across_all_directions_and_time_limit(self):
        dirs = ("top:0", "bottom:0", "left:0", "right:0")
        page = "".join(
            f'<div style="position:sticky;{dirs[i % 4]};width:80px">S{i}</div>'
            for i in range(MAX_STICKY + 4)
        ) + '<p>End</p>'
        rows = render(page, width=320, viewport_height=200)
        self.assertEqual(["sticky" in r for r in rows],
                         [True] * MAX_STICKY + [False] * 4 + [False])

        # 64 KiB 未満・配置 2 秒以内。
        heavy = "".join(
            f'<div style="position:sticky;{dirs[i % 4]};width:80px">S{i}</div>'
            for i in range(MAX_STICKY)
        ) + '<p>' + 'a ' * 15000 + '</p>'
        self.assertLess(len(heavy), MAX_BYTES)
        start = time.monotonic()
        hrows = layout(heavy.encode(), 320, viewport_height=200)
        self.assertLess(time.monotonic() - start, 2)
        self.assertTrue(any("sticky" in r for r in hrows))


class ViewerCanvasStickyDirTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        self.root.geometry("360x260")
        self.view = Viewer(self.root)
        self.root.update()
        self.addCleanup(self.root.destroy)

    def _text_items(self, ch):
        canvas = self.view.canvas
        return [i for i in canvas.find_all()
                if canvas.type(i) == "text" and canvas.itemcget(i, "text") == ch]

    def test_bottom_and_left_sticky_canvas_draw_scroll_link_focus_and_selection(self):
        v = self.view
        v.url = "https://example.test/sticky6bg"
        v.width = 320
        v.viewport_height = 120
        v.data = (
            '<div style="padding:10px;width:300px">'
            + '<p>Body</p>' * 10
            + '<div style="position:sticky;bottom:10px;left:40px;width:120px;z-index:5">'
            + '<a href="#f">BAR</a></div>'
            + '</div>'
            + '<p>Tail</p>' * 5
        ).encode()
        v.reflow()
        self.root.update()

        # 初回描画時 (scroll_y=0): bottom:10px (vh=120 → y=90), left:40px (x=40) に配置される。
        # "Body" にも "B" があるため "R" で特定する。
        r_item = self._text_items("R")[0]
        # "BAR" は幅16×3: B=40, A=56, R=72, y=90。
        self.assertEqual(round(v.canvas.coords(r_item)[0]), 72)
        self.assertEqual(round(v.canvas.coords(r_item)[1]), 90)

        # 下へスクロール (scroll_y=60): 目標 y = 60 + 90 = 150 に追従。
        v.scroll_to(60)
        self.root.update()
        top_y = round(v.canvas.canvasy(0))
        self.assertEqual(round(v.canvas.coords(r_item)[1]), top_y + 90)

        # リンクフォーカス枠が left:40px・bottom:10px の視覚位置に一致する。
        v.select_link(1)
        self.root.update()
        focus_items = v.canvas.find_withtag("link_focus")
        self.assertEqual(len(focus_items), 1)
        fx1, fy1, _, _ = v.canvas.coords(focus_items[0])
        self.assertEqual((round(fx1), round(fy1)), (40, top_y + 90))

        # ドラッグ選択が視覚位置 (x=40, y=90) で "BAR" を選択できる。
        v.press_body(SimpleNamespace(x=40, y=92))
        v.drag_body(SimpleNamespace(x=88, y=92, type=tk.EventType.Motion))
        self.root.update()
        self.assertEqual(v.selection.selected(), "BAR")
        sel_items = v.canvas.find_withtag("selection")
        self.assertEqual(len(sel_items), 3)
        sx1, sy1, _, _ = v.canvas.coords(sel_items[0])
        self.assertEqual((round(sx1), round(sy1)), (40, top_y + 90))

        # 拡大率 200% でも追従する。
        v.zoom.set(200)
        v.width = 640
        v.reflow()
        self.root.update()
        r_item2 = self._text_items("R")[0]
        # zoom=200%: left=80, R は +64 = 144。vh=120, bottom=20, 行高=40 → y = 120 - 20 - 40 = 60。
        self.assertEqual(round(v.canvas.coords(r_item2)[0]), 144)
        self.assertEqual(round(v.canvas.coords(r_item2)[1]), 60)


class MockViewerStickyDirTests(unittest.TestCase):
    setUp = test_stage6h.FragmentTests.setUp

    def test_list_entries_and_copy_with_sticky_dirs(self):
        v = self.view
        v.directory, v.fragment, v.copy_status = [], "", Mock()
        v.data = (
            b'<p>Intro</p>'
            b'<div style="position:sticky;bottom:8px;right:12px;width:240px">'
            b'<h2><a href="#x">StickDir</a></h2></div>'
        )
        for zoom in (100, 200):
            with self.subTest(zoom=zoom):
                v.zoom.get.return_value = zoom
                v.width = 320 * zoom // 100
                v.reflow()
                self.assertEqual(document_text(v.rows), "Intro\nStickDir")
                self.assertEqual([e[0] for e in v.list_entries("見出し")], ["h2  StickDir"])
                self.assertEqual([e[0] for e in v.list_entries("リンク")], ["StickDir → #x"])


if __name__ == "__main__":
    unittest.main()
