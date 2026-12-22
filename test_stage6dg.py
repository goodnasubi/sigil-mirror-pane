"""段6dg　行方向 flex の shrink 時の min-width の下限、grid の引数なし fit-content の min-content の下限。"""

import unittest

from kagami import supports_matches
from test_stage6ck import outer, spots
from test_stage6cv import block

TEXT = "hello world foo"   # 最長行 240px・最長の語 96px（枠線 2px×2 で外寸 244px・100px）
ROW = "display:flex;width:300px"
COLUMN = "display:flex;flex-direction:column;width:300px;height:300px"
ALIGNS = ("start", "center", "end")


def row(items, ctx=ROW):
    return f'<div style="{ctx}">' + "".join(f'<div style="border:2px solid;{css}">{text}</div>' for css, text in items) + "</div><p>x</p>"


def one(css, text="x", ctx=ROW):
    return row([(css, text)], ctx)


def boxes(html):
    return [(text, x) for text, x, _ in spots(html) if text not in ("x",)]


def cell(css, track, align="start", text=TEXT):
    return (f'<div style="display:grid;justify-items:{align};grid-template-columns:{track}px;width:300px">'
            f'<div style="border:2px solid;{css}">{text}</div></div><p>x</p>')


class FlexMinWidthTests(unittest.TestCase):
    def test_min_width_stops_the_shrinking(self):
        self.assertEqual(outer(one("width:400px;min-width:350px")), [0, 0, 354, 24])   # コンテナ 300px を超えてはみ出す
        self.assertEqual(outer(one("flex-basis:400px;min-width:350px")), [0, 0, 354, 24])
        self.assertEqual(outer(one("width:400px;min-width:350px;flex-shrink:1")), [0, 0, 354, 24])
        self.assertEqual(outer(one("width:400px")), [0, 0, 300, 24])   # 下限がなければ従来どおりコンテナ幅まで縮む

    def test_px_equivalence_of_other_units_and_keywords(self):
        for bound, px in (("350px", "350px"), ("30em", "480px"), ("calc(300px + 50px)", "350px"),
                          ("120%", "360px")):
            with self.subTest(bound=bound):
                self.assertEqual(outer(one(f"width:600px;min-width:{bound}")), outer(one(f"width:600px;min-width:{px}")))
        self.assertEqual(outer(one(f"width:600px;min-width:max-content", TEXT * 2)),
                         outer(one(f"width:600px;min-width:480px", TEXT * 2)))
        self.assertEqual(outer(one("width:600px;min-width:max-content", TEXT))[2], 300)   # 内容が狭いならコンテナ幅まで縮む

    def test_min_beats_max_and_border_box(self):
        self.assertEqual(outer(one("width:400px;min-width:350px;max-width:320px"))[2], 354)
        self.assertEqual(outer(one("width:400px;min-width:350px;box-sizing:border-box;padding:6px"))[2], 350)   # 外寸
        self.assertEqual(outer(one("width:400px;min-width:max-content;box-sizing:border-box;padding:6px", TEXT * 2))[2], 496)

    def test_several_items_share_the_rest(self):
        # 縮み量は縮みの重みで配り、下限に当たったアイテムは固定して残りを再配分する。
        html = row([("width:200px;min-width:150px", "A"), ("width:200px", "B")])
        self.assertEqual(outer(html)[2], 154)
        self.assertEqual(boxes(html), [("A", 2), ("B", 156)])
        html = row([("width:400px;min-width:350px", "A"), ("width:100px", "B")])
        self.assertEqual(outer(html)[2], 354)
        self.assertEqual(boxes(html)[1][1] > 354, True)   # 残りのアイテムはその右に並ぶ

    def test_flex_shrink_zero_wrap_and_column_stay_as_before(self):
        self.assertEqual(outer(one("width:400px;min-width:350px", ctx=ROW + ";flex-wrap:wrap"))[2], 354)
        self.assertEqual(outer(one("width:100px;min-width:50px"))[2], 104)
        # 列方向 flex は主軸（縦）を縮めない（高さは内容か height）ので、min-height は従来どおり下限として働く。
        self.assertEqual(outer(one("height:400px;min-height:350px", ctx=COLUMN)), [0, 0, 300, 404])
        self.assertEqual(outer(one("height:100px;min-height:350px", ctx=COLUMN)), [0, 0, 300, 354])


class FitContentFloorTests(unittest.TestCase):
    def test_tracks_narrower_wider_and_between(self):
        for track, width in ((60, 100), (96, 100), (150, 150), (240, 240), (250, 244), (400, 244)):
            with self.subTest(track=track):
                self.assertEqual(outer(cell("width:fit-content", track))[2], width)

    def test_alignment_uses_the_bounded_width(self):
        self.assertEqual(outer(cell("width:fit-content", 60, "center"))[::2], [-20, 80])
        self.assertEqual(outer(cell("width:fit-content", 60, "end"))[::2], [-40, 60])
        self.assertEqual(outer(cell("width:fit-content", 150, "center"))[::2], [0, 150])

    def test_min_width_max_width_and_border_box(self):
        self.assertEqual(outer(cell("width:fit-content;min-width:200px", 60))[2], 204)   # min が勝つ
        self.assertEqual(outer(cell("width:fit-content;max-width:80px", 60))[2], 84)    # max は min-content より小さくできる
        self.assertEqual(outer(cell("box-sizing:border-box;padding:5px;width:fit-content", 60))[2], 110)
        self.assertEqual(outer(cell("box-sizing:border-box;padding:5px;width:fit-content", 150))[2], 150)

    def test_other_keywords_keep_their_results(self):
        for css, width in (("width:fit-content(100px)", 104), ("width:max-content", 244), ("width:min-content", 100)):
            for track in (60, 150, 400):
                with self.subTest(css=css, track=track):
                    self.assertEqual(outer(cell(css, track))[2], width)

    def test_geometry_matches(self):
        html = cell("width:fit-content", 60)
        self.assertEqual([text.strip() for text, _, _ in spots(html) if text != "x"], ["hello", "world", "foo"])


class UnchangedPathTests(unittest.TestCase):
    def test_earlier_stages_keep_their_results(self):
        grid = '<div style="display:grid;justify-items:start;width:300px"><div style="border:2px solid;{}">x</div></div><p>x</p>'
        self.assertEqual(outer(grid.format("width:400px"))[::2], [0, 404])                 # 段6df
        self.assertEqual(outer(grid.format("width:400px;max-width:350px"))[::2], [0, 354])   # 段6de
        self.assertEqual(outer(one("width:50px;aspect-ratio:2;flex-grow:1")), [0, 0, 300, 152])   # 段6df の比率
        self.assertEqual(outer(one("width:50px;aspect-ratio:2")), [0, 0, 54, 29])
        self.assertEqual(outer(block("max-width:100px")), [0, 0, 104, 64])

    def test_stretch_and_auto_margins_stay(self):
        stretch = '<div style="display:grid;width:300px"><div style="border:2px solid;{}">x</div></div><p>x</p>'
        self.assertEqual(outer(stretch.format("max-width:100px"))[2], 104)
        self.assertEqual(outer(stretch.format("min-width:400px"))[2], 404)
        self.assertEqual(outer(one("width:400px;margin:0 auto", ctx=ROW + ";")), outer(one("width:400px;margin:0 auto")))

    def test_out_of_scope_stays_out(self):
        # 負の位置の折り返し・safe 揃え・grid のトラック寸法・表・セルは対象外のまま。
        html = cell("width:max-content", 60, "center", "hello world foo bar baz qux quux corge grault garply")
        # 段6di: 負の位置の文字行も正の位置と同じ折り返しになった（期待値の差し替え。2 行以上に割れる → 1 行）。
        self.assertEqual(len([1 for text, _, _ in spots(html) if text != "x"]), 1)
        self.assertEqual(outer(cell("width:400px", 60, "safe center"))[::2], outer(cell("width:400px", 60, "start"))[::2])

        def second_column(css):
            page = (f'<div style="display:grid;grid-template-columns:auto auto;width:300px">'
                    f'<div style="border:2px solid;{css}">A1 {TEXT}</div><div style="border:2px solid">B1</div></div><p>x</p>')
            return next(x for text, x, _ in spots(page) if text == "B1")

        # 段6dp: 内在寸法キーワードの width は列トラックへ数えない（従来どおり）。px の width は数える（期待値の差し替え。266 → 184）。
        self.assertEqual(second_column("width:min-content"), second_column(""))
        self.assertEqual(second_column("width:96px"), 184)
        table = '<table style="{}"><tr><td style="border:2px solid">hello world foo</td></tr></table>'
        # 段6du: 表要素自体の width の内在寸法は対応した（期待値の差し替え。test_stage6du.py で固定）。
        self.assertNotEqual(outer(table.format("width:min-content")), outer(table.format("")))
        for css in ("min-width:max-content",):
            with self.subTest(css=css):
                self.assertEqual(outer(table.format(css)), outer(table.format("")))


class SupportsTests(unittest.TestCase):
    def test_supports_follows(self):
        for declaration in ("min-width:350px", "min-width:max-content", "width:fit-content", "flex-shrink:1"):
            self.assertTrue(supports_matches(f"({declaration})"), declaration)
        for declaration in ("min-width:-1px", "width:fit-content fit-content", "flex-shrink:-1"):
            self.assertFalse(supports_matches(f"({declaration})"), declaration)

    def test_invalid_declarations_keep_the_previous_one(self):
        self.assertEqual(outer(one("width:400px;min-width:350px;min-width:-1px")), outer(one("width:400px;min-width:350px")))
        self.assertEqual(outer(cell("width:fit-content;width:-1px", 60)), outer(cell("width:fit-content", 60)))


if __name__ == "__main__":
    unittest.main()
