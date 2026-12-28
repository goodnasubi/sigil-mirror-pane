"""段6fv　hwb() の none 成分と、段6ey〜6fuの合成経路への接続の回帰。"""

import unittest

from kagami import css_color, layout


def text_run(runs, text):
    return next(r for r in runs if r.get("text") == text)


def fills(runs):
    return [f for r in runs for f in r.get("fills", ())]


def borders(runs):
    return [b for r in runs for b in r.get("borders", ())]


class HwbNoneTests(unittest.TestCase):
    def test_missing_components_equal_zero(self):
        # CSS Color 4 §4.4: 欠落成分は直接描画では 0（0 / 0% / 0deg）。期待値は HWB の定義（§8）から手計算した色。
        cases = [
            ("hwb(none none none)", "hwb(0 0% 0%)", "#ff0000"),
            ("hwb(120 none none)", "hwb(120 0% 0%)", "#00ff00"),
            ("hwb(240 0% none)", "hwb(240 0% 0%)", "#0000ff"),
            ("hwb(none 50% none)", "hwb(0 50% 0%)", "#ff8080"),
            ("hwb(none none 50%)", "hwb(0 0% 50%)", "#800000"),
            ("hwb(none 100% none)", "hwb(0 100% 0%)", "#ffffff"),
            ("hwb(none 100% 100%)", "hwb(0 100% 100%)", "#808080"),
            ("hwb(120 none 0%)", "hwb(120 0% 0%)", "#00ff00"),
            ("HWB(NONE 0 50)", "hwb(0 0 50)", "#800000"),
            ("Hwb(nOnE none 25%)", "hwb(0 0% 25%)", "#bf0000"),
            ("hwb(  none   none   none  )", "hwb(0 0% 0%)", "#ff0000"),
        ]
        for value, zero, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(value), expected)
                self.assertEqual(css_color(value), css_color(zero))

    def test_alpha_forms(self):
        cases = [
            ("hwb(0 0% 0% / none)", ("#ff0000", 0.0)),
            ("hwb(none none none / NoNe)", ("#ff0000", 0.0)),
            ("hwb(none none none / 0)", ("#ff0000", 0.0)),
            ("hwb(none none none/0.5)", ("#ff0000", 0.5)),
            ("hwb(none none none / 50%)", ("#ff0000", 0.5)),
            ("hwb(none none none / 1)", "#ff0000"),
            ("hwb(none none none / 150%)", "#ff0000"),
            ("hwb(none none none / -1)", ("#ff0000", 0.0)),
        ]
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(value), expected)

    def test_minimal_repro_table_cell(self):
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:hwb(none none none / 0.5);color:hwb(120 none none / 0.5);'
            'border:1px solid hwb(240 0% none / 50%)">A</td><td>B</td></tr></table>'
        )
        ref = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:rgba(255,0,0,0.5);color:rgba(0,255,0,0.5);'
            'border:1px solid rgba(0,0,255,0.5)">A</td><td>B</td></tr></table>'
        )
        runs, ref_runs = layout(html.encode(), 320, 100), layout(ref.encode(), 320, 100)
        self.assertEqual(fills(runs), [[0, 0, 32, 22, "#ff8080"]])
        self.assertEqual(fills(runs), fills(ref_runs))
        self.assertEqual(borders(runs), borders(ref_runs))
        self.assertEqual(text_run(runs, "A")["color"], text_run(ref_runs, "A")["color"])
        self.assertEqual(text_run(runs, "B")["color"], "#000000")

    def test_opacity_and_column_background(self):
        template = (
            '<table style="background-color:yellow"><col style="background-color:blue">'
            '<tr><td style="background-color:{cell};color:{cell};opacity:.5">A</td></tr></table>'
        )
        for alpha in ("none", "0", "0.5", "1", "200%"):
            with self.subTest(alpha=alpha):
                zero_alpha = "0" if alpha == "none" else alpha
                runs = layout(template.format(cell=f"hwb(none none none / {alpha})").encode(), 320, 100)
                ref = layout(template.format(cell=f"hwb(0 0% 0% / {zero_alpha})").encode(), 320, 100)
                self.assertEqual(runs, ref)
        runs = layout(template.format(cell="hwb(none none none / 0.5)").encode(), 320, 100)
        # 列の青の上に、opacity .5 と alpha .5 を掛けた赤（実効 0.25）。
        self.assertEqual(fills(runs)[-1][4], "#4000bf")

    def test_invalid_declarations_ignored(self):
        invalid = [
            "hwb(none, 0%, 0%)", "hwb(none none none, 0.5)", "color(from red --custom none g b)",
            "hwb(none none)", "hwb(none none none none)", "hwb(none none none /)",
            "hwb(none none none / none 1)", "hwb(none none none / none / 1)",
            "hwb(none% 0% 0%)", "hwb(-none 0% 0%)", "hwb(nonedeg 0% 0%)",
            "hwb(none 1px 0%)", "hwb(none 1e999 0%)", "hwb(none 0% 0% / inf)",
            "hwb (none 0% 0%)", "hwba(none 0% 0%)", "hwb(none 0% 0%",
            # 不正な color() の none 表記は無効のまま
            "color(srgb, none, 0, 0)", "color(xyz-d65 1 0 0 / none%)",
        ]
        for bad in invalid:
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))
        html = '<p style="color:#112233;color:hwb(none, 0%, 0%);background-color:red">A</p>'
        self.assertEqual(layout(html.encode(), 320, 100),
                         layout(b'<p style="color:#112233;background-color:red">A</p>', 320, 100))

    def test_existing_syntaxes_unchanged(self):
        cases = [
            ("red", "#ff0000"), ("#0f0", "#00ff00"), ("hwb(120 0% 50%)", "#008000"),
            ("hwb(120 0% 50% / 0.5)", ("#008000", 0.5)), ("rgb(none 128 0)", "#008000"),
            ("hsl(none 100% 50%)", "#ff0000"), ("lab(50% none none)", "#777777"),
            ("lch(50% none none)", "#777777"), ("oklab(50% none none)", "#636363"),
            ("oklch(50% none none)", "#636363"), ("color(srgb 0 0.5 0)", "#008000"),
        ]
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(value), expected)


if __name__ == "__main__":
    unittest.main()
