"""段6fd　lch() の色構文と段6ey/6ez/6fa/6fb/6fcの合成経路への接続の回帰。"""

import math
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


def lch_of_lab(lightness, a_axis, b_axis):
    """lab() の (a, b) を同じ色の lch() の (C, H[deg]) にする（試験の期待値を作るための逆変換）。"""
    return math.hypot(a_axis, b_axis), math.degrees(math.atan2(b_axis, a_axis)) % 360.0


class LchColorSyntaxTests(unittest.TestCase):
    def test_minimal_repro_table_cell(self):
        # 最小再現: セルAの背景(lch(50% 30 120) = #697e49, a=0.5 -> 白下地で #b4bfa4)・
        # 文字(lch(30% 40 20) = #7c2834, a=0.5)・枠(lch(60% 50 200) = #00a6ad, a=0.5) が白下地と合成され、セルBは既定色のまま。
        # 期待値は同じ RGB を rgba() で書いた対照から作る（lch() 自体の値は別の試験で固定する）。
        bg = css_color("lch(50% 30 120)")
        fg = css_color("lch(30% 40 20)")
        bd = css_color("lch(60% 50 200)")
        self.assertEqual((bg, fg, bd), ("#697e49", "#7c2834", "#00a6ad"))
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:lch(50% 30 120 / 0.5);'
            'color:lch(30% 40 20 / 0.5);'
            'border:1px solid lch(60% 50 200 / 50%)">A</td>'
            '<td>B</td></tr></table>'
        )
        ref = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:rgba(105,126,73,0.5);'
            'color:rgba(124,40,52,0.5);'
            'border:1px solid rgba(0,166,173,0.5)">A</td>'
            '<td>B</td></tr></table>'
        )
        runs = layout(html.encode(), 320, 100)
        ref_runs = layout(ref.encode(), 320, 100)
        self.assertEqual(fills(runs), fills(ref_runs))
        self.assertEqual(fills(runs), [[0, 0, 32, 22, "#b4bea4"]])
        a = text_run(runs, "A")
        self.assertEqual(a["color"], text_run(ref_runs, "A")["color"])
        self.assertNotEqual(a["color"], "#000000")
        self.assertFalse(a.get("background"))
        self.assertEqual(borders(runs), borders(ref_runs))
        self.assertEqual(text_run(runs, "B")["color"], "#000000")

    def test_forms_across_properties(self):
        # 空白区切り＋/ のアルファ、L の割合・数値、C の数値・割合（100% = 150）、H の各単位、大文字小文字、
        # 16進表記・色名・rgba() との対照。color / background-color / 枠色のすべてで同じ。
        cases = [
            ("m1", "lch(50% 36.0555 303.6901)", "#856caa"),
            ("m2", "lch(50 36.0555 303.6901)", "#856caa"),
            ("m3", "lch(50% 24.037% 303.6901)", "#856caa"),
            ("m4", "lch(50% 36.0555 303.6901deg)", "#856caa"),
            ("m5", "lch(50% 36.0555 0.843584turn)", "#856caa"),
            ("m6", "lch(50% 36.0555 5.30043rad)", "#856caa"),
            ("m7", "lch(50% 36.0555 337.4334grad)", "#856caa"),
            ("m8", "lch(50% 36.0555 303.6901DEG)", "#856caa"),
            ("m9", "LCH(50% 36.0555 303.6901)", "#856caa"),
            ("m10", "Lch(  50   36.0555   303.6901  )", "#856caa"),
            ("m11", "lch(50% 36.0555 303.6901 / 0.5)", "#c2b6d4"),
            ("m12", "lch(50% 36.0555 303.6901/50%)", "#c2b6d4"),
            ("hex_ref", "#856caa", "#856caa"),
            ("named_ref", "purple", "#800080"),
            ("rgba_ref", "rgba(133, 108, 170, 0.5)", "#c2b6d4"),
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
        # 代表値（白・黒・灰色。C=0 なら H は結果に影響しない）と CSS Color Module Level 4 §9.3 の例 (ex-lab-samples の
        # lab() を LCH に直したもの) が lab() と一致すること。
        cases = [
            ("lch(100% 0 0)", "#ffffff"),
            ("lch(100 0 0)", "#ffffff"),
            ("lch(100% 0 123)", "#ffffff"),
            ("white", "#ffffff"),
            ("lch(0% 0 0)", "#000000"),
            ("lch(0 0 270deg)", "#000000"),
            ("black", "#000000"),
            ("lch(50% 0 0)", "#777777"),
            ("lch(53.585% 0 0)", "#808080"),
            ("lch(53.585% 0 200)", "#808080"),
            ("gray", "#808080"),
            ("lch(29.2345% 44.2 27)", "#7d2329"),
            ("lch(52.2345% 72.2 56.2)", "#c65d06"),
            ("lch(60.2345% 59.2 95.2)", "#9d9318"),
            ("lch(62.2345% 59.2 126.2)", "#68a639"),
            ("lch(67.5345% 42.5 258.2)", "#62acef"),
            ("lch(29.69% 66.85 327.1)", "#800080"),
        ]
        self.assertEqual(colors_of([v for v, _ in cases]), [e for _, e in cases])

    def test_equals_equivalent_lab(self):
        # 同じ色を表す lab() と lch()（a = C·cos H、b = C·sin H）が一致する。
        for lightness, a_axis, b_axis in [
            (50, 20, -30), (30, 40, 20), (60, -30, 40), (80, -40, 60), (70, 0, 50), (40, -50, -10), (90, 10, -5),
        ]:
            c, h = lch_of_lab(lightness, a_axis, b_axis)
            with self.subTest(lab=(lightness, a_axis, b_axis)):
                self.assertEqual(
                    css_color(f"lch({lightness}% {c!r} {h!r})"),
                    css_color(f"lab({lightness}% {a_axis} {b_axis})"),
                )

    def test_hue_units_negative_and_periodic(self):
        # 色相は単位なし=deg、deg / grad / rad / turn、負角・360deg 超は 360deg を法とする周期。
        base = css_color("lch(50% 30 120)")
        self.assertEqual(base, "#697e49")
        for hue in ["120deg", "480", "840deg", "-240", "-600deg", "133.3333grad", "2.094395rad", "0.333333turn",
                    "1.333333turn", "-0.666667turn", "+120", "1.2e2"]:
            with self.subTest(hue=hue):
                self.assertEqual(css_color(f"lch(50% 30 {hue})"), base)
        self.assertEqual(css_color("lch(50% 30 360)"), css_color("lch(50% 30 0)"))
        self.assertEqual(css_color("lch(50% 30 -360)"), css_color("lch(50% 30 0)"))
        self.assertEqual(css_color("lch(50% 30 90)"), css_color("lch(50% 30 450deg)"))
        # 色相が違えば色も違う（周期の取り違えで全部同じにならない）。
        self.assertEqual(len({css_color(f"lch(60% 40 {h})") for h in (0, 90, 180, 270)}), 4)

    def test_lightness_chroma_clamping_and_out_of_gamut(self):
        # L は 0 未満を 0、100 超を 100 に切り詰める。C の負値は 0（無彩色）に切り詰め、上限は切り詰めない。
        self.assertEqual(
            colors_of(["lch(-20% 0 0)", "lch(-50 0 0)", "lch(120% 0 0)", "lch(150 0 0)"]),
            ["#000000", "#000000", "#ffffff", "#ffffff"],
        )
        self.assertEqual(css_color("lch(-10% 20 30)"), css_color("lch(0% 20 30)"))
        self.assertEqual(css_color("lch(150% 20 30)"), css_color("lch(100% 20 30)"))
        self.assertEqual(css_color("lch(50% -5 40)"), css_color("lch(50% 0 40)"))
        self.assertEqual(css_color("lch(50% -100% 40)"), css_color("lch(50% 0 0)"))
        self.assertEqual(css_color("lch(50% -1e200 40)"), "#777777")
        # C の割合は 100% = 150。
        self.assertEqual(css_color("lch(50% 100% 40)"), css_color("lch(50% 150 40)"))
        self.assertEqual(css_color("lch(50% 50% 40)"), css_color("lch(50% 75 40)"))
        # sRGB ガマット外（大きな C・割合 100% 超・極端な有限値）は最終 RGB を 0〜1 に切り詰める。
        self.assertEqual(
            colors_of([
                "lch(50% 130 40)",
                "lch(50% 100% 40)",
                "lch(50% 200 40)",
                "lch(80% 130 130)",
                "lch(50% 300% 40)",
                "lch(50% 1e200 0)",
            ]),
            ["#ff0000", "#ff0000", "#ff0000", "#00e900", "#ff0000", "#ff00ff"],
        )

    def test_alpha_clamping_and_equivalence(self):
        # アルファの範囲外切り詰め。
        html = (
            '<div style="background-color:yellow">'
            '<p style="color:lch(0% 0 0 / 1.5);background-color:lch(29.69% 66.85 327.1 / 200%)">hi</p>'
            '<p style="color:lch(0% 0 0 / -0.5);border:1px solid lch(100% 0 0 / -20%)">lo</p>'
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
            '<p style="background-color:red;background-color:lch(50% 36.0555 303.6901 / 0);'
            'color:lch(50% 36.0555 303.6901 / 0);border:1px solid lch(60% 50 200 / 0%)">zero</p>'
            '<p style="background-color:red;background-color:transparent;'
            'color:rgba(133,108,170,0);border:1px solid rgba(0,166,173,0)">zero_ref</p>'
            '<p style="background-color:lch(29.69% 66.85 327.1 / 1);'
            'color:lch(50% 36.0555 303.6901 / 100%);border:1px solid lch(0% 0 0 / 1)">one</p>'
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

    def test_invalid_lch_declarations_ignored_without_error(self):
        # 不正な宣言はその宣言だけが無視され、後続の規則が効き ViewerError にならない。
        invalids = [
            "lch()",
            "lch(50% 30)",
            "lch(50% 30 120 0.5)",
            "lch(50%, 30, 120)",
            "lch(50%, 30, 120, 0.5)",
            "lch(50% 30, 120)",
            "lch(50% 30 120 / 0.5, 1)",
            "lcha(50% 30 120)",
            "lch(from red l c h)",
            "lch(50% 30 120 /)",
            "lch(50% 30 120 / 0.5 1)",
            "lch(50% 30 120 / 0.5 / 1)",
            "lch(50px 30 120)",
            "lch(50deg 30 120)",
            "lch(50% 30px 120)",
            "lch(50% 30 120px)",
            "lch(50% 30 120%)",
            "lch(50% 30 120foo)",
            "lch(50% 30 120 / 0.5px)",
            "lch(none 30 120)",
            "lch(50% none 120)",
            "lch(50% 30 none)",
            "lch(50% 30 120 / none)",
            "lch (50% 30 120)",
            "lch(1e500 30 120)",
            "lch(50% 1e500 120)",
            "lch(50% 30 1e500)",
            "lch(50% 30 1e500deg)",
            "lch(50% 1.5e308% 120)",
            "lch(50% 30 120 / 1e500)",
            "lch(50%30 120)",
        ]
        html = "".join(
            f'<p style="color:#112233;color:{bad};background-color:#445566;background-color:{bad};'
            f'border:1px solid #778899;border:1px solid {bad}">i{idx}</p>'
            for idx, bad in enumerate(invalids)
        ) + (
            '<p style="color:#112233;border:1px solid #778899;color:lch(50% 30 120">unclosed</p>'
            '<p style="color:lch(50%, 30, 120);color:lch(100% 0 0)">after_bad</p>'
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
        # 黄下地(#ffff00) に対し alpha = 0.5 * 0.5 = 0.25（lch() を同じ色の lab()/rgba() と比べる）。
        html = (
            '<div style="background-color:yellow">'
            '<p style="background-color:lch(50% 130 40 / 0.5);color:lch(0% 0 0 / 0.5);'
            'border:1px solid lch(29.69% 66.85 327.1 / 50%);opacity:0.5">combo</p>'
            '<div style="color:lch(0% 0 0 / 0.5)">'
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
        # lch(50% 130 40 / 0.5) は #ff0000, a=0.5 なので段6fa/6fb/6fcと同じ期待値になる。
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
                    '<td style="background-color:lch(50% 130 40 / 0.5)">A</td><td>B</td></tr></table>'
                )
                runs = layout(html.encode(), 320, 100)
                cell_fills = [c for l, t, r, b, c in fills(runs) if l == t == 0]
                self.assertEqual(cell_fills[-1], expected)
                self.assertFalse(text_run(runs, "A").get("background"))

    def test_table_cell_alpha_zero_and_opacity_combo(self):
        html_zero = (
            '<table style="background-color:yellow"><col style="background-color:blue">'
            '<tr><td style="background-color:lch(50% 130 40 / 0)">A</td></tr></table>'
        )
        runs_zero = layout(html_zero.encode(), 320, 100)
        self.assertEqual(fills(runs_zero)[-1][4], "#0000ff")
        self.assertFalse(text_run(runs_zero, "A").get("background"))
        html_combo = (
            '<table style="background-color:yellow"><col style="background-color:blue">'
            '<tr><td style="background-color:lch(50% 130 40 / 0.5);opacity:0.5">A</td></tr></table>'
        )
        runs_combo = layout(html_combo.encode(), 320, 100)
        self.assertEqual([c for l, t, r, b, c in fills(runs_combo) if l == t == 0][-1], "#4000bf")
        self.assertFalse(text_run(runs_combo, "A").get("background"))

    def test_border_color_shorthand_and_sides(self):
        html = (
            '<p style="border-style:solid;border-width:1px;'
            'border-color:lch(50% 130 40 / 0.5) lch(0% 0 0 / 0.5)">A</p>'
        )
        runs = layout(html.encode(), 320, 100)
        self.assertEqual(
            [line[3] for line in borders(runs)[0][4]],
            ["#ff8080", "#808080", "#ff8080", "#808080"],
        )

    def test_existing_color_syntaxes_unchanged(self):
        # 現行維持: 色名・16進・rgb()・hsl()・hwb()・lab()・transparent は従来のまま。
        # 未対応の他の色関数（oklab() / oklch() / color()）は従来どおり無効（宣言を無視）。
        self.assertEqual(
            colors_of([
                "red",
                "#0f0",
                "#0000ff",
                "rgb(0 128 0 / 0.5)",
                "hsl(120 100% 25% / 0.5)",
                "hwb(120 0% 50% / 0.5)",
                "lab(50% 20 -30)",
            ]),
            ["#ff0000", "#00ff00", "#0000ff", "#80c080", "#80c080", "#80c080", "#856caa"],
        )
        runs = layout(
            '<p style="color:#112233;color:oklab(50% 0.1 -0.1)">a</p>'
            '<p style="color:#112233;color:oklch(50% 0.2 40)">b</p>'
            '<p style="color:#112233;color:color(srgb 1 0 0)">c</p>'
            '<p style="color:#112233;color:lch(50% 130 40 / 0.5) !important">d</p>'.encode(),
            320, 100,
        )
        for label in ("a", "b", "c"):
            self.assertEqual(text_run(runs, label)["color"], "#112233")
        self.assertEqual(text_run(runs, "d")["color"], "#ff8080")


if __name__ == "__main__":
    unittest.main()
