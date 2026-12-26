"""段6fr　oklab() の欠落成分と表セルでの合成。"""

import unittest

from kagami import css_color
from test_stage6fp import cell


class OklabNoneTests(unittest.TestCase):
    def test_missing_components(self):
        # Oklab → LMS → 線形 sRGB の直接行列で独立検算（XYZ を経由しない）。
        for missing, explicit, expected in [
            ("none none none", "0% 0 0", "#000000"),
            ("100% none none", "100% 0 0", "#ffffff"),
            ("50% none none", "50% 0 0", "#636363"),
            ("none 0.1 -0.05", "0 0.1 -0.05", "#000001"),
            ("50% NONE -0.05", "50% 0 -0.05", "#586280"),
            ("50% 25% none", "50% 0.1 0", "#904961"),
            ("none 0.1 none", "0 0.1 0", "#010000"),
            ("NoNe none -25%", "0 0 -0.1", "#02000c"),
            ("50% 0 0 / none", "50% 0 0 / 0", ("#636363", 0.0)),
            ("none none none / NoNe", "0 0 0 / 0", ("#000000", 0.0)),
        ]:
            with self.subTest(missing=missing):
                self.assertEqual(css_color(f"OkLaB({missing})"), expected)
                self.assertEqual(css_color(f"oklab({explicit})"), expected)

    def test_issue_373(self):
        runs = cell("oklab(50% none none / 0.5)", "oklab(none 0.1 -0.1 / 0.5)", "oklab(80% none -0.05 / 50%)")
        self.assertEqual([f[4] for r in runs for f in r.get("fills", ())], ["#b1b1b1"])
        a = next(r for r in runs if r.get("text") == "A")
        self.assertEqual(a["color"], "#808084")
        self.assertEqual([line[3] for line in a["borders"][0][4]], ["#d8deef"] * 4)

    def test_alpha_and_column_background(self):
        table = '<col style="background-color:blue">'
        for alpha, value in [("none", 0), ("0", 0), ("-0.5", 0), ("50%", .5), ("1", 1), ("120%", 1)]:
            with self.subTest(alpha=alpha):
                color = f"oklab(100% none none / {alpha})"
                rgba = f"rgba(255,255,255,{value})"
                self.assertEqual(cell(color, color, color, table=table), cell(rgba, rgba, rgba, table=table))
        runs = cell("oklab(100% none none / .5)", "black", "black", opacity=.5, table=table)
        self.assertEqual([f[4] for r in runs for f in r.get("fills", ())][-1], "#4040ff")

    def test_invalid_declarations(self):
        baseline = cell("#445566", "#112233", "#778899")
        for bad in [
            "oklab(50%, none, none)", "oklab(from red none a b)", "oklab(none none)",
            "oklab(none none none none)", "oklab(none 20 10px)", "oklab(none% 0 0)",
            "oklab(50% none nonepx)", "oklab(none 1e500 0)", "oklab(50% none NaN)",
            "oklab(50% none none / inf)", "oklab(50% none none / none%)",
            "oklab(none none none / none 1)", "oklab(none none none / none / 1)",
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
