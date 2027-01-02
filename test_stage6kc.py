"""段6kc　PCS 側（ヘッダ 20:24）が不正な ICC プロファイルを参照する色は無効色。

許可4クラスの PCS は ICC.1 で XYZ か Lab。ICC.2（版5）は分光 PCS がある場合に限り
ゼロも認める。版6以上は将来版として判定保留を維持する。
"""

import unittest

from kagami import _InvalidICC, _icc_profile, _icc_tags, layout
from test_stage6if import version5, profile, rule
from test_stage6ij import lut
from test_stage6ik import FALLBACK, rows
from test_stage6iw import zeros
from test_stage6ix import v5
from test_stage6iy import ncsig
from test_stage6jq import with_class
from test_stage6jz import BLACK, VALUES, named


GOOD_RED = ["#ff0000", "#bbbcbc"]
ALLOWED = (b"scnr", b"mntr", b"prtr", b"spac")


def header(data, pcs, version=None, spectral=None):
    buf = bytearray(data)
    buf[20:24] = pcs
    if version is not None:
        buf[8] = version
    if spectral is not None:
        buf[100:104] = spectral
    return bytes(buf)


V5 = v5(lut(nodes=zeros))
INVALID = {
    "v2-zero": header(profile(), bytes(4), 2),
    "v4-zero": header(profile(), bytes(4), 4),
    "v4-xxxx": header(profile(), b"xxxx", 4),
    "v4-lower-lab": header(profile(), b"lab ", 4),
    "v4-lower-xyz": header(profile(), b"xyz ", 4),
    "v4-data-space-RGB": header(profile(), b"RGB ", 4),
    "v4-Luv": header(profile(), b"Luv ", 4),
    "v4-LMS": header(profile(), b"LMS ", 4),
    "v4-spectral-only": header(profile(), bytes(4), 4, b"rs\x00\x1f"),
    "v5-zero-no-spectral": header(V5, bytes(4)),
    "v5-xxxx": header(V5, b"xxxx"),
    "v5-xxxx-spectral": header(V5, b"xxxx", spectral=b"rs\x00\x1f"),
    "v5-LMS": v5(lut(space=b"LMS ", pcs=b"LMS ", nodes=zeros)),
    "v5-nc3": v5(lut(space=ncsig(3), pcs=ncsig(3), nodes=zeros)),
}
DEFERRED = {
    "v5-zero-spectral": v5(header(V5, bytes(4)), spectral=b"rs\x00\x1f"),
    "v6-zero": header(profile(), bytes(4), 6),
    "v6-xxxx": header(profile(), b"xxxx", 6),
}


class PcsTests(unittest.TestCase):
    def test_invalid_pcs_is_opaque_black(self):
        for label, data in INVALID.items():
            with self.subTest(case=label):
                with self.assertRaises(_InvalidICC):
                    _icc_tags(data)
                self.assertEqual(rows(VALUES, named(data)), [BLACK, BLACK])

    def test_every_allowed_class(self):
        for signature in ALLOWED:
            with self.subTest(signature=signature):
                data = with_class(profile(), signature)
                self.assertEqual(rows(VALUES, named(header(data, b"xxxx"))), [BLACK, BLACK])
                self.assertEqual(rows(["color(--a 1 0 0)"], named(data)), ["#ff0000"])

    def test_deferred_cases_keep_previous(self):
        for label, data in DEFERRED.items():
            with self.subTest(case=label):
                with self.assertRaises(ValueError) as caught:
                    _icc_profile(data)
                self.assertNotIsInstance(caught.exception, _InvalidICC)
                self.assertEqual(rows(VALUES, named(data)), [FALLBACK, FALLBACK])
        bad = header(profile(), b"xxxx")
        for css in (named(bad + bytes(24576)),
                    "@container (min-width:1px){" + named(bad) + "}",
                    rule(profile(), "--other") * 16 + named(bad),
                    named(version5(profile(extra=[(b"A2B0", bytes(12))])))):
            with self.subTest(css=css[:60]):
                self.assertEqual(rows(VALUES, css), [FALLBACK, FALLBACK])

    def test_precedence_syntax_and_composition(self):
        good = named(profile())
        bad = named(header(profile(), b"xxxx"))
        held = named(header(profile(), b"xxxx", 6))
        self.assertEqual(rows(VALUES, bad + good), GOOD_RED)
        self.assertEqual(rows(VALUES, good + bad), [BLACK, BLACK])
        self.assertEqual(rows(VALUES, good + "@layer low{" + bad + "}"), GOOD_RED)
        self.assertEqual(rows(VALUES, good + held), GOOD_RED)
        self.assertEqual(rows([
            "color(--a)", "color(--a 1, 0)", "color(from red --a x)",
            "color(from red --a alpha)", "color-mix(in --a, red, blue)",
        ], bad), [FALLBACK] * 5)
        self.assertEqual(rows([
            "color(--a 1 0 0 / 0)", "color(from red --a r g b / none)",
            "color-mix(in srgb, color(--a 1), white)",
            "light-dark(color(--a 1), white)", "light-dark(white, color(--a 1))",
            "rgb(from color(--a 1) r g b)",
        ], bad), [BLACK, BLACK, "#808080", BLACK, "#ffffff", BLACK])
        html = (f"<style>{bad}div{{color:blue;color:color(--a 1)}}"
                "p{border:1px solid currentcolor;background-color:white;"
                "background-color:color(from currentcolor --a r g b)}</style><div><p>A</p></div>")
        row, = [r for r in layout(html.encode(), 320) if r["text"].strip()]
        self.assertEqual((row["color"], row["background"]), (BLACK, BLACK))
        self.assertIn(BLACK, repr(row["borders"]))


if __name__ == "__main__":
    unittest.main()
