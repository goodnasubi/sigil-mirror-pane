"""段6fc　lab() の色構文と段6ey/6ez/6fa/6fbの合成経路への接続の回帰。"""

import unittest

from kagami import layout


def fills(runs):
    return [f for r in runs for f in r.get("fills", ())]


def borders(runs):
    return [b for r in runs for b in r.get("borders", ())]


def text_run(runs, text):
    return next(r for r in runs if r.get("text") == text)


def colors_of(values):
    html = "".join(f'<p style="color:{val}">c{idx}</p>' for idx, val in enumerate(values))
    runs = layout(html.encode(), 320, 100)
    return [text_run(runs, f"c{idx}")["color"] for idx in range(len(values))]


class LabColorSyntaxTests(unittest.TestCase):
    def test_minimal_repro_table_cell(self):
        # 最小再現: セルAの背景(lab(50% 20 -30 / 0.5) = #856caa, a=0.5 -> 白下地で #c2b6d5)・
        # 文字(lab(30% 40 20 / 0.5) = #80242a, a=0.5 -> #c09294)・
        # 枠(lab(60% -30 40 / 50%) = #6a9e45, a=0.5 -> #b5cfa2) が白下地と合成され、セルBは既定色のまま。
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:lab(50% 20 -30 / 0.5);'
            'color:lab(30% 40 20 / 0.5);'
            'border:1px solid lab(60% -30 40 / 50%)">A</td>'
            '<td>B</td></tr></table>'
        )
        runs = layout(html.encode(), 320, 100)
        self.assertEqual(fills(runs), [[0, 0, 32, 22, "#c2b6d5"]])
        a = text_run(runs, "A")
        self.assertEqual(a["color"], "#c09295")
        self.assertFalse(a.get("background"))
        self.assertEqual([line[3] for line in borders(runs)[0][4]], ["#b5cfa2"] * 4)
        self.assertEqual(text_run(runs, "B")["color"], "#000000")

    def test_forms_across_properties(self):
        # 空白区切り＋/ のアルファ、L の割合・数値、a・b の数値・割合（±100% = ±125）、大文字小文字、
        # 16進表記・色名・rgba() との対照。color / background-color / 枠色のすべてで同じ。
        cases = [
            ("m1", "lab(50% 20 -30)", "#856caa"),
            ("m2", "lab(50 20 -30)", "#856caa"),
            ("m3", "lab(50% 16% -24%)", "#856caa"),
            ("m4", "lab(50% 20 -30 / 0.5)", "#c2b6d5"),
            ("m5", "lab(50% 20 -30/50%)", "#c2b6d5"),
            ("m6", "LAB(29.69% 44.888% -29.04%)", "#800080"),
            ("m7", "Lab(  29.69   56.11   -36.3  )", "#800080"),
            ("hex_ref", "#800080", "#800080"),
            ("named_ref", "purple", "#800080"),
            ("rgba_ref", "rgba(133, 108, 170, 0.5)", "#c2b6d5"),
        ]
        html = "".join(
            f'<p style="color:{val};background-color:{val};border:1px solid {val}">{label}</p>'
            for label, val, _ in cases
        )
        runs = layout(html.encode(), 320, 100)
        b_list = borders(runs)
        self.assertEqual(len(b_list), len(cases))
        for idx, (label, _val, exp) in enumerate(cases):
            with self.subTest(label=label):
                run = text_run(runs, label)
                self.assertEqual(run["color"], exp)
                self.assertEqual(run.get("background"), exp)
                self.assertEqual([line[3] for line in b_list[idx][4]], [exp] * 4)

    def test_achromatic_and_spec_samples(self):
        # 代表値（白・黒・灰色）と CSS Color Module Level 4 §9.3 の例 (ex-lab-samples) が一致すること。
        cases = [
            ("lab(100% 0 0)", "#ffffff"),
            ("lab(100 0 0)", "#ffffff"),
            ("white", "#ffffff"),
            ("lab(0% 0 0)", "#000000"),
            ("lab(0 0 0)", "#000000"),
            ("black", "#000000"),
            ("lab(50% 0 0)", "#777777"),
            ("lab(53.585% 0 0)", "#808080"),
            ("gray", "#808080"),
            ("lab(29.2345% 39.3825 20.0664)", "#7d2329"),
            ("lab(52.2345 40.1645 59.9971)", "#c65d06"),
            ("lab(60.2345 -5.3654 58.956)", "#9d9318"),
            ("lab(62.2345% -34.9638 47.7721)", "#68a639"),
            ("lab(67.5345 -8.6911 -41.6019)", "#62acef"),
            ("lab(29.69% 44.888% -29.04%)", "#800080"),
        ]
        self.assertEqual(colors_of([v for v, _ in cases]), [e for _, e in cases])

    def test_lightness_clamping_and_out_of_gamut(self):
        # 明度 L は 0 未満を 0、100 超を 100 に切り詰める。
        self.assertEqual(
            colors_of(["lab(-20% 0 0)", "lab(-50 0 0)", "lab(120% 0 0)", "lab(150 0 0)"]),
            ["#000000", "#000000", "#ffffff", "#ffffff"],
        )
        self.assertEqual(
            colors_of(["lab(-10% 20 -30)", "lab(0% 20 -30)"]),
            colors_of(["lab(0% 20 -30)", "lab(0% 20 -30)"]),
        )
        self.assertEqual(
            colors_of(["lab(150% 20 -30)", "lab(100% 20 -30)"]),
            colors_of(["lab(100% 20 -30)", "lab(100% 20 -30)"]),
        )
        # sRGB ガマット外（a・b の大きな値・割合 100% 超・極端な有限値）は最終 RGB を 0〜1 に切り詰める。
        self.assertEqual(
            colors_of([
                "lab(50% 125 125)",
                "lab(50% 100% 100%)",
                "lab(80% -125 125)",
                "lab(80% -100% 100%)",
                "lab(50% 160 160)",
                "lab(50% 1e200 0)",
            ]),
            ["#ff0000", "#ff0000", "#00f400", "#00f400", "#ff0000", "#ff00ff"],
        )

    def test_alpha_clamping_and_equivalence(self):
        # アルファの範囲外切り詰め。
        html = (
            '<div style="background-color:yellow">'
            '<p style="color:lab(0% 0 0 / 1.5);background-color:lab(29.69% 44.888% -29.04% / 200%)">hi</p>'
            '<p style="color:lab(0% 0 0 / -0.5);border:1px solid lab(100% 0 0 / -20%)">lo</p>'
            '</div>'
        )
        runs = layout(html.encode(), 320, 100)
        hi = text_run(runs, "hi")
        self.assertEqual((hi["color"], hi["background"]), ("#000000", "#800080"))
        lo = text_run(runs, "lo")
        self.assertEqual(lo["color"], "#ffff00")
        self.assertEqual([line[3] for line in borders(runs)[0][4]], ["#ffff00"] * 4)

    def test_alpha_zero_and_alpha_one_equivalence(self):
        # アルファ1は同値の不透明色と一致、背景色のアルファ0は transparent と同じ、
        # 文字色・枠色のアルファ0は同値の rgba(..., 0) と同じ合成結果。
        html = (
            '<div style="background-color:yellow">'
            '<p style="background-color:red;background-color:lab(50% 20 -30 / 0);'
            'color:lab(50% 20 -30 / 0);border:1px solid lab(60% -30 40 / 0%)">zero</p>'
            '<p style="background-color:red;background-color:transparent;'
            'color:rgba(133,108,170,0);border:1px solid rgba(106,158,69,0)">zero_ref</p>'
            '<p style="background-color:lab(29.69% 44.888% -29.04% / 1);'
            'color:lab(50% 20 -30 / 100%);border:1px solid lab(0% 0 0 / 1)">one</p>'
            '<p style="background-color:#800080;color:#856caa;border:1px solid #000000">one_ref</p>'
            '</div>'
        )
        runs = layout(html.encode(), 320, 100)
        b_list = borders(runs)
        z, zref = text_run(runs, "zero"), text_run(runs, "zero_ref")
        self.assertEqual(z["background"], "#ffff00")
        self.assertEqual(z["color"], zref["color"])
        self.assertEqual(b_list[0][4], b_list[1][4])
        o, oref = text_run(runs, "one"), text_run(runs, "one_ref")
        self.assertEqual((o["color"], o["background"]), (oref["color"], oref["background"]))
        self.assertEqual(b_list[2][4], b_list[3][4])

    def test_invalid_lab_declarations_ignored_without_error(self):
        # 不正な宣言はその宣言だけが無視され、後続の規則が効き ViewerError にならない。
        invalids = [
            "lab()",
            "lab(50% 20)",
            "lab(50% 20 -30 0.5)",
            "lab(50%, 20, -30)",
            "lab(50%, 20, -30, 0.5)",
            "lab(50% 20, -30)",
            "lab(50% 20 -30 / 0.5, 1)",
            "laba(50% 20 -30)",
            "color(from red --custom r g b)",
            "lab(50% 20 -30 /)",
            "lab(50% 20 -30 / 0.5 1)",
            "lab(50% 20 -30 / 0.5 / 1)",
            "lab(50px 20 -30)",
            "lab(50deg 20 -30)",
            "lab(50% 20px -30)",
            "lab(50% 20 -30deg)",
            "lab(50% 20 -30 / 0.5px)",
            "lab(none% 20 -30)",
            "lab(50% -none -30)",
            "lab(50% 20 nonepx)",
            "lab(50% 20 -30 / none%)",
            "lab (50% 20 -30)",
            "lab(1e500 20 -30)",
            "lab(50% 1e500 -30)",
            "lab(50% 20 -1e500)",
            "lab(50% 1.5e308% -30)",
            "lab(50% 20 -30 / 1e500)",
            "lab(50%20 -30)",
        ]
        html = "".join(
            f'<p style="color:#112233;color:{bad};background-color:#445566;background-color:{bad};'
            f'border:1px solid #778899;border:1px solid {bad}">i{idx}</p>'
            for idx, bad in enumerate(invalids)
        ) + (
            '<p style="color:#112233;border:1px solid #778899;color:lab(50% 20 -30">unclosed</p>'
            '<p style="color:lab(50%, 20, -30);color:lab(100% 0 0)">after_bad</p>'
        )
        runs = layout(html.encode(), 320, 100)
        b_list = borders(runs)
        self.assertEqual(len(b_list), len(invalids) + 1)
        for idx, bad in enumerate(invalids):
            with self.subTest(bad=bad):
                r = text_run(runs, f"i{idx}")
                self.assertEqual(r["color"], "#112233")
                self.assertEqual(r["background"], "#445566")
                self.assertEqual([line[3] for line in b_list[idx][4]], ["#778899"] * 4)
        self.assertEqual(text_run(runs, "unclosed")["color"], "#112233")
        self.assertEqual([line[3] for line in b_list[-1][4]], ["#778899"] * 4)
        self.assertEqual(text_run(runs, "after_bad")["color"], "#ffffff")

    def test_combined_with_opacity_and_inheritance(self):
        # opacity との併用（両方のアルファが掛け合わされる）、および color の継承。
        # 黄下地(#ffff00) に対し alpha = 0.5 * 0.5 = 0.25:
        #   bg lab(50% 125 125 / 0.5) (#ff0000) -> #ffbf00
        #   color lab(0% 0 0 / 0.5) (#000000) -> #bfbf00
        #   border lab(29.69% 44.888% -29.04% / 50%) (#800080) -> #dfbf20
        # 継承: color lab(0% 0 0 / 0.5) (#000000, a=0.5) on #ffff00 -> #808000
        html = (
            '<div style="background-color:yellow">'
            '<p style="background-color:lab(50% 125 125 / 0.5);color:lab(0% 0 0 / 0.5);'
            'border:1px solid lab(29.69% 44.888% -29.04% / 50%);opacity:0.5">combo</p>'
            '<div style="color:lab(0% 0 0 / 0.5)">'
            '<p style="border:1px solid">inherit</p>'
            '</div>'
            '</div>'
        )
        runs = layout(html.encode(), 320, 100)
        combo = text_run(runs, "combo")
        self.assertEqual(combo["background"], "#ffbf00")
        self.assertEqual(combo["color"], "#bfbf00")
        b_list = borders(runs)
        self.assertEqual([line[3] for line in b_list[0][4]], ["#dfbf20"] * 4)
        inh = text_run(runs, "inherit")
        self.assertEqual(inh["color"], "#808000")
        self.assertEqual([line[3] for line in b_list[1][4]], ["#808000"] * 4)

    def test_table_cell_background_layer_compositing(self):
        # 表・列グループ・列・行グループ・行・セルの重なり順で下地の色と合成される。
        # lab(50% 125 125 / 0.5) は #ff0000, a=0.5 なので段6fa/6fbと同じ期待値になる。
        cases = [
            ("<tr>", "#ff8000"),
            ('<colgroup style="background-color:purple"><col></colgroup><tr>', "#c00040"),
            ('<col style="background-color:blue"><tr>', "#800080"),
            ('<col style="background-color:blue"><tbody style="background-color:green"><tr>', "#804000"),
            ('<col style="background-color:blue"><tr style="background-color:green">', "#804000"),
        ]
        for layers, expected in cases:
            with self.subTest(layers=layers):
                html = (
                    f'<table style="height:60px;background-color:yellow">{layers}'
                    '<td style="background-color:lab(50% 125 125 / 0.5)">A</td><td>B</td></tr></table>'
                )
                runs = layout(html.encode(), 320, 100)
                cell_fills = [c for l, t, r, b, c in fills(runs) if l == t == 0]
                self.assertEqual(cell_fills[-1], expected)
                self.assertFalse(text_run(runs, "A").get("background"))

    def test_table_cell_alpha_zero_and_opacity_combo(self):
        html_zero = (
            '<table style="background-color:yellow"><col style="background-color:blue">'
            '<tr><td style="background-color:lab(50% 125 125 / 0)">A</td></tr></table>'
        )
        runs_zero = layout(html_zero.encode(), 320, 100)
        self.assertEqual(fills(runs_zero)[-1][4], "#0000ff")
        self.assertFalse(text_run(runs_zero, "A").get("background"))
        html_combo = (
            '<table style="background-color:yellow"><col style="background-color:blue">'
            '<tr><td style="background-color:lab(50% 125 125 / 0.5);opacity:0.5">A</td></tr></table>'
        )
        runs_combo = layout(html_combo.encode(), 320, 100)
        self.assertEqual([c for l, t, r, b, c in fills(runs_combo) if l == t == 0][-1], "#4000bf")
        self.assertFalse(text_run(runs_combo, "A").get("background"))

    def test_border_color_shorthand_and_sides(self):
        html = (
            '<p style="border-style:solid;border-width:1px;'
            'border-color:lab(50% 125 125 / 0.5) lab(0% 0 0 / 0.5)">A</p>'
        )
        runs = layout(html.encode(), 320, 100)
        self.assertEqual(
            [line[3] for line in borders(runs)[0][4]],
            ["#ff8080", "#808080", "#ff8080", "#808080"],
        )

    def test_existing_color_syntaxes_unchanged(self):
        # 現行維持: 色名・16進・rgb()・hsl()・hwb()・transparent と、未対応の他の色関数（color() 等）は従来のまま。
        # （lch() は段6fd、oklab() は段6fe、oklch() は段6ffで対応済みのため、未対応代表例を color() へ差し替え）
        self.assertEqual(
            colors_of([
                "red",
                "#0f0",
                "#0000ff",
                "rgb(0 128 0 / 0.5)",
                "hsl(120 100% 25% / 0.5)",
                "hwb(120 0% 50% / 0.5)",
            ]),
            ["#ff0000", "#00ff00", "#0000ff", "#80c080", "#80c080", "#80c080"],
        )
        runs = layout(
            '<p style="color:#112233;color:color(xyz-unknown 1 0 0)">a</p>'
            '<p style="color:#112233;color:lab(50% 125 125 / 0.5) !important">b</p>'.encode(),
            320, 100,
        )
        self.assertEqual(text_run(runs, "a")["color"], "#112233")
        self.assertEqual(text_run(runs, "b")["color"], "#ff8080")


if __name__ == "__main__":
    unittest.main()
