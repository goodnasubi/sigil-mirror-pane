"""段6dm　flex align-content のはみ出し配置（行方向・列方向の折り返し、center・end・space-*・safe / unsafe、gap）。"""

import unittest

from kagami import supports_matches
from test_stage6ck import spots


def row_html(value, n=2, h=100, item_h=80, gap="", total_h=None):
    items = "".join(f'<div style="width:200px;height:{item_h}px;border:2px solid">{"x" if i == 0 else "y"}</div>'
                    for i in range(n))
    return (f'<div style="display:flex;flex-wrap:wrap;width:300px;height:{total_h or h}px;{gap};'
            f'align-content:{value}">{items}</div><p>z</p>')


def col_html(value, n=2, w=100, item_w=80, gap=""):
    items = "".join(f'<div style="width:{item_w}px;height:60px;border:2px solid">{"x" if i == 0 else "y"}</div>'
                    for i in range(n))
    return (f'<div style="display:flex;flex-direction:column;flex-wrap:wrap;width:{w}px;height:100px;{gap};'
            f'align-content:{value}">{items}</div><p>z</p>')


def tops(html):
    return [y for text, _, y in spots(html) if text in ("x", "y")]


def lefts(html):
    return [x for text, x, _ in spots(html) if text in ("x", "y")]


START = [2, 86]
MIDDLE = [-32, 52]
END = [-66, 18]
GROUPS = {
    "flex-start": START, "start": START, "safe center": START, "safe flex-end": START, "safe end": START,
    "space-between": START,
    "center": MIDDLE, "unsafe center": MIDDLE, "space-around": MIDDLE, "space-evenly": MIDDLE,
    "flex-end": END, "end": END, "unsafe flex-end": END, "unsafe end": END,
}


class OverflowTests(unittest.TestCase):
    def test_row_direction(self):
        for value, expect in GROUPS.items():
            with self.subTest(value=value):
                self.assertEqual(tops(row_html(value)), expect)

    def test_column_direction(self):
        for value, expect in GROUPS.items():
            with self.subTest(value=value):
                self.assertEqual(lefts(col_html(value)), expect)

    def test_single_line(self):
        def top(value):
            html = (f'<div style="display:flex;flex-wrap:wrap;width:300px;height:100px;align-content:{value}">'
                    '<div style="width:200px;height:160px;border:2px solid">x</div></div><p>z</p>')
            return tops(html)[0]
        self.assertEqual(top("center"), -30)
        self.assertEqual(top("flex-end"), -62)
        self.assertEqual(top("safe center"), 2)

    def test_fits_unchanged(self):
        base = tops(row_html("flex-start", h=300))
        for value, shift in (("center", 66), ("flex-end", 132), ("safe center", 66), ("unsafe center", 66),
                             ("safe flex-end", 132), ("unsafe flex-end", 132)):
            with self.subTest(value=value):
                self.assertEqual([t - b for t, b in zip(tops(row_html(value, h=300)), base)], [shift, shift])
        exact = [row_html(v, h=168) for v in ("flex-start", "center", "flex-end", "safe center", "space-between")]
        self.assertEqual(len({tuple(tops(h)) for h in exact}), 1)

    def test_gap_keeps_spacing(self):
        base = tops(row_html("flex-start", gap="row-gap:20px"))
        self.assertEqual(base[1] - base[0], 104)
        for value in ("center", "flex-end", "space-around", "unsafe flex-end"):
            with self.subTest(value=value):
                got = tops(row_html(value, gap="row-gap:20px"))
                self.assertEqual(got[1] - got[0], 104)
        self.assertEqual(tops(row_html("safe center", gap="row-gap:20px")), base)
        # 行合計 188（84+20+84）、はみ出し 88。center は -44、end は -88。
        self.assertEqual(tops(row_html("center", gap="row-gap:20px")), [b - 44 for b in base])
        self.assertEqual(tops(row_html("flex-end", gap="row-gap:20px")), [b - 88 for b in base])
        col = lefts(col_html("flex-end", gap="column-gap:20px"))
        self.assertEqual(col[1] - col[0], 104)

    def test_px_equivalence(self):
        # gap を使わず margin で同じ行合計を作った場合と位置が一致する。
        plain = tops(row_html("center", item_h=80, gap="row-gap:20px"))
        items = ('<div style="width:200px;height:80px;border:2px solid;margin-bottom:20px">x</div>'
                 '<div style="width:200px;height:80px;border:2px solid;margin-bottom:0">y</div>')
        alt = tops(f'<div style="display:flex;flex-wrap:wrap;width:300px;height:100px;align-content:center">'
                   f'{items}</div><p>z</p>')
        self.assertEqual(plain, alt)

    def test_following_content_unmoved(self):
        for value in ("flex-start", "center", "flex-end"):
            with self.subTest(value=value):
                ys = [y for text, _, y in spots(row_html(value)) if text == "z"]
                self.assertEqual(len(ys), 1)

    def test_supports(self):
        self.assertTrue(supports_matches("(align-content: safe center)"))
        self.assertTrue(supports_matches("(align-content: unsafe flex-end)"))
        self.assertFalse(supports_matches("(align-content: safe bogus)"))

    def test_invalid_declaration_ignored(self):
        html = ('<div style="display:flex;flex-wrap:wrap;width:300px;height:100px;align-content:safe bogus;'
                'align-content:center"><div style="width:200px;height:80px;border:2px solid">x</div>'
                '<div style="width:200px;height:80px;border:2px solid">y</div></div><p>z</p>')
        self.assertEqual(tops(html), MIDDLE)


class OutOfScopeTests(unittest.TestCase):
    def test_flex_justify_safe_left_right_follows_stage_6dn(self):
        # 段6dnで対応: flex の justify-content: safe right ははみ出すと始端へ寄る（safe left は left と同じ）。
        def x(value):
            html = ('<div style="display:flex;width:300px;justify-content:%s"><div style="border:2px solid;'
                    'min-width:400px;flex-shrink:0">x</div></div><p>z</p>' % value)
            return [a for t, a, _ in spots(html) if t == "x"][0]
        self.assertEqual(x("safe left"), x("left"))
        self.assertEqual(x("safe right"), 2)
        self.assertNotEqual(x("safe right"), x("right"))

    def test_nowrap_align_content_ignored(self):
        html = ('<div style="display:flex;width:300px;height:100px;align-content:flex-end">'
                '<div style="width:200px;height:160px;border:2px solid">x</div></div><p>z</p>')
        base = html.replace("align-content:flex-end", "align-content:flex-start")
        self.assertEqual(tops(html), tops(base))


if __name__ == "__main__":
    unittest.main()
