"""段6bg　position:sticky の bottom / left / right 方向への拡張。"""

import time
import tkinter as tk
import unittest
from types import SimpleNamespace

from kagami import MAX_BYTES, MAX_STICKY, layout, supports_matches
from viewer import (
    Viewer,
    document_text,
    find_matches,
    scroll_draw_x,
    scroll_draw_y,
    sticky_shift_x,
)


def render(html, zoom=100, width=320, **kwargs):
    return layout(html.encode(), width * zoom // 100, zoom, **kwargs)


def row_of(rows, text):
    return next(r for r in rows if r["text"] == text)


def keys(row):
    return {k for k in row if k.startswith("sticky")}


PAGE_BOTTOM = (
    '<p>Lead</p>'
    '<div style="padding:10px">'
    '<p>A</p>'
    '<div style="position:sticky;bottom:12px">Foot</div>'
    '<p>B</p><p>C</p>'
    '</div>'
    '<p>After</p>'
)


class StickyBottomTests(unittest.TestCase):
    def test_bottom_stays_in_flow_and_follows_viewport_bottom(self):
        plain = [(r["text"], r["x"], r["y"]) for r in render(PAGE_BOTTOM.replace("position:sticky;bottom:12px", ""))
                 if r["text"]]
        for z in (1, 2):
            with self.subTest(zoom=z):
                # 表示領域の高さ 40: 粘着の行は表示領域の下端 - 12 に留まり、親の上端より上へは行かない。
                rows = render(PAGE_BOTTOM, 100 * z, viewport_height=40 * z)
                placed = [(r["text"], r["x"], r["y"]) for r in rows if r["text"]]
                if z == 1:
                    self.assertEqual(placed, plain)  # 通常フロー上の位置・後続の配置は変わらない。
                foot = row_of(rows, "Foot")
                self.assertEqual(keys(foot), {"sticky_b"})
                edge, view_limit, max_up = foot["sticky_b"]
                # Foot は y=50、高さ 20 → 下端 70。表示領域の限界は 40 - 12 = 28。親（パディング内側）の上端は 30。
                self.assertEqual((edge, view_limit, max_up), (70 * z, 28 * z, 20 * z))
                self.assertEqual(scroll_draw_y(foot, 0), 30 * z)           # 親の上端で止まる
                self.assertEqual(scroll_draw_y(foot, 20 * z), 30 * z)
                self.assertEqual(scroll_draw_y(foot, 42 * z), 50 * z)      # 通常位置に戻る
                self.assertEqual(scroll_draw_y(foot, 500 * z), 50 * z)     # 通常位置より下には動かない

    def test_bottom_midway_follows_scroll(self):
        rows = render('<div>' + '<p>P</p>' * 10 + '<div style="position:sticky;bottom:10px">Foot</div><p>Q</p></div>',
                      viewport_height=100)
        foot = row_of(rows, "Foot")
        self.assertEqual(foot["y"], 200)
        # 表示領域の下端 - 10 = scroll_y + 90 に下端が揃う（行の高さ 20 → 上端は scroll_y + 70）。
        for scroll in (0, 50, 100):
            self.assertEqual(scroll_draw_y(foot, scroll), scroll + 70)
        self.assertEqual(scroll_draw_y(foot, 140), 200)
        self.assertEqual(scroll_draw_y(foot, 400), 200)

    def test_bottom_at_root_stays_inside_document(self):
        rows = render('<p>Top</p>' * 8 + '<div style="position:sticky;bottom:0">Bar</div><p>End</p>',
                      viewport_height=60)
        bar = row_of(rows, "Bar")
        self.assertEqual(bar["y"], 160)
        self.assertEqual(scroll_draw_y(bar, 0), 40)           # 表示領域の下端に揃う
        self.assertEqual(scroll_draw_y(bar, 100), 100 + 40)
        self.assertEqual(scroll_draw_y(bar, 900), bar["y"])   # 通常位置より下へは行かない

    def test_absolute_descendant_moves_with_bottom_sticky(self):
        html = (
            '<div style="padding:10px"><p>A</p><p>B</p><p>C</p>'
            '<div style="position:sticky;bottom:5px;padding:4px">'
            '<p>Head</p><div style="position:absolute;top:0;right:0">Tag</div></div>'
            '<p>Z</p></div>'
        )
        rows = render(html, viewport_height=60)
        head, tag = row_of(rows, "Head"), row_of(rows, "Tag")
        self.assertEqual(tag["sticky_b"], head["sticky_b"])
        for scroll in (0, 30, 200):
            self.assertEqual(scroll_draw_y(tag, scroll) - tag["y"], scroll_draw_y(head, scroll) - head["y"])

    def test_bottom_base_follows_relative_and_absolute_ancestors(self):
        inner = '<p>A</p><p>B</p><div style="position:sticky;bottom:0">Foot</div><p>C</p>'
        base = row_of(render(f'<div>{inner}</div>', viewport_height=80), "Foot")
        rel = row_of(render(f'<div style="position:relative;top:7px">{inner}</div>', viewport_height=80), "Foot")
        self.assertEqual(rel["sticky_b"][0], base["sticky_b"][0] + 7)
        ab = row_of(render(f'<div style="position:absolute;top:100px;left:0;width:200px">{inner}</div>',
                           viewport_height=80), "Foot")
        self.assertEqual(ab["sticky_b"][0], base["sticky_b"][0] + 100)


PAGE_X = (
    '<div style="padding:0 30px">'
    '<div style="position:sticky;right:200px;width:100px;margin-left:80px">Rgt</div>'
    '<div style="position:sticky;left:5px;width:100px;margin-left:20px">Lft</div>'
    '</div>'
)


class StickyHorizontalTests(unittest.TestCase):
    def test_left_and_right_records_and_shifts(self):
        for z in (1, 2):
            with self.subTest(zoom=z):
                rows = render(PAGE_X, 100 * z)
                lft, rgt = row_of(rows, "Lft"), row_of(rows, "Rgt")
                self.assertEqual(keys(lft), {"sticky_x"})
                self.assertEqual(keys(rgt), {"sticky_x"})
                # 記録の基準は行の x と一致する（自分の余白の内側）。
                self.assertEqual(lft["sticky_x"][:3], ["l", lft["x"], 5 * z])
                self.assertEqual(rgt["sticky_x"][:3], ["r", rgt["x"] + 100 * z, 120 * z])
                # left: 通常位置（50）が基準（5）より右なので、押し込みは起きない。
                self.assertEqual(sticky_shift_x(lft, 0), 0)
                # 水平方向に表示領域の左端が動くと、左端は 左端 + 5 に揃う。親の右端までで止まる。
                self.assertEqual(scroll_draw_x(lft, 100 * z), lft["x"] + 55 * z)
                self.assertEqual(scroll_draw_x(lft, 1000 * z), lft["x"] + lft["sticky_x"][3])
                # right: 右端（x=62 + 幅 100 = 162。左余白は表示上 32 に丸められる）は基準 120 より右 → 左へ戻して 親の左端（30）で止まる。
                self.assertEqual(scroll_draw_x(rgt, 0), 30 * z)
                self.assertEqual(scroll_draw_x(rgt, 100 * z), rgt["x"])    # 右へ動いたら通常位置に戻る
                far = render(PAGE_X.replace("right:200px", "right:3000px"), 100 * z)
                self.assertEqual(scroll_draw_x(row_of(far, "Rgt"), 0), 30 * z)

    def test_top_left_together_and_opposite_directions(self):
        rows = render(
            '<p>x</p><div style="position:sticky;top:5px;left:40px">TL</div>'
            '<div style="position:sticky;top:5px;bottom:5px">TB</div>'
            '<div style="position:sticky;left:5px;right:5px;width:50px">LR</div>'
            '<div style="position:sticky;bottom:5px;right:5px;width:50px">BR</div>'
            + '<p>y</p>' * 6, viewport_height=100)
        self.assertEqual(keys(row_of(rows, "TL")), {"sticky", "sticky_x"})
        # 対向方向を同時に指定したときは top / left を使う（bottom / right は無視）。
        self.assertEqual(keys(row_of(rows, "TB")), {"sticky"})
        lr = row_of(rows, "LR")
        self.assertEqual(keys(lr), {"sticky_x"})
        self.assertEqual(lr["sticky_x"][0], "l")
        self.assertEqual(keys(row_of(rows, "BR")), {"sticky_b", "sticky_x"})
        self.assertEqual(row_of(rows, "BR")["sticky_x"][0], "r")
        # 通常フローの位置は変えない。
        plain = render(
            '<p>x</p><div>TL</div><div>TB</div><div style="width:50px">LR</div><div style="width:50px">BR</div>'
            + '<p>y</p>' * 6, viewport_height=100)
        self.assertEqual([(r["text"], r["x"], r["y"]) for r in rows if r["text"]],
                         [(r["text"], r["x"], r["y"]) for r in plain if r["text"]])

    def test_left_base_follows_relative_and_absolute_ancestors(self):
        inner = '<div style="position:sticky;left:0;width:50px">L</div>'
        base = row_of(render(f'<div>{inner}</div>'), "L")["sticky_x"][1]
        rel = row_of(render(f'<div style="position:relative;left:9px">{inner}</div>'), "L")["sticky_x"][1]
        ab = row_of(render(f'<div style="position:absolute;top:0;left:40px;width:200px">{inner}</div>'), "L")["sticky_x"][1]
        self.assertEqual((rel, ab), (base + 9, base + 40))


class CascadeAndValueTests(unittest.TestCase):
    def test_accepted_values_match_top(self):
        for value in ("12px", "-4px", "2em", "1rem", "5%", "calc(2px + 3px)", "0"):
            for name, key in (("top", "sticky"), ("bottom", "sticky_b"), ("left", "sticky_x"), ("right", "sticky_x")):
                with self.subTest(name=name, value=value):
                    rows = render(f'<p>x</p><div style="position:sticky;{name}:{value};width:50px">E</div><p>y</p>')
                    self.assertIn(key, row_of(rows, "E"))

    def test_resolved_values_for_each_direction(self):
        for z in (1, 2):
            with self.subTest(zoom=z):
                def one(prop, value, extra=""):
                    rows = render(f'<p>x</p><div style="position:sticky;{prop}:{value};{extra}">E</div><p>y</p>',
                                  100 * z, viewport_height=200 * z)
                    return row_of(rows, "E")
                self.assertEqual(one("bottom", "10px")["sticky_b"][1], 190 * z)
                self.assertEqual(one("bottom", "-10px")["sticky_b"][1], 210 * z)
                self.assertEqual(one("bottom", "10%")["sticky_b"][1], 180 * z)       # 表示領域の高さ基準
                self.assertEqual(one("bottom", "calc(2px + 3px)")["sticky_b"][1], 195 * z)
                self.assertEqual(one("left", "10%", "width:50px")["sticky_x"][2], 32 * z)   # 幅 320 の 10%
                self.assertEqual(one("left", "-8px", "width:50px")["sticky_x"][2], -8 * z)
                self.assertEqual(one("right", "10%", "width:50px")["sticky_x"][2], 288 * z)
                self.assertEqual(one("right", "-8px", "width:50px")["sticky_x"][2], 328 * z)

    def test_invalid_and_auto_values_are_ignored_without_breaking_siblings(self):
        html = (
            '<div style="position:sticky;bottom:foo">B</div>'
            '<div style="position:sticky;left:12qq">L</div>'
            '<div style="position:sticky;right:">R</div>'
            '<div style="position:sticky;bottom:auto;left:auto;right:auto">A</div>'
            '<div style="position:sticky;bottom:10px;bottom:bad">Keep</div>'
            '<div style="position:static;bottom:3px;left:3px">S</div>'
            '<p>Next</p>'
        )
        rows = render(html, viewport_height=100)
        for text in ("B", "L", "R", "A", "S"):
            self.assertEqual(keys(row_of(rows, text)), set(), text)
        self.assertEqual(keys(row_of(rows, "Keep")), {"sticky_b"})
        self.assertEqual(row_of(rows, "Keep")["sticky_b"][1], 90)
        self.assertEqual([(r["text"], r["y"]) for r in rows if r["text"]],
                         [("B", 0), ("L", 20), ("R", 40), ("A", 60), ("Keep", 80), ("S", 100), ("Next", 120)])

    def test_cascade_specificity_order_important_and_media(self):
        html = (
            '<style>.a{position:sticky;bottom:30px}#x{bottom:10px}.i{bottom:99px !important}'
            '@media (max-width:400px){.m{bottom:7px}}@media (min-width:900px){.n{bottom:1px}}</style>'
            '<div class="a" id="x">X</div>'
            '<div class="a i" style="bottom:5px">Y</div>'
            '<div class="a">Z</div>'
            '<div class="a m">M</div>'
            '<div class="a n">N</div>'
            '<div class="a" style="bottom:var(--b)">V</div>'
            '<div style="--b:8px"><div class="a" style="bottom:var(--b)">W</div></div>'
        )
        rows = render(html, viewport_height=200)
        limit = {t: row_of(rows, t)["sticky_b"][1] for t in "XYZMNW"}
        self.assertEqual(limit, {"X": 190, "Y": 101, "Z": 170, "M": 193, "N": 170, "W": 192})
        self.assertNotIn("sticky_b", row_of(rows, "V"))   # 未定義の変数は宣言ごと無視
        # position も継承しない: 子孫は粘着しない。
        child = render('<div style="position:sticky;bottom:0"><div>Kid</div></div><p>y</p>')
        self.assertEqual(keys(row_of(child, "Kid")), {"sticky_b"})   # 親の枠内の行は親と一緒に動く
        self.assertEqual(len([r for r in child if r["text"] and keys(r)]), 1)

    def test_supports_and_container_style_match_implementation(self):
        for cond, expected in [
            ("(position: sticky) and (bottom: 10px)", True),
            ("(bottom: 0)", True),
            ("(left: -5px)", True),
            ("(right: 1em)", True),
            ("(left: 10%)", True),
            ("(right: calc(1px + 2px))", True),
            ("(bottom: foo)", False),
            ("(left: 12qq)", False),
            ("(right: 1 2)", False),
            ("(bottom: 10px) and (left: foo)", False),
            ("(bottom: foo) or (right: 3px)", True),
            ("not (left: foo)", True),
        ]:
            with self.subTest(cond=cond):
                self.assertIs(supports_matches(cond), expected)
        css = (
            '<style>'
            '.a{container-type:inline-size;position:sticky;bottom:10px;width:200px}'
            '.b{container-type:inline-size;position:sticky;left:-5px;width:200px}'
            '.c{container-type:inline-size;position:sticky;right:3px;width:200px}'
            '@container style(position: sticky) and style(bottom: 10px){.a p{color:red}}'
            '@container style(left: -5px){.b p{color:blue}}'
            '@container style(right: 3px){.c p{color:green}}'
            '@container style(bottom: 10px){.b p{color:yellow}}'
            '@container style(left: 1px){.a p{color:black}}'
            '</style>'
            '<div class=a><p>A</p></div><div class=b><p>B</p></div><div class=c><p>C</p></div>'
        )
        rows = render(css)
        colors = {r["text"]: r["color"] for r in rows if r["text"]}
        self.assertEqual(colors, {"A": "#ff0000", "B": "#0000ff", "C": "#008000"})
        # 実際の配置と一致する: 条件が真の規則だけが効き、コンテナ自身の行に記録が付く。
        for text, key in (("A", "sticky_b"), ("B", "sticky_x"), ("C", "sticky_x")):
            self.assertIn(key, row_of(rows, text), text)
        bad = render('<style>.a{container-type:inline-size;position:sticky;bottom:10px;width:200px}'
                     '@container style(bottom: foo){.a p{color:red}}'
                     '@container style(bottom: 10px){.a p{color:blue}}</style><div class=a><p>A</p></div>')
        self.assertEqual(row_of(bad, "A")["color"], "#0000ff")        # 不正値の条件は偽
        self.assertIn("sticky_b", row_of(bad, "A"))
        # @supports 内の指定も有効。偽の条件の中は無視。
        sup = ('<style>@supports (bottom: 10px) and (left: 4px){.s{position:sticky;bottom:10px;left:4px;width:50px}}'
               '@supports (bottom: foo){.t{position:sticky;bottom:10px}}</style>'
               '<div class=s>S</div><div class=t>T</div>')
        srows = render(sup, viewport_height=100)
        self.assertEqual(keys(row_of(srows, "S")), {"sticky_b", "sticky_x"})
        self.assertEqual(keys(row_of(srows, "T")), set())


class VisibilityAndTargetsTests(unittest.TestCase):
    PAGE = (
        '<div style="position:sticky;bottom:0;z-index:5"><h3 id="sh"><a href="#s">StickyH</a></h3></div>'
        '<div style="position:sticky;left:0;width:160px"><a href="#l">LeftLink</a></div>'
        '<p><a href="#b">Body</a></p>'
        '<div style="position:sticky;visibility:hidden;bottom:3px;left:3px">Ghost</div>'
        '<div style="position:sticky;display:none;bottom:3px"><a href="#n">Gone</a></div>'
        '<div style="position:sticky;bottom:3px" hidden><a href="#h">Attr</a></div>'
    )

    def test_hidden_not_shown_and_targets_match_unsticky_page(self):
        plain = self.PAGE.replace("position:sticky;", "").replace("bottom:0;", "").replace("left:0;", "")
        for z in (100, 200):
            with self.subTest(zoom=z):
                got, want = [], []
                for page, store in ((self.PAGE, got), (plain, want)):
                    links, headings, anchors = [], [], {}
                    rows = layout(page.encode(), 320 * z // 100, z, links=links, headings=headings,
                                  anchors=anchors, viewport_height=200 * z // 100)
                    store.append((links, [h[:2] for h in headings], document_text(rows),
                                  [len(list(find_matches(rows, q))) for q in ("StickyH", "LeftLink", "Ghost", "Gone", "Attr")]))
                self.assertEqual(got, want)
                self.assertEqual(got[0][0], ["#s", "#l", "#b"])
                self.assertEqual(got[0][3], [1, 1, 0, 0, 0])
                rows = layout(self.PAGE.encode(), 320 * z // 100, z, viewport_height=200 * z // 100)
                self.assertTrue(all(keys(r) == set() for r in rows if r["text"] in ("Body",)))
                self.assertFalse(any(r["text"] == "Ghost" for r in rows))


class LimitTests(unittest.TestCase):
    def test_sticky_limit_is_shared_by_all_directions(self):
        dirs = ("top:0", "bottom:0", "left:0;width:60px", "right:0;width:60px")
        page = "".join(f'<div style="position:sticky;{dirs[i % 4]}">S{i}</div>'
                       for i in range(MAX_STICKY + 4)) + '<p>End</p>'
        rows = render(page, viewport_height=200)
        self.assertEqual([bool(keys(r)) for r in rows],
                         [True] * MAX_STICKY + [False] * 4 + [False])

    def test_time_and_size_within_limit(self):
        dirs = ("top:0", "bottom:0", "left:0;width:60px", "right:0;width:60px")
        page = ("".join(f'<div style="position:sticky;{dirs[i % 4]}">S{i}</div>' for i in range(MAX_STICKY))
                + '<p>' + 'a ' * 15000 + '</p>')
        self.assertLess(len(page), MAX_BYTES)
        start = time.monotonic()
        rows = layout(page.encode(), 320, viewport_height=200)
        self.assertLess(time.monotonic() - start, 2)
        self.assertTrue(any("sticky_b" in r for r in rows))
        self.assertTrue(any("sticky_x" in r for r in rows))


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

    def _text_items(self, text):
        canvas = self.view.canvas
        # 環境によっては 1 文字ずつ別の項目として描かれるので、その場合は先頭の 1 文字で探す。
        texts = [(i, canvas.itemcget(i, "text")) for i in canvas.find_all() if canvas.type(i) == "text"]
        found = [i for i, t in texts if t == text]
        return found or [i for i, t in texts if t == text[0]]

    def test_bottom_sticky_follows_scroll_and_relayouts_on_height_change(self):
        v = self.view
        v.url = "https://example.test/bottom"
        v.width = 320
        v.viewport_height = 120
        v.data = ('<div>' + '<p>P</p>' * 15 + '<div style="position:sticky;bottom:10px">Foot</div>'
                  + '<p>Q</p>' * 10 + '</div>').encode()
        v.reflow()
        self.root.update()
        item = self._text_items("Foot")[0]
        foot = next(r for r in v.rows if r["text"] == "Foot")
        self.assertEqual(foot["y"], 300)
        for target in (0, 100):
            v.scroll_to(target)
            self.root.update()
            top = round(v.canvas.canvasy(0))
            # 下端が表示領域の下端 - 10 に揃う（行の高さ 20 → 上端は 上端 + 高さ - 30）。
            self.assertEqual(round(v.canvas.coords(item)[1]), top + v.viewport_height - 30)
        v.scroll_to(260)
        self.root.update()
        self.assertEqual(round(v.canvas.coords(item)[1]), 300)
        # 表示領域の高さが変わると再配置され、基準も変わる。
        v.resize(SimpleNamespace(width=320, height=200))
        self.root.update()
        foot = next(r for r in v.rows if r["text"] == "Foot")
        self.assertEqual(foot["sticky_b"][1], 200 - 10)

    def test_left_right_sticky_on_canvas_and_zoom(self):
        v = self.view
        v.url = "https://example.test/x"
        v.width = 320
        v.viewport_height = 120
        v.data = ('<div style="margin-left:10px;margin-right:10px">'
                  '<div style="position:sticky;left:50px;width:100px">Lft</div>'
                  '<div style="position:sticky;right:250px;width:100px">Rgt</div></div>').encode()
        v.reflow()
        self.root.update()
        # 水平方向のスクロールは無いので、左端は表示領域の左端 + 50 へ寄る。
        self.assertEqual(round(v.canvas.coords(self._text_items("Lft")[0])[0]), 50)
        # 右端は 幅 - 250 に寄せたいが、親の左端（10）より左へは行かない。
        self.assertEqual(round(v.canvas.coords(self._text_items("Rgt")[0])[0]), 10)
        v.zoom.set(200)
        v.reflow()
        self.root.update()
        lft = next(r for r in v.rows if r["text"] == "Lft")
        self.assertEqual(lft["sticky_x"][1], 20)
        self.assertEqual(round(v.canvas.coords(self._text_items("Lft")[0])[0]), 100)

    def test_link_focus_and_selection_follow_bottom_and_left(self):
        v = self.view
        v.url = "https://example.test/focus"
        v.width = 320
        v.viewport_height = 120
        v.data = ('<div>' + '<p>P</p>' * 15
                  + '<div style="position:sticky;bottom:10px;left:40px;width:80px"><a href="#s">STK</a></div>'
                  + '<p>Q</p>' * 10 + '</div>').encode()
        v.reflow()
        self.root.update()
        v.scroll_to(100)
        self.root.update()
        top = round(v.canvas.canvasy(0))
        v.select_link(0)
        self.root.update()
        focus = v.canvas.find_withtag("link_focus")
        self.assertEqual(len(focus), 1)
        coords = v.canvas.coords(focus[0])
        text_item = self._text_items("STK")[0]
        self.assertEqual(round(coords[1]), round(v.canvas.coords(text_item)[1]))
        self.assertEqual(round(coords[0]), round(v.canvas.coords(text_item)[0]))
        self.assertEqual(round(v.canvas.coords(text_item)[1]), top + v.viewport_height - 30)
        self.assertEqual(round(v.canvas.coords(text_item)[0]), 40)

    def test_selection_and_find_highlight_follow_left_sticky(self):
        v = self.view
        v.url = "https://example.test/sel"
        v.width = 320
        v.viewport_height = 120
        v.data = b'<div style="position:sticky;left:80px;width:100px">ABCDE</div><p>zz</p>'
        v.reflow()
        self.root.update()
        sel = v.selection
        # 画面上の 'A'（x=80）から 'C' の右（x=128）までを選ぶ。移動前の位置（0〜）に吸着してはいけない。
        self.assertEqual(sel.position(80, 5, 0, 0), 0)
        self.assertEqual(sel.position(128, 5, 0, 0), 3)

        def event(x, y):
            return SimpleNamespace(x=x, y=y, state=0, type=tk.EventType.Motion)

        v.press_body(event(80, 5))
        v.drag_body(event(128, 5))
        self.assertEqual(v.selection.selected(), "ABC")
        marks = sorted(round(v.canvas.coords(m)[0]) for m in v.canvas.find_withtag("selection"))
        self.assertEqual(marks[:3], [80, 96, 112])
        # 検索一致の強調も移動後の位置に描く（"CD" は画面上 x=112〜144）。
        v.find_query.set("CD")
        v.matches = None
        v.find(1)
        self.root.update()
        boxes = [v.canvas.coords(m) for m in v.canvas.find_withtag("match")]
        self.assertEqual([(round(b[0]), round(b[2])) for b in boxes], [(112, 144)])


if __name__ == "__main__":
    unittest.main()
