"""段6fu　hsl() / hsla() の none 成分と、段6ey〜6ftの合成経路への接続の回帰。"""

import unittest

from kagami import css_color, layout


def text_run(runs, text):
    return next(r for r in runs if r.get("text") == text)


def fills(runs):
    return [f for r in runs for f in r.get("fills", ())]


def borders(runs):
    return [b for r in runs for b in r.get("borders", ())]


class HslNoneTests(unittest.TestCase):
    def test_missing_components_equal_zero(self):
        # CSS Color 4: 欠落成分は直接描画では 0（0 / 0% / 0deg）。期待値は HSL の定義から手計算した色。
        cases = [
            ("hsl(none 100% 50%)", "hsl(0 100% 50%)", "#ff0000"),
            ("hsl(120 none 50%)", "hsl(120 0% 50%)", "#808080"),
            ("hsl(240 100% none)", "hsl(240 100% 0%)", "#000000"),
            ("hsl(none none 50%)", "hsl(0 0% 50%)", "#808080"),
            ("hsl(none 100% none)", "hsl(0 100% 0%)", "#000000"),
            ("hsl(none none 100%)", "hsl(0 0% 100%)", "#ffffff"),
            ("hsl(120 none none)", "hsl(120 0% 0%)", "#000000"),
            ("hsl(none none none)", "hsl(0 0% 0%)", "#000000"),
            ("HSL(NONE 100 50)", "hsl(0 100 50)", "#ff0000"),
            ("Hsla(nOnE 100% 25%)", "hsla(0 100% 25%)", "#800000"),
            ("hsl(  none   100%   50%  )", "hsl(0 100% 50%)", "#ff0000"),
        ]
        for value, zero, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(value), expected)
                self.assertEqual(css_color(value), css_color(zero))

    def test_alpha_forms(self):
        cases = [
            ("hsl(none 100% 50% / none)", ("#ff0000", 0.0)),
            ("hsla(none none none / NoNe)", ("#000000", 0.0)),
            ("hsl(none 100% 50% / 0)", ("#ff0000", 0.0)),
            ("hsl(none 100% 50%/0.5)", ("#ff0000", 0.5)),
            ("hsl(none 100% 50% / 50%)", ("#ff0000", 0.5)),
            ("hsl(none 100% 50% / 1)", "#ff0000"),
            ("hsl(none 100% 50% / 150%)", "#ff0000"),
            ("hsl(none 100% 50% / -1)", ("#ff0000", 0.0)),
            ("hsl(120 100% 25% / none)", ("#008000", 0.0)),
        ]
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(value), expected)

    def test_minimal_repro_table_cell(self):
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:hsl(none 100% 50% / 0.5);color:hsla(120 none 50% / 0.5);'
            'border:1px solid hsl(240 100% none / 50%)">A</td><td>B</td></tr></table>'
        )
        ref = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:rgba(255,0,0,0.5);color:rgba(128,128,128,0.5);'
            'border:1px solid rgba(0,0,0,0.5)">A</td><td>B</td></tr></table>'
        )
        runs, ref_runs = layout(html.encode(), 320, 100), layout(ref.encode(), 320, 100)
        self.assertEqual(fills(runs), [[0, 0, 32, 22, "#ff8080"]])
        self.assertEqual(fills(runs), fills(ref_runs))
        self.assertEqual(borders(runs), borders(ref_runs))
        self.assertEqual(text_run(runs, "A")["color"], text_run(ref_runs, "A")["color"])
        self.assertEqual(text_run(runs, "B")["color"], "#000000")

    def test_opacity_and_column_background(self):
        template = (
            '<table style="background-color:yellow"><col style="background-color:{col}">'
            '<tr><td style="background-color:{cell};color:{cell};opacity:.5">A</td></tr></table>'
        )
        for alpha in ("none", "0", "0.5", "1", "200%"):
            with self.subTest(alpha=alpha):
                zero_alpha = "0" if alpha == "none" else alpha
                runs = layout(template.format(col="hsl(240 100% 50%)", cell=f"hsl(none 100% 50% / {alpha})").encode(), 320, 100)
                ref = layout(template.format(col="hsl(240 100% 50%)", cell=f"hsl(0 100% 50% / {zero_alpha})").encode(), 320, 100)
                self.assertEqual(runs, ref)
        runs = layout(template.format(col="hsl(240 100% 50%)", cell="hsl(none 100% 50% / 0.5)").encode(), 320, 100)
        # 列の青の上に、opacity .5 と alpha .5 を掛けた赤（実効 0.25）。
        self.assertEqual(fills(runs)[-1][4], "#4000bf")

    def test_invalid_declarations_ignored(self):
        invalid = [
            "hsl(none, 100%, 50%)", "hsl(120, none, 50%)", "hsl(120, 100%, none)",
            "hsla(120, 100%, 50%, none)", "hsl(none none none, 0.5)",
            "color(from red --custom none g b)", "hsl(none none)", "hsl(none none none none)",
            "hsl(none none none /)", "hsl(none none none / none 1)", "hsl(none none none / none / 1)",
            "hsl(none% 100% 50%)", "hsl(-none 100% 50%)", "hsl(nonedeg 100% 50%)",
            "hsl(none 100px 50%)", "hsl(none 1e999 50%)", "hsl(none 100% 50% / inf)",
            "hsl (none 100% 50%)", "hsl(none 100% 50%",
            # 他の色関数の none は本段対象外
            "hwb(none, 0%, 0%)", "color(srgb, none, 0, 0)", "color(xyz-d65 1 0 0 / none%)",
        ]
        for bad in invalid:
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))
        html = '<p style="color:#112233;color:hsl(none, 100%, 50%);background-color:red">A</p>'
        self.assertEqual(layout(html.encode(), 320, 100),
                         layout(b'<p style="color:#112233;background-color:red">A</p>', 320, 100))

    def test_existing_syntaxes_unchanged(self):
        cases = [
            ("red", "#ff0000"), ("#0f0", "#00ff00"), ("hsl(120, 100%, 25%)", "#008000"),
            ("hsla(120, 100%, 25%, 0.5)", ("#008000", 0.5)), ("hsl(120deg 100% 25% / 50%)", ("#008000", 0.5)),
            ("rgb(none 128 0)", "#008000"), ("lab(50% none none)", "#777777"),
            ("lch(50% none none)", "#777777"), ("oklab(50% none none)", "#636363"),
            ("oklch(50% none none)", "#636363"), ("color(srgb 0 0.5 0)", "#008000"),
        ]
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(value), expected)


if __name__ == "__main__":
    unittest.main()
