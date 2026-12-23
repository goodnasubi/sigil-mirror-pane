"""段6dd　列方向 flex・grid の stretch での通常の長さの min-width / max-width と、
aspect-ratio と内在幅を持つ列方向 flex アイテムの併用。"""

import unittest

from kagami import supports_matches
from test_stage6ck import outer, rows, spots
from test_stage6cv import block

TEXT = "hello world foo"   # 最長行 240px・最長の語 96px（枠線 2px×2 で外寸 244px・100px）
STRETCH = ("display:flex;flex-direction:column", "display:flex;flex-direction:column;flex-wrap:wrap", "display:grid")
COLUMN = "display:flex;flex-direction:column"


def item(ctx, css, text=TEXT, cont="width:300px"):
    return f'<div style="{ctx};{cont}"><div style="border:2px solid;{css}">{text}</div></div><p>x</p>'


class StretchBoundsTests(unittest.TestCase):
    def test_max_width_matches_the_width(self):
        # コンテナ幅 300px・コンテナクエリの基準幅 300px。
        container = '<div style="container-type:inline-size;width:300px">%s</div>'
        for ctx in STRETCH:
            for bound, width in (("100px", "100px"), ("50%", "150px"), ("10em", "160px"), ("calc(10px + 10%)", "40px"),
                                 ("20cqw", "60px"), ("calc(50% - 20px)", "130px")):
                with self.subTest(ctx=ctx, bound=bound):
                    bounded = container % item(ctx, "max-width:" + bound)
                    fixed = container % item(ctx, "width:" + width)
                    self.assertEqual(outer(bounded), outer(fixed))
                    self.assertEqual(spots(bounded), spots(fixed))   # 配置幅と描画（折り返し）が一致する

    def test_min_width_widens_and_overflows(self):
        for ctx in STRETCH:
            with self.subTest(ctx=ctx):
                self.assertEqual(outer(item(ctx, "min-width:200px"))[2], 300)   # stretch 幅が下限以上ならそのまま
                self.assertEqual(outer(item(ctx, "min-width:400px"))[2], 404)   # コンテナ幅を超えるときははみ出す
                self.assertEqual(outer(item(ctx, "min-width:120%"))[2], 364)
                self.assertEqual(outer(item(ctx, "min-width:400px", cont="width:300px;height:120px"))[2], 404)

    def test_min_width_wins_over_max_width(self):
        for ctx in STRETCH:
            with self.subTest(ctx=ctx):
                self.assertEqual(outer(item(ctx, "min-width:400px;max-width:100px"))[2], 404)
                self.assertEqual(outer(item(ctx, "min-width:50px;max-width:100px"))[2], 104)
                self.assertEqual(outer(item(ctx, "min-width:150px;max-width:100px"))[2], 154)

    def test_border_box_is_an_outer_size(self):
        for ctx in STRETCH:
            for css in ("box-sizing:border-box;padding:5px;max-width:100px",
                        "box-sizing:border-box;padding:5px;margin-left:7px;max-width:100px"):
                with self.subTest(ctx=ctx, css=css):
                    rect = outer(item(ctx, css))
                    self.assertEqual(rect[2] - rect[0], 100)   # margin は外寸に含めない
            with self.subTest(ctx=ctx, rule="min-width"):
                rect = outer(item(ctx, "box-sizing:border-box;padding:5px;min-width:400px"))
                self.assertEqual(rect[2] - rect[0], 400)

    def test_agrees_with_the_intrinsic_bounds(self):
        for ctx in STRETCH:
            for plain, keyword in (("max-width:96px", "max-width:min-content"), ("max-width:240px", "max-width:max-content"),
                                   ("min-width:400px;max-width:50px", "min-width:400px;max-width:min-content")):
                with self.subTest(ctx=ctx, plain=plain):
                    self.assertEqual(outer(item(ctx, plain)), outer(item(ctx, keyword)))
            with self.subTest(ctx=ctx, rule="intrinsic min over plain max"):
                self.assertEqual(outer(item(ctx, "min-width:max-content;max-width:50px"))[2], 244)

    def test_negative_calc_upper_bound_acts_like_zero(self):
        # 解決後に負になる calc の max-width は max-width:0 と同じ（枠線の外寸が残り、0 にはならない）。
        for ctx in STRETCH:
            for bound in ("calc(10px - 50%)", "calc(1px - 5px)", "0"):
                with self.subTest(ctx=ctx, bound=bound):
                    self.assertEqual(outer(item(ctx, "max-width:" + bound)), outer(item(ctx, "max-width:0")))
                    self.assertEqual(outer(item(ctx, "max-width:" + bound))[2], 4)
            with self.subTest(ctx=ctx, rule="min-width wins"):
                self.assertEqual(outer(item(ctx, "max-width:calc(10px - 50%);min-width:50px"))[2], 54)

    def test_align_self_stretch(self):
        for ctx in (COLUMN + ";align-items:flex-start", "display:grid;justify-items:start"):
            with self.subTest(ctx=ctx):
                css = "align-self:stretch;max-width:100px" if "flex" in ctx else "justify-self:stretch;max-width:100px"
                self.assertEqual(outer(item(ctx, css))[2], 104)


class UnchangedPathTests(unittest.TestCase):
    def test_not_stretching_keeps_the_current_results(self):
        # 行方向 flex と、stretch でない揃えの列 flex は従来どおり上下限が効く。
        for ctx in ("display:flex", COLUMN + ";align-items:flex-start"):
            with self.subTest(ctx=ctx):
                self.assertEqual(outer(item(ctx, "max-width:100px")), [0, 0, 104, 64])
                self.assertEqual(outer(item(ctx, "min-width:200px")), [0, 0, 244, 24])
        # 段6de: grid の stretch でない揃えでも通常の長さの上下限が効くようになった（期待値の差し替え。test_stage6de.py で固定）。
        self.assertEqual(outer(item("display:grid;justify-items:start", "max-width:100px")), [0, 0, 104, 64])
        self.assertEqual(outer(item("display:grid;justify-items:start", "min-width:200px")), [0, 0, 244, 24])

    def test_cross_axis_auto_margins_use_the_content_width(self):
        self.assertEqual(outer(item(COLUMN, "margin:0 auto;max-width:100px")), [98, 0, 202, 64])
        self.assertEqual(outer(item(COLUMN, "margin:0 auto;min-width:200px")), [28, 0, 272, 24])
        self.assertEqual(outer(item(COLUMN, "margin:0 auto", text="hello")), [108, 0, 192, 24])

    def test_blocks_and_rows_are_unchanged(self):
        self.assertEqual(outer(block("max-width:100px")), [0, 0, 104, 64])
        self.assertEqual(outer(block("min-width:400px")), [0, 0, 320, 24])
        # 段6dg: 行方向 flex の min-width は shrink の下限になり、コンテナ幅を超えてもはみ出す（期待値の差し替え。300 → 404）。
        self.assertEqual(outer(item("display:flex", "min-width:400px")), [0, 0, 404, 24])

    def test_grid_tracks_and_table_parts_stay_out_of_scope(self):
        # grid のトラック寸法（auto・fr）へは内在幅を反映しない（px の width と同じく内容の自然な幅で決まる）。
        # 表・セルの内在幅は auto と同じ。
        def second_column(css):
            html = (f'<div style="display:grid;grid-template-columns:auto auto;width:300px">'
                    f'<div style="border:2px solid;{css}">A1 {TEXT}</div><div style="border:2px solid">B1</div></div><p>x</p>')
            return next(x for text, x, _ in spots(html) if text == "B1")

        # 段6dp: 内在寸法キーワードの width は列トラックへ数えない（従来どおり）。px の width は数える（期待値の差し替え。266 → 184）。
        self.assertEqual(second_column("width:min-content"), second_column(""))
        self.assertEqual(second_column("width:96px"), 184)
        self.assertEqual(second_column("width:max-content"), second_column(""))
        self.assertEqual(second_column("width:240px"), 256)
        table = '<table style="{}"><tr><td style="border:2px solid">hello world foo</td></tr></table>'
        # 段6du: 表要素自体の width の内在寸法は対応した（期待値の差し替え。test_stage6du.py で固定）。
        self.assertNotEqual(outer(table.format("width:min-content")), outer(table.format("")))
        # 段6dw: 表自身の max-width:fit-content(<長さ>) は対応した（期待値の差し替え。test_stage6dw.py で固定）。
        self.assertNotEqual(outer(table.format("max-width:fit-content(40px)")), outer(table.format("")))
        for css in ("min-width:max-content",):
            with self.subTest(css=css):
                self.assertEqual(outer(table.format(css)), outer(table.format("")))


class AspectRatioTests(unittest.TestCase):
    PAIRS = (("width:max-content", "width:240px"), ("width:fit-content", "width:240px"), ("width:min-content", "width:96px"),
             ("width:fit-content(100px)", "width:100px"), ("width:fit-content(500px)", "width:240px"))

    def test_width_follows_the_intrinsic_size_and_height_the_larger_of_ratio_and_content(self):
        for ctx in (COLUMN, COLUMN + ";flex-wrap:wrap"):
            for keyword, px in self.PAIRS:
                for extra in ("", ";flex-basis:100px", ";align-self:stretch", ";height:60px", ";align-self:center"):
                    with self.subTest(ctx=ctx, keyword=keyword, extra=extra):
                        css = ";aspect-ratio:2" + extra
                        self.assertEqual(outer(item(ctx, keyword + css)), outer(item(ctx, px + css)))
        # 比率の高さ（内在幅 ÷ 比率）が内容の高さより大きい／小さい。
        self.assertEqual(outer(item(COLUMN, "width:max-content;aspect-ratio:2")), [0, 0, 244, 124])
        self.assertEqual(outer(item(COLUMN, "width:min-content;aspect-ratio:2")), [0, 0, 100, 64])
        self.assertEqual(outer(item(COLUMN, "width:fit-content(100px);aspect-ratio:2")), [0, 0, 104, 64])
        self.assertEqual(outer(item(COLUMN, "width:max-content;aspect-ratio:2;height:100px")), [0, 0, 244, 104])

    def test_grown_height_with_a_basis(self):
        cont = "width:300px;height:300px"
        for keyword, px in self.PAIRS:
            for extra in (";flex-grow:1", ";flex-basis:100px", ";flex-basis:100px;flex-grow:1"):
                with self.subTest(keyword=keyword, extra=extra):
                    css = ";aspect-ratio:2" + extra
                    self.assertEqual(outer(item(COLUMN, keyword + css, cont=cont)), outer(item(COLUMN, px + css, cont=cont)))

    def test_inline_flex_measures_the_same_width(self):
        for keyword, px in self.PAIRS[:4]:
            with self.subTest(keyword=keyword):
                css = ";aspect-ratio:2;flex-basis:100px"
                ctx = "display:inline-flex;flex-direction:column"
                self.assertEqual(outer(item(ctx, keyword + css, cont="")), outer(item(ctx, px + css, cont="")))


class SupportsTests(unittest.TestCase):
    def test_supports_follows(self):
        for declaration in ("max-width:100px", "min-width:20cqw", "max-width:calc(10px + 10%)", "aspect-ratio:2", "width:min-content"):
            self.assertTrue(supports_matches(f"({declaration})"), declaration)
        for declaration in ("max-width:-1px", "min-width:10cqz", "max-width:fit-content(-1px)"):
            self.assertFalse(supports_matches(f"({declaration})"), declaration)

    def test_invalid_declarations_keep_the_previous_one(self):
        for ctx in STRETCH:
            with self.subTest(ctx=ctx):
                self.assertEqual(outer(item(ctx, "max-width:100px;max-width:-1px"))[2], 104)
                self.assertEqual(outer(item(ctx, "min-width:400px;min-width:10cqz"))[2], 404)


if __name__ == "__main__":
    unittest.main()
