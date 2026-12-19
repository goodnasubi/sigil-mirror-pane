"""段6f の区切り・区分・行内要素を隔離プロセスで配置する。"""

import unittest

from kagami import MAX_BYTES, layout


def colored(page, tags):
    colors = [f"#{i:06x}" for i in range(1, len(tags) + 1)]
    css = "".join(f"{tag}{{color:{color}}}" for tag, color in zip(tags, colors))
    return layout(f"{page}<style>{css}</style>".encode(), 320), colors


class SectionTests(unittest.TestCase):
    def test_blocks(self):
        tags = "header nav main article section hr aside footer address".split()
        page = ("<header>A<nav>B</nav></header><main>C<article>D<section>E<hr>"
                "</section></article><aside>F</aside></main><footer>G<address>H</address>")
        rows, colors = colored(page, tags)
        self.assertEqual([(r["tag"], r["text"], r["y"], r["color"]) for r in rows],
                         list(zip(tags, [*"ABCDE", "", *"FGH"], [0, 28, 56, 84, 112, 132, 160, 188, 208], colors)))

    def test_inline(self):
        tags = "small sub sup mark time abbr cite q kbd samp var ins del s u".split()
        page = "".join(f"<{tag}>x</{tag}>" for tag in tags)
        rows, colors = colored(page, tags)
        self.assertEqual([r["color"] for r in rows], colors)
        for tag, row in zip(tags, rows):
            self.assertEqual(row["text"], "「x」" if tag == "q" else "x")
            self.assertEqual(row.get("bold", False), tag in ("mark", "kbd"))
            self.assertEqual(row["y"], 0)

    def test_nested_and_omitted(self):
        rows = layout(b"<main>A<section/><aside><u/>B<q>C</aside></q>D<hr/>"
                      b"<address>E<q>F<q>G", 320)
        self.assertEqual([r["text"] for r in rows], ["A", "B「C」", "D", "", "E「F「G」」"])
        self.assertEqual([r["y"] for r in rows], [0, 28, 56, 76, 96])

    def test_wrapping(self):
        rows = layout(b'<article>A<a href="/"><mark>B<sub>C</sub></mark>D</a>', 32, links=[])
        self.assertEqual([(r["text"], r["x"], r["y"], r.get("bold", False)) for r in rows],
                         [("A", 0, 0, False), ("B", 16, 0, True),
                          ("C", 0, 20, True), ("D", 12, 20, False)])
        self.assertEqual([r.get("links") for r in rows], [None, [0], [0], [0]])

    def test_full_documents(self):
        for page, expected in [(b"<hr>" * 16384, ""),
                               (b"<u>" * 10000 + b"<main/>x" * 4400, "x" * 4400),
                               (b"<q>" * 20000 + b"z", "「" * 20000 + "z" + "」" * 20000)]:
            rows = layout(page.rjust(MAX_BYTES, b" "), 320)
            if page.startswith(b"<hr>"):
                self.assertEqual([r["rule"] for r in rows], [320] * 16384)
            self.assertEqual("".join(r["text"] for r in rows), expected)
