"""段6fb　hwb() の色構文と段6ey/6ez/6faの合成経路への接続の回帰。"""

import math
import unittest

from kagami import layout


def fills(runs):
    return [f for r in runs for f in r.get("fills", ())]


def borders(runs):
    return [b for r in runs for b in r.get("borders", ())]


def text_run(runs, text):
    return next(r for r in runs if r.get("text") == text)


def colors_of(values):
    # 各 値 を color として <p> に与え、描かれた文字色を順に返す。
    html = "".join(f'<p style="color:{val}">c{idx}</p>' for idx, val in enumerate(values))
    runs = layout(html.encode(), 320, 100)
    return [text_run(runs, f"c{idx}")["color"] for idx in range(len(values))]


class HwbColorSyntaxTests(unittest.TestCase):
    def test_minimal_repro_table_cell(self):
        # 最小再現: セルAの背景(hwb(120 0% 50% / 0.5) = #008000, a=0.5)・
        # 文字(hwb(240 0% 0% / 0.5) = #0000ff, a=0.5)・
        # 枠(hwb(0 0% 0% / 50%) = #ff0000, a=0.5) が白下地と合成され、セルBは既定色のまま。
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:hwb(120 0% 50% / 0.5);'
            'color:hwb(240 0% 0% / 0.5);'
            'border:1px solid hwb(0 0% 0% / 50%)">A</td>'
            '<td>B</td></tr></table>'
        )
        runs = layout(html.encode(), 320, 100)
        self.assertEqual(fills(runs), [[0, 0, 32, 22, "#80c080"]])
        a = text_run(runs, "A")
        self.assertEqual(a["color"], "#8080ff")
        self.assertFalse(a.get("background"))
        self.assertEqual([line[3] for line in borders(runs)[0][4]], ["#ff8080"] * 4)
        self.assertEqual(text_run(runs, "B")["color"], "#000000")

    def test_forms_across_properties(self):
        # 空白区切り＋/ のアルファ、白み・黒みの数値（100 が 100%）、大文字、
        # 16進表記・rgb()・hsl() との対照。color / background-color / 枠色のすべてで同じ。
        cases = [
            ("m1", "hwb(120 0% 50%)", "#008000"),
            ("m2", "hwb(120 0% 50% / 0.5)", "#80c080"),
            ("m3", "hwb(120 0% 50%/50%)", "#80c080"),
            ("m4", "hwb(120 0 50)", "#008000"),
            ("m5", "hwb(120 0 50 / 0.5)", "#80c080"),
            ("m6", "HWB(240 0% 0% / 0.5)", "#8080ff"),
            ("m7", "hwb(  120   0%   50%  )", "#008000"),
            ("hex_ref", "#008000", "#008000"),
            ("rgb_ref", "rgb(0, 128, 0)", "#008000"),
            ("hsl_ref", "hsl(120 100% 25%)", "#008000"),
            ("rgba_ref", "rgba(0, 128, 0, 0.5)", "#80c080"),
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

    def test_pure_hue_matches_hsl(self):
        # 白み・黒みが 0% の hwb(H 0% 0%) は hsl(H 100% 50%) と同値。
        hues = [0, 30, 60, 90, 120, 150, 180, 210, 240, 270, 300, 330]
        hwb = colors_of([f"hwb({h} 0% 0%)" for h in hues])
        hsl = colors_of([f"hsl({h} 100% 50%)" for h in hues])
        self.assertEqual(hwb, hsl)
        self.assertEqual(hwb[0], "#ff0000")
        self.assertEqual(hwb[4], "#00ff00")
        self.assertEqual(hwb[8], "#0000ff")

    def test_whiteness_and_blackness_only(self):
        # 白みのみ・黒みのみ（合計 100% 未満）。§8.1: rgb * (1 - w - b) + w。
        #   hwb(0 25% 0%):   R=1*0.75+0.25=1,   G=B=0.25  -> #ff4040
        #   hwb(0 0% 25%):   R=0.75,            G=B=0     -> #bf0000
        #   hwb(120 20% 30%): G=0.5+0.2=0.7(#b2), R=B=0.2(#33) -> #33b233
        self.assertEqual(
            colors_of(["hwb(0 25% 0%)", "hwb(0 0% 25%)", "hwb(120 20% 30%)"]),
            ["#ff4040", "#bf0000", "#33b233"],
        )

    def test_white_plus_black_at_or_over_100_is_gray(self):
        # 合計 100% ちょうど・超は色相の無い灰色（比率を保って正規化）。
        #   25% + 75% -> 0.25 -> 64(#40)   60% + 80% -> 0.6/1.4=0.4286 -> 109(#6d)
        #   100% + 0% -> 白   0% + 100% -> 黒   50% + 50% -> 128(#80)   100% + 100% -> 128(#80)
        values = [
            "hwb(0 25% 75%)", "hwb(200 25% 75%)", "hwb(0 60% 80%)", "hwb(0 100% 0%)",
            "hwb(0 0% 100%)", "hwb(0 50% 50%)", "hwb(90 100% 100%)", "hwb(0 150% 0%)", "hwb(0 0% 150%)",
        ]
        self.assertEqual(
            colors_of(values),
            ["#404040", "#404040", "#6d6d6d", "#ffffff", "#000000", "#808080", "#808080", "#ffffff", "#000000"],
        )

    def test_negative_whiteness_blackness_follow_the_formula(self):
        # 負値は変換前に 0% へ切り詰めず、式どおり計算して最終 RGB 成分だけを 0〜1 に切り詰める。
        #   hwb(30 -50% 50%): 色相 30 の基準 (1, 0.5, 0)、scale = 1.0
        #     R=1-0.5=0.5(#80) G=0.5-0.5=0 B=-0.5 -> 0  => #800000
        #     （先に白み 0% へ切り詰めると scale=0.5 で G=0.25 になり #800000 にならない）
        #   hwb(0 -10% 0%): R=1.1-0.1=1.0, G=B=-0.1 -> 0 => #ff0000
        #   hwb(0 120% -30%): 合計 0.9 < 1。scale=0.1: R=0.1+1.2=1.3 -> 1, G=B=1.2 -> 1 => #ffffff
        #   hwb(0 -20% -20%): scale=1.4: R=1.4-0.2=1.2 -> 1, G=B=-0.2 -> 0 => #ff0000
        values = ["hwb(30 -50% 50%)", "hwb(0 -10% 0%)", "hwb(0 120% -30%)", "hwb(0 -20% -20%)"]
        self.assertEqual(colors_of(values), ["#800000", "#ff0000", "#ffffff", "#ff0000"])
        # 数値形式でも同じ。
        self.assertEqual(colors_of(["hwb(30 -50 50)"]), ["#800000"])

    def test_hue_angle_units_and_wraparound(self):
        cases = [
            ("hwb(120deg 0% 50%)", "#008000"),
            ("hwb(200grad 0% 0%)", "#00ffff"),
            (f"hwb({math.pi}rad 0% 0%)", "#00ffff"),
            ("hwb(0.5turn 0% 0%)", "#00ffff"),
            ("hwb(-120 0% 0%)", "#0000ff"),
            ("hwb(480deg 0% 0%)", "#00ff00"),
            ("hwb(-0.25turn 0% 0%)", "#8000ff"),
            ("hwb(1turn 0% 0%)", "#ff0000"),
            ("hwb(120DEG 0% 50%)", "#008000"),
            ("hwb(720 0% 0%)", "#ff0000"),
        ]
        self.assertEqual(colors_of([v for v, _ in cases]), [e for _, e in cases])

    def test_alpha_clamping_and_equivalence(self):
        # アルファの範囲外切り詰め。アルファ1は同値の不透明色と一致。
        html = (
            '<div style="background-color:yellow">'
            '<p style="color:hwb(0 0% 0% / 1.5);background-color:hwb(120 0% 50% / 200%)">hi</p>'
            '<p style="color:hwb(0 0% 0% / -0.5);border:1px solid hwb(120 0% 50% / -20%)">lo</p>'
            '</div>'
        )
        runs = layout(html.encode(), 320, 100)
        hi = text_run(runs, "hi")
        self.assertEqual((hi["color"], hi["background"]), ("#ff0000", "#008000"))
        lo = text_run(runs, "lo")
        self.assertEqual(lo["color"], "#ffff00")
        self.assertEqual([line[3] for line in borders(runs)[0][4]], ["#ffff00"] * 4)

    def test_alpha_zero_and_alpha_one_equivalence(self):
        html = (
            '<div style="background-color:yellow">'
            '<p style="background-color:red;background-color:hwb(240 0% 0% / 0);'
            'color:hwb(240 0% 0% / 0);border:1px solid hwb(120 0% 50% / 0%)">zero</p>'
            '<p style="background-color:red;background-color:transparent;'
            'color:rgba(0,0,255,0);border:1px solid rgba(0,128,0,0)">zero_ref</p>'
            '<p style="background-color:hwb(0 0% 0% / 1);color:hwb(240 0% 0% / 100%);'
            'border:1px solid hwb(120 0% 50% / 1)">one</p>'
            '<p style="background-color:#ff0000;color:#0000ff;border:1px solid #008000">one_ref</p>'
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

    def test_invalid_hwb_declarations_ignored_without_error(self):
        # 不正な宣言はその宣言だけが無視され、後続の規則が効き ViewerError にならない。
        invalids = [
            "hwb()",
            "hwb(120 0%)",
            "hwb(120 0% 50% 0.5)",
            "hwb(120, 0%, 50%)",
            "hwb(120, 0%, 50%, 0.5)",
            "hwb(120 0%, 50%)",
            "hwb(120 0% 50% / 0.5, 1)",
            "hwba(120 0% 50%)",
            "hwba(120 0% 50% / 0.5)",
            "hwb(120 0% 50% /)",
            "hwb(120 0% 50% / 0.5 1)",
            "hwb(120 0% 50% / 0.5 / 1)",
            "hwb(120px 0% 50%)",
            "hwb(120% 0% 50%)",
            "hwb(120 0px 50%)",
            "hwb(120 0% 50% / 0.5px)",
            "hwb(none% 0% 50%)",
            "hwb(120 -none 50%)",
            "hwb(120 0% 50% / none%)",
            "hwb (120 0% 50%)",
            "hwb(1e500 0% 50%)",
            "hwb(120 1e500% 50%)",
            "hwb(120deg0% 50%)",
        ]
        html = "".join(
            f'<p style="color:#112233;color:{bad};background-color:#445566;background-color:{bad};'
            f'border:1px solid #778899;border:1px solid {bad}">i{idx}</p>'
            for idx, bad in enumerate(invalids)
        ) + (
            '<p style="color:#112233;border:1px solid #778899;color:hwb(120 0% 50%">unclosed</p>'
            '<p style="color:hwb(120, 0%, 50%);color:hwb(240 0% 0%)">after_bad</p>'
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
        self.assertEqual(text_run(runs, "after_bad")["color"], "#0000ff")

    def test_combined_with_opacity_and_inheritance(self):
        # opacity との併用（両方のアルファが掛け合わされる）、および color の継承。
        # 黄下地(#ffff00) に対し alpha = 0.5 * 0.5 = 0.25（段6faと同じ値）:
        #   bg hwb(0 0% 0% / 0.5) (#ff0000) -> #ffbf00 / color hwb(240 0% 0% / 0.5) (#0000ff) -> #bfbf40
        #   border hwb(120 0% 50% / 50%) (#008000) -> #bfdf00
        html = (
            '<div style="background-color:yellow">'
            '<p style="background-color:hwb(0 0% 0% / 0.5);color:hwb(240 0% 0% / 0.5);'
            'border:1px solid hwb(120 0% 50% / 50%);opacity:0.5">combo</p>'
            '<div style="color:hwb(240 0% 0% / 0.5)">'
            '<p style="border:1px solid">inherit</p>'
            '</div>'
            '</div>'
        )
        runs = layout(html.encode(), 320, 100)
        combo = text_run(runs, "combo")
        self.assertEqual(combo["background"], "#ffbf00")
        self.assertEqual(combo["color"], "#bfbf40")
        b_list = borders(runs)
        self.assertEqual([line[3] for line in b_list[0][4]], ["#bfdf00"] * 4)
        inh = text_run(runs, "inherit")
        self.assertEqual(inh["color"], "#808080")
        self.assertEqual([line[3] for line in b_list[1][4]], ["#808080"] * 4)

    def test_table_cell_background_layer_compositing(self):
        # 表・列グループ・列・行グループ・行・セルの重なり順で下地の色と合成される（段6faと同じ期待値）。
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
                    '<td style="background-color:hwb(0 0% 0% / 0.5)">A</td><td>B</td></tr></table>'
                )
                runs = layout(html.encode(), 320, 100)
                cell_fills = [c for l, t, r, b, c in fills(runs) if l == t == 0]
                self.assertEqual(cell_fills[-1], expected)
                self.assertFalse(text_run(runs, "A").get("background"))

    def test_table_cell_alpha_zero_and_opacity_combo(self):
        html_zero = (
            '<table style="background-color:yellow"><col style="background-color:blue">'
            '<tr><td style="background-color:hwb(0 0% 0% / 0)">A</td></tr></table>'
        )
        runs_zero = layout(html_zero.encode(), 320, 100)
        self.assertEqual(fills(runs_zero)[-1][4], "#0000ff")
        self.assertFalse(text_run(runs_zero, "A").get("background"))
        html_combo = (
            '<table style="background-color:yellow"><col style="background-color:blue">'
            '<tr><td style="background-color:hwb(0 0% 0% / 0.5);opacity:0.5">A</td></tr></table>'
        )
        runs_combo = layout(html_combo.encode(), 320, 100)
        self.assertEqual([c for l, t, r, b, c in fills(runs_combo) if l == t == 0][-1], "#4000bf")
        self.assertFalse(text_run(runs_combo, "A").get("background"))

    def test_border_color_shorthand_and_sides(self):
        html = (
            '<p style="border-style:solid;border-width:1px;'
            'border-color:hwb(0 0% 0% / 0.5) hwb(240 0% 0% / 0.5)">A</p>'
        )
        runs = layout(html.encode(), 320, 100)
        self.assertEqual(
            [line[3] for line in borders(runs)[0][4]],
            ["#ff8080", "#8080ff", "#ff8080", "#8080ff"],
        )

    def test_existing_color_syntaxes_unchanged(self):
        # 現行維持: 色名・16進・rgb()・hsl()・transparent と、未対応の他の色関数（color() 等）は従来のまま。
        # （lab() は段6fc、lch() は段6fd、oklab() は段6fe、oklch() は段6ffで対応済みのため、未対応代表例を color() へ差し替え）
        self.assertEqual(
            colors_of(["red", "#0f0", "#0000ff", "rgb(0 128 0 / 0.5)", "hsl(120 100% 25% / 0.5)"]),
            ["#ff0000", "#00ff00", "#0000ff", "#80c080", "#80c080"],
        )
        runs = layout(
            '<p style="color:#112233;color:color(xyz-unknown 1 0 0)">a</p>'
            '<p style="color:#112233;color:hwb(0 0% 0% / 0.5) !important">b</p>'.encode(),
            320, 100,
        )
        self.assertEqual(text_run(runs, "a")["color"], "#112233")
        self.assertEqual(text_run(runs, "b")["color"], "#ff8080")


if __name__ == "__main__":
    unittest.main()
