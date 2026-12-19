"""段6n。行をまたぐセルの配置を隔離下で確認する。"""

import unittest

from kagami import MAX_BYTES, layout
from test_stage6g import receive


def positions(page, width=320):
    return [(r["text"], r["x"], r["y"]) for r in layout(page, width) if r["tag"] != "table"]


class RowspanTests(unittest.TestCase):
    def test_both_paths(self):
        page = (b"<style>table{color:#112233}th{color:#aa0000}td{color:#005500}</style>"
                b"<table><tr><th rowspan=2 colspan=2><a href='/a'>A</a><td>B"
                b"<tr><td>C<tr><td>D<td>E<td>F</table>")
        for body in (page, receive(page)):
            links = []
            rows = layout(body, 320, links=links)
            self.assertEqual(links, ["/a"])
            self.assertEqual([(r["text"], r["x"], r["y"], r["color"]) for r in rows[:5]], [
                ("A", 0, 0, "#aa0000"), ("B", 64, 0, "#005500"), ("│", 48, 0, "#112233"),
                ("C", 64, 20, "#005500"), ("│", 48, 20, "#112233")])
            self.assertEqual(rows[5]["x"], 0)

    def test_contiguous_columns_and_narrow_fallback(self):
        page = b"<table><tr><td>A<td rowspan=2>B<tr><td colspan=2>C<td>D"
        self.assertEqual(positions(page), [("A", 0, 0), ("B", 32, 0), ("C", 64, 20), ("D", 128, 20)])
        self.assertEqual(positions(page, 80), [("A", 0, 0), ("B", 0, 20), ("C", 0, 40), ("D", 0, 60)])

    def test_groups(self):
        page = (b"<table><tfoot><tr><td>F<thead><tr><td rowspan=3>H"
                b"<tbody><tr><td rowspan=3>A<tr><td>B<tbody><tr><td rowspan=3>C</table>")
        self.assertEqual(positions(page), [
            ("H", 0, 0), ("A", 0, 20), ("B", 32, 40), ("C", 0, 60), ("F", 0, 80)])

    def test_limits(self):
        for value in (b"0", b"-2", b"bad", b""):
            page = b"<table><tr><td rowspan='" + value + b"'>A<tr><td>B"
            self.assertEqual(positions(page), [("A", 0, 0), ("B", 0, 20)])
        page = b"<table><tr><td rowspan=" + b"9" * 5000 + b">A" + b"<tr><td>B" * 1000
        self.assertEqual(positions(page)[-2:], [("B", 32, 19980), ("B", 0, 20000)])

    def test_many_overlapping_rows(self):
        row = b"<tr><td rowspan=100000>x"
        count = (MAX_BYTES - 7) // len(row)
        page = (b"<table>" + row * count).ljust(MAX_BYTES)
        self.assertEqual(len(positions(page)), count)
