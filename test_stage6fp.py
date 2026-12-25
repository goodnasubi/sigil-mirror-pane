"""段6fp　lab() の none 成分（欠落成分）の変換と合成。"""

import unittest

from kagami import css_color, layout


def cell(background, text, border, *, opacity=1, table=""):
    html = (
        f'<table style="border-collapse:separate;border-spacing:0">{table}<tr>'
        f'<td style="background-color:{background};color:{text};'
        f'border:1px solid {border};opacity:{opacity}">A</td><td>B</td></tr></table>'
    )
    return layout(html.encode(), 320, 100)


class LabNoneTests(unittest.TestCase):
    def test_none_components_match_explicit_zero_and_case_insensitive(self):
        # CSS Color 4 §4.2・§4.4: 欠落成分（none）は直接描画・sRGB 変換で 0 として扱う。
        cases = [
            ("lab(none none none)", "lab(0% 0 0)", "#000000"),
            ("lab(100% none none)", "lab(100% 0 0)", "#ffffff"),
            ("lab(50% none none)", "lab(50% 0 0)", "#777777"),
            ("lab(none 20 -30)", "lab(0% 20 -30)", "#12002f"),
            ("lab(80% none 40)", "lab(80% 0 40)", "#d9c57a"),
            ("lab(50% 40 none)", "lab(50% 40 0)", "#b35979"),
            ("lab(none 50% none)", "lab(0% 50% 0)", "#420004"),
            ("lab(none none -50%)", "lab(0% 0 -50%)", "#00085c"),
            ("lab(50% none none / 0.5)", "lab(50% 0 0 / 0.5)", ("#777777", 0.5)),
            ("lab(none 20 -30 / 0.5)", "lab(0% 20 -30 / 0.5)", ("#12002f", 0.5)),
            ("lab(80% none 40 / 50%)", "lab(80% 0 40 / 50%)", ("#d9c57a", 0.5)),
            ("lab(50% 0 0 / none)", "lab(50% 0 0 / 0)", ("#777777", 0.0)),
            ("lab(none none none / none)", "lab(0% 0 0 / 0)", ("#000000", 0.0)),
            ("lab(50% none none / 1)", "lab(50% 0 0)", "#777777"),
            ("lab(50% none none / 120%)", "lab(50% 0 0)", "#777777"),
            ("lab(50% none none / -0.5)", "lab(50% 0 0 / 0)", ("#777777", 0.0)),
            ("LAB(50% NONE None / 50%)", "lab(50% 0 0 / 0.5)", ("#777777", 0.5)),
            ("LaB(100% nOnE NONE / nOnE)", "lab(100% 0 0 / 0)", ("#ffffff", 0.0)),
        ]
        for with_none, explicit_zero, expected in cases:
            with self.subTest(expr=with_none):
                self.assertEqual(css_color(with_none), expected)
                self.assertEqual(css_color(with_none), css_color(explicit_zero))

    def test_min_repro_cell_colors_and_borders(self):
        runs_none = cell(
            "lab(50% none none / 0.5)",
            "lab(none 20 -30 / 0.5)",
            "lab(80% none 40 / 50%)",
        )
        runs_zero = cell(
            "lab(50% 0 0 / 0.5)",
            "lab(0% 20 -30 / 0.5)",
            "lab(80% 0 40 / 50%)",
        )
        self.assertEqual(runs_none, runs_zero)
        fills = [f for r in runs_none for f in r.get("fills", ())]
        self.assertEqual(len(fills), 1)
        self.assertEqual(fills[0][4], "#bbbbbb")
        text_a = next(r for r in runs_none if r.get("text") == "A")
        self.assertEqual(text_a["color"], "#888097")
        borders = [b for r in runs_none for b in r.get("borders", ())]
        self.assertEqual(len(borders), 1)
        self.assertEqual([line[3] for line in borders[0][4]], ["#ece2bc"] * 4)

    def test_alpha_zero_one_none_opacity_and_table_column_background(self):
        table = '<col style="background-color:blue">'
        # アルファ 1 は不透明色と一致
        self.assertEqual(
            cell("lab(50% none none / 1)", "lab(100% none none / 1)", "lab(none none none / 100%)"),
            cell("lab(50% 0 0)", "#ffffff", "#000000"),
        )
        # アルファ 0 と / none: 背景は transparent と一致、文字・枠は rgba(..., 0) と一致
        for alpha in ("0", "0%", "none", "NONE"):
            with self.subTest(alpha=alpha):
                self.assertEqual(
                    cell(
                        f"lab(50% none none / {alpha})",
                        f"lab(50% none none / {alpha})",
                        f"lab(50% none none / {alpha})",
                        table=table,
                    ),
                    cell(
                        "transparent",
                        "rgba(119,119,119,0)",
                        "rgba(119,119,119,0)",
                        table=table,
                    ),
                )
        # opacity 併用で両方のアルファが掛け合わされ、表列背景（青）と合成される
        runs = cell("lab(100% none none / 0.5)", "black", "black", opacity=0.5, table=table)
        self.assertEqual(
            runs,
            cell("rgba(255,255,255,0.5)", "black", "black", opacity=0.5, table=table),
        )
        self.assertEqual([f[4] for r in runs for f in r.get("fills", ())][-1], "#4040ff")

    def test_invalid_lab_and_other_color_functions_none_ignored(self):
        invalids = [
            # lab() 自体の不正宣言
            "lab()",
            "lab(none none)",
            "lab(none none none none)",
            "lab(50%, none, none)",
            "lab(none, none, none, 0.5)",
            "lab(from red none a b)",
            "lab(50% none none /)",
            "lab(50% none none / none 1)",
            "lab(50% none none / 0.5 / 1)",
            "lab(none% 0 0)",
            "lab(-none 0 0)",
            "lab(+none 0 0)",
            "lab(50% nonepx 0)",
            "lab(50% 0 nonenone)",
            "lab(50% 0 0 / none%)",
            "lab(1e500 none none)",
            "lab(50% none 1e500)",
            "lab(50% none none / inf)",
            "lab(50% none none / NaN)",
            # 他の色関数の none 成分は本段対象外で無効のまま
            "rgb(none 0 0)",
            "rgba(none 0 0 / 0.5)",
            "hsl(none 50% 50%)",
            "hsla(none 50% 50% / 0.5)",
            "hwb(none 0% 0%)",
            "lch(none 0 0)",
            "lch(50% 20 30 / none)",
            "oklab(none 0 0)",
            "oklab(50% 0.1 -0.05 / none)",
            "oklch(none 0 0)",
            "color(srgb none 0 0)",
            "color(srgb-linear none 0 0)",
            "color(display-p3 none 0 0)",
            "color(a98-rgb none 0 0)",
            "color(prophoto-rgb none 0 0)",
            "color(rec2020 none 0 0)",
            "color(xyz none 0 0)",
            "color(xyz-d50 none 0 0)",
            "color(xyz-d65 none 0 0)",
            "color(xyz-d65 1 0 0 / none)",
        ]
        baseline = cell("#445566", "#112233", "#778899")
        for bad in invalids:
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))
                runs = cell(
                    f"#445566;background-color:{bad}",
                    f"#112233;color:{bad}",
                    f"#778899;border:1px solid {bad}",
                )
                self.assertEqual(runs, baseline)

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
            ("lab(50% 40 59.5)", "#bf5700"),
            ("lch(50% 0 0)", "#777777"),
            ("oklab(100% 0 0)", "#ffffff"),
            ("oklch(0% 0 0)", "#000000"),
            ("color(srgb 1 0 0)", "#ff0000"),
            ("color(srgb-linear 0 1 0)", "#00ff00"),
            ("color(display-p3 0 0 1)", "#0000ff"),
            ("color(a98-rgb 0 0 0)", "#000000"),
            ("color(prophoto-rgb 0 0 0)", "#000000"),
            ("color(rec2020 0 0 0)", "#000000"),
            ("color(xyz 0 0 0)", "#000000"),
            ("color(xyz-d50 0 0 0)", "#000000"),
            ("color(xyz-d65 0 0 0)", "#000000"),
        ]:
            with self.subTest(expr=expr):
                self.assertEqual(css_color(expr), expected)
        # transparent・currentcolor の現行維持
        html = (
            b'<div style="color:lab(50% none none);background-color:transparent;'
            b'border:1px solid currentcolor">X</div>'
        )
        runs = layout(html, 320, 100)
        text_x = next(r for r in runs if r.get("text") == "X")
        self.assertEqual(text_x["color"], "#777777")
        self.assertEqual([f for r in runs for f in r.get("fills", ())], [])
        borders = [b for r in runs for b in r.get("borders", ())]
        self.assertEqual([line[3] for line in borders[0][4]], ["#777777"] * 4)


if __name__ == "__main__":
    unittest.main()
