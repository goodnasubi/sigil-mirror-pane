"""段6kb　未対応のデータ色空間を仕様上の不正と未実装に分類し使用値を確定する。

CSS Color 5 は「ICC プロファイルとして解析可能」かつ許可4クラスを有効条件とし、
無効なプロファイルを参照する色は invalid color（CSS Color 4 の使用値は不透明な黒）。
ICC.1 表19・ICC.2 表15/21（拡張装置色空間改訂含む）に照らし、規格上不正なデータ色空間
（版5以下での未知・誤記署名、ゼロ署名、MCS 署名、nc 0成分、版4以下での ICC.2 専用署名）は
無効色 `#000000` とし、正当な ICC 署名だが Kagami 未実装のもの・1CLR・版6以上・PCS 側未対応は
誤った黒化を避けて判定保留 `#000080` を維持する。
"""

import unittest
from unittest.mock import patch

from kagami import (
    ICC_BYTE_LIMIT, ICC_RULE_LIMIT, ICC_TAG_LIMIT, ICC_URL_LIMIT,
    _InvalidICC, _icc_profile, _icc_tags, layout,
)
from test_stage6if import profile, rule
from test_stage6ij import lut
from test_stage6ik import FALLBACK, rows
from test_stage6il import gray
from test_stage6iw import primaries, zeros
from test_stage6ix import lms, v5
from test_stage6iy import nc_lut, ncsig
from test_stage6jq import with_class
from test_stage6jz import BLACK, VALUES, named


VALUES_4 = ["color(--a 1 0 0 0)", "color(from red --a 0.5 0.5 0.5 0.5)"]
GOOD_RED = ["#ff0000", "#bbbcbc"]


def with_space(data, space, version=None):
    buf = bytearray(data)
    buf[16:20] = space
    if version is not None:
        buf[8] = version
    return bytes(buf)


def with_pcs(data, pcs):
    buf = bytearray(data)
    buf[20:24] = pcs
    return bytes(buf)


def batch_check(test, items, expected, value_tpl="color({name} 1 0 0 0)"):
    """ICC_RULE_LIMIT 以内で複数プロファイルをまとめて検証する。"""
    for offset in range(0, len(items), ICC_RULE_LIMIT):
        chunk = items[offset:offset + ICC_RULE_LIMIT]
        css = "".join(named(data, f"--p{i}", "c0, c1, c2, c3") for i, (_, data) in enumerate(chunk))
        queries = []
        for i, _ in enumerate(chunk):
            name = f"--p{i}"
            queries.append(value_tpl.format(name=name))
            queries.append(f"color(from red {name} 0.5 0.5 0.5 0.5)")
        got = rows(queries, css)
        for i, (label, _) in enumerate(chunk):
            with test.subTest(case=label):
                test.assertEqual(got[2 * i:2 * i + 2], [expected, expected])


class DataColorSpaceTests(unittest.TestCase):
    def test_invalid_data_spaces_are_opaque_black(self):
        v4_lut = lut(nodes=zeros)
        v5_lut = v5(v4_lut)
        invalid_cases = [
            # ICC.2 専用署名を版2・版4で指定（版不整合）
            ("v4-LMS", with_space(v4_lut, b"LMS ", 4)),
            ("v2-LMS", with_space(v4_lut, b"LMS ", 2)),
            ("v4-nc3", with_space(v4_lut, ncsig(3), 4)),
            ("v2-nc3", with_space(v4_lut, ncsig(3), 2)),
            ("v4-rs3", with_space(v4_lut, b"rs\x00\x03", 4)),
            ("v4-ts3", with_space(v4_lut, b"ts\x00\x03", 4)),
            ("v4-es3", with_space(v4_lut, b"es\x00\x03", 4)),
            ("v4-bs3", with_space(v4_lut, b"bs\x00\x03", 4)),
            ("v4-sm3", with_space(v4_lut, b"sm\x00\x03", 4)),
            # ゼロ署名（許可4クラスでは版を問わず不正）
            ("v4-zero", with_space(profile(), bytes(4), 4)),
            ("v5-zero", with_space(v5_lut, bytes(4))),
            # MCS 署名のデータ色空間欄への配置
            ("v4-mc3", with_space(v4_lut, b"mc\x00\x03", 4)),
            ("v5-mc3", with_space(v5_lut, b"mc\x00\x03")),
            ("v5-mc0", with_space(v5_lut, b"mc\x00\x00")),
            ("v5-MC3", with_space(v5_lut, b"MC\x00\x03")),
            # N チャンネル 0 成分
            ("v4-nc0", with_space(v4_lut, ncsig(0), 4)),
            ("v5-nc0", with_space(v5_lut, ncsig(0))),
            # 未知・誤記・非 ICC 署名（v4 / v5）
            ("v4-xxxx", with_space(profile(), b"xxxx", 4)),
            ("v5-xxxx", with_space(v5_lut, b"xxxx")),
            ("v4-????", with_space(profile(), b"????", 4)),
            ("v4-rgb-lower", with_space(profile(), b"rgb ", 4)),
            ("v4-cmyk-lower", with_space(profile(), b"cmyk", 4)),
            ("v5-NC3", with_space(v5_lut, b"NC\x00\x03")),
            ("v5-Nc3", with_space(v5_lut, b"Nc\x00\x03")),
            ("v4-0CLR", with_space(v4_lut, b"0CLR", 4)),
            ("v4-GCLR", with_space(v4_lut, b"GCLR", 4)),
            ("v4-aCLR", with_space(v4_lut, b"aCLR", 4)),
            ("v4-MCH3", with_space(v4_lut, b"MCH3", 4)),
            ("v5-MCH3", with_space(v5_lut, b"MCH3")),
            ("v4-LuvK", with_space(v4_lut, b"LuvK", 4)),
            ("v4-nmcl", with_space(profile(), b"nmcl", 4)),
            ("v4-gamt", with_space(profile(), b"gamt", 4)),
            ("v5-dLab", with_space(v5_lut, b"dLab")),
            ("v5-dXYZ", with_space(v5_lut, b"dXYZ")),
            # 許可4クラスすべてで不正データ色空間を拒否
            ("scnr-zero", with_class(with_space(profile(), bytes(4), 4), b"scnr")),
            ("prtr-zero", with_class(with_space(profile(), bytes(4), 4), b"prtr")),
            ("spac-zero", with_class(with_space(profile(), bytes(4), 4), b"spac")),
        ]
        for label, data in invalid_cases:
            with self.subTest(direct=label):
                with self.assertRaises(_InvalidICC):
                    _icc_tags(data)
                with self.assertRaises(_InvalidICC):
                    _icc_profile(data)
        batch_check(self, invalid_cases, BLACK)
        # アルファ 0・none・宣言成分名でも不透明な黒になる。
        css = named(with_space(profile(), b"xxxx", 4), "--a", "c, m, y, k")
        self.assertEqual(rows([
            "color(--a 1 0 0 0 / 0)", "color(--a 1 0 0 0 / none)",
            "color(from red --a c m y k / 0)", "color(from red --a calc(c * 0.5) m y k)",
        ], css), [BLACK] * 4)

    def test_deferred_unimplemented_data_spaces_and_pcs_unchanged(self):
        v4_lut = lut(nodes=zeros)
        v5_lut = v5(v4_lut)
        deferred_cases = [
            # 正当な ICC.1 署名だが未対応形式（行列型タグのみ）や 13〜15 色上限
            ("v4-CMYK-matrix-only", with_space(profile(), b"CMYK", 4)),
            ("v4-CMY-matrix-only", with_space(profile(), b"CMY ", 4)),
            ("v4-3CLR-matrix-only", with_space(profile(), b"3CLR", 4)),
            ("v4-DCLR-13ch", with_space(v4_lut, b"DCLR", 4)),
            ("v4-ECLR-14ch", with_space(v4_lut, b"ECLR", 4)),
            ("v4-FCLR-15ch", with_space(v4_lut, b"FCLR", 4)),
            # 正当な ICC.2（版5）署名だが非標準接続条件・13色以上・分光装置空間
            ("v5-LMS-d65", v5(lut(space=b"LMS ", nodes=zeros), illuminant=(0xf351, 0x10000, 0x116cc))),
            ("v5-LMS-spectral-pcs", v5(lut(space=b"LMS ", nodes=zeros), spectral=b"rs\x00\x1f")),
            ("v5-nc3-d65", v5(lut(space=ncsig(3), nodes=zeros), illuminant=(0xf351, 0x10000, 0x116cc))),
            ("v5-nc13", with_space(v5_lut, ncsig(13))),
            ("v5-nc65535", with_space(v5_lut, ncsig(65535))),
            ("v5-rs3", with_space(v5_lut, b"rs\x00\x03")),
            ("v5-ts3", with_space(v5_lut, b"ts\x00\x03")),
            ("v5-es3", with_space(v5_lut, b"es\x00\x03")),
            ("v5-bs3", with_space(v5_lut, b"bs\x00\x03")),
            ("v5-sm3", with_space(v5_lut, b"sm\x00\x03")),
            ("v5-sm0", with_space(v5_lut, b"sm\x00\x00")),
            # 歴史的・主要 CMM 受理の 1CLR と将来メジャー版（版6）
            ("v4-1CLR", with_space(v4_lut, b"1CLR", 4)),
            ("v5-1CLR", with_space(v5_lut, b"1CLR")),
            ("v6-xxxx", with_space(profile(), b"xxxx", 6)),
            ("v6-mc3", with_space(v4_lut, b"mc\x00\x03", 6)),
            # 範囲外: PCS 側のみ未対応・不正（データ色空間は正当）
            ("v4-RGB-pcs-xxxx", with_pcs(profile(), b"xxxx")),
            ("v4-RGB-pcs-zero", with_pcs(profile(), bytes(4))),
            ("v5-LMS-pcs-LMS", v5(lut(space=b"LMS ", pcs=b"LMS ", nodes=zeros))),
            ("v5-nc3-pcs-nc3", v5(lut(space=ncsig(3), pcs=ncsig(3), nodes=zeros))),
            # 範囲外: タグ内部失敗（データ色空間は正当な RGB）
            ("v4-RGB-broken-A2B0", profile(extra=[(b"A2B0", bytes(12))])),
        ]
        for label, data in deferred_cases:
            with self.subTest(direct=label):
                with self.assertRaises(ValueError) as ctx:
                    _icc_profile(data)
                self.assertNotIsInstance(ctx.exception, _InvalidICC)
        batch_check(self, deferred_cases, FALLBACK)

    def test_valid_profiles_and_prior_stages_unchanged(self):
        # 既存の有効なプロファイル（行列型・CMYK LUT・GRAY・v5 LMS・v5 nc）
        cmyk = lut(channels=4, space=b"CMYK", nodes=primaries)
        css = (named(profile(), "--rgb")
               + rule(cmyk, "--cmyk")
               + rule(gray(), "--gray")
               + rule(lms(), "--lms")
               + rule(nc_lut(3), "--nc"))
        self.assertEqual(rows([
            "color(--rgb 1 0 0)", "color(from red --rgb r g b)",
            "color(--cmyk 1 0 0 0)", "color(--gray 1)",
            "color(--lms 0.5 0.5 0.5)", "color(--nc 0.5 0.5 0.5)",
        ], css), ["#ff0000", "#ff0000", "#ff0000", "#ffffff", "#bbbcbc", "#bbbcbc"])

        # 段6jr〜6ka の既存無効色と判定保留
        bad_space = with_space(profile(), b"xxxx", 4)
        many_tags = with_space(profile(extra=[(i.to_bytes(4, "big"), bytes(8)) for i in range(123)]),
                               b"xxxx", 4)
        with patch("socket.getaddrinfo") as dns, patch("socket.socket.connect") as connect:
            for css in (
                "",
                named(with_class(profile(), b"abst")),
                named(with_class(profile(), b"xxxx")),
                named(profile().replace(b"acsp", b"oops")),
                '@color-profile --a {src:url("https://example.invalid/p.icc")}',
                '@color-profile --a {src:url("data:;base64,???")}',
            ):
                with self.subTest(invalid=css[:40]):
                    self.assertEqual(rows(VALUES, css), [BLACK, BLACK])
            for css in (
                named(many_tags),
                named(bad_space + bytes(24576)),
                "@container (min-width:1px){" + named(bad_space) + "}",
                rule(profile(), "--other") * ICC_RULE_LIMIT + named(bad_space),
            ):
                with self.subTest(deferred=css[:40]):
                    self.assertEqual(rows(VALUES, css), [FALLBACK, FALLBACK])
            dns.assert_not_called()
            connect.assert_not_called()

    def test_precedence_syntax_and_composition(self):
        good = named(profile())
        bad = named(with_space(profile(), b"xxxx", 4))
        deferred_cmyk = named(with_space(profile(), b"CMYK", 4), "--a", "c, m, y, k")
        deferred_v5_rs = named(v5(lut(space=b"rs\x00\x03", nodes=zeros)))
        deferred_pcs = named(with_pcs(profile(), b"xxxx"))

        # 同名後勝ち・レイヤー優先順位・保留候補は有効な登録を上書きしない
        self.assertEqual(rows(VALUES, bad + good), GOOD_RED)
        self.assertEqual(rows(VALUES, good + bad), [BLACK, BLACK])
        self.assertEqual(rows(VALUES, good + "@layer low{" + bad + "}"), GOOD_RED)
        for held in (deferred_cmyk, deferred_v5_rs, deferred_pcs):
            with self.subTest(held=held[:40]):
                self.assertEqual(rows(VALUES, good + held), GOOD_RED)
                self.assertEqual(rows(VALUES, held + good), GOOD_RED)

        # 構文誤りと color-mix 補間色空間は宣言無効、無効色は複合色・継承・currentcolor・背景へ波及
        self.assertEqual(rows([
            "color(--a)", "color(--a 1, 0)", "color(from red --a x)",
            "color(from red --a alpha)", "color-mix(in --a, red, blue)",
            "color-mix(in srgb, color(--a 1), white)",
            "light-dark(color(--a 1), white)", "light-dark(white, color(--a 1))",
            "rgb(from color(--a 1) r g b)",
        ], bad), [FALLBACK] * 5 + ["#808080", BLACK, "#ffffff", BLACK])

        html = (f"<style>{bad}div{{color:blue;color:color(--a 1)}}"
                "p{border:1px solid currentcolor;background-color:white;"
                "background-color:color(from currentcolor --a r g b)}</style><div><p>A</p></div>")
        row, = [r for r in layout(html.encode(), 320) if r["text"].strip()]
        self.assertEqual((row["color"], row["background"]), (BLACK, BLACK))
        self.assertIn(BLACK, repr(row["borders"]))

    def test_limits_unchanged(self):
        self.assertEqual((ICC_URL_LIMIT, ICC_BYTE_LIMIT, ICC_RULE_LIMIT, ICC_TAG_LIMIT),
                         (32768, 24576, 16, 128))


if __name__ == "__main__":
    unittest.main()
