"""段6ep　flex・grid 直下の表の外寸と、セル・後続の配置。"""

import unittest

from test_stage6ca import runs


def measure(parent, display, position, style, count, *, caption=False, nested=False, css=False, text="aa bb cc dd"):
    # table タグでは位置指定が無視される。実際にフローから外れる表は div でも測る。
    tag, row, cell = ("div", "div", "div") if css else ("table", "tr", "td")
    title = '<caption style="padding:2px;border:1px solid">cap</caption>' if caption else ""
    inner = '<table style="border:1px solid #00f"><tr><td>inner</td></tr></table>' if nested else ""
    cells = "".join(f'<{cell} style="display:table-cell;border:1px solid #080;padding:3px">'
                    f'{text}{inner if i == 0 else ""}</{cell}>' for i in range(count))
    html = (f'<div style="display:{parent}"><{tag} style="display:{display};{position};{style}">'
            f'{title}<{row} style="display:table-row">{cells}</{row}></{tag}></div>after')
    rows = runs(html)
    boxes = [(l, t, r, b, lines[0][3]) for row in rows for l, t, r, b, lines in row.get("borders", ()) if lines]
    spots = [(r["text"], r["x"], r["y"]) for r in rows if r["text"]]
    return boxes, spots


def width(result):
    return next(r - l for l, _, r, _, color in result[0] if color == "#ff0000")


class TableWidthTests(unittest.TestCase):
    def parity(self, position, style, count, **options):
        control = measure("block", "table", position, style, count, **options)
        for parent in ("flex", "grid"):
            for display in ("table", "inline-table"):
                with self.subTest(parent=parent, display=display, position=position, style=style):
                    self.assertEqual(measure(parent, display, position, style, count, **options), control)
        return control

    def test_stacked_outer_width(self):
        for position in ("", "float:left", "position:absolute", "position:fixed"):
            result = self.parity(position, "border:2px solid #f00;border-collapse:collapse", 12)
            self.assertEqual(width(result), 320)
            cells = [box for box in result[0] if box[-1] == "#008800"]
            self.assertEqual(len({t for _, t, *_ in cells}), 12)
            self.assertEqual({(l, r) for l, _, r, *_ in cells}, {(2, 318)})

        # CSS の表では float がブロック配置で実際に効き、アイテムでは無視される。
        result = self.parity("float:left", "border:2px solid #f00", 12, css=True)
        self.assertEqual(width(result), 320)

    def test_separate_and_nested(self):
        style = "border-collapse:separate;border:2px solid #f00;padding:5px;margin:6px;"
        result = self.parity("", style + "box-sizing:content-box", 12, caption=True, nested=True)
        self.assertIn((6, 314), [(l, r) for l, _, r, _, c in result[0] if c == "#ff0000"])
        self.assertTrue(any(c == "#0000ff" for *_, c in result[0]))
        fixed = style + "table-layout:fixed;box-sizing:border-box;width:260px"
        for count in (2, 12):
            self.assertEqual(width(self.parity("", fixed, count, caption=True)), 260)

    def test_normal_grid(self):
        boxes, spots = self.parity("", "", 2)
        self.assertEqual([(l, r) for l, _, r, *_ in boxes], [(0, 160), (176, 320)])
        self.assertEqual(spots[-1], ("after", 0, 48))
        result = self.parity("float:left", "width:300px;box-sizing:content-box;border:2px solid #f00", 2)
        self.assertEqual(width(result), 304)

    def test_out_of_flow(self):
        for position in ("position:absolute", "position:fixed"):
            for count in (2, 12):
                style = "border:2px solid #f00;" + ("width:260px" if count == 2 else "")
                result = self.parity(position, style, count, css=True)
                self.assertEqual(width(result), 264 if count == 2 else 320)
                self.assertIn(("after", 0, 0), result[1])

    def test_flex_auto_basis_and_grid_stretch(self):
        # 短い内容では flex-grow:0 の主軸は自然幅、grid の自動幅は stretch。
        control = measure("block", "table", "", "border:2px solid #f00", 2, text="a")
        self.assertEqual(width(control), 320)
        for display in ("table", "inline-table"):
            for parent, expected in (("flex", 84), ("grid", 320)):
                result = measure(parent, display, "", "border:2px solid #f00", 2, text="a")
                self.assertEqual(width(result), expected)

    def test_explicit_content_width_can_overflow_grid(self):
        # 段6df: grid の指定幅は縮めない。flex の既定の shrink は不足の 4px を引く。
        style = "width:320px;box-sizing:content-box;border:2px solid #f00"
        for display in ("table", "inline-table"):
            for parent, expected in (("flex", 320), ("grid", 324)):
                result = measure(parent, display, "", style, 2, text="a")
                self.assertEqual(width(result), expected)
