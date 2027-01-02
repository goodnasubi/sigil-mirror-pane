"""段6kd　版5・PCSゼロ時の分光 PCS 欄（ヘッダ 100:104）の分類と無効色判定。

CSS Color 5 は「ICC プロファイルとして解析可能」かつ許可4クラスを有効条件とし、
無効なプロファイルを参照する色は invalid color（CSS Color 4 の使用値は不透明な黒）。
ICC.2 表21（参照実装 iccDEV の icProfileHeader.h / IccProfile.cpp / IccUtil.cpp）に照らし、
版5・PCSゼロ（data[20:24] == 0）かつ分光 PCS 非ゼロの場合に、
5種の接頭辞（rs/ts/es/bs/sm）以外、または0チャンネル（下位16ビットが0）の署名は
無効色 `#000000` とし、5種接頭辞かつ1チャンネル以上（0001h〜FFFFh）と版6以上は
誤った黒化を避けて判定保留 `#000080` を維持する。PCS 非ゼロ時は既存挙動を維持する。
"""

import struct
import unittest
from unittest.mock import patch

from kagami import (
    ICC_BYTE_LIMIT, ICC_RULE_LIMIT, ICC_TAG_LIMIT, ICC_URL_LIMIT,
    _InvalidICC, _icc_profile, _icc_tags, layout,
)
from test_stage6if import version5, profile, rule
from test_stage6ij import lut
from test_stage6ik import FALLBACK, rows
from test_stage6iw import zeros
from test_stage6ix import v5
from test_stage6iy import ncsig
from test_stage6jq import with_class
from test_stage6jz import BLACK, VALUES, named
from test_stage6kc import ALLOWED, GOOD_RED, header


V5 = v5(lut(nodes=zeros))
V5_MAT = header(profile(), b"XYZ ", 5)
V5_LMS = v5(lut(space=b"LMS ", nodes=zeros))


def batch_check(test, items, expected):
    """ICC_RULE_LIMIT 以内で複数の版5プロファイルをまとめて検証する。"""
    for offset in range(0, len(items), ICC_RULE_LIMIT):
        chunk = items[offset:offset + ICC_RULE_LIMIT]
        css = "".join(named(data, f"--p{i}") for i, (_, data) in enumerate(chunk))
        queries = []
        for i, _ in enumerate(chunk):
            name = f"--p{i}"
            queries.append(f"color({name} 1 0 0)")
            queries.append(f"color(from red {name} 0.5 0.5 0.5)")
        got = rows(queries, css)
        for i, (label, _) in enumerate(chunk):
            with test.subTest(case=label):
                test.assertEqual(got[2 * i:2 * i + 2], [expected, expected])


def v5_spectral(sig, base=V5, pcs=bytes(4)):
    data = bytearray(header(base, pcs, 5, sig))
    # 段6ke: 分光 PCS の例は署名の数に合う波長範囲も書く（bs・sm は双分光の範囲も）。
    channels = int.from_bytes(sig[2:], "big")
    if sig[:2] in (b"rs", b"ts", b"es"):
        struct.pack_into(">eeH", data, 104, 380, 780, channels)
    elif sig[:2] in (b"bs", b"sm"):
        struct.pack_into(">eeHeeH", data, 104, 380, 780, channels // 2, 300, 700, 2)
    return bytes(data)


def with_space(data, space):
    buf = bytearray(data)
    buf[16:20] = space
    return bytes(buf)


class SpectralPcsTests(unittest.TestCase):
    def test_invalid_spectral_pcs_is_opaque_black(self):
        invalid_cases = [
            # 未知・誤記署名
            ("v5-xxxx", v5_spectral(b"xxxx")),
            ("v5-????", v5_spectral(b"????")),
            ("v5-sp31", v5_spectral(b"sp\x00\x1f")),
            # 大文字・大小混在（ICC.2 は小文字 rs/ts/es/bs/sm のみ）
            ("v5-RS31", v5_spectral(b"RS\x00\x1f")),
            ("v5-TS31", v5_spectral(b"TS\x00\x1f")),
            ("v5-ES31", v5_spectral(b"ES\x00\x1f")),
            ("v5-BS4", v5_spectral(b"BS\x00\x04")),
            ("v5-SM768", v5_spectral(b"SM\x03\x00")),
            ("v5-Rs31", v5_spectral(b"Rs\x00\x1f")),
            # 測色 PCS・装置色空間・N チャンネル・MCS・非分光署名
            ("v5-XYZ", v5_spectral(b"XYZ ")),
            ("v5-Lab", v5_spectral(b"Lab ")),
            ("v5-RGB", v5_spectral(b"RGB ")),
            ("v5-CMYK", v5_spectral(b"CMYK")),
            ("v5-LMS", v5_spectral(b"LMS ")),
            ("v5-3CLR", v5_spectral(b"3CLR")),
            ("v5-nc3", v5_spectral(ncsig(3))),
            ("v5-mc3", v5_spectral(b"mc\x00\x03")),
            ("v5-dLab", v5_spectral(b"dLab")),
            ("v5-dXYZ", v5_spectral(b"dXYZ")),
            ("v5-nmcl", v5_spectral(b"nmcl")),
            ("v5-gamt", v5_spectral(b"gamt")),
            # 上位2バイトゼロ・下位2バイト非ゼロ（0x00000000 ではなく不正署名）
            ("v5-hi0-lo1", v5_spectral(b"\x00\x00\x00\x01")),
            ("v5-hi0-lo31", v5_spectral(b"\x00\x00\x00\x1f")),
            ("v5-hi0-loFFFF", v5_spectral(b"\x00\x00\xff\xff")),
            # 5種接頭辞で 0 チャンネル（0000h は無効）
            ("v5-rs0", v5_spectral(b"rs\x00\x00")),
            ("v5-ts0", v5_spectral(b"ts\x00\x00")),
            ("v5-es0", v5_spectral(b"es\x00\x00")),
            ("v5-bs0", v5_spectral(b"bs\x00\x00")),
            ("v5-sm0", v5_spectral(b"sm\x00\x00")),
            # 段6ke: ステップ数は2以上、bs は双分光との積がチャンネル数
            ("v5-rs1", v5_spectral(b"rs\x00\x01")),
            ("v5-ts1", v5_spectral(b"ts\x00\x01")),
            ("v5-es1", v5_spectral(b"es\x00\x01")),
            ("v5-bs1", v5_spectral(b"bs\x00\x01")),
            ("v5-bs3", v5_spectral(b"bs\x00\x03")),
            # 正当な未対応データ色空間でも分光 PCS が不正なら無効色
            ("v5-cmyk-matrix-xxxx", with_space(v5_spectral(b"xxxx", V5_MAT), b"CMYK")),
            ("v5-spectral-data-rs0", v5_spectral(b"rs\x00\x00", v5(lut(space=b"rs\x00\x03", nodes=zeros)))),
        ]

        for label, data in invalid_cases:
            with self.subTest(direct=label):
                with self.assertRaises(_InvalidICC):
                    _icc_tags(data)
                with self.assertRaises(_InvalidICC):
                    _icc_profile(data)
        batch_check(self, invalid_cases, BLACK)

    def test_valid_spectral_pcs_and_future_version_keep_deferred(self):
        deferred_cases = [
            # 5種接頭辞 + 1チャンネル以上（正当な分光 PCS 署名、分光接続未実装のため保留）
            ("v5-rs31", v5_spectral(b"rs\x00\x1f")),
            ("v5-ts31", v5_spectral(b"ts\x00\x1f")),
            ("v5-es31", v5_spectral(b"es\x00\x1f")),
            ("v5-bs4", v5_spectral(b"bs\x00\x04")),
            ("v5-sm768", v5_spectral(b"sm\x03\x00")),
            ("v5-rs65535", v5_spectral(b"rs\xff\xff")),
            ("v5-sm5", v5_spectral(b"sm\x00\x05")),
            # 将来メジャー版（版6以上）は分光 PCS 欄の値によらず保留
            ("v6-zero-xxxx", header(profile(), bytes(4), 6, b"xxxx")),
            ("v6-zero-rs0", header(profile(), bytes(4), 6, b"rs\x00\x00")),
            ("v6-zero-rs31", header(profile(), bytes(4), 6, b"rs\x00\x1f")),
        ]
        for label, data in deferred_cases:
            with self.subTest(direct=label):
                tags = _icc_tags(data)
                self.assertIsInstance(tags, dict)
                with self.assertRaises(ValueError) as caught:
                    _icc_profile(data)
                self.assertNotIsInstance(caught.exception, _InvalidICC)
        batch_check(self, deferred_cases, FALLBACK)

    def test_every_allowed_class(self):
        for signature in ALLOWED:
            with self.subTest(signature=signature):
                base = with_class(V5, signature)
                self.assertEqual(rows(VALUES, named(v5_spectral(b"xxxx", base))), [BLACK, BLACK])
                self.assertEqual(rows(VALUES, named(v5_spectral(b"rs\x00\x00", base))), [BLACK, BLACK])
                self.assertEqual(rows(VALUES, named(v5_spectral(b"rs\x00\x1f", base))), [FALLBACK, FALLBACK])

    def test_nonzero_pcs_and_existing_behaviors_unchanged(self):
        # 版5で分光 PCS が整合していれば測色 PCS で変換し、版4以下の予約域は無視する（段6ke）。
        for label, data in (
            ("v5-XYZ-mat-rs31", v5_spectral(b"rs\x00\x1f", V5_MAT, b"XYZ ")),
            ("v4-XYZ-mat-xxxx", header(profile(), b"XYZ ", 4, b"xxxx")),
        ):
            with self.subTest(nonzero_valid=label):
                self.assertEqual(rows(VALUES, named(data)), GOOD_RED)
        # 版5で不正な分光 PCS 署名は、測色 PCS があっても無効色（段6ke）。
        v5_lab_base = v5(lut(pcs=b"Lab ", nodes=zeros))
        for label, data in (
            ("v5-XYZ-mat-xxxx", v5_spectral(b"xxxx", V5_MAT, b"XYZ ")),
            ("v5-XYZ-mat-rs0", v5_spectral(b"rs\x00\x00", V5_MAT, b"XYZ ")),
            ("v5-Lab-lut-xxxx", v5_spectral(b"xxxx", v5_lab_base, b"Lab ")),
            ("v5-XYZ-LMS-xxxx", v5_spectral(b"xxxx", V5_LMS, b"XYZ ")),
        ):
            with self.subTest(nonzero_invalid=label):
                self.assertEqual(rows(VALUES, named(data)), [BLACK, BLACK])
        # 版5・LMS は分光接続を持つと非標準条件なので保留のまま。
        held = v5_spectral(b"rs\x00\x1f", V5_LMS, b"XYZ ")
        self.assertEqual(rows(VALUES, named(held)), [FALLBACK, FALLBACK])

        # 段6jr〜6kc の既存挙動維持（有効、禁止クラス、未定義、破損、未知クラス、外部URL、復号失敗、v4/v5ゼロPCS）
        self.assertEqual(rows(VALUES, named(profile())), GOOD_RED)
        for label, css in (
            ("abst", named(with_class(profile(), b"abst"))),
            ("undefined", ""),
            ("truncated", named(profile()[:100])),
            ("unknown-class", named(with_class(profile(), b"xxxx"))),
            ("external-url", '@color-profile --a { src: url("https://example.test/a.icc"); }'),
            ("bad-base64", '@color-profile --a { src: url("data:application/vnd.iccprofile;base64,!!!"); }'),
            ("v4-zero-spectral", named(header(profile(), bytes(4), 4, b"rs\x00\x1f"))),
            ("v5-zero-no-spectral", named(header(V5, bytes(4)))),
        ):
            with self.subTest(existing_black=label):
                self.assertEqual(rows(VALUES, css), [BLACK, BLACK])

        # 安全上限超過・定義候補16件超・@container内のみ・タグ内部失敗は引き続き保留
        bad = v5_spectral(b"xxxx")
        many_tags = v5_spectral(b"xxxx", profile(extra=[(i.to_bytes(4, "big"), bytes(8)) for i in range(123)]))
        for label, css in (
            ("byte-limit", named(bad + bytes(ICC_BYTE_LIMIT))),
            ("url-limit", '@color-profile --a { src: url("data:,' + "a" * ICC_URL_LIMIT + '"); }'),
            ("tag-limit", named(many_tags)),
            ("container-only", "@container (min-width:1px){" + named(bad) + "}"),
            ("rule-limit", rule(profile(), "--other") * ICC_RULE_LIMIT + named(bad)),
            ("tag-internal-fail", named(version5(profile(extra=[(b"A2B0", bytes(12))])))),
        ):
            with self.subTest(existing_deferred=label):
                self.assertEqual(rows(VALUES, css), [FALLBACK, FALLBACK])

    def test_precedence_syntax_composition_and_isolation(self):
        good = named(profile())
        held = named(v5_spectral(b"rs\x00\x1f"))
        for label, sig in (("unknown", b"xxxx"), ("zero-ch", b"rs\x00\x00")):
            bad = named(v5_spectral(sig), "--a", "r, g, b")
            with self.subTest(case=label):
                # 同名定義の後勝ち・レイヤー優先順位・保留候補は既存登録を上書きしない
                self.assertEqual(rows(VALUES, bad + good), GOOD_RED)
                self.assertEqual(rows(VALUES, good + bad), [BLACK, BLACK])
                self.assertEqual(rows(VALUES, good + "@layer low{" + bad + "}"), GOOD_RED)
                self.assertEqual(rows(VALUES, good + held), GOOD_RED)
                self.assertEqual(rows(VALUES, bad + held), [BLACK, BLACK])
                # 構文誤りと補間空間指定は宣言無効（直前宣言維持）
                self.assertEqual(rows([
                    "color(--a)", "color(--a 1, 0)", "color(from red --a x g b)",
                    "color(from red --a alpha g b)", "color-mix(in --a, red, blue)",
                ], bad), [FALLBACK] * 5)
                # アルファ0/none・成分名・calc・color-mix・light-dark・相対色入力への波及
                self.assertEqual(rows([
                    "color(--a 1 0 0 / 0)", "color(--a 1 0 0 / none)",
                    "color(from red --a r g b / 0)", "color(from red --a calc(r * 0.5) g b / none)",
                    "color-mix(in srgb, color(--a 1), white)",
                    "light-dark(color(--a 1), white)", "light-dark(white, color(--a 1))",
                    "rgb(from color(--a 1) r g b)",
                ], bad), [BLACK, BLACK, BLACK, BLACK, "#808080", BLACK, "#ffffff", BLACK])
                # 継承・currentcolor・枠・背景への波及
                html = (
                    f"<style>{bad}div{{color:blue;color:color(--a 1)}}"
                    "p{border:1px solid currentcolor;background-color:white;"
                    "background-color:color(from currentcolor --a r g b)}</style>"
                    "<div><p>A</p></div>"
                )
                row, = [r for r in layout(html.encode(), 320) if r["text"].strip()]
                self.assertEqual((row["color"], row["background"]), (BLACK, BLACK))
                self.assertIn(BLACK, repr(row["borders"]))

        # 隔離と各上限の不変確認
        self.assertEqual((ICC_URL_LIMIT, ICC_BYTE_LIMIT, ICC_RULE_LIMIT, ICC_TAG_LIMIT),
                         (32768, 24576, 16, 128))
        with patch("socket.getaddrinfo") as dns, patch("socket.socket.connect") as connect:
            ext = '@color-profile --a { src: url("https://example.test/spectral.icc"); }'
            self.assertEqual(rows(VALUES, ext), [BLACK, BLACK])
            self.assertEqual(rows(VALUES, named(v5_spectral(b"xxxx"))), [BLACK, BLACK])
            dns.assert_not_called()
            connect.assert_not_called()


if __name__ == "__main__":
    unittest.main()
