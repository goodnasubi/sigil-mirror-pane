"""段6fw　color() の定義済み色空間すべての none 成分と、段6ey〜6fvの合成経路への接続の回帰。"""

import unittest

from kagami import css_color, layout

PREDEFINED_SPACES = (
    "srgb",
    "srgb-linear",
    "display-p3",
    "a98-rgb",
    "prophoto-rgb",
    "rec2020",
    "xyz",
    "xyz-d50",
    "xyz-d65",
)


def text_run(runs, text):
    return next(r for r in runs if r.get("text") == text)


def fills(runs):
    return [f for r in runs for f in r.get("fills", ())]


def borders(runs):
    return [b for r in runs for b in r.get("borders", ())]


class ColorFuncNoneTests(unittest.TestCase):
    def test_all_predefined_spaces_missing_components_equal_zero(self):
        # CSS Color 4 §4.4・§10.2: 直接描画では欠落成分 none は 0 として扱う。
        # 各色空間での c1=0.5 / c2=0.5 / c3=0.5 は CSS Color 4 §10・§19 の伝達関数・行列からの独立検算値。
        expected_by_space = {
            "srgb": ("#800000", "#008000", "#000080"),
            "srgb-linear": ("#bc0000", "#00bc00", "#0000bc"),
            "display-p3": ("#8c0000", "#008200", "#000085"),
            "a98-rgb": ("#960000", "#008100", "#000083"),
            "prophoto-rgb": ("#c90000", "#00a000", "#00009c"),
            "rec2020": ("#980000", "#008000", "#00007f"),
            "xyz": ("#ff002e", "#00f800", "#0028c0"),
            "xyz-d50": ("#ff0035", "#00fa00", "#0023da"),
            "xyz-d65": ("#ff002e", "#00f800", "#0028c0"),
        }
        for space, (exp1, exp2, exp3) in expected_by_space.items():
            cases = [
                (f"color({space} none none none)", f"color({space} 0 0 0)", "#000000"),
                (f"color({space} 0.5 none none)", f"color({space} 0.5 0 0)", exp1),
                (f"color({space} none 0.5 none)", f"color({space} 0 0.5 0)", exp2),
                (f"color({space} none none 0.5)", f"color({space} 0 0 0.5)", exp3),
                (f"color({space} 50% none none)", f"color({space} 50% 0 0)", exp1),
                (f"color({space} none 50% none)", f"color({space} 0 50% 0)", exp2),
                (f"color({space} none none 50%)", f"color({space} 0 0 50%)", exp3),
                (f"color({space} none 0.5 0.5)", f"color({space} 0 0.5 0.5)", css_color(f"color({space} 0 0.5 0.5)")),
                (f"color({space} 0.5 none 0.5)", f"color({space} 0.5 0 0.5)", css_color(f"color({space} 0.5 0 0.5)")),
                (f"color({space} 0.5 0.5 none)", f"color({space} 0.5 0.5 0)", css_color(f"color({space} 0.5 0.5 0)")),
            ]
            for value, zero, expected in cases:
                with self.subTest(value=value):
                    self.assertEqual(css_color(value), expected)
                    self.assertEqual(css_color(value), css_color(zero))

    def test_case_insensitive_and_whitespace(self):
        cases = [
            ("COLOR(SRGB NONE NONE NONE)", "#000000"),
            ("Color(Srgb-Linear 0.5 NoNe none)", "#bc0000"),
            ("COLOR(DISPLAY-P3 NONE 0.5 NONE)", "#008200"),
            ("Color(A98-RGB none none 0.5)", "#000083"),
            ("color(PROPHOTO-RGB 0.5 NONE 0)", "#c90000"),
            ("color(REC2020 NONE 0.5 0)", "#008000"),
            ("COLOR(XYZ NONE 0.5 NONE)", "#00f800"),
            ("Color(XYZ-D50 NONE 0.5 NONE)", "#00fa00"),
            ("COLOR(XYZ-D65 NONE 0.5 NONE / NONE)", ("#00f800", 0.0)),
            ("color(  srgb   none   0.5   none  /  50%  )", ("#008000", 0.5)),
            ("color(srgb 1 none none/0.5)", ("#ff0000", 0.5)),
        ]
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(value), expected)

    def test_alpha_forms(self):
        for space in PREDEFINED_SPACES:
            with self.subTest(space=space):
                self.assertEqual(css_color(f"color({space} none none none / none)"), ("#000000", 0.0))
                self.assertEqual(css_color(f"color({space} none none none / 0)"), ("#000000", 0.0))
                self.assertEqual(css_color(f"color({space} none none none / 0.5)"), ("#000000", 0.5))
                self.assertEqual(css_color(f"color({space} none none none / 50%)"), ("#000000", 0.5))
                self.assertEqual(css_color(f"color({space} none none none / 1)"), "#000000")
                self.assertEqual(css_color(f"color({space} none none none / 150%)"), "#000000")
                self.assertEqual(css_color(f"color({space} none none none / -0.5)"), ("#000000", 0.0))
        self.assertEqual(css_color("color(srgb 1 0 0 / none)"), ("#ff0000", 0.0))
        self.assertEqual(css_color("color(srgb 1 0 0 / NoNe)"), ("#ff0000", 0.0))

    def test_minimal_repro_table_cell(self):
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:color(srgb none none none / 0.5);'
            'color:color(display-p3 1 none none / 0.5);'
            'border:1px solid color(xyz-d65 none 0.5 none / 50%)">A</td><td>B</td></tr></table>'
        )
        ref = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:color(srgb 0 0 0 / 0.5);'
            'color:color(display-p3 1 0 0 / 0.5);'
            'border:1px solid color(xyz-d65 0 0.5 0 / 50%)">A</td><td>B</td></tr></table>'
        )
        runs, ref_runs = layout(html.encode(), 320, 100), layout(ref.encode(), 320, 100)
        self.assertEqual(fills(runs), [[0, 0, 32, 22, "#808080"]])
        self.assertEqual(fills(runs), fills(ref_runs))
        self.assertEqual(borders(runs), borders(ref_runs))
        self.assertEqual(text_run(runs, "A")["color"], "#ff8080")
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
                runs = layout(template.format(cell=f"color(srgb 1 none none / {alpha})").encode(), 320, 100)
                ref = layout(template.format(cell=f"color(srgb 1 0 0 / {zero_alpha})").encode(), 320, 100)
                self.assertEqual(runs, ref)
        runs = layout(template.format(cell="color(srgb 1 none none / 0.5)").encode(), 320, 100)
        # 列の青の上に、opacity .5 と alpha .5 を掛けた赤（実効 0.25）。
        self.assertEqual(fills(runs)[-1][4], "#4000bf")

    def test_invalid_declarations_ignored(self):
        invalid = [
            "color(from red --custom none g b)",
            "color(--custom none 0 0)",
            "color(--my-space 1 none 0 / 0.5)",
            "color(none 0 0 0)",
            "color(unknown none 0 0)",
            "color(srgb, none, 0, 0)",
            "color(srgb none 0 0, 0.5)",
            "color(srgb none 0)",
            "color(srgb none 0 0 0)",
            "color(srgb none none none /)",
            "color(srgb none none none / none 1)",
            "color(srgb none none none / none / 1)",
            "color(srgb none% 0 0)",
            "color(srgb -none 0 0)",
            "color(srgb +none 0 0)",
            "color(srgb 0 0 0 / none%)",
            "color(srgb none 1px 0)",
            "color(srgb none 1e500 0)",
            "color(srgb none 0 0 / inf)",
            "color(srgb none 0 0 / NaN)",
            "color (srgb none 0 0)",
            "color(srgb none 0 0",
        ]
        for bad in invalid:
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))
        html = '<p style="color:#112233;color:color(from red --custom none g b);background-color:red">A</p>'
        self.assertEqual(
            layout(html.encode(), 320, 100),
            layout(b'<p style="color:#112233;background-color:red">A</p>', 320, 100),
        )

    def test_existing_syntaxes_unchanged(self):
        cases = [
            ("red", "#ff0000"),
            ("#0f0", "#00ff00"),
            ("#00ff0080", ("#00ff00", 128 / 255)),
            ("rgb(none 128 0)", "#008000"),
            ("hsl(none 100% 50%)", "#ff0000"),
            ("hwb(none none none)", "#ff0000"),
            ("lab(50% none none)", "#777777"),
            ("lch(50% none none)", "#777777"),
            ("oklab(50% none none)", "#636363"),
            ("oklch(50% none none)", "#636363"),
            ("color(srgb 0 0.5 0)", "#008000"),
            ("color(xyz-d65 0 0.5 0 / 50%)", ("#00f800", 0.5)),
        ]
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(css_color(value), expected)
        # transparent と currentcolor の現行維持（border-color / background-color）
        html = '<div style="color:#123456;background-color:transparent;border:1px solid currentcolor">A</div>'
        runs = layout(html.encode(), 320, 100)
        self.assertEqual(fills(runs), [])
        self.assertEqual(text_run(runs, "A")["color"], "#123456")
        self.assertEqual(borders(runs)[0][4][0][3], "#123456")


if __name__ == "__main__":
    unittest.main()
