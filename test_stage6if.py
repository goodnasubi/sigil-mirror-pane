"""段6if　埋め込み行列型 RGB プロファイル。"""

import base64
import struct
import unittest

from kagami import layout


# D50 順応済み sRGB 原色（ICC sRGB の色材値）。列の入れ替えで独自の原色を作る。
RGB = ((.436075, .222505, .013932), (.385065, .716879, .097105), (.143080, .060617, .714173))


def profile(columns=RGB, curve=b"curv" + bytes(8), extra=()):
    tags = [(c + b"XYZ", struct.pack(">4s4xiii", b"XYZ ", *(round(x * 65536) for x in col)))
            for c, col in zip((b"r", b"g", b"b"), columns)]
    tags.extend((c + b"TRC", curve) for c in (b"r", b"g", b"b"))
    tags.extend(extra)
    data = bytearray(132 + 12 * len(tags))
    data[8] = 4
    data[12:24] = b"mntrRGB XYZ "
    data[36:40] = b"acsp"
    struct.pack_into(">I", data, 128, len(tags))
    for i, (name, payload) in enumerate(tags):
        struct.pack_into(">4sII", data, 132 + i * 12, name, len(data), len(payload))
        data.extend(payload + bytes(-len(payload) % 4))
    struct.pack_into(">I", data, 0, len(data))
    return bytes(data)


def version5(data):
    # 段6kf: 版4以下の変換タグの不備は無効色。判定保留の代表例は版5にする。
    return data[:8] + b"\x05" + data[9:]


def held_profile():
    return version5(profile().replace(b"RGB ", b"CMYK"))


def rule(data, name="--test"):
    url = "data:application/vnd.iccprofile;base64," + base64.b64encode(data).decode()
    return f"@color-profile {name} {{src:url({url}); rendering-intent: perceptual}}"


def colors(css):
    html = (f"<style>{css} #a{{color:rgb(0 0 128);color:color(--test 1 0 0)}}"
            "#b{color:rgb(0 0 128);color:color(--undefined 1 0 0)}</style><p id=a>A</p><p id=b>B</p>")
    return [r["color"] for r in layout(html.encode(), 320) if r["text"].strip()]


class ProfileTests(unittest.TestCase):
    def test_registration(self):
        red = rule(profile())
        green = rule(profile((RGB[1], RGB[0], RGB[2])))
        external = "@color-profile --test {src:url(https://example.invalid/p.icc)}"
        for css in ("", red.replace("--test", "--test junk"), red.replace("--test", "--Test"),
                    "@media print {" + red + "}", "@supports (unknown:test) {" + red + "}"):
            with self.subTest(css=css[:50]):
                self.assertEqual(colors(css), ["#000000"] * 2)
        for css in (rule(held_profile()), red.replace("src:", "src:broken ")):
            self.assertEqual(colors(css), ["#000080", "#000000"])
        self.assertEqual(colors(red + green + external + rule(held_profile())), ["#000000", "#000000"])
        self.assertEqual(colors(red + "@layer low {" + green + "}"), ["#ff0000", "#000000"])
        self.assertEqual(colors("@media screen {@supports (color:red) {" + green + "}}"),
                         ["#00ff00", "#000000"])

    def test_transfer(self):
        # sRGB 符号化 255 × (1.055 L^(1/2.4) - .055)。L=.5 →188、.25 →137、.125 →99。
        gamma = struct.pack(">4s4xIH", b"curv", 1, 512)
        table = struct.pack(">4s4xI3H", b"curv", 3, 0, 16384, 65535)
        html = "<style>p{color:color(--Linear calc(25% + 25%) none 0)}</style><style>"
        html += rule(profile(), "--Linear") + rule(profile(curve=gamma), "--gamma")
        html += rule(profile(curve=table), "--table")
        for k, params in enumerate(((2,), (2, 1, 0), (2, 1, 0, 0), (2, 1, 0, 1, 0), (2, 1, 0, 1, 0, 0, 0))):
            curve = struct.pack(">4s4xH2x" + "i" * len(params), b"para", k, *(x * 65536 for x in params))
            html += rule(profile(curve=curve), f"--p{k}")
        html += ('</style><p>A</p><p style="--x:.5;color:color(--gamma 0 var(--x) 0)">B</p>'
                 '<p style="color:color(--table 0 0 .25)">C</p>'
                 '<p style="color:color(--Linear 150% -1 0 / 50%)">D</p>')
        html += "".join(f'<p style="color:color(--p{k} .5 0 0)">{k}</p>' for k in range(5))
        self.assertEqual([r["color"] for r in layout(html.encode(), 320) if r["text"].strip()],
                         ["#bc0000", "#008900", "#000063", "#ff8080"] + ["#890000"] * 5)

    def test_table(self):
        html = (f'<style>{rule(profile())}</style><table style="background-color:yellow">'
                '<col style="background-color:blue"><tr><td style="background-color:'
                'color(--test 1 0 0 / .5);opacity:.5">A</td></tr></table>')
        # 青の上に赤を .5 × .5 = .25。
        fills = [f for r in layout(html.encode(), 320) for f in r.get("fills", ())]
        self.assertEqual(fills[-1][4], "#4000bf")

    def test_invalid_and_limits(self):
        good = profile()
        broken = [good[:-1], good.replace(b"acsp", b"oops"), good.replace(b"bTRC", b"gTRC"),
                  good[:136] + bytes(4) + good[140:], good[:140] + bytes([255]) * 4 + good[144:]]
        deferred = [held_profile(), version5(good.replace(b"rXYZ", b"A2B0")),
                    version5(profile(extra=[(b"A2B0", bytes(12))])),
                    version5(profile(curve=b"curv" + bytes(4) + b"xxxx")),
                    profile(curve=b"para" + bytes(4) + b"xxxx"),
                    profile(extra=[(struct.pack(">I", i), bytes(8)) for i in range(123)]),
                    profile(extra=[(b"text", bytes(24576))]), good[:128] + bytes([255]) * 4 + good[132:]]
        bad = broken + deferred
        html = "<style>" + "".join(rule(data, f"--c{i}") for i, data in enumerate(bad))
        html += "</style>" + "".join(
            f'<p style="color:blue;color:color(--c{i} 1 0 0)">{i}</p>' for i in range(len(bad)))
        self.assertEqual([r["color"] for r in layout(html.encode(), 320) if r["text"].strip()],
                         ["#000000"] * len(broken) + ["#0000ff"] * len(deferred))
        self.assertEqual(colors(rule(good, "--other") * 16 + rule(good)), ["#000080"] * 2)

    def test_sources_and_invalid_colors(self):
        from urllib.parse import quote_from_bytes

        url = "data:application/vnd.iccprofile," + quote_from_bytes(profile())
        self.assertEqual(colors(f'@color-profile --test {{src:url("{url}")}}'), ["#ff0000", "#000000"])
        self.assertEqual(colors("@color-profile --test {src:url(data:;base64,???)}"), ["#000000", "#000000"])
        bad = ["color(--test)", "color(--test 1 0 0 junk)", "color(--test 1,0,0)",
               "color(--test 1 0 0 / x)", "color(from red --test r g b)",
               "color-mix(in --test shorter hue, red, blue)"]
        html = f"<style>{rule(profile())}</style>" + "".join(
            f'<p style="color:blue;color:{value}">{i}</p>' for i, value in enumerate(bad))
        self.assertEqual([r["color"] for r in layout(html.encode(), 320) if r["text"].strip()],
                         ["#0000ff"] * len(bad))
