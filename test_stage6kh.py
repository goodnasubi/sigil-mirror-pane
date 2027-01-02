"""段6kh　版4以下で、指定 intent の A2B 表が無いときの代替。

指定 intent の表 → A2B0 → 行列型・GRAY の色材タグの順に使う（ICC.1 の優先順）。
どれも無ければ無効色。D2B を持つものと版5以上は判定保留のまま。
"""

import unittest

from kagami import _InvalidICC, _icc_profile, layout
from test_stage6ij import lut
from test_stage6ik import FALLBACK, rows
from test_stage6il import gray
from test_stage6iw import zeros
from test_stage6jc import matf
from test_stage6ix import v5
from test_stage6jz import BLACK, VALUES, named
from test_stage6kc import GOOD_RED
from test_stage6kf import IDENT, build, matrix


BROKEN = bytes(60)


def tagged(data, extra, version=4):
    """行列型に extra のタグを足したプロファイル。"""
    import struct
    count, = struct.unpack_from(">I", data, 128)
    tags = []
    for i in range(count):
        name, offset, size = struct.unpack_from(">4sII", data, 132 + 12 * i)
        tags.append((name, data[offset:offset + size]))
    return build(tags + [(n, p) for n, p in extra], data[16:20], data[20:24], version)


def lut_only(name, space=b"CMYK", version=2):
    data = lut(4 if space == b"CMYK" else 3, nodes=zeros, space=space)
    return data.replace(b"A2B0", name)[:8] + bytes((version,)) + data.replace(b"A2B0", name)[9:]


def with_intent(data, intent):
    return named(data).replace("rendering-intent: perceptual", f"rendering-intent: {intent}")


def colors(data, intent, values=VALUES):
    return rows(values, with_intent(data, intent))


# 指定 intent の表も A2B0 も無く、行列型・GRAY への代替もできない。
INVALID = {
    "cmyk-a2b2-only": (lut_only(b"A2B2"), ("perceptual", "relative-colorimetric", "absolute-colorimetric")),
    "cmyk-a2b1-only": (lut_only(b"A2B1"), ("perceptual", "saturation")),
    "rgb-lab-a2b2-only": (tagged(matrix(pcs=b"Lab "), [(b"A2B2", BROKEN)]),
                          ("perceptual", "relative-colorimetric", "absolute-colorimetric")),
    "matrix-missing-trc": (tagged(matrix(drop=(b"rTRC",)), [(b"A2B2", BROKEN)]),
                           ("perceptual", "relative-colorimetric")),
    "gray-without-ktrc": (gray(tag=b"A2B2", trc=BROKEN), ("perceptual", "relative-colorimetric")),
}

# 行列型・GRAY の色材タグに代替する。
FALLBACK_MATRIX = {
    "other-a2b": tagged(matrix(), [(b"A2B2", BROKEN)]),
    "b2a0": tagged(matrix(), [(b"B2A0", BROKEN)]),
    "b2a2": tagged(matrix(), [(b"B2A2", BROKEN)]),
    "b2d0": tagged(matrix(), [(b"B2D0", BROKEN)]),
}


class IntentFallbackTests(unittest.TestCase):
    def test_no_usable_table_is_invalid(self):
        for label, (data, intents) in INVALID.items():
            for intent in intents:
                with self.subTest(case=label, intent=intent):
                    self.assertEqual(colors(data, intent), [BLACK, BLACK])
                    with self.assertRaises(_InvalidICC):
                        _icc_profile(data, intent)

    def test_matrix_fallback_value(self):
        expected = rows(VALUES, named(matrix()))
        self.assertEqual(expected, GOOD_RED)
        for label, data in FALLBACK_MATRIX.items():
            with self.subTest(case=label):
                got = colors(data, "relative-colorimetric")
                self.assertEqual(got[0], expected[0])

    def test_inverse_follows_reverse_precedence(self):
        # 別 intent の A2B だけなら行列の逆変換、指定方向の B2A・B2D があれば行列の逆は使わない。
        _, inverse = _icc_profile(tagged(matrix(), [(b"A2B2", BROKEN)]))
        self.assertIsNotNone(inverse)
        for name in (b"B2A0", b"B2A1", b"B2D0"):
            with self.subTest(name=name):
                self.assertIsNone(_icc_profile(tagged(matrix(), [(name, BROKEN)]))[1])
        # 使わない別 intent の逆表は影響しない。
        self.assertIsNotNone(_icc_profile(tagged(matrix(), [(b"B2A2", BROKEN)]))[1])

    def test_fallback_inverse_rejects_mpet(self):
        # 版4の行列型に mpet の逆表があっても、mpet は版5の標準接続条件だけなので読まない。
        zero = matf(3, 3, [[0] * 3] * 3)
        for name in (b"B2A0", b"B2A1"):
            with self.subTest(name=name):
                data = tagged(matrix(), [(name, zero)])
                self.assertIsNone(_icc_profile(data)[1])
                self.assertEqual(colors(data, "relative-colorimetric"), [GOOD_RED[0], FALLBACK])

    def test_gray_fallback_value(self):
        direct = ["color(--a .5)"]
        expected = rows(direct, named(gray()))
        self.assertNotIn(expected[0], (FALLBACK, BLACK))
        for name in (b"A2B2", b"B2A0", b"B2D0"):
            with self.subTest(name=name):
                self.assertEqual(colors(gray(extra=[(name, BROKEN)]), "relative-colorimetric", direct), expected)

    def test_selected_tables_unchanged(self):
        direct = ["color(--a 0 0 0 0)"]
        for name, intent in ((b"A2B2", "saturation"), (b"A2B1", "relative-colorimetric"),
                             (b"A2B0", "saturation")):
            with self.subTest(name=name, intent=intent):
                self.assertNotEqual(colors(lut_only(name), intent, direct), [FALLBACK])
                _icc_profile(lut_only(name), intent)

    def test_deferred_keeps_previous(self):
        d2b = (b"D2B0", BROKEN)
        for label, data in {
            "d2b-only": build([d2b], b"CMYK", b"Lab ", 4),
            "matrix-with-d2b": tagged(matrix(), [d2b]),
            "gray-with-d2b": gray(extra=[d2b]),
            "v5-matrix-other-a2b": v5(tagged(matrix(), [(b"A2B2", BROKEN)])),
            "v5-cmyk-a2b2-only": v5(lut_only(b"A2B2")),
            "v6-matrix-b2a": tagged(matrix(), [(b"B2A0", BROKEN)], version=6),
        }.items():
            with self.subTest(case=label):
                self.assertEqual(colors(data, "relative-colorimetric"), [FALLBACK, FALLBACK])

    def test_precedence_syntax_and_composition(self):
        good = named(matrix())
        bad = named(INVALID["cmyk-a2b2-only"][0])
        self.assertEqual(rows(VALUES, bad + good), GOOD_RED)
        self.assertEqual(rows(VALUES, good + bad), [BLACK, BLACK])
        self.assertEqual(rows(VALUES, good + "@layer low{" + bad + "}"), GOOD_RED)
        self.assertEqual(rows([
            "color(--a 1 0 0 0 / 0)", "color-mix(in srgb, color(--a 1), white)",
            "light-dark(color(--a 1), white)", "rgb(from color(--a 1) r g b)",
        ], bad), [BLACK, "#808080", BLACK, BLACK])
        html = (f"<style>{bad}div{{color:blue;color:color(--a 1)}}"
                "p{border:1px solid currentcolor;background-color:white;"
                "background-color:color(from currentcolor --a r g b)}</style><div><p>A</p></div>")
        row, = [r for r in layout(html.encode(), 320) if r["text"].strip()]
        self.assertEqual((row["color"], row["background"]), (BLACK, BLACK))
        self.assertIn(BLACK, repr(row["borders"]))
        # 代替変換で有効になる定義は、後勝ちと各構文でも有効な値になる。
        fallback = named(FALLBACK_MATRIX["b2a0"])
        self.assertEqual(rows(["color(--a 1 0 0)"], bad + fallback), GOOD_RED[:1])
        self.assertEqual(rows([
            "light-dark(color(--a 1 0 0), white)", "rgb(from color(--a 1 0 0) r g b)",
            "color-mix(in srgb, color(--a 1 0 0), color(--a 1 0 0))",
        ], fallback), GOOD_RED[:1] * 3)


if __name__ == "__main__":
    unittest.main()
