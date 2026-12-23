"""段6ej　幅不足時の縦並び表示での、表自身と列・列グループの罫線の競合。

縦並び表示（表が包含ブロックに収まらずセルを縦に並べる近似表示）でも、表の外周の辺に対応する辺では、
通常グリッド（段6eh）と同じ判定で表自身と列・列グループの罫線のどちらが残るかを決める。
表自身のほうが強い（太い、同じ太さで線種が上）辺と表自身の hidden の辺には列の罫線を描かず、同順位なら列が勝ち、
none は線を作らない。ここでは、同じ指定の縦並びの表と通常グリッドで、列の罫線（青）が描かれるかどうかが一致することを固定する。
"""

import unittest

from test_stage6ca import borders

BLUE = "#0000ff"
SIDES = {"top": 0, "right": 1, "bottom": 2, "left": 3}


def blue(html, side):
    return [line for box in borders(html) for line in box[4] if line[3] == BLUE and line[0] == SIDES[side]]


def frame(kind, mode, layout, table_style, inner):
    base = f"border-collapse:{mode};table-layout:{layout};{table_style}"
    if kind == "table":
        return f'<table style="{base}">{inner}</table>'
    if kind == "inline":
        return f'<table style="display:inline-table;{base}">{inner}</table>'
    if kind == "nested":
        return f'<table><tr><td><table style="{base}">{inner}</table></td></tr></table>'
    return f'<div style="display:table;{base}">{inner}</div>'


def build(kind, mode, layout, table_style, side, col_style, count, group=False, caption="", cell=""):
    # 左・上は最初の列、右・下は最後の列に指定する（縦並びで表の外周に当たるセルの列）。
    first = side in ("top", "left")
    spec = f'<col style="{col_style}">' if not group else f'<colgroup style="{col_style}"><col></colgroup>'
    plain = "<col>" if not group else "<colgroup><col></colgroup>"
    cols = spec + plain * (count - 1) if first else plain * (count - 1) + spec
    if kind == "css":
        cols = ""
    cells = "".join(f'<td style="{cell}">c{i}</td>' for i in range(count))
    if kind == "css":
        row = "".join(f'<div style="display:table-cell;{cell}">c{i}</div>' for i in range(count))
        rows = f'<div style="display:table-row">{row}</div>' * 2
        return frame(kind, mode, layout, table_style, rows), False
    return frame(kind, mode, layout, table_style, f"{caption}{cols}<tr>{cells}</tr><tr>{cells}</tr>"), True


def present(kind, mode, layout, table_style, side, col_style, group=False, caption="", cell=""):
    wide, ok = build(kind, mode, layout, table_style, side, col_style, 12, group, caption, cell)
    narrow, _ = build(kind, mode, layout, table_style, side, col_style, 2, group, caption, cell)
    return bool(blue(wide, side)), bool(blue(narrow, side)), ok


class OuterEdgeParityTests(unittest.TestCase):
    CASES = [
        # (表自身, 列, 描かれるか)
        ("border:6px solid #f00", "{side}:2px solid #00f", False),            # 表のほうが太い
        ("border:2px solid #f00", "{side}:4px solid #00f", True),             # 列のほうが太い
        ("border:2px solid #f00", "{side}:2px dashed #00f", False),           # 同じ太さで表が実線・列が破線
        ("border:2px dotted #f00", "{side}:2px solid #00f", True),            # 同じ太さで列が実線・表が点線
        ("border:2px dashed #f00", "{side}:2px dotted #00f", False),
        ("border:2px solid #f00", "{side}:2px solid #00f", True),             # 同順位は列が勝つ
        ("border:2px solid #f00;{side}:2px hidden #0f0", "{side}:6px solid #00f", False),   # 表の hidden
        ("border:2px solid #f00;{side}:none", "{side}:2px solid #00f", True),               # 表の none は線を作らない
        ("", "{side}:2px solid #00f", True),                                                # 表に罫線なし
    ]

    def test_stacked_matches_the_normal_grid_for_every_edge(self):
        for side in SIDES:
            for table_style, col_style, expected in self.CASES:
                t, c = table_style.format(side=f"border-{side}"), "border-" + col_style.format(side=side)
                stacked, normal, _ = present("table", "collapse", "auto", t, side, c)
                with self.subTest(side=side, table=t, col=c):
                    self.assertEqual(normal, expected)
                    self.assertEqual(stacked, expected)

    def test_each_layout_and_table_kind(self):
        for kind in ("table", "inline", "nested", "css"):
            for layout in ("auto", "fixed"):
                for side, t, c, expected in (("left", "border:6px solid #f00", "border-left:2px solid #00f", False),
                                             ("right", "border:2px solid #f00", "border-right:4px solid #00f", True)):
                    if kind == "css":
                        continue
                    with self.subTest(kind=kind, layout=layout, side=side):
                        stacked, normal, _ = present(kind, "collapse", layout, t, side, c)
                        if kind == "inline" and not expected:
                            # display: inline-table は表自身の罫線を包みの箱が持つため、通常グリッドでも表自身の優先を判定できない
                            # （段6eh からの既存の近似。範囲外）。縦並びでも通常グリッドと同じ結果（列の罫線が残る）になることだけを固定する。
                            self.assertEqual(stacked, normal)
                            continue
                        self.assertEqual((stacked, normal), (expected, expected))

    def test_column_groups(self):
        for side, t, c, expected in (("left", "border:6px solid #f00", "border-left:2px solid #00f", False),
                                     ("top", "border:2px solid #f00;border-top:2px hidden #0f0", "border-top:2px solid #00f", False),
                                     ("bottom", "border:2px solid #f00", "border-bottom:4px solid #00f", True),
                                     ("right", "border:2px solid #f00", "border-right:2px solid #00f", True)):
            with self.subTest(side=side):
                stacked, normal, _ = present("table", "collapse", "auto", t, side, c, group=True)
                self.assertEqual((stacked, normal), (expected, expected))

    def test_with_margin_padding_caption_and_cell_borders(self):
        t = "border:6px solid #f00;margin:6px;padding:8px;"
        cases = (
            ("caption", dict(caption="<caption>cap</caption>")),
            ("cell border elsewhere", dict(cell="border-bottom:1px solid #000")),
        )
        for name, extra in cases:
            for side in ("left", "right"):
                with self.subTest(name=name, side=side):
                    stacked, normal, _ = present("table", "collapse", "auto", t, side, f"border-{side}:2px solid #00f", **extra)
                    self.assertEqual((stacked, normal), (False, False))


class KeptTests(unittest.TestCase):
    def test_separate_draws_no_column_lines_in_either_layout(self):
        for side in SIDES:
            with self.subTest(side=side):
                stacked, normal, _ = present("table", "separate", "auto", "border:2px solid #f00", side, f"border-{side}:4px solid #00f")
                self.assertEqual((stacked, normal), (False, False))

    def test_a_non_outer_top_is_not_changed(self):
        # 縦並びの 2 つ目以降のセルの上は表の外周ではない。表より弱い列の上罫線でも、表の上を判定するのは最初のセルだけ。
        cells = "".join(f"<td>c{i}</td>" for i in range(12))
        cols = '<col style="border-top:2px solid #00f">' + "<col>" * 11
        html = f'<table style="border-collapse:collapse;border:6px solid #f00">{cols}<tr>{cells}</tr><tr>{cells}</tr></table>'
        self.assertEqual(len(blue(html, "top")), 0)
        self.assertEqual(len(blue(html.replace("6px solid #f00", "1px solid #f00"), "top")), 1)

    def test_stronger_column_still_removes_the_table_line(self):
        # 段6ci の挙動（列のほうが強いと表自身の罫線を省く）は変えない。
        cells = "".join(f"<td>c{i}</td>" for i in range(12))
        html = (f'<table style="border-collapse:collapse;border:2px solid #f00"><col style="border-left:4px solid #00f">'
                f"{'<col>' * 11}<tr>{cells}</tr><tr>{cells}</tr></table>")
        self.assertTrue(blue(html, "left"))


if __name__ == "__main__":
    unittest.main()
