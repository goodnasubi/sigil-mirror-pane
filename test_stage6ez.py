"""段6ez　#rgba / #rrggbbaa の16進アルファ表記と既存合成経路への接続の回帰。"""

import unittest

from kagami import layout


def fills(runs):
    return [f for r in runs for f in r.get("fills", ())]


def borders(runs):
    return [b for r in runs for b in r.get("borders", ())]


def text_run(runs, text):
    return next(r for r in runs if r.get("text") == text)


class HexAlphaColorSyntaxTests(unittest.TestCase):
    def test_minimal_repro_table_cell(self):
        # 最小再現: セルAの背景(#ff000080, alpha=128/255)・文字(#00f8=#0000ff88, alpha=136/255)・
        # 枠(#00800080, alpha=128/255)が白下地と合成され、セルBは既定色のまま。
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:#ff000080;color:#00f8;border:1px solid #00800080">A</td>'
            '<td>B</td></tr></table>'
        )
        runs = layout(html.encode(), 320, 100)
        self.assertEqual(fills(runs), [[0, 0, 32, 22, "#ff7f7f"]])
        a = text_run(runs, "A")
        self.assertEqual(a["color"], "#7777ff")
        self.assertFalse(a.get("background"))
        self.assertEqual([line[3] for line in borders(runs)[0][4]], ["#7fbf7f"] * 4)
        self.assertEqual(text_run(runs, "B")["color"], "#000000")

    def test_4digit_and_8digit_across_properties_and_case(self):
        # 4桁／8桁 × color / background-color / 枠色、大文字小文字混在、#rgb / #rrggbb / rgba() との対照。
        cases = [
            ("h4_mid", "#f008", "#ff7777", "#ff7777", "#ff7777"),
            ("h8_eq4", "#ff000088", "#ff7777", "#ff7777", "#ff7777"),
            ("h8_mid", "#ff000080", "#ff7f7f", "#ff7f7f", "#ff7f7f"),
            ("h4_upper", "#F008", "#ff7777", "#ff7777", "#ff7777"),
            ("h8_upper", "#FF000080", "#ff7f7f", "#ff7f7f", "#ff7f7f"),
            ("h4_mixed", "#0F8c", "#33ffa0", "#33ffa0", "#33ffa0"),
            ("h8_mixed", "#00ff88CC", "#33ffa0", "#33ffa0", "#33ffa0"),
            ("h4_ff", "#f00f", "#ff0000", "#ff0000", "#ff0000"),
            ("h8_ff", "#ff0000ff", "#ff0000", "#ff0000", "#ff0000"),
            ("h3_ref", "#f00", "#ff0000", "#ff0000", "#ff0000"),
            ("h6_ref", "#ff0000", "#ff0000", "#ff0000", "#ff0000"),
            ("rgba_ref", "rgba(255, 0, 0, 0.5)", "#ff8080", "#ff8080", "#ff8080"),
        ]
        html = "".join(
            f'<p style="color:{val};background-color:{val};border:1px solid {val}">{label}</p>'
            for label, val, *_ in cases
        )
        runs = layout(html.encode(), 320, 100)
        b_list = borders(runs)
        self.assertEqual(len(b_list), len(cases))
        for idx, (label, _val, exp_c, exp_bg, exp_bd) in enumerate(cases):
            with self.subTest(label=label):
                run = text_run(runs, label)
                self.assertEqual(run["color"], exp_c)
                self.assertEqual(run.get("background"), exp_bg)
                self.assertEqual([line[3] for line in b_list[idx][4]], [exp_bd] * 4)

    def test_alpha_zero_and_alpha_ff_equivalence(self):
        # アルファ ff/f は同値の #rrggbb と一致。
        # 背景色のアルファ 00/0 は transparent と同じく下地が見え、
        # 文字色・枠色のアルファ 00/0 は同値の rgba(..., 0) と同じ合成結果になる。
        html = (
            '<div style="background-color:yellow">'
            '<p style="background-color:red;background-color:#00f0;'
            'color:#00f0;border:1px solid #0800">zero4</p>'
            '<p style="background-color:red;background-color:#0000ff00;'
            'color:#0000ff00;border:1px solid #00800000">zero8</p>'
            '<p style="background-color:red;background-color:transparent;'
            'color:rgba(0,0,255,0);border:1px solid rgba(0,128,0,0)">zero_ref</p>'
            '<p style="background-color:#f00f;color:#00ff;border:1px solid #080f">one4</p>'
            '<p style="background-color:#ff0000ff;color:#0000ffff;border:1px solid #008800ff">one8</p>'
            '<p style="background-color:#ff0000;color:#0000ff;border:1px solid #008800">one_ref</p>'
            '</div>'
        )
        runs = layout(html.encode(), 320, 100)
        b_list = borders(runs)
        z4, z8, zref = text_run(runs, "zero4"), text_run(runs, "zero8"), text_run(runs, "zero_ref")
        for run, bd in ((z4, b_list[0]), (z8, b_list[1])):
            self.assertEqual(run["background"], "#ffff00")
            self.assertEqual(run["color"], zref["color"])
            self.assertEqual(bd[4], b_list[2][4])
        o4, o8, oref = text_run(runs, "one4"), text_run(runs, "one8"), text_run(runs, "one_ref")
        for run, bd in ((o4, b_list[3]), (o8, b_list[4])):
            self.assertEqual((run["color"], run["background"]), (oref["color"], oref["background"]))
            self.assertEqual(bd[4], b_list[5][4])

    def test_invalid_hex_declarations_ignored_without_error(self):
        # 桁数不正（1/2/5/7/9桁）や非16進を含む宣言はその宣言だけが無視され、後続の規則が効き ViewerError にならない。
        invalids = [
            "#",
            "#f",
            "#ff",
            "#ff000",
            "#ff00000",
            "#ff0000000",
            "#f00g",
            "#ff0000zz",
            "#1234567/",
        ]
        html = "".join(
            f'<p style="color:#112233;color:{bad};background-color:#445566;background-color:{bad};'
            f'border:1px solid #778899;border:1px solid {bad}">i{idx}</p>'
            for idx, bad in enumerate(invalids)
        ) + (
            '<p style="color:#ff000;color:#0000ff88">after_bad</p>'
        )
        runs = layout(html.encode(), 320, 100)
        b_list = borders(runs)
        self.assertEqual(len(b_list), len(invalids))
        for idx, bad in enumerate(invalids):
            with self.subTest(bad=bad):
                r = text_run(runs, f"i{idx}")
                self.assertEqual(r["color"], "#112233")
                self.assertEqual(r["background"], "#445566")
                self.assertEqual([line[3] for line in b_list[idx][4]], ["#778899"] * 4)
        self.assertEqual(text_run(runs, "after_bad")["color"], "#7777ff")

    def test_combined_with_opacity_and_inheritance(self):
        # opacity との併用（両方のアルファが掛け合わされる）、および color の継承・currentcolor。
        # #ff000080 (alpha=128/255) * opacity 0.5 -> alpha = 64/255
        # 黄下地(#ffff00) に対し:
        #   bg #ff000080: R=255, G=round(255 + 64/255*(0-255))=191(bf), B=0 -> #ffbf00
        #   color #00f8 (alpha=136/255) * 0.5 = 68/255: R=255-68=187(bb), G=187(bb), B=68(44) -> #bbbb44
        #   border #00800080 (alpha=128/255) * 0.5 = 64/255:
        #     R=255-64=191(bf), G=round(255 + 64/255*(128-255))=223(df), B=0 -> #bfdf00
        html = (
            '<div style="background-color:yellow">'
            '<p style="background-color:#ff000080;color:#00f8;'
            'border:1px solid #00800080;opacity:0.5">combo</p>'
            '<div style="color:#00f8">'
            '<p style="border:1px solid">inherit</p>'
            '</div>'
            '</div>'
        )
        runs = layout(html.encode(), 320, 100)
        combo = text_run(runs, "combo")
        self.assertEqual(combo["background"], "#ffbf00")
        self.assertEqual(combo["color"], "#bbbb44")
        b_list = borders(runs)
        self.assertEqual([line[3] for line in b_list[0][4]], ["#bfdf00"] * 4)
        # 継承: #00f8 (alpha=136/255) over yellow (#ffff00) -> R=119(77), G=119(77), B=136(88)
        inh = text_run(runs, "inherit")
        self.assertEqual(inh["color"], "#777788")
        self.assertEqual([line[3] for line in b_list[1][4]], ["#777788"] * 4)

    def test_table_cell_background_layer_compositing(self):
        # 表・列グループ・列・行グループ・行・セルの重なり順で下地の色と合成される。
        # #f008 (= #ff000088, alpha=136/255) を各下地に合成:
        #   yellow (#ffff00): R=255, G=255-136=119(77), B=0 -> #ff7700
        #   purple (#800080): R=round(128+136/255*(255-128))=196(c4), G=0, B=round(128+136/255*(0-128))=60(3c) -> #c4003c
        #   blue   (#0000ff): R=136(88), G=0, B=119(77) -> #880077
        #   green  (#008000): R=136(88), G=round(128+136/255*(0-128))=60(3c), B=0 -> #883c00
        cases = [
            ("<tr>", "#ff7700"),
            ('<colgroup style="background-color:purple"><col></colgroup><tr>', "#c4003c"),
            ('<col style="background-color:blue"><tr>', "#880077"),
            ('<col style="background-color:blue"><tbody style="background-color:green"><tr>', "#883c00"),
            ('<col style="background-color:blue"><tr style="background-color:green">', "#883c00"),
        ]
        for layers, expected in cases:
            with self.subTest(layers=layers):
                html = (
                    f'<table style="height:60px;background-color:yellow">{layers}'
                    '<td style="background-color:#f008">A</td><td>B</td></tr></table>'
                )
                runs = layout(html.encode(), 320, 100)
                cell_fills = [c for l, t, r, b, c in fills(runs) if l == t == 0]
                self.assertEqual(cell_fills[-1], expected)
                self.assertFalse(text_run(runs, "A").get("background"))

    def test_table_cell_alpha_zero_and_opacity_combo(self):
        # 表のセルでアルファ 00 は transparent と同じく下地が見え、opacity 併用では列の上でも両方が効く。
        html_zero = (
            '<table style="background-color:yellow"><col style="background-color:blue">'
            '<tr><td style="background-color:#ff000000">A</td></tr></table>'
        )
        runs_zero = layout(html_zero.encode(), 320, 100)
        self.assertEqual(fills(runs_zero)[-1][4], "#0000ff")
        self.assertFalse(text_run(runs_zero, "A").get("background"))

        # #ff000080 (alpha=128/255) * opacity 0.5 = 64/255 over blue (#0000ff):
        # R=64(40), G=0, B=255-64=191(bf) -> #4000bf
        html_combo = (
            '<table style="background-color:yellow"><col style="background-color:blue">'
            '<tr><td style="background-color:#ff000080;opacity:0.5">A</td></tr></table>'
        )
        runs_combo = layout(html_combo.encode(), 320, 100)
        self.assertEqual([c for l, t, r, b, c in fills(runs_combo) if l == t == 0][-1], "#4000bf")
        self.assertFalse(text_run(runs_combo, "A").get("background"))

    def test_border_color_shorthand_and_sides(self):
        html = (
            '<p style="border-style:solid;border-width:1px;'
            'border-color:#ff000080 #00f8">A</p>'
        )
        runs = layout(html.encode(), 320, 100)
        self.assertEqual(
            [line[3] for line in borders(runs)[0][4]],
            ["#ff7f7f", "#7777ff", "#ff7f7f", "#7777ff"],
        )


if __name__ == "__main__":
    unittest.main()
