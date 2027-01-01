"""段6fk　ProPhoto RGB の変換と既存のアルファ合成。"""

import unittest

from kagami import css_color, layout


class ProPhotoTests(unittest.TestCase):
    def test_conversion(self):
        # CSS Color 4 の XYZ D50 → XYZ D65 経由で検算。入力段で切り詰めない。
        for channels, expected in [
            ("0 0 0", "#000000"),
            ("1 1 1", "#ffffff"),
            (".5 .5 .5", "#929292"),
            (".5 .25 .25", "#bb3550"),
            ("50% 25% .25 / 100%", "#bb3550"),
            ("100% 0 0", "#ff0000"),
            (".02 0 0", "#080000"),
            (".1 -.02 .1", "#2f0025"),
            ("-.25 .5 .5", "#00a493"),
            ("1.2 .6 .5", "#ff738c"),
            ("1e300 0 0", "#ff0000"),
        ]:
            with self.subTest(channels=channels):
                self.assertEqual(css_color(f"COLOR(ProPhoto-RGB {channels})"), expected)
        self.assertEqual(css_color("color(srgb .5 .5 .5)"), "#808080")

    def test_cell(self):
        html = (
            '<table style="border-collapse:separate;border-spacing:0"><tr>'
            '<td style="background-color:color(prophoto-rgb 1 0 0 / 0.5);'
            'color:color(prophoto-rgb 0 0 1 / 0.5);'
            'border:1px solid color(prophoto-rgb 0 0.5 0 / 50%)">A</td>'
            '<td>B</td></tr></table>'
        )
        runs = layout(html.encode(), 320, 100)
        self.assertEqual([f for r in runs for f in r.get("fills", ())], [[0, 0, 32, 22, "#ff8080"]])
        cell = next(r for r in runs if r["text"] == "A")
        self.assertEqual(cell["color"], "#8080ff")
        self.assertEqual([side[3] for side in cell["borders"][0][4]], ["#80d080"] * 4)

    def test_alpha(self):
        def render(color, background):
            html = f'<p style="color:{color};background-color:{background};border:1px solid {color}">A</p>'
            return layout(html.encode(), 320, 100)

        for alpha, ref in [("0", 0), ("-10%", 0), ("50%", .5), ("1", 1), ("2", 1)]:
            with self.subTest(alpha=alpha):
                color = f"color(prophoto-rgb .5 .25 .25/{alpha})"
                rgba = f"rgba(187,53,80,{ref})" if ref != 1 else "#bb3550"
                self.assertEqual(render(color, color), render(rgba, rgba if ref else "transparent"))

    def test_opacity_over_column(self):
        html = (
            '<table style="background-color:yellow"><col style="background-color:blue">'
            '<tr><td style="background-color:color(prophoto-rgb 1 0 0 / 50%);opacity:.5">A</td></tr></table>'
        )
        runs = layout(html.encode(), 320, 100)
        self.assertEqual([f[4] for r in runs for f in r.get("fills", ())][-1], "#4000bf")

    def test_undefined_custom_profile_uses_opaque_black(self):
        html = b'<p style="color:#112233;color:color(--custom 1 0 0);background-color:red">A</p>'
        self.assertEqual(layout(html, 320, 100),
                         layout(b'<p style="color:#000000;background-color:red">A</p>', 320, 100))

    def test_invalid_declarations(self):
        for body in [
            "prophoto-rgb 1 0", "prophoto-rgb 1 0 0 0", "prophoto-rgb, 1, 0, 0",
            "from red --custom r g b", "prophoto-rgb none% 0 0", "prophoto-rgb 1 0 0 / none%",
            "rec2020-linear 1 0 0", "prophoto-rgb 1px 0 0",
            "prophoto-rgb 1e999 0 0", "prophoto-rgb 1 0 0 / 1e999",
        ]:
            with self.subTest(body=body):
                html = f'<p style="color:#112233;color:color({body});background-color:red">A</p>'
                self.assertEqual(layout(html.encode(), 320, 100),
                                 layout(b'<p style="color:#112233;background-color:red">A</p>', 320, 100))
