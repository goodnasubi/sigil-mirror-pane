"""段6jv　未定義名・禁止クラスへの相対色での alpha キーワード。

CSS Color 5 §5.1 は alpha を追加キーワードにするのを predefined-rgb・xyz だけとする。
custom-params の成分キーワードは components 記述子の名前だけなので、未定義名・禁止クラス
への相対色で alpha（成分位置・calc()・/ の後）を含む形は宣言を無効にする。
"""

import unittest

from test_stage6ik import FALLBACK, rows
from test_stage6ju import CLASSES, forbidden

BLACK = "#000000"
ALPHA_FORMS = (
    "color(from red {n} alpha 0.5 0.5)",
    "color(from red {n} calc(alpha) 0.5 0.5)",
    "color(from red {n} ALPHA 0.5 0.5)",
    "color(from red {n} 0.5 0.5 0.5 / alpha)",
    "color(from red {n} 0.5 0.5 0.5 / calc(alpha / 2))",
    "color(from rgb(1 2 3 / 0) {n} 0 0 0 / alpha)",
)
PLAIN_FORMS = (
    "color(from red {n} 0.5 0.5 0.5)",
    "color(from red {n} 50% none 1 / 0.5)",
    "color(from red {n} 0.5 0.5 0.5 / none)",
)


class AlphaKeywordTests(unittest.TestCase):
    def run_forms(self, forms, expected, css, name):
        for form in forms:
            with self.subTest(form=form, name=name):
                self.assertEqual(rows([form.format(n=name)], css), [expected])

    def test_issue_reproduction(self):
        self.assertEqual(rows([
            "color(from red --undefined alpha 0.5 0.5)",
            "color(from red --undefined calc(alpha) 0.5 0.5)"], ""),
            [FALLBACK, FALLBACK])

    def test_undefined_alpha_invalid(self):
        self.run_forms(ALPHA_FORMS, FALLBACK, "", "--undefined")

    def test_forbidden_alpha_invalid(self):
        for signature in CLASSES:
            name = "--" + signature.decode()
            for components in (None, "r, g, b"):
                self.run_forms(ALPHA_FORMS, FALLBACK, forbidden(signature, components), name)

    def test_component_names_with_alpha_invalid(self):
        for signature in CLASSES:
            name = "--" + signature.decode()
            css = forbidden(signature, "r, g, b")
            self.run_forms(("color(from red {n} r g b / alpha)",
                            "color(from red {n} r g b / calc(alpha / 2))"), FALLBACK, css, name)

    def test_forms_without_alpha_stay_black(self):
        self.run_forms(PLAIN_FORMS, BLACK, "", "--undefined")
        for signature in CLASSES:
            name = "--" + signature.decode()
            for components in (None, "r, g, b"):
                self.run_forms(PLAIN_FORMS, BLACK, forbidden(signature, components), name)
            self.run_forms(("color(from red {n} r g b / 0.5)",), BLACK,
                           forbidden(signature, "r, g, b"), name)

    def test_absolute_color_unchanged(self):
        self.assertEqual(rows(["color(--undefined 1 1 1)"], ""), [BLACK])


if __name__ == "__main__":
    unittest.main()
