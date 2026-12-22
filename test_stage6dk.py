"""段6dk　flex justify-content のはみ出し配置（center・end・space-*・safe / unsafe、逆向き・列方向）。"""

import unittest

from kagami import supports_matches
from test_stage6ck import outer, spots
from test_stage6dj import LONG, EXPECTED, lines

OVER = "min-width:400px;flex-shrink:0"


def flex(container, css=OVER, height=None):
    size = f";height:{height}px" if height else ""
    return f'<div style="display:flex;width:300px{size};{container}"><div style="border:2px solid;{css}">x</div></div><p>x</p>'


def left(container, css=OVER):
    return outer(flex(container, css))[0]


def top(container, css="min-height:400px;flex-shrink:0;width:50px"):
    return outer(flex(f"flex-direction:{container}" if "flex-direction" not in container and ":" not in container
                      else container, css, 300))[1]


def col(container, css="min-height:400px;flex-shrink:0;width:50px"):
    return outer(flex(f"flex-direction:column;{container}", css, 300))[1]


def colrev(container, css="min-height:400px;flex-shrink:0;width:50px"):
    return outer(flex(f"flex-direction:column-reverse;{container}", css, 300))[1]


ROW = {"flex-start": 0, "start": 0, "safe center": 0, "safe flex-end": 0, "space-between": 0,
       "center": -52, "unsafe center": -52, "space-around": -52, "space-evenly": -52,
       "flex-end": -104, "end": -104, "unsafe flex-end": -104}
REV = {"flex-start": -104, "start": -104, "safe center": -104, "safe flex-end": -104, "space-between": -104,
       "center": -52, "unsafe center": -52, "space-around": -52, "space-evenly": -52,
       "flex-end": 0, "end": 0, "unsafe flex-end": 0}


class RowTests(unittest.TestCase):
    def test_row(self):
        for value, expect in ROW.items():
            with self.subTest(value=value):
                self.assertEqual(left(f"justify-content:{value}"), expect)

    def test_row_reverse(self):
        for value, expect in REV.items():
            with self.subTest(value=value):
                self.assertEqual(left(f"flex-direction:row-reverse;justify-content:{value}"), expect)

    def test_whole_rect(self):
        self.assertEqual(outer(flex("justify-content:center"))[::2], [-52, 352])


class ColumnTests(unittest.TestCase):
    def test_column(self):
        for value, expect in (("center", -52), ("flex-end", -104), ("safe center", 0), ("safe flex-end", 0),
                              ("unsafe center", -52), ("space-between", 0), ("space-around", -52), ("flex-start", 0)):
            with self.subTest(value=value):
                self.assertEqual(col(f"justify-content:{value}"), expect)

    def test_column_reverse(self):
        for value, expect in (("flex-start", -104), ("safe center", -104), ("safe flex-end", -104), ("center", -52),
                              ("unsafe center", -52), ("flex-end", 0), ("space-between", -104), ("space-evenly", -52)):
            with self.subTest(value=value):
                self.assertEqual(colrev(f"justify-content:{value}"), expect)


class FitsTests(unittest.TestCase):
    def test_fitting_is_unchanged(self):
        small = "width:100px"
        for value, expect in (("center", 98), ("flex-end", 196), ("safe center", 98), ("unsafe flex-end", 196),
                              ("safe flex-end", 196), ("flex-start", 0), ("space-between", 0)):
            with self.subTest(value=value):
                self.assertEqual(left(f"justify-content:{value}", small), expect)
        self.assertEqual(left("flex-direction:row-reverse;justify-content:flex-start", small), 196)
        self.assertEqual(left("flex-direction:row-reverse;justify-content:safe flex-end", small), 0)
        self.assertEqual(outer(flex("flex-direction:column;justify-content:center", "height:100px;width:50px", 300))[1], 98)
        self.assertEqual(outer(flex("flex-direction:column-reverse;justify-content:flex-start", "height:100px;width:50px", 300))[1], 196)

    def test_exact_fit_does_not_move(self):
        exact = "width:296px"
        for value in ("center", "flex-end", "safe center", "space-around", "space-evenly"):
            with self.subTest(value=value):
                self.assertEqual(left(f"justify-content:{value}", exact), 0 if value != "x" else 0)


class EquivalenceTests(unittest.TestCase):
    def test_px_equivalence(self):
        for css in ("min-width:400px;flex-shrink:0", "width:400px;flex-shrink:0",
                    "width:max-content;min-width:400px;flex-shrink:0", "width:25em;max-width:400px;flex-shrink:0"):
            for value, expect in (("center", -52), ("flex-end", -104), ("safe center", 0)):
                with self.subTest(css=css, value=value):
                    self.assertEqual(left(f"justify-content:{value}", css), expect)

    def test_text_wrapping_and_height_do_not_depend_on_position(self):
        def view(value):
            html = flex(f"justify-content:{value}", "min-width:200px;flex-shrink:0", None).replace(">x</div></div>", f">{LONG}</div></div>", 1)
            return lines(html), outer(html)[3]
        base = view("flex-start")
        for value in ("center", "flex-end", "safe center"):
            with self.subTest(value=value):
                self.assertEqual(view(value)[1], base[1])
                self.assertEqual(len(view(value)[0]), len(base[0]))


def multi(container, gap=10):
    items = "".join(f'<div style="border:2px solid;min-width:200px;flex-shrink:0">{n}</div>' for n in "AB")
    html = f'<div style="display:flex;width:300px;gap:{gap}px;{container}">{items}</div><p>x</p>'
    return [x for text, x, _ in spots(html) if text in ("A", "B")]


class MultiItemTests(unittest.TestCase):
    def test_gap_and_order(self):
        # 外寸 204px ×2 + gap 10px = 418px。はみ出しは 118px。
        base = multi("justify-content:flex-start")
        d = base[1] - base[0]
        self.assertEqual(d, 214)
        for value, shift in (("center", -59), ("space-around", -59), ("space-evenly", -59), ("flex-end", -118),
                             ("space-between", 0), ("safe center", 0), ("safe flex-end", 0), ("unsafe center", -59)):
            with self.subTest(value=value):
                got = multi(f"justify-content:{value}")
                self.assertEqual([g - b for g, b in zip(got, base)], [shift, shift])
                self.assertEqual(got[1] - got[0], d)

    def test_reverse_order(self):
        got = multi("flex-direction:row-reverse;justify-content:flex-start")
        self.assertEqual(got[0] - got[1], 214)
        self.assertEqual(got[0], multi("justify-content:flex-start")[0] + 96)


class SupportsAndScopeTests(unittest.TestCase):
    def test_supports(self):
        self.assertTrue(supports_matches("(justify-content: safe center)"))
        self.assertFalse(supports_matches("(justify-content: safe)"))
        self.assertFalse(supports_matches("(justify-content: center safe)"))

    def test_invalid_declaration_keeps_previous(self):
        self.assertEqual(left("justify-content:center;justify-content:safe"), -52)

    def test_grid_justify_content_overflow_follows_stage_6dl(self):
        def grid(value):
            html = (f'<div style="display:grid;width:300px;grid-template-columns:400px;justify-content:{value}">'
                    '<div style="border:2px solid">x</div></div><p>x</p>')
            return outer(html)[0]
        # 段6dl で期待値を差し替え: grid の justify-content もはみ出し配置が宣言どおりになった。
        for value, expect in (("start", 0), ("center", -50), ("end", -100), ("safe center", 0), ("unsafe center", -50)):
            with self.subTest(value=value):
                self.assertEqual(grid(value), expect)

    def test_cross_axis_follows_stage_6do(self):
        # 段6do: 交差軸のはみ出しも宣言どおり（center は両側へはみ出す）。
        html = flex("align-items:center", "width:100px;height:400px", 300)
        self.assertEqual(outer(html)[1], -52)


if __name__ == "__main__":
    unittest.main()
