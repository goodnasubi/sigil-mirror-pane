"""段6cx　列まわりの cq 単位残り（<col> の border・<colgroup> / display:table-column の width）で ViewerError になる既存問題の修正。"""

import unittest

from test_stage6ck import rows

CONTAINER = '<div style="container-type:inline-size;width:200px">{}</div>'
COL = '<table style="width:100%"><col style="{}"><tr><td style="border:1px solid">a</td><td>b</td></tr></table><p>x</p>'
GROUP = '<table style="width:100%"><colgroup style="{}"></colgroup><tr><td style="border:1px solid">a</td><td>b</td></tr></table><p>x</p>'
GROUP_COL = '<table style="width:100%"><colgroup style="{}"><col></colgroup><tr><td style="border:1px solid">a</td><td>b</td></tr></table><p>x</p>'
CSS = ('<div style="display:table;width:100%"><div style="display:table-column;{}"></div><div style="display:table-row">'
       '<div style="display:table-cell;border:1px solid">a</div><div style="display:table-cell">b</div></div></div><p>x</p>')


def first(html):
    return rows(html)[0]["borders"][0][:4]


class ColBorderTests(unittest.TestCase):
    def test_cq_in_a_column_border_does_not_abort(self):
        for style in ("border:1cqw solid red", "border-width:1cqw;border-style:solid", "border-left:2cqi solid"):
            with self.subTest(style=style):
                self.assertEqual(len(first(COL.format(style))), 4)
                self.assertEqual(len(first(CONTAINER.format(COL.format(style)))), 4)

    def test_other_column_borders_are_unchanged(self):
        self.assertEqual(first(COL.format("border:1px solid red")), first(COL.format("")))


class ColumnWidthTests(unittest.TestCase):
    def test_colgroup_and_table_column_width_do_not_abort(self):
        for template in (GROUP, GROUP_COL, CSS):
            for style in ("width:50cqw", "width:25cqi", "width:calc(10cqw + 20px)"):
                with self.subTest(template=template[:50], style=style):
                    self.assertEqual(len(first(template.format(style))), 4)
                    self.assertEqual(len(first(CONTAINER.format(template.format(style)))), 4)

    def test_it_resolves_against_the_container(self):
        # 幅 200px のコンテナ内で 50cqw は 100px（px で書いた場合と同じ結果）。
        box = CONTAINER.format
        for template in (GROUP, CSS):
            with self.subTest(template=template[:40]):
                self.assertEqual(first(box(template.format("width:50cqw"))), first(box(template.format("width:100px"))))
        self.assertEqual(first(box(CSS.format("width:25cqw"))), first(box(CSS.format("width:50px"))))

    def test_existing_column_widths_are_unchanged(self):
        for template in (GROUP, GROUP_COL, CSS, COL):
            for style in ("width:100px", "width:30%", "width:auto", "width:min-content", "width:fit-content"):
                with self.subTest(template=template[:40], style=style):
                    self.assertEqual(len(first(template.format(style))), 4)
        self.assertEqual(first(CSS.format("width:auto")), first(CSS.format("width:fit-content")))
        # 段6cw: <col> 自身の cq 単位は引き続き解決される。
        box = CONTAINER.format
        self.assertEqual(first(box(COL.format("width:50cqw"))), first(box(COL.format("width:100px"))))


if __name__ == "__main__":
    unittest.main()
