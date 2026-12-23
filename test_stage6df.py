"""段6df　grid の指定幅がセル幅を超える箱の切り詰め解消、行方向 flex の grow / shrink 時の aspect-ratio の高さ。"""

import unittest

from kagami import supports_matches
from test_stage6ck import outer, spots
from test_stage6cv import block

TEXT = "hello world foo"   # 最長行 240px・最長の語 96px（枠線 2px×2 で外寸 244px・100px）
ALIGNS = ("start", "center", "end")
ROW = "display:flex;width:300px"


def boxed(css, text="x", cont=""):
    return f'<div style="{cont}"><div style="border:2px solid;{css}">{text}</div></div><p>x</p>'


def grid(css, align="start", text="x", columns=""):
    # 段6dp: 暗黙の auto 列は指定幅・min-width に合わせて広がるため、セル（300px）からのはみ出しを調べる試験では列幅を固定する。
    return boxed(css, text, f"display:grid;justify-items:{align};width:300px;{columns or 'grid-template-columns:300px'}")


class GridOverflowTests(unittest.TestCase):
    def test_specified_width_overflows_the_cell(self):
        for align, rect in (("start", [0, 404]), ("center", [-52, 352]), ("end", [-104, 300])):
            with self.subTest(align=align):
                self.assertEqual(outer(grid("width:400px", align))[::2], rect)

    def test_bounds_apply_after_the_specified_width(self):
        for align, rect in (("start", [0, 404]), ("center", [-52, 352]), ("end", [-104, 300])):
            with self.subTest(align=align):
                self.assertEqual(outer(grid("width:400px;min-width:350px", align))[::2], rect)   # 指定幅どおり
        self.assertEqual(outer(grid("width:400px;max-width:350px", "start"))[::2], [0, 354])
        self.assertEqual(outer(grid("width:400px;max-width:350px", "center"))[::2], [-27, 327])
        self.assertEqual(outer(grid("width:400px;min-width:500px;max-width:350px", "start"))[::2], [0, 504])   # min 優先
        self.assertEqual(outer(grid("width:100px;min-width:400px", "end"))[::2], [-104, 300])

    def test_other_units_and_intrinsic_widths(self):
        long = "hello world foo bar baz qux quux corge grault garply"
        cases = (("width:150%", 448), ("width:25em", 404), ("width:calc(100% + 100px)", 400),
                 ("width:max-content", 836), ("width:fit-content(500px)", 504))
        for css, width in cases:
            with self.subTest(css=css):
                self.assertEqual(outer(grid(css, "start", text=long))[2], width)
        self.assertEqual(outer(grid("width:max-content", "start", text=long)),
                         outer(grid("width:832px", "start", text=long)))
        container = '<div style="container-type:inline-size;width:300px">%s</div>'
        self.assertEqual(outer(container % grid("width:150cqw", "start"))[2], 454)

    def test_border_box_and_span(self):
        border_box = "box-sizing:border-box;padding:5px;width:400px"
        for align, rect in (("start", [0, 400]), ("center", [-50, 350]), ("end", [-100, 300])):
            with self.subTest(align=align):
                self.assertEqual(outer(grid(border_box, align))[::2], rect)
        # 複数トラックにまたがるセルを基準にする（セル幅 200px、% もそのセル幅が基準）。
        spanning = '<div style="display:grid;grid-template-columns:100px 100px 100px;justify-items:start;width:300px">' \
                   '<div style="border:2px solid;grid-column:1 / span 2;{}">x</div></div><p>x</p>'
        self.assertEqual(outer(spanning.format("width:250px"))[::2], [0, 254])
        self.assertEqual(outer(spanning.format("width:150%"))[::2], [0, 298])   # % の基準はセル幅から枠線を引いた内側
        self.assertEqual(outer(spanning.format("width:150px"))[::2], [0, 154])

    def test_justify_self_and_geometry_matches(self):
        self.assertEqual(outer(grid("width:400px;justify-self:end", "start"))[::2], [-104, 300])
        self.assertEqual(outer(grid("width:400px;justify-self:center", "start"))[::2], [-52, 352])
        fixed = grid("width:400px", "start")
        self.assertEqual(outer(fixed)[2], 404)
        self.assertEqual(outer(grid("width:400px", "stretch"))[::2], [0, 404])   # 幅指定の stretch も指定幅

    def test_content_width_still_stops_at_the_cell(self):
        long = "hello world foo bar baz qux quux corge grault garply"
        for align in ALIGNS:
            with self.subTest(align=align):
                self.assertEqual(outer(grid("", align, text=long))[::2][1] - outer(grid("", align, text=long))[::2][0], 300)
        self.assertEqual(outer(grid("width:50px", "end"))[::2], [246, 300])


class FlexRatioTests(unittest.TestCase):
    LONG = "hello world foo bar baz"

    def test_grow_and_shrink_use_the_placed_width(self):
        self.assertEqual(outer(boxed("width:50px;aspect-ratio:2;flex-grow:1", cont=ROW)), [0, 0, 300, 152])
        self.assertEqual(outer(boxed("width:400px;aspect-ratio:2", cont=ROW)), [0, 0, 300, 152])   # shrink
        self.assertEqual(outer(boxed("width:50px;aspect-ratio:2;flex:1", cont=ROW)), [0, 0, 300, 152])

    def test_px_bounds_none_and_intrinsic_agree(self):
        for bound_px, bound_kw, width, height in (("max-width:240px", "max-width:max-content", 244, 124),
                                                  ("max-width:96px", "max-width:min-content", 100, 64)):
            with self.subTest(bound=bound_px):
                css = "width:50px;aspect-ratio:2;flex-grow:1;"
                px = outer(boxed(css + bound_px, TEXT, ROW))
                self.assertEqual(px, outer(boxed(css + bound_kw, TEXT, ROW)))
                self.assertEqual(px, [0, 0, width, height])
        css = "width:50px;aspect-ratio:2;flex-grow:1"
        self.assertEqual(outer(boxed(css, TEXT, ROW)), [0, 0, 300, 152])   # 上下限なしも配置後の幅から求める
        # 同じ配置後幅なら、幅の指定の仕方によらず高さが一致する（px 等価）。
        for other in ("width:300px;aspect-ratio:2", "width:10px;flex-grow:1;aspect-ratio:2", "aspect-ratio:2;flex:1"):
            with self.subTest(other=other):
                self.assertEqual(outer(boxed(other, TEXT, ROW)), [0, 0, 300, 152])

    def test_min_height_max_height_border_box_and_content_height(self):
        self.assertEqual(outer(boxed("width:50px;aspect-ratio:2;flex-grow:1;min-height:300px", cont=ROW)), [0, 0, 300, 304])
        self.assertEqual(outer(boxed("width:50px;aspect-ratio:2;flex-grow:1;max-height:20px", cont=ROW)), [0, 0, 300, 24])
        self.assertEqual(outer(boxed("box-sizing:border-box;padding:6px;width:50px;aspect-ratio:2;flex-grow:1", cont=ROW)),
                         [0, 0, 300, 150])   # 外寸に比率を掛ける
        tall = " ".join(["word"] * 40)
        self.assertEqual(outer(boxed("width:50px;aspect-ratio:2;flex-grow:1", tall, ROW))[3] > 152, True)   # 内容の方が高い

    def test_margins_and_alignment(self):
        self.assertEqual(outer(boxed("width:50px;aspect-ratio:2;flex-grow:1;margin:5px", cont=ROW)), [5, 5, 295, 152])
        self.assertEqual(outer(boxed("width:50px;aspect-ratio:2;flex-grow:1;align-self:flex-start", cont=ROW)), [0, 0, 300, 152])

    def test_unchanged_paths(self):
        # grow / shrink のない行 flex・列 flex・ブロック・grid・inline-block は従来どおり。
        self.assertEqual(outer(boxed("width:50px;aspect-ratio:2", cont=ROW)), [0, 0, 54, 29])
        self.assertEqual(outer(boxed("width:50px;aspect-ratio:2", cont="display:flex;flex-direction:column;width:300px")), [0, 0, 54, 29])
        self.assertEqual(outer(boxed("width:50px;aspect-ratio:2")), [0, 0, 54, 29])
        self.assertEqual(outer(boxed("width:50px;aspect-ratio:2", cont="display:inline-block"))[3], 29)
        self.assertEqual(outer(boxed("width:50px;aspect-ratio:2", cont="display:grid;justify-items:start;width:300px")), [0, 0, 54, 29])
        self.assertEqual(outer(boxed("width:50px;aspect-ratio:2;position:absolute")), [0, 0, 54, 29])


class UnchangedPathTests(unittest.TestCase):
    def test_earlier_stages_keep_their_results(self):
        self.assertEqual(outer(boxed("max-width:100px", cont="display:grid;width:300px"))[2], 104)       # 段6dd の stretch
        self.assertEqual(outer(grid("max-width:100px", "center", text="hello world foo bar baz"))[::2], [98, 202])   # 段6de の非 stretch
        self.assertEqual(outer(grid("min-width:400px", "end"))[::2], [-104, 300])
        self.assertEqual(outer(boxed("width:50px;min-width:max-content;aspect-ratio:2", TEXT))[2:], [244, 124])
        self.assertEqual(outer(block("max-width:100px")), [0, 0, 104, 64])

    def test_cross_axis_auto_margins_in_grid_stay_zero(self):
        self.assertEqual(outer(grid("margin:0 auto;width:100px", "start")), outer(grid("width:100px", "start")))

    def test_out_of_scope_stays_out(self):
        # safe 揃え・grid のトラック寸法・表・セルは対象外のまま。
        self.assertEqual(outer(grid("width:400px", "safe center"))[::2], outer(grid("width:400px", "start"))[::2])   # 解釈しない（無効な値は無視）

        def second_column(css):
            html = (f'<div style="display:grid;grid-template-columns:auto auto;width:300px">'
                    f'<div style="border:2px solid;{css}">A1 {TEXT}</div><div style="border:2px solid">B1</div></div><p>x</p>')
            return next(x for text, x, _ in spots(html) if text == "B1")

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
        for declaration in ("width:max-content", "width:150%", "width:fit-content(500px)", "aspect-ratio:2", "flex-grow:1"):
            self.assertTrue(supports_matches(f"({declaration})"), declaration)
        for declaration in ("width:-1px", "flex-grow:-1", "width:max-content max-content"):
            self.assertFalse(supports_matches(f"({declaration})"), declaration)

    def test_invalid_declarations_keep_the_previous_one(self):
        for align in ALIGNS:
            with self.subTest(align=align):
                self.assertEqual(outer(grid("width:400px;width:-1px", align))[::2], outer(grid("width:400px", align))[::2])
        self.assertEqual(outer(boxed("width:50px;aspect-ratio:2;flex-grow:1;flex-grow:-1", cont=ROW)),
                         outer(boxed("width:50px;aspect-ratio:2;flex-grow:1", cont=ROW)))


if __name__ == "__main__":
    unittest.main()
