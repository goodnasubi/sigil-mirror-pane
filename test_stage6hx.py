"""段6hx　8ビット直列化の .5 丸めを +∞ 方向へ統一する回帰。

期待値は CSS Color 4 §5.1・§16.2（+∞ 方向への丸め）と各色の定義式から手で求めた。
30% は 30×255/100 = 76.5、0.3 は 76.5 なので 77 (0x4d)。偶数丸めなら 76 (0x4c) になる。
"""

import unittest

from kagami import layout

HALF_UP = {
    # 偶数側の .5（偶数丸めと食い違う）。
    "rgb(126.5 0 0)": "#7f0000",
    "rgb(128.5 0 0)": "#810000",
    "rgba(126.5, 0, 0, 1)": "#7f0000",
    "rgb(30% 0 0)": "#4d0000",
    "rgb(calc(253 / 2) 0 0)": "#7f0000",
    "rgb(calc(30%) 0 0)": "#4d0000",
    "rgb(from black 126.5 g b)": "#7f0000",
    "light-dark(rgb(126.5 0 0), black)": "#7f0000",
    "color-mix(in srgb, rgb(253 0 0), black)": "#7f0000",
    "hsl(0 0% 30%)": "#4d4d4d",
    "hsl(0 100% 15%)": "#4d0000",
    "hsl(from black 0 0% 30%)": "#4d4d4d",
    "color-mix(in hsl, hsl(0 0% 20%), hsl(0 0% 40%))": "#4d4d4d",
    "hwb(0 30% 70%)": "#4d4d4d",
    "hwb(from black 0 30% 70%)": "#4d4d4d",
    "color-mix(in hwb, hwb(0 20% 80%), hwb(0 40% 60%))": "#4d4d4d",
    "color(srgb 0.3 0 0)": "#4d0000",
    # 25.5 が誤差で 25.4999… になる値も、9 桁に揃えてから丸める。
    "hsl(120 80% 50%)": "#1ae61a",
    "color(srgb calc(0.3) 0 0)": "#4d0000",
    "color(from black srgb 0.3 g b)": "#4d0000",
    # 色空間変換を経由する。display-p3 の無彩色は sRGB の同じ値になる。
    "color(display-p3 0.3 0.3 0.3)": "#4d4d4d",
}
UNCHANGED = {
    # 奇数側の .5 はどちらの丸めでも同じ。
    "rgb(127.5 0 0)": "#800000",
    "rgb(10% 0 0)": "#1a0000",
    "hsl(0 0% 50%)": "#808080",
    # .5 でない値。
    "rgb(126.49 0 0)": "#7e0000",
    "rgb(126.51 0 0)": "#7f0000",
    "lab(50% 0 0)": "#777777",
    # 範囲外・非有限値は丸める前に端へ寄せる（NaN は 0）。
    "rgb(-0.5 255.5 300)": "#00ffff",
    "rgb(calc(1 / 0) calc(-1 / 0) calc(0 / 0))": "#ff0000",
}


def first_row(css):
    return layout(f"<style>{css}</style><p>A</p>".encode(), 480)[0]


class RoundingHalfUpTests(unittest.TestCase):
    def assert_colors(self, table):
        for value, want in table.items():
            with self.subTest(value=value):
                self.assertEqual(first_row(f"p{{color:{value}}}")["color"], want)

    def test_half_rounds_up(self):
        self.assert_colors(HALF_UP)

    def test_other_values_unchanged(self):
        self.assert_colors(UNCHANGED)

    def test_minimal_repro(self):
        row = first_row("p{background-color:rgb(126.5 0 0)}")
        self.assertEqual(row["background"], "#7f0000")

    def test_alpha_and_opacity_compositing(self):
        # 白の上の半透明: R = 255 + 0.5×(2−255) = 128.5 → 129、G・B = 127.5 → 128。
        for css in ("p{color:rgb(2 0 0 / 0.5)}", "p{color:rgb(2 0 0);opacity:0.5}"):
            with self.subTest(css=css):
                self.assertEqual(first_row(css)["color"], "#818080")

    def test_alpha_is_not_quantized(self):
        # 255×(1−0.3) = 178.5 → 179。アルファを 8 ビット化 (77/255) すると 178 になる。
        self.assertEqual(first_row("p{color:rgb(0 0 0 / 0.3)}")["color"], "#b3b3b3")


if __name__ == "__main__":
    unittest.main()
