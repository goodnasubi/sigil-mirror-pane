"""段6co　grid/flex 残り補完（grid 短縮形の auto-flow・minmax(auto, fit-content())・align-content の safe/unsafe/baseline・列方向 flex 折り返し・subgrid 行高の現行固定）。"""

import unittest

from kagami import supports_matches
from test_stage6bj import at

BORDER = "border:2px solid"


def grid(style, n=4, item=""):
    cells = "".join(f'<div style="{BORDER};{item}">{i}</div>' for i in range(n))
    return f'<div style="display:grid;{style}">{cells}</div><p>x</p>'


def flex(style, n=6, item="height:50px;width:60px"):
    cells = "".join(f'<div style="{item};{BORDER}">{i}</div>' for i in range(n))
    return f'<div style="display:flex;{style}">{cells}</div><p>x</p>'


def coords(html):
    return [(x, y) for _, x, y in at(html)]


STACKED = [(2, 2), (2, 26), (2, 50), (2, 74), (0, 96)]
TWO_COLUMNS = [(2, 2), (102, 2), (2, 26), (102, 26), (0, 48)]


class GridShorthandTests(unittest.TestCase):
    def test_auto_flow_row_with_columns(self):
        self.assertEqual(coords(grid("grid:auto-flow / 100px 100px")), TWO_COLUMNS)
        self.assertEqual(coords(grid("grid:auto-flow dense / 100px 100px")), TWO_COLUMNS)

    def test_auto_flow_row_with_auto_rows(self):
        self.assertEqual(coords(grid("grid:auto-flow 30px / 100px 100px")),
                         [(2, 2), (102, 2), (2, 32), (102, 32), (0, 60)])

    def test_auto_flow_column_with_rows(self):
        self.assertEqual(coords(grid("grid:100px 100px / auto-flow")),
                         [(2, 2), (162, 2), (2, 102), (162, 102), (0, 200)])
        self.assertEqual(coords(grid("grid:100px / auto-flow 50px")),
                         [(2, 2), (52, 2), (102, 2), (152, 2), (0, 100)])

    def test_template_forms_are_the_same_as_grid_template(self):
        self.assertEqual(coords(grid("grid:100px 100px / 50px 50px")),
                         coords(grid("grid-template:100px 100px / 50px 50px")))

    def test_template_and_none_forms_reset_the_implicit_tracks(self):
        # 短縮形は暗黙トラックの長手も初期値に戻す（先行する grid-auto-* を残さない）。
        reset = "display:grid;grid-auto-flow:column;grid-auto-columns:50px;"
        plain = coords(grid("grid:100px 100px / 100px 100px", 5))
        self.assertEqual(coords(grid(reset + "grid:100px 100px / 100px 100px", 5)), plain)
        self.assertEqual(plain, [(2, 2), (102, 2), (2, 102), (102, 102), (2, 202), (0, 224)])
        self.assertEqual(coords(grid("grid-auto-flow:column;grid:none", 5)), coords(grid("grid:none", 5)))
        self.assertEqual(coords(grid("grid-auto-rows:80px;grid:auto-flow / 100px 100px")), TWO_COLUMNS)

    def test_any_whitespace_and_case_separate_the_words(self):
        expected = [(2, 2), (102, 2), (2, 32), (102, 32), (0, 60)]
        for value in ("grid:auto-flow\t30px / 100px 100px", "grid:auto-flow\n30px / 100px 100px",
                      "grid:AUTO-FLOW DENSE 30PX / 100px 100px", "grid:auto-flow\tdense\t30px / 100px 100px"):
            with self.subTest(value=value):
                self.assertEqual(coords(grid(value)), expected)
        self.assertEqual(coords(grid("grid:100px 100px / auto-flow\t50px")),
                         [(2, 2), (52, 2), (2, 102), (52, 102), (0, 200)])

    def test_unsupported_forms_are_ignored(self):
        # auto-flow が両側にある形・不正な値は宣言ごと無視する（grid なしと同じ並び）。
        for bad in ("grid:auto-flow 30px / auto-flow 50px", "grid:bogus", "grid:auto-flow bogus / 100px"):
            with self.subTest(bad=bad):
                self.assertEqual(coords(grid(bad)), STACKED)


class FitContentInMinmaxTests(unittest.TestCase):
    def test_minmax_auto_fit_content_is_fit_content(self):
        a = coords(grid("grid-template-columns:minmax(auto, fit-content(60px)) 100px"))
        b = coords(grid("grid-template-columns:fit-content(60px) 100px"))
        self.assertEqual(a, b)
        self.assertEqual(a[:2], [(2, 2), (22, 2)])

    def test_other_lower_bounds_are_not_supported(self):
        # 段6cq で下限が長さ・% のときは対応した（test_stage6cq）。上限が不正なものは従来どおり無視する。
        self.assertEqual(coords(grid("grid-template-columns:minmax(auto, fit-content(2fr)) 100px")), STACKED)


class AlignContentTests(unittest.TestCase):
    BASE = "grid-template-columns:100px 100px;grid-template-rows:30px 30px;height:200px;"

    def ys(self, value):
        return [y for _, y in coords(grid(self.BASE + f"align-content:{value}"))][:4]

    def test_safe_and_unsafe_follow_the_plain_value(self):
        self.assertEqual(self.ys("safe center"), self.ys("center"))
        self.assertEqual(self.ys("unsafe end"), self.ys("end"))
        self.assertEqual(self.ys("safe center"), [72, 72, 102, 102])
        self.assertEqual(self.ys("unsafe end"), [142, 142, 172, 172])

    def test_baseline_falls_back_to_start_and_last_baseline_to_end(self):
        self.assertEqual(self.ys("baseline"), self.ys("start"))
        self.assertEqual(self.ys("first baseline"), self.ys("start"))
        self.assertEqual(self.ys("last baseline"), self.ys("end"))

    def test_flex_lines_follow_too(self):
        html = '<div style="display:flex;flex-wrap:wrap;height:200px;align-content:%s"><div style="height:30px;width:60px">a</div></div>'
        self.assertEqual(at(html % "unsafe end")[0][2], at(html % "end")[0][2])
        self.assertEqual(at(html % "safe center")[0][2], at(html % "center")[0][2])

    def test_incomplete_values_are_ignored(self):
        plain = coords(grid(self.BASE))
        for bad in ("safe", "safe space-between", "unsafe stretch", "baseline end"):
            with self.subTest(bad=bad):
                self.assertEqual(coords(grid(self.BASE + f"align-content:{bad}")), plain)


class ColumnWrapTests(unittest.TestCase):
    def test_items_move_to_the_next_column(self):
        self.assertEqual(coords(flex("flex-direction:column;flex-wrap:wrap;height:120px")),
                         [(2, 2), (2, 56), (66, 2), (66, 56), (130, 2), (130, 56), (0, 120)])

    def test_gap_counts_toward_the_column_height(self):
        self.assertEqual(coords(flex("flex-direction:column;flex-wrap:wrap;height:120px;gap:10px")),
                         [(2, 2), (2, 66), (76, 2), (76, 66), (150, 2), (150, 66), (0, 120)])

    def test_a_tall_container_keeps_more_items_in_a_column(self):
        self.assertEqual(coords(flex("flex-direction:column;flex-wrap:wrap;height:300px")),
                         [(2, 2), (2, 56), (2, 110), (2, 164), (2, 218), (66, 2), (0, 300)])

    def test_flex_basis_is_a_height_lower_bound_like_nowrap(self):
        wrap = "flex-direction:column;flex-wrap:wrap;height:120px"
        item = "height:20px;width:60px;flex-basis:80px"
        self.assertEqual(coords(flex(wrap, 4, item)), [(2, 2), (66, 2), (130, 2), (194, 2), (0, 120)])
        self.assertEqual(coords(flex("flex-direction:column;height:320px", 4, item))[:4], [(2, 2), (2, 86), (2, 170), (2, 254)])  # 段6cp: flex-basis は内容の高さ（枠線 4px は外側）
        # 段6cp: 50%（=60px）に枠線 4px を足すと 2 個で 128px になり 120px の列に収まらないため 1 列 1 個になる。
        self.assertEqual(coords(flex(wrap, 4, "height:20px;width:60px;flex-basis:50%")),
                         [(2, 2), (66, 2), (130, 2), (194, 2), (0, 120)])

    def test_align_items_places_items_inside_the_column(self):
        def page(align):
            cells = ('<div style="width:100px;height:20px;border:2px solid">a</div>'
                     '<div style="width:20px;height:20px;border:2px solid">b</div>'
                     '<div style="height:20px;border:2px solid">c</div>')
            return (f'<div style="display:flex;flex-direction:column;flex-wrap:wrap;height:300px;'
                    f'align-items:{align}">{cells}</div><p>x</p>')
        xs = lambda align: [x for _, x, _ in at(page(align))][:3]
        self.assertEqual(xs("flex-start"), [2, 2, 2])
        self.assertEqual(xs("center"), [2, 42, 44])
        self.assertEqual(xs("flex-end"), [2, 82, 86])
        self.assertEqual(xs("stretch"), [2, 2, 2])

    def test_wrap_reverse_reverses_the_column_order(self):
        # 段6cq で wrap-reverse は列を右から左へ並べるようになった（段6co は wrap と同じ配置だった）。
        self.assertEqual(coords(flex("flex-direction:column;flex-wrap:wrap-reverse;height:120px")),
                         [(258, 2), (258, 56), (194, 2), (194, 56), (130, 2), (130, 56), (0, 120)])

    def test_without_a_definite_height_nothing_wraps(self):
        # height が未確定のときは従来どおり折り返さない（現行維持）。
        self.assertEqual(coords(flex("flex-direction:column;flex-wrap:wrap")),
                         coords(flex("flex-direction:column")))
        self.assertEqual(coords(flex("flex-direction:column;flex-wrap:wrap"))[:3], [(2, 2), (2, 56), (2, 110)])

    def test_nowrap_keeps_a_single_column(self):
        self.assertEqual(coords(flex("flex-direction:column;height:120px"))[:4],
                         [(2, 2), (2, 56), (2, 110), (2, 164)])


class UnchangedTests(unittest.TestCase):
    def test_row_wrap_is_unchanged(self):
        self.assertEqual([x for x, _ in coords(flex("flex-wrap:wrap;width:200px"))][:4], [2, 66, 130, 2])

    def test_plain_grid_and_template_shorthand_are_unchanged(self):
        self.assertEqual(coords(grid("grid-template-columns:100px 100px")), TWO_COLUMNS)
        self.assertEqual(coords(grid("grid-template:auto auto / 100px 100px")), TWO_COLUMNS)

    def test_align_content_plain_values_are_unchanged(self):
        base = AlignContentTests.BASE
        self.assertEqual([y for _, y in coords(grid(base + "align-content:center"))][:4], [72, 72, 102, 102])


class SubgridRowsTests(unittest.TestCase):
    """subgrid の行の高さの共有は未対応（現行挙動を固定）。"""

    def test_subgrid_rows_are_not_shared(self):
        html = ('<div style="display:grid;grid-template-columns:100px 100px;grid-template-rows:auto auto">'
                '<div style="grid-row:1 / span 2;grid-column:1 / 3;display:grid;grid-template-rows:subgrid;'
                'grid-template-columns:subgrid"><div style="height:30px">a</div><div style="height:50px">b</div></div>'
                '<div>c</div></div><p>x</p>')
        self.assertEqual([(t, x, y) for t, x, y in at(html)], [("a", 0, 0), ("b", 100, 0), ("c", 0, 50), ("x", 0, 70)])


class SupportsTests(unittest.TestCase):
    def test_supports_matches_the_supported_range(self):
        for cond, expected in [
            ("(align-content: safe center)", True),
            ("(align-content: unsafe end)", True),
            ("(align-content: baseline)", True),
            ("(align-content: last baseline)", True),
            ("(align-content: safe)", False),
            ("(align-content: safe space-between)", False),
            ("(grid: auto-flow / 100px 100px)", True),
            ("(grid: 100px / auto-flow 50px)", True),
            ("(grid: 100px 100px / 50px 50px)", True),
            ("(grid: auto-flow / auto-flow)", False),
            ("(grid: bogus)", False),
            ("(grid-template-columns: minmax(auto, fit-content(60px)))", True),
            ("(grid-template-columns: minmax(20px, fit-content(60px)))", True),   # 段6cq で対応
            ("(grid-template-columns: minmax(auto, fit-content(2fr)))", False),
        ]:
            with self.subTest(cond=cond):
                self.assertIs(supports_matches(cond), expected)


if __name__ == "__main__":
    unittest.main()
