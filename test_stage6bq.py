"""段6bq　CSS @layer カスケードレイヤーの限定対応。"""

import unittest

import kagami
from kagami import layout, supports_matches
from viewer import document_text, find_matches

RED, GREEN, BLUE = "#ff0000", "#00ff00", "#0000ff"


def rows(html, width=320, zoom=100, **kwargs):
    return layout(html.encode(), width, zoom, **kwargs)


def color(css, body="<p>hi</p>", **kwargs):
    got = [r for r in rows(f"<style>{css}</style>{body}", **kwargs) if r["text"]]
    return got[0]["color"]


def colors(css, body):
    return [r["color"] for r in rows(f"<style>{css}</style>{body}") if r["text"]]


class LayerOrderTests(unittest.TestCase):
    def test_unlayered_beats_layered(self):
        self.assertEqual(color(f"@layer a{{p{{color:{GREEN}}}}} p{{color:{RED}}}"), RED)
        self.assertEqual(color(f"p{{color:{RED}}} @layer a{{p{{color:{GREEN}}}}}"), RED)

    def test_unlayered_low_specificity_beats_layered_high(self):
        self.assertEqual(color(f"@layer a{{#x{{color:{GREEN}}}}} p{{color:{RED}}}", '<p id="x">hi</p>'), RED)

    def test_later_layer_wins_by_first_appearance(self):
        self.assertEqual(color(f"@layer a{{p{{color:{GREEN}}}}} @layer b{{p{{color:{BLUE}}}}}"), BLUE)
        self.assertEqual(color(f"@layer b{{p{{color:{BLUE}}}}} @layer a{{p{{color:{GREEN}}}}}"), GREEN)

    def test_order_statement_sets_priority(self):
        css = f"@layer a, b; @layer b{{p{{color:{BLUE}}}}} @layer a{{p{{color:{GREEN}}}}}"
        self.assertEqual(color(css), BLUE)
        css = f"@layer b, a; @layer b{{p{{color:{BLUE}}}}} @layer a{{p{{color:{GREEN}}}}}"
        self.assertEqual(color(css), GREEN)

    def test_reopened_layer_keeps_original_position(self):
        css = (f"@layer a{{p{{color:{GREEN}}}}} @layer b{{p{{color:{BLUE}}}}} "
               f"@layer a{{p{{color:{RED}}}}}")
        self.assertEqual(color(css), BLUE)

    def test_layer_beats_by_order_not_specificity(self):
        css = f"@layer a, b; @layer a{{#x{{color:{GREEN}}}}} @layer b{{p{{color:{BLUE}}}}}"
        self.assertEqual(color(css, '<p id="x">hi</p>'), BLUE)

    def test_same_layer_uses_specificity_then_order(self):
        css = f"@layer a{{#x{{color:{GREEN}}} p{{color:{BLUE}}}}}"
        self.assertEqual(color(css, '<p id="x">hi</p>'), GREEN)
        css = f"@layer a{{p{{color:{GREEN}}} p{{color:{BLUE}}}}}"
        self.assertEqual(color(css), BLUE)

    def test_inline_style_beats_layers(self):
        self.assertEqual(color(f"@layer a{{p{{color:{GREEN}}}}}", f'<p style="color:{RED}">hi</p>'), RED)


class ImportantTests(unittest.TestCase):
    def test_important_reverses_layer_order(self):
        css = (f"@layer a{{p{{color:{GREEN} !important}}}} @layer b{{p{{color:{BLUE} !important}}}} "
               f"p{{color:{RED} !important}}")
        self.assertEqual(color(css), GREEN)

    def test_important_in_layer_beats_unlayered_normal(self):
        self.assertEqual(color(f"@layer a{{p{{color:{GREEN} !important}}}} p{{color:{RED}}}"), GREEN)

    def test_unlayered_important_beats_layered_normal(self):
        self.assertEqual(color(f"@layer a{{p{{color:{GREEN}}}}} p{{color:{RED} !important}}"), RED)

    def test_important_unlayered_loses_to_layered_important(self):
        self.assertEqual(color(f"p{{color:{RED} !important}} @layer a{{p{{color:{GREEN} !important}}}}"), GREEN)

    def test_inline_important_still_wins(self):
        css = f"@layer a{{p{{color:{GREEN} !important}}}}"
        self.assertEqual(color(css, f'<p style="color:{RED} !important">hi</p>'), RED)

    def test_inline_normal_loses_to_layered_important(self):
        css = f"@layer a{{p{{color:{GREEN} !important}}}}"
        self.assertEqual(color(css, f'<p style="color:{RED}">hi</p>'), GREEN)


class NestedAnonymousTests(unittest.TestCase):
    def test_nested_block_sublayer_loses_to_parent_direct(self):
        css = f"@layer a{{@layer b{{p{{color:{GREEN}}}}} p{{color:{BLUE}}}}}"
        self.assertEqual(color(css), BLUE)

    def test_nested_important_sublayer_wins_over_parent_direct(self):
        css = f"@layer a{{@layer b{{p{{color:{GREEN} !important}}}} p{{color:{BLUE} !important}}}}"
        self.assertEqual(color(css), GREEN)

    def test_dotted_name_and_order(self):
        css = (f"@layer a.x, a.y; @layer a.y{{p{{color:{BLUE}}}}} @layer a.x{{p{{color:{GREEN}}}}}")
        self.assertEqual(color(css), BLUE)
        # 親の宣言順が子より先にものを言う。
        css = (f"@layer q, a; @layer a.x{{p{{color:{GREEN}}}}} @layer q.z{{p{{color:{BLUE}}}}}")
        self.assertEqual(color(css), GREEN)

    def test_dotted_block_matches_nested_block(self):
        css = (f"@layer a{{@layer b{{p{{color:{GREEN}}}}}}} @layer a.c{{p{{color:{BLUE}}}}}")
        self.assertEqual(color(css), BLUE)
        css = (f"@layer a.b{{p{{color:{GREEN}}}}} @layer a{{@layer c{{p{{color:{BLUE}}}}}}} "
               f"@layer a.b{{p{{color:{RED}}}}}")
        self.assertEqual(color(css), BLUE)

    def test_statement_inside_layer_is_relative(self):
        css = (f"@layer a{{@layer y, x;}} @layer a.x{{p{{color:{GREEN}}}}} @layer a.y{{p{{color:{BLUE}}}}}")
        self.assertEqual(color(css), GREEN)

    def test_anonymous_layers_are_separate_and_ordered(self):
        css = f"@layer {{p{{color:{GREEN}}}}} @layer {{p{{color:{BLUE}}}}}"
        self.assertEqual(color(css), BLUE)
        self.assertEqual(color(f"@layer {{p{{color:{GREEN}}}}} p{{color:{RED}}}"), RED)

    def test_anonymous_layer_can_hold_named_sublayers(self):
        css = f"@layer {{@layer n{{p{{color:{GREEN}}}}}}} p{{color:{RED}}}"
        self.assertEqual(color(css), RED)


class ConditionalTests(unittest.TestCase):
    def test_media_inside_layer(self):
        css = f"@layer a{{@media (max-width:400px){{p{{color:{GREEN}}}}} @media (min-width:900px){{p{{color:{BLUE}}}}}}}"
        self.assertEqual(color(css), GREEN)
        self.assertEqual(color(css, width=1000), BLUE)

    def test_layer_inside_media(self):
        css = f"@media (max-width:400px){{@layer a{{p{{color:{GREEN}}}}}}} p{{color:{RED}}}"
        self.assertEqual(color(css), RED)
        css = f"@layer a, b; @media (min-width:900px){{@layer b{{p{{color:{BLUE}}}}}}} @layer a{{p{{color:{GREEN}}}}}"
        self.assertEqual(color(css), GREEN)
        self.assertEqual(color(css, width=1000), BLUE)

    def test_false_media_does_not_declare_layer_order(self):
        css = (f"@media (min-width:900px){{@layer b;}} @layer a{{p{{color:{GREEN}}}}} @layer b{{p{{color:{BLUE}}}}}")
        # b は a の後に初めて現れるので b が優先（偽の @media 内の宣言は順序に影響しない）。
        self.assertEqual(color(css), BLUE)
        css = (f"@media (min-width:900px){{@layer b;}} @layer b{{p{{color:{BLUE}}}}} @layer a{{p{{color:{GREEN}}}}}")
        self.assertEqual(color(css), GREEN)

    def test_supports_inside_layer(self):
        css = (f"@layer a{{@supports (display:flex){{p{{color:{GREEN}}}}} "
               f"@supports (display:subgrid){{p{{color:{BLUE}}}}}}}")
        self.assertEqual(color(css), GREEN)

    def test_container_inside_layer(self):
        css = (f"div{{container-type:inline-size;width:200px}} "
               f"@layer a{{@container (min-width:100px){{p{{color:{GREEN}}}}} "
               f"@container (min-width:900px){{p{{color:{BLUE}}}}}}}")
        self.assertEqual(color(css, "<div><p>hi</p></div>"), GREEN)

    def test_container_style_query_inside_layer(self):
        css = (f"div{{container-type:inline-size;--on:1}} @layer a{{@container style(--on:1){{p{{color:{GREEN}}}}} "
               f"@container style(--on:2){{p{{color:{BLUE}}}}}}}")
        self.assertEqual(color(css, "<div><p>hi</p></div>"), GREEN)

    def test_supports_is_false_for_unsupported_layer_forms(self):
        self.assertTrue(supports_matches("(display:flex)"))
        self.assertFalse(supports_matches("at-rule(@layer)"))
        self.assertFalse(supports_matches("(layer:a)"))

    def test_variables_work_in_layers(self):
        css = f"@layer a{{:root{{--c:{GREEN}}} p{{color:var(--c)}}}}"
        self.assertEqual(color(css), GREEN)
        css = f"@layer a{{p{{color:var(--c)}}}} @layer b{{:root{{--c:{BLUE}}}}} :root{{--c:{GREEN}}}"
        self.assertEqual(color(css), GREEN)


class InvalidRuleTests(unittest.TestCase):
    def test_invalid_names_ignore_only_that_rule(self):
        after = f"p{{color:{RED}}}"
        for bad in ("@layer 1a{p{color:#00ff00}}", "@layer a b{p{color:#00ff00}}",
                    "@layer a,b{p{color:#00ff00}}", "@layer a..b{p{color:#00ff00}}",
                    "@layer .a{p{color:#00ff00}}", "@layer a.{p{color:#00ff00}}"):
            self.assertEqual(color(bad + after), RED, bad)
            # レイヤー外の規則が後でなくても、不正な規則の中身は適用されない。
            self.assertEqual(color(after + bad), RED, bad)

    def test_invalid_statements_are_ignored_whole(self):
        css = f"@layer a, 1b; @layer b{{p{{color:{BLUE}}}}} @layer a{{p{{color:{GREEN}}}}}"
        # 文が不正なら a は先に宣言されず、a は b の後に初めて現れる。
        self.assertEqual(color(css), GREEN)
        self.assertEqual(color(f"@layer ; @layer a{{p{{color:{GREEN}}}}}"), GREEN)
        self.assertEqual(color(f"@layer a,; @layer a{{p{{color:{GREEN}}}}} p{{color:{RED}}}"), RED)

    def test_unclosed_layer_does_not_break_later_rules(self):
        css = f"@layer a{{p{{color:{GREEN}}} p{{color:{RED}}}"
        self.assertIn(color(css), (GREEN, RED))
        body = "<p>one</p><div>two</div>"
        got = colors(f"@layer a{{p{{color:{GREEN}}} div{{color:{RED}}}", body)
        self.assertEqual(len(got), 2)

    def test_following_rules_survive_bad_layer(self):
        got = colors(f"@layer 9{{p{{color:{GREEN}}}}} div{{color:{BLUE}}}", "<p>one</p><div>two</div>")
        self.assertEqual(got, ["#000000", BLUE])

    def test_layer_keyword_is_case_insensitive(self):
        self.assertEqual(color(f"@LAYER a{{p{{color:{GREEN}}}}} p{{color:{RED}}}"), RED)


class LimitTests(unittest.TestCase):
    def test_layer_count_limit(self):
        css = "".join(f"@layer l{i}{{p{{color:{GREEN}}}}}" for i in range(kagami.MAX_LAYERS))
        css += f"@layer extra{{p{{color:{BLUE}}}}}"
        self.assertEqual(color(css), GREEN)

    def test_layer_depth_limit(self):
        deep = ".".join(f"d{i}" for i in range(kagami.MAX_LAYER_DEPTH + 1))
        self.assertEqual(color(f"@layer {deep}{{p{{color:{GREEN}}}}}"), "#000000")
        ok = ".".join(f"d{i}" for i in range(kagami.MAX_LAYER_DEPTH))
        self.assertEqual(color(f"@layer {ok}{{p{{color:{GREEN}}}}}"), GREEN)

    def test_over_limit_dotted_name_registers_nothing(self):
        # 深さ超過の規則は丸ごと無視し、途中の親レイヤーも登録しない。
        deep = ".".join(f"{c}" for c in "abcdefghi")
        css = (f"@layer {deep}{{p{{color:{RED}}}}} @layer z{{p{{color:{GREEN}}}}} @layer a{{p{{color:{BLUE}}}}}")
        self.assertEqual(color(css), BLUE)

    def test_over_count_dotted_name_registers_nothing(self):
        fill = "".join(f"@layer l{i}{{}}" for i in range(kagami.MAX_LAYERS - 1))
        css = (fill + f"@layer a.b{{p{{color:{RED}}}}} @layer z{{p{{color:{GREEN}}}}} @layer a{{p{{color:{BLUE}}}}}")
        self.assertEqual(color(css), GREEN)

    def test_dotted_name_counts_only_new_layers(self):
        fill = "".join(f"@layer l{i}{{}}" for i in range(kagami.MAX_LAYERS - 2))
        css = fill + f"@layer a{{}} @layer a.b{{p{{color:{GREEN}}}}}"
        self.assertEqual(color(css), GREEN)

    def test_statement_skips_over_limit_name_and_continues(self):
        fill = "".join(f"@layer l{i}{{}}" for i in range(kagami.MAX_LAYERS - 1))
        css = (fill + f"@layer a.b, z; @layer y{{}} @layer z{{p{{color:{GREEN}}}}} @layer a{{p{{color:{BLUE}}}}}")
        self.assertEqual(color(css), GREEN)

    def test_statement_skips_too_deep_name_and_continues(self):
        deep = ".".join("abcdefghi")
        css = (f"@layer {deep}, z; @layer y{{}} @layer z{{p{{color:{GREEN}}}}} @layer y{{p{{color:{BLUE}}}}}")
        self.assertEqual(color(css), BLUE)

    def test_other_limits_unchanged(self):
        self.assertEqual((kagami.MAX_GRID_ITEMS, kagami.MAX_GRID_TRACKS, kagami.MAX_FLEX_ITEMS, kagami.MAX_STICKY),
                         (64, 32, 64, 64))


class ExistingBehaviourTests(unittest.TestCase):
    def test_pages_without_layers_unchanged(self):
        self.assertEqual(color(f"p{{color:{RED}}} #x{{color:{GREEN}}}", '<p id="x">hi</p>'), GREEN)
        self.assertEqual(color(f"p{{color:{RED} !important}} #x{{color:{GREEN}}}", '<p id="x">hi</p>'), RED)
        self.assertEqual(color(f"p{{color:{RED}}} p{{color:{BLUE}}}"), BLUE)

    def test_layout_in_layers(self):
        css = "@layer a{.row{display:flex;gap:10px}}"
        got = rows(f"<style>{css}</style><div class='row'><div>A</div><div>B</div></div>")
        xs = {r["text"]: r["x"] for r in got if r["text"]}
        self.assertGreater(xs["B"], xs["A"])
        plain = rows("<style>.row{display:flex;gap:10px}</style><div class='row'><div>A</div><div>B</div></div>")
        self.assertEqual([(r["text"], r["x"], r["y"]) for r in got], [(r["text"], r["x"], r["y"]) for r in plain])

    def test_layer_order_decides_display(self):
        css = "@layer base, theme; @layer theme{.b{display:none}} @layer base{.b{display:block}}"
        got = rows(f"<style>{css}</style><p>shown</p><p class='b'>gone</p>")
        self.assertEqual([r["text"] for r in got if r["text"]], ["shown"])
        css = "@layer theme, base; @layer theme{.b{display:none}} @layer base{.b{display:block}}"
        got = rows(f"<style>{css}</style><p>shown</p><p class='b'>gone</p>")
        self.assertEqual([r["text"] for r in got if r["text"]], ["shown", "gone"])

    def test_hidden_elements_stay_out_of_search_and_links(self):
        css = "@layer a{.h{display:none} .v{visibility:hidden}}"
        html = (f"<style>{css}</style><p>keep</p><p class='h'>secret</p><p class='v'>ghost</p>"
                "<p hidden>nope</p><a href='https://example.com/x'>link</a>")
        links = []
        got = layout(html.encode(), 320, 100, links=links)
        text = document_text(got)
        self.assertIn("keep", text)
        for word in ("secret", "ghost", "nope"):
            self.assertNotIn(word, text)
            self.assertEqual(list(find_matches(got, word)), [])
        self.assertEqual(len(links), 1)

    def test_zoom_200(self):
        css = f"@layer a, b; @layer b{{p{{color:{BLUE}}}}} @layer a{{p{{color:{GREEN}}}}}"
        self.assertEqual(color(css, zoom=200), BLUE)
        css = "@layer a{.row{display:flex;gap:10px}}"
        got = rows(f"<style>{css}</style><div class='row'><div>A</div><div>B</div></div>", zoom=200)
        xs = {r["text"]: r["x"] for r in got if r["text"]}
        self.assertGreater(xs["B"], xs["A"] + 10)


if __name__ == "__main__":
    unittest.main()
