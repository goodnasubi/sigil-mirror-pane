"""段6fa　hsl() / hsla() の色構文と段6ey/6ezの合成経路への接続の回帰。"""

import math
import unittest

from kagami import layout


def fills(runs):
    return [f for r in runs for f in r.get("fills", ())]


def borders(runs):
    return [b for r in runs for b in r.get("borders", ())]


def text_run(runs, text):
    return next(r for r in runs if r.get("text") == text)


class HslColorSyntaxTests(unittest.TestCase):
    def test_minimal_repro_table_cell(self):
        # 最小再現: セルAの背景(hsl(120 100% 25% / 0.5) = #008000, a=0.5)・
        # 文字(hsla(240, 100%, 50%, 0.5) = #0000ff, a=0.5)・
        # 枠(hsl(0 100% 50% / 50%) = #ff0000, a=0.5) が白下地と合成され、セルBは既定色のまま。
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:hsl(120 100% 25% / 0.5);'
            'color:hsla(240, 100%, 50%, 0.5);'
            'border:1px solid hsl(0 100% 50% / 50%)">A</td>'
            '<td>B</td></tr></table>'
        )
        runs = layout(html.encode(), 320, 100)
        self.assertEqual(fills(runs), [[0, 0, 32, 22, "#80c080"]])
        a = text_run(runs, "A")
        self.assertEqual(a["color"], "#8080ff")
        self.assertFalse(a.get("background"))
        self.assertEqual([line[3] for line in borders(runs)[0][4]], ["#ff8080"] * 4)
        self.assertEqual(text_run(runs, "B")["color"], "#000000")

    def test_legacy_and_modern_forms_across_properties(self):
        # 旧来形式／新形式 × color / background-color / 枠色、hsl()/hsla() 同義、
        # 新形式の彩度・明度数値、/ の前後空白省略、16進表記・rgb() との対照。
        cases = [
            ("l1", "hsl(120, 100%, 25%)", "#008000"),
            ("l2", "hsla(120, 100%, 25%)", "#008000"),
            ("l3", "hsl(120, 100%, 25%, 0.5)", "#80c080"),
            ("l4", "hsla(120, 100%, 25%, 50%)", "#80c080"),
            ("m1", "hsl(120 100% 25%)", "#008000"),
            ("m2", "hsla(120 100% 25%)", "#008000"),
            ("m3", "hsl(120 100% 25% / 0.5)", "#80c080"),
            ("m4", "hsla(120 100% 25%/50%)", "#80c080"),
            ("m5", "hsl(120 100 25)", "#008000"),
            ("m6", "hsl(120 100 25% / 0.5)", "#80c080"),
            ("m7", "HSL(240 100% 50% / 0.5)", "#8080ff"),
            ("hex_ref", "#008000", "#008000"),
            ("rgb_ref", "rgb(0, 128, 0)", "#008000"),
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

    def test_representative_hsl_to_rgb_matches_hex_and_rgb(self):
        # 原色・補色・灰色・白黒等の代表値で16進表記・rgb()と一致する。
        cases = [
            ("red", "hsl(0, 100%, 50%)", "#ff0000"),
            ("lime", "hsl(120, 100%, 50%)", "#00ff00"),
            ("blue", "hsl(240, 100%, 50%)", "#0000ff"),
            ("yellow", "hsl(60, 100%, 50%)", "#ffff00"),
            ("cyan", "hsl(180, 100%, 50%)", "#00ffff"),
            ("magenta", "hsl(300, 100%, 50%)", "#ff00ff"),
            ("orange", "hsl(30, 100%, 50%)", "#ff8000"),
            ("black", "hsl(0, 0%, 0%)", "#000000"),
            ("white", "hsl(0, 0%, 100%)", "#ffffff"),
            ("gray", "hsl(0, 0%, 50%)", "#808080"),
        ]
        html = "".join(f'<p style="color:{val}">{label}</p>' for label, val, _ in cases)
        runs = layout(html.encode(), 320, 100)
        for label, _val, exp in cases:
            with self.subTest(label=label):
                self.assertEqual(text_run(runs, label)["color"], exp)

    def test_hue_angle_units_and_wraparound(self):
        # 色相の角度単位（無単位・deg・grad・rad・turn）と負値・360度超の正規化。
        cases = [
            ("deg", "hsl(120deg, 100%, 50%)", "#00ff00"),
            ("grad", "hsl(200grad 100% 50%)", "#00ffff"),
            ("rad", f"hsl({math.pi}rad 100% 50%)", "#00ffff"),
            ("turn", "hsl(0.5turn, 100%, 50%)", "#00ffff"),
            ("neg_deg", "hsl(-120, 100%, 50%)", "#0000ff"),
            ("over_deg", "hsl(480deg 100% 50%)", "#00ff00"),
            ("neg_turn", "hsl(-0.25turn 100% 50%)", "#8000ff"),
            ("full_turn", "hsl(1turn, 100%, 50%)", "#ff0000"),
            ("upper_unit", "hsl(120DEG 100% 25%)", "#008000"),
        ]
        html = "".join(f'<p style="color:{val}">{label}</p>' for label, val, _ in cases)
        runs = layout(html.encode(), 320, 100)
        for label, _val, exp in cases:
            with self.subTest(label=label):
                self.assertEqual(text_run(runs, label)["color"], exp)

    def test_clamping_saturation_lightness_and_alpha(self):
        # 彩度・明度・アルファの範囲外切り詰め。
        html = (
            '<div style="background-color:yellow">'
            '<p style="color:hsl(0, 150%, 50%);background-color:hsl(120 120 150 / 1.5)">hi</p>'
            '<p style="color:hsl(120, -20%, 50%);background-color:hsl(240 -10 -20 / 200%)">lo_sl</p>'
            '<p style="color:hsl(0 100% 50% / -0.5);border:1px solid hsla(120, 100%, 25%, -20%)">lo_a</p>'
            '</div>'
        )
        runs = layout(html.encode(), 320, 100)
        hi = text_run(runs, "hi")
        self.assertEqual(hi["color"], "#ff0000")
        self.assertEqual(hi["background"], "#ffffff")
        lo_sl = text_run(runs, "lo_sl")
        self.assertEqual(lo_sl["color"], "#808080")
        self.assertEqual(lo_sl["background"], "#000000")
        lo_a = text_run(runs, "lo_a")
        self.assertEqual(lo_a["color"], "#ffff00")
        self.assertEqual([line[3] for line in borders(runs)[0][4]], ["#ffff00"] * 4)

    def test_alpha_zero_and_alpha_one_equivalence(self):
        # アルファ1は同値の不透明色と一致。
        # 背景色のアルファ0は transparent と同じく下地が見え、
        # 文字色・枠色のアルファ0は同値の rgba(..., 0) と同じ合成結果になる。
        html = (
            '<div style="background-color:yellow">'
            '<p style="background-color:red;background-color:hsla(240, 100%, 50%, 0);'
            'color:hsl(240 100% 50% / 0);border:1px solid hsl(120 100% 25% / 0%)">zero</p>'
            '<p style="background-color:red;background-color:transparent;'
            'color:rgba(0,0,255,0);border:1px solid rgba(0,128,0,0)">zero_ref</p>'
            '<p style="background-color:hsla(0, 100%, 50%, 1);color:hsl(240 100% 50% / 100%);'
            'border:1px solid hsla(120, 100%, 25%, 1)">one</p>'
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

    def test_invalid_hsl_declarations_ignored_without_error(self):
        # 不正な宣言はその宣言だけが無視され、後続の規則が効き ViewerError にならない。
        invalids = [
            "hsl()",
            "hsl(120, 100%)",
            "hsl(120, 100%, 25%, 0.5, 1)",
            "hsl(120, 100%, 25%,)",
            "hsl(120, 100, 25)",
            "hsla(120, 100%, 25, 0.5)",
            "hsl(120, 100%, 25% / 0.5)",
            "hsl(120 100% 25%, 0.5)",
            "hsl(120 100% 25% 0.5)",
            "hsl(120 100% 25% /)",
            "hsl(120px, 100%, 50%)",
            "hsl(120%, 100%, 50%)",
            "hsl(120, 100px, 50%)",
            "hsl(120, 100%, 50%, 0.5px)",
            "hsl(none, 100%, 50%)",
            "hsl(120, 100%, 50%, none)",
            "hsl (120, 100%, 50%)",
            "hsl(1e500, 100%, 50%)",
        ]
        html = "".join(
            f'<p style="color:#112233;color:{bad};background-color:#445566;background-color:{bad};'
            f'border:1px solid #778899;border:1px solid {bad}">i{idx}</p>'
            for idx, bad in enumerate(invalids)
        ) + (
            '<p style="color:#112233;border:1px solid #778899;color:hsl(120, 100%, 25%">unclosed</p>'
            '<p style="color:hsl(120, 100, 25);color:hsl(240 100% 50%)">after_bad</p>'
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
        # opacity との併用（両方のアルファが掛け合わされる）、および color の継承・currentcolor。
        # 黄下地(#ffff00) に対し alpha = 0.5 * 0.5 = 0.25:
        #   bg hsl(0 100% 50% / 0.5) (#ff0000): R=255, G=round(255*0.75)=191(bf), B=0 -> #ffbf00
        #   color hsla(240, 100%, 50%, 0.5) (#0000ff): R=191(bf), G=191(bf), B=64(40) -> #bfbf40
        #   border hsl(120 100% 25% / 50%) (#008000): R=191(bf), G=round(255+0.25*(128-255))=223(df), B=0 -> #bfdf00
        html = (
            '<div style="background-color:yellow">'
            '<p style="background-color:hsl(0 100% 50% / 0.5);color:hsla(240, 100%, 50%, 0.5);'
            'border:1px solid hsl(120 100% 25% / 50%);opacity:0.5">combo</p>'
            '<div style="color:hsl(240 100% 50% / 0.5)">'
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
        # 継承: #0000ff (alpha=0.5) over yellow (#ffff00) -> R=128(80), G=128(80), B=128(80)
        inh = text_run(runs, "inherit")
        self.assertEqual(inh["color"], "#808080")
        self.assertEqual([line[3] for line in b_list[1][4]], ["#808080"] * 4)

    def test_table_cell_background_layer_compositing(self):
        # 表・列グループ・列・行グループ・行・セルの重なり順で下地の色と合成される。
        # hsl(0 100% 50% / 0.5) (= #ff0000, a=0.5) を各下地に合成:
        #   yellow (#ffff00): #ff8000
        #   purple (#800080): R=round(128+0.5*127)=192(c0), G=0, B=64(40) -> #c00040
        #   blue   (#0000ff): #800080
        #   green  (#008000): #804000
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
                    '<td style="background-color:hsl(0 100% 50% / 0.5)">A</td><td>B</td></tr></table>'
                )
                runs = layout(html.encode(), 320, 100)
                cell_fills = [c for l, t, r, b, c in fills(runs) if l == t == 0]
                self.assertEqual(cell_fills[-1], expected)
                self.assertFalse(text_run(runs, "A").get("background"))

    def test_table_cell_alpha_zero_and_opacity_combo(self):
        # 表のセルでアルファ0は transparent と同じく下地が見え、opacity 併用では列の上でも両方が効く。
        html_zero = (
            '<table style="background-color:yellow"><col style="background-color:blue">'
            '<tr><td style="background-color:hsl(0 100% 50% / 0)">A</td></tr></table>'
        )
        runs_zero = layout(html_zero.encode(), 320, 100)
        self.assertEqual(fills(runs_zero)[-1][4], "#0000ff")
        self.assertFalse(text_run(runs_zero, "A").get("background"))

        # hsl(0 100% 50% / 0.5) * opacity 0.5 = 0.25 over blue (#0000ff):
        # R=round(63.75)=64(40), G=0, B=round(255*0.75)=191(bf) -> #4000bf
        html_combo = (
            '<table style="background-color:yellow"><col style="background-color:blue">'
            '<tr><td style="background-color:hsla(0, 100%, 50%, 0.5);opacity:0.5">A</td></tr></table>'
        )
        runs_combo = layout(html_combo.encode(), 320, 100)
        self.assertEqual([c for l, t, r, b, c in fills(runs_combo) if l == t == 0][-1], "#4000bf")
        self.assertFalse(text_run(runs_combo, "A").get("background"))

    def test_border_color_shorthand_and_sides(self):
        html = (
            '<p style="border-style:solid;border-width:1px;'
            'border-color:hsl(0 100% 50% / 0.5) hsla(240, 100%, 50%, 0.5)">A</p>'
        )
        runs = layout(html.encode(), 320, 100)
        self.assertEqual(
            [line[3] for line in borders(runs)[0][4]],
            ["#ff8080", "#8080ff", "#ff8080", "#8080ff"],
        )


if __name__ == "__main__":
    unittest.main()
