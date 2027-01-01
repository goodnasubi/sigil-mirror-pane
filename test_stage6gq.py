"""段6gq　color-mix() に currentcolor との混合を追加する回帰試験。

currentcolor は CSS Color 4 §6.1 / Color 5 に従い、color 自身では継承値、
それ以外のプロパティ（background-color・border-*-color 等）ではその要素の
color 計算値（未合成の RGB とアルファ）へ解決して既存の補間・合成経路へ渡す。
"""

import unittest

from kagami import MAX_COLOR_MIX_DEPTH, CurrentColorMix, css_color, layout


def mix(space, first, second):
    return f"color-mix(in {space}, {first}, {second})"


class ColorMixCurrentColorTests(unittest.TestCase):
    def test_direct_css_color_and_deferred_parse(self):
        # 引数 current_color なしでは構文・引数が有効なら遅延表現を返し、不正なら None。
        deferred = css_color("color-mix(in srgb, currentcolor, white)")
        self.assertIsInstance(deferred, CurrentColorMix)
        self.assertTrue(bool(deferred))
        self.assertIsNone(css_color("currentcolor"))

        cases = [
            ("color-mix(in srgb, currentcolor, white)", "#0000ff", "#8080ff"),
            ("color-mix(in srgb, white, CURRENTCOLOR)", "#0000ff", "#8080ff"),
            ("color-mix(in srgb, currentColor, currentcolor)", "#123456", "#123456"),
            ("color-mix(in oklch, currentcolor 25%, red)", "#0000ff", "#e8007b"),
            ("color-mix(currentcolor, white)", "#0000ff", "#74a3ff"),
            ("color-mix(in lab, currentcolor, yellow)", "#000000", "#78771b"),
            ("color-mix(in lch, currentcolor, lime)", "#0000ff", "#00b4ff"),
            ("color-mix(in hsl longer hue, currentcolor, red)", "#0000ff", "#00ff00"),
            ("color-mix(in hwb, currentcolor, red)", "#0000ff", "#ff00ff"),
            ("color-mix(in display-p3, currentcolor, red)", "#0000ff", "#800a91"),
            ("color-mix(in srgb, currentcolor 30%, blue)", "#ff0000", "#4d00b3"),
            ("color-mix(in srgb, 30% currentcolor, blue)", "#ff0000", "#4d00b3"),
            ("color-mix(in srgb, currentcolor 20%, white 20%)", "#0000ff", ("#8080ff", 0.4)),
            ("color-mix(in srgb, currentcolor 80%, white 80%)", "#0000ff", "#8080ff"),
            ("color-mix(in srgb, currentcolor 0%, white 0%)", "#0000ff", ("#8080ff", 0.0)),
            ("color-mix(in srgb, currentcolor, white)", ("#0000ff", 0.5), ("#aaaaff", 0.75)),
            ("color-mix(in oklch, currentcolor, white)", ("#0000ff", 0.5), ("#a1c3ff", 0.75)),
            ("color-mix(in srgb, color-mix(in srgb, currentcolor, red), white)", "#0000ff", "#bf80bf"),
            ("color-mix(in srgb, color-mix(in oklch, red, white), currentcolor)", "#0000ff", "#8551c8"),
        ]
        for expr, current, expected in cases:
            with self.subTest(expr=expr, current=current):
                self.assertEqual(css_color(expr, current), expected)

    def test_all_interpolation_spaces_and_both_sides(self):
        # 直交12空間・極座標4空間・省略形すべてで、両側 currentcolor は元の色と一致する。
        spaces = (
            "srgb", "srgb-linear", "oklab", "lab", "lch", "oklch", "hsl", "hwb",
            "xyz", "xyz-d50", "xyz-d65", "display-p3", "display-p3-linear",
            "a98-rgb", "prophoto-rgb", "rec2020",
        )
        for space in spaces:
            with self.subTest(space=space):
                self.assertEqual(css_color(mix(space, "currentcolor", "currentcolor"), "#3a7f21"), "#3a7f21")
                self.assertEqual(css_color(mix(space, "currentcolor", "blue"), "#0000ff"), "#0000ff")
        self.assertEqual(css_color("color-mix(currentcolor, currentcolor)", "#3a7f21"), "#3a7f21")

    def test_minimal_repro_and_inheritance(self):
        html = (
            '<table style="border-collapse:separate;border-spacing:0;color:rgb(0 0 255)"><tr>'
            '<td style="background-color:color-mix(in srgb, currentcolor, white);'
            'border:1px solid color-mix(in oklch, currentcolor 25%, red)">A</td>'
            '<td style="color:color-mix(in srgb, currentcolor, white)">B</td>'
            '</tr></table>'
        )
        ref = (
            '<table style="border-collapse:separate;border-spacing:0;color:rgb(0 0 255)"><tr>'
            '<td style="background-color:#8080ff;border:1px solid #e8007b">A</td>'
            '<td style="color:#8080ff">B</td>'
            '</tr></table>'
        )
        self.assertEqual(layout(html.encode(), 320, 100), layout(ref.encode(), 320, 100))

    def test_color_self_inheritance_ancestors_and_initial(self):
        # (a) color 自身に書いた場合は親の継承値で解決され、要素自身の background-color は更新後の color を使う。
        html = (
            '<div style="color:#0000ff">'
            '<p style="color:color-mix(in srgb, currentcolor, red);'
            'background-color:color-mix(in srgb, currentcolor, white)">A</p>'
            '</div>'
        )
        ref = (
            '<div style="color:#0000ff">'
            '<p style="color:#800080;background-color:#c080c0">A</p>'
            '</div>'
        )
        self.assertEqual(layout(html.encode(), 320, 100), layout(ref.encode(), 320, 100))

        # 祖先で文字色が変わる場合は直近の要素・親の color を使う。
        nested_html = (
            '<div style="color:red"><div style="color:lime">'
            '<span style="color:color-mix(in srgb, currentcolor, blue)">X</span>'
            '</div></div>'
        )
        nested_ref = (
            '<div style="color:red"><div style="color:lime">'
            '<span style="color:#008080">X</span>'
            '</div></div>'
        )
        self.assertEqual(layout(nested_html.encode(), 320, 100), layout(nested_ref.encode(), 320, 100))

        # 要素・祖先に color 指定が無い場合は初期値 #000000 を使う。
        init_html = '<p style="background-color:color-mix(in srgb, currentcolor, white)">I</p>'
        init_ref = '<p style="background-color:#808080">I</p>'
        self.assertEqual(layout(init_html.encode(), 320, 100), layout(init_ref.encode(), 320, 100))

    def test_alpha_premultiplication_opacity_and_table_column(self):
        # アルファを持つ継承文字色は未合成の計算値（アルファ含む）として補間され、opacity や col 背景と正しく合成される。
        html = (
            '<div style="color:rgba(0,0,255,0.5)">'
            '<p style="background-color:color-mix(in srgb, currentcolor, white);'
            'border:1px solid color-mix(in oklch, currentcolor, white);'
            'opacity:0.5">A</p>'
            '</div>'
        )
        ref = (
            '<div style="color:rgba(0,0,255,0.5)">'
            '<p style="background-color:rgba(170,170,255,0.75);'
            'border:1px solid rgba(161,195,255,0.75);'
            'opacity:0.5">A</p>'
            '</div>'
        )
        self.assertEqual(layout(html.encode(), 320, 100), layout(ref.encode(), 320, 100))

        # 結果アルファが 0 の background-color は背景なし（transparent 相当）として扱う。
        zero_bg = '<div style="color:blue"><p style="background-color:color-mix(in srgb, currentcolor 0%, white 0%)">Z</p></div>'
        zero_ref = '<div style="color:blue"><p>Z</p></div>'
        self.assertEqual(layout(zero_bg.encode(), 320, 100), layout(zero_ref.encode(), 320, 100))

        # 表列 <col> 背景・opacity 併用との合成（td 自身の color 変更後の値が td の background-color の currentcolor になる）。
        col_html = (
            '<table style="background-color:yellow;color:rgba(0,0,255,0.5)">'
            '<col style="background-color:blue">'
            '<tr><td style="background-color:color-mix(in srgb, currentcolor, white);'
            'color:color-mix(in oklch, currentcolor, white);opacity:.5">A</td></tr></table>'
        )
        col_ref = (
            '<table style="background-color:yellow;color:rgba(0,0,255,0.5)">'
            '<col style="background-color:blue">'
            '<tr><td style="background-color:color-mix(in srgb, rgba(161,195,255,0.75), white);'
            'color:rgba(161,195,255,0.75);opacity:.5">A</td></tr></table>'
        )
        self.assertEqual(layout(col_html.encode(), 320, 100), layout(col_ref.encode(), 320, 100))

    def test_depth_limit_and_invalid_declarations_ignored(self):
        # 深さ上限 MAX_COLOR_MIX_DEPTH = 8 を超えると無効。
        self.assertEqual(MAX_COLOR_MIX_DEPTH, 8)
        ok_nested = "color-mix(in srgb, " * MAX_COLOR_MIX_DEPTH + "currentcolor" + ", blue)" * MAX_COLOR_MIX_DEPTH
        too_deep = "color-mix(in srgb, " * (MAX_COLOR_MIX_DEPTH + 1) + "currentcolor" + ", blue)" * (MAX_COLOR_MIX_DEPTH + 1)
        self.assertIsInstance(css_color(ok_nested), CurrentColorMix)
        self.assertEqual(css_color(ok_nested, "#ff0000"), "#0100fe")
        self.assertIsNone(css_color(too_deep))
        self.assertIsNone(css_color(too_deep, "#ff0000"))

        invalid = (
            "color-mix()",
            "color-mix(in srgb, currentcolor, )",
            "color-mix(in srgb, currentcolor, color(--foo 1 0 0))",
            "color-mix(in unknown, currentcolor, blue)",
            "color-mix(in srgb longer hue, currentcolor, blue)",
            "color-mix(in hsl sideways hue, currentcolor, blue)",
            "color-mix(in srgb, currentcolor 10% 20%, blue)",
            "color-mix(in srgb, currentcolor 101%, blue)",
            "color-mix(in srgb, currentcolor -1%, blue)",
            "color-mix(in srgb, currentcolor 1px, blue)",
            "color-mix(in srgb, currentcolor, unsupported-color(red, blue))",
            "color-mix(in srgb, currentcolor, color(from red --custom r g b))",
            "color-mix(in srgb, currentcolor, color(display-p3-unknown 1 0 0))",
            "color-mix(in srgb, currentcolor, color(srgb 1e999 0 0))",
            "color-mix(in srgb, currentcolor, rgb(NaN 0 0))",
            "color-mix(in srgb, currentcolor, rgb(inf 0 0))",
            "color-mix(in srgb, currentcolor, blue",
            "color-mix(in srgb, currentcolor, blue))",
        )
        for bad in invalid:
            with self.subTest(bad=bad):
                self.assertIsNone(css_color(bad))
                self.assertIsNone(css_color(bad, "#0000ff"))

        # 不正な宣言だけを無視し、後続の有効な宣言は効く。
        html = (
            '<div style="color:#0000ff">'
            '<p style="color:#112233;color:color-mix(in srgb, currentcolor, color(--foo 1 0 junk));'
            'background-color:red;background-color:color-mix(in srgb, currentcolor, white)">A</p>'
            '</div>'
        )
        ref = (
            '<div style="color:#0000ff">'
            '<p style="color:#112233;background-color:#889199">A</p>'
            '</div>'
        )
        self.assertEqual(layout(html.encode(), 320, 100), layout(ref.encode(), 320, 100))

    def test_supports_and_existing_syntaxes(self):
        html = (
            '<style>'
            '@supports (color: color-mix(in srgb, currentcolor, white)) { .ok { color: green; } }'
            '@supports (color: color-mix(in srgb, currentcolor, color(--foo 1 0 0))) { .ng { color: red; } }'
            '</style>'
            '<p class="ok">A</p><p class="ng">B</p>'
        )
        ref = '<p style="color:green">A</p><p>B</p>'
        self.assertEqual(layout(html.encode(), 320, 100), layout(ref.encode(), 320, 100))

        # 既存構文・単独の currentcolor・transparent の現行維持。
        self.assertIsNone(css_color("currentcolor"))
        self.assertIsNone(css_color("transparent"))
        self.assertEqual(css_color("color-mix(in srgb, red, blue)"), "#800080")
        self.assertEqual(css_color("color-mix(red, red)"), "#ff0000")
        self.assertEqual(css_color("color-mix(in hsl longer hue, red, blue)"), "#00ff00")
        self.assertEqual(css_color("color-mix(in srgb, color-mix(in srgb, red, blue), white)"), "#bf80bf")
        self.assertEqual(css_color("oklch(0.627955 0.257683 29.2339)"), "#ff0000")
        self.assertEqual(css_color("rgb(none 255 0)"), "#00ff00")
        self.assertEqual(
            layout(b'<div style="color:#123456;background-color:transparent;border:1px solid currentcolor">A</div>', 320, 100),
            layout(b'<div style="color:#123456;border:1px solid #123456">A</div>', 320, 100),
        )

    def test_style_queries_with_currentcolor(self):
        # background-color の style() クエリ（直接・var() 展開後）がコンテナの実際の color に依存すること。
        html = (
            '<style>'
            '.c{container-type:inline-size;color:blue;background-color:#8080ff;--bg:color-mix(in srgb,currentcolor,white);--c:color-mix(in srgb,currentcolor,blue)}'
            '@container style(background-color:color-mix(in srgb,currentcolor,white)){.bg-direct{color:green}}'
            '@container style(background-color:var(--bg)){.bg-var{color:green}}'
            '@container style(color:color-mix(in srgb,currentcolor,blue)){.col-direct{color:green}}'
            '@container style(color:color-mix(in srgb,currentcolor,white)){.col-ng{color:red}}'
            '@container style(color:var(--c)){.col-var{color:green}}'
            '</style>'
            '<div class="c">'
            '<p class="bg-direct">A</p>'
            '<p class="bg-var">B</p>'
            '<p class="col-direct">C</p>'
            '<p class="col-ng">D</p>'
            '<p class="col-var">E</p>'
            '</div>'
        )
        ref = (
            '<div style="color:blue;background-color:#8080ff">'
            '<p style="color:green">A</p>'
            '<p style="color:green">B</p>'
            '<p style="color:green">C</p>'
            '<p>D</p>'
            '<p style="color:green">E</p>'
            '</div>'
        )
        self.assertEqual(layout(html.encode(), 320, 100), layout(ref.encode(), 320, 100))


if __name__ == "__main__":
    unittest.main()
