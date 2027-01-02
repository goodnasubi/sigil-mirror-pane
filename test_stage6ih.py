"""段6ih　color-mix(in --名前, …) の補間色空間指定をカスタム色空間へ接続する回帰。

期待値は合成 ICC プロファイルの原色列・TRC と CSS Color 5 §3・§5.2・§9.1、
CSS Color 4 §13 の定義から独立に手計算する。
- sRGB 符号化: 255 × (1.055 × L^(1/2.4) − 0.055)
  L = 0.5 → 187.503 → 0xbc
  L = 0.25 → 136.960 → 0x89
  L = 0.0625 → 71.093 → 0x47
  L = 0.5625 → 197.810 → 0xc6
  L = 1/3 → 156.082 → 0x9c
  L = 2/3 → 213.341 → 0xd5
"""

import struct
import unittest

from kagami import layout
from test_stage6if import RGB, profile, rule, held_profile, version5


GAMMA2 = struct.pack(">4s4xIH", b"curv", 1, 512)
TABLE3 = struct.pack(">4s4xI3H", b"curv", 3, 0, 16384, 65535)
FLAT_DARK = struct.pack(">4s4xI3H", b"curv", 3, 0, 0, 65535)
SWAP_RGB = (RGB[1], RGB[0], RGB[2])
NARROW_RGB = tuple(tuple(v * 0.5 for v in col) for col in RGB)

PROFILES = (
    rule(profile(), "--test")
    + rule(profile(curve=GAMMA2), "--g")
    + rule(profile(curve=TABLE3), "--table")
    + rule(profile(curve=FLAT_DARK), "--flatdark")
    + rule(profile(columns=SWAP_RGB, curve=GAMMA2), "--swap")
    + rule(profile(columns=NARROW_RGB), "--narrow")
    + rule(profile(), "--Mixed")
)
FALLBACK = "#000080"


def rows(declarations, extra="", profiles=PROFILES, after_profiles=""):
    css = "".join(f"#e{i}{{color:rgb(0 0 128);color:{d}}}" for i, d in enumerate(declarations))
    body = "".join(f"<p id=e{i}>x</p>" for i in range(len(declarations)))
    html = f"<style>{profiles}{extra}{css}</style>"
    if after_profiles:
        html += f"<style>{after_profiles}</style>"
    html += body
    return [r["color"] for r in layout(html.encode(), 320) if r["text"].strip()]


def blend_white(rgb, alpha):
    # 白背景 (#ffffff) への事前乗算なしアルファ合成（Kagami の既存丸めと同じ round）。
    out = [int(round(c * alpha + 255.0 * (1.0 - alpha))) for c in rgb]
    return f"#{out[0]:02x}{out[1]:02x}{out[2]:02x}"


class CustomInterpolationSpaceTests(unittest.TestCase):
    def check(self, cases, extra="", profiles=PROFILES, after_profiles=""):
        got_list = rows([v for v, _ in cases], extra=extra, profiles=profiles, after_profiles=after_profiles)
        for (value, want), got in zip(cases, got_list, strict=True):
            with self.subTest(value=value):
                self.assertEqual(got, want)

    def test_minimal_repro_and_later_definition(self):
        self.check([
            ("color-mix(in --test, red 50%, blue)", "#bc00bc"),
            ("color-mix(in --undefined, red 50%, blue)", FALLBACK),
        ])
        # 後置の <style> にある @color-profile でも解決できる。
        self.check(
            [("color-mix(in --late, red 50%, blue)", "#bc00bc")],
            profiles="",
            after_profiles=rule(profile(), "--late"),
        )

    def test_trc_and_primaries(self):
        para_profiles = ""
        para_cases = []
        for k, params in enumerate(((2,), (2, 1, 0), (2, 1, 0, 0), (2, 1, 0, 1, 0), (2, 1, 0, 1, 0, 0, 0))):
            curve = struct.pack(">4s4xH2x" + "i" * len(params), b"para", k, *(x * 65536 for x in params))
            para_profiles += rule(profile(curve=curve), f"--p{k}")
            # ICC 固定小数点行列では blue の線形 R が約 3.1e-5 となり √x ≈ 0.0056 → 50% 補間後の R は 0x8a。
            para_cases.append((f"color-mix(in --p{k}, red, blue)", "#8a0089"))
        self.check([
            # プロファイル原色そのもの同士なら線形誤差がなく厳密 (0.5, 0, 0.5) → 線形 (0.25, 0, 0.25) → #890089。
            ("color-mix(in --g, color(--g 1 0 0), color(--g 0 0 1))", "#890089"),
            # sRGB red / blue は ICC s15Fixed16Number 原色列との微小差で R=0x8a, B=0x89。
            ("color-mix(in --g, red, blue)", "#8a0089"),
            # 非対称割合 25%/75%: 同様の微小差を含め #4800c6。
            ("color-mix(in --g, red 25%, blue 75%)", "#4800c6"),
            # カスタム色引数との併用: color(--g .5 0 0) は --g 空間で (.5, 0, 0) に戻る。
            ("color-mix(in --g, color(--g .5 0 0), blue)", "#470089"),
            # curv 3点テーブル [0, 16384, 65535]: (.5, 0, .5) → 線形 (.25, 0, .25) → #890089
            ("color-mix(in --table, red, blue)", "#890089"),
            # 暗部平坦テーブル [0, 0, 65535]: red(1) と black(0) の中間 0.5 → f(0.5) = 0
            ("color-mix(in --flatdark, red, black)", "#000000"),
            # 原色 R/G 入れ替え + gamma=2: lime の線形 R ≈ 2.43e-4 → √x ≈ 0.0156 により R=0x8b, G=0x89。
            ("color-mix(in --swap, red, lime)", "#8b8900"),
        ] + para_cases, profiles=PROFILES + para_profiles)

    def test_alpha_missing_and_percentages(self):
        # red/0.5 と blue/1.0: a=0.75, 非乗算 --test=(1/3, 0, 2/3) → sRGB(156, 0, 213) を白へ 0.75 合成。
        want_premul = blend_white((156, 0, 213), 0.75)
        # 20% + 20% → alpha_mult = 0.4、色 #bc00bc (188, 0, 188) を白へ 0.4 合成。
        want_mult = blend_white((188, 0, 188), 0.4)
        # none アルファは相手 0.5 を引き継ぎ、#bc00bc を白へ 0.5 合成。
        want_none_a = blend_white((188, 0, 188), 0.5)
        self.check([
            ("color-mix(in --test, rgb(255 0 0 / .5), blue)", want_premul),
            ("color-mix(in --test, red 20%, blue 20%)", want_mult),
            ("color-mix(in --test, rgb(255 0 0 / none), rgb(0 0 255 / .5))", want_none_a),
            # 欠落成分 none は他方から引き継ぐ: R=0.5, G=1.0, B=0（ICC 原色差により R=187=0xbb）。
            ("color-mix(in --test, rgb(100% none 0%), rgb(0% 100% 0%))", "#bbff00"),
            # 両オペランドで欠落した成分は変換・直列化を通して保持され、外側 color-mix() が継承する。
            ("color-mix(in srgb, color-mix(in --test, rgb(none 0 0), rgb(none 0 255)), red)", "#ff005e"),
            ("color-mix(in --test, color-mix(in --test, rgb(none 0 0), rgb(none 0 255)), red)", "#ff0089"),
            ("color-mix(in srgb, color-mix(in --test, rgb(none none none), rgb(none none none)), red)", "#ff0000"),
            # 3色混合: 線形 (1/3, 1/3, 1/3) → #9c9c9c
            ("color-mix(in --test, red, lime, blue)", "#9c9c9c"),
            # 1色 + 50%: alpha_mult = 0.5 → #ff8080
            ("color-mix(in --test, red 50%)", "#ff8080"),
        ])

    def test_out_of_gamut(self):
        self.check([
            # --narrow は原色が sRGB の 0.5 倍。red → 逆行列で (2, 0, 0) → [0, 1] 切り詰めで (1, 0, 0)。
            # black (0, 0, 0) と 50% 補間 → (0.5, 0, 0) → 順変換で sRGB 線形 (0.25, 0, 0) → #890000。
            ("color-mix(in --narrow, red, black)", "#890000"),
            # display-p3 緑は sRGB 色域外（線形 R < 0, G > 1, B < 0）。[0, 1] 切り詰めで (0, 1, 0)。
            # blue (0, 0, 1) と 50% 補間 → (0, 0.5, 0.5) → #00bcbc。
            ("color-mix(in --test, color(display-p3 0 1 0), blue)", "#00bcbc"),
        ])

    def test_composite_case_nesting_and_depth(self):
        self.check([
            ("COLOR-MIX(IN --Mixed, red, blue)", "#bc00bc"),
            ("color-mix(in --mixed, red, blue)", FALLBACK),
            # currentColor は継承色（黒）: (0, 0, 0) と (0, 0, 1) の 50% → #0000bc
            ("color-mix(in --Mixed, currentColor, blue)", "#0000bc"),
            ("light-dark(color-mix(in --Mixed, red, blue), lime)", "#bc00bc"),
            ("rgb(from color-mix(in --test, red, blue) r g b)", "#bc00bc"),
            # 入れ子: 内側 (0.5, 0, 0.5) と lime (0, 1, 0) の 50% → (0.25, 0.5, 0.25) → #89bc89
            ("color-mix(in --test, color-mix(in --test, red, blue), lime)", "#89bc89"),
            # Lab 引数（D50 直接接続経路）: lab(0 0 0) は黒、red と 50% → #bc0000
            ("color-mix(in --test, lab(0 0 0), red)", "#bc0000"),
        ])
        self.check(
            [("light-dark(lime, color-mix(in --Mixed, red, blue))", "#bc00bc")],
            extra=":root{color-scheme:dark}",
        )
        # 深さ上限 MAX_COLOR_MIX_DEPTH = 8: 8重は有効、9重は無効。
        deep8 = "red"
        for _ in range(8):
            deep8 = f"color-mix(in --test, {deep8}, red)"
        deep9 = f"color-mix(in --test, {deep8}, red)"
        self.check([(deep8, "#ff0000"), (deep9, FALLBACK)])

    def test_other_properties_and_table_opacity(self):
        html = (
            f"<style>{PROFILES}div{{--c:red;"
            "background-color:color-mix(in --Mixed, var(--c), blue);"
            "border:1px solid color-mix(in --Mixed, red, blue)}</style><div>A</div>"
            '<p style="color:color-mix(in --Mixed, red, blue)">B</p>'
        )
        result = [r for r in layout(html.encode(), 320) if r["text"].strip()]
        self.assertIn("#bc00bc", repr(result[0]))
        self.assertEqual(result[-1]["color"], "#bc00bc")

        table_html = (
            f'<style>{PROFILES}</style><table style="background-color:yellow">'
            '<col style="background-color:blue"><tr><td style="background-color:'
            'color-mix(in --test, rgb(255 0 0 / .5), rgb(255 0 0 / .5));'
            'opacity:.5">A</td></tr></table>'
        )
        fills = [f for r in layout(table_html.encode(), 320) for f in r.get("fills", ())]
        self.assertEqual(fills[-1][4], "#4000bf")

    def test_invalid_profiles_and_non_invertible_trc(self):
        lut = rule(version5(profile(extra=((b"A2B0", b"mft2" + bytes(12)),))), "--lut")
        cmyk = bytearray(profile())
        cmyk[16:20] = b"CMYK"
        singular = rule(profile(columns=(RGB[0], RGB[0], RGB[2])), "--singular")
        nonmono = rule(profile(curve=struct.pack(">4s4xI3H", b"curv", 3, 0, 65535, 0)), "--nonmono")
        const_tbl = rule(profile(curve=struct.pack(">4s4xI2H", b"curv", 2, 32768, 32768)), "--const")
        # para 型 3 で接続点が逆転 (c=1, d=0.5 → y_lin=0.5; (a*d+b)^2 = 0.25 → y_lin > y_pow)
        para_rev = struct.pack(">4s4xH2x5i", b"para", 3, *(round(v * 65536) for v in (2.0, 1.0, 0.0, 1.0, 0.5)))
        bad_profiles = (
            rule(held_profile(), "--broken")
            + rule(bytes(cmyk), "--cmyk")
            + lut
            + rule(profile() + bytes(24576), "--big")
            + "@color-profile --external {src:url(https://example.invalid/p.icc)}"
            + singular
            + nonmono
            + const_tbl
            + rule(profile(curve=para_rev), "--pararev")
        )
        invalid_values = [
            f"color-mix(in --{n}, red, blue)"
            for n in ("broken", "cmyk", "lut", "big", "external", "undefined", "TEST",
                      "singular", "nonmono", "const", "pararev")
        ] + [
            "color-mix(in --test shorter hue, red, blue)",
            "light-dark(blue, color-mix(in --undefined, red, blue))",
            "color-mix(in --test, red, color(--broken 1 0 0))",
        ]
        self.assertEqual(rows(invalid_values, profiles=PROFILES + bad_profiles), [FALLBACK] * len(invalid_values))
        # 特異行列・非単調 TRC でも段6if の順方向 color() 登録は壊さない。
        self.check([("color(--singular 1 0 0)", "#ff0000")], profiles=PROFILES + bad_profiles)

        # para 型 3/4 で d==1 の端点逆転 (f(0.99)=0.99, f(1)=0.25 → 非単調なので拒否) と連続単調 (f(x)=x, f(1)=1 → 受理)。
        para_d1_bad3 = struct.pack(">4s4xH2x5i", b"para", 3, *(round(v * 65536) for v in (2.0, 0.5, 0.0, 1.0, 1.0)))
        para_d1_bad4 = struct.pack(">4s4xH2x7i", b"para", 4, *(round(v * 65536) for v in (2.0, 0.5, 0.0, 1.0, 1.0, 0.0, 0.0)))
        para_d1_ok3 = struct.pack(">4s4xH2x5i", b"para", 3, *(round(v * 65536) for v in (2.0, 1.0, 0.0, 1.0, 1.0)))
        d1_profiles = (
            rule(profile(curve=para_d1_bad3), "--parad1bad3")
            + rule(profile(curve=para_d1_bad4), "--parad1bad4")
            + rule(profile(curve=para_d1_ok3), "--parad1ok3")
        )
        self.check([
            ("color-mix(in --parad1bad3, red, blue)", FALLBACK),
            ("color-mix(in --parad1bad4, red, blue)", FALLBACK),
            ("color(--parad1bad3 0.5 0 0)", "#bc0000"),
            ("color(--parad1bad4 0.5 0 0)", "#bc0000"),
            ("color-mix(in --parad1ok3, red, blue)", "#bc00bc"),
        ], profiles=d1_profiles)


if __name__ == "__main__":
    unittest.main()
