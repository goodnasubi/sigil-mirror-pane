"""段6iq　rendering-intent の順逆別タグ選択。格子の全頂点を同じ原色に固定する。"""

import struct
import unittest

from kagami import layout
from test_stage6if import profile, rule
from test_stage6ij import FALLBACK, lut, neutral, xyz
from test_stage6ik import rows
from test_stage6il import gray
from test_stage6im import b2a
from test_stage6io import icc_profile
from test_stage6ip import (
    A2B_CMYK_MAB, A2B_GRAY_MAB, A2B_RGB_MAB, MBA_CMYK, MBA_GRAY, X, with_components,
)


def primary(index):
    # mft2 の 2³ 格子。単一タグのヘッダーとディレクトリを除く。
    return lut(nodes=lambda n, g: xyz([int(i == index) for i in range(3)]))[144:]


def inverse_primary(index, wide):
    tag = bytearray(b2a(wide=wide))
    start = 52 + 3 * 4 if wide else 48 + 3 * 256
    full = 65535 if wide else 255
    vertex = struct.pack(">3H" if wide else ">3B", *(full if i == index else 0 for i in range(3)))
    tag[start:start + 8 * len(vertex)] = vertex * 8
    return bytes(tag)


DIRECT = "color(--intent 1 0 0)"
MIX = "color-mix(in --intent, black, white)"
REL = "color(from black --intent r g b)"
INTENTS = ("perceptual", "relative-colorimetric", "absolute-colorimetric", "saturation")
COLORS = ("#ff0000", "#00ff00", "#00ff00", "#0000ff")


def css(data, intent):
    return with_components(data, "--intent", "r, g, b").replace("perceptual", intent)


class IntentTests(unittest.TestCase):
    def test_forward_and_descriptor(self):
        data = lut(extra=[(b"A2B1", primary(1)), (b"A2B2", primary(2))])
        for intent, expected in zip(INTENTS, COLORS):
            self.assertEqual(rows([DIRECT], css(data, intent)), [expected])
        for intent in ("unknown", "perceptual saturation", "RELATIVE-COLORIMETRIC"):
            self.assertEqual(rows([DIRECT], css(data, intent)), ["#00ff00"])
        omitted = rule(data, "--intent").replace("rendering-intent: perceptual", "")
        self.assertEqual(rows([DIRECT], omitted), ["#00ff00"])
        repeated = css(data, "perceptual; RENDERING-INTENT: Saturation; rendering-intent: bad")
        self.assertEqual(rows([DIRECT], repeated), ["#0000ff"])

    def test_inverse_independent_of_forward(self):
        # 順表は線形 RGB のみ。逆表の定数が補間後もそのまま残る。
        data = icc_profile(A2B_RGB_MAB, extra=[
            (b"B2A0", inverse_primary(0, True)), (b"B2A1", inverse_primary(1, True)),
            (b"B2A2", inverse_primary(2, True)),
        ])
        for intent, expected in zip(INTENTS, COLORS):
            self.assertEqual(rows([MIX, REL, f"color-mix(in --intent, {REL}, red)"],
                                  css(data, intent)), [expected] * 3)
        html = (f"<style>{css(data, 'saturation')}div{{--c:{MIX};border:1px solid var(--c)}}"
                f"td{{background-color:{REL}}}</style><div>A</div><table><tr><td>B</td></tr></table>")
        result = layout(html.encode(), 320)
        self.assertIn("#0000ff", repr(next(r for r in result if r["text"] == "A")))
        self.assertEqual([f for r in result for f in r.get("fills", ())][-1][4], "#0000ff")

    def test_lab8(self):
        # B2A1 の定数赤 → 第1成分が 1 → L*=100、a*=b*=0。
        data = lut(wide=False, pcs=b"Lab ", nodes=neutral(False),
                   extra=[(b"B2A1", inverse_primary(0, False))])
        self.assertEqual(rows([REL], css(data, "relative-colorimetric")), ["#ffffff"])

    def test_missing_and_invalid_tables(self):
        back = (b"B2A0", inverse_primary(2, True))
        for extra, expected in [
            ([], ["#ff0000", "#0000ff"]),
            ([(b"A2B1", primary(1))], ["#00ff00", "#00ff00"]),
            ([(b"A2B1", bytes(8))], ["#000000", FALLBACK]),
            ([(b"A2B1", A2B_GRAY_MAB)], ["#000000", FALLBACK]),
            ([(b"B2A1", bytes(8))], ["#ff0000", FALLBACK]),
            ([(b"B2A1", MBA_GRAY)], ["#ff0000", FALLBACK]),
        ]:
            data = icc_profile(A2B_RGB_MAB, extra=[back, *extra])
            self.assertEqual(rows([DIRECT, MIX], css(data, "relative-colorimetric")), expected)

    def test_cmyk_gray_and_single_transform(self):
        for space, forward, reverse, names, expr, expected in [
            (b"CMYK", A2B_CMYK_MAB, MBA_CMYK, "c, m, y, k",
             f"color(from {X} --intent c m y k)", "#e1f0f8"),  # 線形 .75, .875, .9375
            (b"GRAY", A2B_GRAY_MAB, MBA_GRAY, "k",
             "color(from color(xyz-d50 .5 .25 .125) --intent k)", "#636363"),  # Y/2=.125
        ]:
            data = icc_profile(bytes(8), space=space, extra=[(b"A2B2", forward), (b"B2A2", reverse)])
            sheet = with_components(data, "--intent", names).replace("perceptual", "saturation")
            self.assertEqual(rows([expr], sheet), [expected])
        for intent in INTENTS:
            for data, expr, expected in [(profile(), DIRECT, "#ff0000"),
                                         (gray(), "color(--intent .5)", "#bcbcbc")]:
                self.assertEqual(rows([expr], rule(data, "--intent").replace("perceptual", intent)), [expected])
