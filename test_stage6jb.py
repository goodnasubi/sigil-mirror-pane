"""段6jb　版5で選択されない D2B2・B2D2 の検証。"""

import struct
import unittest

from kagami import _icc_profile
from test_stage6if import rule
from test_stage6ik import FALLBACK, rows
from test_stage6ip import with_components
from test_stage6is import ABS, SCALE, WTPT
from test_stage6iw import b2a_passthrough, weighted
from test_stage6ix import lms, v5
from test_stage6iy import nc_lut
from test_stage6iz import STANDARD
from test_stage6ja import BOTH, patched, pcc


def matrix(i, o):
    # 全出力が 0。選択してしまうと既存の LUT と区別できる。
    element = struct.pack(">4sIHH", b"matf", 0, i, o) + bytes(4 * i * o)
    return struct.pack(">4sIHHIII", b"mpet", 0, i, o, 1, 24, len(element)) + element


D = [(b"D2B2", pcc()), (b"B2D2", pcc())]


class UnusedTransformTests(unittest.TestCase):
    def test_default_and_components(self):
        # 段6jm: relative では 0 番を代替に使う（恒等なので装置値がそのまま XYZ になる）。2 番は使わない。
        for number, expected in [(b"0", None), (b"2", "#bbbcbc")]:
            data = lms(extra=[(prefix + number, pcc()) for prefix in (b"D2B", b"B2D")])
            css = rule(data, "--lms").replace("; rendering-intent: perceptual", "")
            if expected is None:
                expected = rows(["color(xyz-d50 0.5 0.5 0.5)"], css)[0]
            self.assertEqual(rows(["color(--lms 0.5 0.5 0.5)"], css), [expected])
        data = lms(extra=[*D, (b"B2A0", b2a_passthrough(3))])
        css = with_components(data, "--lms", "l, m, s")
        self.assertEqual(rows(["color(--lms 1)", "color(from color(xyz-d50 .5 .25 .125) --lms m l s)"],
                              css), ["#ff0000", "#638947"])
        # 段6jl: saturation では恒等な D2B2 を実行し、(1, 0, 0) は XYZ の X になる。
        self.assertEqual(rows(["color(--lms 1)"], css.replace("perceptual", "saturation")),
                         rows(["color(xyz-d50 1 0 0)"], css))

    def test_luts_and_white(self):
        for n, build in [(3, lms), (4, lambda **kw: nc_lut(4, **kw))]:
            tags = [(b"D2B2", matrix(n, 3)), (b"B2D2", matrix(3, n))]
            for extra in [tags, tags[:1], tags[1:]]:
                data = build(nodes=weighted, extra=[*extra, STANDARD, *BOTH, WTPT,
                                                    (b"B2A0", b2a_passthrough(n))])
                for intent in ("perceptual", "relative-colorimetric", ABS):
                    forward, back = _icc_profile(data, intent)
                    scale = SCALE if intent == ABS else (1, 1, 1)
                    # 最後の格子軸の重みは 1/2^n。逆表の XYZ は u1Fixed15。
                    self.assertEqual(forward([0] * (n - 1) + [1]), [s * 2 ** -n for s in scale])
                    xyz = (.5, .25, .125)
                    actual = back([x * s for x, s in zip(xyz, scale)])
                    expected = [x * 32768 / 65535 for x in xyz] + [0] * (n - 3)
                    for got, want in zip(actual, expected, strict=True):
                        self.assertAlmostEqual(got, want, places=4)
                # 段6jl: saturation では全出力が 0 の表を、ある方向だけ実行する。
                forward, back = _icc_profile(data, "saturation")
                names = [name for name, _ in extra]
                self.assertEqual(forward([1] * n) == [0, 0, 0], b"D2B2" in names)
                self.assertEqual(list(back((.5, .25, .125))) == [0] * n, b"B2D2" in names)

    def test_selected_unknown_or_broken(self):
        for prefix in (b"D2B", b"B2D"):
            for number in (b"4", b"x"):
                with self.assertRaises(ValueError):
                    _icc_profile(lms(extra=[*D, (prefix + number, pcc())]))
            for bad in [pcc()[:71], pcc()[:-1], pcc() + bytes(4), patched(4, ">I", 1),
                        patched(16, ">I", 28), patched(24, ">4s", b"calc"),
                        patched(36, ">f", float("inf")), patched(80, ">f", float("nan"))]:
                with self.assertRaises(ValueError):
                    _icc_profile(lms(extra=[(prefix + b"2", bad)]))
            with self.assertRaises(ValueError):
                _icc_profile(nc_lut(4, extra=[(prefix + b"2", pcc())]))

    def test_nonstandard(self):
        data = lms(extra=D)
        for bad in [v5(data, version=4), v5(data, spectral=b"rs00"),
                    v5(data, illuminant=(0, 65536, 0)), lms(extra=[*D, (b"svcn", bytes(60))]),
                    lms(extra=[*D, (b"s2cp", matrix(3, 3))])]:
            with self.assertRaises(ValueError):
                _icc_profile(bad)


if __name__ == "__main__":
    unittest.main()
