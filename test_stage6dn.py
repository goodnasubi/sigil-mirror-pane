"""段6dn　flex justify-content: safe left / safe right の safe 固有の始端寄せ（行方向・row-reverse、はみ出し時）。"""

import unittest

from kagami import supports_matches
from test_stage6ck import outer, spots
from test_stage6dj import LONG, lines

OVER = "min-width:400px;flex-shrink:0"


def flex(container, css=OVER):
    return f'<div style="display:flex;width:300px;{container}"><div style="border:2px solid;{css}">x</div></div><p>z</p>'


def left(container, css=OVER):
    return outer(flex(container, css))[0]


class RowTests(unittest.TestCase):
    def test_row_overflow(self):
        # 外寸404px・コンテナ300px。safe right は始端（左）へ寄り、right / unsafe right は終端側へはみ出す。
        for value, expect in (("left", 0), ("safe left", 0), ("unsafe left", 0), ("safe right", 0),
                              ("right", -104), ("unsafe right", -104)):
            with self.subTest(value=value):
                self.assertEqual(left(f"justify-content:{value}"), expect)

    def test_row_reverse_overflow(self):
        # row-reverse では始端が右。safe left は始端（右寄せ）相当の左-104、left / unsafe left は左0。
        for value, expect in (("safe left", -104), ("safe right", -104), ("right", -104), ("unsafe right", -104),
                              ("left", 0), ("unsafe left", 0)):
            with self.subTest(value=value):
                self.assertEqual(left(f"flex-direction:row-reverse;justify-content:{value}"), expect)

    def test_fits_unchanged(self):
        for reverse in ("", "flex-direction:row-reverse;"):
            for value, expect in (("left", 0), ("safe left", 0), ("unsafe left", 0),
                                  ("right", 196), ("safe right", 196), ("unsafe right", 196)):
                with self.subTest(reverse=reverse, value=value):
                    self.assertEqual(left(f"{reverse}justify-content:{value}", "width:100px"), expect)

    def test_exact_fit_does_not_move(self):
        for value in ("left", "right", "safe left", "safe right"):
            with self.subTest(value=value):
                self.assertEqual(left(f"justify-content:{value}", "width:296px"), 0)


class MultiItemTests(unittest.TestCase):
    def multi(self, container, gap=10):
        items = "".join(f'<div style="border:2px solid;min-width:200px;flex-shrink:0">{n}</div>' for n in "AB")
        html = f'<div style="display:flex;width:300px;gap:{gap}px;{container}">{items}</div><p>z</p>'
        return [x for text, x, _ in spots(html) if text in ("A", "B")]

    def test_gap_and_spacing(self):
        # 外寸204px×2 + gap10px = 418px。はみ出し118px。
        base = self.multi("justify-content:left")
        self.assertEqual(self.multi("justify-content:safe right"), base)
        right = self.multi("justify-content:right")
        self.assertEqual([b - r for b, r in zip(base, right)], [118, 118])
        self.assertEqual(base[1] - base[0], right[1] - right[0])


class EquivalenceTests(unittest.TestCase):
    def test_px_equivalence(self):
        for css in ("min-width:400px;flex-shrink:0", "width:400px;flex-shrink:0",
                    "width:25em;max-width:400px;flex-shrink:0"):
            for value, expect in (("safe right", 0), ("right", -104), ("safe left", 0)):
                with self.subTest(css=css, value=value):
                    self.assertEqual(left(f"justify-content:{value}", css), expect)

    def test_text_wrapping_and_height_do_not_depend_on_position(self):
        def view(value):
            html = flex(f"justify-content:{value}", "min-width:200px;flex-shrink:0").replace(
                ">x</div></div>", f">{LONG}</div></div>", 1)
            return lines(html), outer(html)[3]
        base = view("left")
        for value in ("right", "safe right", "safe left"):
            with self.subTest(value=value):
                self.assertEqual(view(value)[1], base[1])
                self.assertEqual(len(view(value)[0]), len(base[0]))


class SupportsTests(unittest.TestCase):
    def test_supports(self):
        self.assertTrue(supports_matches("(justify-content: safe right)"))
        self.assertTrue(supports_matches("(justify-content: safe left)"))
        self.assertFalse(supports_matches("(justify-content: safe bogus)"))

    def test_invalid_declaration_ignored(self):
        self.assertEqual(left("justify-content:safe right;justify-content:safe bogus"), 0)
        self.assertEqual(left("justify-content:right;justify-content:safe bogus"), -104)


class OutOfScopeTests(unittest.TestCase):
    def test_column_direction_left_right_unchanged(self):
        # 列方向（主軸が縦）の left / right は現行どおり効かない。
        def top(value):
            html = (f'<div style="display:flex;flex-direction:column;width:300px;height:300px;'
                    f'justify-content:{value}"><div style="width:50px;min-height:400px;flex-shrink:0;'
                    'border:2px solid">x</div></div><p>z</p>')
            return outer(html)[1]
        for value in ("left", "right", "safe left", "safe right"):
            with self.subTest(value=value):
                self.assertEqual(top(value), top("flex-start"))

    def test_grid_safe_right_unchanged(self):
        # grid 側は段6dlのまま（safe right は始端へ寄る）。
        html = ('<div style="display:grid;width:300px;grid-template-columns:400px;justify-content:safe right">'
                '<div style="border:2px solid">x</div></div><p>z</p>')
        self.assertEqual(outer(html)[0], 0)


if __name__ == "__main__":
    unittest.main()
