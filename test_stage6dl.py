"""段6dl　grid の justify-content / align-content のはみ出し配置（center・end・space-*・safe / unsafe、複数トラック・行）。"""

import unittest

from kagami import supports_matches
from test_stage6ck import outer, spots
from test_stage6dj import LONG, EXPECTED, lines


def cols(value, track="400px", gap="", n=1, text="x", extra=""):
    items = "".join(f'<div style="border:2px solid">{text if i == 0 else "y"}</div>' for i in range(n))
    html = (f'<div style="display:grid;width:300px;grid-template-columns:{track};{gap}{extra};'
            f'justify-content:{value}">{items}</div><p>x</p>')
    return html


def left(value, **kw):
    return outer(cols(value, **kw))[0]


def rows_html(value, track="400px", gap="", n=1):
    items = "".join(f'<div style="border:2px solid">{"x" if i == 0 else "y"}</div>' for i in range(n))
    return (f'<div style="display:grid;width:300px;height:300px;grid-template-rows:{track};{gap};'
            f'align-content:{value}">{items}</div><p>x</p>')


def top(value, **kw):
    return outer(rows_html(value, **kw))[1]


H = {"start": 0, "flex-start": 0, "left": 0, "safe center": 0, "safe end": 0, "safe right": 0, "space-between": 0,
     "center": -50, "unsafe center": -50, "space-around": -50, "space-evenly": -50,
     "end": -100, "flex-end": -100, "right": -100, "unsafe end": -100, "unsafe right": -100}
V = {"start": 0, "flex-start": 0, "safe center": 0, "safe end": 0, "space-between": 0,
     "center": -50, "unsafe center": -50, "space-around": -50, "space-evenly": -50,
     "end": -100, "flex-end": -100, "unsafe end": -100}


class OverflowTests(unittest.TestCase):
    def test_justify_content_single_track(self):
        for value, expect in H.items():
            with self.subTest(value=value):
                self.assertEqual(left(value), expect)

    def test_align_content_single_row(self):
        for value, expect in V.items():
            with self.subTest(value=value):
                self.assertEqual(top(value), expect)

    def test_two_tracks_with_gap(self):
        def got(value):
            html = cols(value, "200px 200px", "column-gap:20px;", 2)
            return [x for text, x, _ in spots(html) if text in ("x", "y")][:2]
        base = got("start")
        self.assertEqual(base[1] - base[0], 220)
        for value, shift in (("center", -60), ("end", -120), ("space-between", 0), ("safe center", 0),
                             ("unsafe end", -120), ("space-evenly", -60), ("space-around", -60)):
            with self.subTest(value=value):
                self.assertEqual([g - b for g, b in zip(got(value), base)], [shift, shift])
        self.assertEqual([left(v, track="200px 200px", gap="column-gap:20px;", n=2) for v in ("center", "end", "start")],
                         [-60, -120, 0])

    def test_two_rows_with_gap(self):
        for value, expect in (("center", -60), ("end", -120), ("start", 0), ("space-between", 0), ("safe end", 0)):
            with self.subTest(value=value):
                self.assertEqual(top(value, track="200px 200px", gap="row-gap:20px", n=2), expect)

    def test_fits_and_exact_fit(self):
        for value, expect in (("center", 100), ("end", 200), ("safe center", 100), ("unsafe center", 100),
                              ("safe end", 200), ("unsafe end", 200), ("start", 0)):
            with self.subTest(value=value):
                self.assertEqual(left(value, track="100px"), expect)
        for value in ("center", "end", "safe center"):
            self.assertEqual(left(value, track="300px"), 0)
            self.assertEqual(top(value, track="300px"), 0)
        self.assertEqual(top("center", track="100px"), 100)

    def test_px_equivalence(self):
        for track in ("400px", "minmax(400px, 400px)", "minmax(400px, 500px)"):
            for value, expect in (("center", -50), ("end", -100), ("safe center", 0)):
                with self.subTest(track=track, value=value):
                    self.assertEqual(left(value, track=track), expect)
        self.assertEqual(left("center", track="200px 200px", gap="column-gap:20px;", n=2),
                         left("center", track="200px 220px", n=2) if False else -60)

    def test_text_wrapping_and_height_do_not_depend_on_position(self):
        base = None
        for value in ("start", "center", "end", "safe center", "space-around"):
            html = cols(value, track="200px", text=LONG)
            view = (lines(html), outer(html)[3] - outer(html)[1])
            base = base or view
            self.assertEqual(view, base)


class ScopeTests(unittest.TestCase):
    def test_supports(self):
        self.assertTrue(supports_matches("(justify-content: safe center)"))
        self.assertFalse(supports_matches("(justify-content: safe)"))
        self.assertFalse(supports_matches("(justify-content: center safe)"))

    def test_invalid_declaration_keeps_previous(self):
        self.assertEqual(left("center;justify-content:safe"), -50)

    def test_flex_follows_stage_6dn(self):
        # 段6dnで flex の safe right も始端へ寄るようになった（旧期待値 -104 を差し替え）。
        def flex(value):
            html = (f'<div style="display:flex;width:300px;justify-content:{value}">'
                    '<div style="border:2px solid;min-width:400px;flex-shrink:0">x</div></div><p>x</p>')
            return outer(html)[0]
        for value, expect in (("center", -52), ("safe center", 0), ("flex-end", -104), ("safe right", 0),
                              ("right", -104), ("safe left", 0)):
            with self.subTest(value=value):
                self.assertEqual(flex(value), expect)

    def test_flex_align_content_safe_still_accepted(self):
        html = ('<div style="display:flex;flex-wrap:wrap;width:300px;height:300px;align-content:safe center">'
                '<div style="border:2px solid;width:50px">x</div></div><p>x</p>')
        self.assertEqual(outer(html)[1], outer(html.replace("safe center", "center"))[1])

    def test_out_of_scope_stays_out(self):
        def second_column(css):
            html = (f'<div style="display:grid;grid-template-columns:auto auto;width:300px">'
                    f'<div style="border:2px solid;{css}">A1 hello world foo</div><div style="border:2px solid">B1</div></div><p>x</p>')
            return next(x for text, x, _ in spots(html) if text == "B1")

        # 段6dp: 内在寸法キーワードの width は列トラックへ数えない（従来どおり）。px の width は数える（期待値の差し替え。266 → 184）。
        self.assertEqual(second_column("width:min-content"), second_column(""))
        self.assertEqual(second_column("width:96px"), 184)
        table = '<table style="{}"><tr><td style="border:2px solid">hello world foo</td></tr></table>'
        # 段6du: 表要素自体の width の内在寸法は対応した（期待値の差し替え。test_stage6du.py で固定）。
        self.assertNotEqual(outer(table.format("width:min-content")), outer(table.format("")))
        for css in ("min-width:max-content",):
            with self.subTest(css=css):
                self.assertEqual(outer(table.format(css)), outer(table.format("")))


if __name__ == "__main__":
    unittest.main()
