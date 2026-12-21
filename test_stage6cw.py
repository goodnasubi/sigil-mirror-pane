"""段6cw　<col> の cq 単位（min-width:50cqw 等）で ViewerError になる既存問題の修正。"""

import unittest

from test_stage6ck import rows

TABLE = '<table style="width:100%"><col style="{}"><tr><td style="border:1px solid">a</td><td style="border:1px solid">b</td></tr></table><p>x</p>'
GROUP = '<table style="width:100%"><colgroup><col style="{}"></colgroup><tr><td style="border:1px solid">a</td><td style="border:1px solid">b</td></tr></table><p>x</p>'
CONTAINER = '<div style="container-type:inline-size;width:200px">{}</div>'


def right(html):
    return rows(html)[0]["borders"][0][:4]


class ColCqUnitTests(unittest.TestCase):
    def test_cq_units_do_not_abort_the_document(self):
        for template in (TABLE, GROUP):
            for style in ("min-width:50cqw", "max-width:50cqw", "width:50cqw", "width:25cqi", "min-width:10cqh"):
                with self.subTest(template=template[:40], style=style):
                    self.assertEqual(len(right(template.format(style))), 4)

    def test_it_resolves_against_the_container(self):
        # 幅 200px のコンテナ内で 50cqw は 100px、80cqw は 160px（px で書いた場合と同じ結果になる）。
        box = CONTAINER.format
        self.assertEqual(right(box(TABLE.format("width:50cqw"))), right(box(TABLE.format("width:100px"))))
        self.assertEqual(right(box(TABLE.format("min-width:80cqw"))), right(box(TABLE.format("min-width:160px"))))
        self.assertEqual(right(box(TABLE.format("max-width:25cqw"))), right(box(TABLE.format("max-width:50px"))))
        self.assertEqual(right(box(GROUP.format("width:50cqw"))), right(box(GROUP.format("width:100px"))))

    def test_other_column_widths_are_unchanged(self):
        for style in ("width:100px", "width:30%", "min-width:50px", "max-width:50px", "width:auto",
                      "width:min-content", "width:fit-content", "min-width:min-content"):
            with self.subTest(style=style):
                self.assertEqual(len(right(TABLE.format(style))), 4)
        self.assertEqual(right(TABLE.format("width:100px")), [0, 0, 240, 22])
        self.assertEqual(right(TABLE.format("width:auto")), right(TABLE.format("width:fit-content")))


if __name__ == "__main__":
    unittest.main()
