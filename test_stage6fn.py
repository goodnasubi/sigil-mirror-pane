"""段6fn　color(xyz-d50 …) の色構文と段6ey〜6fmの合成経路への接続の回帰。"""

import unittest

from kagami import css_color, layout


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


class ColorXyzD50SyntaxTests(unittest.TestCase):
    def test_minimal_repro_table_cell(self):
        # 最小再現: セルAの背景(color(xyz-d50 0.4361 0.2225 0.0139) = sRGB の赤 #ff0000, a=0.5 -> 白下地で #ff8080)・
        # 文字(color(xyz-d50 0.1430 0.0606 0.7139) = #0000ff, a=0.5 -> #8080ff)・
        # 枠(color(xyz-d50 0.3851 0.7169 0.0971) = #00ff00, a=0.5 -> #80ff80) が白下地と合成され、セルBは既定色のまま。
        self.assertEqual(
            (
                css_color("color(xyz-d50 0.4361 0.2225 0.0139)"),
                css_color("color(xyz-d50 0.1430 0.0606 0.7139)"),
                css_color("color(xyz-d50 0.3851 0.7169 0.0971)"),
            ),
            ("#ff0000", "#0000ff", "#00ff00"),
        )
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:color(xyz-d50 0.4361 0.2225 0.0139 / 0.5);'
            'color:color(xyz-d50 0.1430 0.0606 0.7139 / 0.5);'
            'border:1px solid color(xyz-d50 0.3851 0.7169 0.0971 / 50%)">A</td>'
            '<td>B</td></tr></table>'
        )
        ref = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:rgba(255,0,0,0.5);'
            'color:rgba(0,0,255,0.5);'
            'border:1px solid rgba(0,255,0,0.5)">A</td>'
            '<td>B</td></tr></table>'
        )
        runs = layout(html.encode(), 320, 100)
        ref_runs = layout(ref.encode(), 320, 100)
        self.assertEqual(fills(runs), fills(ref_runs))
        self.assertEqual(fills(runs), [[0, 0, 32, 22, "#ff8080"]])
        a = text_run(runs, "A")
        self.assertEqual(a["color"], text_run(ref_runs, "A")["color"])
        self.assertEqual(a["color"], "#8080ff")
        self.assertFalse(a.get("background"))
        self.assertEqual(borders(runs), borders(ref_runs))
        self.assertEqual([line[3] for line in borders(runs)[0][4]], ["#80ff80"] * 4)
        self.assertEqual(text_run(runs, "B")["color"], "#000000")

    def test_forms_across_properties(self):
        # 空白区切り＋/ のアルファ、数値・割合（100% = 1.0）、色空間名・関数名の大文字小文字、余分な空白、
        # 16進表記・色名・rgba() との対照。color / background-color / 枠色のすべてで同じ。
        cases = [
            ("m1", "color(xyz-d50 0.482 0.385 0.105)", "#ec8e56"),
            ("m2", "color(xyz-d50 48.2% 38.5% 10.5%)", "#ec8e56"),
            ("m3", "color(xyz-d50 0.482 38.5% 0.105)", "#ec8e56"),
            ("m4", "COLOR(XYZ-D50 0.482 0.385 0.105)", "#ec8e56"),
            ("m5", "Color(Xyz-D50 0.482 0.385 0.105)", "#ec8e56"),
            ("m6", "color(  xyz-d50   0.482   0.385   0.105  )", "#ec8e56"),
            ("m7", "color(xyz-d50 0.482 0.385 0.105 / 0.5)", "#f6c7ab"),
            ("m8", "color(xyz-d50 0.482 0.385 0.105/50%)", "#f6c7ab"),
            ("m9", "color(xyz-d50 .482 .385 .105)", "#ec8e56"),
            ("m10", "color(xyz-d50 4.82e-1 3.85e-1 1.05e-1)", "#ec8e56"),
            ("hex_ref", "#ec8e56", "#ec8e56"),
            ("named_ref", "red", "#ff0000"),
            ("rgba_ref", "rgba(236, 142, 86, 0.5)", "#f6c7ab"),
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

    def test_white_black_and_xyz_d50_ones(self):
        # 黒は色名と一致し、D50 白色点（X=0.96430, Y=1, Z=0.82510）は白に一致する。割合でも同じ（96.430% 100% 82.510%）。
        # color(xyz-d50 1 1 1) は白ではない（線形 sRGB は 1.0261 / 0.9709 / 1.2484）。期待値は仕様の Bradford 色順応
        # （D50->D65）と XYZ (D65) -> 線形 sRGB 有理数行列と sRGB 伝達関数から 500 桁の十進演算で独立に検算した
        # （255 倍の値は 255 / 251.710 / 255 -> #fffcff）。
        for value, ref in [
            ("color(xyz-d50 0 0 0)", "black"),
            ("color(xyz-d50 0% 0% 0%)", "black"),
            ("color(xyz-d50 0.96430 1 0.82510)", "white"),
            ("color(xyz-d50 96.430% 100% 82.510%)", "white"),
        ]:
            with self.subTest(value=value):
                self.assertEqual(css_color(value), css_color(ref))
        self.assertEqual(css_color("color(xyz-d50 1 1 1)"), "#fffcff")
        self.assertNotEqual(css_color("color(xyz-d50 1 1 1)"), css_color("white"))
        self.assertEqual(css_color("color(xyz-d50 100% 100% 100%)"), "#fffcff")
        self.assertEqual(css_color("color(XYZ-D50 1 1 1)"), "#fffcff")
        # 同じ成分でも color(xyz …)（D65）や color(srgb …) とは別の値になる。
        self.assertNotEqual(css_color("color(xyz-d50 1 1 1)"), css_color("color(xyz 1 1 1)"))
        self.assertNotEqual(css_color("color(xyz-d50 0.5 0.5 0.5)"), css_color("color(srgb 0.5 0.5 0.5)"))

    def test_in_gamut_chromatic_values_checked_against_spec_matrix(self):
        # 期待値は、仕様（CSS Color 4 §19）の Bradford 色順応（D50->D65）と XYZ (D65) -> 線形 sRGB 有理数行列と
        # sRGB 伝達関数から 500 桁の十進演算で独立に検算した。sRGB の原色の D50 XYZ は対応する sRGB 原色に一致する。
        cases = [
            ("color(xyz-d50 0.4361 0.2225 0.0139)", "#ff0000"),
            ("color(xyz-d50 0.3851 0.7169 0.0971)", "#00ff00"),
            ("color(xyz-d50 0.1430 0.0606 0.7139)", "#0000ff"),
            ("color(xyz-d50 0.482 0.385 0.105)", "#ec8e56"),
            ("color(xyz-d50 48.2% 38.5% 10.5%)", "#ec8e56"),
            ("color(xyz-d50 0.5 0.5 0.5)", "#beb9cf"),
            ("color(xyz-d50 0.25 0.4 0.1)", "#53c049"),
            ("color(xyz-d50 0.3 0.3 0.3)", "#9793a5"),
            ("color(xyz-d50 0.01 0.01 0.01)", "#1a191d"),
            ("color(xyz-d50 0.0031 0.0033 0.0036)", "#090b0e"),
        ]
        self.assertEqual(colors_of([v for v, _ in cases]), [e for _, e in cases])

    def test_out_of_gamut_and_component_clamping(self):
        # sRGB ガマット外は最終 RGB 成分を 0〜1 に切り詰める。範囲外成分・極端な有限値でも落ちない。
        self.assertEqual(
            colors_of([
                "color(xyz-d50 1 0 0)",
                "color(xyz-d50 0 1 0)",
                "color(xyz-d50 0 0 1)",
                "color(xyz-d50 1 1 0)",
                "color(xyz-d50 0.5 0 0.5)",
                "color(xyz-d50 0.2 0.3 0.9)",
                "color(xyz-d50 0.9 0.5 0.1)",
                "color(xyz-d50 2 -1 0.5)",
                "color(xyz-d50 200% -50% 50%)",
                "color(xyz-d50 1e200 -1e200 0)",
                "color(xyz-d50 1.5e308 0 -1.5e308)",
                "color(xyz-d50 -0 -0.0 +0)",
                "color(xyz-d50 +1 +0 0)",
            ]),
            ["#ff004c", "#00ff00", "#0033ff", "#fff800", "#ff00df", "#00abff", "#ff5055", "#ff00ff", "#ff00fb", "#ff00ff", "#ff0000", "#000000", "#ff004c"],
        )

    def test_extreme_components_keep_their_ratio(self):
        # 成分ごとに頭打ちすると線形値の比率が変わり、飽和結果が変わる。比率を保って飽和させる。
        # 期待値は 500 桁の十進演算で、仕様の Bradford + XYZ (D65) -> 線形 sRGB 行列と sRGB 伝達関数から独立に求めた。
        cases = [
            ("color(xyz-d50 1e40 1e50 0)", "#00ff00"),
            ("color(xyz-d50 1e150 1e149 1e148)", "#ff00ff"),
            ("color(xyz-d50 1e35 1e31 1e30)", "#ff00ff"),
            ("color(xyz-d50 1e300 1e299 0)", "#ff00ff"),
            ("color(xyz-d50 1.5e308 1.4e308 0)", "#ffff00"),
            ("color(xyz-d50 1e120 1e119 1e118)", "#ff00ff"),
            ("color(xyz-d50 -1e200 1e200 1e199)", "#00ff00"),
            ("color(xyz-d50 1e200 -1e200 0)", "#ff00ff"),
            ("color(xyz-d50 1.5e308 0 -1.5e308)", "#ff0000"),
            ("color(xyz-d50 1.7e308 1.7e308 1.7e308)", "#ffffff"),
            ("color(xyz-d50 1e300 -1e300 1e300)", "#ff00ff"),
        ]
        self.assertEqual(colors_of([v for v, _ in cases]), [e for _, e in cases])

    def test_alpha_clamping_and_equivalence(self):
        # アルファの範囲外切り詰め（1 超は 1、負値は 0）。
        html = (
            '<div style="background-color:yellow">'
            '<p style="color:color(xyz-d50 0 0 0 / 1.5);background-color:color(xyz-d50 0.5 0 0.5 / 200%)">hi</p>'
            '<p style="color:color(xyz-d50 0 0 0 / -0.5);border:1px solid color(xyz-d50 1 1 1 / -20%)">lo</p>'
            '</div>'
        )
        runs = layout(html.encode(), 320, 100)
        hi = text_run(runs, "hi")
        self.assertEqual((hi["color"], hi["background"]), ("#000000", css_color("color(xyz-d50 0.5 0 0.5)")))
        lo = text_run(runs, "lo")
        self.assertEqual(lo["color"], "#ffff00")
        self.assertEqual([line[3] for line in borders(runs)[0][4]], ["#ffff00"] * 4)

    def test_alpha_zero_and_alpha_one_equivalence(self):
        # アルファ1は同値の不透明色と一致、背景色のアルファ0は transparent と同じ、
        # 文字色・枠色のアルファ0は同値の rgba(..., 0) と同じ合成結果。
        html = (
            '<div style="background-color:yellow">'
            '<p style="background-color:red;background-color:color(xyz-d50 0.3851 0.7169 0.0971 / 0);'
            'color:color(xyz-d50 0.3851 0.7169 0.0971 / 0);border:1px solid color(xyz-d50 0 0 1 / 0%)">zero</p>'
            '<p style="background-color:red;background-color:transparent;'
            'color:rgba(0,255,0,0);border:1px solid rgba(0,51,255,0)">zero_ref</p>'
            '<p style="background-color:color(xyz-d50 0.482 0.385 0.105 / 1);'
            'color:color(xyz-d50 0.3851 0.7169 0.0971 / 100%);border:1px solid color(xyz-d50 0 0 0 / 1)">one</p>'
            '<p style="background-color:#ec8e56;color:#00ff00;border:1px solid #000000">one_ref</p>'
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

    def test_invalid_color_declarations_ignored_without_error(self):
        # 不正な宣言はその宣言だけが無視され、後続の規則が効き ViewerError にならない。
        invalids = [
            "color()",
            "color(xyz-d50)",
            "color(xyz-d50 1 0)",
            "color(xyz-d50 1 0 0 0)",
            "color(xyz-d50 1 0 0 / 0.5 1)",
            "color(xyz-d50 1 0 0 / 0.5 / 1)",
            "color(xyz-d50 1 0 0 /)",
            "color(xyz-d50 / 1 0 0)",
            "color(xyz-d50, 1, 0, 0)",
            "color(xyz-d50 1, 0, 0, 0.5)",
            "color(xyz-d50 1 0, 0)",
            "color(xyz-linear 1 0 0)",
            "color(display_p3 1 0 0)",
            "color(displayp3 1 0 0)",
            "color(display p3 1 0 0)",
            "color(prophoto_rgb 1 0 0)",
            "color(srgb-xyz 1 0 0)",
            "color(xyz_d50 1 0 0)",
            "color(xyzd50 1 0 0)",
            "color(xyz d50 1 0 0)",
            "color(xyz_d65 1 0 0)",
            "color(xyz-unknown 1 0 0)",
            "color(--custom 1 0 junk)",
            "color(from red xyz-d50 r g b)",
            "color(from #ff0000 xyz-d50 r g b / 0.5)",
            "color(xyz-d50 none% 0 0)",
            "color(xyz-d50 1 -none 0)",
            "color(xyz-d50 1 0 +none)",
            "color(xyz-d50 1 0 0 / none%)",
            "color(xyz-d50 1px 0 0)",
            "color(xyz-d50 1 0deg 0)",
            "color(xyz-d50 1 0 0foo)",
            "color(xyz-d50 1 0 0 / 0.5px)",
            "color(xyz-d50 1e500 0 0)",
            "color(xyz-d50 1 1e500% 0)",
            "color(xyz-d50 1 0 0 / 1e500)",
            "color(xyz-d50 1 0 0 / -1e500)",
            "color(xyz-d50 0.5% % 0)",
            "colour(xyz-d50 1 0 0)",
            "color (xyz-d50 1 0 0)",
            "color(xyz-d501 0 0)",
        ]
        html = "".join(
            f'<p style="color:#112233;color:{bad};background-color:#445566;background-color:{bad};'
            f'border:1px solid #778899;border:1px solid {bad}">i{idx}</p>'
            for idx, bad in enumerate(invalids)
        ) + (
            '<p style="color:#112233;border:1px solid #778899;color:color(xyz-d50 1 0 0">unclosed</p>'
            '<p style="color:color(xyz-d50, 1, 0, 0);color:color(xyz-d50 1 1 1)">after_bad</p>'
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
        self.assertEqual(text_run(runs, "after_bad")["color"], "#fffcff")

    def test_combined_with_opacity_and_inheritance(self):
        # opacity との併用（両方のアルファが掛け合わされる）、および color の継承。
        # 黄下地(#ffff00) に対し alpha = 0.5 * 0.5 = 0.25:
        #   bg color(xyz-d50 0.4361 0.2225 0.0139 / 0.5) (#ff0000) -> #ffbf00
        #   color color(xyz-d50 0 0 0 / 0.5) (#000000) -> #bfbf00
        #   border color(xyz-d50 0.1430 0.0606 0.7139 / 50%) (#0000ff) -> #bfbf40
        # 継承: color color(xyz-d50 0 0 0 / 0.5) (#000000, a=0.5) on #ffff00 -> #808000
        html = (
            '<div style="background-color:yellow">'
            '<p style="background-color:color(xyz-d50 0.4361 0.2225 0.0139 / 0.5);color:color(xyz-d50 0 0 0 / 0.5);'
            'border:1px solid color(xyz-d50 0.1430 0.0606 0.7139 / 50%);opacity:0.5">combo</p>'
            '<div style="color:color(xyz-d50 0 0 0 / 0.5)">'
            '<p style="border:1px solid">inherit</p>'
            '</div>'
            '</div>'
        )
        runs = layout(html.encode(), 320, 100)
        combo = text_run(runs, "combo")
        self.assertEqual(combo["background"], "#ffbf00")
        self.assertEqual(combo["color"], "#bfbf00")
        b_list = borders(runs)
        self.assertEqual([line[3] for line in b_list[0][4]], ["#bfbf40"] * 4)
        inh = text_run(runs, "inherit")
        self.assertEqual(inh["color"], "#808000")
        self.assertEqual([line[3] for line in b_list[1][4]], ["#808000"] * 4)

    def test_table_cell_background_layer_compositing(self):
        # 表・列グループ・列・行グループ・行・セルの重なり順で下地の色と合成される。
        # color(xyz-d50 0.4361 0.2225 0.0139 / 0.5) は #ff0000, a=0.5 なので段6fa〜6fmと同じ期待値になる。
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
                    '<td style="background-color:color(xyz-d50 0.4361 0.2225 0.0139 / 0.5)">A</td><td>B</td></tr></table>'
                )
                runs = layout(html.encode(), 320, 100)
                cell_fills = [c for l, t, r, b, c in fills(runs) if l == t == 0]
                self.assertEqual(cell_fills[-1], expected)
                self.assertFalse(text_run(runs, "A").get("background"))

    def test_table_cell_alpha_zero_and_opacity_combo(self):
        html_zero = (
            '<table style="background-color:yellow"><col style="background-color:blue">'
            '<tr><td style="background-color:color(xyz-d50 1 0 0 / 0)">A</td></tr></table>'
        )
        runs_zero = layout(html_zero.encode(), 320, 100)
        self.assertEqual(fills(runs_zero)[-1][4], "#0000ff")
        self.assertFalse(text_run(runs_zero, "A").get("background"))
        html_combo = (
            '<table style="background-color:yellow"><col style="background-color:blue">'
            '<tr><td style="background-color:color(xyz-d50 0.4361 0.2225 0.0139 / 0.5);opacity:0.5">A</td></tr></table>'
        )
        runs_combo = layout(html_combo.encode(), 320, 100)
        self.assertEqual([c for l, t, r, b, c in fills(runs_combo) if l == t == 0][-1], "#4000bf")
        self.assertFalse(text_run(runs_combo, "A").get("background"))

    def test_border_color_shorthand_and_sides(self):
        html = (
            '<p style="border-style:solid;border-width:1px;'
            'border-color:color(xyz-d50 0.4361 0.2225 0.0139 / 0.5) color(xyz-d50 0 0 0 / 0.5)">A</p>'
        )
        runs = layout(html.encode(), 320, 100)
        self.assertEqual(
            [line[3] for line in borders(runs)[0][4]],
            ["#ff8080", "#808080", "#ff8080", "#808080"],
        )

    def test_existing_color_syntaxes_unchanged(self):
        # 現行維持: 色名・16進・rgb()・hsl()・hwb()・lab()・lch()・oklab()・oklch()・color(srgb …)〜color(xyz …) は従来のまま。
        # 未対応の他の色空間（xyz-unknown 等）は従来どおり無効（宣言を無視）。
        self.assertEqual(
            colors_of([
                "red",
                "#0f0",
                "#0000ff",
                "rgb(0 128 0 / 0.5)",
                "hsl(120 100% 25% / 0.5)",
                "hwb(120 0% 50% / 0.5)",
                "lab(50% 20 -30)",
                "lch(50% 30 120)",
                "oklab(50% 0.1 -0.05)",
                "oklch(50% 0.1 180)",
                "color(srgb 0 0.5 0 / 0.5)",
                "color(srgb-linear 1 0 0)",
                "color(display-p3 0.5 0.25 0.25)",
                "color(a98-rgb 0.5 0.25 0.25)",
                "color(prophoto-rgb 0.5 0.5 0.5)",
                "color(rec2020 0.5 0.5 0.5)",
                "color(xyz 0.472 0.372 0.131)",
            ]),
            [
                "#ff0000", "#00ff00", "#0000ff", "#80c080", "#80c080", "#80c080",
                "#856caa", "#697e49", "#88497e", "#007565", "#80c080", "#ff0000",
                "#893b3e", "#923e3e", "#929292", "#787878", "#f38854",
            ],
        )
        runs = layout(
            '<p style="color:#112233;color:color(xyz-unknown 1 0 0)">a</p>'
            '<p style="color:#112233;color:color(xyz-d50 0.4361 0.2225 0.0139 / 0.5) !important">b</p>'.encode(),
            320, 100,
        )
        self.assertEqual(text_run(runs, "a")["color"], "#112233")
        self.assertEqual(text_run(runs, "b")["color"], "#ff8080")


if __name__ == "__main__":
    unittest.main()
