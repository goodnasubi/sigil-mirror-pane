"""段6fs　oklch() の欠落成分と表セルでの合成。"""

import unittest

from kagami import css_color, layout
from test_stage6fp import cell


class OklchNoneTests(unittest.TestCase):
    def test_missing_components(self):
        # Oklch → Oklab → LMS → 線形 sRGB → sRGB で独立検算。
        for missing, explicit, expected in [
            ("none none none", "0% 0 0", "#000000"),
            ("100% none none", "100% 0 0", "#ffffff"),
            ("50% none none", "50% 0 0", "#636363"),
            ("none 0.1 40", "0 0.1 40", "#010000"),
            ("50% none 120", "50% 0 120", "#636363"),
            ("50% 0.1 none", "50% 0.1 0deg", "#904961"),
            ("NoNe 25% 40deg", "0 0.1 40", "#010000"),
            ("none 0.1 none", "0 0.1 0", "#010000"),
            ("80% NONE .5turn", "80% 0 180", "#bebebe"),
            ("60% 0.15 NONE", "60% 0.15 0", "#c5547c"),
            ("50% 0 0 / none", "50% 0 0 / 0", ("#636363", 0.0)),
            ("none none none / NoNe", "0 0 0 / 0", ("#000000", 0.0)),
        ]:
            with self.subTest(missing=missing):
                self.assertEqual(css_color(f"OkLcH({missing})"), expected)
                self.assertEqual(css_color(f"oklch({explicit})"), expected)

    def test_issue_375(self):
        runs = cell("oklch(50% none none / 0.5)", "oklch(none 0.1 40 / 0.5)", "oklch(80% none 120 / 50%)")
        self.assertEqual([f[4] for r in runs for f in r.get("fills", ())], ["#b1b1b1"])
        a = next(r for r in runs if r.get("text") == "A")
        self.assertEqual(a["color"], "#808080")
        self.assertEqual([line[3] for line in a["borders"][0][4]], ["#dedede"] * 4)

    def test_alpha_and_column_background(self):
        table = '<col style="background-color:blue">'
        for alpha, value in [("none", 0), ("0", 0), ("-0.5", 0), ("50%", .5), ("1", 1), ("120%", 1)]:
            with self.subTest(alpha=alpha):
                color = f"oklch(100% none none / {alpha})"
                rgba = f"rgba(255,255,255,{value})"
                self.assertEqual(cell(color, color, color, table=table), cell(rgba, rgba, rgba, table=table))
        runs = cell("oklch(100% none none / .5)", "black", "black", opacity=.5, table=table)
        self.assertEqual([f[4] for r in runs for f in r.get("fills", ())][-1], "#4040ff")

    def test_invalid_declarations(self):
        baseline = cell("#445566", "#112233", "#778899")
        for bad in [
            "oklch(50%, none, none)",
            "oklch(from red none c h)",
            "oklch(none none)",
            "oklch(none none none none)",
            "oklch(none 0.1 10px)",
            "oklch(none% 0 0)",
            "oklch(-none 0 0)",
            "oklch(+none 0 0)",
            "oklch(50% none nonedeg)",
            "oklch(none 1e500 0)",
            "oklch(50% none NaN)",
            "oklch(50% none none / inf)",
            "oklch(50% none none / none%)",
            "oklch(none none none /)",
            "oklch(none none none / none 1)",
            "oklch(none none none / none / 1)",
            "rgb(none 0 0)",
            "rgba(none 0 0 / 0.5)",
            "hsl(none 50% 50%)",
            "hsla(none 50% 50% / 0.5)",
            "hwb(none 0% 0%)",
            "color(srgb none 0 0)",
            "color(xyz-d65 1 0 0 / none)",
        ]:
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))
                self.assertEqual(cell(
                    f"#445566;background-color:{bad}",
                    f"#112233;color:{bad}",
                    f"#778899;border:1px solid {bad}",
                ), baseline)

    def test_existing_color_syntaxes_preserved(self):
        for expr, expected in [
            ("red", "#ff0000"),
            ("#0f8", "#00ff88"),
            ("#ff000080", ("#ff0000", 128 / 255)),
            ("rgb(10 20 30 / 50%)", ("#0a141e", 0.5)),
            ("rgba(10, 20, 30, 0.5)", ("#0a141e", 0.5)),
            ("hsl(120 100% 50%)", "#00ff00"),
            ("hsla(120, 100%, 50%, 0.5)", ("#00ff00", 0.5)),
            ("hwb(0 0% 0%)", "#ff0000"),
            ("lab(50% none none)", "#777777"),
            ("lch(50% none none)", "#777777"),
            ("oklab(50% none none)", "#636363"),
            ("color(srgb 1 0 0)", "#ff0000"),
            ("color(xyz-d65 0 0 0)", "#000000"),
        ]:
            with self.subTest(expr=expr):
                self.assertEqual(css_color(expr), expected)
        html = (
            b'<div style="color:oklch(50% none none);background-color:transparent;'
            b'border:1px solid currentcolor">X</div>'
        )
        runs = layout(html, 320, 100)
        text_x = next(r for r in runs if r.get("text") == "X")
        self.assertEqual(text_x["color"], "#636363")
        self.assertEqual([f for r in runs for f in r.get("fills", ())], [])
        borders = [b for r in runs for b in r.get("borders", ())]
        self.assertEqual([line[3] for line in borders[0][4]], ["#636363"] * 4)


if __name__ == "__main__":
    unittest.main()
