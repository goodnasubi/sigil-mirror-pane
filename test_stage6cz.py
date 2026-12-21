"""段6cz　grid-template / grid 省略形の cq 単位と @supports。"""

import unittest

from kagami import parse_value, supports_matches
from test_stage6cy import grid


class GridShorthandCqTests(unittest.TestCase):
    def same(self, cq, px, names=("grid-template", "grid"), **kw):
        for name in names:
            with self.subTest(name=name, value=cq):
                self.assertTrue(supports_matches(f"({name}: {cq})"))
                expected = grid(f"{name}:{px}", **kw)
                self.assertNotEqual(expected, grid("", **kw))
                self.assertEqual(grid(f"{name}:{cq}", **kw), expected)

    def test_size_container(self):
        self.same("50cqh / 50cqw 50cqw", "50px / 100px 100px")
        self.same("25cqb / 30cqi 1fr", "25px / 60px 1fr", display="inline-grid")
        self.same("20cqmin / 35cqmax 1fr", "20px / 70px 1fr")

    def test_without_container(self):
        plain = "{}<p>x</p>"
        self.same("25cqh / 50cqw 50cqw", "0px / 160px 160px", wrap=plain)
        self.assertEqual(grid("grid:25cqh / 50cqw 50cqw", wrap=plain),
                         grid("grid-template-rows:25cqh;grid-template-columns:50cqw 50cqw", wrap=plain))

    def test_functions(self):
        self.same("calc(50cqw - 60cqh - 1px) / repeat(2,minmax(10cqw,40cqw))",
                  "39px / repeat(2,minmax(20px,80px))")

    def test_areas_and_names(self):
        self.same("'a b' 50cqh / 50cqw 50cqw", "'a b' 50px / 100px 100px")
        value = "[r-20cqh] 'a-30cqw b' calc(50cqh - 5px) / [c-10cqw] 40cqw 1fr"
        self.same(value, "[r-20cqh] 'a-30cqw b' 45px / [c-10cqw] 80px 1fr")
        props = parse_value("grid", value)
        self.assertEqual(props["grid-template-rows"].names[0], ("r-20cqh",))
        self.assertEqual(props["grid-template-areas"][2][0][0], "a-30cqw")

    def test_auto_flow(self):
        self.same("auto-flow dense 30cqh / 40cqw 1fr", "auto-flow dense 30px / 80px 1fr", ("grid",))
        self.same("40cqh / auto-flow 25cqw", "40px / auto-flow 50px", ("grid",))

    def test_override_and_negative_calc(self):
        for name in ("grid-template", "grid"):
            self.assertEqual(grid(f"{name}:50cqh / 50cqw 1fr;grid-template-columns:70px 1fr"),
                             grid("grid-template:50px / 70px 1fr"))
            self.assertEqual(grid(f"{name}:calc(10px - 10cqw) / 40cqw 1fr"),
                             grid("grid-template-columns:80px 1fr"))

    def test_invalid(self):
        for name in ("grid-template", "grid"):
            for value in ("50cqh / 50cqx", "50 cqh / 50cqw", "50cqh / / 1fr",
                          "50cqh / repeat(2, bogus)", "'a b' 50cqx / 50cqw", "-50cqh / 1fr"):
                with self.subTest(name=name, value=value):
                    self.assertFalse(supports_matches(f"({name}: {value})"))
                    self.assertEqual(parse_value(name, value), {})


if __name__ == "__main__":
    unittest.main()
