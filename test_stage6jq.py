"""段6jq　CSS Color 5 のクラス制限と devicePccTag の適用範囲。"""

import struct
import unittest

from kagami import _icc_profile, _icc_tags
from test_stage6if import profile as matrix, rule
from test_stage6ik import FALLBACK, rows
from test_stage6il import gray
from test_stage6is import ABS, WTPT
from test_stage6ix import D50, v5
from test_stage6jc import WHITE, matf, profile
from test_stage6jm import INTENTS
from test_stage6jn import svcn
from test_stage6jo import HEADER, MEDIA
from test_stage6jp import eighth, sample


def dpcc(name, member):
    return struct.pack(">4sI4sI4sII", b"tstr", 0, b"pcc ", 1, name, 28, len(member)) + member


STANDARD = dpcc(*svcn())
MEDIA_D50 = dpcc(b"mwpt", struct.pack(">4s4xiii", b"XYZ ", *D50))
GRAY = matf(3, 3, WHITE)


def with_class(data, signature):
    return data[:12] + signature + data[16:]


def rendered(data):
    css = rule(data, "--abs").replace("rendering-intent: perceptual", "")
    return rows(["color(--abs 0.5 0.5 0.5)"], css)[0]


class DevicePccTests(unittest.TestCase):
    def test_embedded(self):
        data = profile(GRAY, extra=[(b"dpcc", STANDARD)])
        # 段6jr: 構造が妥当な abstract プロファイル参照は無効色の使用値として不透明な黒。
        self.assertEqual(rendered(with_class(data, b"abst")), "#000000")
        # 同一の A2B0 で XYZ = D50 / 2、線形 .5 → sRGB 188。
        for signature in (b"scnr", b"mntr", b"prtr", b"spac"):
            self.assertEqual(rendered(with_class(data, signature)), "#bcbcbc")
        self.assertEqual(rendered(data[:-1]), FALLBACK)

    def test_abstract_rejected_before_transform_selection(self):
        for version in (4, 5):
            for pcs in (b"XYZ ", b"Lab "):
                for tag in (None, STANDARD, STANDARD[:-4], b"bad!" + STANDARD[4:]):
                    extra = [] if tag is None else [(b"dpcc", tag)]
                    data = with_class(v5(profile(GRAY, pcs, pcs, extra), version), b"abst")
                    with self.subTest(version=version, pcs=pcs, tag=tag), self.assertRaises(ValueError):
                        _icc_tags(data)
                    for intent in INTENTS:
                        with self.assertRaises(ValueError):
                            _icc_profile(data, intent)

    def test_device_lab_both_directions(self):
        # svcn が効けば HEADER が D50 に、mwpt が効けば MEDIA が D50 に変わってしまう。
        for tag in (STANDARD, MEDIA_D50, STANDARD[:-4]):
            data = sample([WTPT, (b"dpcc", tag)])
            for intent in INTENTS:
                forward, inverse = _icc_profile(data, intent)
                xyz = eighth(MEDIA if intent == ABS else HEADER)
                for actual, expected in ((forward([.5] * 3), xyz), (inverse(xyz), (42 / 64, .5, .5))):
                    for value, want in zip(actual, expected, strict=True):
                        self.assertAlmostEqual(value, want, places=9)

    def test_device_matrix_and_gray(self):
        for build, values in ((matrix, [.5] * 3), (gray, [.5])):
            base = v5(build(extra=[WTPT]))
            tagged = v5(build(extra=[WTPT, (b"dpcc", MEDIA_D50)]))
            self.assertEqual(_icc_profile(tagged, ABS)[0](values), _icc_profile(base, ABS)[0](values))

    def test_dpcc_does_not_restore_standard_conditions(self):
        tags = [(b"dpcc", STANDARD)]
        for data in (sample(tags, spectral=b"rs05"), sample(tags + [(b"svcn", bytes(8))]),
                     sample(tags)[:-1]):
            with self.assertRaises(ValueError):
                _icc_profile(data)
