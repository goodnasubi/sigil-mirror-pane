"""段6ck　aspect-ratio・object-fit・object-position（限定対応）。"""

import unittest

from kagami import layout, parse_value, supports_matches

B = "border:2px solid #f00"


def rows(html, width=320, zoom=100):
    return [r for r in layout(html.encode(), width, zoom) if r["text"]]


def spots(html, **kw):
    return [(r["text"], r["x"], r["y"] + r.get("dy", 0)) for r in rows(html, **kw)]


def at(html, text, **kw):
    return next((x, y) for t, x, y in spots(html, **kw) if t == text)


def outer(html, **kw):
    # 先頭の文字に付いた枠線の矩形（左, 上, 右, 下）。
    return rows(html, **kw)[0]["borders"][0][:4]


def box(style, body="a"):
    return f'<div style="{style};{B}">{body}</div><p>x</p>'


class ParseTests(unittest.TestCase):
    def test_ratio_forms(self):
        for text, expect in (("16/9", 16 / 9), ("16 / 9", 16 / 9), ("2", 2.0), ("1.5", 1.5), ("auto 4/3", 4 / 3),
                             ("4/3 auto", 4 / 3), ("auto", 0.0), ("0/1", 0.0), ("1/0", 0.0)):
            self.assertAlmostEqual(parse_value("aspect-ratio", text)["aspect-ratio"], expect, msg=text)

    def test_invalid_ratios_are_ignored(self):
        for text in ("bogus", "-1", "16 /", "/ 9", "1/2/3", "auto auto", "16/9px"):
            self.assertEqual(parse_value("aspect-ratio", text), {}, text)

    def test_object_fit_and_position(self):
        for text in ("fill", "contain", "cover", "none", "scale-down"):
            self.assertEqual(parse_value("object-fit", text), {"object-fit": text})
        self.assertEqual(parse_value("object-fit", "bogus"), {})
        for text in ("center", "left top", "50% 50%", "10px", "left 10px top 20%", "0 0"):
            self.assertEqual(parse_value("object-position", text), {"object-position": text}, text)
        for text in ("bogus", "1 2", "left top right bottom extra"):
            self.assertEqual(parse_value("object-position", text), {}, text)

    def test_object_position_grammar(self):
        for text in ("left", "top left", "center center", "10px 20px", "10px top", "center 10px", "left 10px top 20%",
                     "top 10px left", "right 5% bottom 3px", "left top 10px", "left 10px top", "-10px 5%",
                     "left -10px top 5px", "left 10px center", "center top 10px", "center left 10px"):
            self.assertTrue(parse_value("object-position", text), text)
            self.assertTrue(supports_matches(f"(object-position:{text})"), text)
        for text in ("left left", "top bottom", "left right", "center center center", "10px 20px 30px 40px",
                     "left 10px right 20px", "top 10px", "left 10px 20px", "left 10px top 20px extra",
                     "center 10px center", "left left 10px"):
            self.assertEqual(parse_value("object-position", text), {}, text)
            self.assertFalse(supports_matches(f"(object-position:{text})"), text)

    def test_a_plus_sign_is_accepted_in_a_ratio(self):
        self.assertEqual(parse_value("aspect-ratio", "+2"), {"aspect-ratio": 2.0})
        self.assertAlmostEqual(parse_value("aspect-ratio", "+16 / +9")["aspect-ratio"], 16 / 9)


class RatioTests(unittest.TestCase):
    def test_width_gives_height(self):
        html = box("width:160px;aspect-ratio:2")
        self.assertEqual(outer(html), [0, 0, 164, 84])
        self.assertEqual(at(html, "x"), (0, 84))

    def test_percent_and_auto_width_give_height_when_closed(self):
        self.assertEqual(at(box("width:100%;aspect-ratio:16/9"), "x"), (0, 182))
        self.assertEqual(at(box("aspect-ratio:2"), "x"), (0, 162))

    def test_height_gives_width(self):
        self.assertEqual(outer(box("height:50px;aspect-ratio:2")), [0, 0, 104, 54])

    def test_both_specified_wins(self):
        self.assertEqual(outer(box("width:160px;height:30px;aspect-ratio:2")), [0, 0, 164, 34])

    def test_border_box_applies_to_the_outer_size(self):
        self.assertEqual(outer(box("box-sizing:border-box;width:160px;aspect-ratio:2;padding:10px")), [0, 0, 160, 80])
        self.assertEqual(outer(box("box-sizing:border-box;aspect-ratio:2;padding:10px")), [0, 0, 320, 160])
        self.assertEqual(outer(box("box-sizing:content-box;width:160px;aspect-ratio:2;padding:10px")), [0, 0, 184, 104])

    def test_min_and_max_height(self):
        self.assertEqual(outer(box("width:160px;aspect-ratio:1;max-height:40px")), [0, 0, 164, 44])
        self.assertEqual(outer(box("width:160px;aspect-ratio:4;min-height:60px")), [0, 0, 164, 64])

    def test_min_and_max_width(self):
        self.assertEqual(outer(box("width:200px;max-width:100px;aspect-ratio:2")), [0, 0, 104, 54])
        self.assertEqual(outer(box("width:50px;min-width:100px;aspect-ratio:2")), [0, 0, 104, 54])

    def test_percent_min_and_max_width_follow_the_placed_width(self):
        # 配置で幅が決まる % の min-width / max-width でも、比率どおりの高さになる（px の経路で先に確定しない）。
        for style, expect in (("width:200px;max-width:25%", [0, 0, 84, 44]), ("width:50px;min-width:50%", [0, 0, 164, 84]),
                              ("width:800px;max-width:100%", [0, 0, 320, 162]),
                              ("width:200px;max-width:calc(25% + 0px)", [0, 0, 84, 44])):
            html = box(style + ";aspect-ratio:2")
            self.assertEqual(outer(html), expect, style)
            self.assertEqual(at(html, "x"), (0, expect[3]), style)

    def test_calc_and_cq_widths_and_inline_block_with_percent_limits(self):
        for style in ("width:calc(50% + 0px)", "width:50cqw"):
            html = box(style + ";aspect-ratio:2")
            self.assertEqual(outer(html), [0, 0, 164, 84], style)
            self.assertEqual(at(html, "x"), (0, 84), style)
        for style in ("width:200px;max-width:25%", "width:calc(25% + 0px)", "width:80px"):
            html = f'<span style="display:inline-block;{style};aspect-ratio:2;{B}">a</span>b'
            self.assertEqual(outer(html), [0, 0, 84, 44], style)
            self.assertEqual(at(html, "b"), (84, 0), style)

    def test_content_taller_than_the_ratio_grows_the_box(self):
        html = box("width:160px;aspect-ratio:8", "a<br>b<br>c")
        self.assertEqual(at(html, "x"), (0, 64))

    def test_an_empty_box_keeps_its_ratio_height(self):
        self.assertEqual(at(box("width:160px;aspect-ratio:2", ""), "x"), (0, 84))
        self.assertEqual(at(box("aspect-ratio:2", ""), "x"), (0, 162))

    def test_inline_block(self):
        html = f'<span style="display:inline-block;width:80px;aspect-ratio:2;{B}">a</span>b'
        self.assertEqual(outer(html), [0, 0, 84, 44])
        self.assertEqual(at(html, "b"), (84, 0))

    def test_zoom(self):
        self.assertEqual(at(box("width:100%;aspect-ratio:2"), "x", width=640, zoom=200), (0, 324))

    def test_auto_and_invalid_mean_no_ratio(self):
        plain = spots(box("width:160px"))
        for text in ("auto", "bogus", "0/1"):
            self.assertEqual(spots(box(f"width:160px;aspect-ratio:{text}")), plain, text)

    def test_a_later_auto_cancels_an_earlier_ratio(self):
        self.assertEqual(spots(box("width:160px;aspect-ratio:2;aspect-ratio:auto")), spots(box("width:160px")))

    def test_a_larger_width_than_the_parent_is_capped_but_the_height_follows_the_declared_width(self):
        # 比率で決めた寸法が親の幅を超えるときの現行の扱い（幅は親に収め、高さは指定の幅から求める）。
        got = outer(box("height:400px;aspect-ratio:2"))
        self.assertEqual(got[3], 404)
        self.assertLessEqual(got[2], 320)

    def test_it_is_not_inherited(self):
        inner = f'<div style="{B}">a</div>' * 2
        html = f'<div style="width:100px;aspect-ratio:2">{inner}</div><p>x</p>'
        self.assertEqual(at(html, "x")[1], 50)


class ObjectFitTests(unittest.TestCase):
    def test_declarations_have_no_effect_on_the_layout(self):
        plain = spots('<img src="a.png" alt="alt text" width="100" height="50"><p>x</p>')
        for style in ("object-fit:cover", "object-fit:contain;object-position:left top", "object-position:50% 50%"):
            html = f'<img src="a.png" alt="alt text" width="100" height="50" style="{style}"><p>x</p>'
            self.assertEqual(spots(html), plain, style)
        self.assertEqual(at('<img alt="alt text" style="object-fit:cover;width:100px;height:50px"><p>x</p>', "alt text")[0], 0)

    def test_a_div_with_object_fit_is_unchanged(self):
        self.assertEqual(spots(box("width:160px;object-fit:cover")), spots(box("width:160px")))


class UnchangedTests(unittest.TestCase):
    def test_pages_without_ratio_are_unchanged(self):
        self.assertEqual(at(box("width:160px"), "x"), (0, 24))
        self.assertEqual(at(box("width:100%;height:30px"), "x"), (0, 34))

    def test_table_cells_and_html_body_ignore_the_ratio(self):
        html = '<table><tr><td style="width:100px;aspect-ratio:2">a</td></tr></table><p>x</p>'
        plain = html.replace(";aspect-ratio:2", "")
        self.assertEqual(spots(html), spots(plain))
        html = '<body style="aspect-ratio:2"><p>x</p></body>'
        self.assertEqual(spots(html), spots('<body><p>x</p></body>'))


class SupportsTests(unittest.TestCase):
    def test_supported_declarations_are_true(self):
        for decl in ("aspect-ratio:16/9", "aspect-ratio:auto 4/3", "aspect-ratio:auto", "object-fit:cover",
                     "object-position:left 10px top 20%"):
            self.assertTrue(supports_matches(f"({decl})"), decl)

    def test_invalid_values_are_false(self):
        for decl in ("aspect-ratio:bogus", "aspect-ratio:-1", "object-fit:bogus", "object-position:bogus"):
            self.assertFalse(supports_matches(f"({decl})"), decl)

    def test_supports_selects_the_ratio_rule(self):
        css = ("@supports (aspect-ratio:2){.r{width:160px;aspect-ratio:2}} "
               "@supports (aspect-ratio:bogus){.r{height:200px}}")
        html = f'<style>{css}</style><div class="r" style="{B}">a</div><p>x</p>'
        self.assertEqual(at(html, "x"), (0, 84))

    def test_container_style_queries_match_the_initial_values(self):
        css = ("div.o{container-type:inline-size} "
               "@container style(%s){div.i{height:99px}}")
        for query in ("aspect-ratio: auto", "object-fit: fill", "object-position: 50% 50%"):
            for declared in ("", {"aspect-ratio: auto": "aspect-ratio:auto", "object-fit: fill": "object-fit:fill",
                                  "object-position: 50% 50%": "object-position:50% 50%"}[query]):
                html = (f'<style>{css % query}</style><div class="o" style="{declared}"><div class="i">a</div></div><p>x</p>')
                self.assertEqual(at(html, "x")[1], 99, (query, declared))
        html = f'<style>{css % "object-fit: cover"}</style><div class="o"><div class="i">a</div></div><p>x</p>'
        self.assertEqual(at(html, "x")[1], 20)

    def test_an_invalid_ratio_does_not_break_the_following_rule(self):
        html = f'<div style="aspect-ratio:bogus;width:160px;{B}">a</div><p>x</p>'
        self.assertEqual(at(html, "x"), (0, 24))


if __name__ == "__main__":
    unittest.main()
