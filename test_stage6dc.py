"""段6dc　flex・grid アイテムの内在幅（width / min-width / max-width の min-content・max-content・fit-content と
fit-content(<長さ>)）と、高さの fit-content() への cq 単位の直接引数。"""

import unittest

from kagami import supports_matches
from test_stage6ck import outer, rows
from test_stage6cv import block

TEXT = "hello world foo"   # 最長行 240px・最長の語 96px（枠線 2px×2 で外寸 244px・100px）
CONTEXTS = ("display:flex", "display:flex;flex-direction:column", "display:flex;flex-wrap:wrap",
            "display:grid", "display:grid;grid-template-columns:300px")


FLEX_ROWS = ("display:flex", "display:flex;flex-wrap:wrap")


def item(ctx, css, text=TEXT, cont="width:320px"):
    return f'<div style="{ctx};{cont}"><div style="border:2px solid;{css}">{text}</div></div><p>x</p>'


def item_box(html, label):
    # ラベル（"A1" など）で始まる行の、そのアイテムの外寸 [左, 上, 右, 下]。
    for row in rows(html):
        if row["text"].strip().startswith(label):
            return list(row["borders"][-1][:4])
    raise AssertionError(label)


def pair(ctx, first, second, cont="width:320px"):
    cells = "".join(f'<div style="border:2px solid;{css}">{label} {TEXT}</div>'
                    for label, css in (("A1", first), ("B1", second)))
    return f'<div style="{ctx};{cont}">{cells}</div><p>x</p>'


class FlexGridKeywordTests(unittest.TestCase):
    def test_width_keywords_match_px(self):
        for ctx in CONTEXTS:
            for keyword, px in (("min-content", 96), ("max-content", 240), ("fit-content", 240)):
                with self.subTest(ctx=ctx, keyword=keyword):
                    self.assertEqual(outer(item(ctx, "width:" + keyword)), outer(item(ctx, f"width:{px}px")))

    def test_min_content_is_the_longest_word_and_wraps(self):
        for ctx in CONTEXTS:
            with self.subTest(ctx=ctx):
                self.assertEqual(outer(item(ctx, "width:min-content")), [0, 0, 100, 64])
                words = [r["text"].strip() for r in rows(item(ctx, "width:min-content")) if r["text"].strip() != "x"]
                self.assertEqual(words, ["hello", "world", "foo"])

    def test_fit_content_is_limited_by_the_available_width(self):
        # 利用できる幅: flex（行・列）はコンテナの内容幅、grid はアイテムが占めるセルの幅。
        for ctx, width in (("display:flex", 150), ("display:flex;flex-direction:column", 150),
                           ("display:grid", 150), ("display:grid;grid-template-columns:150px", 320)):
            with self.subTest(ctx=ctx):
                self.assertEqual(outer(item(ctx, "width:fit-content", cont=f"width:{width}px"))[2], 150)
        self.assertEqual(outer(item("display:grid;grid-template-columns:1fr 1fr", "width:fit-content"))[2], 160)
        self.assertEqual(outer(item("display:grid;grid-template-columns:300px", "width:fit-content"))[2], 244)

    def test_bounds(self):
        for ctx in CONTEXTS:
            for prefix, keyword, px in (("width:20px;min-width:", "min-content", 100),
                                        ("width:20px;min-width:", "max-content", 244),
                                        ("width:280px;max-width:", "max-content", 244),
                                        ("width:280px;max-width:", "min-content", 100),
                                        ("max-width:", "min-content", 100)):
                with self.subTest(ctx=ctx, prefix=prefix, keyword=keyword):
                    self.assertEqual(outer(item(ctx, prefix + keyword))[2], px)
            with self.subTest(ctx=ctx, rule="min-width wins"):
                self.assertEqual(outer(item(ctx, "min-width:max-content;max-width:min-content"))[2], 244)

    def test_border_box_is_an_outer_size(self):
        for ctx in CONTEXTS:
            css = "box-sizing:border-box;padding:8px;margin-left:5px;"
            for value in ("min-content", "max-content", "fit-content(140px)", "fit-content(calc(50% - 20px))"):
                if "%" in value and "300px" in ctx:
                    continue   # % の基準が grid ではセル（300px）、ブロックでは 320px になる
                with self.subTest(ctx=ctx, value=value):
                    flexed = outer(item(ctx, css + "width:" + value))
                    plain = outer(block("display:block;" + css + "width:" + value))
                    self.assertEqual(flexed[2] - flexed[0], plain[2] - plain[0])
            with self.subTest(ctx=ctx, value="px"):
                rect = outer(item(ctx, css + "width:140px"))
                self.assertEqual(rect[2] - rect[0], 140)


class FitContentLengthTests(unittest.TestCase):
    def test_lengths(self):
        for ctx in CONTEXTS:
            base = 300 if "300px" in ctx else 320   # % の基準: flex はコンテナの内容幅、grid はセルの幅
            for arg, px in (("100px", 100), ("140px", 140), ("6em", 96), ("calc(10px + 30px)", 40),
                            (f"calc(50% - 20px)", base // 2 - 20), ("30%", base * 3 // 10), ("500px", 240), ("0", 0)):
                with self.subTest(ctx=ctx, arg=arg):
                    content = min(240, max(96, px))
                    self.assertEqual(outer(item(ctx, f"width:fit-content({arg})"))[2], content + 4)

    def test_container_units(self):
        container = '<div style="container-type:size;width:300px;height:220px">%s</div>'
        for ctx in CONTEXTS:
            for unit, expected in (("cqw", 150), ("cqi", 150), ("cqh", 110), ("cqmin", 110), ("cqmax", 150)):
                with self.subTest(ctx=ctx, unit=unit):
                    html = container % item(ctx, f"width:fit-content(50{unit})", cont="width:300px")
                    self.assertEqual(outer(html)[2], max(96, expected) + 4)
            with self.subTest(ctx=ctx, rule="no container"):
                self.assertEqual(outer(item(ctx, "width:fit-content(50cqw)"))[2], 164)
                self.assertEqual(outer(item(ctx, "width:fit-content(50cqh)"))[2], 100)

    def test_invalid_declarations_keep_the_previous_one(self):
        for ctx in CONTEXTS:
            for bad in ("-1px", "calc(10% - 40px)", "calc(1px - 5px)", "10cqz", "-5cqw"):
                for base, prefix in (("", "width:"), ("width:20px;", "min-width:"), ("width:300px;", "max-width:")):
                    if prefix != "width:" and ctx not in FLEX_ROWS:
                        continue   # px の min-width / max-width が効くのは行方向の flex だけ（列方向・grid は現行維持）
                    with self.subTest(ctx=ctx, bad=bad, prefix=prefix):
                        css = base + prefix + "120px;" + prefix + f"fit-content({bad});padding:3px"
                        self.assertEqual(outer(item(ctx, css))[2], 130)


class PlacementTests(unittest.TestCase):
    def test_flex_basis_wins_like_px(self):
        for css in ("width:min-content;flex-basis:200px", "width:max-content;flex-basis:200px",
                    "width:fit-content(100px);flex-basis:200px"):
            with self.subTest(css=css):
                self.assertEqual(outer(item("display:flex", css)), outer(item("display:flex", "width:50px;flex-basis:200px")))

    def test_flex_shrink_in_a_narrow_container_matches_px(self):
        for width in (150, 230, 300):
            for keyword, px in (("max-content", 240), ("fit-content", 240)):
                with self.subTest(width=width, keyword=keyword):
                    kw = pair("display:flex", "width:" + keyword, "width:" + keyword, f"width:{width}px")
                    eq = pair("display:flex", f"width:{px}px", f"width:{px}px", f"width:{width}px")
                    self.assertEqual([item_box(kw, k) for k in ("A1", "B1")], [item_box(eq, k) for k in ("A1", "B1")])

    def test_flex_row_places_items_side_by_side(self):
        html = pair("display:flex", "width:min-content", "width:max-content")
        self.assertEqual(item_box(html, "A1"), [0, 0, 100, 64])
        self.assertEqual(item_box(html, "B1")[0], 100)
        self.assertEqual(item_box(html, "B1")[2], 320)   # B は 292px を要するが残り 220px に縮む

    def test_grid_tracks(self):
        # 固定トラックより内在幅が狭い（左寄せ）／広い（トラックで切る）。
        self.assertEqual(outer(item("display:grid;grid-template-columns:300px", "width:min-content"))[2], 100)
        # 段6df: 指定幅（max-content）はトラックを超えるときも切り詰めずはみ出す（期待値の差し替え。60 → 244）。
        self.assertEqual(outer(item("display:grid;grid-template-columns:60px", "width:max-content"))[2], 244)
        html = pair("display:grid;grid-template-columns:150px 150px", "width:fit-content", "width:fit-content(60px)")
        self.assertEqual(item_box(html, "A1")[0::2], [0, 150])
        self.assertEqual(item_box(html, "B1")[0::2], [150, 250])   # 下限は最長の語（100px）。60px には縮まない

    def test_column_cross_axis_bounds_apply_when_stretching(self):
        ctx = "display:flex;flex-direction:column"
        self.assertEqual(outer(item(ctx, "max-width:min-content"))[2], 100)
        self.assertEqual(outer(item(ctx, "min-width:max-content;width:10px"))[2], 244)
        self.assertEqual(outer(item(ctx, ""))[2], 320)

    def test_inline_containers_and_floats_measure_intrinsic_items(self):
        for ctx in ("display:inline-flex", "display:inline-grid", "display:flex;float:left", "display:grid;position:absolute"):
            for css, expected in (("width:min-content", 100), ("width:max-content", 244), ("width:fit-content(100px)", 104),
                                  ("min-width:max-content;width:10px", 244)):
                with self.subTest(ctx=ctx, css=css):
                    self.assertEqual(outer(item(ctx, css, cont=""))[2], expected)


class MeasuredPercentBoundsTests(unittest.TestCase):
    # 測定経路（inline-flex・inline-grid・浮動・絶対配置のコンテナ幅）では、% の上下限は px 指定の子と同じく数えない。
    def test_percent_bounds_do_not_collapse_the_item(self):
        for ctx in ("display:inline-flex", "display:inline-grid", "display:flex;float:left", "display:grid;position:absolute"):
            for keyword, px in (("max-content", "240px"), ("min-content", "96px")):
                for bound in ("max-width:50%", "max-width:calc(50%)", "min-width:10%"):
                    with self.subTest(ctx=ctx, keyword=keyword, bound=bound):
                        got = outer(item(ctx, f"width:{keyword};{bound}", cont=""))[2]
                        if "grid" in ctx and "max" in bound:
                            # grid では px の max-width は現行どおり効かないため px 等価とは比べず、潰れないことだけを固定する
                            # （内在寸法を持つアイテムでは配置時に包含幅基準で効く）。
                            self.assertGreater(got, 50)
                        else:
                            self.assertEqual(got, outer(item(ctx, f"width:{px};{bound}", cont=""))[2])
            for css in ("min-width:max-content;max-width:50%", "max-width:min-content;min-width:10%"):
                with self.subTest(ctx=ctx, css=css):
                    self.assertGreater(outer(item(ctx, css, cont=""))[2], 50)


class HeightContainerUnitTests(unittest.TestCase):
    container = '<div style="container-type:size;width:300px;height:220px">%s</div>'

    def test_cq_arguments_are_resolved_like_px(self):
        for ctx in ("", "display:flex", "display:flex;flex-direction:column", "display:grid"):
            for key in ("height", "min-height", "max-height"):
                for unit in ("cqw", "cqh", "cqi", "cqb", "cqmin", "cqmax"):
                    with self.subTest(ctx=ctx, key=key, unit=unit):
                        def html(css):
                            return self.container % (item(ctx, css, cont="") if ctx else block(css))

                        self.assertEqual(outer(html(f"{key}:fit-content(50{unit})")), outer(html(f"{key}:fit-content(10px)")))

    def test_the_declaration_is_applied_not_ignored(self):
        for ctx in ("", "display:flex", "display:flex;flex-direction:column", "display:grid"):
            with self.subTest(ctx=ctx):
                def html(css):
                    return self.container % (item(ctx, css, cont="") if ctx else block(css))

                self.assertEqual(outer(html("height:100px;height:fit-content(50cqh)"))[3], 24)
                self.assertEqual(outer(html("height:100px;max-height:fit-content(10cqw)"))[3], 24)
                self.assertEqual(outer(html("height:10px;min-height:fit-content(10cqw)"))[3], 24)

    def test_invalid_declarations_keep_the_previous_one(self):
        for ctx in ("", "display:flex", "display:grid"):
            for bad in ("-5cqh", "calc(1cqh - 99px)", "10cqz"):
                with self.subTest(ctx=ctx, bad=bad):
                    html = self.container % (item(ctx, f"height:100px;height:fit-content({bad})", cont="") if ctx
                                             else block(f"height:100px;height:fit-content({bad})"))
                    self.assertEqual(outer(html)[3], 104)

    def test_no_container_defaults(self):
        for ctx in ("", "display:flex", "display:grid"):
            with self.subTest(ctx=ctx):
                css = "height:100px;height:fit-content(50cqh)"
                self.assertEqual(outer(item(ctx, css, cont="") if ctx else block(css))[3], 24)


class SupportsTests(unittest.TestCase):
    def test_supports_follows(self):
        for declaration in ("width:min-content", "min-width:max-content", "max-width:fit-content",
                            "width:fit-content(50cqw)", "width:fit-content(calc(10px + 20px))",
                            "height:fit-content(50cqh)", "min-height:fit-content(10cqw)", "max-height:fit-content(5cqi)"):
            with self.subTest(declaration=declaration):
                self.assertTrue(supports_matches(f"({declaration})"))
        for declaration in ("width:fit-content(-1px)", "height:fit-content(-5cqh)", "height:fit-content(10cqz)",
                            "min-height:fit-content(50%%x)"):
            with self.subTest(declaration=declaration):
                self.assertFalse(supports_matches(f"({declaration})"))

    def test_later_rules_survive_an_invalid_declaration(self):
        html = item("display:flex", "width:fit-content(-1px);width:min-content")
        self.assertEqual(outer(html)[2], 100)


class ExcludedBoxTests(unittest.TestCase):
    def test_table_parts_stay_auto(self):
        for html in ('<div style="display:flex"><table style="{}"><tr><td style="border:2px solid">hello world foo</td></tr></table></div>',
                     '<div style="display:grid"><table style="{}"><tr><td style="border:2px solid">hello world foo</td></tr></table></div>',
                     '<table style="{}"><tr><td style="border:2px solid">hello world foo</td></tr></table>',
                     '<table><tr><td style="{};border:2px solid">hello world foo</td></tr></table>'):
            for css in ("width:min-content", "min-width:max-content", "max-width:fit-content(40px)"):
                with self.subTest(html=html[:40], css=css):
                    if css in ("width:min-content", "max-width:fit-content(40px)") and "<tr><td style=\"{}" in html:
                        # 段6dx・6dy: セル自身の width・max-width の内在寸法キーワードは対応した
                        # （期待値の差し替え。test_stage6dx.py・test_stage6dy.py で固定）。
                        self.assertNotEqual(outer(html.format(css)), outer(html.format("")))
                        continue
                    if css in ("width:min-content", "max-width:fit-content(40px)") and "<tr><td style=\"{}" not in html:
                        # 段6du・6dw: 表要素自体の width・max-width:fit-content(<長さ>) は対応した（期待値の差し替え。test_stage6du.py・test_stage6dw.py で固定）。
                        self.assertNotEqual(outer(html.format(css)), outer(html.format("")))
                        continue
                    self.assertEqual(outer(html.format(css)), outer(html.format("")))

    def test_block_and_inline_block_are_unchanged(self):
        self.assertEqual(outer(block("width:min-content")), [0, 0, 100, 64])
        self.assertEqual(outer(block("display:inline-block;width:max-content")), [0, 0, 244, 24])
        self.assertEqual(outer(block("position:absolute;width:fit-content(100px)")), [0, 0, 104, 64])


if __name__ == "__main__":
    unittest.main()
