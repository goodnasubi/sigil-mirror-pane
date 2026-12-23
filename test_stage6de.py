"""段6de　内在寸法の min-width / max-width と aspect-ratio の高さ、grid の stretch でない揃えでの通常の長さの
min-width / max-width。"""

import unittest

from kagami import supports_matches
from test_stage6ck import outer, spots
from test_stage6cv import block

TEXT = "hello world foo"   # 最長行 240px・最長の語 96px（枠線 2px×2 で外寸 244px・100px）
LONG = "hello world foo bar baz"
COLUMN = "display:flex;flex-direction:column;width:300px"
ALIGNS = ("start", "center", "end")


def boxed(css, text=TEXT, cont=""):
    return f'<div style="{cont}"><div style="border:2px solid;{css}">{text}</div></div><p>x</p>'


def grid(css, align="start", text=LONG, columns=""):
    # 段6dp: 暗黙の auto 列は指定幅・min-width に合わせて広がるため、セル（300px）からのはみ出しを調べる試験では列幅を固定する。
    return boxed(css, text, f"display:grid;justify-items:{align};width:300px;{columns or 'grid-template-columns:300px'}")


class AspectRatioMinWidthTests(unittest.TestCase):
    CONTEXTS = ("", COLUMN, "display:flex;width:300px", "display:grid;width:300px;justify-items:start",
                "display:inline-block")
    PAIRS = (("min-width:max-content", "min-width:240px", 244, 124),
             ("min-width:min-content", "min-width:96px", 100, 64),    # 内容（3 行）が比率の高さより高い
             ("min-width:fit-content", "min-width:240px", 244, 124),
             ("min-width:fit-content(100px)", "min-width:100px", 104, 64),
             ("min-width:fit-content(calc(50px + 50px))", "min-width:100px", 104, 64))

    def test_height_follows_the_widened_width(self):
        for ctx in self.CONTEXTS:
            for keyword, px, width, height in self.PAIRS:
                with self.subTest(ctx=ctx, keyword=keyword):
                    css = "width:50px;aspect-ratio:2;"
                    wide = outer(boxed(css + keyword, cont=ctx))
                    self.assertEqual(wide, outer(boxed(css + px, cont=ctx)))
                    self.assertEqual(wide, [0, 0, width, height])

    def test_other_width_forms(self):
        for width in ("5em", "10%", "30px"):
            for keyword, px in (("min-width:max-content", "min-width:240px"), ("min-width:min-content", "min-width:96px")):
                with self.subTest(width=width, keyword=keyword):
                    css = f"width:{width};aspect-ratio:2;"
                    self.assertEqual(outer(boxed(css + keyword, cont=COLUMN)), outer(boxed(css + px, cont=COLUMN)))

    def test_max_width_also_matches(self):
        for ctx in self.CONTEXTS:
            for keyword, px in (("max-width:max-content", "max-width:240px"), ("max-width:min-content", "max-width:96px"),
                                ("max-width:fit-content(100px)", "max-width:100px")):
                with self.subTest(ctx=ctx, keyword=keyword):
                    css = "width:400px;aspect-ratio:2;"
                    self.assertEqual(outer(boxed(css + keyword, cont=ctx)), outer(boxed(css + px, cont=ctx)))

    def test_both_bounds_and_border_box(self):
        css = "width:50px;aspect-ratio:2;min-width:max-content;max-width:min-content"   # min-width が勝つ
        self.assertEqual(outer(boxed(css)), outer(boxed("width:50px;aspect-ratio:2;min-width:240px;max-width:96px")))
        # border-box: 内在寸法は枠線と padding を含む外寸（内容 240px + padding・枠線 16px）。比率は外寸に掛かる。
        for ctx in ("", COLUMN):
            border_box = "box-sizing:border-box;padding:6px;width:50px;aspect-ratio:2;"
            with self.subTest(ctx=ctx):
                self.assertEqual(outer(boxed(border_box + "min-width:max-content", cont=ctx)),
                                 outer(boxed(border_box + "min-width:256px", cont=ctx)))
                self.assertEqual(outer(boxed(border_box + "min-width:max-content", cont=ctx))[3], 128)

    def test_unchanged_paths(self):
        # width が内在寸法・auto・px のみ、height 明示、px の上下限は従来どおり。
        self.assertEqual(outer(boxed("width:max-content;aspect-ratio:2", cont=COLUMN)), [0, 0, 244, 124])
        self.assertEqual(outer(boxed("width:100px;aspect-ratio:2;min-width:50px")), [0, 0, 104, 64])
        self.assertEqual(outer(boxed("width:50px;min-width:max-content;aspect-ratio:2;height:100px")), [0, 0, 244, 104])
        self.assertEqual(outer(boxed("width:50px;aspect-ratio:2")), [0, 0, 54, 104])   # 内容（折り返して 5 行）の方が高い


class GridAlignedBoundsTests(unittest.TestCase):
    def test_max_width_matches_width_and_position(self):
        columns = ("", "grid-template-columns:200px")
        for align in ALIGNS:
            for track in columns:
                for bound, width in (("100px", "100px"), ("50%", "150px" if not track else "100px"), ("10em", "160px"),
                                     ("calc(10px + 10%)", "40px" if not track else "30px"), ("min-content", "96px")):
                    with self.subTest(align=align, track=track, bound=bound):
                        bounded = grid("max-width:" + bound, align, columns=track)
                        fixed = grid("width:" + width, align, columns=track)
                        self.assertEqual(outer(bounded), outer(fixed))
                        self.assertEqual(spots(bounded), spots(fixed))   # 配置幅・揃えの位置・折り返しが一致する

    def test_min_width_widens_and_overflows(self):
        self.assertEqual(outer(grid("min-width:400px", "start"))[::2], [0, 404])
        self.assertEqual(outer(grid("min-width:400px", "center"))[::2], [-52, 352])   # 上下限を適用した幅で揃える
        self.assertEqual(outer(grid("min-width:400px", "end"))[::2], [-104, 300])
        self.assertEqual(outer(grid("min-width:200px", "start", text="hi"))[2], 204)
        self.assertEqual(outer(grid("width:50px;min-width:100px", "start"))[2], 104)
        self.assertEqual(outer(grid("min-width:120%", "start"))[2], 364)

    def test_min_width_wins_and_alignment_uses_the_bounded_width(self):
        for align, left in (("start", 0), ("center", 98), ("end", 196)):
            with self.subTest(align=align):
                self.assertEqual(outer(grid("min-width:100px;max-width:50px", align))[::2], [left, left + 104])
                self.assertEqual(outer(grid("max-width:100px", align))[::2], [left, left + 104])

    def test_justify_self_and_border_box(self):
        self.assertEqual(outer(grid("justify-self:center;max-width:100px", "start"))[::2], [98, 202])
        self.assertEqual(outer(grid("justify-self:end;max-width:100px", "start"))[::2], [196, 300])
        for align in ALIGNS:
            rect = outer(grid("box-sizing:border-box;padding:5px;margin-left:0;max-width:100px", align))
            self.assertEqual(rect[2] - rect[0], 100)
            rect = outer(grid("box-sizing:border-box;padding:5px;min-width:400px", align))
            self.assertEqual(rect[2] - rect[0], 400)

    def test_agrees_with_the_intrinsic_bounds(self):
        for align in ALIGNS:
            for plain, keyword in (("max-width:96px", "max-width:min-content"), ("max-width:240px", "max-width:max-content"),
                                   ("min-width:400px;max-width:50px", "min-width:400px;max-width:min-content"),
                                   ("width:50px;min-width:240px", "width:50px;min-width:max-content")):
                with self.subTest(align=align, plain=plain):
                    self.assertEqual(outer(grid(plain, align, text=TEXT)), outer(grid(keyword, align, text=TEXT)))

    def test_negative_calc_upper_bound_acts_like_zero(self):
        for align in ALIGNS:
            for bound in ("calc(10px - 50%)", "0"):
                with self.subTest(align=align, bound=bound):
                    self.assertEqual(outer(grid("max-width:" + bound, align))[2] - outer(grid("max-width:" + bound, align))[0], 4)

    def test_cq_units(self):
        container = '<div style="container-type:inline-size;width:300px">%s</div>'
        for align in ALIGNS:
            with self.subTest(align=align):
                self.assertEqual(outer(container % grid("max-width:20cqw", align)), outer(container % grid("width:60px", align)))


class UnchangedPathTests(unittest.TestCase):
    def test_stretch_and_other_paths_keep_their_results(self):
        self.assertEqual(outer(boxed("max-width:100px", cont="display:grid;width:300px"))[2], 104)       # 段6dd の stretch
        self.assertEqual(outer(boxed("min-width:400px", cont="display:grid;width:300px"))[2], 404)
        self.assertEqual(outer(boxed("max-width:100px", cont=COLUMN))[2], 104)
        self.assertEqual(outer(boxed("max-width:100px", text=LONG, cont="display:flex;width:300px")), [0, 0, 104, 84])
        self.assertEqual(outer(block("max-width:100px")), [0, 0, 104, 64])

    def test_cross_axis_auto_margins_in_grid_stay_zero(self):
        self.assertEqual(outer(grid("margin:0 auto;max-width:100px", "start")), outer(grid("max-width:100px", "start")))
        self.assertEqual(outer(grid("margin:0 auto;max-width:100px", "center")), outer(grid("max-width:100px", "center")))

    def test_grid_tracks_and_table_parts_stay_out_of_scope(self):
        def second_column(css):
            html = (f'<div style="display:grid;grid-template-columns:auto auto;width:300px">'
                    f'<div style="border:2px solid;{css}">A1 {TEXT}</div><div style="border:2px solid">B1</div></div><p>x</p>')
            return next(x for text, x, _ in spots(html) if text == "B1")

        # 段6dp: 内在寸法キーワードの width は列トラックへ数えない（従来どおり）。px の width は数える（期待値の差し替え。266 → 184）。
        self.assertEqual(second_column("width:min-content"), second_column(""))
        self.assertEqual(second_column("width:96px"), 184)
        self.assertEqual(second_column("max-width:min-content"), second_column(""))   # 段6dp: キーワードは数えない（従来どおり）
        self.assertEqual(second_column("max-width:96px"), 184)   # 段6dp: px の max-width は数える（期待値の差し替え。266 → 184）
        table = '<table style="{}"><tr><td style="border:2px solid">hello world foo</td></tr></table>'
        # 段6du: 表要素自体の width の内在寸法は対応した（期待値の差し替え。test_stage6du.py で固定）。
        self.assertNotEqual(outer(table.format("width:min-content")), outer(table.format("")))
        # 段6dw: 表自身の max-width:fit-content(<長さ>) は対応した（期待値の差し替え。test_stage6dw.py で固定）。
        self.assertNotEqual(outer(table.format("max-width:fit-content(40px)")), outer(table.format("")))
        for css in ("min-width:max-content",):
            with self.subTest(css=css):
                self.assertEqual(outer(table.format(css)), outer(table.format("")))


class SupportsTests(unittest.TestCase):
    def test_supports_follows(self):
        for declaration in ("min-width:max-content", "max-width:min-content", "min-width:fit-content(calc(10px + 5%))",
                            "max-width:20cqw", "aspect-ratio:2"):
            self.assertTrue(supports_matches(f"({declaration})"), declaration)
        for declaration in ("min-width:fit-content(-1px)", "max-width:10cqz", "min-width:max-content max-content"):
            self.assertFalse(supports_matches(f"({declaration})"), declaration)

    def test_invalid_declarations_keep_the_previous_one(self):
        for align in ALIGNS:
            with self.subTest(align=align):
                self.assertEqual(outer(grid("max-width:100px;max-width:-1px", align))[::2], outer(grid("max-width:100px", align))[::2])
                self.assertEqual(outer(grid("min-width:400px;min-width:10cqz", align))[::2],
                                 outer(grid("min-width:400px", align))[::2])
        self.assertEqual(outer(boxed("width:50px;aspect-ratio:2;min-width:fit-content(-1px)")), [0, 0, 54, 104])


if __name__ == "__main__":
    unittest.main()
