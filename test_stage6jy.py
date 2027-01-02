"""段6jy　ICC の構造破損と未対応機能を区別する（未知クラスは段6jz で無効色）。"""

import base64
import struct
import unittest

from kagami import ICC_BYTE_LIMIT, layout
from test_stage6if import profile, rule
from test_stage6ik import FALLBACK, rows
from test_stage6jr import BLACK

GOOD = profile()
BROKEN = GOOD.replace(b"acsp", b"oops")
VALUES = ["color(--a 1 0 0)", "color(from red --a 0.5 0.5 0.5)"]


def field(offset, value, data=GOOD):
    return data[:offset] + struct.pack(">I", value) + data[offset + 4:]


class BrokenProfileTests(unittest.TestCase):
    def test_valid_data_urls(self):
        encoded = base64.b64encode(GOOD).decode("ascii")
        escaped = "".join(f"%{byte:02X}" for byte in GOOD)
        for header, payload in (
            ("application/vnd.iccprofile; base64", encoded),
            (" application/vnd.iccprofile;  BASE64 ", encoded),
            (";base64", encoded + "#profile"),
            ("application/vnd.iccprofile", escaped + "#profile"),
        ):
            with self.subTest(header=header):
                css = f'@color-profile --a {{src:url("data:{header},{payload}"); components:r,g,b; rendering-intent:perceptual}}'
                self.assertEqual(rows(VALUES, css), ["#ff0000", "#bbbcbc"])

    def test_structure(self):
        first, = struct.unpack_from(">I", GOOD, 136)
        for kind, data in {
            "signature": BROKEN,
            "size": GOOD + bytes(4),
            "header": field(0, 100, GOOD[:100]),
            "table": field(0, 200, GOOD[:200]),
            "inside table": field(136, 132),
            "unaligned": field(136, first + 1),
            "short tag": field(140, 7),
            "outside": field(140, len(GOOD)),
            "partial overlap": field(148, first + 4),
            "duplicate": GOOD.replace(b"rXYZ", b"gXYZ"),
        }.items():
            with self.subTest(kind=kind):
                self.assertEqual(rows(VALUES, rule(data, "--a")), [BLACK, BLACK])

    def test_shared_data_and_order(self):
        # gTRC と rTRC が全く同じ範囲を指す。
        shared = GOOD[:184] + GOOD[172:180] + GOOD[192:]
        good = rule(shared, "--a").replace("rendering-intent", "components:r,g,b; rendering-intent")
        bad = rule(BROKEN, "--a")
        unknown = rule(GOOD.replace(b"mntr", b"xxxx"), "--a")
        held = rule(GOOD.replace(b"RGB ", b"CMYK"), "--a")
        for css in (good, bad + good, good + held, good + "@layer low{" + bad + "}"):
            self.assertEqual(rows(VALUES, css), ["#ff0000", "#bbbcbc"])
        for css in ("", good + bad, good + unknown, bad + unknown, *(rule(GOOD.replace(b"mntr", c), "--a")
                                                     for c in (b"abst", b"link", b"nmcl"))):
            self.assertEqual(rows(VALUES, css), [BLACK, BLACK])

    def test_deferred(self):
        bad = rule(BROKEN, "--a")
        for css in (rule(GOOD.replace(b"RGB ", b"CMYK"), "--a"),
                    rule(field(128, 129), "--a"),
                    rule(bytes(24576), "--a"),
                    "@color-profile --a{src:url(data:application/vnd.iccprofile)}",
                    "@color-profile --a{src:url(https://example.invalid/a.icc)}",
                    "@container (min-width:1px){" + bad + "}",
                    rule(GOOD, "--other") * 16 + bad):
            with self.subTest(css=css[:50]):
                self.assertEqual(rows(VALUES, css), [FALLBACK, FALLBACK])
        # 非 base64 なら URL 上限内でも復号後上限を超え得る。
        css = "@color-profile --a{src:url(data:," + "x" * (ICC_BYTE_LIMIT + 1) + ")}"
        self.assertEqual(rows(VALUES, css), [FALLBACK, FALLBACK])

    def test_syntax_and_composition(self):
        css = rule(BROKEN, "--a").replace("rendering-intent", "components:r,g,b; rendering-intent")
        self.assertEqual(rows(["color(--a 1 / 0)", "color(from red --a r g b / 0)",
                               "color(--a 1, 0)", "color(from red --a bogus)",
                               "color-mix(in srgb, color(--a 1), white)",
                               "light-dark(color(--a 1), white)", "light-dark(white, color(--a 1))"],
                              css), [BLACK, BLACK, FALLBACK, FALLBACK, "#808080", BLACK, "#ffffff"])
        html = f"""<style>{css}
            div {{color:blue;color:color(--a 1)}}
            p {{border:1px solid currentcolor;background-color:white;background-color:color(--a 1 / 0)}}
            </style><div><p>A</p></div>"""
        row, = [r for r in layout(html.encode(), 320) if r["text"].strip()]
        self.assertEqual(row["color"], BLACK)
        self.assertEqual(row["background"], BLACK)
        self.assertIn(BLACK, repr(row["borders"]))
