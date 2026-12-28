"""段6ft　rgb() / rgba() の欠落成分と表セルでの合成。"""

import unittest

from kagami import css_color, layout
from test_stage6fp import cell


class RgbNoneTests(unittest.TestCase):
    def test_missing_components(self):
        # CSS Color 4 §4.4・§5.1: 直接描画では欠落成分 none を 0（明示 / none のアルファも 0）として扱う。
        for missing, explicit, expected in [
            ("rgb(none none none)", "rgb(0 0 0)", "#000000"),
            ("rgba(none none none)", "rgba(0 0 0)", "#000000"),
            ("rgb(255 none none)", "rgb(255 0 0)", "#ff0000"),
            ("rgb(none 128 none)", "rgb(0 128 0)", "#008000"),
            ("rgb(none none 255)", "rgb(0 0 255)", "#0000ff"),
            ("rgb(none 128 64)", "rgb(0 128 64)", "#008040"),
            ("rgb(100% none 50%)", "rgb(100% 0% 50%)", "#ff0080"),
            ("rgb(255 50% none)", "rgb(255 50% 0)", "#ff8000"),
            ("rgba(none 255 0)", "rgba(0 255 0)", "#00ff00"),
            ("RGB(NoNe 128 0 / 0.5)", "rgb(0 128 0 / 0.5)", ("#008000", 0.5)),
            ("RgBa(255 NONE none / 50%)", "rgba(255 0 0 / 50%)", ("#ff0000", 0.5)),
            ("rgb(255 0 0 / none)", "rgb(255 0 0 / 0)", ("#ff0000", 0.0)),
            ("rgba(none none none / NoNe)", "rgba(0 0 0 / 0)", ("#000000", 0.0)),
            ("rgb(300 none -20)", "rgb(255 0 0)", "#ff0000"),
            ("rgb(150% none -10% / 120%)", "rgb(255 0 0 / 1)", "#ff0000"),
        ]:
            with self.subTest(missing=missing):
                self.assertEqual(css_color(missing), expected)
                self.assertEqual(css_color(explicit), expected)

    def test_issue_378(self):
        runs = cell("rgb(none 128 0 / 0.5)", "rgba(255 none none / 0.5)", "rgb(0 0 none / 50%)")
        expected_runs = cell("rgb(0 128 0 / 0.5)", "rgba(255 0 0 / 0.5)", "rgb(0 0 0 / 50%)")
        self.assertEqual(runs, expected_runs)
        self.assertEqual([f[4] for r in runs for f in r.get("fills", ())], ["#80c080"])
        a = next(r for r in runs if r.get("text") == "A")
        self.assertEqual(a["color"], "#ff8080")
        self.assertEqual([line[3] for line in a["borders"][0][4]], ["#808080"] * 4)

    def test_alpha_and_column_background(self):
        table = '<col style="background-color:blue">'
        for fn in ("rgb", "rgba"):
            for alpha, value in [("none", 0), ("0", 0), ("-0.5", 0), ("50%", 0.5), ("0.5", 0.5), ("1", 1), ("120%", 1), ("1.5", 1)]:
                with self.subTest(fn=fn, alpha=alpha):
                    color = f"{fn}(255 none none / {alpha})"
                    rgba = f"rgba(255,0,0,{value})"
                    self.assertEqual(cell(color, color, color, table=table), cell(rgba, rgba, rgba, table=table))
        runs = cell("rgb(255 none none / .5)", "black", "black", opacity=0.5, table=table)
        self.assertEqual([f[4] for r in runs for f in r.get("fills", ())][-1], "#4000bf")

    def test_invalid_declarations(self):
        baseline = cell("#445566", "#112233", "#778899")
        for bad in [
            # レガシーなカンマ区切り形式では none 不可
            "rgb(none, 0, 0)",
            "rgb(0, none, 0)",
            "rgb(0, 0, none)",
            "rgb(255, 0, 0, none)",
            "rgba(none, 0, 0, 0.5)",
            "rgba(255, 0, 0, none)",
            # 相対色構文は対象外
            "color(from red --custom none g b)",
            "color(from red --custom r g b / none)",
            # 成分不足・余分・区切り混在
            "rgb(none none)",
            "rgb(none none none none)",
            "rgb(none 0 0 0.5)",
            "rgb(none 0 0 /)",
            "rgb(none 0 0 / none 1)",
            "rgb(none 0 0 / none / 1)",
            "rgb(none, 0, 0 / 0.5)",
            "rgb(none 0 0, 0.5)",
            # 未知の単位・不正トークン
            "rgb(none 10px 0)",
            "rgb(none% 0 0)",
            "rgb(-none 0 0)",
            "rgb(+none 0 0)",
            "rgb(255 0 0 / none%)",
            "rgb(255 0 0 / 0.5px)",
            "rgb (none 0 0)",
            # 非有限の値
            "rgb(none 1e500 0)",
            "rgb(none -1e500 0)",
            "rgb(none 0 NaN)",
            "rgb(none 0 0 / inf)",
            "rgb(none 0 0 / 1e500)",
            "rgb(none 0 0 / -1e500)",
            "rgb(none 0 0 / NaN)",
            # 他の色関数の none 成分は対象外で無効のまま
            "hsl(none, 50%, 50%)",
            "hsla(none, 50%, 50%, 0.5)",
            "hwb(none, 0%, 0%)",
            "color(srgb, none, 0, 0)",
            "color(xyz-d65 1 0 0 / none%)",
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
            ("rgb(10, 20, 30)", "#0a141e"),
            ("rgba(10, 20, 30, 0.5)", ("#0a141e", 0.5)),
            ("rgb(10 20 30 / 50%)", ("#0a141e", 0.5)),
            ("hsl(120 100% 50%)", "#00ff00"),
            ("hsla(120, 100%, 50%, 0.5)", ("#00ff00", 0.5)),
            ("hwb(0 0% 0%)", "#ff0000"),
            ("lab(50% none none)", "#777777"),
            ("lch(50% none none)", "#777777"),
            ("oklab(50% none none)", "#636363"),
            ("oklch(50% none none)", "#636363"),
            ("color(srgb 1 0 0)", "#ff0000"),
            ("color(xyz-d65 0 0 0)", "#000000"),
        ]:
            with self.subTest(expr=expr):
                self.assertEqual(css_color(expr), expected)
        html = (
            b'<div style="color:rgb(255 none none);background-color:transparent;'
            b'border:1px solid currentcolor">X</div>'
        )
        runs = layout(html, 320, 100)
        text_x = next(r for r in runs if r.get("text") == "X")
        self.assertEqual(text_x["color"], "#ff0000")
        self.assertEqual([f for r in runs for f in r.get("fills", ())], [])
        borders = [b for r in runs for b in r.get("borders", ())]
        self.assertEqual([line[3] for line in borders[0][4]], ["#ff0000"] * 4)


if __name__ == "__main__":
    unittest.main()
