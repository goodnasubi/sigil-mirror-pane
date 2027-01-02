"""段6ka　未ロードと復号失敗は無効色。安全上限による検査打ち切りは保留。"""

import base64
import unittest
from unittest.mock import patch

from kagami import layout
from test_stage6if import profile, rule
from test_stage6ik import FALLBACK, rows
from test_stage6jz import BLACK, VALUES, named


def source(url):
    return f'@color-profile --a {{src:url("{url}"); components:r,g,b}}'


def tags(count):
    return named(profile(extra=[(i.to_bytes(4, "big"), bytes(8)) for i in range(count - 6)]))


EXTERNAL = source("https://example.invalid/profile.icc")
DECODE = source("data:application/vnd.iccprofile;base64,???")
OTHER = rule(profile(), "--other")
GOOD = named(profile())
RED = ["#ff0000", "#bbbcbc"]
LIMITS = {
    "URL": source("data:,x#" + "x" * 32761),
    "bytes": source("data:,%41" + "x" * 24576),
    "tags": tags(129),
    "rules": OTHER * 16 + GOOD,
}


class ProfileSourceTests(unittest.TestCase):
    def test_forgiving_data_url(self):
        data = profile(extra=[(b"test", bytes(8))])
        payload = base64.b64encode(data).decode("ascii")
        self.assertTrue(payload.endswith("="))
        prefix = "data:;base64,"
        for url in (prefix + payload.rstrip("="), prefix + payload[:5] + "%20%0A" + payload[5:],
                    " " + prefix + payload + " ", "da\tta:;base64," + payload):
            with self.subTest(url=url[:24]):
                self.assertEqual(rows(VALUES, source(url)), RED)
        for invalid in (payload + "=", payload[:5] + "%0B" + payload[5:]):
            self.assertEqual(rows(VALUES, source(prefix + invalid)), [BLACK] * 2)

    def test_unloaded(self):
        with patch("socket.getaddrinfo") as dns, patch("socket.socket.connect") as connect:
            for css in (EXTERNAL, DECODE, source("data:no-comma"), source("data:,é")):
                with self.subTest(css=css):
                    self.assertEqual(rows(VALUES + ["color(--a 1 / 0)", "color(from red --a r g b / 0)"],
                                          css), [BLACK] * 4)
                    self.assertEqual(rows(VALUES, GOOD + css), [BLACK] * 2)
                    self.assertEqual(rows(VALUES, css + GOOD), RED)
                    self.assertEqual(rows(VALUES, GOOD + "@layer low{" + css + "}"), RED)
            dns.assert_not_called()
            connect.assert_not_called()

    def test_limits(self):
        for kind, css in LIMITS.items():
            with self.subTest(kind=kind):
                self.assertEqual(rows(VALUES, css), [FALLBACK] * 2)
                self.assertEqual(rows(VALUES, GOOD + css), RED)
        for css in (tags(128), OTHER * 15 + GOOD):
            self.assertEqual(rows(VALUES, css), RED)
        # 上限ちょうどなら検査に到達し、構造破損で黒になる。
        for url in ("data:,x#" + "x" * 32760, "data:,%41" + "x" * 24575):
            self.assertEqual(rows(VALUES, source(url)), [BLACK] * 2)

    def test_composition(self):
        self.assertEqual(rows([
            "color(--a)", "color(from red --a x)", "color-mix(in --a, red, blue)",
            "color-mix(in srgb, color(--a 1), white)", "light-dark(color(--a 1), white)",
            "light-dark(white, color(--a 1))",
        ], DECODE), [FALLBACK] * 3 + ["#808080", BLACK, "#ffffff"])
        html = (f"<style>{EXTERNAL}div{{color:blue;color:color(--a 1)}}"
                "p{border:1px solid currentcolor;background-color:white;"
                "background-color:color(from currentcolor --a r g b)}</style><div><p>A</p></div>")
        row, = [r for r in layout(html.encode(), 320) if r["text"].strip()]
        self.assertEqual((row["color"], row["background"]), (BLACK, BLACK))
        self.assertIn(BLACK, repr(row["borders"]))


if __name__ == "__main__":
    unittest.main()
