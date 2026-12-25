"""段6ff　oklch() の色構文と段6ey/6ez/6fa/6fb/6fc/6fd/6feの合成経路への接続の回帰。"""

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


def oklch_of_oklab(lightness, a_axis, b_axis):
    """oklab() の (a, b) を同じ色の oklch() の (C, H[deg]) にする（試験の期待値を作るための逆変換）。"""
    return math.hypot(a_axis, b_axis), math.degrees(math.atan2(b_axis, a_axis)) % 360.0


class OklchColorSyntaxTests(unittest.TestCase):
    def test_minimal_repro_table_cell(self):
        # 最小再現: セルAの背景(oklch(50% 0.1 180) = #007565, a=0.5 -> 白下地で #80bab2)・
        # 文字(oklch(40% 0.15 30) = #861309, a=0.5 -> 白下地で #c28984)・
        # 枠(oklch(60% 0.1 270) = #697dbc, a=0.5 -> 白下地で #b4bede) が白下地と合成され、セルBは既定色のまま。
        bg = css_color("oklch(50% 0.1 180)")
        fg = css_color("oklch(40% 0.15 30)")
        bd = css_color("oklch(60% 0.1 270)")
        self.assertEqual((bg, fg, bd), ("#007565", "#861309", "#697dbc"))
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:oklch(50% 0.1 180 / 0.5);'
            'color:oklch(40% 0.15 30 / 0.5);'
            'border:1px solid oklch(60% 0.1 270 / 50%)">A</td>'
            '<td>B</td></tr></table>'
        )
        ref = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:rgba(0,117,101,0.5);'
            'color:rgba(134,19,9,0.5);'
            'border:1px solid rgba(105,125,188,0.5)">A</td>'
            '<td>B</td></tr></table>'
        )
        runs = layout(html.encode(), 320, 100)
        ref_runs = layout(ref.encode(), 320, 100)
        self.assertEqual(fills(runs), fills(ref_runs))
        self.assertEqual(fills(runs), [[0, 0, 32, 22, "#80bab2"]])
        a = text_run(runs, "A")
        self.assertEqual(a["color"], text_run(ref_runs, "A")["color"])
        self.assertEqual(a["color"], "#c28984")
        self.assertFalse(a.get("background"))
        self.assertEqual(borders(runs), borders(ref_runs))
        self.assertEqual([line[3] for line in borders(runs)[0][4]], ["#b4bede"] * 4)
        self.assertEqual(text_run(runs, "B")["color"], "#000000")

    def test_forms_across_properties(self):
        # 空白区切り＋/ のアルファ、L の割合・数値（100% = 1.0）、C の数値・割合（100% = 0.4）、
        # H の各単位、大文字小文字、16進表記・色名・rgba() との対照。color / background-color / 枠色のすべてで同じ。
        cases = [
            ("m1", "oklch(50% 0.1 180)", "#007565"),
            ("m2", "oklch(0.5 0.1 180)", "#007565"),
            ("m3", "oklch(50% 25% 180)", "#007565"),
            ("m4", "oklch(0.5 25% 180deg)", "#007565"),
            ("m5", "oklch(50% 0.1 0.5turn)", "#007565"),
            ("m6", "oklch(50% 0.1 3.141593rad)", "#007565"),
            ("m7", "oklch(50% 0.1 200grad)", "#007565"),
            ("m8", "oklch(50% 0.1 180DEG)", "#007565"),
            ("m9", "OKLCH(50% 0.1 180)", "#007565"),
            ("m10", "OkLch(  0.5   0.1   180  )", "#007565"),
            ("m11", "oklch(50% 0.1 180 / 0.5)", "#80bab2"),
            ("m12", "oklch(50% 0.1 180/50%)", "#80bab2"),
            ("hex_ref", "#007565", "#007565"),
            ("named_ref", "red", "#ff0000"),
            ("rgba_ref", "rgba(0, 117, 101, 0.5)", "#80bab2"),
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
        # 白・黒・無彩色の灰色（C=0 なら H は結果に影響しない）・赤・紫、および CSS Color 4 §9.2 の代表例。
        cases = [
            ("oklch(100% 0 0)", "#ffffff"),
            ("oklch(1 0 0)", "#ffffff"),
            ("oklch(100% 0 123)", "#ffffff"),
            ("white", "#ffffff"),
            ("oklch(0% 0 0)", "#000000"),
            ("oklch(0 0 270deg)", "#000000"),
            ("black", "#000000"),
            ("oklch(50% 0 0)", "#636363"),
            ("oklch(59.987% 0 0)", "#808080"),
            ("oklch(0.59987 0 200)", "#808080"),
            ("gray", "#808080"),
            ("oklch(62.7955% 0.257683 29.2339)", "#ff0000"),
            ("oklch(42.09% 0.19345 328.363)", "#800080"),
            # CSS Color 4 §9.2 ex-oklch-samples
            ("oklch(40.1% 0.123 21.57)", "#7d2429"),
            ("oklch(59.69% 0.156 49.77)", "#c65d07"),
            ("oklch(65.13% 0.131 104.09)", "#9d9319"),
            ("oklch(66.02% 0.155 134.23)", "#68a63a"),
            ("oklch(72.32% 0.124 247.99)", "#62acef"),
            ("oklch(42.1% 0.193 328.6)", "#800080"),
        ]
        self.assertEqual(colors_of([v for v, _ in cases]), [e for _, e in cases])
        # 既存の色名との一致。
        self.assertEqual(css_color("oklch(100% 0 0)"), css_color("white"))
        self.assertEqual(css_color("oklch(0% 0 0)"), css_color("black"))
        self.assertEqual(css_color("oklch(59.987% 0 0)"), css_color("gray"))
        self.assertEqual(css_color("oklch(62.7955% 0.257683 29.2339)"), css_color("red"))
        self.assertEqual(css_color("oklch(42.09% 0.19345 328.363)"), css_color("purple"))

    def test_equals_equivalent_oklab(self):
        # 同じ色を表す oklab() と oklch()（a = C·cos H、b = C·sin H）が一致する。
        for lightness, a_axis, b_axis in [
            (0.5, 0.1, -0.05),
            (0.4, 0.15, 0.05),
            (0.6, -0.1, -0.1),
            (0.40101, 0.1147, 0.0453),
            (0.59686, 0.1009, 0.1192),
            (0.65125, -0.0320, 0.1274),
            (0.66016, -0.1084, 0.1114),
            (0.72322, -0.0465, -0.1150),
            (0.8, -0.1, 0.15),
        ]:
            c, h = oklch_of_oklab(lightness, a_axis, b_axis)
            with self.subTest(oklab=(lightness, a_axis, b_axis)):
                self.assertEqual(
                    css_color(f"oklch({lightness} {c!r} {h!r})"),
                    css_color(f"oklab({lightness} {a_axis} {b_axis})"),
                )

    def test_hue_units_negative_and_periodic(self):
        # 色相は単位なし=deg、deg / grad / rad / turn、負角・360deg 超は 360deg を法とする周期。
        base = css_color("oklch(50% 0.1 180)")
        self.assertEqual(base, "#007565")
        for hue in [
            "180deg", "540", "900deg", "-180", "-540deg",
            "200grad", "3.141593rad", "0.5turn", "1.5turn", "-0.5turn", "+180", "1.8e2",
        ]:
            with self.subTest(hue=hue):
                self.assertEqual(css_color(f"oklch(50% 0.1 {hue})"), base)
        self.assertEqual(css_color("oklch(50% 0.1 360)"), css_color("oklch(50% 0.1 0)"))
        self.assertEqual(css_color("oklch(50% 0.1 -360)"), css_color("oklch(50% 0.1 0)"))
        self.assertEqual(css_color("oklch(50% 0.1 90)"), css_color("oklch(50% 0.1 450deg)"))
        # 色相が違えば色も違う（周期の取り違えで全部同じにならない）。
        self.assertEqual(len({css_color(f"oklch(60% 0.1 {h})") for h in (0, 90, 180, 270)}), 4)

    def test_lightness_chroma_clamping_and_out_of_gamut(self):
        # L は 0 未満を 0、1 超を 1 に切り詰める。C の負値は 0（無彩色）に切り詰め、上限は切り詰めない。
        self.assertEqual(
            colors_of(["oklch(-20% 0 0)", "oklch(-0.5 0 0)", "oklch(120% 0 0)", "oklch(1.5 0 0)"]),
            ["#000000", "#000000", "#ffffff", "#ffffff"],
        )
        self.assertEqual(css_color("oklch(-10% 0.1 30)"), css_color("oklch(0% 0.1 30)"))
        self.assertEqual(css_color("oklch(150% 0.1 30)"), css_color("oklch(100% 0.1 30)"))
        self.assertEqual(css_color("oklch(50% -0.1 40)"), css_color("oklch(50% 0 40)"))
        self.assertEqual(css_color("oklch(50% -100% 40)"), css_color("oklch(50% 0 0)"))
        self.assertEqual(css_color("oklch(50% -1e200 40)"), "#636363")
        # C の割合は 100% = 0.4。
        self.assertEqual(css_color("oklch(50% 100% 40)"), css_color("oklch(50% 0.4 40)"))
        self.assertEqual(css_color("oklch(50% 50% 40)"), css_color("oklch(50% 0.2 40)"))
        # sRGB ガマット外（大きな C・割合 100% 超・極端な有限値）は最終 RGB を 0〜1 に切り詰める。
        self.assertEqual(
            colors_of([
                "oklch(50% 0.4 30)",
                "oklch(50% 100% 30)",
                "oklch(50% 0.8 30)",
                "oklch(80% 0.4 140)",
                "oklch(50% 300% 30)",
                "oklch(50% 1e200 0)",
                "oklch(50% 1.5e308 270)",
            ]),
            ["#fd0000", "#fd0000", "#ff0000", "#00f000", "#ff0000", "#ff0000", "#ff00ff"],
        )

    def test_alpha_clamping_and_equivalence(self):
        # アルファの範囲外切り詰め。
        html = (
            '<div style="background-color:yellow">'
            '<p style="color:oklch(0% 0 0 / 1.5);background-color:oklch(42.09% 0.19345 328.363 / 200%)">hi</p>'
            '<p style="color:oklch(0% 0 0 / -0.5);border:1px solid oklch(100% 0 0 / -20%)">lo</p>'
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
            '<p style="background-color:red;background-color:oklch(50% 0.1 180 / 0);'
            'color:oklch(50% 0.1 180 / 0);border:1px solid oklch(60% 0.1 270 / 0%)">zero</p>'
            '<p style="background-color:red;background-color:transparent;'
            'color:rgba(0,117,101,0);border:1px solid rgba(105,125,188,0)">zero_ref</p>'
            '<p style="background-color:oklch(42.09% 0.19345 328.363 / 1);'
            'color:oklch(50% 0.1 180 / 100%);border:1px solid oklch(0% 0 0 / 1)">one</p>'
            '<p style="background-color:#800080;color:#007565;border:1px solid #000000">one_ref</p>'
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

    def test_invalid_oklch_declarations_ignored_without_error(self):
        # 不正な宣言はその宣言だけが無視され、後続の規則が効き ViewerError にならない。
        invalids = [
            "oklch()",
            "oklch(50% 0.1)",
            "oklch(50% 0.1 180 0.5)",
            "oklch(50%, 0.1, 180)",
            "oklch(50%, 0.1, 180, 0.5)",
            "oklch(50% 0.1, 180)",
            "oklch(50% 0.1 180 / 0.5, 1)",
            "oklcha(50% 0.1 180)",
            "oklch(from red l c h)",
            "oklch(50% 0.1 180 /)",
            "oklch(50% 0.1 180 / 0.5 1)",
            "oklch(50% 0.1 180 / 0.5 / 1)",
            "oklch(50px 0.1 180)",
            "oklch(50deg 0.1 180)",
            "oklch(50% 0.1px 180)",
            "oklch(50% 0.1 180px)",
            "oklch(50% 0.1 180%)",
            "oklch(50% 0.1 180foo)",
            "oklch(50% 0.1 180 / 0.5px)",
            "oklch(none 0.1 180)",
            "oklch(50% none 180)",
            "oklch(50% 0.1 none)",
            "oklch(50% 0.1 180 / none)",
            "oklch (50% 0.1 180)",
            "oklch(1e500 0.1 180)",
            "oklch(50% 1e500 180)",
            "oklch(50% 0.1 1e500)",
            "oklch(50% 0.1 1e500deg)",
            "oklch(50% 1e500% 180)",
            "oklch(50% 0.1 180 / 1e500)",
            "oklch(50%0.1 180)",
        ]
        html = "".join(
            f'<p style="color:#112233;color:{bad};background-color:#445566;background-color:{bad};'
            f'border:1px solid #778899;border:1px solid {bad}">i{idx}</p>'
            for idx, bad in enumerate(invalids)
        ) + (
            '<p style="color:#112233;border:1px solid #778899;color:oklch(50% 0.1 180">unclosed</p>'
            '<p style="color:oklch(50%, 0.1, 180);color:oklch(100% 0 0)">after_bad</p>'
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
        #   bg oklch(62.7955% 0.257683 29.2339 / 0.5) (#ff0000) -> #ffbf00
        #   color oklch(0% 0 0 / 0.5) (#000000) -> #bfbf00
        #   border oklch(42.09% 0.19345 328.363 / 50%) (#800080) -> #dfbf20
        # 継承: color oklch(0% 0 0 / 0.5) (#000000, a=0.5) on #ffff00 -> #808000
        html = (
            '<div style="background-color:yellow">'
            '<p style="background-color:oklch(62.7955% 0.257683 29.2339 / 0.5);color:oklch(0% 0 0 / 0.5);'
            'border:1px solid oklch(42.09% 0.19345 328.363 / 50%);opacity:0.5">combo</p>'
            '<div style="color:oklch(0% 0 0 / 0.5)">'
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
        # oklch(62.7955% 0.257683 29.2339 / 0.5) は #ff0000, a=0.5 なので段6fa〜6feと同じ期待値になる。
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
                    '<td style="background-color:oklch(62.7955% 0.257683 29.2339 / 0.5)">A</td><td>B</td></tr></table>'
                )
                runs = layout(html.encode(), 320, 100)
                cell_fills = [c for l, t, r, b, c in fills(runs) if l == t == 0]
                self.assertEqual(cell_fills[-1], expected)
                self.assertFalse(text_run(runs, "A").get("background"))

    def test_table_cell_alpha_zero_and_opacity_combo(self):
        html_zero = (
            '<table style="background-color:yellow"><col style="background-color:blue">'
            '<tr><td style="background-color:oklch(62.7955% 0.257683 29.2339 / 0)">A</td></tr></table>'
        )
        runs_zero = layout(html_zero.encode(), 320, 100)
        self.assertEqual(fills(runs_zero)[-1][4], "#0000ff")
        self.assertFalse(text_run(runs_zero, "A").get("background"))
        html_combo = (
            '<table style="background-color:yellow"><col style="background-color:blue">'
            '<tr><td style="background-color:oklch(62.7955% 0.257683 29.2339 / 0.5);opacity:0.5">A</td></tr></table>'
        )
        runs_combo = layout(html_combo.encode(), 320, 100)
        self.assertEqual([c for l, t, r, b, c in fills(runs_combo) if l == t == 0][-1], "#4000bf")
        self.assertFalse(text_run(runs_combo, "A").get("background"))

    def test_border_color_shorthand_and_sides(self):
        html = (
            '<p style="border-style:solid;border-width:1px;'
            'border-color:oklch(62.7955% 0.257683 29.2339 / 0.5) oklch(0% 0 0 / 0.5)">A</p>'
        )
        runs = layout(html.encode(), 320, 100)
        self.assertEqual(
            [line[3] for line in borders(runs)[0][4]],
            ["#ff8080", "#808080", "#ff8080", "#808080"],
        )

    def test_existing_color_syntaxes_unchanged(self):
        # 現行維持: 色名・16進・rgb()・hsl()・hwb()・lab()・lch()・oklab()・transparent・currentcolor は従来のまま。
        # 未対応の他の色関数（color() 等）は従来どおり無効（宣言を無視）。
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
            ]),
            ["#ff0000", "#00ff00", "#0000ff", "#80c080", "#80c080", "#80c080", "#856caa", "#697e49", "#88497e"],
        )
        runs = layout(
            '<p style="color:#112233;color:color(prophoto-rgb 1 0 0)">a</p>'
            '<p style="color:#112233;color:oklch(62.7955% 0.257683 29.2339 / 0.5) !important">b</p>'.encode(),
            320, 100,
        )
        self.assertEqual(text_run(runs, "a")["color"], "#112233")
        self.assertEqual(text_run(runs, "b")["color"], "#ff8080")


if __name__ == "__main__":
    unittest.main()
