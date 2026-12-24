"""段6ek　display:inline-table の表自身と列・列グループの罫線の競合。

inline-table は表自身の罫線を行内の箱（包み）が持つため、中身の配置では表自身の枠が中和され、通常グリッドでも縦並びでも
表自身のほうが強い辺・表自身の hidden の辺に列・列グループの罫線が残っていた。置き換える前の枠を表に残し、display:table と
同じ判定（太さ、線種は実線・破線・点線の順、同順位なら列が勝つ、hidden は辺を抑止、none は線を作らない）で列の罫線の有無を決める。
ここでは、同じ指定の display:table と inline-table で、列の罫線（青）が描かれるかどうかが一致することを、通常グリッド・縦並びの両方で固定する。
"""

import unittest

from test_stage6ca import borders
from test_stage6ej import BLUE, SIDES, blue, build, frame, present


def both(side, table_style, col_style, **kw):
    # (display:table の通常グリッド・縦並び, inline-table の通常グリッド・縦並び) の、列の罫線の有無。
    return (present("table", "collapse", kw.pop("layout", "auto"), table_style, side, col_style, **kw)[:2],
            present("inline", "collapse", "auto", table_style, side, col_style, **kw)[:2])


class InlineTableParityTests(unittest.TestCase):
    CASES = [
        ("border:6px solid #f00", "{side}:2px solid #00f", False),
        ("border:2px solid #f00", "{side}:4px solid #00f", True),
        ("border:2px solid #f00", "{side}:2px dashed #00f", False),
        ("border:2px dotted #f00", "{side}:2px solid #00f", True),
        ("border:2px dashed #f00", "{side}:2px dotted #00f", False),
        ("border:2px solid #f00", "{side}:2px solid #00f", True),
        ("border:2px solid #f00;{side}:2px hidden #0f0", "{side}:6px solid #00f", False),
        ("border:2px solid #f00;{side}:none", "{side}:2px solid #00f", True),
        ("", "{side}:2px solid #00f", True),
    ]

    def test_inline_table_matches_display_table_for_every_edge(self):
        for side in SIDES:
            for table_style, col_style, expected in self.CASES:
                t, c = table_style.format(side=f"border-{side}"), "border-" + col_style.format(side=side)
                with self.subTest(side=side, table=t, col=c):
                    plain, inline = both(side, t, c)
                    self.assertEqual(plain, (expected, expected))
                    self.assertEqual(inline, (expected, expected))

    def test_fixed_layout_and_column_groups(self):
        for layout in ("auto", "fixed"):
            for side, t, c, expected in (("left", "border:6px solid #f00", "border-left:2px solid #00f", False),
                                         ("top", "border:2px solid #f00;border-top:2px hidden #0f0", "border-top:2px solid #00f", False),
                                         ("right", "border:2px solid #f00", "border-right:4px solid #00f", True)):
                for group in (False, True):
                    with self.subTest(layout=layout, side=side, group=group):
                        plain, inline = both(side, t, c, layout=layout, group=group)
                        self.assertEqual((plain, inline), (((expected,) * 2,) * 2))

    def test_with_margin_padding_caption_and_cell_borders(self):
        t = "border:6px solid #f00;margin:6px;padding:8px;"
        for name, extra in (("caption", dict(caption="<caption>cap</caption>")),
                            ("cell border", dict(cell="border-bottom:1px solid #000"))):
            for side in ("left", "right"):
                with self.subTest(name=name, side=side):
                    plain, inline = both(side, t, f"border-{side}:2px solid #00f", **extra)
                    self.assertEqual((plain, inline), (((False, False),) * 2))

    def test_nested_tables(self):
        # inline-table の中の表と、表の中の inline-table。どちらも、中の表自身の罫線のほうが強ければ列の罫線は描かれない。
        col = '<col style="border-left:2px solid #00f"><col>'
        cells = "<tr><td>a</td><td>b</td></tr>"
        inner = f'<table style="border-collapse:collapse;border:6px solid #f00">{col}{cells}</table>'
        in_inline = f'<table style="display:inline-table"><tr><td>{inner}</td></tr></table>'
        in_table = (f'<table><tr><td><table style="display:inline-table;border-collapse:collapse;border:6px solid #f00">'
                    f"{col}{cells}</table></td></tr></table>")
        for html in (in_inline, in_table):
            with self.subTest(html=html[:60]):
                self.assertEqual(blue(html, "left"), [])
        weaker = in_table.replace("6px solid #f00", "1px solid #f00")
        self.assertTrue(blue(weaker, "left"))


class KeptTests(unittest.TestCase):
    def test_separate_draws_no_column_lines(self):
        for side in SIDES:
            with self.subTest(side=side):
                got = present("inline", "separate", "auto", "border:2px solid #f00", side, f"border-{side}:4px solid #00f")
                self.assertEqual(got[:2], (False, False))

    def test_a_table_without_a_frame_and_the_stronger_column_are_unchanged(self):
        for stacked_cols in (2, 12):
            cells = "".join(f"<td>c{i}</td>" for i in range(stacked_cols))
            col = '<col style="border-left:4px solid #00f">' + "<col>" * (stacked_cols - 1)
            html = f'<table style="display:inline-table;border-collapse:collapse;border:2px solid #f00">{col}<tr>{cells}</tr></table>'
            self.assertTrue(blue(html, "left"), stacked_cols)

    def test_display_table_is_unchanged(self):
        html = ('<table style="border-collapse:collapse;border:6px solid #f00"><col style="border-left:2px solid #00f"><col>'
                "<tr><td>a</td><td>b</td></tr></table>")
        self.assertEqual(blue(html, "left"), [])
        self.assertTrue(blue(html.replace("6px solid #f00", "1px solid #f00"), "left"))


if __name__ == "__main__":
    unittest.main()
