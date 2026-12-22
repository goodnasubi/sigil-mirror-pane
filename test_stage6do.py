"""段6do　flex/grid align-items・align-self の交差軸はみ出し配置（unsafe は終端・中央へ、safe は始端へ）。"""

import unittest

from kagami import supports_matches
from test_stage6ck import outer, rows, spots
from test_stage6dj import LONG, lines

OVER = "height:100px;width:50px"


def flex(container, css=OVER):
    return f'<div style="display:flex;width:300px;height:50px;{container}"><div style="border:2px solid;{css}">x</div></div><p>z</p>'


def grid(container, css=OVER):
    return (f'<div style="display:grid;width:300px;height:50px;grid-template-rows:50px;{container}">'
            f'<div style="border:2px solid;{css}">x</div></div><p>z</p>')


def top(html):
    return outer(html)[1]


class FlexOverflowTests(unittest.TestCase):
    def test_align_items_overflow(self):
        # 外寸104px・コンテナ高さ50px。修飾なし・unsafe は終端/中央へはみ出し、safe は始端へ寄る。
        for value, expect in (("flex-start", 0), ("start", 0), ("safe flex-end", 0), ("safe center", 0),
                              ("flex-end", -54), ("end", -54), ("self-end", -54), ("unsafe flex-end", -54),
                              ("center", -27), ("unsafe center", -27), ("stretch", 0), ("baseline", 0)):
            with self.subTest(value=value):
                self.assertEqual(top(flex(f"align-items:{value}")), expect)

    def test_align_self_overflow(self):
        for value, expect in (("flex-end", -54), ("center", -27), ("safe flex-end", 0), ("safe center", 0)):
            with self.subTest(value=value):
                self.assertEqual(top(flex("", f"{OVER};align-self:{value}")), expect)

    def test_fits_unchanged(self):
        for value, expect in (("flex-start", 0), ("flex-end", 26), ("safe flex-end", 26), ("unsafe flex-end", 26),
                              ("center", 13), ("safe center", 13)):
            with self.subTest(value=value):
                self.assertEqual(top(flex(f"align-items:{value}", "height:20px;width:50px")), expect)

    def test_exact_fit_does_not_move(self):
        for value in ("flex-end", "center", "safe flex-end", "safe center"):
            with self.subTest(value=value):
                self.assertEqual(top(flex(f"align-items:{value}", "height:46px;width:50px")), 0)


class GridOverflowTests(unittest.TestCase):
    def test_align_items_overflow(self):
        for value, expect in (("start", 0), ("safe end", 0), ("safe center", 0),
                              ("end", -54), ("flex-end", -54), ("unsafe end", -54),
                              ("center", -27), ("unsafe center", -27)):
            with self.subTest(value=value):
                self.assertEqual(top(grid(f"align-items:{value}")), expect)

    def test_align_self_overflow(self):
        for value, expect in (("end", -54), ("center", -27), ("safe end", 0), ("safe center", 0)):
            with self.subTest(value=value):
                self.assertEqual(top(grid("", f"{OVER};align-self:{value}")), expect)

    def test_fits_unchanged(self):
        for value, expect in (("start", 0), ("end", 26), ("safe end", 26), ("center", 13), ("safe center", 13)):
            with self.subTest(value=value):
                self.assertEqual(top(grid(f"align-items:{value}", "height:20px;width:50px")), expect)


class MultiItemTests(unittest.TestCase):
    def test_mixed_heights_move_by_their_own_size(self):
        items = ('<div style="border:2px solid;height:100px;width:50px">A</div>'
                 '<div style="border:2px solid;height:20px;width:50px">B</div>')
        for value, expect in (("flex-end", [-54, 26]), ("center", [-27, 13]), ("safe flex-end", [0, 26])):
            with self.subTest(value=value):
                html = f'<div style="display:flex;width:300px;height:50px;align-items:{value}">{items}</div><p>z</p>'
                borders = {}
                from test_stage6ck import rows
                for row in rows(html):
                    if row["text"] in ("A", "B"):
                        borders[row["text"]] = row["borders"][0][1]
                self.assertEqual([borders["A"], borders["B"]], expect)


class EquivalenceTests(unittest.TestCase):
    def test_px_equivalence(self):
        for css in ("height:100px;width:50px", "min-height:100px;width:50px",
                    "height:6.25em;max-height:100px;width:50px"):
            for value, expect in (("flex-end", -54), ("center", -27), ("safe flex-end", 0)):
                with self.subTest(css=css, value=value):
                    self.assertEqual(top(flex(f"align-items:{value}", css)), expect)

    def test_text_wrapping_and_width_do_not_depend_on_position(self):
        def view(value):
            html = flex(f"align-items:{value}", "height:100px;width:120px").replace(
                ">x</div></div>", f">{LONG}</div></div>", 1)
            return lines(html), outer(html)[2]
        base = view("flex-start")
        for value in ("flex-end", "center", "safe flex-end"):
            with self.subTest(value=value):
                self.assertEqual(view(value)[1], base[1])
                self.assertEqual(len(view(value)[0]), len(base[0]))


class SupportsTests(unittest.TestCase):
    def test_supports(self):
        self.assertTrue(supports_matches("(align-items: safe flex-end)"))
        self.assertTrue(supports_matches("(align-self: safe center)"))
        self.assertFalse(supports_matches("(align-items: safe bogus)"))

    def test_invalid_declaration_ignored(self):
        self.assertEqual(top(flex("align-items:safe flex-end;align-items:safe bogus")), 0)
        self.assertEqual(top(flex("align-items:flex-end;align-items:safe bogus")), -54)


class MinMaxHeightTests(unittest.TestCase):
    # 配置に使う確定高さにも min-height / max-height を適用する（height:104px と等価）。
    def test_flex_min_height_expands_placement_height(self):
        for value in ("flex-end", "center", "safe flex-end", "safe center"):
            with self.subTest(value=value):
                html = flex(f"min-height:104px;align-items:{value}")
                self.assertEqual(top(html), 0)

    def test_flex_max_height_shrinks_placement_height(self):
        for value, expect in (("flex-end", -54), ("center", -27), ("safe flex-end", 0)):
            with self.subTest(value=value):
                html = flex(f"max-height:50px;align-items:{value}").replace("height:50px", "height:200px", 1)
                self.assertEqual(top(html), expect)

    def test_flex_min_height_wins_over_max_height(self):
        self.assertEqual(top(flex("min-height:104px;max-height:60px;align-items:flex-end")), 0)

    def test_flex_min_height_beyond_item(self):
        html = flex("min-height:200px;align-items:flex-end", "height:20px;width:50px")
        self.assertEqual(top(html), 176)

    def test_grid_fr_track_uses_clamped_height(self):
        def grid_fr(container):
            return (f'<div style="display:grid;width:300px;{container};grid-template-rows:1fr;align-items:end">'
                    '<div style="border:2px solid;height:20px;width:50px">x</div></div><p>z</p>')
        self.assertEqual(top(grid_fr("height:50px;min-height:104px")), 80)
        self.assertEqual(top(grid_fr("height:200px;max-height:50px")), 26)

    def test_grid_fixed_track_alignment_unchanged_by_min_height(self):
        # 固定トラック内の配置はトラック高さ基準のまま（コンテナの min-height では広がらない）。
        self.assertEqual(top(grid("min-height:104px;align-items:end")), -54)


class ContentBoundHeightTests(unittest.TestCase):
    # 内容依存の上下限（min-height / max-height: fit-content()）を含む使用高さを配置にも反映する。
    # コンテナは内容高さ（外寸104px）まで広がる／縮むので、収まるアイテムははみ出さない。
    def test_flex_min_height_fit_content(self):
        for value in ("flex-end", "center", "safe flex-end", "safe center"):
            with self.subTest(value=value):
                self.assertEqual(top(flex(f"min-height:fit-content(100px);align-items:{value}")), 0)
        html = flex("", f"{OVER};align-self:flex-end").replace(
            "height:50px", "height:50px;min-height:fit-content(100px)", 1)
        self.assertEqual(top(html), 0)

    def test_flex_min_height_fit_content_wins_over_max_height(self):
        # close_boxes と同じ順序で、内容依存の下限は数値の max-height に勝つ。
        self.assertEqual(top(flex("min-height:fit-content(100px);max-height:60px;align-items:flex-end")), 0)

    def test_flex_max_height_fit_content_shrinks_placement_height(self):
        html = flex("max-height:fit-content(100px);align-items:flex-end",
                    "height:20px;width:50px").replace("height:50px", "height:200px", 1)
        self.assertEqual(top(html), 0)

    def test_flex_wrap_align_content_uses_content_bound_height(self):
        items = ('<div style="border:2px solid;height:100px;width:200px">A</div>'
                 '<div style="border:2px solid;height:100px;width:200px">B</div>')
        html = (f'<div style="display:flex;flex-wrap:wrap;width:300px;height:50px;'
                f'min-height:fit-content(100px);align-content:flex-end">{items}</div><p>z</p>')
        self.assertEqual(top(html), 0)

    def test_flex_column_justify_uses_content_bound_height(self):
        def column(container, css):
            return (f'<div style="display:flex;flex-direction:column;width:300px;{container};'
                    f'justify-content:flex-end"><div style="border:2px solid;{css}">x</div></div><p>z</p>')
        self.assertEqual(top(column("height:50px;min-height:fit-content(100px)", OVER)), 0)
        self.assertEqual(top(column("height:50px;flex-wrap:wrap;min-height:fit-content(100px)", OVER)), 0)
        self.assertEqual(top(column("height:200px;max-height:fit-content(100px)",
                                    "height:20px;width:50px")), 0)

    def test_grid_fr_track_uses_content_bound_height(self):
        def grid_fr(container, css=OVER):
            return (f'<div style="display:grid;width:300px;{container};grid-template-rows:1fr;align-items:end">'
                    f'<div style="border:2px solid;{css}">x</div></div><p>z</p>')
        self.assertEqual(top(grid_fr("height:50px;min-height:fit-content(100px)")), 0)
        self.assertEqual(top(grid_fr("height:200px;max-height:fit-content(100px)",
                                     "height:20px;width:50px")), 0)

    def test_grid_align_content_uses_content_bound_height(self):
        def grid_ac(container, rows, css=OVER):
            return (f'<div style="display:grid;width:300px;{container};grid-template-rows:{rows};'
                    f'align-content:end;align-items:end">'
                    f'<div style="border:2px solid;{css}">x</div></div><p>z</p>')
        # トラック合計104pxまでコンテナが広がるので、align-content:end でも上へはみ出さない。
        self.assertEqual(top(grid_ac("height:50px;min-height:fit-content(100px)", "104px")), 0)
        self.assertEqual(top(grid_ac("height:200px;max-height:fit-content(100px)", "50px",
                                     "height:20px;width:50px")), 26)

    def test_grid_fixed_track_alignment_unchanged_by_content_bound(self):
        # 固定トラック内の配置はトラック高さ基準のまま（数値の min-height と同じ）。
        self.assertEqual(top(grid("min-height:fit-content(100px);align-items:end")), -54)


class ColumnRatioWidthTests(unittest.TestCase):
    # 列方向で百分率 flex-basis × aspect-ratio から幅を求めるときも、基準は高さ側と同じく
    # min-height / max-height を適用した使用高さ（等価な height 指定と一致し、比率が崩れない）。
    def column(self, container, extra=""):
        return (f'<div style="display:flex;flex-direction:column;width:300px;{container};{extra}'
                'align-items:flex-start"><div style="flex:0 0 100%;aspect-ratio:1;'
                'border:2px solid">x</div></div><p>z</p>')

    def test_min_height_expands_ratio_width(self):
        self.assertEqual(outer(self.column("height:50px;min-height:100px")), [0, 0, 104, 104])
        self.assertEqual(outer(self.column("height:50px;min-height:100px")),
                         outer(self.column("height:100px")))

    def test_max_height_shrinks_ratio_width(self):
        self.assertEqual(outer(self.column("height:200px;max-height:100px")), [0, 0, 104, 104])

    def test_min_height_wins_over_max_height(self):
        self.assertEqual(outer(self.column("height:50px;min-height:100px;max-height:60px")),
                         [0, 0, 104, 104])

    def test_wrap_and_inline_flex_ratio_width(self):
        self.assertEqual(outer(self.column("height:50px;min-height:100px", "flex-wrap:wrap;")),
                         [0, 0, 104, 104])
        html = ('<div style="display:inline-flex;flex-direction:column;height:50px;min-height:100px;'
                'align-items:flex-start"><div style="flex:0 0 100%;aspect-ratio:1;'
                'border:2px solid">x</div></div><p>z</p>')
        self.assertEqual(outer(html), [0, 0, 104, 104])

    def test_pixel_basis_unchanged(self):
        html = self.column("height:50px;min-height:100px").replace("flex:0 0 100%", "flex:0 0 80px")
        self.assertEqual(outer(html), [0, 0, 84, 84])


class OutOfScopeTests(unittest.TestCase):
    def test_wrapping_flex_line_unchanged(self):
        # 折り返す flex は行の高さが最大アイテム高になるため、行内でははみ出さず現行どおり。
        for value in ("flex-end", "center", "safe flex-end", "safe center"):
            with self.subTest(value=value):
                html = (f'<div style="display:flex;flex-wrap:wrap;width:300px;height:50px;align-items:{value}">'
                        f'<div style="border:2px solid;{OVER}">x</div></div><p>z</p>')
                self.assertEqual(top(html), 0)

    def test_column_direction_cross_axis_unchanged(self):
        # 列方向の交差軸（横）はアイテム幅がコンテナ幅で抑えられる現行のまま。
        for value, expect in (("flex-start", 0), ("flex-end", 246), ("center", 123), ("safe flex-end", 246)):
            with self.subTest(value=value):
                html = (f'<div style="display:flex;flex-direction:column;width:300px;height:100px;'
                        f'align-items:{value}"><div style="border:2px solid;height:20px;width:50px">x</div>'
                        '</div><p>z</p>')
                self.assertEqual(outer(html)[0], expect)

    def test_grid_track_and_table_unchanged(self):
        html = ('<div style="display:grid;width:300px;grid-template-columns:1fr 2fr">'
                '<div style="border:2px solid">A</div><div style="border:2px solid">B</div></div><p>z</p>')
        self.assertEqual([x for text, x, _ in spots(html) if text in ("A", "B")], [2, 102])
        html = ('<table><tr><td style="border:2px solid">AAAAAAAA</td>'
                '<td style="border:2px solid">B</td></tr></table><p>z</p>')
        self.assertEqual([x for text, x, _ in spots(html) if text == "B"], [162])


class TopClipTests(unittest.TestCase):
    # 追補4: overflow:hidden / clip のコンテナでは、負の配置で上端より上へ出た
    # 文字・枠・背景も切り取る（コンテナは y=100〜150 に置く）。
    SPACER = '<div style="height:100px"></div>'

    def item(self, html):
        return next(r for r in rows(html) if r["text"] == "x")

    def sides(self, row):
        return [line[0] for line in row["borders"][0][4]]

    def test_flex_overflow_hidden_and_clip_clip_top(self):
        for value in ("hidden", "clip"):
            with self.subTest(value=value):
                html = self.SPACER + flex(f"overflow:{value};align-items:end",
                                           f"{OVER};background-color:red")
                row = self.item(html)
                self.assertTrue(row.get("clipped"))
                self.assertEqual(row["borders"][0][:4], [0, 100, 54, 150])
                self.assertEqual(self.sides(row), [1, 2, 3])  # 上枠は境界へ移さず消す
                self.assertEqual(row["fills"][0], [0, 100, 54, 150, "#ff0000"])
                self.assertEqual(spots(html)[-1], ("z", 0, 150))

    def test_grid_fixed_row_clips_top_and_bottom(self):
        row = self.item(self.SPACER + grid("overflow:hidden;align-items:end"))
        self.assertTrue(row.get("clipped"))
        self.assertEqual(row["borders"][0][:4], [0, 100, 54, 150])
        self.assertEqual(self.sides(row), [1, 2, 3])
        # 固定行では内容の高さがコンテナと等しくても、下端側も切り取る。
        row = self.item(self.SPACER + grid("overflow:clip;align-items:start"))
        self.assertFalse(row.get("clipped"))
        self.assertEqual(row["borders"][0][:4], [0, 100, 54, 150])
        self.assertEqual(self.sides(row), [0, 1, 3])

    def test_center_clips_both_ends(self):
        row = self.item(self.SPACER + flex("overflow:hidden;align-items:center"))
        self.assertTrue(row.get("clipped"))
        self.assertEqual(row["borders"][0][:4], [0, 100, 54, 150])
        self.assertEqual(self.sides(row), [1, 3])

    def test_text_inside_keeps_text_but_trims_border(self):
        # 文字はコンテナ内にあるが枠の上端だけが上へ出る場合は、文字は残し枠だけ切る。
        row = self.item(self.SPACER + flex(
            "overflow:hidden;align-items:end", "height:40px;width:50px;padding-top:60px"))
        self.assertFalse(row.get("clipped"))
        self.assertEqual(row["borders"][0][:4], [0, 100, 54, 150])
        self.assertEqual(self.sides(row), [1, 2, 3])

    def test_top_clip_caps_bottom_border_width(self):
        # 追補5: コンテナ高さ（4px）が下枠（8px）より小さいと、上端で切った
        # 矩形（y=100〜104）に対して下枠が上へ漏れるため、太さも残る高さへ切る。
        html = (self.SPACER + '<div style="display:flex;height:4px;overflow:hidden;'
                'align-items:end"><div style="height:100px;width:50px;'
                'border-bottom:8px solid">x</div></div><p>z</p>')
        row = self.item(html)
        self.assertEqual(row["borders"][0][:4], [0, 100, 50, 104])
        self.assertEqual(row["borders"][0][4], [[2, 4, "solid", "#000000"]])

    def test_padding_top_child_not_clipped(self):
        # 追補6: 上端クリップ境界はコンテンツ上端ではなく padding の外縁。
        # 親 y=100・padding-top:20px の padding 領域内に収まる子（文字 y=112）は消えない。
        html = (self.SPACER + '<div style="height:100px;padding-top:20px;overflow:hidden">'
                '<div style="position:relative;top:-10px;height:20px;width:50px;'
                'border:2px solid">x</div></div>')
        row = self.item(html)
        self.assertFalse(row.get("clipped"))
        self.assertEqual(row["y"] + row.get("dy", 0), 112)
        self.assertEqual(row["borders"][0][:4], [0, 110, 54, 134])
        self.assertEqual(self.sides(row), [0, 1, 2, 3])
        # 絶対配置でも top:0 の子は padding の外縁（y=100）から描かれ、消えない。
        html = (self.SPACER + '<div style="position:relative;height:100px;padding-top:20px;'
                'overflow:hidden"><div style="position:absolute;top:0;height:20px;width:50px;'
                'border:2px solid">x</div></div>')
        row = self.item(html)
        self.assertFalse(row.get("clipped"))
        self.assertEqual(row["borders"][0][:4], [0, 100, 54, 124])
        self.assertEqual(self.sides(row), [0, 1, 2, 3])

    def test_above_padding_outer_edge_still_clipped(self):
        # 追補6: padding の外縁（y=100）より上へ出た分は従来どおり切り取る。
        html = (self.SPACER + '<div style="height:100px;padding-top:20px;overflow:hidden">'
                '<div style="position:relative;top:-30px;height:20px;width:50px;'
                'border:2px solid">x</div></div>')
        row = self.item(html)
        self.assertTrue(row.get("clipped"))
        self.assertEqual(row["borders"][0][:4], [0, 100, 54, 114])
        self.assertEqual(self.sides(row), [1, 2, 3])

    def test_padding_bottom_child_not_clipped(self):
        # 追補7: 下端クリップ境界はコンテンツ下端ではなく padding の外縁。
        # 親 y=100・height:100px;padding-bottom:20px（外縁 y=220）内の子は消えない。
        html = (self.SPACER + '<div style="height:100px;padding-bottom:20px;overflow:hidden">'
                '<div style="position:relative;top:90px;height:20px;width:50px;'
                'border:2px solid">x</div></div>')
        row = self.item(html)
        self.assertFalse(row.get("clipped"))
        self.assertEqual(row["y"] + row.get("dy", 0), 192)
        self.assertEqual(row["borders"][0][:4], [0, 190, 54, 214])
        self.assertEqual(self.sides(row), [0, 1, 2, 3])
        # 絶対配置の子も padding 領域内（外縁 y=220）では消えない。
        html = (self.SPACER + '<div style="position:relative;height:100px;padding-bottom:20px;'
                'overflow:hidden"><div style="position:absolute;top:90px;height:20px;width:50px;'
                'border:2px solid">x</div></div>')
        row = self.item(html)
        self.assertFalse(row.get("clipped"))
        self.assertEqual(row["borders"][0][:4], [0, 190, 54, 214])
        self.assertEqual(self.sides(row), [0, 1, 2, 3])
        # 行内の箱（inline-block）も同じ境界を使う。
        html = (self.SPACER + '<div style="display:inline-block;width:200px;height:100px;'
                'padding-bottom:20px;overflow:hidden">'
                '<div style="position:relative;top:90px;height:20px;width:50px;'
                'border:2px solid">x</div></div>')
        row = self.item(html)
        self.assertFalse(row.get("clipped"))
        self.assertEqual(row["borders"][0][1:4], [190, 54, 214])
        self.assertEqual(self.sides(row), [0, 1, 2, 3])

    def test_below_padding_outer_edge_still_clipped(self):
        # 追補7: padding の外縁（y=220）より下へ出た分は従来どおり切り取る。
        html = (self.SPACER + '<div style="height:100px;padding-bottom:20px;overflow:hidden">'
                '<div style="position:relative;top:110px;height:20px;width:50px;'
                'border:2px solid">x</div></div>')
        row = self.item(html)
        self.assertTrue(row.get("clipped"))
        self.assertEqual(row["borders"][0][:4], [0, 210, 54, 220])
        self.assertEqual(self.sides(row), [0, 1, 3])

    def test_visible_and_fitting_unchanged(self):
        row = self.item(self.SPACER + flex("align-items:end"))
        self.assertFalse(row.get("clipped"))
        self.assertEqual(row["borders"][0][:4], [0, 46, 54, 150])
        self.assertEqual(self.sides(row), [0, 1, 2, 3])
        row = self.item(self.SPACER + flex("overflow:hidden;align-items:end",
                                           "height:20px;width:50px"))
        self.assertFalse(row.get("clipped"))
        self.assertEqual(row["borders"][0][:4], [0, 126, 54, 150])
        self.assertEqual(self.sides(row), [0, 1, 2, 3])


class StretchedHeightClipTests(unittest.TestCase):
    # 追補8: stretch・flex-grow で使用高さが伸びた後の高さで文字・装飾を切る
    # （伸びる前の内容高で切ると、枠内に収まる文字が非表示になる）。
    CHILD = '<div style="position:relative;top:50px;height:20px;background-color:red">HIDE</div>'
    ITEM = "min-height:0;overflow:hidden;border:2px solid"

    def cases(self):
        item = f'<div style="{self.ITEM}">{self.CHILD}</div>'
        return {
            "flex-stretch": f'<div style="display:flex;height:100px">{item}</div>',
            "grid-stretch": f'<div style="display:grid;grid-template-columns:300px;grid-template-rows:100px">{item}</div>',
            "column-grow": ('<div style="display:flex;flex-direction:column;height:100px">'
                            f'<div style="flex-grow:1;{self.ITEM}">{self.CHILD}</div></div>'),
        }

    def hide(self, html):
        return next(r for r in rows(html) if r["text"] == "HIDE")

    def test_text_inside_the_stretched_box_is_visible(self):
        for name, html in self.cases().items():
            with self.subTest(name=name):
                row = self.hide(html)
                self.assertFalse(row.get("clipped"))
                self.assertEqual(row["y"] + row.get("dy", 0), 52)
                self.assertEqual(row["borders"][0][:4][1::2], [0, 100])
                self.assertEqual(sorted(line[0] for line in row["borders"][0][4]), [0, 1, 2, 3])
                self.assertNotIn("_clips", row)

    def test_content_beyond_the_stretched_box_is_still_clipped(self):
        for name, html in self.cases().items():
            with self.subTest(name=name):
                html = html.replace("top:50px", "top:95px")
                row = self.hide(html)
                self.assertTrue(row.get("clipped"))
                self.assertEqual(max(f[3] for f in row["fills"]), 98)

    def test_not_stretched_box_keeps_the_content_height_clip(self):
        html = self.cases()["flex-stretch"].replace("display:flex;", "display:flex;align-items:flex-start;")
        row = self.hide(html)
        self.assertTrue(row.get("clipped"))
        self.assertEqual(row["borders"][0][:4][1::2], [0, 24])


class ReclipKeepsLaterStateTests(unittest.TestCase):
    # 追補8（再レビュー）: 切り直しは、クリップ後に付いた状態（相対配置の移動・コピー行識別子）を壊さない。
    ITEM = "min-height:0;overflow:hidden;border:2px solid"

    def test_relative_offset_of_the_stretched_item_is_not_duplicated(self):
        html = (f'<div style="display:flex;height:100px"><div style="position:relative;top:40px;{self.ITEM}">'
                '<div style="height:20px;background-color:red">c</div></div></div>')
        row = next(r for r in rows(html) if r["text"] == "c")
        self.assertEqual(row["fills"], [[2, 42, 18, 62, "#ff0000"]])   # 移動前の y=2〜22 には複製されない
        self.assertFalse(row.get("clipped"))

    def test_relative_offset_still_clips_at_the_moved_boundary(self):
        html = (f'<div style="display:flex;height:100px"><div style="position:relative;top:40px;{self.ITEM}">'
                '<div style="height:20px;background-color:red;position:relative;top:70px">c</div></div></div>')
        row = next(r for r in rows(html) if r["text"] == "c")
        self.assertTrue(all(f[3] <= 138 for f in row["fills"]))

    def test_copy_line_assigned_after_the_clip_is_kept(self):
        item = f'<div style="{self.ITEM}">{{}}</div>'
        stretched = f'<div style="display:flex;flex-direction:row-reverse;height:100px">{item.format("A")}{item.format("B")}</div>'
        top = stretched.replace("height:100px", "height:100px;align-items:flex-start")
        lines = lambda html: [(r["text"], r.get("copy_line")) for r in rows(html)]
        self.assertEqual(lines(stretched), lines(top))
        self.assertNotEqual(lines(stretched)[0][1], lines(stretched)[1][1])
        self.assertTrue(all(line is not None for _, line in lines(stretched)))


class ReclipTokenTests(unittest.TestCase):
    # 追補8（再レビュー）: 幅の指定（width / min-width / max-width）があっても切り直しが働く。
    def test_sized_stretched_items_are_visible(self):
        child = '<div style="position:relative;top:50px;height:20px">HIDE</div>'
        for size in ("width:100px", "min-width:100px", "max-width:100px", "width:50%", "width:max-content"):
            for container in ("display:flex;height:100px",
                              "display:grid;grid-template-columns:300px;grid-template-rows:100px"):
                with self.subTest(size=size, container=container):
                    html = (f'<div style="{container}"><div style="{size};min-height:0;overflow:hidden;'
                            f'border:2px solid">{child}</div></div>')
                    row = next(r for r in rows(html) if r["text"] == "HIDE")
                    self.assertFalse(row.get("clipped"))
                    self.assertEqual(row["y"] + row.get("dy", 0), 52)

    def test_sized_column_flex_grow_item_is_visible(self):
        child = '<div style="position:relative;top:50px;height:20px">HIDE</div>'
        html = ('<div style="display:flex;flex-direction:column;height:100px"><div style="flex-grow:1;width:100px;'
                f'min-height:0;overflow:hidden;border:2px solid">{child}</div></div>')
        self.assertFalse(next(r for r in rows(html) if r["text"] == "HIDE").get("clipped"))


class ReclipKeepsMaxHeightTests(unittest.TestCase):
    # 追補8（再レビュー）: 切り直しでもアイテムの max-height を超える内容は切る（枠は伸びる既存挙動のまま）。
    ITEM = "max-height:30px;min-height:0;overflow:hidden;border:2px solid"

    def cases(self, item=None):
        item = item or f'<div style="{self.ITEM}">A<br>B<br>C</div>'
        return {
            "flex": f'<div style="display:flex;height:100px">{item}</div>',
            "grid": f'<div style="display:grid;grid-template-columns:300px;grid-template-rows:100px">{item}</div>',
            "column-grow": ('<div style="display:flex;flex-direction:column;height:100px">'
                            f'{item.replace("max-height", "flex-grow:1;max-height")}</div>'),
        }

    def test_content_beyond_max_height_stays_clipped(self):
        for name, html in self.cases().items():
            with self.subTest(name=name):
                got = {r["text"]: r.get("clipped") for r in rows(html)}
                self.assertFalse(got["A"])
                self.assertTrue(got["B"])
                self.assertTrue(got["C"])
                self.assertEqual(next(r for r in rows(html) if r["text"] == "A")["borders"][0][:4][1::2], [0, 100])

    def test_content_within_max_height_but_beyond_natural_height_is_visible(self):
        child = '<div style="position:relative;top:50px;height:20px">HIDE</div>'
        item = f'<div style="max-height:80px;min-height:0;overflow:hidden;border:2px solid">{child}</div>'
        for name, html in self.cases(item).items():
            with self.subTest(name=name):
                row = next(r for r in rows(html) if r["text"] == "HIDE")
                self.assertFalse(row.get("clipped"))
        too_low = item.replace("max-height:80px", "max-height:60px")
        for name, html in self.cases(too_low).items():
            with self.subTest(name=name, case="beyond"):
                self.assertTrue(next(r for r in rows(html) if r["text"] == "HIDE").get("clipped"))


class ReclipNoDoubleDecorationTests(unittest.TestCase):
    # 追補8（再レビュー）: stretch で伸びた子の装飾を、復元した写しと二重に出さない。
    CHILD = '<div style="height:20px;border:2px solid red;background-color:#ff0000">c</div>'

    def cases(self):
        item = f'<div style="width:100px;min-height:0;overflow:hidden">{self.CHILD}</div>'
        return {
            "flex": f'<div style="display:flex;height:100px">{item}</div>',
            "grid": f'<div style="display:grid;grid-template-columns:300px;grid-template-rows:100px">{item}</div>',
            "column-grow": ('<div style="display:flex;flex-direction:column;height:100px">'
                            f'{item.replace("width:100px", "flex-grow:1;width:100px")}</div>'),
        }

    def test_the_child_border_and_fill_appear_once(self):
        for name, html in self.cases().items():
            with self.subTest(name=name):
                row = next(r for r in rows(html) if r["text"] == "c")
                self.assertEqual(len(row["borders"]), 1)
                self.assertEqual(len(row["fills"]), 1)

    def test_same_as_the_unclipped_item(self):
        # overflow:hidden を外した場合と、子の装飾の数・座標が一致する。
        for name, html in self.cases().items():
            with self.subTest(name=name):
                plain = html.replace("overflow:hidden", "overflow:visible")
                row = next(r for r in rows(html) if r["text"] == "c")
                base = next(r for r in rows(plain) if r["text"] == "c")
                self.assertEqual(row["borders"], base["borders"])
                self.assertEqual(row["fills"], base["fills"])


class ReclipTokenRatioTests(unittest.TestCase):
    # 追補8（再レビュー）: 列方向 flex で aspect-ratio を中立化する経路でも切り直しが働く。
    def test_column_flex_aspect_ratio_item_is_visible(self):
        child = '<div style="position:relative;top:50px;height:20px">HIDE</div>'
        for ratio in ("aspect-ratio:1", "aspect-ratio:2 / 1", "aspect-ratio:1;width:auto"):
            with self.subTest(ratio=ratio):
                html = ('<div style="display:flex;flex-direction:column;height:100px"><div style="flex-basis:20px;'
                        f'flex-grow:1;{ratio};min-height:0;overflow:hidden;border:2px solid">{child}</div></div>')
                row = next(r for r in rows(html) if r["text"] == "HIDE")
                self.assertFalse(row.get("clipped"))
                self.assertEqual(row["y"] + row.get("dy", 0), 52)


class ReclipKeepsOwnDecorationTests(unittest.TestCase):
    # 追補8（再レビュー）: アイテム自身の背景・枠線も、子と同時にあっても消えない（保存状態を行と共有しない）。
    def cases(self):
        item = ('<div style="width:100px;min-height:0;overflow:hidden;border:2px solid blue;background-color:blue">'
                '<div style="height:20px;border:2px solid red;background-color:red">c</div></div>')
        return {
            "flex": f'<div style="display:flex;height:100px">{item}</div>',
            "grid": f'<div style="display:grid;grid-template-columns:300px;grid-template-rows:100px">{item}</div>',
            "column-grow": ('<div style="display:flex;flex-direction:column;height:100px">'
                            f'{item.replace("width:100px", "flex-grow:1;width:100px")}</div>'),
        }

    def test_item_and_child_decorations_are_both_kept(self):
        for name, html in self.cases().items():
            with self.subTest(name=name):
                row = next(r for r in rows(html) if r["text"] == "c")
                colors = sorted(f[4] for f in row["fills"])
                self.assertEqual(colors, ["#0000ff", "#ff0000"])
                self.assertEqual(len(row["borders"]), 2)
                self.assertEqual(max(b[3] for b in row["borders"]), 100)

    def test_same_as_the_unclipped_item(self):
        for name, html in self.cases().items():
            with self.subTest(name=name):
                plain = html.replace("overflow:hidden", "overflow:visible")
                row = next(r for r in rows(html) if r["text"] == "c")
                base = next(r for r in rows(plain) if r["text"] == "c")
                self.assertEqual(sorted(row["fills"]), sorted(base["fills"]))
                self.assertEqual(sorted(row["borders"]), sorted(base["borders"]))


if __name__ == "__main__":
    unittest.main()
