"""段6ey　rgb() / rgba() の色構文と既存の合成経路への接続の回帰。"""

import unittest

from kagami import layout


def fills(runs):
    return [f for r in runs for f in r.get("fills", ())]


def borders(runs):
    return [b for r in runs for b in r.get("borders", ())]


def text_run(runs, text):
    return next(r for r in runs if r.get("text") == text)


class RgbColorSyntaxTests(unittest.TestCase):
    def test_minimal_repro_table_cell(self):
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:rgba(255,0,0,0.5);color:rgb(0 0 255 / 50%);'
            'border:1px solid rgba(0,128,0,0.5)">A</td><td>B</td></tr></table>'
        )
        runs = layout(html.encode(), 320, 100)
        self.assertEqual(fills(runs), [[0, 0, 32, 22, "#ff8080"]])
        a = text_run(runs, "A")
        self.assertEqual(a["color"], "#8080ff")
        self.assertFalse(a.get("background"))
        self.assertEqual([line[3] for line in borders(runs)[0][4]], ["#80c080"] * 4)
        self.assertEqual(text_run(runs, "B")["color"], "#000000")

    def test_legacy_and_modern_forms_across_properties(self):
        # 両形式（カンマ区切り・空白＋スラッシュ）× アルファあり／なし × color / background-color / 枠色、
        # 割合チャンネル、大文字小文字、色名・16進の対照。
        cases = [
            ("c1", "rgb(255, 0, 0)", "#ff0000", "#ff0000", "#ff0000"),
            ("c2", "rgba(255, 0, 0)", "#ff0000", "#ff0000", "#ff0000"),
            ("c3", "rgb(255, 0, 0, 0.5)", "#ff8080", "#ff8080", "#ff8080"),
            ("c4", "rgba(255, 0, 0, 50%)", "#ff8080", "#ff8080", "#ff8080"),
            ("c5", "rgb(100%, 0%, 0%)", "#ff0000", "#ff0000", "#ff0000"),
            ("c6", "rgba(100%, 50%, 0%, 0.5)", "#ffc080", "#ffc080", "#ffc080"),
            ("c7", "rgb(255 0 0)", "#ff0000", "#ff0000", "#ff0000"),
            ("c8", "rgba(255 0 0)", "#ff0000", "#ff0000", "#ff0000"),
            ("c9", "rgb(255 0 0 / 0.5)", "#ff8080", "#ff8080", "#ff8080"),
            ("c10", "rgba(255 0 0/50%)", "#ff8080", "#ff8080", "#ff8080"),
            ("c11", "RGB(100% 0% 0% / 100%)", "#ff0000", "#ff0000", "#ff0000"),
            ("c12", "red", "#ff0000", "#ff0000", "#ff0000"),
            ("c13", "#ff0000", "#ff0000", "#ff0000", "#ff0000"),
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

    def test_mixed_number_and_percent_and_clamping(self):
        # 数値・割合の混在: 旧来のカンマ区切りでは無効、新形式（空白区切り）では有効。
        # 範囲外の値は仕様どおり切り詰め。
        html = (
            '<p style="color:#123456;color:rgb(255, 50%, 0)">legacy_mix</p>'
            '<p style="color:#123456;color:rgba(255, 50%, 0, 0.5)">legacy_mix_a</p>'
            '<p style="color:rgb(255 50% 0)">modern_mix</p>'
            '<p style="color:rgb(255 50% 0 / 50%)">modern_mix_a</p>'
            '<p style="color:rgb(300, -20, 128);background-color:rgba(150%, -10%, 50%, 1.5)">clamp_hi</p>'
            '<p style="color:rgb(255 0 0 / -0.5);border:1px solid rgba(0, 128, 0, -20%)">clamp_lo</p>'
        )
        runs = layout(html.encode(), 320, 100)
        self.assertEqual(text_run(runs, "legacy_mix")["color"], "#123456")
        self.assertEqual(text_run(runs, "legacy_mix_a")["color"], "#123456")
        self.assertEqual(text_run(runs, "modern_mix")["color"], "#ff8000")
        self.assertEqual(text_run(runs, "modern_mix_a")["color"], "#ffc080")
        hi = text_run(runs, "clamp_hi")
        self.assertEqual(hi["color"], "#ff0080")
        self.assertEqual(hi["background"], "#ff0080")
        lo = text_run(runs, "clamp_lo")
        self.assertEqual(lo["color"], "#ffffff")
        self.assertEqual([line[3] for line in borders(runs)[0][4]], ["#ffffff"] * 4)

    def test_alpha_zero_and_alpha_one(self):
        # アルファ1は不透明色（#rrggbb）と一致。
        # 背景色のアルファ0は transparent と同じく下地が見え、文字色・枠色のアルファ0は下地と合成され見えない。
        html = (
            '<div style="background-color:yellow">'
            '<p style="background-color:red;background-color:rgba(0,0,255,0);'
            'color:rgba(0,0,255,0);border:1px solid rgb(0 128 0 / 0%)">zero</p>'
            '<p style="background-color:rgba(255,0,0,1);color:rgb(0 0 255 / 100%);'
            'border:1px solid rgba(0,128,0,1)">one</p>'
            '<p style="background-color:#ff0000;color:#0000ff;border:1px solid #008000">hex</p>'
            '</div>'
        )
        runs = layout(html.encode(), 320, 100)
        z = text_run(runs, "zero")
        self.assertEqual(z["background"], "#ffff00")
        self.assertEqual(z["color"], "#ffff00")
        b_list = borders(runs)
        self.assertEqual([line[3] for line in b_list[0][4]], ["#ffff00"] * 4)
        o, h = text_run(runs, "one"), text_run(runs, "hex")
        self.assertEqual((o["color"], o["background"]), (h["color"], h["background"]))
        self.assertEqual(b_list[1][4], b_list[2][4])

    def test_invalid_declarations_ignored_without_error(self):
        # 不正な色宣言はその宣言だけを無視し、前後の有効な規則を壊さず ViewerError にしない。
        invalids = [
            "rgb()",
            "rgb(255, 0)",
            "rgb(255, 0, 0, 0.5, 1)",
            "rgb(255, 0, 0,)",
            "rgb(255 0 0 0.5)",
            "rgb(255 0 0 /)",
            "rgb(255, 0, 0 / 0.5)",
            "rgb(255 0 0, 0.5)",
            "rgb(none 0 0)",
            "rgb(255 0 0 / none)",
            "rgb(255px, 0, 0)",
            "rgb (255, 0, 0)",
            "hsl(0, 100%, 50%)",
            "#ff000080",
        ]
        html = "".join(
            f'<p style="color:#112233;color:{bad};background-color:#445566;background-color:{bad};'
            f'border:1px solid #778899;border:1px solid {bad}">i{idx}</p>'
            for idx, bad in enumerate(invalids)
        ) + (
            '<p style="color:#112233;border:1px solid #778899;color:rgb(255, 0, 0">unclosed</p>'
            '<p style="color:rgb(255, 50%, 0);color:rgb(0, 0, 255)">after</p>'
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
        self.assertEqual(text_run(runs, "after")["color"], "#0000ff")

    def test_combined_with_opacity_and_inheritance(self):
        # opacity との併用（両方のアルファが効く）、および color の継承・currentcolor。
        html = (
            '<div style="background-color:yellow">'
            '<p style="background-color:rgba(255,0,0,0.5);color:rgb(0 0 255 / 50%);'
            'border:1px solid rgba(0,128,0,0.5);opacity:0.5">combo</p>'
            '<div style="color:rgba(0,0,255,0.5)">'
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
        # 表・列グループ・列・行グループ・行・セルの重なり順で下地の色と合成される。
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
                    '<td style="background-color:rgba(255,0,0,0.5)">A</td><td>B</td></tr></table>'
                )
                runs = layout(html.encode(), 320, 100)
                cell_fills = [c for l, t, r, b, c in fills(runs) if l == t == 0]
                self.assertEqual(cell_fills[-1], expected)
                self.assertFalse(text_run(runs, "A").get("background"))

    def test_table_cell_alpha_zero_and_opacity_combo(self):
        # 表のセルでアルファ0は transparent と同じく下地が見え、opacity 併用では列の上でも両方が効く。
        html_zero = (
            '<table style="background-color:yellow"><col style="background-color:blue">'
            '<tr><td style="background-color:rgba(255,0,0,0)">A</td></tr></table>'
        )
        runs_zero = layout(html_zero.encode(), 320, 100)
        self.assertEqual(fills(runs_zero)[-1][4], "#0000ff")
        self.assertFalse(text_run(runs_zero, "A").get("background"))

        html_combo = (
            '<table style="background-color:yellow"><col style="background-color:blue">'
            '<tr><td style="background-color:rgba(255,0,0,0.5);opacity:0.5">A</td></tr></table>'
        )
        runs_combo = layout(html_combo.encode(), 320, 100)
        self.assertEqual([c for l, t, r, b, c in fills(runs_combo) if l == t == 0][-1], "#4000bf")
        self.assertFalse(text_run(runs_combo, "A").get("background"))

    def test_border_color_shorthand_and_sides(self):
        html = (
            '<p style="border-style:solid;border-width:1px;'
            'border-color:rgba(255,0,0,0.5) rgb(0 0 255 / 50%)">A</p>'
        )
        runs = layout(html.encode(), 320, 100)
        self.assertEqual(
            [line[3] for line in borders(runs)[0][4]],
            ["#ff8080", "#8080ff", "#ff8080", "#8080ff"],
        )


if __name__ == "__main__":
    unittest.main()
