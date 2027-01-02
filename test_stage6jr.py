"""段6jr　無効色（invalid color）の使用値を不透明な黒にする。"""

import struct
import unittest

from kagami import _icc_profile, _icc_tags, layout
from test_stage6if import profile as matrix, rule
from test_stage6ik import FALLBACK, rows
from test_stage6ix import v5
from test_stage6jc import WHITE, matf, profile
from test_stage6jq import GRAY, STANDARD, with_class


BLACK = "#000000"


def profile_css(data, name="--abs"):
    return rule(data, name).replace("rendering-intent: perceptual", "")


class InvalidColorBlackTests(unittest.TestCase):
    def test_minimal_repro_and_forbidden_classes(self):
        base = profile(GRAY, extra=[(b"dpcc", STANDARD)])
        for signature in (b"abst", b"link", b"nmcl"):
            for version in (4, 5):
                for pcs in (b"XYZ ", b"Lab "):
                    data = with_class(v5(profile(GRAY, pcs, pcs), version), signature)
                    with self.subTest(signature=signature, version=version, pcs=pcs):
                        self.assertEqual(rows(["color(--abs 0.5 0.5 0.5)"], profile_css(data)), [BLACK])
                        with self.assertRaises(ValueError):
                            _icc_tags(data)
                        with self.assertRaises(ValueError):
                            _icc_profile(data)
        # 最小再現（段6jq の dpcc 付き abstract）と許可4クラスの既存挙動。
        self.assertEqual(rows(["color(--abs 0.5 0.5 0.5)"], profile_css(with_class(base, b"abst"))), [BLACK])
        for signature in (b"scnr", b"mntr", b"prtr", b"spac"):
            self.assertEqual(rows(["color(--abs 0.5 0.5 0.5)"], profile_css(with_class(base, signature))), ["#bcbcbc"])

    def test_components_alpha_and_syntax_errors(self):
        css = profile_css(with_class(profile(GRAY), b"abst"))
        # <custom-params> 構文を満たす形は成分不足・過剰・none・calc・アルファ指定を含め不透明な黒。
        valid_syntax_invalid_color = [
            "color(--abs 0.5)",
            "color(--abs 0.5 0.5 0.5)",
            "color(--abs 0.5 0.5 0.5 0.5)",
            "color(--abs none 50% calc(0.2 + 0.3))",
            "color(--abs 0.5 0.5 0.5 / 0.5)",
            "color(--abs 0.5 0.5 0.5 / 0)",
            "color(--abs 0.5 0.5 0.5 / none)",
        ]
        self.assertEqual(rows(valid_syntax_invalid_color, css), [BLACK] * len(valid_syntax_invalid_color))

        # 構文エラーは宣言自体が無効であり、先行宣言 FALLBACK が残る。
        syntax_errors = [
            "color(--abs)",
            "color(--abs / 0.5)",
            "color(--abs 0.5 0.5 0.5 junk)",
            "color(--abs 0.5, 0.5, 0.5)",
            "color(--abs 0.5 0.5 0.5 / x)",
            "color(--abs color(--abs 0.5 0.5 0.5) 0 0)",
            "color(unknown 0.5 0.5 0.5)",
        ]
        self.assertEqual(rows(syntax_errors, css), [FALLBACK] * len(syntax_errors))

    def test_inheritance_currentcolor_background_border_and_var(self):
        css = profile_css(with_class(profile(GRAY), b"abst"))
        html = (
            f"<style>{css}"
            "#parent{color:rgb(0 0 128);color:color(--abs 0.5 0.5 0.5)}"
            "#child{border:1px solid currentcolor}"
            "#bg{background-color:rgb(0 0 128);background-color:color(--abs 0.5 0.5 0.5 / 0)}"
            "#bd{border-color:rgb(0 0 128);border:1px solid color(--abs 0.5 0.5 0.5)}"
            "#v{--c:color(--abs 0.5 0.5 0.5);color:rgb(0 0 128);color:var(--c)}"
            "#mixcc{color:color(--abs 0.5 0.5 0.5);background-color:color-mix(in srgb, currentcolor, white)}"
            "</style>"
            "<div id=parent><p id=child>A</p></div>"
            "<p id=bg>B</p><p id=bd>C</p><p id=v>D</p><p id=mixcc>E</p>"
        )
        rendered = [r for r in layout(html.encode(), 320) if r["text"].strip()]
        # 親からの継承と var() 経由の文字色が #000000。
        self.assertEqual(rendered[0]["color"], BLACK)
        self.assertEqual(rendered[3]["color"], BLACK)
        # currentcolor の枠、/ 0 付き背景、border 省略形が #000000。
        self.assertIn(BLACK, repr(rendered[0].get("borders", ())))
        self.assertEqual(rendered[1].get("background"), BLACK)
        self.assertIn(BLACK, repr(rendered[2].get("borders", ())))
        # currentcolor（#000000）と白の 50% 混合は #808080。
        self.assertEqual(rendered[4].get("background"), "#808080")

    def test_composite_colors_and_unsupported_target_spaces(self):
        css = profile_css(with_class(profile(GRAY), b"abst"))
        valid = profile_css(matrix(), "--ok")
        self.assertEqual(rows([
            "color-mix(in srgb, color(--abs 0.5 0.5 0.5), white)",
            "color-mix(in srgb, color(--abs 0.5 0.5 0.5 / 0.2), white)",
            "rgb(from color(--abs 0.5 0.5 0.5 / 0.2) r g b)",
            "light-dark(color(--abs 0.5 0.5 0.5), white)",
            "light-dark(white, color(--abs 0.5 0.5 0.5))",
            # 既存の有効なカスタム色・color-mix・相対色・light-dark は変わらない。
            "color(--ok 1 0 0)",
            "color-mix(in srgb, color(--ok 1 0 0), blue)",
            "rgb(from color(--ok 1 0 0) r g b)",
            "light-dark(color(--ok 1 0 0), blue)",
        ], css + valid), [
            "#808080", "#808080", BLACK, BLACK, "#ffffff",
            "#ff0000", "#800080", "#ff0000", "#ff0000",
        ])
        # dark 配色では light-dark() の第2引数が選ばれる。
        self.assertEqual(rows([
            "light-dark(color(--abs 0.5 0.5 0.5), white)",
            "light-dark(white, color(--abs 0.5 0.5 0.5))",
        ], css + ":root{color-scheme:dark}"), ["#ffffff", BLACK])

        # 禁止クラスを補間色空間や相対色の出力空間にする形は未対応（宣言無効のまま）。
        self.assertEqual(rows([
            "color-mix(in --abs, red, blue)",
            "color(from red --abs r g b)",
        ], css), [FALLBACK, FALLBACK])

    def test_cascade_override_layer_and_case_sensitivity(self):
        good = profile_css(profile(GRAY), "--p")
        bad = profile_css(with_class(profile(GRAY), b"abst"), "--p")
        self.assertEqual(rows(["color(--p 0.5 0.5 0.5)"], good + bad), [BLACK])
        self.assertEqual(rows(["color(--p 0.5 0.5 0.5)"], bad + good), ["#bcbcbc"])
        self.assertEqual(rows(["color(--p 0.5 0.5 0.5)"], good + "@layer low{" + bad + "}"), ["#bcbcbc"])
        # 名前は大文字小文字を区別するため、段6js では未定義名として黒。
        self.assertEqual(rows(["color(--p 0.5 0.5 0.5)"], profile_css(with_class(profile(GRAY), b"abst"), "--P")),
                         [BLACK])

    def test_unknown_external_and_limits_keep_fallback(self):
        abst = with_class(profile(GRAY), b"abst")
        too_many_tags = with_class(
            profile(GRAY, extra=[(struct.pack(">I", i), bytes(8)) for i in range(128)]),
            b"abst",
        )
        too_large = with_class(profile(GRAY, extra=[(b"text", bytes(24576))]), b"abst")
        for data in (too_many_tags, too_large):
            with self.subTest(size=len(data), cls=data[12:16]):
                self.assertEqual(rows(["color(--abs 0.5 0.5 0.5)"], profile_css(data)), [FALLBACK])
        # 段6jz: 未知のクラス署名は無効色。
        self.assertEqual(rows(["color(--abs 0.5 0.5 0.5)"], profile_css(with_class(profile(GRAY), b"xxxx"))),
                         [BLACK])
        # 外部URL・@color-profile 16件上限超は既存挙動（先行宣言維持）を固定。
        self.assertEqual(rows(["color(--undefined 0.5 0.5 0.5)"], ""), [BLACK])
        self.assertEqual(
            rows(["color(--ext 0.5 0.5 0.5)"], "@color-profile --ext{src:url(https://example.invalid/p.icc)}"),
            [FALLBACK],
        )
        over_limit = profile_css(profile(GRAY), "--other") * 16 + profile_css(abst, "--abs")
        self.assertEqual(rows(["color(--abs 0.5 0.5 0.5)"], over_limit), [FALLBACK])


if __name__ == "__main__":
    unittest.main()
