"""段6fq　lch() の欠落成分と表セルでの合成。"""

import unittest

from kagami import css_color
from test_stage6fp import cell


class LchNoneTests(unittest.TestCase):
    def test_missing_components(self):
        # Lab → XYZ D50 → sRGB（D50 基準の逆行列で独立検算）。
        for missing, explicit, expected in [
            ("none none none", "0% 0 0", "#000000"),
            ("100% none none", "100% 0 0", "#ffffff"),
            ("50% none none", "50% 0 0", "#777777"),
            ("none 30 120", "0 30 120", "#000a00"),
            ("50% none 120", "50% 0 120", "#777777"),
            ("50% 30 none", "50% 30 0deg", "#a66278"),
            ("NoNe 20% 40deg", "0 30 40", "#2a0000"),
            ("none 30 none", "0 30 0", "#2a0002"),
            ("80% NONE .5turn", "80% 0 180", "#c6c6c6"),
            ("50% 0 0 / none", "50% 0 0 / 0", ("#777777", 0.0)),
            ("none none none / NoNe", "0 0 0 / 0", ("#000000", 0.0)),
        ]:
            with self.subTest(missing=missing):
                self.assertEqual(css_color(f"LcH({missing})"), expected)
                self.assertEqual(css_color(f"lch({explicit})"), expected)

    def test_issue_371(self):
        runs = cell("lch(50% none none / 0.5)", "lch(none 30 40 / 0.5)", "lch(80% none 120 / 50%)")
        self.assertEqual([f[4] for r in runs for f in r.get("fills", ())], ["#bbbbbb"])
        a = next(r for r in runs if r.get("text") == "A")
        self.assertEqual(a["color"], "#948080")
        self.assertEqual([line[3] for line in a["borders"][0][4]], ["#e2e2e2"] * 4)

    def test_alpha_and_column_background(self):
        table = '<col style="background-color:blue">'
        for alpha, value in [("none", 0), ("0", 0), ("-0.5", 0), ("50%", .5), ("1", 1), ("120%", 1)]:
            with self.subTest(alpha=alpha):
                color = f"lch(100% none none / {alpha})"
                rgba = f"rgba(255,255,255,{value})"
                self.assertEqual(cell(color, color, color, table=table), cell(rgba, rgba, rgba, table=table))
        runs = cell("lch(100% none none / .5)", "black", "black", opacity=.5, table=table)
        self.assertEqual([f[4] for r in runs for f in r.get("fills", ())][-1], "#4040ff")

    def test_invalid_declarations(self):
        baseline = cell("#445566", "#112233", "#778899")
        for bad in [
            "lch(50%, none, none)", "lch(from red none c h)", "lch(none none)",
            "lch(none none none none)", "lch(none 20 10px)", "lch(none% 0 0)",
            "lch(50% none nonedeg)", "lch(none 1e500 0)", "lch(50% none NaN)",
            "lch(50% none none / inf)", "lch(50% none none / none%)",
            "lch(none none none / none 1)", "lch(none none none / none / 1)",
            "oklch(50% none none)", "rgb(none 0 0)", "color(srgb 1 0 0 / none)",
        ]:
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))
                self.assertEqual(cell(
                    f"#445566;background-color:{bad}",
                    f"#112233;color:{bad}",
                    f"#778899;border:1px solid {bad}",
                ), baseline)


if __name__ == "__main__":
    unittest.main()
