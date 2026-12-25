"""段6fe　oklab() の色構文と段6ey/6ez/6fa/6fb/6fc/6fdの合成経路への接続の回帰。"""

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


class OklabColorSyntaxTests(unittest.TestCase):
    def test_minimal_repro_table_cell(self):
        # 最小再現: セルAの背景(oklab(50% 0.1 -0.05) = #88497e, a=0.5 -> 白下地で #c4a4be)・
        # 文字(oklab(40% 0.15 0.05) = #890324, a=0.5 -> 白下地で #c48192)・
        # 枠(oklab(60% -0.1 -0.1) = #0090bf, a=0.5 -> 白下地で #80c8df) が白下地と合成され、セルBは既定色のまま。
        bg = css_color("oklab(50% 0.1 -0.05)")
        fg = css_color("oklab(40% 0.15 0.05)")
        bd = css_color("oklab(60% -0.1 -0.1)")
        self.assertEqual((bg, fg, bd), ("#88497e", "#890324", "#0090bf"))
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:oklab(50% 0.1 -0.05 / 0.5);'
            'color:oklab(40% 0.15 0.05 / 0.5);'
            'border:1px solid oklab(60% -0.1 -0.1 / 50%)">A</td>'
            '<td>B</td></tr></table>'
        )
        ref = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:rgba(136,73,126,0.5);'
            'color:rgba(137,3,36,0.5);'
            'border:1px solid rgba(0,144,191,0.5)">A</td>'
            '<td>B</td></tr></table>'
        )
        runs = layout(html.encode(), 320, 100)
        ref_runs = layout(ref.encode(), 320, 100)
        self.assertEqual(fills(runs), fills(ref_runs))
        self.assertEqual(fills(runs), [[0, 0, 32, 22, "#c4a4be"]])
        a = text_run(runs, "A")
        self.assertEqual(a["color"], text_run(ref_runs, "A")["color"])
        self.assertEqual(a["color"], "#c48192")
        self.assertFalse(a.get("background"))
        self.assertEqual(borders(runs), borders(ref_runs))
        self.assertEqual([line[3] for line in borders(runs)[0][4]], ["#80c8df"] * 4)
        self.assertEqual(text_run(runs, "B")["color"], "#000000")

    def test_forms_across_properties(self):
        # 空白区切り＋/ のアルファ、L の割合・数値（100% = 1.0）、a・b の数値・割合（±100% = ±0.4）、
        # 大文字小文字、16進表記・色名・rgba() との対照。color / background-color / 枠色のすべてで同じ。
        cases = [
            ("m1", "oklab(50% 0.1 -0.05)", "#88497e"),
            ("m2", "oklab(0.5 0.1 -0.05)", "#88497e"),
            ("m3", "oklab(50% 25% -12.5%)", "#88497e"),
            ("m4", "oklab(0.5 25% -0.05)", "#88497e"),
            ("m5", "OKLAB(50% 0.1 -0.05)", "#88497e"),
            ("m6", "OkLab(  0.5   0.1   -0.05  )", "#88497e"),
            ("m7", "oklab(50% 0.1 -0.05 / 0.5)", "#c4a4be"),
            ("m8", "oklab(50% 0.1 -0.05/50%)", "#c4a4be"),
            ("hex_ref", "#88497e", "#88497e"),
            ("named_ref", "red", "#ff0000"),
            ("rgba_ref", "rgba(136, 73, 126, 0.5)", "#c4a4be"),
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
        # 白・黒・無彩色の灰色・赤・紫、および CSS Color 4 §9.2 ex-oklab-samples の 6 例。
        expected = [
            ("oklab(100% 0 0)", "#ffffff"),
            ("oklab(1 0 0)", "#ffffff"),
            ("oklab(0% 0 0)", "#000000"),
            ("oklab(0 0 0)", "#000000"),
            ("oklab(50% 0 0)", "#636363"),
            ("oklab(59.987% 0 0)", "#808080"),
            ("oklab(0.59987 0 0)", "#808080"),
            ("oklab(62.7955% 0.224863 0.125846)", "#ff0000"),
            ("oklab(42.09% 0.1647 -0.1015)", "#800080"),
            # CSS Color 4 §9.2 ex-oklab-samples（6 例）
            ("oklab(40.101% 0.1147 0.0453)", "#7d2329"),
            ("oklab(59.686% 0.1009 0.1192)", "#c65d07"),
            ("oklab(0.65125 -0.0320 0.1274)", "#9d9318"),
            ("oklab(66.016% -0.1084 0.1114)", "#68a639"),
            ("oklab(72.322% -0.0465 -0.1150)", "#62acef"),
            ("oklab(42.1% 41% -25%)", "#80027f"),
        ]
        self.assertEqual(colors_of([s for s, _ in expected]), [e for _, e in expected])
        # 既存の色名との一致。
        self.assertEqual(css_color("oklab(100% 0 0)"), css_color("white"))
        self.assertEqual(css_color("oklab(0% 0 0)"), css_color("black"))
        self.assertEqual(css_color("oklab(59.987% 0 0)"), css_color("gray"))
        self.assertEqual(css_color("oklab(62.7955% 0.224863 0.125846)"), css_color("red"))
        self.assertEqual(css_color("oklab(42.09% 0.1647 -0.1015)"), css_color("purple"))

    def test_lightness_clamping_and_out_of_gamut(self):
        # 明度 L は 0 未満を 0、1 超を 1 に切り詰め。a・b は事前切り詰めせず、ガマット外は最終 RGB を 0〜1 に切り詰め。
        self.assertEqual(
            colors_of(["oklab(-20% 0 0)", "oklab(-0.5 0 0)", "oklab(120% 0 0)", "oklab(1.5 0 0)"]),
            ["#000000", "#000000", "#ffffff", "#ffffff"],
        )
        self.assertEqual(css_color("oklab(-10% 0.1 -0.05)"), css_color("oklab(0% 0.1 -0.05)"))
        self.assertEqual(css_color("oklab(150% 0.1 -0.05)"), css_color("oklab(100% 0.1 -0.05)"))
        # a・b は割合 ±100% = ±0.4、範囲外でも事前切り詰めしない。
        self.assertEqual(css_color("oklab(50% 100% 100%)"), css_color("oklab(50% 0.4 0.4)"))
        self.assertEqual(css_color("oklab(50% 200% -200%)"), css_color("oklab(50% 0.8 -0.8)"))
        # sRGB ガマット外および極端な有限値でも OverflowError にならず最終 RGB を 0〜1 に切り詰める。
        self.assertEqual(
            colors_of([
                "oklab(50% 0.4 0.4)",
                "oklab(80% -0.4 0.4)",
                "oklab(50% 1e200 0)",
                "oklab(50% -1e200 0)",
                "oklab(50% 0 1e308)",
                "oklab(50% 0 -1.5e308)",
            ]),
            ["#ff0000", "#00f600", "#ff0000", "#00ffff", "#00ff00", "#ff00ff"],
        )

    def test_alpha_clamping(self):
        # アルファの範囲外は 0〜1 に切り詰め（1 超 -> 1、負値 -> 0）。
        html = (
            '<div style="background-color:yellow">'
            '<p style="color:oklab(0% 0 0 / 1.5);background-color:oklab(42.09% 0.1647 -0.1015 / 200%)">hi</p>'
            '<p style="color:oklab(0% 0 0 / -0.5);border:1px solid oklab(100% 0 0 / -20%)">lo</p>'
            '</div>'
        )
        runs = layout(html.encode(), 320, 100)
        hi, lo = text_run(runs, "hi"), text_run(runs, "lo")
        self.assertEqual((hi["color"], hi["background"]), ("#000000", "#800080"))
        self.assertEqual(lo["color"], "#ffff00")
        self.assertEqual([line[3] for line in borders(runs)[0][4]], ["#ffff00"] * 4)

    def test_alpha_zero_and_one(self):
        # アルファ1は不透明色一致、背景のアルファ0は transparent と同じく下地が見え、
        # 文字色・枠色のアルファ0は同値の rgba(..., 0) と同じ合成結果。
        html = (
            '<div style="background-color:yellow">'
            '<p style="background-color:red;background-color:oklab(50% 0.1 -0.05 / 0);'
            'color:oklab(50% 0.1 -0.05 / 0);border:1px solid oklab(60% -0.1 -0.1 / 0%)">zero</p>'
            '<p style="background-color:red;background-color:transparent;'
            'color:rgba(136,73,126,0);border:1px solid rgba(0,144,191,0)">zero_ref</p>'
            '<p style="background-color:oklab(42.09% 0.1647 -0.1015 / 1);'
            'color:oklab(50% 0.1 -0.05 / 100%);border:1px solid oklab(0% 0 0 / 1)">one</p>'
            '<p style="background-color:#800080;color:#88497e;border:1px solid #000000">one_ref</p>'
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

    def test_invalid_oklab_declarations_ignored_without_error(self):
        # 不正な宣言はその宣言だけが無視され、後続の規則が効き ViewerError にならない。
        invalids = [
            "oklab()",
            "oklab(50% 0.1)",
            "oklab(50% 0.1 -0.05 0.5)",
            "oklab(50%, 0.1, -0.05)",
            "oklab(50%, 0.1, -0.05, 0.5)",
            "oklab(50% 0.1, -0.05)",
            "oklab(50% 0.1 -0.05 / 0.5, 1)",
            "oklaba(50% 0.1 -0.05)",
            "oklab(from red l a b)",
            "oklab(50% 0.1 -0.05 /)",
            "oklab(50% 0.1 -0.05 / 0.5 1)",
            "oklab(50% 0.1 -0.05 / 0.5 / 1)",
            "oklab(50px 0.1 -0.05)",
            "oklab(50deg 0.1 -0.05)",
            "oklab(50% 0.1px -0.05)",
            "oklab(50% 0.1 -0.05deg)",
            "oklab(50% 0.1 -0.05 / 0.5px)",
            "oklab(none 0.1 -0.05)",
            "oklab(50% none -0.05)",
            "oklab(50% 0.1 none)",
            "oklab(50% 0.1 -0.05 / none)",
            "oklab (50% 0.1 -0.05)",
            "oklab(1e500 0.1 -0.05)",
            "oklab(50% 1e500 -0.05)",
            "oklab(50% 0.1 -1e500)",
            "oklab(50% 1e500% -0.05)",
            "oklab(50% 0.1 -0.05 / 1e500)",
            "oklab(50%0.1 -0.05)",
        ]
        html = "".join(
            f'<p style="color:#112233;color:{bad};background-color:#445566;background-color:{bad};'
            f'border:1px solid #778899;border:1px solid {bad}">i{idx}</p>'
            for idx, bad in enumerate(invalids)
        ) + (
            '<p style="color:#112233;border:1px solid #778899;color:oklab(50% 0.1 -0.05">unclosed</p>'
            '<p style="color:oklab(50%, 0.1, -0.05);color:oklab(100% 0 0)">after_bad</p>'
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
        #   bg oklab(50% 0.4 0.4 / 0.5) (#ff0000) -> #ffbf00
        #   color oklab(0% 0 0 / 0.5) (#000000) -> #bfbf00
        #   border oklab(42.09% 0.1647 -0.1015 / 50%) (#800080) -> #dfbf20
        # 継承: color oklab(0% 0 0 / 0.5) (#000000, a=0.5) on #ffff00 -> #808000
        html = (
            '<div style="background-color:yellow">'
            '<p style="background-color:oklab(50% 0.4 0.4 / 0.5);color:oklab(0% 0 0 / 0.5);'
            'border:1px solid oklab(42.09% 0.1647 -0.1015 / 50%);opacity:0.5">combo</p>'
            '<div style="color:oklab(0% 0 0 / 0.5)">'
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
        # oklab(50% 0.4 0.4 / 0.5) は #ff0000, a=0.5 なので段6fa/6fb/6fc/6fdと同じ期待値になる。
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
                    '<td style="background-color:oklab(50% 0.4 0.4 / 0.5)">A</td><td>B</td></tr></table>'
                )
                runs = layout(html.encode(), 320, 100)
                cell_fills = [c for l, t, r, b, c in fills(runs) if l == t == 0]
                self.assertEqual(cell_fills[-1], expected)
                self.assertFalse(text_run(runs, "A").get("background"))

    def test_table_cell_alpha_zero_and_opacity_combo(self):
        html_zero = (
            '<table style="background-color:yellow"><col style="background-color:blue">'
            '<tr><td style="background-color:oklab(50% 0.4 0.4 / 0)">A</td></tr></table>'
        )
        runs_zero = layout(html_zero.encode(), 320, 100)
        self.assertEqual(fills(runs_zero)[-1][4], "#0000ff")
        self.assertFalse(text_run(runs_zero, "A").get("background"))
        html_combo = (
            '<table style="background-color:yellow"><col style="background-color:blue">'
            '<tr><td style="background-color:oklab(50% 0.4 0.4 / 0.5);opacity:0.5">A</td></tr></table>'
        )
        runs_combo = layout(html_combo.encode(), 320, 100)
        self.assertEqual([c for l, t, r, b, c in fills(runs_combo) if l == t == 0][-1], "#4000bf")
        self.assertFalse(text_run(runs_combo, "A").get("background"))

    def test_border_color_shorthand_and_sides(self):
        html = (
            '<p style="border-style:solid;border-width:1px;'
            'border-color:oklab(50% 0.4 0.4 / 0.5) oklab(0% 0 0 / 0.5)">A</p>'
        )
        runs = layout(html.encode(), 320, 100)
        self.assertEqual(
            [line[3] for line in borders(runs)[0][4]],
            ["#ff8080", "#808080", "#ff8080", "#808080"],
        )

    def test_existing_color_syntaxes_unchanged(self):
        # 現行維持: 色名・16進・rgb()・hsl()・hwb()・lab()・lch()・transparent・currentcolor は従来のまま。
        # 未対応の他の色関数（oklch() / color()）は従来どおり無効（宣言を無視）。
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
            ]),
            ["#ff0000", "#00ff00", "#0000ff", "#80c080", "#80c080", "#80c080", "#856caa", "#697e49"],
        )
        runs = layout(
            '<p style="color:#112233;color:oklch(50% 0.2 40)">a</p>'
            '<p style="color:#112233;color:color(srgb 1 0 0)">b</p>'
            '<p style="color:#112233;color:oklab(50% 0.4 0.4 / 0.5) !important">c</p>'.encode(),
            320, 100,
        )
        for label in ("a", "b"):
            self.assertEqual(text_run(runs, label)["color"], "#112233")
        self.assertEqual(text_run(runs, "c")["color"], "#ff8080")


if __name__ == "__main__":
    unittest.main()
