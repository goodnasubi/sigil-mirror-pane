"""段6hn　CSS Color 5 §7・CSS Color Adjust 1 §2.2–2.3 の配色選択。"""

import unittest

from kagami import css_color, layout


def render(html):
    return layout(html.encode(), 320, 200)


class LightDarkTests(unittest.TestCase):
    def test_reproduction(self):
        items = render('''<table><tr>
            <td style="background-color:light-dark(red, blue)">A</td>
            <td style="color-scheme:dark;background-color:light-dark(red, blue)">B</td>
            </tr></table>
            <div style="color-scheme:dark"><p style="background-color:light-dark(red, blue)">C</p></div>''')
        self.assertEqual({i["text"]: i.get("background") for i in items if i["text"] in ("A", "B", "C")},
                         {"A": "#ff0000", "B": "#0000ff", "C": "#0000ff"})

    def test_no_preference_and_cascade(self):
        for expected, values in (
            ("#ff0000", ("normal", "initial", "light", "only light", "light dark", "light dark only")),
            ("#0000ff", ("inherit", "unset", "dark", "dark light", "only dark", "dark only",
                         "DaRk LiGhT ONLY", "var(--mode)")),
        ):
            for value in values:
                with self.subTest(value=value):
                    html = ('<div style="color-scheme:dark;--mode:dark">'
                            f'<p style="color:light-dark(red,blue);color-scheme:{value}">X</p></div>')
                    self.assertEqual(render(html)[0]["color"], expected)

    def test_invalid_declaration_only(self):
        for invalid in ("only", "normal dark", "only dark only", "light only dark", "light, dark"):
            html = (f'<p style="color-scheme:dark;color-scheme:{invalid};color:light-dark(red,blue);'
                    'background-color:lime;background-color:light-dark(bad, red)">X</p>')
            item = render(html)[0]
            self.assertEqual((item["color"], item["background"]), ("#0000ff", "#00ff00"))
        for args in ("", "red", "red,", ",blue", "red blue", "red,blue,green", "red,bad",
                     "red,light-dark(blue,bad)", "red,none", "inherit,blue"):
            self.assertIsNone(css_color(f"light-dark({args})"), args)

    def test_nested_colors(self):
        # sRGB で赤 20% + 青 80% → (51, 0, 204)。青の b を r に移すと赤。
        for expr, expected in (
            ("light-dark(red,light-dark(lime,blue))", "#0000ff"),
            ("color-mix(in srgb,red 20%,light-dark(lime,blue))", "#3300cc"),
            ("light-dark(lime,color-mix(in srgb,red 20%,blue))", "#3300cc"),
            ("rgb(from light-dark(red,blue) b g r)", "#ff0000"),
            ("light-dark(red,rgb(from blue b g r))", "#ff0000"),
            ("light-dark(red,rgb(calc(10 + 5) 0 0 / 40%))", ("#0f0000", 0.4)),
        ):
            self.assertEqual(css_color(expr, scheme="dark"), expected, expr)

    def test_shared_depth(self):
        expr = "color-mix(in srgb,red,red)"
        for _ in range(7):
            expr = f"light-dark({expr},blue)"
        self.assertEqual(css_color(expr), "#ff0000")
        self.assertIsNone(css_color(f"light-dark(red,{expr})"))
        self.assertIsNone(css_color(f"rgb(from {expr} r g b)"))

    def test_paint_and_currentcolor(self):
        html = '''<div style="color-scheme:dark;color:#123456">
          <p style="color:light-dark(red,currentcolor);background-color:light-dark(red,transparent);
                    border:2px solid light-dark(red,currentcolor)">X</p>
          <table><col style="background-color:light-dark(red,blue)"><tr><td>A</td></tr></table>
          <p style="color:blue;background-color:light-dark(red,currentcolor)">Y</p></div>'''
        ref = html.replace("light-dark(red,currentcolor)", "#123456", 2).replace(
            "light-dark(red,currentcolor)", "blue").replace("light-dark(red,transparent)", "transparent").replace(
            "light-dark(red,blue)", "blue")
        self.assertEqual(render(html), render(ref))

    def test_container_context(self):
        css = '''<style>.c{container-type:inline-size;background-color:blue;--bg:light-dark(red,blue)}
          @container style(background-color:light-dark(red,blue)){span{color:lime}}
          @container style(background-color:var(--bg)){i{color:lime}}</style>'''
        items = render(css + '<div class="c"><span>A</span><i>B</i></div>'
                       '<div class="c" style="color-scheme:dark"><span>C</span><i>D</i></div>')
        self.assertEqual({i["text"]: i["color"] for i in items if i["text"]},
                         {"A": "#000000", "B": "#000000", "C": "#00ff00", "D": "#00ff00"})
