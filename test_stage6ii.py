"""段6ii　相対色の結果を行列型 RGB ICC で指定する。"""

import struct
import unittest

from kagami import ICC_RULE_LIMIT, ICC_URL_LIMIT, MAX_COLOR_MIX_DEPTH, layout
from test_stage6if import RGB, profile, rule, held_profile, version5
from test_stage6ih import FALLBACK, rows


def registered(names="r,g,b", data=None, name="--test"):
    return rule(profile() if data is None else data, name)[:-1] + f"; components:{names}}}"


IDENTITY = "color(from red --test r g b)"


class CustomRelativeTests(unittest.TestCase):
    def test_linear(self):
        # D50 順応済み sRGB 原色、線形 TRC。L=.5 → 255(1.055 L^(1/2.4)−.055) ≈ 188。
        for channels, expected in [
            ("r g b", "#ff0000"), ("b r g", "#00ff00"),
            ("calc(r / 2) g 50%", "#bc00bc"), ("-1 150% none", "#00ff00"),
            ("r", "#ff0000"), ("0 0 1 0", "#0000ff"), ("r g b bad", FALLBACK),
            ("none none none", "#000000"), ("r g b / none", "#ffffff"),
            ("r g b / calc(r / 2)", "#ff8080"), ("bad g b", FALLBACK),
        ]:
            with self.subTest(channels=channels):
                self.assertEqual(rows([f"color(from red --test {channels})"], profiles=registered()), [expected])

    def test_inverse_and_forward(self):
        # 第2列が赤。線形赤 .25 → 逆γ2 で .5 → 半分にして第1列へ → 線形緑 .0625 → 71。
        data = profile((RGB[1], RGB[0], RGB[2]), struct.pack(">4s4xIH", b"curv", 1, 512))
        css = registered("First,Second,Third", data, "--Test")
        self.assertEqual(rows([
            "color(from color(srgb-linear .25 0 0) --Test calc(second / 2) 0 0)",
            "color(from red --Test FIRST second third)", IDENTITY,
        ], profiles=css), ["#004700", "#ff0000", FALLBACK])

    def test_constants_and_descriptor(self):
        css = registered("pi,green-x,青")
        self.assertEqual(rows(["color(from black --test pi green-x 青)",
                               "color(from black --test calc(pi) calc(green-x) calc(青))"],
                              profiles=css), ["#000000", "#ff0000"])
        for names in ("", "r g b", "r,g", "r,g,b,a", "r,R,b", "NONE,g,b", "1,g,b"):
            with self.subTest(names=names):
                self.assertEqual(rows(["color(from red --test 1 0 0)", "color(--test 1 0 0)"],
                                      profiles=registered(names)), [FALLBACK, "#ff0000"])

    def test_invalid_profile(self):
        for css in ("", rule(profile()), registered(data=held_profile()),
                    registered(data=profile((RGB[0], RGB[0], RGB[2]))),
                    registered(data=version5(profile(extra=[(b"A2B0", bytes(32))]))),
                    registered().replace("base64,", "base64," + "A" * ICC_URL_LIMIT),
                    rule(profile(), "--other") * ICC_RULE_LIMIT + registered()):
            with self.subTest(css=css[:60]):
                self.assertEqual(rows([IDENTITY, f"light-dark(lime,{IDENTITY})"], profiles=css),
                                 [FALLBACK, FALLBACK])

    def test_external_profile(self):
        # 段6ka：外部 URL は未ロード。参照色の使用値は黒だが、宣言は有効で
        # light-dark() の明色側では未選択の参照色に影響されず lime を使う。
        css = "@color-profile --test {src:url(https://example.invalid/a);components:r,g,b}"
        self.assertEqual(rows([IDENTITY, f"light-dark(lime,{IDENTITY})"], profiles=css),
                         ["#000000", "#00ff00"])

    def test_nested(self):
        nested = "red"
        for _ in range(MAX_COLOR_MIX_DEPTH):
            nested = f"color(from {nested} --test r g b)"
        self.assertEqual(rows([
            nested, f"color(from {nested} --test r g b)",
            f"rgb(from {IDENTITY} b r g)", f"light-dark({IDENTITY},blue)",
            f"color-mix(in srgb,{IDENTITY} 25%,blue)",
            "color(from light-dark(color(--test 1 0 0),blue) --test r g b)",
            "color(from color-mix(in srgb,red,red) --test r g b)",
            "color(from rgb(255 0 0 / .5) --test r g b)",
            "color(from var(--base) --test r g b)",
        ], extra="p{--base:lime}", profiles=registered()),
            ["#ff0000", FALLBACK, "#00ff00", "#ff0000", "#4000bf", "#ff0000",
             "#ff0000", "#ff8080", "#00ff00"])

    def test_table(self):
        html = (f'<style>{registered()}</style><table><col style="background-color:blue">'
                '<tr><td style="background-color:color(from red --test r g b / .5);opacity:.5">A</td></tr></table>')
        fills = [f for row in layout(html.encode(), 320) for f in row.get("fills", ())]
        self.assertEqual(fills[-1][4], "#4000bf")

    def test_border_current_color(self):
        html = (f'<style>{registered()}</style>'
                '<div style="color:red;border:1px solid color(from currentColor --test b r g)">A</div>')
        row = next(r for r in layout(html.encode(), 320) if r["text"] == "A")
        self.assertEqual([edge[3] for edge in row["borders"][0][4]], ["#00ff00"] * 4)

    def test_border_profile_case(self):
        for name, ref, expected in (("--Test", "--Test", "#00ff00"),
                                    ("--test", "--TEST", "#0000ff")):
            with self.subTest(name=name, ref=ref):
                html = (f'<style>{registered(name=name)}</style>'
                        '<div style="border:1px solid blue;'
                        f'border:1px solid color(from red {ref} b r g)">A</div>')
                row = next(r for r in layout(html.encode(), 320) if r["text"] == "A")
                self.assertEqual([edge[3] for edge in row["borders"][0][4]], [expected] * 4)
