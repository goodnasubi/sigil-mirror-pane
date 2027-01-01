"""段6fo　color(xyz-d65 …) の変換と合成。"""

import unittest

from kagami import css_color, layout


def cell(background, text, border, *, opacity=1, table=""):
    html = (
        f'<table style="border-collapse:separate;border-spacing:0">{table}<tr>'
        f'<td style="background-color:{background};color:{text};'
        f'border:1px solid {border};opacity:{opacity}">A</td><td>B</td></tr></table>'
    )
    return layout(html.encode(), 320, 100)


class ColorXyzD65Tests(unittest.TestCase):
    def test_conversion_and_alias(self):
        # CSS Color 4 の XYZ_to_lin_sRGB と gam_sRGB で検算した値。
        for channels, expected in [
            ("0 0 0", "#000000"),
            ("0.9504559 1 1.089058", "#ffffff"),
            ("0.95047 1 1.08883", "#ffffff"),
            ("1 1 1", "#fff9f4"),
            ("0.472 0.372 0.131", "#f38854"),
            ("47.2% 37.2% 13.1% / 50%", ("#f38854", 0.5)),
            ("0.472 37.2% 0.131 / 0.5", ("#f38854", 0.5)),
            ("-0.1 0.2 0.3 / -1", ("#00b98e", 0.0)),
            ("0.5 0.4 1.2 / 120%", "#ab98ff"),
        ]:
            with self.subTest(channels=channels):
                self.assertEqual(css_color(f"CoLoR(XyZ-D65 {channels})"), expected)
                self.assertEqual(css_color(f"color(xyz-d65 {channels})"),
                                 css_color(f"color(xyz {channels})"))

    def test_cell_colors(self):
        runs = cell("color(xyz-d65 0.4124 0.2126 0.0193 / 0.5)",
                    "color(xyz-d65 0.1805 0.0722 0.9505 / 0.5)",
                    "color(xyz-d65 0.3576 0.7152 0.1192 / 50%)")
        self.assertEqual(runs, cell("rgba(255,0,0,0.5)", "rgba(0,0,255,0.5)",
                                    "rgba(0,255,0,0.5)"))

    def test_alpha_and_column_background(self):
        def red(alpha):
            return f"color(xyz-d65 0.4124 0.2126 0.0193 / {alpha})"

        table = '<col style="background-color:blue">'
        self.assertEqual(cell(*([red(1)] * 3)), cell("red", "red", "red"))
        self.assertEqual(cell(*([red(0)] * 3), table=table),
                         cell("transparent", "rgba(255,0,0,0)", "rgba(255,0,0,0)", table=table))
        runs = cell(red(0.5), "black", "black", opacity=0.5, table=table)
        self.assertEqual([f[4] for r in runs for f in r.get("fills", ())][-1], "#4000bf")

    def test_undefined_custom_profile_uses_opaque_black(self):
        value = "color(--custom 1 0 0)"
        self.assertIsNone(css_color(value))
        self.assertEqual(cell("white", f"#112233;color:{value}", "blue"),
                         cell("white", "#000000", "blue"))

    def test_invalid_declarations(self):
        for body in [
            "xyz-d65 1 0", "xyz-d65 1 0 0 0", "xyz-d65, 1, 0, 0",
            "from red --custom x y z", "xyz-d65 none% 0 0",
            "xyz-unknown 1 0 0", "xyz-d65 1px 0 0", "xyz-d65 NaN 0 0",
            "xyz-d65 1 0 0 /", "xyz-d65 1 0 0 / none%", "xyz-d65 1 0 0 / inf",
            "xyz-d65 " + "9" * 400 + " 0 0",
        ]:
            with self.subTest(body=body):
                value = f"color({body})"
                self.assertIsNone(css_color(value))
                self.assertEqual(cell("white", f"#112233;color:{value}", "blue"),
                                 cell("white", "#112233", "blue"))
