"""段6ie　JS 許可状態を @media の scripting へ反映する回帰。

期待値は Media Queries 5 §9.1（scripting: none | initial-only | enabled）、
§2.4.2（真偽文脈）、§3.2（unknown の扱い）から独立に手で求めた。
Kagami の許可モデル（既定無効、利用者許可時のみ限定操作が文書存続中に有効、
初期読込時限定ではない）に対応し、未許可時は none、許可時は enabled とする。
"""

import os
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import javascript
import viewer
from kagami import ViewerError, layout

RED = "#ff0000"
DARK_RED = "#800000"
BLACK = "#000000"
M = "scripting"
OTHERS = (
    "(prefers-color-scheme: light) and (forced-colors: none) and (prefers-contrast: no-preference)"
    " and (prefers-reduced-motion: no-preference) and (prefers-reduced-transparency: no-preference)"
    " and (prefers-reduced-data: no-preference) and (inverted-colors: none)")

MINIMAL_HTML = b"""<style>
@media (scripting: none) { #a { color: rgb(128 0 0) } }
@media (scripting: enabled) { #b { color: rgb(128 0 0) } }
@media (scripting: initial-only) { #c { color: rgb(128 0 0) } }
</style>
<p id="a">A</p>
<p id="b">B</p>
<p id="c">C</p>"""

COUNTER_SCRIPTING_HTML = (
    b'<style>'
    b'@media (scripting: none) { #a { color: rgb(128 0 0) } }'
    b'@media (scripting: enabled) { #b { color: rgb(128 0 0) } }'
    b'@media (scripting: initial-only) { #c { color: rgb(128 0 0) } }'
    b'</style>'
    b'<p id="a">A</p><p id="b">B</p><p id="c">C</p>'
    b'<span id="count">0</span><button id="add">+</button>'
    b'<script>'
    b'var n = Number(document.getElementById("count").textContent);'
    b'document.getElementById("add").onclick = function () {'
    b'  n += 1; document.getElementById("count").textContent = String(n);'
    b'};'
    b'</script>'
)

MATCH_ENABLED = [
    f"({M})", f"({M}: enabled)", f"( {M.upper()} : ENABLED )",
    f"not ({M}: none)", f"not ({M}: initial-only)",
    f"screen and ({M})", f"screen and ({M}: enabled)", f"all and ({M}: enabled)",
    f"only screen and ({M}: enabled)", f"not print and ({M}: enabled)",
    f"not screen and ({M}: none)", f"not screen and ({M}: initial-only)",
    f"({M}: enabled) and (width: 480px) and {OTHERS}",
    f"{OTHERS} and ({M})",
    f"({M}: none), ({M}: enabled)", f"({M}: yes), ({M})",
    f"({M}: yes), screen",
]

NO_MATCH_ENABLED = [
    f"({M}: none)", f"({M}: initial-only)", f"not ({M})", f"not ({M}: enabled)",
    f"print and ({M}: enabled)", f"screen and ({M}: none)",
    f"not screen and ({M}: enabled)", f"not screen and ({M})",
    f"({M}: enabled) and (min-width: 481px)",
    f"({M}: enabled) and (prefers-color-scheme: dark)",
    f"({M}: none), print", f"({M}: initial-only), print",
    # タイプなしの only と、not の後の and は文法に無い。
    f"only ({M}: enabled)", f"only ({M})",
    f"not ({M}: none) and (width: 480px)",
    f"not (width: 1px) and ({M}: enabled)",
    # 未知の値と離散型への接頭辞は unknown で、not を付けても一致しない（§3.2）。
    f"({M}: yes)", f"not ({M}: yes)",
    f"({M}: initial)", f"not ({M}: initial)",
    f"({M}: no-preference)", f"not ({M}: no-preference)",
    f"({M}:)", f"not ({M}:)",
    f"({M}: 0)", f"not ({M}: 0)",
    f"(min-{M}: enabled)", f"not (min-{M}: enabled)",
    f"(max-{M}: enabled)", f"not (max-{M}: enabled)",
    f"(min-{M}: none)", f"not (min-{M}: none)",
]


def render(css, body="<p>A</p>", *, scripting=False):
    return layout(f"<style>{css}</style>{body}".encode(), 480, scripting=scripting)


class ScriptingStateTests(unittest.TestCase):
    def assert_matches(self, css, want=True, body="<p>A</p>", *, scripting=True):
        self.assertEqual(render(css, body, scripting=scripting)[0]["color"],
                         RED if want else BLACK)

    def test_minimal_repro_both_states(self):
        unpermitted = layout(MINIMAL_HTML, 480)
        self.assertEqual([(r["text"], r["color"]) for r in unpermitted],
                         [("A", DARK_RED), ("B", BLACK), ("C", BLACK)])
        permitted = layout(MINIMAL_HTML, 480, scripting=True)
        self.assertEqual([(r["text"], r["color"]) for r in permitted],
                         [("A", BLACK), ("B", DARK_RED), ("C", BLACK)])

    def test_enabled_queries(self):
        for queries, want in ((MATCH_ENABLED, True), (NO_MATCH_ENABLED, False)):
            for query in queries:
                with self.subTest(query=query):
                    self.assert_matches(f"@media {query}{{p{{color:red}}}}", want, scripting=True)

    def test_boolean_context_flips_with_permission(self):
        css = "@media (scripting){#a{color:red}}@media not (scripting){#b{color:red}}"
        body = '<p id="a">A</p><p id="b">B</p>'
        off = render(css, body, scripting=False)
        on = render(css, body, scripting=True)
        self.assertEqual([(r["text"], r["color"]) for r in off], [("A", BLACK), ("B", RED)])
        self.assertEqual([(r["text"], r["color"]) for r in on], [("A", RED), ("B", BLACK)])

    def test_nesting_with_other_rules_when_enabled(self):
        query = f"@media ({M}: enabled)"
        for css in (
            f"@media screen{{{query}{{p{{color:red}}}}}}",
            f"{query}{{@supports (color:red){{p{{color:red}}}}}}",
            f"@supports (color:red){{{query}{{p{{color:red}}}}}}",
            f"{query}{{@layer a{{p{{color:red}}}}}}",
            f"@layer a{{{query}{{p{{color:red}}}}}}",
            f"body{{container-type:inline-size}}{query}{{@container (min-width:1px){{p{{color:red}}}}}}",
            f"body{{container-type:inline-size}}@container (min-width:1px){{{query}{{p{{color:red}}}}}}",
        ):
            with self.subTest(css=css):
                self.assert_matches(css, True, scripting=True)
                self.assert_matches(css, False, scripting=False)

    def test_combining_with_color_features(self):
        # light-dark()・color-scheme・色の calc() 数学関数群（段6hv〜6id）との併用
        css = (
            ":root{color-scheme:light}"
            "@media (scripting: enabled) and (prefers-color-scheme: light){"
            "  #a{color:light-dark(rgb(round(nearest, 127.6, 1) 0 0), #00ff00)}"
            "  #b{color:rgb(pow(2, 7) 0 0)}"
            "}"
        )
        body = '<p id="a">A</p><p id="b">B</p>'
        off = render(css, body, scripting=False)
        on = render(css, body, scripting=True)
        self.assertEqual([r["color"] for r in off], [BLACK, BLACK])
        self.assertEqual([r["color"] for r in on], [DARK_RED, DARK_RED])

    def test_limits_unchanged_when_enabled(self):
        condition = f"({M}: enabled)"
        for n, want in ((32, True), (33, False)):
            with self.subTest(conditions=n):
                self.assert_matches(f"@media {' and '.join([condition] * n)}{{p{{color:red}}}}",
                                    want, scripting=True)
        for n, want in ((128, True), (129, False)):
            with self.subTest(queries=n):
                self.assert_matches(f"@media {','.join([condition] * n)}{{p{{color:red}}}}",
                                    want, scripting=True)
        for n, want in ((8, True), (9, False)):
            with self.subTest(depth=n):
                self.assert_matches(f"@media {condition}{{" * n + "p{color:red}" + "}" * n,
                                    want, scripting=True)

    def test_invalid_scripting_argument_rejected(self):
        for bad in (1, 0, "enabled", None):
            with self.subTest(scripting=bad):
                with self.assertRaises(ViewerError):
                    layout(b"<p>A</p>", 480, scripting=bad)

    def test_general_scripts_not_executed_during_layout(self):
        # scripting=True は CSS の @media 評価だけに使い、一般スクリプトは実行しない。
        html = (
            b"<style>@media (scripting: enabled){p{color:rgb(128 0 0)}}</style>"
            b"<script>document.body.innerHTML='changed'; while(true){}</script>"
            b"<p>safe</p>"
        )
        rows = layout(html, 480, scripting=True)
        self.assertEqual([(r["text"], r["color"]) for r in rows], [("safe", DARK_RED)])

    def test_javascript_page_lifecycle(self):
        page = javascript.Page(COUNTER_SCRIPTING_HTML)
        self.assertFalse(page.allowed)
        rows = layout(COUNTER_SCRIPTING_HTML, 480, scripting=page.allowed)
        self.assertEqual([(r["text"], r["color"]) for r in rows[:3]],
                         [("A", DARK_RED), ("B", BLACK), ("C", BLACK)])

        page.allow()
        self.assertTrue(page.allowed)
        rows = layout(COUNTER_SCRIPTING_HTML, 480, scripting=page.allowed)
        self.assertEqual([(r["text"], r["color"]) for r in rows[:3]],
                         [("A", BLACK), ("B", DARK_RED), ("C", BLACK)])

        page.reload()
        self.assertFalse(page.allowed)
        rows = layout(COUNTER_SCRIPTING_HTML, 480, scripting=page.allowed)
        self.assertEqual([(r["text"], r["color"]) for r in rows[:3]],
                         [("A", DARK_RED), ("B", BLACK), ("C", BLACK)])

        page.allow()
        self.assertTrue(page.allowed)
        page.navigate(COUNTER_SCRIPTING_HTML)
        self.assertFalse(page.allowed)
        rows = layout(COUNTER_SCRIPTING_HTML, 480, scripting=page.allowed)
        self.assertEqual([(r["text"], r["color"]) for r in rows[:3]],
                         [("A", DARK_RED), ("B", BLACK), ("C", BLACK)])


class ViewerScriptingWiringTests(unittest.TestCase):
    def test_layout_document_records_scripting(self):
        doc = viewer.Document(data=MINIMAL_HTML)
        viewer.layout_document(doc, 480, 100, scripting=False)
        self.assertFalse(doc.layout_scripting)
        self.assertEqual([(r["text"], r["color"]) for r in doc.rows],
                         [("A", DARK_RED), ("B", BLACK), ("C", BLACK)])

        viewer.layout_document(doc, 480, 100, scripting=True)
        self.assertTrue(doc.layout_scripting)
        self.assertEqual([(r["text"], r["color"]) for r in doc.rows],
                         [("A", BLACK), ("B", DARK_RED), ("C", BLACK)])

    def test_change_permission_and_script_error_reflow(self):
        page = javascript.Page(COUNTER_SCRIPTING_HTML)
        v = Mock()
        v.wasm_page = None
        v.page = page
        v.layout_scripting = False
        v.scripting_allowed = lambda: viewer.Viewer.scripting_allowed(v)

        def fake_reflow():
            v.layout_scripting = v.scripting_allowed()

        v.reflow = Mock(side_effect=fake_reflow)

        # 許可で reflow が走り layout_scripting が True になる。
        v.permission.get.return_value = True
        viewer.Viewer.change_permission(v)
        self.assertTrue(page.allowed)
        self.assertTrue(v.layout_scripting)
        self.assertEqual(v.reflow.call_count, 1)

        # 許可解除で page.reload() され reflow が走り layout_scripting が False に戻る。
        v.permission.get.return_value = False
        viewer.Viewer.change_permission(v)
        self.assertFalse(page.allowed)
        self.assertFalse(v.layout_scripting)
        self.assertEqual(v.reflow.call_count, 2)

        # 許可後に実行時エラーで allowed が False になった場合も script_error で再評価される。
        v.permission.get.return_value = True
        viewer.Viewer.change_permission(v)
        self.assertTrue(v.layout_scripting)
        self.assertEqual(v.reflow.call_count, 3)
        page.reload()
        viewer.Viewer.script_error(v, ViewerError("実行失敗"))
        self.assertFalse(v.layout_scripting)
        self.assertEqual(v.reflow.call_count, 4)


@unittest.skipUnless(os.environ.get("DISPLAY"), "X ディスプレイが必要")
class ViewerCanvasScriptingTests(unittest.TestCase):
    def setUp(self):
        from test_viewer import collect_tk
        self.root = tk.Tk()
        self.addCleanup(collect_tk, self)
        self.addCleanup(self.root.destroy)
        self.view = viewer.Viewer(self.root)
        self.root.geometry("480x240")
        self.root.update()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "counter.html"
        self.other = Path(folder.name) / "other.html"

    def require_font(self):
        if self.view.open_button.instate(["disabled"]):
            self.skipTest(self.view.message["text"])

    def row_colors(self):
        return [(r["text"], r["color"]) for r in self.view.rows[:3]]

    def test_permission_toggle_reload_and_navigation(self):
        self.require_font()
        self.path.write_bytes(COUNTER_SCRIPTING_HTML)
        self.other.write_bytes(MINIMAL_HTML)
        v = self.view
        v.load(self.path)
        self.root.update()
        self.assertEqual(self.row_colors(), [("A", DARK_RED), ("B", BLACK), ("C", BLACK)])

        # 許可で enabled に切り替わる。
        v.toggle.invoke()
        self.root.update()
        self.assertTrue(v.page.allowed)
        self.assertEqual(self.row_colors(), [("A", BLACK), ("B", DARK_RED), ("C", BLACK)])

        # 許可解除で none に戻る。
        v.toggle.invoke()
        self.root.update()
        self.assertFalse(v.page.allowed)
        self.assertEqual(self.row_colors(), [("A", DARK_RED), ("B", BLACK), ("C", BLACK)])

        # 許可後に再読込すると許可が解除され none に戻る。
        v.toggle.invoke()
        self.root.update()
        self.assertEqual(self.row_colors(), [("A", BLACK), ("B", DARK_RED), ("C", BLACK)])
        v.reload_button.invoke()
        self.root.update()
        self.assertFalse(v.permission.get())
        self.assertEqual(self.row_colors(), [("A", DARK_RED), ("B", BLACK), ("C", BLACK)])

        # 許可後に別文書へ遷移しても状態が残らない。
        v.toggle.invoke()
        self.root.update()
        self.assertEqual(self.row_colors(), [("A", BLACK), ("B", DARK_RED), ("C", BLACK)])
        v.load(self.other)
        self.root.update()
        self.assertFalse(v.permission.get())
        self.assertEqual(self.row_colors(), [("A", DARK_RED), ("B", BLACK), ("C", BLACK)])


if __name__ == "__main__":
    unittest.main()
