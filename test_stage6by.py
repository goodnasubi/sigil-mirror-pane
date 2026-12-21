"""段6by　box-sizing（content-box / border-box）対応。"""

import unittest

from kagami import layout, supports_matches


def rows(html, width=320, zoom=100):
    return [r for r in layout(html.encode(), width, zoom) if r["text"]]


def spots(html, width=320, zoom=100):
    return [(r["text"], r["x"], r["y"] + r.get("dy", 0)) for r in rows(html, width, zoom)]


def at(got, text):
    return next((x, y) for t, x, y in got if t == text)


def outer(html, width=320, zoom=100):
    # 先頭の文字に付いた枠線の矩形（左, 上, 右, 下）。
    return rows(html, width, zoom)[0]["borders"][0][:4]


BOX = "width:160px;padding:16px;border:8px solid red"


class BlockTests(unittest.TestCase):
    def test_border_box_width_includes_padding_and_border(self):
        html = f'<div style="box-sizing:border-box;{BOX}">a</div><p>x</p>'
        self.assertEqual(outer(html), [0, 0, 160, 68])
        self.assertEqual(at(spots(html), "a"), (24, 24))

    def test_content_box_and_unspecified_are_unchanged(self):
        for sizing in ("box-sizing:content-box;", ""):
            html = f'<div style="{sizing}{BOX}">a</div>'
            self.assertEqual(outer(html), [0, 0, 208, 68], sizing)

    def test_border_box_height_and_min_max(self):
        html = f'<div style="box-sizing:border-box;height:100px;{BOX}">a</div><p>x</p>'
        self.assertEqual((outer(html), at(spots(html), "x")[1]), ([0, 0, 160, 100], 100))
        html = f'<div style="box-sizing:border-box;min-height:100px;{BOX}">a</div><p>x</p>'
        self.assertEqual(at(spots(html), "x")[1], 100)
        html = ('<div style="box-sizing:border-box;max-height:60px;height:100px;overflow:hidden;'
                f'{BOX}">a<br>a<br>a</div><p>x</p>')
        self.assertEqual(at(spots(html), "x")[1], 60)
        html = f'<div style="box-sizing:border-box;min-width:160px;width:80px;padding:16px;border:8px solid red">a</div>'
        self.assertEqual(outer(html)[2], 160)
        html = ('<div style="box-sizing:border-box;max-width:160px;padding:16px;'
                'border:8px solid red">aaaaaaaaaaaaaaaaaaaa</div>')
        self.assertEqual(outer(html)[2], 160)

    def test_margin_is_not_included(self):
        html = f'<div style="box-sizing:border-box;margin:16px;{BOX}">a</div>'
        self.assertEqual(outer(html), [16, 16, 176, 84])

    def test_percent_calc_and_calc_padding(self):
        html = '<div style="box-sizing:border-box;width:50%;padding:16px;border:8px solid red">a</div>'
        self.assertEqual(outer(html)[2], 160)
        html = ('<div style="box-sizing:border-box;width:calc(100px + 60px);'
                'padding:16px;border:8px solid red">a</div>')
        self.assertEqual(outer(html)[2], 160)
        # padding が calc() の % でも、指定した外寸に収まる（padding は 32px 上限）。
        html = '<div style="box-sizing:border-box;width:160px;padding:calc(10%);border:8px solid red">a</div>'
        self.assertEqual((outer(html), at(spots(html), "a")), ([0, 0, 160, 100], (40, 40)))

    def test_spec_smaller_than_padding_and_border(self):
        # 内容寸法は 0 未満にしないため、外寸は padding・border の合計（+最小の内容）まで広がる。
        html = '<div style="box-sizing:border-box;width:32px;padding:16px;border:8px solid red">a</div>'
        self.assertEqual(outer(html)[2], 49)

    def test_universal_selector_inherit_and_no_inheritance(self):
        html = f'<style>*{{box-sizing:border-box}}</style><div style="{BOX}">a</div>'
        self.assertEqual(outer(html)[2], 160)
        # 継承はしない。子に指定がなければ content-box のまま。
        html = f'<div style="box-sizing:border-box"><div style="{BOX}">a</div></div>'
        self.assertEqual(outer(html)[2], 208)
        # inherit は親の計算値を引き継ぐ（html + 全称セレクターの定型も効く）。
        html = f'<div style="box-sizing:border-box"><div style="box-sizing:inherit;{BOX}">a</div></div>'
        self.assertEqual(outer(html)[2], 160)
        html = f'<style>html{{box-sizing:border-box}}*{{box-sizing:inherit}}</style><div style="{BOX}">a</div>'
        self.assertEqual(outer(html)[2], 160)
        for keyword in ("initial", "unset"):
            html = f'<div style="box-sizing:border-box"><div style="box-sizing:{keyword};{BOX}">a</div></div>'
            self.assertEqual(outer(html)[2], 208, keyword)

    def test_invalid_value_is_ignored_and_var_works(self):
        for sizing in ("box-sizing:weird;", "box-sizing:padding-box;", "box-sizing:revert;"):
            html = f'<div style="{sizing}{BOX}">a</div>'
            self.assertEqual(outer(html)[2], 208, sizing)
        html = f'<div style="--s:border-box;box-sizing:var(--s);{BOX}">a</div>'
        self.assertEqual(outer(html)[2], 160)

    def test_zoom(self):
        html = f'<div style="box-sizing:border-box;{BOX}">a</div>'
        self.assertEqual(outer(html, width=640, zoom=200), [0, 0, 320, 136])


class ContextTests(unittest.TestCase):
    def test_inline_block_float_and_absolute(self):
        html = f'<span style="display:inline-block;box-sizing:border-box;height:100px;{BOX}">a</span>b'
        self.assertEqual((outer(html), at(spots(html), "b")), ([0, 0, 160, 100], (160, 0)))
        html = f'<div style="box-sizing:border-box;float:left;{BOX}">a</div>b'
        self.assertEqual(at(spots(html), "b"), (160, 0))
        html = (f'<div style="position:relative"><div style="box-sizing:border-box;'
                f'position:absolute;{BOX}">a</div></div>')
        self.assertEqual(outer(html)[2], 160)

    def test_flex_and_grid_children(self):
        html = f'<div style="display:flex"><div style="box-sizing:border-box;{BOX}">a</div><div>b</div></div>'
        self.assertEqual((outer(html)[2], at(spots(html), "b")), (160, (160, 0)))
        html = ('<div style="display:flex;flex-direction:column">'
                f'<div style="box-sizing:border-box;height:100px;{BOX}">a</div><div>b</div></div>')
        self.assertEqual(at(spots(html), "b"), (0, 100))
        html = ('<div style="display:grid;grid-template-columns:200px 100px">'
                f'<div style="box-sizing:border-box;{BOX}">a</div><div>b</div></div>')
        self.assertEqual((outer(html)[2], at(spots(html), "b")), (160, (200, 0)))
        html = f'<div style="display:inline-flex"><div style="box-sizing:border-box;{BOX}">a</div></div>b'
        self.assertEqual(at(spots(html), "b"), (160, 0))
        html = f'<div style="display:inline-grid"><div style="box-sizing:border-box;{BOX}">a</div></div>b'
        self.assertEqual(at(spots(html), "b"), (160, 0))


class TableTests(unittest.TestCase):
    def test_table_width_distributes_the_inner_size(self):
        html = ('<table style="box-sizing:border-box;table-layout:fixed;width:160px;'
                'padding:16px;border:8px solid red"><tr><td>a</td><td>b</td></tr></table>c')
        got = spots(html)
        self.assertEqual((at(got, "a"), at(got, "b")), ((24, 24), (88, 24)))
        html = ('<div style="display:inline-table;box-sizing:border-box;table-layout:fixed;'
                'width:160px;padding:16px;border:8px solid red">'
                '<div style="display:table-row"><div style="display:table-cell">a</div>'
                '<div style="display:table-cell">b</div></div></div>c')
        self.assertEqual(at(spots(html), "c"), (160, 0))

    def test_table_height_and_min_height_use_the_inner_size(self):
        for style in ("height:100px", "min-height:100px"):
            html = (f'<table style="box-sizing:border-box;{style};border:5px solid red;padding:10px">'
                    '<tr><td>a</td></tr><tr><td>b</td></tr></table><p>x</p>')
            got = spots(html)
            self.assertEqual([at(got, t) for t in ("a", "b", "x")],
                             [(15, 15), (15, 50), (0, 100)], style)

    def test_cell_width_is_the_column_width_and_cell_height_is_outer(self):
        # セルの width は列幅（padding を含む外寸）として従来どおり扱うため、
        # border-box でも content-box でも列幅は指定どおりになる。
        for sizing in ("box-sizing:border-box;", ""):
            html = ('<table style="table-layout:fixed;width:320px"><tr>'
                    f'<td style="{sizing}width:160px;padding:16px">a</td><td>b</td></tr></table>')
            self.assertEqual(at(spots(html), "b"), (176, 0), sizing)
        html = ('<table><tr><td style="box-sizing:border-box;height:100px;padding:16px;'
                'border:8px solid red">a</td></tr></table><p>x</p>')
        self.assertEqual(at(spots(html), "x")[1], 100)


class SupportsTests(unittest.TestCase):
    def test_supported_and_unsupported_forms(self):
        for decl in ("box-sizing:content-box", "box-sizing:border-box", "box-sizing:inherit",
                     "box-sizing:initial", "box-sizing:unset"):
            self.assertTrue(supports_matches(f"({decl})"), decl)
        for decl in ("box-sizing:padding-box", "box-sizing:weird", "box-sizing:revert",
                      "box-sizing:border-box extra"):
            self.assertFalse(supports_matches(f"({decl})"), decl)

    def test_container_style_query(self):
        css = ("div.o{container-type:inline-size;box-sizing:border-box} "
               "@container style(box-sizing:border-box){p{box-sizing:border-box;width:160px;"
               "padding:16px;border:8px solid red}}")
        html = f'<style>{css}</style><div class="o"><p>a</p></div>'
        self.assertEqual(outer(html)[2], 160)
        css = css.replace("div.o{container-type:inline-size;box-sizing:border-box}",
                          "div.o{container-type:inline-size}")
        html = f'<style>{css}</style><div class="o"><p>a</p></div>'
        self.assertEqual(at(spots(html), "a"), (0, 0))


class ExistingBehaviourTests(unittest.TestCase):
    def test_pages_without_box_sizing_are_unchanged(self):
        got = spots(f'<div style="{BOX}">a</div><p>x</p>')
        self.assertEqual(got, [("a", 24, 24), ("x", 0, 68)])


if __name__ == "__main__":
    unittest.main()
